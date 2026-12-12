import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import HTTPException, status
from app.schemas.auth_schema import TokenResponse

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = os.getenv("JWT_ALGORITHM","HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES","10"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS","14"))

class AuthService:
    @staticmethod
    def create_access_token(user_id: int, role: str, email: str, auth_version: int = 0) -> TokenResponse:

        if not SECRET_KEY:
            raise RuntimeError("SECRET_KEY is not set")

        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        payload = {
            "sub": str(user_id),
            "email": email,
            "role": role,
            "ver": auth_version,
            "typ": "access",
            "exp": expire
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return TokenResponse(access_token=token, token_type="bearer")

    @staticmethod
    def create_refresh_token(user_id: int, auth_version: int) -> str:
        if not SECRET_KEY:
            raise RuntimeError("SECRET_KEY is not set")
        # auth_version is checked on refresh, so password resets and role changes revoke it.
        payload = {
            "sub": str(user_id),
            "ver": auth_version,
            "typ": "refresh",
            "jti": uuid.uuid4().hex,
            "exp": datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        }
        return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    @staticmethod
    def verify_refresh_token(token: str) -> dict:
        return AuthService._decode(token, "refresh")

    @staticmethod
    def verify_access_token(token: str) -> dict:
        payload = AuthService._decode(token, "access")
        if not payload.get("role"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload

    @staticmethod
    def _decode(token: str, expected_type: str) -> dict:
        if not SECRET_KEY:
            raise RuntimeError("SECRET_KEY is not set")
        try:
            # Tokens without "typ" are treated as access tokens so sessions issued before refresh tokens stay valid.
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require": ["sub","exp"]})
            user_id = int(payload["sub"])
            if user_id <= 0 or payload.get("typ", "access") != expected_type:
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
        except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
