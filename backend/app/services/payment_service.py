"""Coordinate verified-checkout charges with the payment simulator."""

from decimal import Decimal
from typing import Any

from app.integrations.payment_client import PaymentClient


class PaymentService:
    """Orchestrate the external simulator call for a verified checkout."""

    def __init__(self, client: PaymentClient | None = None):
        self.client = client or PaymentClient()

    async def process_verified_checkout(
        self,
        *,
        verification_id: str,
        checkout_id: str,
        total_amount: Decimal,
        card: dict[str, Any] | None,
        billing_address: dict[str, Any],
        payment_method: str = "Card",
        upi_id: str | None = None,
    ) -> dict[str, Any]:
        """Charge the checkout through the idempotent simulator API."""
        return await self.client.process_verified_checkout(
            verification_id=verification_id,
            checkout_id=checkout_id,
            total_amount=total_amount,
            card=card,
            billing_address=billing_address,
            payment_method=payment_method,
            upi_id=upi_id,
        )
