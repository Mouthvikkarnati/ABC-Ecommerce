from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class CardDetails(BaseModel):
    card_number: str = Field(min_length=13, max_length=19)
    expiry_month: int = Field(ge=1, le=12)
    expiry_year: int = Field(ge=2026, le=2100)
    cvv: str = Field(min_length=3, max_length=3)
    cardholder_name: str = Field(min_length=1, max_length=100)

    @field_validator("card_number")
    @classmethod
    def validate_card_number(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("Card number must contain digits only")
        return value

    @field_validator("cvv")
    @classmethod
    def validate_cvv(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("CVV must contain digits only")
        return value


class BillingAddress(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    line1: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=1, max_length=20)
    country: str = Field(min_length=2, max_length=2)


class PaymentProcessRequest(BaseModel):
    verification_id: str = Field(pattern=r"^\d{5}$")
    card: CardDetails
    billing_address: BillingAddress


class PaymentResponse(BaseModel):
    success: bool
    status: str
    verification_id: str
    checkout_id: str
    order_id: int | None = None
    amount: Decimal | None = None
    payment_status: str
    transaction_id: str | None = None
    utr_number: str | None = None
    card_last4: str | None = None
    timestamp: datetime | None = None
    message: str
   
