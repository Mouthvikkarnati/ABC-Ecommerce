"""HTTP endpoints for checkout and order history."""
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.async_order_service import AsyncOrderService
from app.db.session import get_async_db
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.order_schema import (
    CheckoutRequest,
    CheckoutPendingResponse,
    OrderHistoryResponse,
    OrderResponse
)
from app.services.order_service import OrderService
from app.dependencies.authorization import require_permission


router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post(
    "/checkout",
    response_model=CheckoutPendingResponse,
    status_code=status.HTTP_201_CREATED
)
def checkout(
    data: CheckoutRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission)
):
   
    service = OrderService(db)
    
    return service.prepare_checkout(current_user.user_id, data.payment_method)


@router.get(
    "/{user_id}/{order_id}",
    response_model=OrderResponse
)
def get_order_details(
    user_id: int,
    order_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission)
):
    """Return the details of a specific order."""
    service = OrderService(db)
    order =  service.get_order_details(order_id)
    if current_user.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this user's orders"
        )
    if order["user_id"] != user_id:
        raise HTTPException(status_code=404, detail="Order not found")
    return order




@router.get(
    "/me",
    response_model=list[OrderHistoryResponse]
)
async def get_my_order_history(
    current_user=Depends(require_permission),
    db: AsyncSession = Depends(get_async_db)
):
    """Return the order history for the current user."""
    service = AsyncOrderService(db)
    return await service.get_by_user(current_user.user_id)
