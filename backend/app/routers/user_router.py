"""HTTP endpoints for user accounts."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.routers.auth_router import set_refresh_cookie
from app.schemas.email_schema import OtpReceipt, OtpVerification, PasswordChangeRequest
from app.schemas.user_schema import UserResponse, UserUpdate
from app.services.auth_service import AuthService
from app.services.otp_service import (
    INVALID_CODE, deliver_challenge, issue_challenge, receipt, require_otp_configuration,
    send_password_changed_notice, utcnow, verify_code,
)
from app.services.user_service import password_hash

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's public profile."""
    return current_user


@router.put("/me", response_model=UserResponse)
def update_my_profile(
    data: UserUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> User:
    """Update the authenticated user's name and mobile number."""
    taken = db.query(User).filter(User.mobile == data.mobile, User.user_id != current_user.user_id).first()
    if taken:
        raise HTTPException(status_code=409, detail="Mobile number already registered")
    current_user.name = data.name
    current_user.mobile = data.mobile
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/me/password/request", response_model=OtpReceipt, status_code=202)
def request_password_change(
    data: PasswordChangeRequest, tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Check the current password and email a code. The new password is applied only after the code is verified."""
    require_otp_configuration()
    if not password_hash.verify(data.current_password, current_user.password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    new_hash = password_hash.hash(data.new_password)
    row, code = issue_challenge(
        db, "PASSWORD_CHANGE", current_user.email, current_user, new_password_hash=new_hash,
    )
    tasks.add_task(deliver_challenge, row.challenge_id, code, db.get_bind())
    return receipt(row)


@router.post("/me/password/verify")
def verify_password_change(
    data: OtpVerification, response: Response, tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Apply the pending password after the code is verified, then send a confirmation email."""
    row = verify_code(db, str(data.challenge_id), data.code, "PASSWORD_CHANGE")
    if row.user_id != current_user.user_id or row.pending_password_hash is None:
        raise HTTPException(status_code=400, detail=INVALID_CODE)
    user = db.query(User).filter_by(user_id=current_user.user_id).with_for_update().first()
    user.password = row.pending_password_hash
    user.auth_version += 1
    row.pending_password_hash = None
    row.consumed_at = utcnow()
    db.commit()
    # Bumping auth_version revokes old refresh tokens, so reissue one for this session.
    set_refresh_cookie(response, AuthService.create_refresh_token(user.user_id, user.auth_version))
    tasks.add_task(send_password_changed_notice, user.email)
    return {"message": "Password changed successfully."}
