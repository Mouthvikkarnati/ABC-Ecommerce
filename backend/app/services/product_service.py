"""Business operations for product and category queries."""

from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.repositories.product_repository import ProductRepository


class ProductService:
    """Coordinate product catalog queries and not-found handling."""

    def __init__(self, db: Session):
        """Initialize the service with a database session."""
        self.repo = ProductRepository(db)

    def get_products(self):
        """Return all products in the catalog."""
        return self.repo.get_all()

    def get_product(self, product_id: int):
        """Return a product or raise an HTTP 404 error."""
        product = self.repo.get_active_by_id(product_id)
        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found"
            )
        return product
    def search_products(self, name: str | None = None, category: str | None = None):
        """Search products using optional name and category terms."""
        return self.repo.search(name=name, category=category)

    def get_categories(self):
        """Return all product categories."""
        return self.repo.get_categories()
