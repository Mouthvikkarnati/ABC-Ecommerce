"""Unit tests for user registration service behavior."""

# Pytest injects fixtures through function parameters.
# pylint: disable=redefined-outer-name

from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.schemas.user_schema import UserCreate
from app.services.user_service import UserService, password_hash


@pytest.fixture
def service():
    """Return a service with a mocked repository."""
    obj=UserService.__new__(UserService)
    obj.repo = MagicMock()
    obj.repo.get_by_mobile.return_value = None
    return obj


def test_register_success(service):
    """Verify registration stores a hashed password."""
    data = UserCreate(
        name="Test User",
        email="test@example.com",
        password="Password@123",
        mobile="9234567890"
    )
    service.repo.get_by_email.return_value = None
    service.repo.create.side_effect = lambda user:user
    result = service.register(data)

    assert result.name == "Test User"
    assert result.email == "test@example.com"

    assert password_hash.verify("Password@123", result.password)
    service.repo.create.assert_called_once()


def test_register_email_conflict(service):
    """Verify registration rejects an email already in use."""
    data = UserCreate(
        name="Test User",
        email="test@example.com",
        password="Password@123",
        mobile="9234567890"
    )
    service.repo.get_by_email.return_value = MagicMock()
    with pytest.raises(HTTPException) as exc:
        service.register(data)
    assert exc.value.status_code == 409
    service.repo.create.assert_not_called()


def test_register_database_error(service):
    """Verify registration rolls back and propagates database errors."""
    data = UserCreate(
        name="Test User",
        email="test@example.com",
        password="Password@123",
        mobile="9234567890"
    )
    service.repo.get_by_email.return_value = None
    service.repo.create.side_effect = Exception("Database error")
    with pytest.raises(Exception) as exc:
        service.register(data)
    assert str(exc.value) == "Database error"

