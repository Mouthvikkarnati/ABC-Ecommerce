"""Hashed one-time codes, persistent throttles, and checkout binding."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
import secrets
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.checkout_attempt import CheckoutAttempt
from app.models.email_verification import EmailChallenge, OtpRateLimit
from app.models.user import User
from app.schemas.payment_schema import PaymentDetailsRequest
from app.services.email_service import (
    EmailConfigurationError, EmailDeliveryError, get_email_settings, send_email,
)

logger = logging.getLogger(__name__)
PUBLIC_RECEIPT = "Request accepted. If this address is eligible, check your inbox for a code. If none arrives, retry later or contact support."
INVALID_CODE = "Invalid or expired code. Request a new code if needed."


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def digest(value: str) -> str:
    return hmac.new(get_email_settings().otp_secret(), value.encode(), hashlib.sha256).hexdigest()


def require_otp_configuration() -> None:
    settings = get_email_settings()
    settings.require_delivery()
    settings.otp_secret()


def payment_digest(details: PaymentDetailsRequest, attempt: CheckoutAttempt) -> str:
    payload = PaymentDetailsRequest.model_validate(details.model_dump()).model_dump(mode="json")
    payload["total_amount"] = str(attempt.total_amount)
    payload["checkout_id"] = attempt.idempotency_key
    return digest(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def throttle(db: Session, scope: str, limit: int) -> None:
    now = utcnow()
    key = digest(scope)
    row = db.query(OtpRateLimit).filter_by(scope_key=key).with_for_update().first()
    if row is None:
        row = OtpRateLimit(scope_key=key, window_started_at=now, count=0)
        db.add(row)
    elif now - aware(row.window_started_at) >= timedelta(hours=1):
        row.window_started_at = now
        row.count = 0
    if row.count >= limit:
        raise HTTPException(status_code=429, detail="Too many verification requests. Try again later.")
    row.count += 1
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=429, detail="A verification request is already in progress. Try again shortly.") from exc


def issue_challenge(
    db: Session, purpose: str, email: str, user: User | None,
    attempt: CheckoutAttempt | None = None, payload_digest: str | None = None,
    registration: dict | None = None, new_password_hash: str | None = None,
) -> tuple[EmailChallenge, str]:
    require_otp_configuration()
    settings = get_email_settings()
    now = utcnow()
    email = email.lower()
    scope = digest(f"{purpose}:{email}")
    row = db.query(EmailChallenge).filter_by(scope_key=scope).with_for_update().first()
    if row is None:
        row = EmailChallenge(
            challenge_id=str(uuid4()), scope_key=scope, purpose=purpose, email=email,
            window_started_at=now, send_count=0, attempts=0,
        )
        db.add(row)
    else:
        if now - aware(row.last_sent_at) < timedelta(seconds=settings.OTP_RESEND_SECONDS):
            raise HTTPException(status_code=429, detail=f"Wait {settings.OTP_RESEND_SECONDS} seconds before requesting another code.")
        if now - aware(row.window_started_at) >= timedelta(hours=1):
            row.window_started_at = now
            row.send_count = 0
            row.attempts = 0
        if row.send_count >= settings.OTP_MAX_SENDS_PER_HOUR or row.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise HTTPException(status_code=429, detail="Verification limit reached. Try again in an hour.")
    code = f"{secrets.randbelow(1000000):06d}"
    row.user_id = user.user_id if user else None
    row.checkout_id = attempt.idempotency_key if attempt else None
    row.total_amount = attempt.total_amount if attempt else None
    row.payload_digest = payload_digest
    if registration is not None:
        row.pending_name = registration["name"]
        row.pending_mobile = registration["mobile"]
        row.pending_password_hash = registration["password_hash"]
    if new_password_hash is not None:
        row.pending_password_hash = new_password_hash
    row.code_hash = digest(f"{row.challenge_id}:{code}")
    row.expires_at = now + timedelta(seconds=settings.OTP_TTL_SECONDS)
    row.last_sent_at = now
    row.send_count += 1
    row.delivered_at = None
    row.verified_at = None
    row.consumed_at = None
    row.reset_token_hash = None
    row.reset_expires_at = None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=429, detail="A verification request is already in progress. Try again shortly.") from exc
    return row, code


def receipt(challenge: EmailChallenge, message: str = PUBLIC_RECEIPT) -> dict:
    settings = get_email_settings()
    return {"challenge_id": challenge.challenge_id, "message": message,
            "expires_in": settings.OTP_TTL_SECONDS, "resend_after": settings.OTP_RESEND_SECONDS}


def deliver_challenge(challenge_id: str, code: str, bind: Engine) -> bool:
    with Session(bind) as db:
        row = db.query(EmailChallenge).filter_by(challenge_id=challenge_id).with_for_update().first()
        if row is None or (row.user_id is None and row.pending_password_hash is None) or row.consumed_at or aware(row.expires_at) <= utcnow():
            return False
        expected_hash = digest(f"{challenge_id}:{code}")
        if not hmac.compare_digest(row.code_hash, expected_hash):
            return False
        if row.user_id is not None:
            user = db.get(User, row.user_id)
            if user is None or not user.is_active or user.email != row.email:
                logger.warning("email.otp_recipient_changed", extra={"challenge_id": challenge_id})
                return False
        descriptions = {
            "REGISTRATION": ("Verify your email", "verify your ABC Online Shopping email address"),
            "PASSWORD_RESET": ("Reset your password", "reset your ABC Online Shopping password"),
            "PASSWORD_CHANGE": ("Confirm your password change", "change your ABC Online Shopping password"),
        }
        if row.purpose == "PAYMENT":
            if row.total_amount is None:
                logger.error("email.payment_amount_missing", extra={"challenge_id": challenge_id})
                return False
            subject, action = "Payment authorization code", f"authorize your {row.total_amount:.2f} USD checkout"
        else:
            subject, action = descriptions[row.purpose]
        body = (
            f"Your code to {action} is: {code}\n\n"
            f"It expires in {get_email_settings().OTP_TTL_SECONDS // 60} minutes. "
            "Never share this code. If you did not request it, ignore this email.\n"
        )
        try:
            send_email(row.email, subject, body)
        except (EmailConfigurationError, EmailDeliveryError) as exc:
            logger.error("email.otp_delivery_failed", extra={"challenge_id": challenge_id, "error_type": type(exc).__name__})
            return False
        db.execute(update(EmailChallenge).where(
            EmailChallenge.challenge_id == challenge_id,
            EmailChallenge.code_hash == expected_hash,
        ).values(delivered_at=utcnow()))
        db.commit()
        return True


def send_password_changed_notice(email: str) -> None:
    try:
        send_email(
            email, "Your password was changed",
            "Your ABC Online Shopping password was just changed. If this was not you, reset your password right away.\n",
        )
    except (EmailConfigurationError, EmailDeliveryError):
        logger.error("email.password_change_notice_failed")


def verify_code(db: Session, challenge_id: str, code: str, purpose: str) -> EmailChallenge:
    row = db.query(EmailChallenge).filter_by(challenge_id=challenge_id).with_for_update().first()
    now = utcnow()
    if (row is None or row.purpose != purpose
            or (row.user_id is None and row.pending_password_hash is None)
            or row.consumed_at or row.verified_at or not row.delivered_at
            or aware(row.expires_at) <= now or row.attempts >= get_email_settings().OTP_MAX_ATTEMPTS):
        raise HTTPException(status_code=400, detail=INVALID_CODE)
    row.attempts += 1
    if not hmac.compare_digest(row.code_hash, digest(f"{challenge_id}:{code}")):
        db.commit()
        raise HTTPException(status_code=400, detail=INVALID_CODE)
    row.verified_at = now
    db.flush()
    return row
