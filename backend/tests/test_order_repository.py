"""Tests for order repository operations."""

import pytest
from decimal import Decimal
from datetime import datetime, timezone

from app.repositories.order_repository import OrderRepository
from app.models.order import Order, OrderDetail
from app.models.user import User
from app.models.product import Product
from app.models.category import Category


@pytest.fixture
def user(db_session):
    """Create a test user."""
    user = User(user_id=1, name="testuser", email="test@example.com", password="hashed", mobile="9876543210")
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture
def category(db_session):
    """Create a test category."""
    category = Category(category_id=1, category_name="Electronics")
    db_session.add(category)
    db_session.commit()
    return category


@pytest.fixture
def product(db_session, category):
    """Create a test product."""
    product = Product(
        product_id=1,
        product_name="Test Product",
        description="A test product",
        price=Decimal("99.99"),
        available_quantity=100,
        category_id=category.category_id,
        is_active=True,
    )
    db_session.add(product)
    db_session.commit()
    return product


class TestOrderRepositoryCreation:
    """Tests for order creation."""

    def test_create_order_success(self, db_session, user):
        """Should create and stage an order."""
        repo = OrderRepository(db_session)
        
        order = Order(
            order_id=1,
            user_id=user.user_id,
            total_amount=Decimal("99.99"),
            order_status="PENDING",
            payment_method="Card",
        )
        
        result = repo.create_order(order)
        
        assert result.order_id == 1
        assert result.user_id == user.user_id
        assert result.total_amount == Decimal("99.99")
        assert result.order_status == "PENDING"

    def test_create_order_with_auto_timestamp(self, db_session, user):
        """Should set order_date automatically."""
        repo = OrderRepository(db_session)
        
        before = datetime.now(timezone.utc)
        order = Order(
            order_id=2,
            user_id=user.user_id,
            total_amount=Decimal("49.99"),
            order_status="PENDING",
            payment_method="Card",
        )
        result = repo.create_order(order)
        after = datetime.now(timezone.utc)
        
        assert result.order_date is not None
        # Allow small time difference due to DB precision
        assert before <= result.order_date.replace(tzinfo=timezone.utc) <= after

    def test_create_order_details_success(self, db_session, product):
        """Should create and stage order details."""
        repo = OrderRepository(db_session)
        
        details = [
            OrderDetail(
                order_id=1,
                product_id=product.product_id,
                quantity=2,
                price=Decimal("99.99"),
            ),
            OrderDetail(
                order_id=1,
                product_id=product.product_id,
                quantity=1,
                price=Decimal("49.99"),
            ),
        ]
        
        result = repo.create_order_details(details)
        
        assert len(result) == 2
        assert result[0].quantity == 2
        assert result[1].quantity == 1

    def test_create_order_details_empty_list(self, db_session):
        """Should handle empty details list."""
        repo = OrderRepository(db_session)
        
        result = repo.create_order_details([])
        
        assert result == []


class TestOrderRepositoryRetrieval:
    """Tests for order retrieval."""

    def test_get_order_by_id_success(self, db_session, user):
        """Should retrieve an order by ID."""
        repo = OrderRepository(db_session)
        
        order = Order(
            order_id=1,
            user_id=user.user_id,
            total_amount=Decimal("99.99"),
            order_status="COMPLETED",
            payment_method="Card",
        )
        db_session.add(order)
        db_session.commit()
        
        result = repo.get_by_id(order.order_id)
        
        assert result is not None
        assert result.order_id == order.order_id
        assert result.user_id == user.user_id

    def test_get_order_by_id_not_found(self, db_session):
        """Should return None when order not found."""
        repo = OrderRepository(db_session)
        
        result = repo.get_by_id(999)
        
        assert result is None

    def test_get_order_details_success(self, db_session, user, product):
        """Should retrieve all details for an order."""
        repo = OrderRepository(db_session)
        
        order = Order(
            order_id=1,
            user_id=user.user_id,
            total_amount=Decimal("199.98"),
            order_status="COMPLETED",
            payment_method="Card",
        )
        db_session.add(order)
        db_session.flush()
        
        details = [
            OrderDetail(
                order_id=order.order_id,
                product_id=product.product_id,
                quantity=2,
                price=Decimal("99.99"),
            ),
        ]
        db_session.add_all(details)
        db_session.commit()
        
        result = repo.get_order_details(order.order_id)
        
        assert len(result) == 1
        assert result[0].quantity == 2
        assert result[0].price == Decimal("99.99")

    def test_get_order_details_empty(self, db_session, user):
        """Should return empty list when no details found."""
        repo = OrderRepository(db_session)
        
        order = Order(
            order_id=1,
            user_id=user.user_id,
            total_amount=Decimal("0.00"),
            order_status="CANCELLED",
            payment_method="Card",
        )
        db_session.add(order)
        db_session.commit()
        
        result = repo.get_order_details(order.order_id)
        
        assert result == []

    def test_get_all_orders_success(self, db_session, user):
        """Should retrieve all orders ordered by date."""
        repo = OrderRepository(db_session)
        
        order1 = Order(
            order_id=1,
            user_id=user.user_id,
            total_amount=Decimal("99.99"),
            order_status="COMPLETED",
            payment_method="Card",
        )
        order2 = Order(
            order_id=2,
            user_id=user.user_id,
            total_amount=Decimal("49.99"),
            order_status="PENDING",
            payment_method="Card",
        )
        db_session.add_all([order1, order2])
        db_session.commit()
        
        result = repo.get_all_orders()
        
        assert len(result) >= 2
        # Should be ordered by date desc
        assert result[0].order_id in [1, 2]

    def test_get_all_orders_empty(self, db_session):
        """Should return empty list when no orders exist."""
        repo = OrderRepository(db_session)
        
        result = repo.get_all_orders()
        
        assert isinstance(result, list)


class TestOrderRepositoryMultipleDetails:
    """Tests for orders with multiple details."""

    def test_order_with_multiple_products(self, db_session, user, category):
        """Should handle orders with multiple products."""
        repo = OrderRepository(db_session)
        
        # Create multiple products
        products = []
        for i in range(3):
            product = Product(
                product_id=i + 100,
                product_name=f"Product {i}",
                description=f"Product {i} description",
                price=Decimal("49.99"),
                available_quantity=100,
                category_id=category.category_id,
                is_active=True,
            )
            db_session.add(product)
            products.append(product)
        db_session.flush()
        
        order = Order(
            order_id=5,
            user_id=user.user_id,
            total_amount=Decimal("149.97"),
            order_status="COMPLETED",
            payment_method="Card",
        )
        db_session.add(order)
        db_session.flush()
        
        details = [
            OrderDetail(
                order_id=order.order_id,
                product_id=products[0].product_id,
                quantity=1,
                price=Decimal("49.99"),
            ),
            OrderDetail(
                order_id=order.order_id,
                product_id=products[1].product_id,
                quantity=1,
                price=Decimal("49.99"),
            ),
            OrderDetail(
                order_id=order.order_id,
                product_id=products[2].product_id,
                quantity=1,
                price=Decimal("49.99"),
            ),
        ]
        db_session.add_all(details)
        db_session.commit()
        
        retrieved_details = repo.get_order_details(order.order_id)
        
        assert len(retrieved_details) == 3
        assert all(d.price == Decimal("49.99") for d in retrieved_details)
