"""Comprehensive tests for OrderService methods."""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock
from fastapi import HTTPException

from app.models.checkout_attempt import CheckoutAttempt
from app.models.checkout_item import CheckoutItem
from app.models.order import Order, OrderDetail
from app.models.user import User
from app.models.product import Product
from app.models.category import Category
from app.models.cart import CartItem
from app.services.order_service import OrderService


@pytest.fixture
def user(db_session):
    """Create a test user."""
    user = User(
        user_id=1,
        name="testuser",
        email="test@example.com",
        password="hashed",
        mobile="9876543210"
    )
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


class TestOrderServiceCheckoutPreparation:
    """Tests for checkout preparation."""

    def test_prepare_checkout_unsupported_payment_method(self, db_session, user):
        """Should reject unsupported payment methods."""
        service = OrderService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            service.prepare_checkout(user.user_id, "PayPal")
        
        assert exc_info.value.status_code == 400
        assert "Only Card and UPI payments" in exc_info.value.detail

    def test_prepare_checkout_user_not_found(self, db_session):
        """Should raise 404 when user not found."""
        service = OrderService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            service.prepare_checkout(999, "Card")
        
        assert exc_info.value.status_code == 404
        assert "User not found" in exc_info.value.detail

    def test_prepare_checkout_empty_cart(self, db_session, user):
        """Should raise 400 when cart is empty."""
        service = OrderService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            service.prepare_checkout(user.user_id, "Card")
        
        assert exc_info.value.status_code == 400
        assert "Cart is empty" in exc_info.value.detail

    def test_prepare_checkout_inactive_product(self, db_session, user, category):
        """Should raise 400 when product is inactive."""
        service = OrderService(db_session)
        
        product = Product(
            product_id=2,
            product_name="Inactive Product",
            description="An inactive product",
            price=Decimal("99.99"),
            available_quantity=100,
            category_id=category.category_id,
            is_active=False,
        )
        db_session.add(product)
        db_session.flush()
        
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=1,
        )
        db_session.add(cart_item)
        db_session.commit()

        with pytest.raises(HTTPException) as exc_info:
            service.prepare_checkout(user.user_id, "Card")
        
        assert exc_info.value.status_code == 400
        assert "Product unavailable" in exc_info.value.detail

    def test_prepare_checkout_insufficient_stock(self, db_session, user, product):
        """Should raise 400 when insufficient stock."""
        service = OrderService(db_session)
        
        product.available_quantity = 5
        db_session.commit()
        
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=10,  # More than available
        )
        db_session.add(cart_item)
        db_session.commit()

        with pytest.raises(HTTPException) as exc_info:
            service.prepare_checkout(user.user_id, "Card")
        
        assert exc_info.value.status_code == 400
        assert "Insufficient stock" in exc_info.value.detail

    def test_prepare_checkout_product_not_found(self, db_session, user):
        """Should raise 400 when cart item references nonexistent product."""
        service = OrderService(db_session)
        
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=999,  # Nonexistent product
            quantity=1,
        )
        db_session.add(cart_item)
        db_session.commit()

        with pytest.raises(HTTPException) as exc_info:
            service.prepare_checkout(user.user_id, "Card")
        
        assert exc_info.value.status_code == 400
        assert "Product unavailable" in exc_info.value.detail


class TestOrderServiceCheckoutResponse:
    """Tests for checkout response generation."""

    def test_checkout_response_format(self, db_session, user, product):
        """Should return properly formatted checkout response."""
        service = OrderService(db_session)
        
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=2,
        )
        db_session.add(cart_item)
        db_session.commit()

        response = service.prepare_checkout(user.user_id, "Card")
        
        assert "checkout_id" in response
        assert "verification_id" in response
        assert "user_id" in response
        assert "total_amount" in response
        assert response["currency"] == "USD"
        assert "status" in response
        assert "payment_url" in response
        assert "message" in response

    def test_checkout_response_total_amount(self, db_session, user, product):
        """Should calculate correct total amount."""
        service = OrderService(db_session)
        
        cart_item = CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=2,
        )
        db_session.add(cart_item)
        db_session.commit()

        response = service.prepare_checkout(user.user_id, "Card")
        
        expected_total = float(product.price * 2)
        assert response["total_amount"] == expected_total


class TestOrderServiceVerificationId:
    """Tests for verification ID generation."""

    def test_verification_id_generation(self, db_session, user):
        """Should generate 5-digit verification ID."""
        service = OrderService(db_session)
        
        # Generate multiple to ensure format
        for _ in range(5):
            ver_id = service._new_verification_id()
            assert isinstance(ver_id, str)
            assert len(ver_id) == 5
            assert ver_id.isdigit()

    def test_verification_id_uniqueness(self, db_session, user):
        """Should generate unique verification IDs."""
        service = OrderService(db_session)
        
        ids = set()
        for _ in range(10):
            ver_id = service._new_verification_id()
            ids.add(ver_id)
        
        # Should have at least 8 unique IDs out of 10
        assert len(ids) >= 8


class TestOrderServiceCheckoutResponse:
    """Tests for checkout response format."""

    def test_checkout_response_awaiting_payment(self, db_session, user):
        """Should have correct message for AWAITING_PAYMENT."""
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="AWAITING_PAYMENT",
            total_amount=Decimal("99.99"),
        )
        
        response = OrderService._checkout_response(attempt)
        
        assert "Submit payment details" in response["message"]

    def test_checkout_response_payment_pending(self, db_session, user):
        """Should have correct message for PAYMENT_PENDING."""
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="PAYMENT_PENDING",
            total_amount=Decimal("99.99"),
        )
        
        response = OrderService._checkout_response(attempt)
        
        assert "being finalized" in response["message"]

    def test_checkout_response_finalizing(self, db_session, user):
        """Should have correct message for FINALIZING."""
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="FINALIZING",
            total_amount=Decimal("99.99"),
        )
        
        response = OrderService._checkout_response(attempt)
        
        assert "being finalized" in response["message"]


class TestOrderServiceStockReservation:
    """Tests for stock reservation."""

    def test_reserve_checkout_not_found(self, db_session, user):
        """Should raise 404 when checkout not found."""
        service = OrderService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            service.reserve_checkout_stock("12345", user.user_id)
        
        assert exc_info.value.status_code == 404
        assert "Checkout not found" in exc_info.value.detail

    def test_reserve_checkout_already_completed(self, db_session, user):
        """Should return attempt if already completed."""
        service = OrderService(db_session)
        
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="COMPLETED",
            total_amount=Decimal("99.99"),
            stock_reserved=True,
        )
        db_session.add(attempt)
        db_session.commit()

        result = service.reserve_checkout_stock("12345", user.user_id)
        
        assert result.status == "COMPLETED"

    def test_reserve_checkout_invalid_status(self, db_session, user):
        """Should raise 409 for invalid checkout status."""
        service = OrderService(db_session)
        
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="CANCELLED",
            total_amount=Decimal("99.99"),
        )
        db_session.add(attempt)
        db_session.commit()

        with pytest.raises(HTTPException) as exc_info:
            service.reserve_checkout_stock("12345", user.user_id)
        
        assert exc_info.value.status_code == 409
        assert "not payable" in exc_info.value.detail


class TestOrderServiceReleaseStock:
    """Tests for stock release."""

    def test_release_checkout_not_found(self, db_session, user):
        """Should handle missing checkout gracefully."""
        service = OrderService(db_session)
        
        # Should not raise exception for missing checkout
        result = service.release_checkout_stock("99999", user.user_id)
        
        assert result is None

    def test_release_checkout_not_reserved(self, db_session, user):
        """Should handle unreserved checkout."""
        service = OrderService(db_session)
        
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="AWAITING_PAYMENT",
            total_amount=Decimal("99.99"),
            stock_reserved=False,
        )
        db_session.add(attempt)
        db_session.commit()

        result = service.release_checkout_stock("12345", user.user_id)
        
        assert result is None


class TestOrderServiceOrderCreation:
    """Tests for order creation after payment."""

    def test_create_order_after_payment_success(self, db_session, user, product):
        """Should create order after successful payment."""
        from app.models.payment_verification import PaymentVerification
        
        service = OrderService(db_session)
        
        attempt = CheckoutAttempt(
            verification_id="12345",
            idempotency_key="key-123",
            user_id=user.user_id,
            status="PAYMENT_PENDING",
            total_amount=Decimal("99.99"),
            stock_reserved=True,
        )
        db_session.add(attempt)
        db_session.flush()
        
        item = CheckoutItem(
            checkout_attempt_id=attempt.id,
            product_id=product.product_id,
            quantity=1,
            unit_price=Decimal("99.99"),
        )
        db_session.add(item)
        
        verification = PaymentVerification(
            verification_id="12345",
            checkout_id="key-123",
            card_last4="1111",
            status="SUCCESS",
            total_amount=Decimal("99.99"),
            transaction_id="txn-123",
            utr_number="utr-123",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db_session.add(verification)
        db_session.commit()

        result = service.create_order_after_payment(
            checkout_id="key-123",
            user_id=user.user_id,
            transaction_id="txn-123",
            utr_number="utr-123",
        )
        
        assert result["order_id"] is not None
        assert result["transaction_id"] == "txn-123"
        assert result["utr_number"] == "utr-123"
        assert "message" in result

    def test_create_order_checkout_not_found(self, db_session, user):
        """Should handle missing checkout."""
        service = OrderService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            service.create_order_after_payment(
                checkout_id="nonexistent",
                user_id=user.user_id,
                transaction_id="txn-123",
                utr_number="utr-123",
            )
        
        assert exc_info.value.status_code == 404
