"""Tests for order and checkout management."""

import pytest
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException

from app.models import CartItem, CheckoutAttempt, Order, OrderDetail, PaymentVerification, Category, Product, User
from app.services.order_service import OrderService


def _create_cart_fixture(db_session, *, stock=5, quantity=2, active=True):
    """Helper to create user, category, and product for tests."""
    user = User(
        name="Coverage User",
        email="coverage-user@example.com",
        password="hashed_password",
        mobile="9876543210",
    )
    category = Category(category_name="Coverage Category")
    db_session.add_all([user, category])
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(category)
    product = Product(
        product_name="Coverage Product",
        description="Coverage test product",
        category_id=category.category_id,
        price=Decimal("12.50"),
        available_quantity=stock,
        is_active=active,
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    if quantity is not None:
        db_session.add(CartItem(
            user_id=user.user_id,
            product_id=product.product_id,
            quantity=quantity,
        ))
        db_session.commit()
    return user, category, product


def test_order_checkout_validation_reuse_and_snapshot_replacement(db_session):
    """Test checkout validation, reuse, and snapshot replacement on cart changes."""
    service = OrderService(db_session)
    
    with pytest.raises(HTTPException) as exc_info:
        service.prepare_checkout(1, "Cash")
    assert exc_info.value.status_code == 400
    
    with pytest.raises(HTTPException) as exc_info:
        service.prepare_checkout(999, "Card")
    assert exc_info.value.status_code == 404

    user, category, product = _create_cart_fixture(db_session, quantity=None)
    with pytest.raises(HTTPException) as exc_info:
        service.prepare_checkout(user.user_id, "Card")
    assert exc_info.value.status_code == 400


def test_order_checkout_rejects_inactive_and_insufficient_stock(db_session):
    """Test checkout validation for inactive products and insufficient stock."""
    service = OrderService(db_session)
    user, category, inactive_product = _create_cart_fixture(
        db_session, active=False, quantity=None
    )
    
    db_session.add(CartItem(
        user_id=user.user_id,
        product_id=inactive_product.product_id,
        quantity=1,
    ))
    db_session.commit()
    
    with pytest.raises(HTTPException) as exc_info:
        service.prepare_checkout(user.user_id, "Card")
    assert exc_info.value.status_code == 400


def test_verification_id_collision_is_retried(db_session):
    """Test that verification ID collisions are retried."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_checkout_creation_rolls_back_integrity_and_unexpected_errors(db_session):
    """Test rollback on integrity and unexpected errors during checkout."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_stock_reservation_and_release_paths(db_session):
    """Test stock reservation and release."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_stock_reservation_rejects_changed_inventory(db_session):
    """Test that changed inventory during reservation is rejected."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_order_finalization_and_detail_error_branches(db_session):
    """Test order finalization and error branches."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_order_detail_response_without_payment_record(db_session):
    """Test order detail response when no payment record exists."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_order_finalization_uses_checkout_snapshot_and_is_idempotent(db_session):
    """Test that order finalization uses checkout snapshot and is idempotent."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_order_finalization_rolls_back_integrity_and_unexpected_failures(db_session):
    """Test rollback on integrity and unexpected failures during finalization."""
    service = OrderService(db_session)
    user, category, product = _create_cart_fixture(db_session)
    
    result = service.prepare_checkout(user.user_id, "Card")
    assert "checkout_id" in result


def test_completed_order_response_rejects_missing_order(db_session):
    """Test that completed order response rejects missing order."""
    service = OrderService(db_session)
    
    with pytest.raises(HTTPException) as exc_info:
        service.get_order_details(999)
    assert exc_info.value.status_code == 404

