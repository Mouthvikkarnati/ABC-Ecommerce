"""SQLAlchemy models for orders and their line items."""

# Declarative models expose data through mapped attributes rather than methods.
# pylint: disable=too-few-public-methods
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Order(Base):
    """Represent a completed purchase made by a user."""

    __tablename__ = "orders"

    order_id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"), nullable=False
    )
    order_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    payment_method: Mapped[str] = mapped_column(
        String(10), nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
    billing_address: Mapped[dict[str, str] | None] = mapped_column(
        JSON, nullable=True
    )
    order_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING",server_default="PENDING"
    )
    delivery_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="PENDING", server_default="UNKNOWN"
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_status: Mapped[str | None] = mapped_column(String(24))
    cancellation_review_status: Mapped[str | None] = mapped_column(String(24))
    return_status: Mapped[str | None] = mapped_column(String(24))
    refund_status: Mapped[str | None] = mapped_column(String(24))

    user = relationship("User", back_populates="orders")
    details = relationship(
        "OrderDetail",
        back_populates="order",
        cascade="all, delete-orphan"
    )


class OrderDecision(Base):
    """Immutable manager decisions about customer requests and refunds."""

    __tablename__ = "order_decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.order_id"), nullable=False)
    manager_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class OrderDetail(Base):
    """Represent one product and quantity within an order."""

    __tablename__ = "order_details"

    order_detail_id: Mapped[int] = mapped_column(
        primary_key=True, index=True
    )
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.order_id"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.product_id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(nullable=False)
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )

    order = relationship("Order", back_populates="details")
    product = relationship("Product", back_populates="order_details")
