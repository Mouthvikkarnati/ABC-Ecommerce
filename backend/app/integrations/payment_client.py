import asyncio
import os
import threading
import time
from decimal import Decimal
from typing import Any

import httpx

from dotenv import load_dotenv
load_dotenv()

class PaymentGateWayError(Exception):
    """Base error for simulator payment processing."""


class PaymentRejectedError(PaymentGateWayError):
    """The simulator explicitly rejected a payment request."""


class PaymentOutcomeUnknownError(PaymentGateWayError):
    """The simulator outcome could not be confirmed."""


class CircuitOpenError(PaymentOutcomeUnknownError):
    """The simulator circuit is open and requests are temporarily blocked."""


class CircuitBreaker:
    """Small process-local breaker for repeated simulator failures."""

    def __init__(self, failure_threshold: int = 3, reset_timeout: float = 15.0):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.failures = 0
        self.opened_at: float | None = None
        self.half_open_in_flight = False
        self._lock = threading.Lock()

    def before_request(self) -> None:
        with self._lock:
            if self.opened_at is None:
                return
            if time.monotonic() - self.opened_at < self.reset_timeout:
                raise CircuitOpenError("Payment simulator circuit is open")
            if self.half_open_in_flight:
                raise CircuitOpenError("Payment simulator recovery check is in progress")
            self.half_open_in_flight = True

    def record_success(self) -> None:
        with self._lock:
            self.failures = 0
            self.opened_at = None
            self.half_open_in_flight = False

    def record_failure(self) -> None:
        with self._lock:
            self.failures += 1
            self.half_open_in_flight = False
            if self.failures >= self.failure_threshold or self.opened_at is not None:
                self.opened_at = time.monotonic()


def _simulator_reason(response: httpx.Response) -> str:
    """Return the simulator's error detail when it is a plain string."""
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    return detail if isinstance(detail, str) and detail else "Check the payment details and retry."


class PaymentClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 5.0,
        max_attempts: int = 3,
        retry_delay: float = 0.1,
        transport: httpx.AsyncBaseTransport | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ):
        self.base_url = (base_url or os.getenv(
            "PAYMENT_GATEWAY_URL",
            os.getenv(
                "GATEWAY_BASE_URL",
            "http://127.0.0.1:9000"
            ),
        )).rstrip("/")
        self.api_key = api_key if api_key is not None else os.getenv("PAYMENT_API_KEY", "")
        self.timeout = timeout
        self.max_attempts = max(1, max_attempts)
        self.retry_delay = retry_delay
        self.transport = transport
        self.circuit_breaker = circuit_breaker or CircuitBreaker()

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
        """Send payment details to the simulator only when payment is submitted."""
        if not self.api_key:
            raise PaymentGateWayError(
                "Payment simulator API key is not configured"
            )

        payload = {
            "verification_id": verification_id,
            "checkout_id": checkout_id,
            "total_amount": str(total_amount),
            "card": card,
            "payment_method": payment_method,
            "upi_id": upi_id,
            "billing_address": billing_address,
        }

        for attempt in range(self.max_attempts):
            try:
                self.circuit_breaker.before_request()
                async with httpx.AsyncClient(
                    timeout=self.timeout,
                    transport=self.transport,
                ) as client:
                    response = await client.post(
                        f"{self.base_url}/api/payments/charge",
                        json=payload,
                        headers={
                            "X-API-Key": self.api_key,
                            "Idempotency-Key": verification_id,
                        },
                    )

                if response.status_code >= 500:
                    response.raise_for_status()
                if response.status_code >= 400:
                    self.circuit_breaker.record_success()
                    raise PaymentRejectedError(_simulator_reason(response))
                result = response.json()
                if (
                    result.get("payment_status") != "SUCCESS"
                    or not result.get("transaction_id")
                    or not result.get("utr_number")
                ):
                    self.circuit_breaker.record_failure()
                    raise PaymentOutcomeUnknownError(
                        "Payment simulator returned an incomplete charge response"
                    )
                self.circuit_breaker.record_success()
                return result

            except PaymentRejectedError:
                raise
            except CircuitOpenError:
                raise
            except httpx.HTTPStatusError as exc:
                if attempt + 1 == self.max_attempts:
                    self.circuit_breaker.record_failure()
                    raise PaymentOutcomeUnknownError(
                        "Payment outcome could not be confirmed"
                    ) from exc
            except (httpx.TimeoutException, httpx.TransportError, ValueError) as exc:
                if attempt + 1 == self.max_attempts:
                    self.circuit_breaker.record_failure()
                    raise PaymentOutcomeUnknownError(
                        "Payment outcome could not be confirmed"
                    ) from exc

            await asyncio.sleep(self.retry_delay * (attempt + 1))

        self.circuit_breaker.record_failure()
        raise PaymentOutcomeUnknownError("Payment outcome could not be confirmed")
