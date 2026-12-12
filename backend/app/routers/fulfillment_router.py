"""Customer, delivery agent, and manager order workflows."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.authorization import require_permission
from app.models.order import Order, OrderDecision
from app.schemas.payment_schema import BillingAddress
from app.services.fulfillment_service import (
    cancel_order, get_delivery_status, manager_decision, order_eligibility, place_cod_order, request_return, set_delivery_status,
)
from app.services.notifications_service import dispatch_order_emails

router = APIRouter(tags=["fulfillment"])


class CodRequest(BaseModel):
    idempotency_key: UUID
    address: BillingAddress


class DeliveryUpdate(BaseModel):
    status: Literal["OUT_FOR_DELIVERY", "DELIVERED"]


class ManagerDecisionRequest(BaseModel):
    action: Literal["APPROVE_CANCELLATION", "REJECT_CANCELLATION", "APPROVE_RETURN", "REJECT_RETURN", "APPROVE_REFUND", "REJECT_REFUND", "COMPLETE_REFUND"]
    reason: str = Field(min_length=1, max_length=500)


def order_summary(order: Order) -> dict:
    return {
        "order_id": order.order_id, "user_id": order.user_id,
        "order_date": order.order_date, "payment_method": order.payment_method,
        "total_amount": order.total_amount, "billing_address": order.billing_address,
        "delivery_status": get_delivery_status(order), "delivered_at": order.delivered_at,
        "cancellation_status": order.cancellation_status, "return_status": order.return_status,
        "cancellation_review_status": order.cancellation_review_status,
        "refund_status": order.refund_status,
        **order_eligibility(order),
    }


@router.post("/api/orders/cod", status_code=201)
def create_cod_order(data: CodRequest, tasks: BackgroundTasks, db: Session = Depends(get_db), user=Depends(require_permission)):
    order_id = place_cod_order(db, user.user_id, f"COD_{data.idempotency_key}", data.address.model_dump())
    tasks.add_task(dispatch_order_emails, db.get_bind())
    return {"order_id": order_id, "payment_status": "PENDING", "transaction_id": None}


@router.post("/api/orders/{order_id}/cancel")
def cancel(order_id: int, tasks: BackgroundTasks, db: Session = Depends(get_db), user=Depends(require_permission)):
    result = order_summary(cancel_order(db, order_id, user.user_id))
    tasks.add_task(dispatch_order_emails, db.get_bind())
    return result


@router.post("/api/orders/{order_id}/return")
def return_order(order_id: int, db: Session = Depends(get_db), user=Depends(require_permission)):
    return order_summary(request_return(db, order_id, user.user_id))


@router.get("/api/delivery/orders")
def delivery_orders(
    delivery_status: Literal["PENDING", "CONFIRMED", "PROCESSING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED", "UNKNOWN"] | None = None,
    order_id: int | None = Query(default=None, gt=0),
    order_date: date | None = None,
    db: Session = Depends(get_db),
    user=Depends(require_permission),
):
    query = db.query(Order)
    if delivery_status:
        query = query.filter(case(
            (Order.cancellation_status == "CANCELLED", "CANCELLED"),
            else_=Order.delivery_status,
        ) == delivery_status)
    if order_id:
        query = query.filter(Order.order_id == order_id)
    if order_date:
        start = datetime.combine(order_date, time.min, tzinfo=timezone.utc)
        query = query.filter(Order.order_date >= start, Order.order_date < start + timedelta(days=1))
    return [order_summary(order) for order in query.order_by(Order.order_date.desc(), Order.order_id.desc()).all()]


@router.patch("/api/delivery/orders/{order_id}/status")
def update_delivery(order_id: int, data: DeliveryUpdate, db: Session = Depends(get_db), user=Depends(require_permission)):
    return order_summary(set_delivery_status(db, order_id, data.status))


@router.get("/api/manager/orders")
def review_orders(db: Session = Depends(get_db), user=Depends(require_permission)):
    orders = db.query(Order).filter(
        (Order.cancellation_status.is_not(None)) | (Order.return_status.is_not(None))
    ).order_by(Order.order_date.desc(), Order.order_id.desc()).all()
    return [order_summary(order) for order in orders]


@router.get("/api/manager/orders/{order_id}/decisions")
def decision_history(order_id: int, db: Session = Depends(get_db), user=Depends(require_permission)):
    if not db.get(Order, order_id):
        raise HTTPException(status_code=404, detail="Order not found")
    return [
        {"id": item.id, "manager_id": item.manager_id, "action": item.action,
         "reason": item.reason, "created_at": item.created_at}
        for item in db.query(OrderDecision).filter_by(order_id=order_id).order_by(OrderDecision.id).all()
    ]


@router.post("/api/manager/orders/{order_id}/decisions")
def decide(order_id: int, data: ManagerDecisionRequest, tasks: BackgroundTasks, db: Session = Depends(get_db), user=Depends(require_permission)):
    reason = data.reason.strip()
    if not reason:
        raise HTTPException(status_code=422, detail="Decision reason is required")
    result = order_summary(manager_decision(db, order_id, user.user_id, data.action, reason))
    tasks.add_task(dispatch_order_emails, db.get_bind())
    return result
