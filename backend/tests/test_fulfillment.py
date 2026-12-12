"""Regression tests for delivery and customer requests."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.dependencies.auth import get_current_user
from app.main import app
from app.models.order import Order, OrderDecision
from app.models.payment import Payment
from app.models.user import User
from app.services.auth_service import AuthService
from app.services import fulfillment_service
from tests.conftest import _create_cart_fixture


def use_user(user):
    app.dependency_overrides[get_current_user] = lambda: user


def make_user(db, role, email):
    user = User(name="Test User", email=email, password="hash", mobile="9876543210", role=role)
    db.add(user)
    db.commit()
    return user


def test_cod_retry_cancellation_and_permissions(client, db_session, email_delivery):
    customer, _, product = _create_cart_fixture(db_session, stock=8, quantity=2)
    other = make_user(db_session, "customer", "other@example.com")
    agent = make_user(db_session, "delivery_agent", "agent@example.com")
    manager = make_user(db_session, "manager", "manager@example.com")
    use_user(customer)
    body = {"idempotency_key": str(uuid4()), "address": {
        "name": "Test", "line1": "Street", "city": "City", "postal_code": "12345", "country": "US"
    }}
    response = client.post("/api/orders/cod", json=body)
    assert response.status_code == 201, response.text
    order_id = response.json()["order_id"]
    assert response.json()["transaction_id"] is None
    assert client.post("/api/orders/cod", json=body).json()["order_id"] == order_id
    assert len(email_delivery) == 1
    assert "Order placed" in email_delivery[0]["subject"]
    assert db_session.get(type(product), product.product_id).available_quantity == 6
    payment = db_session.query(Payment).filter_by(order_id=order_id).one()
    assert payment.transaction_id is None and payment.payment_status == "PENDING"
    assert client.get("/api/delivery/orders").status_code == 403
    assert client.get("/api/manager/orders").status_code == 403
    use_user(other)
    assert client.post(f"/api/orders/{order_id}/cancel").status_code == 404
    use_user(customer)
    cancelled = client.post(f"/api/orders/{order_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["delivery_status"] == "CANCELLED"
    assert not cancelled.json()["can_cancel"]
    assert not cancelled.json()["can_return"]
    assert client.post(f"/api/orders/{order_id}/cancel").status_code == 409
    assert len(email_delivery) == 2
    assert "Order cancelled" in email_delivery[1]["subject"]
    db_session.expire_all()
    assert db_session.get(Order, order_id).delivery_status == "CANCELLED"
    assert db_session.get(type(product), product.product_id).available_quantity == 8
    use_user(agent)
    assert client.patch(f"/api/delivery/orders/{order_id}/status", json={"status": "OUT_FOR_DELIVERY"}).status_code == 409
    assert client.get("/api/manager/orders").status_code == 403
    use_user(manager)
    assert client.post(f"/api/manager/orders/{order_id}/decisions", json={"action": "COMPLETE_REFUND", "reason": "done"}).status_code == 409
    review = client.post(f"/api/manager/orders/{order_id}/decisions", json={"action": "REJECT_CANCELLATION", "reason": "reviewed"})
    assert review.json()["cancellation_review_status"] == "REJECTED"
    assert review.json()["cancellation_status"] == "CANCELLED"
    assert review.json()["delivery_status"] == "CANCELLED"
    assert client.post(f"/api/manager/orders/{order_id}/decisions", json={"action": "APPROVE_CANCELLATION", "reason": "again"}).status_code == 409
    assert client.post(f"/api/manager/orders/{order_id}/decisions", json={"action": "APPROVE_REFUND", "reason": "manual"}).json()["refund_status"] == "MANUAL_PENDING"
    assert len(email_delivery) == 2
    assert client.post(f"/api/manager/orders/{order_id}/decisions", json={"action": "COMPLETE_REFUND", "reason": "confirmed"}).json()["refund_status"] == "COMPLETED"
    assert len(email_delivery) == 3
    assert "Refund completed" in email_delivery[2]["subject"]
    assert {message["recipient"] for message in email_delivery} == {customer.email}
    assert len(client.get(f"/api/manager/orders/{order_id}/decisions").json()) == 3
    assert db_session.query(OrderDecision).filter_by(order_id=order_id).count() == 3


@pytest.mark.parametrize("old_status", ["PENDING", "CONFIRMED", "PROCESSING", "OUT_FOR_DELIVERY", "UNKNOWN"])
def test_existing_cancelled_orders_show_cancelled_and_filter_consistently(client, db_session, old_status):
    customer, _, _ = _create_cart_fixture(db_session, quantity=None)
    order = Order(user_id=customer.user_id, payment_method="Card", total_amount=10,
                  delivery_status=old_status, cancellation_status="CANCELLED", order_status="CANCELLED")
    db_session.add(order)
    db_session.commit()
    use_user(customer)
    details = client.get(f"/api/orders/{customer.user_id}/{order.order_id}").json()
    assert details["delivery_status"] == "CANCELLED"
    assert not details["can_return"]
    agent = make_user(db_session, "delivery_agent", "cancelled-filter@example.com")
    use_user(agent)
    results = client.get("/api/delivery/orders", params={"delivery_status": "CANCELLED"})
    assert results.status_code == 200
    assert results.json()[0]["order_id"] == order.order_id
    assert results.json()[0]["delivery_status"] == "CANCELLED"
    assert client.get("/api/delivery/orders", params={"delivery_status": old_status}).json() == []
    assert client.patch(f"/api/delivery/orders/{order.order_id}/status", json={"status": "DELIVERED"}).status_code == 409


def test_delivery_filter_return_and_decisions(client, db_session):
    customer, _, _ = _create_cart_fixture(db_session, quantity=None)
    agent = make_user(db_session, "delivery_agent", "agent2@example.com")
    manager = make_user(db_session, "manager", "manager2@example.com")
    order = Order(user_id=customer.user_id, payment_method="Card", total_amount=10, delivery_status="PENDING")
    db_session.add(order)
    db_session.commit()
    oid = order.order_id
    use_user(agent)
    assert client.get("/api/delivery/orders", params={"order_id": oid, "delivery_status": "PENDING", "order_date": datetime.now(timezone.utc).date().isoformat()}).json()[0]["order_id"] == oid
    assert client.get("/api/delivery/orders", params={"delivery_status": "DELIVERED"}).json() == []
    assert client.patch(f"/api/delivery/orders/{oid}/status", json={"status": "DELIVERED"}).status_code == 409
    assert client.patch(f"/api/delivery/orders/{oid}/status", json={"status": "OUT_FOR_DELIVERY"}).status_code == 200
    use_user(customer)
    assert not client.get(f"/api/orders/{customer.user_id}/{oid}").json()["can_return"]
    assert client.post(f"/api/orders/{oid}/cancel").status_code == 409
    use_user(agent)
    assert client.patch(f"/api/delivery/orders/{oid}/status", json={"status": "DELIVERED"}).status_code == 200
    use_user(customer)
    assert client.get(f"/api/orders/{customer.user_id}/{oid}").json()["can_return"]
    assert client.post(f"/api/orders/{oid}/return").json()["return_status"] == "REQUESTED"
    assert not client.get(f"/api/orders/{customer.user_id}/{oid}").json()["can_return"]
    assert client.post(f"/api/orders/{oid}/return").status_code == 409
    use_user(manager)
    assert client.post(f"/api/manager/orders/{oid}/decisions", json={"action": "APPROVE_RETURN", "reason": "accepted"}).json()["return_status"] == "APPROVED"
    assert client.post(f"/api/manager/orders/{oid}/decisions", json={"action": "REJECT_RETURN", "reason": "too late"}).status_code == 409


def test_return_window(client, db_session):
    customer, _, _ = _create_cart_fixture(db_session, quantity=None)
    order = Order(user_id=customer.user_id, payment_method="Card", total_amount=10,
                  delivery_status="DELIVERED", delivered_at=datetime.now(timezone.utc) - timedelta(days=8))
    db_session.add(order)
    db_session.commit()
    use_user(customer)
    assert not client.get(f"/api/orders/{customer.user_id}/{order.order_id}").json()["can_return"]
    assert client.post(f"/api/orders/{order.order_id}/return").status_code == 409
    order.delivered_at = datetime.now(timezone.utc) - timedelta(days=7)
    db_session.commit()
    assert client.get(f"/api/orders/{customer.user_id}/{order.order_id}").json()["can_return"]
    assert client.post(f"/api/orders/{order.order_id}/return").status_code == 200


def test_permissions_use_database_role_not_token_claim(client, db_session):
    customer = make_user(db_session, "customer", "claims@example.com")
    token = AuthService.create_access_token(customer.user_id, "manager", customer.email).access_token
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/manager/orders", headers=headers).status_code == 403
    assert client.get("/api/delivery/orders", headers=headers).status_code == 403
    customer.role = "delivery_agent"
    db_session.commit()
    assert client.get("/api/delivery/orders", headers=headers).status_code == 200
    assert client.get("/api/manager/orders", headers=headers).status_code == 403


def test_configurable_cancellation_policy(client, db_session, monkeypatch):
    customer, _, _ = _create_cart_fixture(db_session, quantity=None)
    order = Order(user_id=customer.user_id, payment_method="Card", total_amount=10, delivery_status="PENDING")
    db_session.add(order)
    db_session.commit()
    monkeypatch.setattr(fulfillment_service, "CANCELLABLE", frozenset())
    use_user(customer)
    assert client.post(f"/api/orders/{order.order_id}/cancel").status_code == 409
