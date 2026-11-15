"""Tests for business services."""

import os
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("JWT_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.db.base import Base
from app.models import Product, Category, User


@pytest.fixture
def db():
    """Create in-memory database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def test_category(db):
    """Create a test category."""
    category = Category(category_name="Test Category")
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@pytest.fixture
def test_product(db, test_category):
    """Create a test product."""
    product = Product(
        product_name="Test Product",
        description="A test product",
        category_id=test_category.category_id,
        price=Decimal("29.99"),
        available_quantity=10,
        is_active=True,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


class TestProductService:
    """Test product service operations."""

    def test_product_service_init(self, db):
        """Test ProductService initialization."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        assert service.repo is not None

    def test_get_products(self, db, test_product):
        """Test getting all products."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        products = service.get_products()
        assert len(products) > 0
        assert any(p.product_id == test_product.product_id for p in products)

    def test_get_product_valid(self, db, test_product):
        """Test getting a valid product."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        product = service.get_product(test_product.product_id)
        assert product.product_id == test_product.product_id
        assert product.product_name == "Test Product"

    def test_get_product_not_found(self, db):
        """Test getting a non-existent product."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        with pytest.raises(HTTPException) as exc_info:
            service.get_product(9999)
        assert exc_info.value.status_code == 404

    def test_search_products_by_name(self, db, test_product):
        """Test searching products by name."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        results = service.search_products(name="Test")
        assert len(results) > 0
        assert any(p.product_id == test_product.product_id for p in results)

    def test_search_products_by_name_no_results(self, db):
        """Test searching products with no results."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        results = service.search_products(name="NonExistent")
        assert len(results) == 0

    def test_search_products_by_category(self, db, test_product, test_category):
        """Test searching products by category."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        results = service.search_products(category=test_category.category_name)
        assert len(results) > 0
        assert any(p.product_id == test_product.product_id for p in results)

    def test_search_products_both_params(self, db, test_product, test_category):
        """Test searching products with both name and category."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        results = service.search_products(
            name="Test",
            category=test_category.category_name,
        )
        assert len(results) > 0

    def test_get_categories(self, db, test_category):
        """Test getting all categories."""
        from app.services.product_service import ProductService

        service = ProductService(db)
        categories = service.get_categories()
        assert len(categories) > 0
        assert any(c.category_id == test_category.category_id for c in categories)

    def test_get_product_inactive(self, db, test_category):
        """Test getting an inactive product returns 404."""
        from app.services.product_service import ProductService

        # Create inactive product
        product = Product(
            product_name="Inactive Product",
            description="An inactive product",
            category_id=test_category.category_id,
            price=Decimal("19.99"),
            available_quantity=5,
            is_active=False,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        service = ProductService(db)
        with pytest.raises(HTTPException) as exc_info:
            service.get_product(product.product_id)
        assert exc_info.value.status_code == 404
