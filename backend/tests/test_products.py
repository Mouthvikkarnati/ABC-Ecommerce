"""Tests for product and category management."""

import time

import jwt
import pytest
from decimal import Decimal

from app.models import Category, Product, User, CartItem
from app.repositories.product_repository import ProductRepository
from app.schemas.product_schema import ProductResponse

TEST_JWT_SECRET = "tests-only-signing-key-not-for-production"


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


def test_category_model_stores_and_retrieves_name(db_session):
    """Test that categories can be created and retrieved."""
    category = Category(category_name="Electronics")
    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)
    
    assert category.category_id is not None
    assert category.category_name == "Electronics"
    
    # Fetch from database to verify persistence
    fetched = db_session.query(Category).filter_by(category_id=category.category_id).one()
    assert fetched.category_name == "Electronics"


def test_product_repository_queries_and_operations(db_session):
    """Test product repository queries and basic operations."""
    user, category, product = _create_cart_fixture(db_session)
    
    repo = ProductRepository(db_session)
    
    # Test fetching product by ID
    fetched = repo.get_by_id(product.product_id)
    assert fetched is not None
    assert fetched.product_name == "Coverage Product"
    
    # Test product is active
    assert fetched.is_active is True
    
    # Test getting products by category
    products_in_category = repo.get_products_by_category_id(category.category_id)
    assert len(products_in_category) >= 1
    assert product in products_in_category
    
    # Test getting all categories
    categories = repo.get_categories()
    assert len(categories) >= 1
    assert category in categories


def test_product_response_includes_stored_image_url():
    """Public product responses expose the persisted image URL."""
    product = Product(
        product_id=1,
        product_name="Image Product",
        description="Product with an image",
        category_id=1,
        price=Decimal("12.50"),
        available_quantity=5,
        image_url="https://images.example.com/product.jpg",
    )

    response = ProductResponse.model_validate(product)

    assert response.image_url == "https://images.example.com/product.jpg"

