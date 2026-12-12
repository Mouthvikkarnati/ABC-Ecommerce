"""Endpoints available exclusively to Super Admin."""

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.authorization import require_permission
from app.models.user import User
from app.schemas.user_role_schema import ManagedUser, ManagedUserPage, UserRoleChange
from app.services.user_role_service import UserRoleService

router = APIRouter(prefix="/api/super-admin", tags=["Super Admin"])


@router.get("/users", response_model=ManagedUserPage)
def list_users(
    search: str = Query(default="", max_length=100),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission),
):
    return UserRoleService(db).list_users(search, offset, limit)


@router.patch("/users/{user_id}/role", response_model=ManagedUser)
def change_user_role(
    data: UserRoleChange,
    user_id: int = Path(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission),
):
    return UserRoleService(db).change_role(
        current_user.user_id, current_user.auth_version, user_id, data.role,
    )
