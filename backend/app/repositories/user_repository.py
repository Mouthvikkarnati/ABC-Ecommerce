"""Database queries for customer accounts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Read and persist user accounts using a SQLAlchemy session."""

    def __init__(self, db: Session):
        """Keep the session used by repository operations."""
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        """Return a user by primary key, if present."""
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return the account with the given email, if present."""
        return self.db.scalar(
            select(User).where(User.email == email)
        )

    def get_by_mobile(self, mobile: str) -> User | None:
        """Return the account with the given mobile number, if present."""
        return self.db.scalar(
            select(User).where(User.mobile == mobile)
        )

    def create(self, user: User) -> User:
        """Insert and return a new user account."""
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user
