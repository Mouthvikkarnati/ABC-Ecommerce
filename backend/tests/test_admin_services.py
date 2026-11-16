"""Tests for admin service operations."""

import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.services.admin_services import AdminService
from app.models.product import Product
from app.models.category import Category
from app.schemas.product_schema import ProductCreate, ProductUpdate
from pydantic import BaseModel
from app.models import Order, User
from app.services.auth_service import AuthService


@pytest.mark.parametrize("role", ["admin", "support"])
def test_staff_orders_include_customer_identity(client, db_session, monkeypatch, role):
    monkeypatch.setattr(
        "app.services.auth_service.SECRET_KEY",
        "staff-orders-tests-only-key-not-for-production",
    )
    viewer = User(
        name="Staff Viewer", email="staff@example.com", password="hashed",
        mobile="9876543210", role=role,
    )
    customers = [
        User(name="Alice Smith", email="alice@example.com", password="private",
             mobile="9876543211"),
        User(name="Bob Smith", email="bob@example.com", password="private",
             mobile="9876543212"),
    ]
    db_session.add_all([viewer, *customers])
    db_session.flush()
    db_session.add_all([
        Order(user=customer, payment_method="Card", total_amount=Decimal("12.50"))
        for customer in customers
    ])
    db_session.commit()

    token = AuthService.create_access_token(viewer.user_id, role, viewer.email).access_token
    response = client.get(
        "/api/admin/orders",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    orders = response.json()
    assert len(orders) == 2
    for customer in customers:
        order = next(row for row in orders if row["user_id"] == customer.user_id)
        assert order["customer_name"] == customer.name
        assert order["customer_email"] == customer.email
        assert order["total_amount"] == "12.50"
        assert set(order) == {
            "order_id", "user_id", "customer_name", "customer_email",
            "order_date", "payment_method", "total_amount",
        }


class CategoryCreate(BaseModel):
    category_name: str


class CategoryUpdate(BaseModel):
    category_name: str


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


class TestAdminServiceProductCreation:
    """Tests for product creation."""

    def test_create_product_success(self, db_session, category):
        """Should create a product successfully."""
        admin_service = AdminService(db_session)
        data = ProductCreate(
            product_name="New Product",
            description="A new product",
            price=Decimal("49.99"),
            available_quantity=50,
            category_id=category.category_id,
            product_url=None,
            image_url="https://images.example.com/new-product.jpg",
        )
        
        product = admin_service.create_product(data)
        
        assert product.product_name == "New Product"
        assert product.price == Decimal("49.99")
        assert product.is_active is True
        assert product.category_id == category.category_id
        assert product.image_url == "https://images.example.com/new-product.jpg"

    def test_create_product_duplicate_name(self, db_session, category, product):
        """Should raise 409 for duplicate product name."""
        admin_service = AdminService(db_session)
        data = ProductCreate(
            product_name="Test Product",  # Same as existing
            description="Duplicate",
            price=Decimal("49.99"),
            available_quantity=50,
            category_id=category.category_id,
        )
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.create_product(data)
        
        assert exc_info.value.status_code == 409
        assert "already exists" in exc_info.value.detail

    def test_create_product_nonexistent_category(self, db_session):
        """Should raise 404 for nonexistent category."""
        admin_service = AdminService(db_session)
        data = ProductCreate(
            product_name="New Product",
            description="A new product",
            price=Decimal("49.99"),
            available_quantity=50,
            category_id=999,  # Nonexistent
        )
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.create_product(data)
        
        assert exc_info.value.status_code == 404
        assert "category not found" in exc_info.value.detail

    def test_create_product_integrity_error(self, db_session, category):
        """Should handle IntegrityError gracefully."""
        admin_service = AdminService(db_session)
        data = ProductCreate(
            product_name="New Product",
            description="A new product",
            price=Decimal("49.99"),
            available_quantity=50,
            category_id=category.category_id,
        )
        
        with patch.object(admin_service.product_repo, "save") as mock_save:
            mock_save.side_effect = IntegrityError("statement", "params", "orig")
            
            with pytest.raises(HTTPException) as exc_info:
                admin_service.create_product(data)
            
            assert exc_info.value.status_code == 409
            assert "duplicate or conflicting" in exc_info.value.detail


class TestAdminServiceProductUpdate:
    """Tests for product update."""

    def test_update_product_success(self, db_session, product, category):
        """Should update a product successfully."""
        admin_service = AdminService(db_session)
        data = ProductUpdate(
            product_name="Updated Product",
            description="Updated description",
            price=Decimal("79.99"),
            available_quantity=75,
            category_id=category.category_id,
            is_active=True,
            image_url="https://images.example.com/updated-product.jpg",
        )
        
        updated = admin_service.update_product(product.product_id, data)
        
        assert updated.product_name == "Updated Product"
        assert updated.price == Decimal("79.99")
        assert updated.available_quantity == 75
        assert updated.image_url == "https://images.example.com/updated-product.jpg"

    def test_update_product_no_fields(self, db_session, product):
        """Should raise 422 when no fields provided."""
        admin_service = AdminService(db_session)
        data = ProductUpdate()
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_product(product.product_id, data)
        
        assert exc_info.value.status_code == 422
        assert "at least one field" in exc_info.value.detail

    def test_update_product_nonexistent(self, db_session):
        """Should raise 404 for nonexistent product."""
        admin_service = AdminService(db_session)
        data = ProductUpdate(product_name="New Name")
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_product(999, data)
        
        assert exc_info.value.status_code == 404
        assert "product not found" in exc_info.value.detail

    def test_update_product_duplicate_name(self, db_session, product, category):
        """Should raise 409 for duplicate name when updating."""
        admin_service = AdminService(db_session)
        
        # Create another product
        other = Product(
            product_id=2,
            product_name="Other Product",
            description="Another product",
            price=Decimal("49.99"),
            available_quantity=50,
            category_id=category.category_id,
            is_active=True,
        )
        db_session.add(other)
        db_session.commit()
        
        data = ProductUpdate(product_name="Other Product")
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_product(product.product_id, data)
        
        assert exc_info.value.status_code == 409
        assert "already exists" in exc_info.value.detail

    def test_update_product_nonexistent_category(self, db_session, product):
        """Should raise 404 for nonexistent category."""
        admin_service = AdminService(db_session)
        data = ProductUpdate(category_id=999)
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_product(product.product_id, data)
        
        assert exc_info.value.status_code == 404
        assert "category not found" in exc_info.value.detail

    def test_update_product_none_required_field(self, db_session, product):
        """Should raise 422 when required field is None."""
        admin_service = AdminService(db_session)
        data = ProductUpdate(product_name=None)
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_product(product.product_id, data)
        
        assert exc_info.value.status_code == 422
        assert "cannot be None" in exc_info.value.detail


class TestAdminServiceProductDelete:
    """Tests for product deletion."""

    def test_delete_product_success(self, db_session, product):
        """Should deactivate a product successfully."""
        admin_service = AdminService(db_session)
        
        result = admin_service.delete_product(product.product_id)
        
        assert result["message"] == "product deactivated successfully"
        refreshed = db_session.get(Product, product.product_id)
        assert refreshed.is_active is False

    def test_delete_product_nonexistent(self, db_session):
        """Should raise 404 for nonexistent product."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.delete_product(999)
        
        assert exc_info.value.status_code == 404

    def test_delete_product_already_deactivated(self, db_session, product):
        """Should raise 409 if product already deactivated."""
        admin_service = AdminService(db_session)
        product.is_active = False
        db_session.commit()
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.delete_product(product.product_id)
        
        assert exc_info.value.status_code == 409
        assert "already deactivated" in exc_info.value.detail


class TestAdminServiceCategoryCreation:
    """Tests for category creation."""

    def test_create_category_success(self, db_session):
        """Should create a category successfully."""
        admin_service = AdminService(db_session)
        data = CategoryCreate(category_name="New Category")
        
        category = admin_service.create_category(data)
        
        assert category.category_name == "New Category"

    def test_create_category_duplicate_name(self, db_session, category):
        """Should raise 409 for duplicate category name."""
        admin_service = AdminService(db_session)
        data = CategoryCreate(category_name="Electronics")
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.create_category(data)
        
        assert exc_info.value.status_code == 409
        assert "already exists" in exc_info.value.detail

    def test_create_category_integrity_error(self, db_session):
        """Should handle IntegrityError gracefully."""
        admin_service = AdminService(db_session)
        data = CategoryCreate(category_name="New Category")
        
        with patch.object(admin_service.product_repo, "save") as mock_save:
            mock_save.side_effect = IntegrityError("statement", "params", "orig")
            
            with pytest.raises(HTTPException) as exc_info:
                admin_service.create_category(data)
            
            assert exc_info.value.status_code == 409


class TestAdminServiceCategoryUpdate:
    """Tests for category update."""

    def test_update_category_success(self, db_session, category):
        """Should update a category successfully."""
        admin_service = AdminService(db_session)
        data = CategoryUpdate(category_name="Updated Category")
        
        updated = admin_service.update_category(category.category_id, data)
        
        assert updated.category_name == "Updated Category"

    def test_update_category_nonexistent(self, db_session):
        """Should raise 404 for nonexistent category."""
        admin_service = AdminService(db_session)
        data = CategoryUpdate(category_name="New Name")
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_category(999, data)
        
        assert exc_info.value.status_code == 404

    def test_update_category_duplicate_name(self, db_session, category):
        """Should raise 409 for duplicate category name."""
        admin_service = AdminService(db_session)
        
        other = Category(category_id=2, category_name="Other Category")
        db_session.add(other)
        db_session.commit()
        
        data = CategoryUpdate(category_name="Other Category")
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.update_category(category.category_id, data)
        
        assert exc_info.value.status_code == 409


class TestAdminServiceCategoryDelete:
    """Tests for category deletion."""

    def test_delete_category_success(self, db_session, category):
        """Should delete a category successfully."""
        admin_service = AdminService(db_session)
        
        result = admin_service.delete_category(category.category_id)
        
        assert result["message"] == "category deleted successfully"

    def test_delete_category_nonexistent(self, db_session):
        """Should raise 404 for nonexistent category."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.delete_category(999)
        
        assert exc_info.value.status_code == 404

    def test_delete_category_with_products(self, db_session, category, product):
        """Should raise 409 if category has associated products."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(HTTPException) as exc_info:
            admin_service.delete_category(category.category_id)
        
        assert exc_info.value.status_code == 409
        assert "has associated products" in exc_info.value.detail

    def test_delete_category_db_error(self, db_session, category):
        """Should handle database error gracefully."""
        admin_service = AdminService(db_session)
        
        with patch.object(admin_service.product_repo, "delete_category") as mock_delete:
            mock_delete.side_effect = Exception("DB Error")
            
            with pytest.raises(HTTPException) as exc_info:
                admin_service.delete_category(category.category_id)
            
            assert exc_info.value.status_code == 409


class TestAdminServiceOrderRetrieval:
    """Tests for order retrieval."""

    def test_get_all_orders(self, db_session):
        """Should retrieve all orders."""
        admin_service = AdminService(db_session)
        
        with patch.object(admin_service.order_repo, "get_all_orders") as mock_get:
            mock_get.return_value = []
            result = admin_service.get_all_orders()
            
            assert result == []
            mock_get.assert_called_once()

    def test_get_all_orders_with_data(self, db_session):
        """Should retrieve all orders with data."""
        admin_service = AdminService(db_session)
        
        with patch.object(admin_service.order_repo, "get_all_orders") as mock_get:
            mock_orders = [
                MagicMock(order_id=1),
                MagicMock(order_id=2),
            ]
            mock_get.return_value = mock_orders
            result = admin_service.get_all_orders()
            
            assert len(result) == 2
            assert result[0].order_id == 1
            assert result[1].order_id == 2
