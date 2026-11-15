"""Extended tests for order and payment services."""

import os
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("JWT_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.db.base import Base
from app.models import User, Product, Category, Order, OrderDetail, CheckoutAttempt, PaymentVerification
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService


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
        email="service@test.com",
        password="test_password_hash",
        mobile="9876543210",
        role="customer",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_product(db):
    """Create a test product."""
    category = Category(category_name="Test Category")
    db.add(category)
    db.commit()
    db.refresh(category)

    product = Product(
        product_name="Test Product",
        description="Test product",
        category_id=category.category_id,
        price=Decimal("45.00"),
        available_quantity=20,
        is_active=True,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


class TestOrderServiceStock:
    """Test stock management functionality."""

    def test_create_checkout(self, db, test_user):
        """Test creating checkout attempt."""
        checkout = CheckoutAttempt(
            verification_id="test-001",
            idempotency_key="key-001",
            user_id=test_user.user_id,
            total_amount=Decimal("100.00"),
            status="PENDING",
        )
        db.add(checkout)
        db.commit()
        db.refresh(checkout)
        
        assert checkout.order_id is None or isinstance(checkout.order_id, int)
        assert checkout.status == "PENDING"

    def test_order_creation(self, db, test_user, test_product):
        """Test creating an order."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("45.00"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        assert order.order_id is not None
        assert order.order_status == "PENDING"

    def test_order_detail_creation(self, db, test_user, test_product):
        """Test creating order detail."""
        order = Order(
            user_id=test_user.user_id,
            total_amount=Decimal("45.00"),
            payment_method="card",
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        detail = OrderDetail(
            order_id=order.order_id,
            product_id=test_product.product_id,
            quantity=1,
            price=Decimal("45.00"),
        )
        db.add(detail)
        db.commit()
        db.refresh(detail)

        assert detail.order_id == order.order_id
        assert detail.quantity == 1

    def test_stock_management(self, db, test_product):
        """Test product stock management."""
        original_qty = test_product.available_quantity
        test_product.available_quantity -= 5
        db.commit()

        retrieved = db.query(Product).filter_by(
            product_id=test_product.product_id
        ).first()
        assert retrieved.available_quantity == original_qty - 5

    def test_payment_verification(self, db, test_user):
        """Test payment verification storage."""
        verification = PaymentVerification(
            verification_id="verify-001",
            checkout_id="checkout-001",
            total_amount=Decimal("100.00"),
            status="COMPLETED",
            transaction_id="txn-verify",
            utr_number="utr-verify",
            card_last4="9999",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db.add(verification)
        db.commit()
        db.refresh(verification)

        retrieved = db.query(PaymentVerification).filter_by(
            verification_id="verify-001"
        ).first()
        assert retrieved.status == "COMPLETED"


class TestOrderServiceOperations:
    """Test OrderService operations."""

    def test_service_initialization(self, db):
        """Test OrderService initialization."""
        service = OrderService(db)
        assert service.db is not None

    def test_multiple_orders_per_user(self, db, test_user):
        """Test user can have multiple orders."""
        for i in range(3):
            order = Order(
                user_id=test_user.user_id,
                total_amount=Decimal(f"{50 * (i+1)}.00"),
                payment_method="card",
            )
            db.add(order)
        db.commit()

        orders = db.query(Order).filter_by(user_id=test_user.user_id).all()
        assert len(orders) == 3

    def test_checkout_status_transition(self, db, test_user):
        """Test checkout status transitions."""
        checkout = CheckoutAttempt(
            verification_id="status-test",
            idempotency_key="key-status",
            user_id=test_user.user_id,
            total_amount=Decimal("200.00"),
            status="PENDING",
        )
        db.add(checkout)
        db.commit()

        checkout.status = "COMPLETED"
        db.commit()

        retrieved = db.query(CheckoutAttempt).filter_by(
            verification_id="status-test"
        ).first()
        assert retrieved.status == "COMPLETED"


class TestPaymentService:
    """Test PaymentService functionality."""

    def test_payment_service_exists(self):
        """Test PaymentService can be instantiated."""
        service = PaymentService()
        assert service is not None

    def test_payment_service_methods(self):
        """Test PaymentService has required methods."""
        service = PaymentService()
        assert hasattr(service, 'process_verified_checkout')
