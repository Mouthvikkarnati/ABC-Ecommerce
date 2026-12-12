"""SQLAlchemy model for registered customer accounts."""

# Declarative models expose data through mapped attributes rather than methods.
# pylint: disable=too-few-public-methods
from sqlalchemy import Boolean, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    """Store a customer's contact details and password hash."""

    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    mobile: Mapped[str] = mapped_column(String(10), nullable=False)

    role: Mapped[str] = mapped_column(String(20),default="customer",server_default="customer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    auth_version: Mapped[int] = mapped_column(default=0, server_default="0", nullable=False)

    cart_items = relationship(
        "CartItem", back_populates="user",
        cascade="all, delete-orphan"
    )
    orders = relationship("Order", back_populates="user")
