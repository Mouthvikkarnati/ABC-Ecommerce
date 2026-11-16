from fastapi import APIRouter, Depends
from fastapi import status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.auth_schema import TokenResponse
from app.schemas.user_schema import UserCreate, UserLogin, UserResponse
from app.services.user_service import UserService
from app.services.auth_service import AuthService

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(data: UserCreate, db: Session = Depends(get_db)):
    """Register a user and return the public account details."""
    return UserService(db).register(data)
@router.post("/login", response_model=TokenResponse)

def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    login_data=UserLogin(email=form_data.username, password=form_data.password)
    user = UserService(db).login(login_data)
    
    return AuthService.create_access_token(
        user_id=user.user_id,
        role=user.role,
        email=user.email,
    )