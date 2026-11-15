"""Snapshot of products and prices for one checkout attempt."""

from sqlalchemy import ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy import Column

from app.db.base import Base


class CheckoutItem(Base):
    __tablename__ = "checkout_items"
    __table_args__ = (
        UniqueConstraint(
            "checkout_attempt_id", "product_id",
            name="uq_checkout_item_product",
        ),
    )

    id = Column(Integer, primary_key=True)
    checkout_attempt_id = Column(
        Integer, ForeignKey("checkout_attempts.id"), nullable=False, index=True
    )
    product_id = Column(
        Integer, ForeignKey("products.product_id"), nullable=False
    )
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)

    checkout_attempt = relationship("CheckoutAttempt", back_populates="items")