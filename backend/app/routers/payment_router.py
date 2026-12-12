"""HTTP endpoints for payment processing."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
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
from app.schemas.payment_schema import PaymentDetailsRequest, PaymentProcessRequest, PaymentResponse
from app.schemas.email_schema import OtpReceipt
from app.services.notifications_service import dispatch_order_emails
from app.services.email_service import get_email_settings
from app.services.otp_service import (
    deliver_challenge, issue_challenge, payment_digest, receipt,
    require_otp_configuration, throttle, utcnow, verify_code,
)
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post("/otp/request", response_model=OtpReceipt)
def request_payment_otp(
    data: PaymentDetailsRequest, request: Request,
    current_user=Depends(require_permission), db: Session = Depends(get_db),
):
    require_otp_configuration()
    host = request.client.host if request.client else "unknown"
    throttle(db, f"send:PAYMENT:{host}", get_email_settings().OTP_IP_REQUESTS_PER_HOUR)
    attempt = db.query(CheckoutAttempt).filter_by(
        verification_id=data.verification_id, user_id=current_user.user_id,
    ).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Checkout not found")
    if attempt.status != "AWAITING_PAYMENT" or attempt.payment_method != data.payment_method:
        raise HTTPException(status_code=409, detail="Checkout changed or payment is already being processed. Continue the existing payment.")
    if attempt.total_amount is None:
        raise HTTPException(status_code=409, detail="Checkout amount is unavailable.")
    row, code = issue_challenge(db, "PAYMENT", current_user.email, current_user, attempt, payment_digest(data, attempt))
    if not deliver_challenge(row.challenge_id, code, db.get_bind()):
        raise HTTPException(status_code=503, detail="The payment authorization email could not be sent. Retry later or contact support.")
    return receipt(row, "Payment authorization email accepted by the mail server. Check your inbox for the OTP and payment total.")


@router.post("/process", response_model=PaymentResponse)
@router.post("/execute", response_model=PaymentResponse, include_in_schema=False)
@router.post("/authorize", response_model=PaymentResponse, include_in_schema=False)
async def process_payment(
    request: PaymentProcessRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(require_permission),
    db: Session = Depends(get_db),
):
    """Call the simulator after payment authorization, preserving pending retries."""
    order_service = OrderService(db)
    attempt = db.query(CheckoutAttempt).filter(
        CheckoutAttempt.verification_id == request.verification_id,
        CheckoutAttempt.user_id == current_user.user_id,
    ).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Checkout not found")
    if attempt.payment_method != request.payment_method:
        raise HTTPException(status_code=409, detail="Payment method does not match the checkout")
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

    if attempt.status == "AWAITING_PAYMENT":
        if not request.otp_challenge_id or not request.otp_code:
            raise HTTPException(status_code=403, detail="Authorize this payment using the OTP sent to your account email.")
        throttle(db, f"verify:PAYMENT:{current_user.user_id}", get_email_settings().OTP_IP_VERIFICATIONS_PER_HOUR)
        challenge = verify_code(db, request.otp_challenge_id, request.otp_code, "PAYMENT")
        if (challenge.user_id != current_user.user_id or challenge.email != current_user.email
                or challenge.checkout_id != attempt.idempotency_key
                or challenge.payload_digest != payment_digest(request, attempt)):
            db.rollback()
            raise HTTPException(status_code=400, detail="Payment details changed. Request a new payment code.")
        challenge.consumed_at = utcnow()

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
            card=request.card.model_dump() if request.card else None,
            billing_address=request.billing_address.model_dump(),
            payment_method=request.payment_method,
            upi_id=request.upi_id,
        )
    except PaymentRejectedError as exc:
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
            message=f"Payment was declined: {exc}",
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
        dispatch_order_emails, db.get_bind(),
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
        message="Simulated payment successful and order placed",
    )
