"""Super Admin user lookup and serialized role changes."""

import logging

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user_role_schema import AssignableRole

logger = logging.getLogger(__name__)


class UserRoleService:
    def __init__(self, db: Session):
        self.db = db

    def list_users(self, search: str, offset: int, limit: int) -> dict:
        query = self.db.query(User)
        term = search.strip().lower()
        if term:
            query = query.filter(or_(
                func.lower(User.name).contains(term, autoescape=True),
                func.lower(User.email).contains(term, autoescape=True),
            ))
        total = query.count()
        users = query.order_by(User.user_id).offset(offset).limit(limit).all()
        return {"items": users, "total": total, "offset": offset, "limit": limit}

    def change_role(self, actor_id: int, actor_version: int, user_id: int, role: AssignableRole) -> User:
        # Lock Super Admins in a stable order so concurrent demotions cannot remove the last one.
        super_admins = self.db.query(User).filter_by(role="super_admin").order_by(
            User.user_id,
        ).populate_existing().with_for_update().all()
        actor = self.db.query(User).filter_by(user_id=actor_id).populate_existing().with_for_update().first()
        if (actor is None or not actor.is_active or not actor.email_verified
                or actor.auth_version != actor_version):
            raise HTTPException(status_code=401, detail="Your session is no longer valid. Please log in again.")
        if actor.role != "super_admin":
            raise HTTPException(status_code=403, detail="Only Super Admin can change user roles.")
        user = self.db.query(User).filter_by(user_id=user_id).populate_existing().with_for_update().first()
        if user is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if user.role == role:
            return user
        if (user.role == "super_admin" and user.is_active and user.email_verified
                and sum(admin.is_active and admin.email_verified for admin in super_admins) <= 1):
            raise HTTPException(status_code=409, detail="The last active, verified Super Admin cannot be demoted.")
        previous_role = user.role
        user.role = role
        user.auth_version += 1
        self.db.commit()
        logger.info("user.role_changed", extra={
            "actor_id": actor_id, "user_id": user_id,
            "previous_role": previous_role, "new_role": role,
        })
        self.db.refresh(user)
        return user
