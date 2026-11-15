from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)

from app.db.base import Base


class PaymentVerification(Base):
    """Store idempotent simulator results without retaining card data."""
    __tablename__ = "payment_verifications"
    __table_args__ = (
        UniqueConstraint("verification_id", name="uq_verification_id"),
        UniqueConstraint("checkout_id", name="uq_checkout_verification"),
    )

    id = Column(Integer, primary_key=True, index=True)
    verification_id = Column(String(5), nullable=False, index=True)
    checkout_id = Column(
        String(100),
        ForeignKey("checkout_attempts.idempotency_key"),
        nullable=False,
        index=True,
    )
    card_last4 = Column(String(4), nullable=False)
    status = Column(String(30), nullable=False, default="SUCCESS")
    total_amount = Column(Numeric(12, 2), nullable=False)
    transaction_id = Column(String(50), nullable=False, unique=True)
    utr_number = Column(String(50), nullable=False, unique=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    payment_timestamp = Column(DateTime(timezone=True), nullable=False)

    def __repr__(self):
        return (
            f"<PaymentVerification(verification_id={self.verification_id}, "
            f"checkout_id={self.checkout_id}, status={self.status})>"
        )
