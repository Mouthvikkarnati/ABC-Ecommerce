"""Tests for cart service and repository operations."""

import pytest
from fastapi import HTTPException
from decimal import Decimal

from app.models import CartItem, Product, Category, User
from app.repositories.cart_repository import CartRepository
from app.schemas.cart_schema import CartItemRequest
from app.services.cart_service import CartService


def _create_cart_fixture(db_session, *, stock=5, quantity=2, active=True):
    """Helper to create user, category, and product for cart tests."""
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


def test_cart_service_validations_updates_removals_and_clear(
    db_session, monkeypatch
):
    """Test cart service validations, updates, removals, and clear operations."""
    # Create cart fixture inline
    user, category, product = _create_cart_fixture(db_session, quantity=None)
    service = CartService(db_session)
    
    with pytest.raises(HTTPException) as invalid_user:
        service.get_cart(999)
    assert invalid_user.value.status_code == 404

    with pytest.raises(HTTPException) as invalid_quantity:
        service.add_to_cart(user.user_id, product.product_id, 0)
    assert invalid_quantity.value.status_code == 400
    
    with pytest.raises(HTTPException) as missing_product:
        service.add_to_cart(user.user_id, 999, 1)
    assert missing_product.value.status_code == 404
    
    with pytest.raises(HTTPException) as insufficient_stock:
        service.add_to_cart(user.user_id, product.product_id, 6)
    assert insufficient_stock.value.status_code == 400

    inactive_product = Product(
        product_name="Inactive Coverage Product",
        category_id=category.category_id,
        price=Decimal("5.00"),
        available_quantity=5,
        is_active=False,
    )
    db_session.add(inactive_product)
    db_session.commit()
    with pytest.raises(HTTPException) as inactive:
        service.add_to_cart(user.user_id, inactive_product.product_id, 1)
    assert inactive.value.status_code == 404

    service.add_to_cart(user.user_id, product.product_id, 2)
    service.add_to_cart(user.user_id, product.product_id, 2)
    cart = service.get_cart(user.user_id)
    assert cart["items"][0]["quantity"] == 4
    assert cart["total_amount"] == Decimal("50.00")

    updated = service.update_cart_item(user.user_id, product.product_id, 3)
    assert updated["items"][0]["quantity"] == 3

    original_get = db_session.get

    def missing_product(model, identity):
        if model is Product:
            return None
        return original_get(model, identity)

    monkeypatch.setattr(db_session, "get", missing_product)
    with pytest.raises(HTTPException) as missing_product_update:
        service.update_cart_item(user.user_id, product.product_id, 2)
    assert missing_product_update.value.status_code == 404
    monkeypatch.setattr(db_session, "get", original_get)

    with pytest.raises(HTTPException) as invalid_update:
        service.update_cart_item(user.user_id, product.product_id, 0)
    assert invalid_update.value.status_code == 400
    with pytest.raises(HTTPException) as missing_item:
        service.update_cart_item(user.user_id, 999, 1)
    assert missing_item.value.status_code == 404
    with pytest.raises(HTTPException) as update_over_stock:
        service.update_cart_item(user.user_id, product.product_id, 6)
    assert update_over_stock.value.status_code == 400

    service.remove_from_cart(user.user_id, product.product_id)
    with pytest.raises(HTTPException) as remove_missing:
        service.remove_from_cart(user.user_id, product.product_id)
    assert remove_missing.value.status_code == 404
    
    added = service.add_multiple_items(
        user.user_id,
        [
            CartItemRequest(product_id=product.product_id, quantity=1),
            CartItemRequest(product_id=product.product_id, quantity=1),
        ],
    )
    assert added["items"][0]["quantity"] == 2
    service.add_multiple_items(
        user.user_id,
        [CartItemRequest(product_id=product.product_id, quantity=1)],
    )
    with pytest.raises(HTTPException) as bulk_missing_product:
        service.add_multiple_items(
            user.user_id,
            [CartItemRequest(product_id=999, quantity=1)],
        )
    assert bulk_missing_product.value.status_code == 404
    with pytest.raises(HTTPException) as bulk_over_stock:
        service.add_multiple_items(
            user.user_id,
            [CartItemRequest(product_id=product.product_id, quantity=6)],
        )
    assert bulk_over_stock.value.status_code == 400

    assert service.clear_cart(user.user_id) == {"message": "Cart cleared successfully"}
    assert service.get_cart(user.user_id)["items"] == []


def test_cart_repository_reads_and_clear(db_session):
    """Test cart repository create, read, and clear operations."""
    user, _category, product = _create_cart_fixture(db_session, quantity=None)
    repository = CartRepository(db_session)
    
    item = CartItem(
        user_id=user.user_id,
        product_id=product.product_id,
        quantity=1,
    )
    created = repository.create(item)
    assert repository.get_by_id(created.cart_item_id).cart_item_id == created.cart_item_id
    assert repository.get_user_product(user.user_id, product.product_id) is created
    assert len(repository.get_by_user(user.user_id)) == 1
    
    repository.clear_user_cart(user.user_id)
    assert repository.get_by_user(user.user_id) == []
    assert repository.get_by_id(created.cart_item_id) is None

