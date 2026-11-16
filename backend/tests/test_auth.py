"""Tests for authentication and authorization (RBAC) features."""

import time
import os

import jwt
import pytest
from fastapi import HTTPException
from unittest.mock import patch

from app.models import User

TEST_JWT_SECRET = "tests-only-signing-key-not-for-production"


@pytest.mark.parametrize(
    ("user_exists", "expected_message"),
    [
        (True, "Wrong password."),
        (False, "User does not exist. Please register."),
    ],
)
def test_login_reports_credential_failure(client, user_exists, expected_message):
    user = User(email="customer@example.com", password="hashed-password") if user_exists else None
    with (
        patch("app.services.user_service.UserRepository.get_by_email", return_value=user),
        patch("app.services.user_service.password_hash.verify", return_value=False),
    ):
        response = client.post(
            "/api/auth/login",
            data={"username": "customer@example.com", "password": "WrongPassword"},
        )

    assert response.status_code == 401
    assert response.json()["message"] == expected_message
    assert "access_token" not in response.json()


def test_login_protects_cart_and_rejects_missing_or_expired_tokens(client):
    """Login issues a JWT accepted by protected routes; missing/expired JWTs fail."""
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "Auth Test User",
            "email": "auth-test@example.com",
            "password": "GoodPass@123",
            "mobile": "9876543210",
        },
    )
    assert registration.status_code == 201

    assert client.get("/api/cart").status_code == 401
    assert client.get(
        "/api/cart",
        headers={"Authorization": "Bearer invalid_token"},
    ).status_code == 401
    
    login = client.post(
        "/api/auth/login",
        data={"username": "auth-test@example.com", "password": "GoodPass@123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert client.get(
        "/api/cart",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200

    expired_token = jwt.encode(
        {
            "sub": str(registration.json()["user_id"]),
            "role": "customer",
            "exp": int(time.time()) - 10,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    expired_response = client.get(
        "/api/cart",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_response.status_code == 401
    assert expired_response.json()["message"] == "Invalid token"


def test_user_roles_are_stored_correctly(db_session):
    """Test that user roles are persisted correctly."""
    customer = User(
        name="Customer",
        email="rbac-customer@example.com",
        password="hashed_password",
        mobile="9876543210",
        role="customer",
    )
    support = User(
        name="Support",
        email="rbac-support@example.com",
        password="hashed_password",
        mobile="9876543211",
        role="support",
    )
    admin = User(
        name="Admin",
        email="rbac-admin@example.com",
        password="hashed_password",
        mobile="9876543212",
        role="admin",
    )
    db_session.add_all([customer, support, admin])
    db_session.commit()
    
    # Verify roles are correctly persisted
    db_session.refresh(customer)
    db_session.refresh(support)
    db_session.refresh(admin)
    
    assert customer.role == "customer"
    assert support.role == "support"
    assert admin.role == "admin"
    
    # Verify different roles have different permissions implications
    assert customer.role != admin.role
    assert support.role != admin.role
    assert support.role != customer.role

