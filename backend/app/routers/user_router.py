"""HTTP endpoints for user registration and login."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.user_schema import UserCreate, UserLogin, UserResponse

from app.services.user_service import UserService

router = APIRouter(prefix='/api/users', tags=["Users"])


# @router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
# def register_user(data: UserCreate, db: Session = Depends(get_db)):
#     """Register a user and return the public account details."""
#     return UserService(db).register(data)



