"""Super Admin permissions, role assignment, session revocation, and lockout guards."""

import pytest

from app.models.order import Order, OrderDecision
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.user_service import password_hash
from tests.conftest import emailed_code


def make_user(db, role, email):
    user = User(name="Role Test User", email=email, password="not-a-login-hash",
                mobile="9876543210", role=role)
    db.add(user)
    db.commit()
    return user


def headers_for(user, *, claimed_role=None):
    token = AuthService.create_access_token(
        user.user_id, claimed_role or user.role, user.email, user.auth_version,
    ).access_token
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def super_admin(db_session):
    return make_user(db_session, "super_admin", "super@example.com")


def test_super_admin_can_log_in_and_use_all_staff_workflows(client, db_session, super_admin):
    super_admin.password = password_hash.hash("GoodPass@123")
    db_session.commit()
    login = client.post("/api/auth/login", data={"username": super_admin.email, "password": "GoodPass@123"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    for path in ("/api/admin/orders", "/api/manager/orders", "/api/delivery/orders", "/api/super-admin/users"):
        assert client.get(path, headers=headers).status_code == 200
    category = client.post("/api/admin/categories", headers=headers, json={"category_name": "Super Catalog"})
    assert category.status_code == 201
    product = client.post("/api/admin/products", headers=headers, json={
        "product_name": "Super Product", "category_id": category.json()["category_id"],
        "price": "10.00", "available_quantity": 5,
    })
    assert product.status_code == 201
    assert client.put(f"/api/admin/products/{product.json()['product_id']}", headers=headers,
                      json={"available_quantity": 7}).status_code == 200
    customer = make_user(db_session, "customer", "buyer@example.com")
    order = Order(user_id=customer.user_id, total_amount=10, payment_method="Card", delivery_status="PENDING")
    db_session.add(order)
    db_session.commit()
    for status in ("OUT_FOR_DELIVERY", "DELIVERED"):
        response = client.patch(f"/api/delivery/orders/{order.order_id}/status", headers=headers, json={"status": status})
        assert response.status_code == 200, response.text
    order.cancellation_status = "CANCELLED"
    order.cancellation_review_status = "REQUESTED"
    db_session.commit()
    decision = client.post(f"/api/manager/orders/{order.order_id}/decisions", headers=headers,
                           json={"action": "APPROVE_CANCELLATION", "reason": "Reviewed by Super Admin"})
    assert decision.status_code == 200
    assert decision.json()["cancellation_review_status"] == "APPROVED"
    assert client.get(f"/api/manager/orders/{order.order_id}/decisions", headers=headers).json()[0]["manager_id"] == super_admin.user_id
    assert db_session.query(OrderDecision).count() == 1


@pytest.mark.parametrize("role", ["customer", "support", "admin", "manager", "delivery_agent"])
def test_only_super_admin_can_list_users_and_assign_roles(client, db_session, role):
    user = make_user(db_session, role, f"{role}@example.com")
    headers = headers_for(user)
    assert client.get("/api/super-admin/users", headers=headers).status_code == 403
    assert client.patch(f"/api/super-admin/users/{user.user_id}/role", headers=headers,
                        json={"role": "admin"}).status_code == 403
    forged = headers_for(user, claimed_role="super_admin")
    assert client.get("/api/super-admin/users", headers=forged).status_code == 403
    db_session.refresh(user)
    assert user.role == role


def test_user_management_requires_authentication(client):
    assert client.get("/api/super-admin/users").status_code == 401
    assert client.patch("/api/super-admin/users/1/role", json={"role": "admin"}).status_code == 401


def test_user_list_is_paginated_searchable_and_excludes_secrets(client, db_session, super_admin):
    first = make_user(db_session, "customer", "first@example.com")
    make_user(db_session, "support", "second@example.com")
    headers = headers_for(super_admin)
    page = client.get("/api/super-admin/users", headers=headers, params={"offset": 1, "limit": 1}).json()
    assert page["total"] == 3 and page["offset"] == 1 and page["limit"] == 1
    assert page["items"][0]["user_id"] == first.user_id
    assert len(page["items"]) == 1
    assert not ({"password", "auth_version"} & page["items"][0].keys())
    matched = client.get("/api/super-admin/users", headers=headers, params={"search": " FIRST@EXAMPLE "}).json()
    assert [user["user_id"] for user in matched["items"]] == [first.user_id]
    assert client.get("/api/super-admin/users", headers=headers, params={"search": "%"}).json()["items"] == []
    for params in ({"offset": -1}, {"limit": 101}):
        assert client.get("/api/super-admin/users", headers=headers, params=params).status_code == 422


@pytest.mark.parametrize("role", ["support", "admin", "manager", "delivery_agent", "customer"])
def test_super_admin_can_interchange_staff_roles_and_revoke_old_sessions(client, db_session, super_admin, role, caplog):
    target = make_user(db_session, "admin" if role == "customer" else "customer", "target@example.com")
    old_headers = headers_for(target)
    headers = headers_for(super_admin)
    response = client.patch(f"/api/super-admin/users/{target.user_id}/role", headers=headers, json={"role": role})
    assert response.status_code == 200, response.text
    assert response.json()["role"] == role
    assert "password" not in response.json()
    assert client.get("/api/users/me", headers=old_headers).status_code == 401
    db_session.refresh(target)
    assert target.auth_version == 1
    assert client.get("/api/users/me", headers=headers_for(target)).status_code == 200
    assert "user.role_changed" in caplog.text
    if role == "customer":
        assert client.get("/api/admin/orders", headers=headers_for(target)).status_code == 403
    elif role == "support":
        assert client.get("/api/admin/orders", headers=headers_for(target)).status_code == 200
        assert client.post("/api/admin/categories", headers=headers_for(target), json={"category_name": "Denied"}).status_code == 403
    unchanged = client.patch(f"/api/super-admin/users/{target.user_id}/role", headers=headers, json={"role": role})
    assert unchanged.status_code == 200
    db_session.refresh(target)
    assert target.auth_version == 1


def test_last_active_verified_super_admin_cannot_be_demoted(client, db_session, super_admin):
    headers = headers_for(super_admin)
    other = make_user(db_session, "super_admin", "inactive-super@example.com")
    other.is_active = False
    db_session.commit()
    path = f"/api/super-admin/users/{super_admin.user_id}/role"
    assert client.patch(path, headers=headers, json={"role": "customer"}).status_code == 409
    other.is_active = True
    other.email_verified = False
    db_session.commit()
    assert client.patch(path, headers=headers, json={"role": "admin"}).status_code == 409
    assert client.get("/api/super-admin/users", headers=headers).status_code == 200
    db_session.refresh(super_admin)
    assert super_admin.role == "super_admin" and super_admin.auth_version == 0


def test_super_admin_can_demote_self_only_when_another_usable_super_admin_exists(client, db_session, super_admin):
    other = make_user(db_session, "super_admin", "other-super@example.com")
    headers = headers_for(super_admin)
    response = client.patch(f"/api/super-admin/users/{super_admin.user_id}/role", headers=headers, json={"role": "customer"})
    assert response.status_code == 200
    assert client.get("/api/super-admin/users", headers=headers).status_code == 401
    assert client.get("/api/super-admin/users", headers=headers_for(other)).status_code == 200


def test_invalid_role_assignment_does_not_change_accounts(client, db_session, super_admin):
    target = make_user(db_session, "customer", "unchanged@example.com")
    headers = headers_for(super_admin)
    path = f"/api/super-admin/users/{target.user_id}/role"
    for body in ({"role": "super_admin"}, {"role": "owner"}, {"role": "admin", "is_active": False}):
        assert client.patch(path, headers=headers, json=body).status_code == 422
    assert client.patch("/api/super-admin/users/999999/role", headers=headers, json={"role": "support"}).status_code == 404
    db_session.refresh(target)
    assert target.role == "customer" and target.auth_version == 0


def test_registration_cannot_grant_super_admin_or_staff_role(client, db_session, email_delivery):
    response = client.post("/api/auth/register", json={
        "name": "New Customer", "email": "new-role@example.com", "password": "GoodPass@123",
        "mobile": "9876543210", "role": "super_admin", "is_active": True, "email_verified": True,
    })
    assert response.status_code == 202
    assert db_session.query(User).filter_by(email="new-role@example.com").count() == 0
    assert client.post("/api/auth/email-verification/verify", json={
        "challenge_id": response.json()["challenge_id"], "code": emailed_code(email_delivery),
    }).status_code == 200
    user = db_session.query(User).filter_by(email="new-role@example.com").one()
    assert user.role == "customer"
    assert user.email_verified
