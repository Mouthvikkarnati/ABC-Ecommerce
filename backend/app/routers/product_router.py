"""HTTP endpoints for product catalog and category queries."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.product_schema import CategoryResponse, ProductResponse

from app.services.product_service import ProductService
router = APIRouter()


@router.get("/products", response_model=list[ProductResponse])
def get_products(db: Session = Depends(get_db)):
    """Return all products in the catalog."""
    return ProductService(db).get_products()


@router.get("/products/search", response_model=list[ProductResponse])
def search_products(
    name: str | None = Query(None),
    category: str | None = Query(None),
    db: Session = Depends(get_db)
):
    """Search products by optional name and category."""
    return ProductService(db).search_products(name, category)


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Return a product by its identifier."""
    return ProductService(db).get_product(product_id)


@router.get("/categories", response_model=list[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    """Return all product categories."""
    return ProductService(db).get_categories()
