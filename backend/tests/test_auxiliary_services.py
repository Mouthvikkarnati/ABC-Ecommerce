"""Tests for auxiliary services and utilities."""

import pytest
from unittest.mock import patch, MagicMock
from app.services.notifications_service import dispatch_order_emails, queue_order_email
from app.services.email_service import EmailDeliveryError
from app.models.email_verification import CustomerEmail
from app.models.order import Order
from tests.conftest import _create_cart_fixture
from app.integrations.payment_client import PaymentClient, PaymentRejectedError, CircuitOpenError


class TestNotificationsService:
    """Tests for notification service."""

    def test_send_order_notification(self, db_session, email_delivery):
        user, _, _ = _create_cart_fixture(db_session, quantity=None)
        order = Order(user_id=user.user_id, payment_method="COD", total_amount=25)
        db_session.add(order)
        db_session.flush()
        queue_order_email(db_session, order, "PLACED")
        db_session.commit()
        queue_order_email(db_session, order, "PLACED")
        db_session.commit()
        with pytest.raises(ValueError, match="Unsupported"):
            queue_order_email(db_session, order, "DEBUG")
        dispatch_order_emails(db_session.get_bind())
        dispatch_order_emails(db_session.get_bind())
        assert len(email_delivery) == 1
        assert "25.00 USD" in email_delivery[0]["body"]
        assert "due on delivery" in email_delivery[0]["body"]
        db_session.expire_all()
        assert db_session.query(CustomerEmail).one().status == "SENT"

    def test_send_order_notification_with_error(self, db_session, email_delivery):
        user, _, _ = _create_cart_fixture(db_session, quantity=None)
        order = Order(user_id=user.user_id, payment_method="Card", total_amount=25)
        db_session.add(order)
        db_session.flush()
        queue_order_email(db_session, order, "PLACED")
        db_session.commit()
        with patch("app.services.notifications_service.send_email", side_effect=EmailDeliveryError("unavailable")):
            dispatch_order_emails(db_session.get_bind())
        db_session.expire_all()
        message = db_session.query(CustomerEmail).one()
        assert message.status == "FAILED"
        assert message.sent_at is None
        assert message.last_error == "EmailDeliveryError"
        assert db_session.get(Order, order.order_id) is not None
        assert not email_delivery
        from app.services.otp_service import utcnow
        from datetime import timedelta
        message.available_at = utcnow() - timedelta(seconds=1)
        db_session.commit()
        dispatch_order_emails(db_session.get_bind())
        db_session.expire_all()
        assert db_session.get(CustomerEmail, message.id).status == "SENT"
        assert len(email_delivery) == 1


class TestPaymentClientErrors:
    """Tests for payment client error handling."""

    def test_payment_rejected_error_creation(self):
        """Should create PaymentRejectedError."""
        error = PaymentRejectedError("Insufficient funds")
        assert str(error) == "Insufficient funds"

    def test_circuit_open_error_creation(self):
        """Should create CircuitOpenError."""
        error = CircuitOpenError("Circuit breaker open")
        assert str(error) == "Circuit breaker open"

    def test_payment_client_instantiation(self):
        """Should instantiate PaymentClient."""
        client = PaymentClient()
        assert client is not None


class TestPaymentClientMethods:
    """Tests for PaymentClient methods."""

    def test_payment_client_has_process_method(self):
        """Should have process_verified_checkout method."""
        client = PaymentClient()
        assert hasattr(client, 'process_verified_checkout')
