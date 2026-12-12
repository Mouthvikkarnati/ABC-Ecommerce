"""Request contracts for one-time email verification."""

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.user_schema import UserCreate


class EmailRequest(BaseModel):
    email: EmailStr


class OtpVerification(BaseModel):
    challenge_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


class OtpReceipt(BaseModel):
    challenge_id: str
    message: str
    expires_in: int
    resend_after: int


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return UserCreate.validate_password(value)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class PasswordReset(BaseModel):
    challenge_id: UUID
    reset_token: str = Field(min_length=40, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return UserCreate.validate_password(value)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self
