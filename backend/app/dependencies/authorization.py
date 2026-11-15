import logging

from fastapi import Depends, HTTPException, Request, status

from app.dependencies.auth import get_current_user
from app.dependencies.casbin_enforce import enforcer

logger = logging.getLogger(__name__)

def require_permission(request: Request,current_user=Depends(get_current_user)):
    role = current_user.role
    if hasattr(role,"value"):
        role=role.value

    role=str(role).lower()
    allowed = enforcer.enforce(role, request.url.path, request.method)
    logger.info(
        "authorization.evaluated",
        extra={
            "user_id": current_user.user_id,
            "role": role,
            "path": request.url.path,
            "http_method": request.method,
            "authorized": allowed,
        },
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="you do not have permission to access this resource"
        )
    return current_user
   