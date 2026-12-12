"""Durable outbox for customer-facing order lifecycle emails."""

from datetime import timedelta
import logging

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models.email_verification import CustomerEmail
from app.models.order import Order
from app.models.user import User
from app.services.email_service import EmailConfigurationError, EmailDeliveryError, send_email
from app.services.otp_service import utcnow

logger = logging.getLogger(__name__)


def queue_order_email(db: Session, order: Order, event: str) -> None:
    subjects = {"PLACED": "Order placed", "CANCELLED": "Order cancelled", "REFUNDED": "Refund completed"}
    if event not in subjects:
        raise ValueError("Unsupported customer notification event")
    user = db.get(User, order.user_id)
    if user is None:
        raise ValueError("Order customer is missing")
    if db.query(CustomerEmail).filter_by(order_id=order.order_id, event=event).first():
        return
    details = (
        "Payment is due on delivery." if order.payment_method == "COD"
        else "Your payment was processed by the test payment simulator. No real money was transferred."
    )
    if event == "CANCELLED":
        details = "Your order is cancelled. Any applicable refund will be reviewed separately."
    elif event == "REFUNDED":
        details = "Your manager has confirmed completion of the manual refund."
    db.add(CustomerEmail(
        order_id=order.order_id, event=event, recipient=user.email,
        subject=f"{subjects[event]} - #{order.order_id}",
        body=f"Hello {user.name},\n\n{subjects[event]}: #{order.order_id}\n"
             f"Order total: {order.total_amount:.2f} USD\nPayment method: {order.payment_method}\n\n"
             f"{details}\n\nThank you for shopping with ABC Online Shopping.",
        available_at=utcnow(),
    ))


def dispatch_order_emails(bind: Engine, limit: int = 20) -> None:
    for _ in range(limit):
        with Session(bind) as db:
            row = db.query(CustomerEmail).filter(
                CustomerEmail.status.in_(("QUEUED", "FAILED")),
                CustomerEmail.attempts < 5,
                CustomerEmail.available_at <= utcnow(),
            ).order_by(CustomerEmail.id).with_for_update(skip_locked=True).first()
            if row is None:
                return
            row.attempts += 1
            try:
                send_email(row.recipient, row.subject, row.body)
            except (EmailConfigurationError, EmailDeliveryError) as exc:
                row.status = "FAILED"
                row.last_error = type(exc).__name__
                row.available_at = utcnow() + timedelta(seconds=60 * 2 ** (row.attempts - 1))
                logger.error("email.order_delivery_failed", extra={"order_id": row.order_id, "email_id": row.id, "error_type": type(exc).__name__})
            else:
                row.status = "SENT"
                row.sent_at = utcnow()
                row.last_error = None
                logger.info("email.order_accepted", extra={"order_id": row.order_id, "email_id": row.id})
            db.commit()


if __name__ == "__main__":
    from app.db.session import engine

    dispatch_order_emails(engine)
