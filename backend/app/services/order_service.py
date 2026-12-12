"""Business operations for checkout and order retrieval."""

from datetime import datetime, timezone
from decimal import Decimal
import logging
import secrets

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.checkout_attempt import CheckoutAttempt
from app.models.checkout_item import CheckoutItem
from app.models.user import User
from app.models.product import Product
from app.models.cart import CartItem
from app.models.order import Order, OrderDetail
from app.models.payment import Payment
from app.models.payment_verification import PaymentVerification
from app.repositories.order_repository import OrderRepository
from app.schemas.payment_schema import BillingAddress
from app.services.fulfillment_service import get_delivery_status, order_eligibility
from app.services.notifications_service import queue_order_email
from uuid import uuid4
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)


class OrderService:
    """Coordinate checkout transactions and order queries."""

    def __init__(self, db: Session):
        """Initialize the service with a database session."""
        self.db = db
        self.repo = OrderRepository(db)

    def prepare_checkout(self, user_id: int, payment_method: str):
        """Prepare checkout - validate cart and get total, but DON'T create order yet."""

        if payment_method not in {"Card", "UPI"}:
            raise HTTPException(
                status_code=400,
                detail="Only Card and UPI payments are supported"
            )

        user = self.db.query(User).filter(User.user_id == user_id).with_for_update().first()
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")

        cart_items = list(
            self.db.scalars(
                select(CartItem).where(CartItem.user_id == user_id)
            ).all()
        )

        if not cart_items:
            raise HTTPException(
                status_code=400,
                detail="Cart is empty. Add items to your cart before checkout."
            )

        # Snapshot cart contents and current prices; payment uses this exact total.
        total = Decimal("0.00")
        item_snapshot = []
        for item in cart_items:
            product = self.db.get(Product, item.product_id)
            if product is None or not product.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="Product unavailable for purchase"
                )
            if item.quantity > product.available_quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {product.product_name}"
                )
            total += product.price * item.quantity
            item_snapshot.append((product.product_id, item.quantity, product.price))

        existing_attempt = self.db.query(CheckoutAttempt).filter(
            CheckoutAttempt.user_id == user_id,
            CheckoutAttempt.status.in_(
                {"AWAITING_PAYMENT", "PAYMENT_PENDING", "FINALIZING"}
            ),
        ).order_by(
            CheckoutAttempt.created_at.desc(),
            CheckoutAttempt.id.desc(),
        ).with_for_update().first()
        if existing_attempt:
            if existing_attempt.status in {"PAYMENT_PENDING", "FINALIZING"}:
                return self._checkout_response(existing_attempt)
            existing_snapshot = sorted(
                (item.product_id, item.quantity, Decimal(item.unit_price))
                for item in existing_attempt.items
            )
            if (
                existing_attempt.total_amount == total
                and existing_snapshot == sorted(item_snapshot)
                and existing_attempt.payment_method == payment_method
            ):
                return self._checkout_response(existing_attempt)
            existing_attempt.status = "CANCELLED"
            self.db.commit()

        checkout_id = f"CHK_{uuid4().hex[:8].upper()}"
        verification_id = self._new_verification_id()
        attempt = CheckoutAttempt(
            user_id=user_id,
            idempotency_key=checkout_id,
            verification_id=verification_id,
            status="AWAITING_PAYMENT",
            payment_method=payment_method,
            total_amount=total,
        )

        try:
            self.db.add(attempt)
            self.db.flush()
            self.db.add_all([
                CheckoutItem(
                    checkout_attempt_id=attempt.id,
                    product_id=product_id,
                    quantity=quantity,
                    unit_price=unit_price,
                )
                for product_id, quantity, unit_price in item_snapshot
            ])
            self.db.commit()
            self.db.refresh(attempt)
            logger.info(
                "checkout.created",
                extra={
                    "user_id": user_id,
                    "checkout_id": checkout_id,
                    "verification_id": verification_id,
                    "amount": str(total),
                },
            )
            return self._checkout_response(attempt)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Active checkout already exists"
            )

        except Exception:
            self.db.rollback()
            raise

    def _new_verification_id(self) -> str:
        for _ in range(90000):
            verification_id = str(secrets.randbelow(90000) + 10000)
            exists = self.db.query(CheckoutAttempt.id).filter(
                CheckoutAttempt.verification_id == verification_id
            ).first()
            if not exists:
                return verification_id
        raise HTTPException(
            status_code=503,
            detail="No payment verification IDs are available",
        )

    @staticmethod
    def _checkout_response(attempt: CheckoutAttempt) -> dict:
        message = (
            "Payment is being finalized; retry using the same verification ID"
            if attempt.status in {"PAYMENT_PENDING", "FINALIZING"}
            else "Submit payment details to process this checkout"
        )
        return {
            "checkout_id": attempt.idempotency_key,
            "verification_id": attempt.verification_id,
            "user_id": attempt.user_id,
            "payment_method": attempt.payment_method,
            "total_amount": float(attempt.total_amount),
            "currency": "USD",
            "status": attempt.status,
            "payment_url": "/api/payments/process",
            "message": message,
        }

    def reserve_checkout_stock(
        self,
        verification_id: str,
        user_id: int,
    ) -> CheckoutAttempt:
        attempt = self.db.query(CheckoutAttempt).filter(
            CheckoutAttempt.verification_id == verification_id,
            CheckoutAttempt.user_id == user_id,
        ).with_for_update().first()
        if not attempt:
            raise HTTPException(status_code=404, detail="Checkout not found")
        if attempt.status == "COMPLETED":
            return attempt
        if attempt.status == "PAYMENT_PENDING" and attempt.stock_reserved:
            return attempt
        if attempt.status != "AWAITING_PAYMENT":
            raise HTTPException(status_code=409, detail="Checkout is not payable")

        try:
            claimed = self.db.execute(
                update(CheckoutAttempt)
                .where(
                    CheckoutAttempt.id == attempt.id,
                    CheckoutAttempt.status == "AWAITING_PAYMENT",
                    CheckoutAttempt.stock_reserved.is_(False),
                )
                .values(status="PAYMENT_PENDING")
            )
            if claimed.rowcount != 1:
                self.db.rollback()
                attempt = self.db.query(CheckoutAttempt).filter_by(
                    id=attempt.id
                ).first()
                if (
                    attempt
                    and attempt.status == "PAYMENT_PENDING"
                    and attempt.stock_reserved
                ):
                    return attempt
                raise HTTPException(
                    status_code=409,
                    detail="Checkout is already being processed",
                )

            for item in attempt.items:
                reserved = self.db.execute(
                    update(Product)
                    .where(
                        Product.product_id == item.product_id,
                        Product.is_active.is_(True),
                        Product.available_quantity >= item.quantity,
                    )
                    .values(
                        available_quantity=(
                            Product.available_quantity - item.quantity
                        )
                    )
                )
                if reserved.rowcount != 1:
                    raise HTTPException(
                        status_code=409,
                        detail="Product stock changed; start checkout again",
                    )
            attempt.stock_reserved = True
            attempt.status = "PAYMENT_PENDING"
            self.db.commit()
            return attempt
        except Exception:
            self.db.rollback()
            raise

    def release_checkout_stock(self, verification_id: str, user_id: int) -> None:
        attempt = self.db.query(CheckoutAttempt).filter(
            CheckoutAttempt.verification_id == verification_id,
            CheckoutAttempt.user_id == user_id,
        ).with_for_update().first()
        if not attempt or not attempt.stock_reserved:
            return
        if attempt.status in {"COMPLETED", "FINALIZING"}:
            return
        try:
            released = self.db.execute(
                update(CheckoutAttempt)
                .where(
                    CheckoutAttempt.id == attempt.id,
                    CheckoutAttempt.status == "PAYMENT_PENDING",
                    CheckoutAttempt.stock_reserved.is_(True),
                )
                .values(
                    status="AWAITING_PAYMENT",
                    stock_reserved=False,
                )
            )
            if released.rowcount != 1:
                self.db.rollback()
                return
            for item in attempt.items:
                self.db.execute(
                    update(Product)
                    .where(Product.product_id == item.product_id)
                    .values(
                        available_quantity=(
                            Product.available_quantity + item.quantity
                        )
                    )
                )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def create_order_after_payment(
        self,
        checkout_id: str,
        user_id: int,
        transaction_id: str,
        utr_number: str,
        billing_address: BillingAddress | None = None,
    ):
        """Create order AFTER payment is successful."""
        
        # Get checkout attempt
        attempt = self.db.query(CheckoutAttempt).filter(
            CheckoutAttempt.idempotency_key == checkout_id,
            CheckoutAttempt.user_id == user_id
        ).first()
        
        if not attempt:
            raise HTTPException(status_code=404, detail="Checkout not found")
        if attempt.status == "COMPLETED":
            return self._completed_order_response(attempt)
        if attempt.status != "PAYMENT_PENDING" or not attempt.stock_reserved:
            raise HTTPException(status_code=409, detail="Payment is not confirmed")

        if attempt.total_amount is None:
            raise HTTPException(
                status_code=409,
                detail="Checkout amount is unavailable. Start a new checkout."
            )

        checkout_items = list(attempt.items)
        verification = self.db.query(PaymentVerification).filter(
            PaymentVerification.verification_id == attempt.verification_id,
            PaymentVerification.checkout_id == checkout_id,
            PaymentVerification.status == "SUCCESS",
        ).first()
        if not verification:
            raise HTTPException(
                status_code=409,
                detail="Payment simulator has not confirmed this payment",
            )

        try:
            finalizing = self.db.execute(
                update(CheckoutAttempt)
                .where(
                    CheckoutAttempt.id == attempt.id,
                    CheckoutAttempt.status == "PAYMENT_PENDING",
                    CheckoutAttempt.stock_reserved.is_(True),
                )
                .values(status="FINALIZING")
            )
            if finalizing.rowcount != 1:
                self.db.rollback()
                attempt = self.db.query(CheckoutAttempt).filter_by(
                    id=attempt.id
                ).first()
                if attempt and attempt.status == "COMPLETED":
                    return self._completed_order_response(attempt)
                raise HTTPException(
                    status_code=409,
                    detail="Checkout is already being finalized",
                )
            attempt.status = "FINALIZING"

            order = Order(
                user_id=user_id,
                payment_method=attempt.payment_method,
                total_amount=attempt.total_amount,
                billing_address=(
                    billing_address.model_dump() if billing_address else None
                ),
                order_status="PAID",
            )
            self.repo.create_order(order)
            details = [
                OrderDetail(
                    order_id=order.order_id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    price=item.unit_price,
                )
                for item in checkout_items
            ]
            self.repo.create_order_details(details)
            self.db.add(Payment(
                order_id=order.order_id,
                user_id=user_id,
                amount=attempt.total_amount,
                payment_status="SUCCESS",
                transaction_id=transaction_id,
                utr_number=utr_number,
                payment_date=verification.payment_timestamp,
            ))
            attempt.order_id = order.order_id
            attempt.status = "COMPLETED"
            attempt.stock_reserved = False

            for checkout_item in checkout_items:
                cart_item = self.db.query(CartItem).filter(
                    CartItem.user_id == user_id,
                    CartItem.product_id == checkout_item.product_id,
                ).with_for_update().first()
                if cart_item:
                    remaining = cart_item.quantity - checkout_item.quantity
                    if remaining > 0:
                        cart_item.quantity = remaining
                    else:
                        self.db.delete(cart_item)

            queue_order_email(self.db, order, "PLACED")
            self.db.commit()
            logger.info(
                "order.created",
                extra={
                    "user_id": user_id,
                    "order_id": order.order_id,
                    "checkout_id": checkout_id,
                    "amount": str(attempt.total_amount),
                },
            )
            return self._completed_order_response(
                attempt,
                order=order,
                verification=verification,
            )

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Order could not be finalized; retry using the same verification ID",
            )
        except Exception:
            self.db.rollback()
            raise

    def _completed_order_response(
        self,
        attempt: CheckoutAttempt,
        order: Order | None = None,
        verification: PaymentVerification | None = None,
    ) -> dict:
        if order is None and attempt.order_id is not None:
            order = self.db.get(Order, attempt.order_id)
        if verification is None and attempt.verification_id:
            verification = self.db.query(PaymentVerification).filter(
                PaymentVerification.verification_id == attempt.verification_id
            ).first()
        if order is None:
            raise HTTPException(status_code=409, detail="Completed order is missing")
        return {
            "order_id": order.order_id,
            "user_id": attempt.user_id,
            "checkout_id": attempt.idempotency_key,
            "verification_id": attempt.verification_id,
            "payment_status": "SUCCESS",
            "transaction_id": (
                verification.transaction_id if verification else None
            ),
            "utr_number": verification.utr_number if verification else None,
            "total_amount": float(attempt.total_amount),
            "card_last4": verification.card_last4 if verification else None,
            "timestamp": (
                verification.payment_timestamp.isoformat()
                if verification else None
            ),
            "message": "Order created and simulated payment successful",
        }

    def _get_order_items(self, order_id: int):
        """Build response data for the products in an order."""
        details = self.repo.get_order_details(order_id)
        items = []

        for detail in details:
            product = self.db.get(Product, detail.product_id)

            items.append({
                "order_detail_id": detail.order_detail_id,
                "product_id": detail.product_id,
                "product_name": (
                    product.product_name if product else "Product unavailable"
                ),
                "quantity": detail.quantity,
                "price": detail.price,
                "sub_total": detail.price * detail.quantity
            })

        return items

    def get_order_details(self, order_id: int):
        """Return one order and its item details."""
        order = self.repo.get_by_id(order_id)

        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        payment = self.db.query(Payment).filter(
            Payment.order_id == order_id
        ).first()

        return {
            "order_id": order.order_id,
            "user_id": order.user_id,
            "order_date": order.order_date,
            "payment_method": order.payment_method,
            "payment_status": payment.payment_status if payment else None,
            "transaction_id": payment.transaction_id if payment else None,
            "utr_number": payment.utr_number if payment else None,
            "total_amount": order.total_amount,
            "billing_address": order.billing_address,
            "delivery_status": get_delivery_status(order),
            "delivered_at": order.delivered_at,
            "cancellation_status": order.cancellation_status,
            "cancellation_review_status": order.cancellation_review_status,
            "return_status": order.return_status,
            "refund_status": order.refund_status,
            **order_eligibility(order),
            "items": self._get_order_items(order_id)
        }
