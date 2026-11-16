"""SQLAlchemy model for products offered by the store."""

# Declarative models expose data through mapped attributes rather than methods.
# pylint: disable=too-few-public-methods
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, Text,true, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Product(Base):
    """Store product details, pricing, stock, and category relationships."""

    __tablename__ = "products"

    product_id: Mapped[int] = mapped_column(primary_key=True, index=True)
    product_name: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.category_id"), nullable=False
    )
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    available_quantity: Mapped[int] = mapped_column(
        nullable=False, default=0
    )
    product_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    image_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())

    category = relationship("Category", back_populates="products")
    cart_items = relationship("CartItem", back_populates="product")
    order_details = relationship(
        "OrderDetail", back_populates="product"
    )
