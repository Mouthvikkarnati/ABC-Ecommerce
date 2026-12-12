"""
Payment Simulator - Port 9000
Card verification endpoint plus an internal authenticated charge endpoint.
"""
import sys
import hmac
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal
import uuid

# Add parent directory to path so we can import app modules
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from app.models.checkout_attempt import CheckoutAttempt
from app.models.payment_verification import PaymentVerification
from app.schemas.payment_schema import CardDetails, PaymentProcessRequest
from payment_simulator.config import settings
from app.utils.logging_config import request_id_context, setup_logging

logger = logging.getLogger(__name__)

# ============================================================================
# DATABASE SETUP (Shared with Port 8000)
# ============================================================================
engine = create_engine(
    settings.DATABASE_URL,
    connect_args=(
        {"check_same_thread": False}
        if settings.DATABASE_URL.startswith("sqlite")
        else {}
    ),
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================
class ChargePaymentRequest(PaymentProcessRequest):
    checkout_id: str
    total_amount: Decimal = Field(gt=0)


class ChargePaymentResponse(BaseModel):
    success: bool = True
    verification_id: str
    checkout_id: str
    payment_status: str
    total_amount: Decimal
    transaction_id: str
    utr_number: str
    card_last4: str | None
    timestamp: datetime
    message: str


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================
def validate_card(card: CardDetails) -> bool:
    """Validate card format and expiry without retaining card data."""
    if not 13 <= len(card.card_number) <= 19:
        return False
    today = datetime.now(timezone.utc).date()
    if (card.expiry_year, card.expiry_month) < (today.year, today.month):
        return False
    if not card.cvv.isdigit() or len(card.cvv) not in {3, 4}:
        return False
    return True


def charge_response(verification: PaymentVerification) -> ChargePaymentResponse:
    return ChargePaymentResponse(
        success=True,
        verification_id=verification.verification_id,
        checkout_id=verification.checkout_id,
        payment_status=verification.status,
        total_amount=verification.total_amount,
        transaction_id=verification.transaction_id,
        utr_number=verification.utr_number,
        card_last4=verification.card_last4,
        timestamp=verification.payment_timestamp,
        message="Simulated payment successful",
    )


# ============================================================================
# FASTAPI APP
# ============================================================================
@asynccontextmanager
async def lifespan(_app):
    setup_logging()
    logger.info("payment_simulator.started", extra={"port": 9000})
    yield


app = FastAPI(
    title="Payment Simulator (Port 9000)",
    version="1.0",
    docs_url="/docs",
    lifespan=lifespan,
)
@app.middleware("http")
async def log_payment_requests(request, call_next):
    request_id = request.headers.get("X-Request-ID", "").strip()
    if not request_id or len(request_id) > 128:
        request_id = uuid.uuid4().hex
    context_token = request_id_context.set(request_id)
    started_at = time.perf_counter()
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request.completed",
            extra={
                "http_method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
            },
        )
        return response
    except Exception:
        logger.exception(
            "request.failed",
            extra={"http_method": request.method, "path": request.url.path},
        )
        raise
    finally:
        request_id_context.reset(context_token)


@app.post(
    "/api/payments/charge",
    response_model=ChargePaymentResponse,
    status_code=status.HTTP_200_OK,
)
def charge_payment(
    request: ChargePaymentRequest,
    x_api_key: str = Header(default="", alias="X-API-Key"),
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
):
    """Simulate a charge only when the customer submits payment."""
    if not settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payment simulator API key is not configured",
        )
    if not hmac.compare_digest(x_api_key, settings.API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid payment simulator API key",
        )
    if idempotency_key != request.verification_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key must match verification_id",
        )

    db = SessionLocal()
    try:
        try:
            existing = db.query(PaymentVerification).filter(
                PaymentVerification.verification_id == request.verification_id
            ).first()
        except Exception as e:
            logger.error(f"Database query error: {str(e)}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}"
            )
        attempt = db.query(CheckoutAttempt).filter(
            CheckoutAttempt.idempotency_key == request.checkout_id,
            CheckoutAttempt.verification_id == request.verification_id,
        ).first()
        if not attempt or attempt.payment_method != request.payment_method:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Payment method does not match the checkout",
            )
        if existing:
            if existing.checkout_id != request.checkout_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Verification ID belongs to another checkout",
                )
            return charge_response(existing)
        


        # Ensure that the checkout attempt exists and is eligible for payment

        if (
            attempt.status != "PAYMENT_PENDING"
            or not attempt.stock_reserved
            or attempt.total_amount != request.total_amount
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Checkout is not eligible for payment",
            )

        # Validate the card details before proceeding with the payment

        if request.payment_method == "Card" and request.card and not validate_card(request.card):
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Card details are invalid or expired",
            )
        # Create a new payment verification record
        timestamp = datetime.now(timezone.utc)
        suffix = uuid.uuid4().hex[:8].upper()
        verification = PaymentVerification(
            verification_id=request.verification_id,
            checkout_id=attempt.idempotency_key,
            card_last4=request.card.card_number[-4:] if request.card else None,
            status="SUCCESS",
            total_amount=attempt.total_amount,
            transaction_id=f"TXN_{suffix}",
            utr_number=f"UTR_{uuid.uuid4().hex[:8].upper()}",
            payment_timestamp=timestamp,
        )
        #save payment and return response
        db.add(verification)
        db.commit()
        db.refresh(verification)
        logger.info(
            "payment.charge.succeeded",
            extra={
                "verification_id": verification.verification_id,
                "checkout_id": verification.checkout_id,
                "amount": str(verification.total_amount),
                "transaction_id": verification.transaction_id,
            },
        )
        return charge_response(verification)

    
    except IntegrityError:
        db.rollback()
        existing = db.query(PaymentVerification).filter(
            PaymentVerification.verification_id == request.verification_id
        ).first()
        if existing and existing.checkout_id == request.checkout_id:
            return charge_response(existing)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment request is already being processed",
        )
    finally:
        db.close()


# ============================================================================
# HEALTH CHECK
# ============================================================================
@app.get("/health")
async def health():
    """Health check"""
    return {"status": "ok", "port": 9000}


# ============================================================================
# ROOT
# ============================================================================
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Payment Simulator",
        "port": 9000,
        "version": "3.0",
        "payment_endpoint": "POST /api/payments/charge",
        "health_endpoint": "GET /health"
    }


# ============================================================================
# STARTUP EVENT
# ============================================================================
# RUN THE SERVER
# ============================================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=9000,
        log_level="info"
    )
