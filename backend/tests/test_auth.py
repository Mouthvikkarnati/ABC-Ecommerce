"""Tests for authentication and authorization (RBAC) features."""

import time
import os

import jwt
import pytest
from fastapi import HTTPException
from unittest.mock import patch

from app.models import User
from tests.conftest import emailed_code

TEST_JWT_SECRET = "tests-only-signing-key-not-for-production"


def test_refresh_cookie_rotates_and_revokes_on_auth_version_bump(client, db_session, email_delivery):
    """Refresh restores a session, rotates the cookie, and stops working after auth_version changes."""
    registration = client.post("/api/auth/register", json={
        "name": "Refresh User", "email": "refresh-user@example.com",
        "password": "GoodPass@123", "mobile": "9876543211",
    })
    assert client.post("/api/auth/email-verification/verify", json={
        "challenge_id": registration.json()["challenge_id"], "code": emailed_code(email_delivery),
    }).status_code == 200

    login = client.post("/api/auth/login", data={"username": "refresh-user@example.com", "password": "GoodPass@123"})
    assert login.status_code == 200
    refresh_token = client.cookies.get("refresh_token")
    assert refresh_token

    assert client.get("/api/cart", headers={"Authorization": f"Bearer {refresh_token}"}).status_code == 401

    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    assert client.get("/api/cart", headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"}).status_code == 200
    assert client.cookies.get("refresh_token") != refresh_token

    user = db_session.query(User).filter_by(email="refresh-user@example.com").one()
    user.auth_version += 1
    db_session.commit()
    assert client.post("/api/auth/refresh").status_code == 401
    assert client.cookies.get("refresh_token") is None


@pytest.mark.parametrize(
    ("user_exists", "expected_message"),
    [
        (True, "Invalid email or password."),
        (False, "Invalid email or password."),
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


def test_login_protects_cart_and_rejects_missing_or_expired_tokens(client, db_session, email_delivery):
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
    assert registration.status_code == 202
    assert client.post("/api/auth/email-verification/verify", json={
        "challenge_id": registration.json()["challenge_id"], "code": emailed_code(email_delivery),
    }).status_code == 200

    assert client.get("/api/cart").status_code == 401
    invalid_response = client.get(
        "/api/cart",
        headers={"Authorization": "Bearer invalid_token"},
    )
    assert invalid_response.status_code == 401
    assert invalid_response.json()["message"] == "Invalid token"
    
    login = client.post(
        "/api/auth/login",
        data={"username": "auth-test@example.com", "password": "GoodPass@123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    token_payload = jwt.decode(token, TEST_JWT_SECRET, algorithms=["HS256"])
    assert token_payload["email"] == "auth-test@example.com"
    assert client.get(
        "/api/cart",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200

    expired_token = jwt.encode(
        {
            "sub": str(db_session.query(User).filter_by(email="auth-test@example.com").one().user_id),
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
    assert expired_response.json()["message"] == "Token has expired"


def test_inactive_user_cannot_log_in_or_use_existing_token(client, db_session, email_delivery):
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "Inactive User",
            "email": "inactive@example.com",
            "password": "GoodPass@123",
            "mobile": "9876543210",
        },
    )
    assert registration.status_code == 202
    assert client.post("/api/auth/email-verification/verify", json={
        "challenge_id": registration.json()["challenge_id"], "code": emailed_code(email_delivery),
    }).status_code == 200
    login = client.post(
        "/api/auth/login",
        data={"username": "inactive@example.com", "password": "GoodPass@123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    user = db_session.query(User).filter_by(email="inactive@example.com").one()
    user.is_active = False
    db_session.commit()

    assert client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 401
    assert client.post(
        "/api/auth/login",
        data={"username": "inactive@example.com", "password": "GoodPass@123"},
    ).status_code == 401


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

