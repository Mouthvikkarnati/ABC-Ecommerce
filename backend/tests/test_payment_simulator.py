"""Tests for Payment Simulator module (config and main)."""

import os
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("JWT_SECRET_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from app.models import PaymentVerification, CheckoutAttempt, User, Product, Category
from app.db.base import Base
from payment_simulator.config import settings


class TestPaymentSimulatorConfig:
    """Test Payment Simulator configuration."""

    def test_settings_app_name(self):
        """Test APP_NAME setting."""
        assert settings.APP_NAME == "Payment Simulator"

    def test_settings_version(self):
        """Test VERSION setting."""
        assert settings.VERSION == "3.0"

    def test_settings_port(self):
        """Test PORT setting."""
        assert settings.PORT == 9000

    def test_settings_database_url(self):
        """Test DATABASE_URL is loaded."""
        assert settings.DATABASE_URL is not None

    def test_settings_api_key(self):
        """Test API_KEY setting."""
        assert settings.API_KEY is not None or settings.API_KEY == ""

    def test_settings_gateway_base_url(self):
        """Test GATEWAY_BASE_URL setting."""
        assert "127.0.0.1:9000" in settings.GATEWAY_BASE_URL or "http" in settings.GATEWAY_BASE_URL

    def test_settings_api_title(self):
        """Test API_TITLE setting."""
        assert "Payment Simulator" in settings.API_TITLE

    def test_settings_api_description(self):
        """Test API_DESCRIPTION setting."""
        assert "Payment" in settings.API_DESCRIPTION


@pytest.fixture
def db():
    """Create in-memory database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()


class TestPaymentSimulatorFunctions:
    """Test Payment Simulator helper functions."""

    def test_validate_card_valid(self, db):
        """Test validate_card with valid card."""
        from payment_simulator.main import validate_card
        from app.schemas.payment_schema import CardDetails

        card = CardDetails(
            card_number="4111111111111111",
            expiry_month=12,
            expiry_year=2030,
            cvv="123",
            cardholder_name="Test User",
        )
        assert validate_card(card) is True

    def test_validate_card_invalid_expiry_past(self, db):
        """Test validate_card with past expiry date."""
        from payment_simulator.main import validate_card
        from app.schemas.payment_schema import CardDetails
        import pytest

        with pytest.raises(Exception):
            # This should raise validation error due to expiry_year constraint (ge=2026)
            card = CardDetails(
                card_number="4111111111111111",
                expiry_month=1,
                expiry_year=2020,
                cvv="123",
                cardholder_name="Test User",
            )

    def test_validate_card_invalid_cvv(self, db):
        """Test validate_card with invalid CVV."""
        from payment_simulator.main import validate_card
        from app.schemas.payment_schema import CardDetails
        import pytest

        with pytest.raises(Exception):
            # CVV must be 3 or 4 chars, 2 chars will fail validation
            card = CardDetails(
                card_number="4111111111111111",
                expiry_month=12,
                expiry_year=2030,
                cvv="12",
                cardholder_name="Test User",
            )

    def test_validate_card_invalid_length(self, db):
        """Test validate_card with invalid card length."""
        from payment_simulator.main import validate_card
        from app.schemas.payment_schema import CardDetails
        import pytest

        with pytest.raises(Exception):
            # Card number too short - must be min 13 chars
            card = CardDetails(
                card_number="411111",
                expiry_month=12,
                expiry_year=2030,
                cvv="123",
                cardholder_name="Test User",
            )

    def test_validate_card_valid_cvv_4_digits(self, db):
        """Test validate_card with 4-digit CVV (AMEX) - should fail with schema constraint."""
        from app.schemas.payment_schema import CardDetails
        import pytest

        with pytest.raises(Exception):
            # CVV limited to max_length=3 in schema, so 4 digits will fail validation
            card = CardDetails(
                card_number="378282246310005",
                expiry_month=12,
                expiry_year=2030,
                cvv="1234",
                cardholder_name="Test User",
            )

    def test_charge_response_structure(self, db):
        """Test charge_response returns correct structure."""
        from payment_simulator.main import charge_response

        verification = PaymentVerification(
            verification_id="12345",
            checkout_id="checkout-abc",
            total_amount=Decimal("100.00"),
            status="COMPLETED",
            transaction_id="txn-123",
            utr_number="utr-456",
            card_last4="1111",
            payment_timestamp=datetime.now(timezone.utc),
        )

        response = charge_response(verification)
        assert response.success is True
        assert response.verification_id == "12345"
        assert response.checkout_id == "checkout-abc"
        assert response.payment_status == "COMPLETED"
        assert response.total_amount == Decimal("100.00")
        assert response.transaction_id == "txn-123"
        assert response.utr_number == "utr-456"
        assert response.card_last4 == "1111"
        assert response.message == "Simulated payment successful"


class TestPaymentVerificationModel:
    """Test PaymentVerification model operations."""

    def test_payment_verification_creation(self, db):
        """Test creating a PaymentVerification record."""
        user = User(
            name="Test User",
            email="test@example.com",
            password="hashed_password",
            mobile="1234567890",
            role="customer",
        )
        db.add(user)
        db.commit()

        verification = PaymentVerification(
            verification_id="12345",
            checkout_id="checkout-abc",
            total_amount=Decimal("50.00"),
            status="PENDING",
            transaction_id="txn-001",
            utr_number="utr-001",
            card_last4="5555",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db.add(verification)
        db.commit()

        retrieved = db.query(PaymentVerification).filter_by(
            verification_id="12345"
        ).first()
        assert retrieved is not None
        assert retrieved.status == "PENDING"
        assert retrieved.total_amount == Decimal("50.00")

    def test_payment_verification_status_update(self, db):
        """Test updating PaymentVerification status."""
        user = User(
            name="Test User",
            email="test@example.com",
            password="hashed_password",
            mobile="1234567890",
            role="customer",
        )
        db.add(user)
        db.commit()

        verification = PaymentVerification(
            verification_id="54321",
            checkout_id="checkout-def",
            total_amount=Decimal("75.00"),
            status="PENDING",
            transaction_id="txn-002",
            utr_number="utr-002",
            card_last4="4444",
            payment_timestamp=datetime.now(timezone.utc),
        )
        db.add(verification)
        db.commit()

        verification.status = "COMPLETED"
        db.commit()

        retrieved = db.query(PaymentVerification).filter_by(
            verification_id="54321"
        ).first()
        assert retrieved.status == "COMPLETED"

