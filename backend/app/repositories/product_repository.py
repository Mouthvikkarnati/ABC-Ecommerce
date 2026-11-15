"""Database queries for products and categories."""

from itertools import product

from sqlalchemy import select,func
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.product import Product


class ProductRepository:
    """Read and persist product catalog records."""

    def __init__(self, db: Session):
        """Keep the session used by repository operations."""
        self.db = db

    def get_all(self) -> list[Product]:
        query = select(Product).where(Product.is_active.is_(True))
        """Return every product in the catalog."""
        return list(self.db.scalars(query).all())

    def get_by_id(self, product_id: int) -> Product | None:
        """Return a product by primary key, if present."""
        return self.db.get(Product, product_id)

    def get_active_by_id(self, product_id: int) :
        query = select(Product).where(
            Product.product_id == product_id,
            Product.is_active.is_(True)
        )
        return self.db.scalar(query)

    def get_by_name(self, name: str):
        query = select(Product).where(func.lower(Product.product_name) == name.lower())
        return self.db.scalar(query)

    def search(
        self,
        name: str | None = None,
        category: str | None = None
    ) -> list[Product]:
        """Filter products by optional name and category terms."""
        query = select(Product).join(Category).where(Product.is_active.is_(True))

        if name:
            query = query.where(
                Product.product_name.ilike(f"%{name}%")
            )

        if category:
            query = query.where(
                Category.category_name.ilike(f"%{category}%")
            )

        return list(self.db.scalars(query).all())

    def get_categories(self) -> list[Category]:
        """Return every product category."""
        return list(self.db.scalars(select(Category)).all())

    def get_category_by_id(self, category_id: int):
        return self.db.get(Category, category_id)

    def get_category_by_name(self, name: str) :
        query = select(Category).where(func.lower(Category.category_name) == name.lower())
        return self.db.scalar(query)

    def get_products_by_category_id(self, category_id: int) :
        query=select(Product).where(
            Product.category_id == category_id,
        )
        return list(self.db.scalars(query).all())

    def create(self, product: Product) :
       return self.save(product)

    def save(self, entity):
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def delete_category(self, category: Category):
        self.db.delete(category)
        self.db.commit()
