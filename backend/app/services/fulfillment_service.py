"""Delivery, cash-on-delivery, and customer request workflows."""

import os
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.cart import CartItem
from app.models.checkout_attempt import CheckoutAttempt
from app.models.order import Order, OrderDecision, OrderDetail
from app.models.payment import Payment
from app.models.product import Product
from app.models.user import User
from app.services.notifications_service import queue_order_email

DELIVERY_STATUSES = {"PENDING", "CONFIRMED", "PROCESSING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED", "UNKNOWN"}
CANCELLABLE = frozenset(
    value.strip().upper() for value in os.getenv(
        "CANCELLABLE_DELIVERY_STATUSES", "PENDING,CONFIRMED,PROCESSING"
    ).split(",") if value.strip()
)
if not CANCELLABLE <= {"PENDING", "CONFIRMED", "PROCESSING"}:
    raise ValueError("CANCELLABLE_DELIVERY_STATUSES contains an unsafe or unknown status")
RETURN_WINDOW_DAYS = int(os.getenv("RETURN_WINDOW_DAYS", "7"))
if RETURN_WINDOW_DAYS < 0:
    raise ValueError("RETURN_WINDOW_DAYS must be non-negative")


def get_delivery_status(order: Order) -> str:
    # Older cancellations retained their previous delivery status.
    return "CANCELLED" if order.cancellation_status == "CANCELLED" else order.delivery_status


def order_eligibility(order: Order) -> dict[str, bool]:
    can_cancel = not order.cancellation_status and order.delivery_status in CANCELLABLE
    can_return = False
    if not order.return_status and not order.cancellation_status and order.delivery_status == "DELIVERED" and order.delivered_at:
        delivered = order.delivered_at
        if delivered.tzinfo is None:
            delivered = delivered.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc).date() - delivered.astimezone(timezone.utc).date()).days
        can_return = 0 <= elapsed <= RETURN_WINDOW_DAYS
    return {"can_cancel": bool(can_cancel), "can_return": can_return}


def _lock_order(db: Session, order_id: int) -> Order:
    order = db.query(Order).filter(Order.order_id == order_id).with_for_update().first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def _owned_order(db: Session, order_id: int, user_id: int) -> Order:
    order = _lock_order(db, order_id)
    if order.user_id != user_id:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def place_cod_order(db: Session, user_id: int, key: str, address: dict) -> int:
    # Locking the customer serializes COD requests and checkout changes per user.
    user = db.query(User).filter(User.user_id == user_id).with_for_update().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    attempt = db.query(CheckoutAttempt).filter_by(idempotency_key=key).first()
    if attempt:
        if attempt.user_id != user_id or attempt.status != "COMPLETED" or not attempt.order_id:
            raise HTTPException(status_code=409, detail="Checkout key is already in use")
        order = db.get(Order, attempt.order_id)
        if not order or order.payment_method != "COD":
            raise HTTPException(status_code=409, detail="Checkout key is already in use")
        return order.order_id
    active = db.query(CheckoutAttempt).filter(
        CheckoutAttempt.user_id == user_id,
        CheckoutAttempt.status.in_(("AWAITING_PAYMENT", "PAYMENT_PENDING", "FINALIZING")),
    ).with_for_update().first()
    if active and (active.status != "AWAITING_PAYMENT" or active.stock_reserved):
        raise HTTPException(status_code=409, detail="Finish your existing payment before placing a COD order")
    items = db.query(CartItem).filter(CartItem.user_id == user_id).with_for_update().all()
    if not items:
        raise HTTPException(status_code=400, detail="Cart is empty")
    try:
        if active:
            active.status = "CANCELLED"
            db.flush()
        total = Decimal("0")
        snapshots = []
        for item in items:
            product = db.get(Product, item.product_id)
            if not product or not product.is_active:
                raise HTTPException(status_code=409, detail="Product unavailable for purchase")
            reserved = db.execute(update(Product).where(
                Product.product_id == item.product_id,
                Product.is_active.is_(True),
                Product.available_quantity >= item.quantity,
            ).values(available_quantity=Product.available_quantity - item.quantity))
            if reserved.rowcount != 1:
                raise HTTPException(status_code=409, detail="Insufficient stock")
            total += product.price * item.quantity
            snapshots.append((item.product_id, item.quantity, product.price))
        order = Order(user_id=user_id, payment_method="COD", total_amount=total,
                      billing_address=address, order_status="PENDING", delivery_status="PENDING")
        db.add(order)
        db.flush()
        db.add_all([OrderDetail(order_id=order.order_id, product_id=pid, quantity=qty, price=price)
                    for pid, qty, price in snapshots])
        db.add(Payment(order_id=order.order_id, user_id=user_id, amount=total,
                       payment_status="PENDING", transaction_id=None))
        db.add(CheckoutAttempt(user_id=user_id, idempotency_key=key, order_id=order.order_id,
                               status="COMPLETED", total_amount=total, payment_method="COD"))
        for item in items:
            db.delete(item)
        queue_order_email(db, order, "PLACED")
        db.commit()
        return order.order_id
    except Exception:
        db.rollback()
        raise


def set_delivery_status(db: Session, order_id: int, status: str) -> Order:
    order = _lock_order(db, order_id)
    allowed = {
        "PENDING": "OUT_FOR_DELIVERY",
        "CONFIRMED": "OUT_FOR_DELIVERY",
        "PROCESSING": "OUT_FOR_DELIVERY",
        "OUT_FOR_DELIVERY": "DELIVERED",
    }
    if order.cancellation_status or allowed.get(order.delivery_status) != status:
        raise HTTPException(status_code=409, detail="Invalid delivery transition")
    order.delivery_status = status
    if status == "DELIVERED":
        order.delivered_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)
    return order


def cancel_order(db: Session, order_id: int, user_id: int) -> Order:
    order = _owned_order(db, order_id, user_id)
    if not order_eligibility(order)["can_cancel"]:
        raise HTTPException(status_code=409, detail="Order is not eligible for cancellation")
    order.cancellation_status = "CANCELLED"
    order.cancellation_review_status = "REQUESTED"
    order.order_status = "CANCELLED"
    order.delivery_status = "CANCELLED"
    order.refund_status = "REVIEW_PENDING"
    for item in order.details:
        db.execute(update(Product).where(Product.product_id == item.product_id).values(
            available_quantity=Product.available_quantity + item.quantity
        ))
    queue_order_email(db, order, "CANCELLED")
    db.commit()
    db.refresh(order)
    return order


def request_return(db: Session, order_id: int, user_id: int) -> Order:
    order = _owned_order(db, order_id, user_id)
    if not order_eligibility(order)["can_return"]:
        raise HTTPException(status_code=409, detail="Order is not eligible for return")
    order.return_status = "REQUESTED"
    db.commit()
    db.refresh(order)
    return order


def manager_decision(db: Session, order_id: int, manager_id: int, action: str, reason: str) -> Order:
    order = _lock_order(db, order_id)
    if action in {"APPROVE_CANCELLATION", "REJECT_CANCELLATION"}:
        if order.cancellation_review_status != "REQUESTED":
            raise HTTPException(status_code=409, detail="No cancellation awaiting review")
        order.cancellation_review_status = "APPROVED" if action == "APPROVE_CANCELLATION" else "REJECTED"
    elif action in {"APPROVE_RETURN", "REJECT_RETURN"}:
        if order.return_status != "REQUESTED":
            raise HTTPException(status_code=409, detail="No return awaiting review")
        order.return_status = "APPROVED" if action == "APPROVE_RETURN" else "REJECTED"
        if action == "APPROVE_RETURN":
            order.refund_status = "REVIEW_PENDING"
    elif action in {"APPROVE_REFUND", "REJECT_REFUND"}:
        if order.refund_status != "REVIEW_PENDING":
            raise HTTPException(status_code=409, detail="No refund awaiting review")
        order.refund_status = "MANUAL_PENDING" if action == "APPROVE_REFUND" else "REJECTED"
    elif action == "COMPLETE_REFUND":
        if order.refund_status != "MANUAL_PENDING":
            raise HTTPException(status_code=409, detail="No approved manual refund pending")
        order.refund_status = "COMPLETED"
        queue_order_email(db, order, "REFUNDED")
    else:
        raise HTTPException(status_code=422, detail="Unknown decision")
    db.add(OrderDecision(order_id=order_id, manager_id=manager_id, action=action, reason=reason))
    db.commit()
    db.refresh(order)
    return order
