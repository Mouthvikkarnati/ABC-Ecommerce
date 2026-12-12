"""Public registration verification and password recovery endpoints."""

from datetime import timedelta
import hmac
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.email_verification import EmailChallenge
from app.models.user import User
from app.schemas.email_schema import EmailRequest, OtpReceipt, OtpVerification, PasswordReset
from app.services.email_service import get_email_settings
from app.services.otp_service import (
    INVALID_CODE, aware, deliver_challenge, digest, issue_challenge, receipt,
    require_otp_configuration, throttle, utcnow, verify_code,
)
from app.services.user_service import password_hash

router = APIRouter(prefix="/api/auth", tags=["Email verification"])


def limit_request(db: Session, request: Request, purpose: str, verify: bool = False) -> None:
    settings = get_email_settings()
    host = request.client.host if request.client else "unknown"
    limit = settings.OTP_IP_VERIFICATIONS_PER_HOUR if verify else settings.OTP_IP_REQUESTS_PER_HOUR
    throttle(db, f"{'verify' if verify else 'send'}:{purpose}:{host}", limit)


def request_account_code(
    db: Session, email: str, purpose: str, tasks: BackgroundTasks, registration: dict | None = None,
) -> dict:
    user = db.query(User).filter(User.email == email.lower(), User.is_active.is_(True)).first()
    if purpose == "REGISTRATION" and user and user.email_verified:
        user = None
    row, code = issue_challenge(db, purpose, email, user, registration=registration)
    tasks.add_task(deliver_challenge, row.challenge_id, code, db.get_bind())
    return receipt(row)


@router.post("/email-verification/request", response_model=OtpReceipt, status_code=202)
def request_verification(data: EmailRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    require_otp_configuration()
    limit_request(db, request, "REGISTRATION")
    return request_account_code(db, str(data.email), "REGISTRATION", tasks)


@router.post("/email-verification/verify")
def verify_registration(data: OtpVerification, request: Request, db: Session = Depends(get_db)):
    limit_request(db, request, "REGISTRATION", verify=True)
    row = verify_code(db, str(data.challenge_id), data.code, "REGISTRATION")
    if row.user_id is None:
        if db.query(User).filter((User.email == row.email) | (User.mobile == row.pending_mobile)).first():
            raise HTTPException(status_code=409, detail="An account already exists for this email or mobile number.")
        user = User(name=row.pending_name, email=row.email, password=row.pending_password_hash,
                    mobile=row.pending_mobile, email_verified=True)
        db.add(user)
        db.flush()
        row.user_id = user.user_id
        row.pending_name = row.pending_mobile = row.pending_password_hash = None
    else:
        user = db.query(User).filter_by(user_id=row.user_id).with_for_update().first()
        if user is None or not user.is_active or user.email != row.email:
            raise HTTPException(status_code=400, detail=INVALID_CODE)
        user.email_verified = True
    row.consumed_at = utcnow()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account already exists for this email or mobile number.") from exc
    return {"message": "Email verified. You can now log in."}


@router.post("/password-reset/request", response_model=OtpReceipt, status_code=202)
def request_password_reset(data: EmailRequest, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    require_otp_configuration()
    limit_request(db, request, "PASSWORD_RESET")
    return request_account_code(db, str(data.email), "PASSWORD_RESET", tasks)


@router.post("/password-reset/verify")
def verify_password_reset(data: OtpVerification, request: Request, db: Session = Depends(get_db)):
    limit_request(db, request, "PASSWORD_RESET", verify=True)
    row = verify_code(db, str(data.challenge_id), data.code, "PASSWORD_RESET")
    token = secrets.token_urlsafe(32)
    row.reset_token_hash = digest(token)
    row.reset_expires_at = utcnow() + timedelta(minutes=10)
    db.commit()
    return {"reset_token": token, "message": "Code verified. Create your new password."}


@router.post("/password-reset/complete")
def complete_password_reset(data: PasswordReset, request: Request, db: Session = Depends(get_db)):
    limit_request(db, request, "PASSWORD_RESET", verify=True)
    row = db.query(EmailChallenge).filter_by(challenge_id=str(data.challenge_id)).with_for_update().first()
    if (row is None or row.purpose != "PASSWORD_RESET" or not row.verified_at
            or row.consumed_at or not row.reset_token_hash or not row.reset_expires_at
            or aware(row.reset_expires_at) <= utcnow()
            or not hmac.compare_digest(row.reset_token_hash, digest(data.reset_token))):
        raise HTTPException(status_code=400, detail="Invalid or expired reset session. Request a new code.")
    user = db.query(User).filter_by(user_id=row.user_id).with_for_update().first()
    if user is None or not user.is_active or user.email != row.email:
        raise HTTPException(status_code=400, detail="Invalid or expired reset session. Request a new code.")
    user.password = password_hash.hash(data.new_password)
    user.email_verified = True
    user.auth_version += 1
    db.execute(update(EmailChallenge).where(
        EmailChallenge.user_id == user.user_id,
        EmailChallenge.consumed_at.is_(None),
    ).values(consumed_at=utcnow()))
    db.commit()
    return {"message": "Password changed. Log in with your new password."}
