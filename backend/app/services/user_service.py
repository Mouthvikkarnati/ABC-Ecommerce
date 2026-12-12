"""User registration and authentication operations."""

from fastapi import HTTPException, status
import secrets
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user_schema import UserCreate, UserLogin

password_hash = PasswordHash.recommended()
_dummy_password_hash = password_hash.hash(secrets.token_urlsafe(32))


class UserService:
    """Apply account workflows using a user repository."""

    def __init__(self, db: Session):
        """Initialize the service with a database session."""
        self.repo = UserRepository(db)

    def register(self, data: UserCreate) -> User:
        """Create an account after ensuring its email is unused."""
        email = str(data.email).lower()

        if self.repo.get_by_email(email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered"
            )

        if self.repo.get_by_mobile(data.mobile):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Mobile number already registered"
            )

        user = User(
            name=data.name,
            email=email,
            password=password_hash.hash(data.password),
            mobile=data.mobile,
            email_verified=False,
        )

        try:
            return self.repo.create(user)
        except Exception:
            self.repo.db.rollback()
            raise

    def login(self, data: UserLogin) -> User:
        """Authenticate an account using its email and password."""
        email = str(data.email).lower()
        user = self.repo.get_by_email(email)
        valid_password = password_hash.verify(data.password, user.password if user else _dummy_password_hash)
        if not user or not valid_password:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Inactive user."
            )
        if not user.email_verified:
            raise HTTPException(status_code=403, detail="Verify your email address before logging in.")
        return user
