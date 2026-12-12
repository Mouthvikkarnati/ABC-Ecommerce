import os

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from fastapi import status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.auth_schema import TokenResponse
from app.schemas.user_schema import UserCreate, UserLogin
from app.schemas.email_schema import OtpReceipt
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.routers.email_router import limit_request, request_account_code
from app.services.otp_service import require_otp_configuration
from app.services.user_service import UserService, password_hash
from app.services.auth_service import REFRESH_TOKEN_EXPIRE_DAYS, AuthService

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/auth"


def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=os.getenv("REFRESH_COOKIE_SECURE", "false").lower() == "true",
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path=REFRESH_COOKIE_PATH, httponly=True, samesite="lax")


@router.post("/register", response_model=OtpReceipt, status_code=status.HTTP_202_ACCEPTED)
def register_user(data: UserCreate, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Send a verification code; the account is created only after the code is verified."""
    require_otp_configuration()
    limit_request(db, request, "REGISTRATION")
    email = str(data.email).lower()
    existing = db.query(User).filter((User.email == email) | (User.mobile == data.mobile)).first()
    if existing is None:
        registration = {"name": data.name, "mobile": data.mobile, "password_hash": password_hash.hash(data.password)}
        return request_account_code(db, email, "REGISTRATION", tasks, registration=registration)
    return request_account_code(db, email, "REGISTRATION", tasks)


@router.post("/login", response_model=TokenResponse)
def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    login_data=UserLogin(email=form_data.username, password=form_data.password)
    user = UserService(db).login(login_data)
    set_refresh_cookie(response, AuthService.create_refresh_token(user.user_id, user.auth_version))

    return AuthService.create_access_token(
        user_id=user.user_id,
        role=user.role,
        email=user.email,
        auth_version=user.auth_version,
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Issue a new access token and rotate the refresh cookie."""
    user = None
    if refresh_token:
        try:
            payload = AuthService.verify_refresh_token(refresh_token)
            user = UserRepository(db).get_by_id(int(payload["sub"]))
            if (user is not None and (not user.is_active or not user.email_verified
                                      or payload.get("ver") != user.auth_version)):
                user = None
        except HTTPException:
            user = None
    if user is None:
        # Raised exceptions drop headers set on `response`, so return the cleared cookie explicitly.
        expired = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"message": "Your session has ended. Please log in again."},
            headers={"WWW-Authenticate": "Bearer"},
        )
        clear_refresh_cookie(expired)
        return expired
    set_refresh_cookie(response, AuthService.create_refresh_token(user.user_id, user.auth_version))
    return AuthService.create_access_token(
        user_id=user.user_id,
        role=user.role,
        email=user.email,
        auth_version=user.auth_version,
    )


@router.post("/logout")
def logout(response: Response):
    """Clear the refresh cookie. Access tokens expire on their own."""
    clear_refresh_cookie(response)
    return {"message": "Logged out"}
