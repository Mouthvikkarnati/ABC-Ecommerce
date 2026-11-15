"""HTTP endpoints for shopping-cart operations."""

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from app.dependencies.authorization import require_permission


from app.db.session import get_db
from app.schemas.cart_schema import (
    AddItemsRequest,
    CartResponse,
    CartUpdateRequest
)
from app.services.cart_service import CartService

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.post("/items", response_model=CartResponse, status_code=status.HTTP_201_CREATED)
def add_multiple_items(
    data: AddItemsRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission)
):
    """Add several products to a user's cart in one request."""
    
    return CartService(db).add_multiple_items(current_user.user_id, data.items)


@router.get("", response_model=CartResponse)
def get_cart( db: Session = Depends(get_db), current_user=Depends(require_permission)):
   
    """Return a user's current cart."""
    return CartService(db).get_cart(current_user.user_id)


@router.put("/items/{product_id}", response_model=CartResponse)
def update_cart_item(
    product_id: int,
    data: CartUpdateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission)
):
    """Change the quantity of one product in a user's cart."""
    
    return CartService(db).update_cart_item(
        current_user.user_id, product_id, data.quantity
    )


@router.delete("/items/{product_id}", response_model=CartResponse)
def remove_from_cart(
    product_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_permission)
):
    """Remove a product from a user's cart."""
    return CartService(db).remove_from_cart(current_user.user_id, product_id)


@router.delete("")
def clear_cart(db: Session = Depends(get_db), current_user=Depends(require_permission)):
    """Remove every item from a user's cart."""
    return CartService(db).clear_cart(current_user.user_id)
