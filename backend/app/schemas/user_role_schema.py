"""Contracts for Super Admin user-role management."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.user_schema import UserResponse

AssignableRole = Literal["customer", "support", "admin", "manager", "delivery_agent"]


class UserRoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: AssignableRole


class ManagedUser(UserResponse):
    is_active: bool
    email_verified: bool


class ManagedUserPage(BaseModel):
    items: list[ManagedUser]
    total: int
    offset: int
    limit: int
