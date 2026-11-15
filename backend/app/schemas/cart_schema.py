"""Pydantic request and response models for cart endpoints."""

from pydantic import BaseModel, Field


class CartItemRequest(BaseModel):
    """Product identifier and positive quantity in an add request."""

    product_id: int
    quantity: int = Field(gt=0)


class AddItemsRequest(BaseModel):
    """Collection of product entries to add in one request."""

    items: list[CartItemRequest]


class CartUpdateRequest(BaseModel):
    """Request to set a cart item's positive quantity."""

    quantity: int = Field(gt=0)


class CartItemResponse(BaseModel):
    """Public details and calculated subtotal for a cart item."""

    cart_item_id: int
    product_id: int
    product_name: str
    quantity: int
    price: float
    subtotal: float


class CartResponse(BaseModel):
    """Public cart contents and total amount."""

    user_id: int
    items: list[CartItemResponse]
    total_amount: float
