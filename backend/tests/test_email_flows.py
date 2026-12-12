"""Email OTP, password recovery, privacy, and SMTP transport regression tests."""

from datetime import timedelta
import smtplib
from unittest.mock import MagicMock

import pytest

from app.models import User
from app.models.email_verification import EmailChallenge
from app.services import email_service, otp_service
from app.services.email_service import EmailDeliveryError, get_email_settings
from app.services.user_service import password_hash
from tests.conftest import emailed_code

ACCOUNT = {"name": "Email Customer", "email": "customer@example.com",
           "password": "GoodPass@123", "mobile": "9876543210"}
RESET_REQUEST = "/api/auth/password-reset/request"
RESET_VERIFY = "/api/auth/password-reset/verify"
RESET_COMPLETE = "/api/auth/password-reset/complete"
REG_VERIFY = "/api/auth/email-verification/verify"


def create_account(db):
    user = User(**{**ACCOUNT, "password": password_hash.hash(ACCOUNT["password"])})
    db.add(user)
    db.commit()
    return user


def login(client, password=ACCOUNT["password"]):
    return client.post("/api/auth/login", data={"username": ACCOUNT["email"], "password": password})


def request_reset(client, messages):
    response = client.post(RESET_REQUEST, json={"email": ACCOUNT["email"]})
    assert response.status_code == 202, response.text
    return {"challenge_id": response.json()["challenge_id"], "code": emailed_code(messages)}


def request_verification_code(client, messages):
    response = client.post("/api/auth/email-verification/request", json={"email": ACCOUNT["email"]})
    assert response.status_code == 202, response.text
    return {"challenge_id": response.json()["challenge_id"], "code": emailed_code(messages)}


def test_registration_requires_delivered_one_time_verification(client, db_session, email_delivery):
    response = client.post("/api/auth/register", json=ACCOUNT)
    assert response.status_code == 202
    assert db_session.query(User).count() == 0
    assert login(client).status_code == 401
    code = emailed_code(email_delivery)
    row = db_session.get(EmailChallenge, response.json()["challenge_id"])
    assert code not in row.code_hash
    payload = {"challenge_id": row.challenge_id, "code": code}
    assert client.post(RESET_VERIFY, json=payload).status_code == 400
    assert client.post(REG_VERIFY, json=payload).status_code == 200
    assert client.post(REG_VERIFY, json=payload).status_code == 400
    assert login(client).status_code == 200


def test_resend_keeps_pending_registration_until_verified(client, db_session, monkeypatch, email_delivery):
    first = client.post("/api/auth/register", json=ACCOUNT)
    row = db_session.get(EmailChallenge, first.json()["challenge_id"])
    row.last_sent_at = otp_service.utcnow() - timedelta(seconds=61)
    db_session.commit()
    resent = request_verification_code(client, email_delivery)
    assert resent["challenge_id"] == first.json()["challenge_id"]
    assert db_session.query(User).count() == 0
    assert client.post(REG_VERIFY, json=resent).status_code == 200
    user = db_session.query(User).filter_by(email=ACCOUNT["email"]).one()
    assert user.email_verified and user.name == ACCOUNT["name"]
    assert login(client).status_code == 200


def test_requests_do_not_disclose_unknown_inactive_or_verified_accounts(client, db_session, email_delivery):
    user = create_account(db_session)
    receipts = []
    for email in (user.email, "unknown@example.com"):
        response = client.post(RESET_REQUEST, json={"email": email})
        assert response.status_code == 202
        receipts.append({key: value for key, value in response.json().items() if key != "challenge_id"})
    assert receipts[0] == receipts[1]
    assert len(email_delivery) == 1
    user.is_active = False
    user.email = "inactive@example.com"
    db_session.commit()
    response = client.post(RESET_REQUEST, json={"email": "inactive@example.com"})
    assert response.status_code == 202 and len(email_delivery) == 1
    duplicate = client.post("/api/auth/register", json=ACCOUNT)
    assert duplicate.status_code == 202
    assert len(email_delivery) == 1
    assert db_session.query(User).count() == 1


@pytest.mark.parametrize("setting,value", [("SMTP_HOST", ""), ("OTP_SECRET_KEY", "short")])
def test_missing_configuration_fails_honestly_before_account_creation(client, db_session, monkeypatch, email_delivery, setting, value):
    monkeypatch.setenv(setting, value)
    get_email_settings.cache_clear()
    assert client.post("/api/auth/register", json=ACCOUNT).status_code == 503
    for email in (ACCOUNT["email"], "unknown@example.com"):
        assert client.post(RESET_REQUEST, json={"email": email}).status_code == 503
    assert db_session.query(User).count() == 0
    assert email_delivery == []


def test_password_change_applies_only_after_code_and_sends_confirmation(client, db_session, email_delivery):
    user = create_account(db_session)
    token = login(client).json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    body = {"current_password": "WrongPass@1", "new_password": "NewPassword@123", "confirm_password": "NewPassword@123"}
    assert client.post("/api/users/me/password/request", json=body, headers=auth).status_code == 400
    body["current_password"] = ACCOUNT["password"]
    response = client.post("/api/users/me/password/request", json=body, headers=auth)
    assert response.status_code == 202, response.text
    payload = {"challenge_id": response.json()["challenge_id"], "code": emailed_code(email_delivery)}
    assert login(client, "NewPassword@123").status_code == 401
    assert client.post("/api/users/me/password/verify", json={**payload, "code": "000000"}, headers=auth).status_code == 400
    verified = client.post("/api/users/me/password/verify", json=payload, headers=auth)
    assert verified.status_code == 200, verified.text
    assert "refresh_token" in verified.headers.get("set-cookie", "")
    assert client.post("/api/users/me/password/verify", json=payload, headers=auth).status_code == 401
    assert login(client).status_code == 401
    fresh = {"Authorization": f"Bearer {login(client, 'NewPassword@123').json()['access_token']}"}
    assert client.post("/api/users/me/password/verify", json=payload, headers=fresh).status_code == 400
    assert email_delivery[-1]["subject"] == "Your password was changed"
    assert email_delivery[-1]["recipient"] == ACCOUNT["email"]
    db_session.refresh(user)
    assert user.auth_version == 1


def test_password_reset_changes_password_once_and_invalidates_sessions(client, db_session, email_delivery):
    user = create_account(db_session)
    old_token = login(client).json()["access_token"]
    payload = request_reset(client, email_delivery)
    verified = client.post(RESET_VERIFY, json=payload)
    assert verified.status_code == 200
    token = verified.json()["reset_token"]
    assert client.post(RESET_VERIFY, json=payload).status_code == 400
    row = db_session.get(EmailChallenge, payload["challenge_id"])
    db_session.refresh(row)
    assert row.reset_token_hash != token
    body = {"challenge_id": row.challenge_id, "reset_token": token,
            "new_password": "NewPassword@123", "confirm_password": "Different@123"}
    assert client.post(RESET_COMPLETE, json=body).status_code == 422
    body["confirm_password"] = body["new_password"]
    assert client.post(RESET_COMPLETE, json={**body, "reset_token": "x" * 43}).status_code == 400
    assert client.post(RESET_COMPLETE, json=body).status_code == 200
    assert client.post(RESET_COMPLETE, json=body).status_code == 400
    assert login(client).status_code == 401
    assert login(client, "NewPassword@123").status_code == 200
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
    db_session.refresh(user)
    assert user.auth_version == 1


def test_expired_code_and_reset_session_are_rejected(client, db_session, email_delivery):
    create_account(db_session)
    payload = request_reset(client, email_delivery)
    row = db_session.get(EmailChallenge, payload["challenge_id"])
    row.expires_at = otp_service.utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert client.post(RESET_VERIFY, json=payload).status_code == 400
    row.expires_at = otp_service.utcnow() + timedelta(minutes=1)
    db_session.commit()
    token = client.post(RESET_VERIFY, json=payload).json()["reset_token"]
    db_session.refresh(row)
    row.reset_expires_at = otp_service.utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert client.post(RESET_COMPLETE, json={
        "challenge_id": row.challenge_id, "reset_token": token,
        "new_password": "NewPassword@123", "confirm_password": "NewPassword@123",
    }).status_code == 400
    assert login(client).status_code == 200


def test_resends_invalidate_previous_code_without_resetting_attempt_budget(client, db_session, monkeypatch, email_delivery):
    get_email_settings().OTP_MAX_ATTEMPTS = 5
    create_account(db_session)
    codes = iter([123456, 654321])
    monkeypatch.setattr(otp_service.secrets, "randbelow", lambda _: next(codes))
    payload = request_reset(client, email_delivery)
    wrong = {**payload, "code": "000000"}
    assert client.post(RESET_VERIFY, json=wrong).status_code == 400
    assert client.post(RESET_REQUEST, json={"email": ACCOUNT["email"]}).status_code == 429
    row = db_session.get(EmailChallenge, payload["challenge_id"])
    db_session.refresh(row)
    row.last_sent_at = otp_service.utcnow() - timedelta(seconds=61)
    db_session.commit()
    resent = request_reset(client, email_delivery)
    assert resent["challenge_id"] == payload["challenge_id"]
    assert resent["code"] != payload["code"]
    assert client.post(RESET_VERIFY, json=payload).status_code == 400
    for _ in range(3):
        assert client.post(RESET_VERIFY, json=wrong).status_code == 400
    assert client.post(RESET_VERIFY, json=resent).status_code == 400
    db_session.refresh(row)
    assert row.attempts == 5
    row.last_sent_at = otp_service.utcnow() - timedelta(seconds=61)
    db_session.commit()
    assert client.post(RESET_REQUEST, json={"email": ACCOUNT["email"]}).status_code == 429


def test_send_and_ip_limits_apply_to_unknown_addresses(client, db_session):
    settings = get_email_settings()
    settings.OTP_MAX_SENDS_PER_HOUR = 2
    settings.OTP_IP_REQUESTS_PER_HOUR = 3
    email = "unknown@example.com"
    first = client.post(RESET_REQUEST, json={"email": email})
    row = db_session.get(EmailChallenge, first.json()["challenge_id"])
    for expected in (202, 429):
        row.last_sent_at = otp_service.utcnow() - timedelta(seconds=61)
        db_session.commit()
        assert client.post(RESET_REQUEST, json={"email": email}).status_code == expected
    assert client.post(RESET_REQUEST, json={"email": "another@example.com"}).status_code == 429


def test_delivery_failure_is_not_reported_as_sent_and_secrets_are_redacted(client, db_session, monkeypatch, caplog):
    create_account(db_session)
    def fail(*args):
        raise EmailDeliveryError("private-provider-details")
    monkeypatch.setattr(otp_service, "send_email", fail)
    response = client.post(RESET_REQUEST, json={"email": ACCOUNT["email"]})
    assert response.status_code == 202
    assert "sent" not in response.json()["message"].lower()
    row = db_session.get(EmailChallenge, response.json()["challenge_id"])
    assert row.delivered_at is None
    assert "email.otp_delivery_failed" in caplog.text
    assert "private-provider-details" not in caplog.text
    secret = "private-submitted-secret"
    invalid = client.post(RESET_VERIFY, json={"challenge_id": row.challenge_id, "code": secret})
    assert invalid.status_code == 422
    assert secret not in invalid.text and secret not in caplog.text
    assert client.post(RESET_REQUEST, json={"email": "invalid-email"}).status_code == 422


@pytest.mark.parametrize("security,constructor", [("starttls", "SMTP"), ("ssl", "SMTP_SSL")])
def test_smtp_uses_authenticated_verified_tls(monkeypatch, security, constructor):
    get_email_settings().SMTP_SECURITY = security
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.send_message.return_value = {}
    factory = MagicMock(return_value=connection)
    monkeypatch.setattr(email_service.smtplib, constructor, factory)
    email_service.send_email("customer@example.com", "Verify", "Your code is: 123456")
    connection.login.assert_called_once_with("test@example.com", "test-only-password")
    if security == "starttls":
        assert connection.starttls.call_args.kwargs["context"].check_hostname
    else:
        assert factory.call_args.kwargs["context"].check_hostname
        connection.starttls.assert_not_called()
    message = connection.send_message.call_args.args[0]
    assert message["To"] == "customer@example.com"
    assert "123456" in message.get_content()


@pytest.mark.parametrize("failure", ["refused", "authentication"])
def test_smtp_delivery_errors_are_explicit_and_sanitized(monkeypatch, failure):
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.send_message.return_value = {"customer@example.com": (550, b"private")}
    if failure == "authentication":
        connection.login.side_effect = smtplib.SMTPAuthenticationError(535, b"private-provider-details")
    monkeypatch.setattr(email_service.smtplib, "SMTP", MagicMock(return_value=connection))
    with pytest.raises(EmailDeliveryError) as error:
        email_service.send_email("customer@example.com", "Verify", "Code")
    assert "private" not in str(error.value)


def test_profile_update_changes_name_and_mobile_and_rejects_taken_mobile(client, db_session):
    create_account(db_session)
    db_session.add(User(name="Other", email="other@example.com", password=password_hash.hash("GoodPass@123"), mobile="9123456780"))
    db_session.commit()
    auth = {"Authorization": f"Bearer {login(client).json()['access_token']}"}

    updated = client.put("/api/users/me", json={"name": "  New Name ", "mobile": "9000000001"}, headers=auth)
    assert updated.status_code == 200
    assert updated.json()["name"] == "New Name"
    assert updated.json()["mobile"] == "9000000001"
    assert client.put("/api/users/me", json={"name": "X", "mobile": "9123456780"}, headers=auth).status_code == 409
    assert client.put("/api/users/me", json={"name": "X", "mobile": "1234567890"}, headers=auth).status_code == 422
