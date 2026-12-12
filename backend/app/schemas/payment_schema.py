from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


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


class PaymentDetailsRequest(BaseModel):
    verification_id: str = Field(pattern=r"^\d{5}$")
    payment_method: Literal["Card", "UPI"] = "Card"
    card: CardDetails | None = None
    upi_id: str | None = Field(
        default=None,
        max_length=321,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,255}@[A-Za-z0-9][A-Za-z0-9.-]{1,63}$",
    )
    billing_address: BillingAddress

    @model_validator(mode="after")
    def validate_payment_details(self):
        if self.payment_method == "Card" and (self.card is None or self.upi_id is not None):
            raise ValueError("Card payment requires card details only")
        if self.payment_method == "UPI" and (self.upi_id is None or self.card is not None):
            raise ValueError("UPI payment requires a UPI ID only")
        return self


class PaymentProcessRequest(PaymentDetailsRequest):
    otp_challenge_id: str | None = Field(default=None, pattern=r"^[0-9a-f-]{36}$")
    otp_code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")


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
   
