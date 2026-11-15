from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Numeric, ForeignKey,UniqueConstraint

from sqlalchemy.orm import  relationship

from app.db.base import Base

class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint('order_id',name='uq_payment_order_id'),
    )
    Payment_id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer,ForeignKey("orders.order_id"), unique=True, nullable=False)
    user_id = Column(Integer,ForeignKey("users.user_id"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    payment_status = Column(String, nullable=False, default="pending")
    transaction_id = Column(String(50), nullable=True, unique=True)
    utr_number = Column(String(20), nullable=True, unique=True)
    payment_date = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda:datetime.now(timezone.utc))
    order = relationship("Order")
    