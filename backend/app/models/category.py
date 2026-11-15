"""SQLAlchemy model for product categories."""

# Declarative models expose data through mapped attributes rather than methods.
# pylint: disable=too-few-public-methods
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Category(Base):
    """Group products under a unique category name."""

    __tablename__ = "categories"

    category_id: Mapped[int] = mapped_column(primary_key=True, index=True)
    category_name: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )

    products = relationship("Product", back_populates="category")
