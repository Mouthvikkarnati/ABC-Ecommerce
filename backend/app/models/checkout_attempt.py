from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

class CheckoutAttempt(Base):
    __tablename__ = "checkout_attempts"

   

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer,ForeignKey("users.user_id"), nullable=False)

    order_id = Column(Integer, ForeignKey("orders.order_id"), nullable=True)
    idempotency_key = Column(String(100), nullable=False, unique=True)  
    verification_id = Column(String(5), nullable=True)
    payment_method = Column(String(10), nullable=False, default="Card", server_default="Card")
    status = Column(
        String(50), nullable=False, default="AWAITING_PAYMENT",
        server_default="AWAITING_PAYMENT",
    )
    total_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    stock_reserved = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at = Column(DateTime(timezone=True), default=lambda:datetime.now(timezone.utc), nullable=False)

    items = relationship(
        "CheckoutItem", back_populates="checkout_attempt",
        cascade="all, delete-orphan", order_by="CheckoutItem.id",
    )

    __table_args__ = (
        Index(
            "uq_checkout_attempt_verification_id",
            "verification_id",
            unique=True,
        ),
        Index(
            "uq_checkout_active_user",
            "user_id",
            unique=True,
            postgresql_where=text(
                "status IN ('AWAITING_PAYMENT','PAYMENT_PENDING','FINALIZING')"
            ),
            sqlite_where=text(
                "status IN ('AWAITING_PAYMENT','PAYMENT_PENDING','FINALIZING')"
            ),
        ),
        )
