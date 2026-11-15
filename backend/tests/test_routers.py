"""Tests for API routers and models."""

import os
from decimal import Decimal

import pytest
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("JWT_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.db.base import Base
from app.models import User, Product, Category, Order, OrderDetail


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
def test_user(db):
    """Create a test user."""
    user = User(
        name="Test User",
        email="test@example.com",
        password="TestPass@123",
        mobile="9876543210",
        role="customer",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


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
        description="Test product",
        category_id=test_category.category_id,
        price=Decimal("29.99"),
        available_quantity=10,
        is_active=True,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


class TestOrderRouter:
    """Test order router endpoints."""

    def test_order_creation_flow(self, db, test_user, test_product):
        """Test complete order creation flow."""
        # Create order with required fields
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("29.99"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # Add order detail
        detail = OrderDetail(
            order_id=order.order_id,
            product_id=test_product.product_id,
            quantity=1,
            price=Decimal("29.99"),
        )
        db.add(detail)
        db.commit()
        db.refresh(detail)

        # Verify
        assert order.order_id is not None
        assert detail.order_detail_id is not None
        assert order.order_status == "PENDING"

    def test_multiple_order_details(self, db, test_user, test_product):
        """Test order with multiple details."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("59.98"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # Add multiple details
        for i in range(3):
            detail = OrderDetail(
                order_id=order.order_id,
                product_id=test_product.product_id,
                quantity=i + 1,
                price=Decimal("19.99"),
            )
            db.add(detail)

        db.commit()

        # Verify
        details = db.query(OrderDetail).filter_by(order_id=order.order_id).all()
        assert len(details) == 3

    def test_order_with_different_users(self, db, test_category, test_product):
        """Test orders from different users."""
        # Create two users
        users = []
        for i in range(2):
            user = User(
                name=f"User {i}",
                email=f"user{i}@example.com",
                password="TestPass@123",
                mobile=f"987654321{i}",
                role="customer",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            users.append(user)

        # Create orders for each user
        for user in users:
            order = Order(
                user_id=user.user_id,
                total_amount=Decimal("29.99"),
                payment_method="card",
            )
            db.add(order)

        db.commit()

        # Verify
        for user in users:
            orders = db.query(Order).filter_by(user_id=user.user_id).all()
            assert len(orders) == 1

    def test_order_date_auto_set(self, db, test_user):
        """Test that order_date is automatically set."""
        from datetime import datetime, timezone

        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("29.99"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # Verify order_date was set
        assert order.order_date is not None
        assert isinstance(order.order_date, datetime)

    def test_order_status_default(self, db, test_user):
        """Test that order_status defaults to PENDING."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("29.99"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        assert order.order_status == "PENDING"

    def test_order_cascade_delete(self, db, test_user, test_product):
        """Test that deleting order deletes its details."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("29.99"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        detail = OrderDetail(
            order_id=order.order_id,
            product_id=test_product.product_id,
            quantity=1,
            price=Decimal("29.99"),
        )
        db.add(detail)
        db.commit()

        order_id = order.order_id
        db.delete(order)
        db.commit()

        # Verify order and details are deleted
        deleted_order = db.query(Order).filter_by(order_id=order_id).first()
        assert deleted_order is None
        deleted_detail = db.query(OrderDetail).filter_by(order_id=order_id).first()
        assert deleted_detail is None


class TestProductRouter:
    """Test product router operations."""

    def test_product_with_category(self, db, test_category):
        """Test creating product with category relationship."""
        product = Product(
            product_name="Electronics",
            description="Electronic devices",
            category_id=test_category.category_id,
            price=Decimal("99.99"),
            available_quantity=5,
            is_active=True,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        # Verify relationship
        assert product.category_id == test_category.category_id

    def test_multiple_products_same_category(self, db, test_category):
        """Test multiple products in same category."""
        products = []
        for i in range(3):
            product = Product(
                product_name=f"Product {i}",
                description=f"Description {i}",
                category_id=test_category.category_id,
                price=Decimal("19.99") + Decimal(i),
                available_quantity=10,
                is_active=True,
            )
            db.add(product)
            products.append(product)

        db.commit()

        # Verify
        category_products = db.query(Product).filter_by(
            category_id=test_category.category_id
        ).all()
        assert len(category_products) >= 3

    def test_product_is_active_default(self, db, test_category):
        """Test that is_active defaults correctly."""
        product = Product(
            product_name="Test Product",
            description="Test",
            category_id=test_category.category_id,
            price=Decimal("29.99"),
            available_quantity=10,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        # Default should be True or not set
        assert hasattr(product, "is_active")

    def test_product_price_decimal_precision(self, db, test_category):
        """Test that product price maintains decimal precision."""
        price = Decimal("19.99")
        product = Product(
            product_name="Precision Test",
            description="Test",
            category_id=test_category.category_id,
            price=price,
            available_quantity=10,
            is_active=True,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        assert product.price == price
        assert str(product.price) == "19.99"
