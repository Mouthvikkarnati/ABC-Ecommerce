"""User registration and authentication operations."""

from fastapi import HTTPException, status
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user_schema import UserCreate, UserLogin

password_hash = PasswordHash.recommended()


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
            mobile=data.mobile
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
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User does not exist. Please register."
            )
        if not password_hash.verify(data.password, user.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Wrong password."
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Inactive user."
            )
        return user
