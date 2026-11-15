"""Tests for application exceptions and utilities."""

import os

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")


class TestAppExceptions:
    """Test custom application exceptions."""

    def test_app_exception_init(self):
        """Test AppException initialization with default status."""
        from app.utils.exceptions import AppException

        exc = AppException("Test error")
        assert exc.message == "Test error"
        assert exc.status_code == 400

    def test_app_exception_init_custom_status(self):
        """Test AppException initialization with custom status."""
        from app.utils.exceptions import AppException

        exc = AppException("Server error", status_code=500)
        assert exc.message == "Server error"
        assert exc.status_code == 500

    def test_app_exception_str(self):
        """Test AppException string representation."""
        from app.utils.exceptions import AppException

        exc = AppException("Test error")
        assert "Test error" in str(exc)

    def test_not_found_exception_default(self):
        """Test NotFoundException with default message."""
        from app.utils.exceptions import NotFoundException

        exc = NotFoundException()
        assert exc.message == "Resource not found"
        assert exc.status_code == 404

    def test_not_found_exception_custom(self):
        """Test NotFoundException with custom message."""
        from app.utils.exceptions import NotFoundException

        exc = NotFoundException("User not found")
        assert exc.message == "User not found"
        assert exc.status_code == 404

    def test_bad_request_exception_default(self):
        """Test BadRequestException with default message."""
        from app.utils.exceptions import BadRequestException

        exc = BadRequestException()
        assert exc.message == "Bad request"
        assert exc.status_code == 400

    def test_bad_request_exception_custom(self):
        """Test BadRequestException with custom message."""
        from app.utils.exceptions import BadRequestException

        exc = BadRequestException("Invalid input")
        assert exc.message == "Invalid input"
        assert exc.status_code == 400

    def test_conflict_exception_default(self):
        """Test ConflictException with default message."""
        from app.utils.exceptions import ConflictException

        exc = ConflictException()
        assert exc.message == "Conflict"
        assert exc.status_code == 409

    def test_conflict_exception_custom(self):
        """Test ConflictException with custom message."""
        from app.utils.exceptions import ConflictException

        exc = ConflictException("Resource already exists")
        assert exc.message == "Resource already exists"
        assert exc.status_code == 409

    def test_exception_can_be_raised(self):
        """Test that custom exceptions can be raised and caught."""
        from app.utils.exceptions import NotFoundException

        with pytest.raises(NotFoundException) as exc_info:
            raise NotFoundException("Product not found")

        assert exc_info.value.message == "Product not found"
        assert exc_info.value.status_code == 404

    def test_exception_inheritance(self):
        """Test that exceptions inherit from AppException."""
        from app.utils.exceptions import (
            AppException,
            NotFoundException,
            BadRequestException,
            ConflictException,
        )

        assert issubclass(NotFoundException, AppException)
        assert issubclass(BadRequestException, AppException)
        assert issubclass(ConflictException, AppException)


class TestRoles:
    """Test role constants and validation."""

    def test_role_constants_exist(self):
        """Test that role constants are defined."""
        from app.utils.roles import CUSTOMER, ADMIN, SUPPORT

        assert CUSTOMER == "customer"
        assert ADMIN == "admin"
        assert SUPPORT == "support"

    def test_valid_roles_list(self):
        """Test that VALID_ROLES contains all roles."""
        from app.utils.roles import VALID_ROLES, CUSTOMER, ADMIN, SUPPORT

        assert CUSTOMER in VALID_ROLES
        assert ADMIN in VALID_ROLES
        assert SUPPORT in VALID_ROLES
        assert len(VALID_ROLES) == 3

    def test_role_string_values(self):
        """Test that roles are strings."""
        from app.utils.roles import CUSTOMER, ADMIN, SUPPORT

        assert isinstance(CUSTOMER, str)
        assert isinstance(ADMIN, str)
        assert isinstance(SUPPORT, str)

    def test_role_uniqueness(self):
        """Test that roles are unique."""
        from app.utils.roles import VALID_ROLES

        assert len(VALID_ROLES) == len(set(VALID_ROLES))

    def test_invalid_role_not_in_list(self):
        """Test that invalid roles are not in VALID_ROLES."""
        from app.utils.roles import VALID_ROLES

        assert "invalid_role" not in VALID_ROLES
        assert "user" not in VALID_ROLES
        assert "moderator" not in VALID_ROLES
