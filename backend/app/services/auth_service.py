import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import HTTPException, status
from app.schemas.auth_schema import TokenResponse

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = os.getenv("JWT_ALGORITHM","HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES","10"))

class AuthService:
    @staticmethod
    def create_access_token(user_id: int, role: str, email: str) -> TokenResponse:

        if not SECRET_KEY:
            raise RuntimeError("SECRET_KEY is not set")

        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        payload = {
            "sub": str(user_id),
            "email": email,
            "role": role,
            "exp": expire
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return TokenResponse(access_token=token, token_type="bearer")

    @staticmethod
    def verify_access_token(token: str) -> dict:
        if not SECRET_KEY:
            raise RuntimeError("SECRET_KEY is not set")
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["sub","exp"]})
            user_id = int(payload["sub"])
            role = payload.get("role")
            if user_id <=0 or not role:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            return payload
        
        except jwt.ExpiredSignatureError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        except jwt.InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
    