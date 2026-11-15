"""Extended tests for repositories."""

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
        name="Repo Test User",
        email="repo@test.com",
        password="test_hash",
        mobile="5555555555",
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


class TestOrderRepository:
    """Test order repository operations."""

    def test_create_order(self, db, test_user, test_product):
        """Test creating an order."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("29.99"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        assert order.order_id is not None
        assert order.user_id == test_user.user_id

    def test_get_order_by_id(self, db, test_user):
        """Test retrieving order by ID."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("50.00"),
            payment_method="card",
        )
        db.add(order)
        db.commit()

        retrieved = db.query(Order).filter_by(order_id=order.order_id).first()
        assert retrieved is not None
        assert retrieved.total_amount == Decimal("50.00")

    def test_list_user_orders(self, db, test_user):
        """Test listing orders for a user."""
        for i in range(2):
            order = Order(
                user_id=test_user.user_id,
                total_amount=Decimal(f"{25 * (i+1)}.00"),
                payment_method="card",
            )
            db.add(order)
        db.commit()

        orders = db.query(Order).filter_by(user_id=test_user.user_id).all()
        assert len(orders) == 2

    def test_order_with_details(self, db, test_user, test_product):
        """Test order with order details."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("59.98"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        for qty in [1, 1]:
            detail = OrderDetail(
                order_id=order.order_id,
                product_id=test_product.product_id,
                quantity=qty,
                price=Decimal("29.99"),
            )
            db.add(detail)
        db.commit()

        details = db.query(OrderDetail).filter_by(order_id=order.order_id).all()
        assert len(details) == 2


class TestProductRepository:
    """Test product repository operations."""

    def test_create_product(self, db, test_category):
        """Test creating a product."""
        product = Product(
            product_name="New Product",
            description="A new product",
            category_id=test_category.category_id,
            price=Decimal("49.99"),
            available_quantity=20,
            is_active=True,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        assert product.product_id is not None
        assert product.product_name == "New Product"

    def test_get_product_by_id(self, db, test_product):
        """Test retrieving product by ID."""
        retrieved = db.query(Product).filter_by(
            product_id=test_product.product_id
        ).first()
        assert retrieved is not None
        assert retrieved.product_name == "Test Product"

    def test_list_products_by_category(self, db, test_category):
        """Test listing products by category."""
        products_data = [
            ("Product A", Decimal("10.00")),
            ("Product B", Decimal("20.00")),
        ]
        
        for name, price in products_data:
            product = Product(
                product_name=name,
                description=f"Description for {name}",
                category_id=test_category.category_id,
                price=price,
                available_quantity=10,
                is_active=True,
            )
            db.add(product)
        db.commit()

        products = db.query(Product).filter_by(
            category_id=test_category.category_id
        ).all()
        assert len(products) == 2

    def test_update_product_quantity(self, db, test_product):
        """Test updating product quantity."""
        original_qty = test_product.available_quantity
        test_product.available_quantity = original_qty - 5
        db.commit()

        retrieved = db.query(Product).filter_by(
            product_id=test_product.product_id
        ).first()
        assert retrieved.available_quantity == original_qty - 5

    def test_deactivate_product(self, db, test_product):
        """Test deactivating a product."""
        test_product.is_active = False
        db.commit()

        retrieved = db.query(Product).filter_by(
            product_id=test_product.product_id
        ).first()
        assert retrieved.is_active is False

    def test_filter_active_products(self, db, test_category):
        """Test filtering active products."""
        active = Product(
            product_name="Active",
            description="Active",
            category_id=test_category.category_id,
            price=Decimal("15.00"),
            available_quantity=5,
            is_active=True,
        )
        inactive = Product(
            product_name="Inactive",
            description="Inactive",
            category_id=test_category.category_id,
            price=Decimal("25.00"),
            available_quantity=0,
            is_active=False,
        )
        db.add_all([active, inactive])
        db.commit()

        active_products = db.query(Product).filter_by(is_active=True).all()
        assert all(p.is_active for p in active_products)

    def test_product_with_zero_stock(self, db, test_category):
        """Test product with zero stock."""
        product = Product(
            product_name="Out of Stock",
            description="Out of stock",
            category_id=test_category.category_id,
            price=Decimal("99.99"),
            available_quantity=0,
            is_active=True,
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        retrieved = db.query(Product).filter_by(
            product_id=product.product_id
        ).first()
        assert retrieved.available_quantity == 0
