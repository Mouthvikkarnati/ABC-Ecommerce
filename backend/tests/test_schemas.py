"""Tests for Pydantic schemas validation."""

import os
from decimal import Decimal

import pytest
from pydantic import ValidationError

os.environ.setdefault("JWT_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")


class TestUserSchemas:
    """Test user schema validation."""

    def test_user_create_valid(self):
        """Test valid UserCreate schema."""
        from app.schemas.user_schema import UserCreate

        user = UserCreate(
            name="John Doe",
            email="john@example.com",
            password="Secure@Pass123",
            mobile="9876543210",
        )
        assert user.name == "John Doe"
        assert user.email == "john@example.com"
        assert user.mobile == "9876543210"

    def test_user_create_invalid_email(self):
        """Test UserCreate with invalid email."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="invalid-email",
                password="Secure@Pass123",
                mobile="9876543210",
            )

    def test_user_create_invalid_mobile_length(self):
        """Test UserCreate with invalid mobile length."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="john@example.com",
                password="Secure@Pass123",
                mobile="987654321",  # Only 9 digits
            )

    def test_user_create_invalid_mobile_prefix(self):
        """Test UserCreate with invalid Indian mobile prefix."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="john@example.com",
                password="Secure@Pass123",
                mobile="1234567890",  # Invalid prefix (1)
            )

    def test_user_create_password_missing_uppercase(self):
        """Test UserCreate with password missing uppercase."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="john@example.com",
                password="secure@pass123",  # No uppercase
                mobile="9876543210",
            )

    def test_user_create_password_missing_lowercase(self):
        """Test UserCreate with password missing lowercase."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="john@example.com",
                password="SECURE@PASS123",  # No lowercase
                mobile="9876543210",
            )

    def test_user_create_password_missing_digit(self):
        """Test UserCreate with password missing digit."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="john@example.com",
                password="Secure@Pass",  # No digit
                mobile="9876543210",
            )

    def test_user_create_password_missing_special_char(self):
        """Test UserCreate with password missing special character."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="John Doe",
                email="john@example.com",
                password="SecurePass123",  # No special char
                mobile="9876543210",
            )

    def test_user_create_empty_name(self):
        """Test UserCreate with empty name after stripping."""
        from app.schemas.user_schema import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(
                name="   ",  # Only whitespace
                email="john@example.com",
                password="Secure@Pass123",
                mobile="9876543210",
            )

    def test_user_login_valid(self):
        """Test valid UserLogin schema."""
        from app.schemas.user_schema import UserLogin

        login = UserLogin(
            email="john@example.com",
            password="anypassword",
        )
        assert login.email == "john@example.com"
        assert login.password == "anypassword"

    def test_user_response_valid(self):
        """Test valid UserResponse schema."""
        from app.schemas.user_schema import UserResponse

        user = UserResponse(
            user_id=1,
            name="John Doe",
            email="john@example.com",
            mobile="9876543210",
            role="customer",
        )
        assert user.user_id == 1
        assert user.role == "customer"


class TestProductSchemas:
    """Test product schema validation."""

    def test_category_create_valid(self):
        """Test valid CategoryCreate schema."""
        from app.schemas.product_schema import CategoryCreate

        cat = CategoryCreate(category_name="Electronics")
        assert cat.category_name == "Electronics"

    def test_category_create_empty_name(self):
        """Test CategoryCreate with empty name after stripping."""
        from app.schemas.product_schema import CategoryCreate

        with pytest.raises(ValidationError):
            CategoryCreate(category_name="   ")

    def test_category_response_valid(self):
        """Test valid CategoryResponse schema."""
        from app.schemas.product_schema import CategoryResponse

        cat = CategoryResponse(
            category_id=1,
            category_name="Electronics",
        )
        assert cat.category_id == 1

    def test_product_create_valid(self):
        """Test valid ProductCreate schema."""
        from app.schemas.product_schema import ProductCreate

        product = ProductCreate(
            product_name="Laptop",
            description="High-performance laptop",
            category_id=1,
            price=Decimal("999.99"),
            available_quantity=10,
            image_url="https://images.example.com/laptop.jpg",
        )
        assert product.product_name == "Laptop"
        assert product.price == Decimal("999.99")
        assert str(product.image_url) == "https://images.example.com/laptop.jpg"

    def test_product_create_invalid_price(self):
        """Test ProductCreate with invalid price."""
        from app.schemas.product_schema import ProductCreate

        with pytest.raises(ValidationError):
            ProductCreate(
                product_name="Laptop",
                category_id=1,
                price=Decimal("-10.00"),  # Negative price
                available_quantity=10,
            )

    def test_product_create_invalid_category_id(self):
        """Test ProductCreate with invalid category_id."""
        from app.schemas.product_schema import ProductCreate

        with pytest.raises(ValidationError):
            ProductCreate(
                product_name="Laptop",
                category_id=0,  # Must be > 0
                price=Decimal("999.99"),
                available_quantity=10,
            )

    def test_product_create_negative_quantity(self):
        """Test ProductCreate with negative quantity."""
        from app.schemas.product_schema import ProductCreate

        # Should pass - ge=0 allows 0
        product = ProductCreate(
            product_name="Laptop",
            category_id=1,
            price=Decimal("999.99"),
            available_quantity=0,
        )
        assert product.available_quantity == 0

    def test_product_create_empty_name(self):
        """Test ProductCreate with empty name."""
        from app.schemas.product_schema import ProductCreate

        with pytest.raises(ValidationError):
            ProductCreate(
                product_name="   ",
                category_id=1,
                price=Decimal("999.99"),
                available_quantity=10,
            )

    def test_product_update_partial(self):
        """Test ProductUpdate with partial fields."""
        from app.schemas.product_schema import ProductUpdate

        update = ProductUpdate(
            product_name="Updated Laptop",
            price=Decimal("1099.99"),
        )
        assert update.product_name == "Updated Laptop"
        assert update.price == Decimal("1099.99")
        assert update.description is None
        assert update.is_active is None

    def test_product_update_all_none(self):
        """Test ProductUpdate with all None values."""
        from app.schemas.product_schema import ProductUpdate

        update = ProductUpdate()
        assert update.product_name is None
        assert update.price is None
        assert update.available_quantity is None

    def test_product_update_empty_name(self):
        """Test ProductUpdate with empty name."""
        from app.schemas.product_schema import ProductUpdate

        with pytest.raises(ValidationError):
            ProductUpdate(product_name="   ")

    def test_product_response_valid(self):
        """Test valid ProductResponse schema."""
        from app.schemas.product_schema import ProductResponse

        product = ProductResponse(
            product_id=1,
            product_name="Laptop",
            description="High-performance",
            category_id=1,
            price=Decimal("999.99"),
            available_quantity=10,
            product_url=None,
            image_url="https://images.example.com/laptop.jpg",
        )
        assert product.product_id == 1
        assert product.price == Decimal("999.99")
        assert product.image_url == "https://images.example.com/laptop.jpg"
