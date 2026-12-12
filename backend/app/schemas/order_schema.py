"""Pydantic request and response models for order endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.payment_schema import BillingAddress


class CheckoutRequest(BaseModel):
    """Payment method supplied when checking out a cart."""
    payment_method: Literal["Card", "UPI"]


class CheckoutPendingResponse(BaseModel):
    """Response returned when checkout is pending."""
    checkout_id: str
    verification_id: str
    user_id: int
    payment_method: Literal["Card", "UPI"] = "Card"
    total_amount: float
    currency: str = "USD"
    status: Literal["AWAITING_PAYMENT", "PAYMENT_PENDING", "FINALIZING"]
    payment_url: str
    message: str = "Verify payment and billing details"


class ExecutePaymentRequest(BaseModel):
    """Request to execute payment using its verification identifier."""
    verification_id: str = Field(..., examples=["VER_67890"])


class OrderItemResponse(BaseModel):
    """Public details for one purchased product."""

    order_detail_id: int
    product_id: int
    product_name: str
    quantity: int
    price: float
    sub_total: float


class OrderDetailResponse(OrderItemResponse):
    """Order detail response with the common item fields."""


class OrderResponse(BaseModel):
    """Complete public order representation."""

    order_id: int
    user_id: int
    order_date: datetime
    payment_method: str
    payment_status: str | None = None
    transaction_id: str | None = None
    utr_number: str | None = None
    total_amount: float
    billing_address: BillingAddress | None = None
    delivery_status: str
    delivered_at: datetime | None = None
    cancellation_status: str | None = None
    cancellation_review_status: str | None = None
    return_status: str | None = None
    refund_status: str | None = None
    can_cancel: bool
    can_return: bool
    items: list[OrderItemResponse]


class CheckoutResponse(OrderResponse):
    """Order response returned after successful checkout."""

    payment_status: str
    transaction_id: str | None = None
    utr_number: str | None = None
    payment_date: str | None = None
    payment_time: str | None = None
    message: str


class OrderHistoryResponse(BaseModel):
    """Order summary included in a user's history."""

    order_id: int
    order_date: datetime
    payment_method: str
    payment_status: str | None = None
    transaction_id: str | None = None
    utr_number: str | None = None
    total_amount: float
    billing_address: BillingAddress | None = None
    delivery_status: str
    delivered_at: datetime | None = None
    cancellation_status: str | None = None
    cancellation_review_status: str | None = None
    return_status: str | None = None
    refund_status: str | None = None
    can_cancel: bool
    can_return: bool
    items: list[OrderItemResponse]

    model_config = ConfigDict(from_attributes=True)
