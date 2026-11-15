"""HTTP endpoints for payment processing."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.authorization import require_permission
from app.integrations.payment_client import (
    CircuitOpenError,
    PaymentGateWayError,
    PaymentOutcomeUnknownError,
    PaymentRejectedError,
)
from app.models.checkout_attempt import CheckoutAttempt
from app.models.payment_verification import PaymentVerification
from app.schemas.payment_schema import PaymentProcessRequest, PaymentResponse
from app.services.notifications_service import send_order_notification
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post("/process", response_model=PaymentResponse)
@router.post("/execute", response_model=PaymentResponse, include_in_schema=False)
@router.post("/authorize", response_model=PaymentResponse, include_in_schema=False)
async def process_payment(
    request: PaymentProcessRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(require_permission),
    db: Session = Depends(get_db),
):
    """Call the simulator only after a customer submits payment details."""
    order_service = OrderService(db)
    attempt = db.query(CheckoutAttempt).filter(
        CheckoutAttempt.verification_id == request.verification_id,
        CheckoutAttempt.user_id == current_user.user_id,
    ).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Checkout not found")
    if attempt.total_amount is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Checkout amount is missing; start checkout again",
        )

    if attempt.status == "COMPLETED":
        stored_charge = db.query(PaymentVerification).filter(
            PaymentVerification.verification_id == request.verification_id
        ).first()
        if not stored_charge:
            raise HTTPException(status_code=409, detail="Completed payment record is missing")
        completed = order_service.create_order_after_payment(
            checkout_id=attempt.idempotency_key,
            user_id=current_user.user_id,
            transaction_id=stored_charge.transaction_id,
            utr_number=stored_charge.utr_number,
        )
        return PaymentResponse(
            success=True,
            status="SUCCESS",
            verification_id=request.verification_id,
            checkout_id=attempt.idempotency_key,
            order_id=completed["order_id"],
            amount=attempt.total_amount,
            payment_status="SUCCESS",
            transaction_id=completed["transaction_id"],
            utr_number=completed["utr_number"],
            card_last4=completed["card_last4"],
            timestamp=completed["timestamp"],
            message=completed["message"],
        )

    attempt = order_service.reserve_checkout_stock(
        request.verification_id,
        current_user.user_id,
    )
    if attempt.total_amount is None:
        order_service.release_checkout_stock(
            request.verification_id,
            current_user.user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Checkout amount is missing; start checkout again",
        )
    try:
        charge = await PaymentService().process_verified_checkout(
            verification_id=request.verification_id,
            checkout_id=attempt.idempotency_key,
            total_amount=attempt.total_amount,
            card=request.card.model_dump(),
            billing_address=request.billing_address.model_dump(),
        )
    except PaymentRejectedError:
        order_service.release_checkout_stock(
            request.verification_id,
            current_user.user_id,
        )
        return PaymentResponse(
            success=False,
            status="FAILED",
            verification_id=request.verification_id,
            checkout_id=attempt.idempotency_key,
            amount=attempt.total_amount,
            payment_status="FAILED",
            message="Payment was declined. Check the payment details and retry.",
        )
    except CircuitOpenError:
        order_service.release_checkout_stock(
            request.verification_id,
            current_user.user_id,
        )
        return PaymentResponse(
            success=False,
            status="FAILED",
            verification_id=request.verification_id,
            checkout_id=attempt.idempotency_key,
            amount=attempt.total_amount,
            payment_status="FAILED",
            message="Payment service is temporarily unavailable; retry shortly.",
        )
    except PaymentOutcomeUnknownError:
        return PaymentResponse(
            success=False,
            status="PENDING",
            verification_id=request.verification_id,
            checkout_id=attempt.idempotency_key,
            amount=attempt.total_amount,
            payment_status="PENDING",
            message=(
                "Payment outcome could not be confirmed. Retry using the same "
                "verification ID."
            ),
        )
    except PaymentGateWayError as exc:
        order_service.release_checkout_stock(
            request.verification_id,
            current_user.user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payment simulator is not configured",
        ) from exc

    order_result = order_service.create_order_after_payment(
        checkout_id=attempt.idempotency_key,
        user_id=current_user.user_id,
        transaction_id=charge["transaction_id"],
        utr_number=charge["utr_number"],
        billing_address=request.billing_address,
    )
    background_tasks.add_task(
        send_order_notification,
        current_user.user_id,
        order_result["order_id"],
    )

    return PaymentResponse(
        success=True,
        status="SUCCESS",
        verification_id=request.verification_id,
        checkout_id=attempt.idempotency_key,
        order_id=order_result["order_id"],
        amount=attempt.total_amount,
        payment_status="SUCCESS",
        transaction_id=charge["transaction_id"],
        utr_number=charge["utr_number"],
        card_last4=charge["card_last4"],
        timestamp=charge["timestamp"],
        message="Payment successful and order placed",
    )
