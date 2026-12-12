"""Pydantic request and response models for user endpoints."""

import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _clean_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Name cannot be empty")
    return value


def _check_mobile(value: str) -> str:
    if not value.isdigit() or len(value) != 10:
        raise ValueError("Mobile must contain exactly 10 digits")
    if value[0] not in "6789":
        raise ValueError("Enter a valid Indian mobile number")
    return value


class UserCreate(BaseModel):
    """Validated account registration details."""

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    mobile: str = Field(min_length=10, max_length=10)
   

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Strip surrounding whitespace and reject an empty name."""
        return _clean_name(value)

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, value: str) -> str:
        """Require a ten-digit Indian mobile number."""
        return _check_mobile(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value) :
        """Require mixed case, a digit, and a special character."""

        if not re.search(r'[A-Z]', value):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r'[a-z]', value):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r'\d', value):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r"[^A-Za-z0-9]", value):
            raise ValueError("Password must contain at least one special character")
        return value


class UserUpdate(BaseModel):
    """Editable profile fields. Email and password are changed through their own flows."""

    name: str = Field(min_length=1, max_length=100)
    mobile: str = Field(min_length=10, max_length=10)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Strip surrounding whitespace and reject an empty name."""
        return _clean_name(value)

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, value: str) -> str:
        """Require a ten-digit Indian mobile number."""
        return _check_mobile(value)


class UserLogin(BaseModel):
    """Credentials submitted for account authentication."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Public account fields returned by the API."""

    user_id: int
    name: str
    email: EmailStr
    mobile: str
    role:str

    model_config = ConfigDict(from_attributes=True)
