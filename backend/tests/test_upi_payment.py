"""UPI simulator checkout and recovery tests."""

import httpx
import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.dependencies.auth import get_current_user
from app.integrations.payment_client import PaymentClient, PaymentOutcomeUnknownError
from app.main import app
from app.models.checkout_attempt import CheckoutAttempt
from app.models.order import Order
from app.models.payment import Payment
from app.models.payment_verification import PaymentVerification
from app.routers import payment_router
from app.services.payment_service import PaymentService
from payment_simulator import main as simulator
from tests.conftest import _create_cart_fixture, emailed_code


@pytest.fixture
def upi_setup(client, db_session, monkeypatch):
    user, _, product = _create_cart_fixture(db_session, stock=5, quantity=2)
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(simulator.settings, "API_KEY", "simulator-test-key")
    monkeypatch.setattr(simulator, "SessionLocal", sessionmaker(bind=db_session.get_bind()))
    gateway = PaymentClient(
        base_url="http://simulator",
        api_key="simulator-test-key",
        transport=httpx.ASGITransport(app=simulator.app),
        retry_delay=0,
    )
    monkeypatch.setattr(payment_router, "PaymentService", lambda: PaymentService(gateway))
    return user, product


ADDRESS = {"name": "Test", "line1": "Street", "city": "City", "postal_code": "12345", "country": "US"}
CARD = {
    "card_number": "4111111111111111", "expiry_month": 12, "expiry_year": 2099,
    "cvv": "123", "cardholder_name": "Test User",
}


def with_payment_otp(client, payload, messages):
    response = client.post("/api/payments/otp/request", json=payload)
    assert response.status_code == 200, response.text
    return {**payload, "otp_challenge_id": response.json()["challenge_id"], "otp_code": emailed_code(messages)}


def test_upi_confirmation_creates_one_upi_order(client, db_session, upi_setup, email_delivery):
    _, product = upi_setup
    checkout = client.post("/api/orders/checkout", json={"payment_method": "UPI"})
    assert checkout.status_code == 201
    details = checkout.json()
    assert details["payment_method"] == "UPI"
    payload = {"verification_id": details["verification_id"], "payment_method": "UPI",
               "upi_id": "test@bank", "billing_address": ADDRESS}
    payload = with_payment_otp(client, payload, email_delivery)
    first = client.post("/api/payments/process", json=payload)
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["success"] and result["payment_status"] == "SUCCESS"
    assert result["card_last4"] is None
    assert "simulated" in result["message"].lower()
    assert "test@bank" not in first.text
    retry = client.post("/api/payments/process", json=payload)
    assert retry.json()["order_id"] == result["order_id"]
    db_session.expire_all()
    order = db_session.get(Order, result["order_id"])
    assert order.payment_method == "UPI"
    assert db_session.get(type(product), product.product_id).available_quantity == 3
    assert db_session.query(Payment).filter_by(order_id=order.order_id).one().transaction_id
    assert db_session.query(PaymentVerification).filter_by(checkout_id=details["checkout_id"]).one().card_last4 is None
    assert db_session.query(Order).count() == 1
    with TestClient(simulator.app) as gateway:
        mismatch = gateway.post("/api/payments/charge", headers={
            "X-API-Key": "simulator-test-key", "Idempotency-Key": details["verification_id"],
        }, json={
            "checkout_id": details["checkout_id"], "verification_id": details["verification_id"],
            "total_amount": details["total_amount"], "card": CARD, "billing_address": ADDRESS,
        })
    assert mismatch.status_code == 409


def test_upi_validation_and_method_mismatch_do_not_reserve_stock(client, db_session, upi_setup):
    _, product = upi_setup
    details = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()
    base = {"verification_id": details["verification_id"], "payment_method": "UPI", "billing_address": ADDRESS}
    assert client.post("/api/payments/process", json={**base, "upi_id": "invalid"}).status_code == 422
    assert client.post("/api/payments/process", json={**base, "upi_id": "test@bank", "card": CARD}).status_code == 422
    assert client.post("/api/payments/process", json={**base, "payment_method": "Card", "card": CARD}).status_code == 409
    db_session.expire_all()
    assert db_session.get(type(product), product.product_id).available_quantity == 5
    assert db_session.query(CheckoutAttempt).filter_by(idempotency_key=details["checkout_id"]).one().status == "AWAITING_PAYMENT"


def test_unknown_upi_outcome_stays_pending_and_cannot_switch_method(client, db_session, upi_setup, monkeypatch, email_delivery):
    details = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()
    gateway_factory = payment_router.PaymentService

    class UnknownGateway:
        async def process_verified_checkout(self, **kwargs):
            raise PaymentOutcomeUnknownError("outcome unknown")

    monkeypatch.setattr(payment_router, "PaymentService", UnknownGateway)
    payload = {"verification_id": details["verification_id"], "payment_method": "UPI",
               "upi_id": "test@bank", "billing_address": ADDRESS}
    payload = with_payment_otp(client, payload, email_delivery)
    pending = client.post("/api/payments/process", json=payload)
    assert pending.status_code == 200 and pending.json()["payment_status"] == "PENDING"
    resumed = client.post("/api/orders/checkout", json={"payment_method": "Card"}).json()
    assert resumed["checkout_id"] == details["checkout_id"]
    assert resumed["payment_method"] == "UPI"
    assert client.post("/api/payments/process", json={
        "verification_id": details["verification_id"], "card": CARD, "billing_address": ADDRESS
    }).status_code == 409
    assert db_session.query(Order).count() == 0
    monkeypatch.setattr(payment_router, "PaymentService", gateway_factory)
    recovered = client.post("/api/payments/process", json={key: value for key, value in payload.items() if not key.startswith("otp_")})
    assert recovered.status_code == 200 and recovered.json()["payment_status"] == "SUCCESS"
    db_session.expire_all()
    assert db_session.get(type(upi_setup[1]), upi_setup[1].product_id).available_quantity == 3


def test_card_checkout_still_confirms_with_card_details(client, db_session, upi_setup, email_delivery):
    details = client.post("/api/orders/checkout", json={"payment_method": "Card"}).json()
    payload = with_payment_otp(client, {
        "verification_id": details["verification_id"], "card": CARD, "billing_address": ADDRESS,
    }, email_delivery)
    response = client.post("/api/payments/process", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["card_last4"] == "1111"
    assert db_session.get(Order, response.json()["order_id"]).payment_method == "Card"


def test_switch_method_before_payment_creates_new_checkout(client, db_session, upi_setup):
    card = client.post("/api/orders/checkout", json={"payment_method": "Card"}).json()
    upi = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()
    assert upi["checkout_id"] != card["checkout_id"]
    assert upi["payment_method"] == "UPI"
    assert db_session.query(CheckoutAttempt).filter_by(idempotency_key=card["checkout_id"]).one().status == "CANCELLED"


@pytest.mark.parametrize("method", ["Card", "UPI"])
def test_switch_to_cod_before_payment(client, db_session, upi_setup, method):
    details = client.post("/api/orders/checkout", json={"payment_method": method}).json()
    body = {"idempotency_key": str(uuid4()), "address": ADDRESS}
    response = client.post("/api/orders/cod", json=body)
    assert response.status_code == 201, response.text
    assert client.post("/api/orders/cod", json=body).json()["order_id"] == response.json()["order_id"]
    db_session.expire_all()
    assert db_session.query(CheckoutAttempt).filter_by(idempotency_key=details["checkout_id"]).one().status == "CANCELLED"
    assert db_session.get(Order, response.json()["order_id"]).payment_method == "COD"


def test_switch_to_cod_preserves_pending_payment(client, db_session, upi_setup, monkeypatch, email_delivery):
    details = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()

    class UnknownGateway:
        async def process_verified_checkout(self, **kwargs):
            raise PaymentOutcomeUnknownError("outcome unknown")

    monkeypatch.setattr(payment_router, "PaymentService", UnknownGateway)
    payload = with_payment_otp(client, {
        "verification_id": details["verification_id"], "payment_method": "UPI",
        "upi_id": "test@bank", "billing_address": ADDRESS,
    }, email_delivery)
    response = client.post("/api/payments/process", json=payload)
    assert response.json()["payment_status"] == "PENDING"
    cod = client.post("/api/orders/cod", json={"idempotency_key": str(uuid4()), "address": ADDRESS})
    assert cod.status_code == 409
    db_session.expire_all()
    assert db_session.query(CheckoutAttempt).filter_by(idempotency_key=details["checkout_id"]).one().status == "PAYMENT_PENDING"
    assert db_session.query(Order).count() == 0


def test_failed_cod_switch_keeps_existing_checkout(client, db_session, upi_setup):
    details = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()
    product = upi_setup[1]
    product.is_active = False
    db_session.commit()
    response = client.post("/api/orders/cod", json={"idempotency_key": str(uuid4()), "address": ADDRESS})
    assert response.status_code == 409
    db_session.expire_all()
    assert db_session.query(CheckoutAttempt).filter_by(idempotency_key=details["checkout_id"]).one().status == "AWAITING_PAYMENT"


@pytest.mark.parametrize("method", ["Card", "UPI"])
def test_payment_requires_code_bound_to_exact_details(client, db_session, upi_setup, email_delivery, method):
    details = client.post("/api/orders/checkout", json={"payment_method": method}).json()
    payload = {"verification_id": details["verification_id"], "payment_method": method,
               "billing_address": ADDRESS, **({"card": CARD} if method == "Card" else {"upi_id": "test@bank"})}
    assert client.post("/api/payments/process", json=payload).status_code == 403
    authorized = with_payment_otp(client, payload, email_delivery)
    message = email_delivery[-1]["body"]
    assert "25.00 USD" in message
    assert CARD["card_number"] not in message and "test@bank" not in message and "cvv" not in message.lower()
    wrong_code = "000000" if authorized["otp_code"] != "000000" else "111111"
    assert client.post("/api/payments/process", json={**authorized, "otp_code": wrong_code}).status_code == 400
    assert client.post("/api/payments/process", json={**authorized, "billing_address": {**ADDRESS, "city": "Changed"}}).status_code == 400
    db_session.expire_all()
    product = upi_setup[1]
    assert db_session.get(type(product), product.product_id).available_quantity == 5
    assert db_session.query(PaymentVerification).count() == 0
    assert client.post("/api/payments/process", json=authorized).json()["success"]


def test_payment_code_cannot_authorize_changed_total_or_replacement_checkout(client, db_session, upi_setup, email_delivery):
    from app.models.email_verification import EmailChallenge
    from app.services.otp_service import utcnow
    from datetime import timedelta
    details = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()
    authorized = with_payment_otp(client, {
        "verification_id": details["verification_id"], "payment_method": "UPI",
        "upi_id": "test@bank", "billing_address": ADDRESS,
    }, email_delivery)
    attempt = db_session.query(CheckoutAttempt).filter_by(idempotency_key=details["checkout_id"]).one()
    old_total = attempt.total_amount
    attempt.total_amount += 1
    db_session.commit()
    assert client.post("/api/payments/process", json=authorized).status_code == 400
    attempt.total_amount = old_total
    challenge = db_session.get(EmailChallenge, authorized["otp_challenge_id"])
    challenge.expires_at = utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert client.post("/api/payments/process", json=authorized).status_code == 400
    challenge.expires_at = utcnow() + timedelta(minutes=1)
    db_session.commit()
    replacement = client.post("/api/orders/checkout", json={"payment_method": "Card"}).json()
    changed = {**authorized, "verification_id": replacement["verification_id"], "payment_method": "Card", "card": CARD}
    del changed["upi_id"]
    assert client.post("/api/payments/process", json=changed).status_code == 400
    assert db_session.query(PaymentVerification).count() == 0
    db_session.expire_all()
    assert db_session.get(type(upi_setup[1]), upi_setup[1].product_id).available_quantity == 5


def test_payment_email_failure_prevents_payment(client, db_session, upi_setup, monkeypatch):
    from app.services.email_service import EmailDeliveryError
    def fail(*args):
        raise EmailDeliveryError("unavailable")
    monkeypatch.setattr("app.services.otp_service.send_email", fail)
    details = client.post("/api/orders/checkout", json={"payment_method": "UPI"}).json()
    payload = {"verification_id": details["verification_id"], "payment_method": "UPI",
               "upi_id": "test@bank", "billing_address": ADDRESS}
    assert client.post("/api/payments/otp/request", json=payload).status_code == 503
    assert client.post("/api/payments/process", json=payload).status_code == 403
    assert db_session.query(Order).count() == 0
    assert db_session.query(PaymentVerification).count() == 0
    db_session.expire_all()
    assert db_session.get(type(upi_setup[1]), upi_setup[1].product_id).available_quantity == 5
