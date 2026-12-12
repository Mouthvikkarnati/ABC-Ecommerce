"""Shared fixtures and configuration for all tests."""

import os
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import jwt

TEST_DATABASE_URL = "sqlite:///:memory:"
TEST_JWT_SECRET = "tests-only-signing-key-not-for-production"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["ASYNC_DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = TEST_JWT_SECRET
os.environ["JWT_ALGORITHM"] = "HS256"

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Category, Product, User, CartItem
from decimal import Decimal


@pytest.fixture(autouse=True)
def email_delivery(monkeypatch):
    """Capture emails in memory; tests must never contact an email provider."""
    from app.services.email_service import get_email_settings
    for key, value in {
        "SMTP_HOST": "smtp.example.com", "SMTP_PORT": "587",
        "SMTP_USERNAME": "test@example.com", "SMTP_PASSWORD": "test-only-password",
        "SMTP_FROM_EMAIL": "shop@example.com", "SMTP_SECURITY": "starttls",
        "OTP_SECRET_KEY": "tests-only-otp-secret-not-for-production-12345",
    }.items():
        monkeypatch.setenv(key, value)
    get_email_settings.cache_clear()
    messages = []
    def capture(recipient, subject, body):
        messages.append({"recipient": recipient, "subject": subject, "body": body})
    monkeypatch.setattr("app.services.otp_service.send_email", capture)
    monkeypatch.setattr("app.services.notifications_service.send_email", capture)
    yield messages
    get_email_settings.cache_clear()


def emailed_code(messages):
    import re
    return re.search(r"is: ([0-9]{6})", messages[-1]["body"]).group(1)


@pytest.fixture
def db_session(tmp_path):
    """Provide an isolated SQLite schema and session for each API test."""
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'api-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=test_engine)
    db = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )()
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield db
    finally:
        db.close()
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture
def client(db_session):
    """Use the isolated test database for HTTP-level API tests."""
    with TestClient(app) as test_client:
        yield test_client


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


@pytest.fixture
def create_jwt_token():
    """Helper to create JWT tokens for testing."""
    def _create_token(user_id, role="customer", expiry_offset=300):
        return jwt.encode(
            {
                "sub": str(user_id),
                "role": role,
                "exp": int(time.time()) + expiry_offset,
            },
            TEST_JWT_SECRET,
            algorithm="HS256",
        )
    return _create_token
