"""Payment API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.schemas import PaymentCreate, PaymentAttemptResponse
from infra.database import get_db
from services.billing_service import BillingService

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("", response_model=PaymentAttemptResponse, status_code=status.HTTP_201_CREATED)
def process_payment(
    data: PaymentCreate,
    db: Session = Depends(get_db),
):
    """
    Process a payment for an invoice.
    
    This endpoint is idempotent: if a payment with the same idempotency_key
    already exists, it will return the existing payment attempt.
    """
    billing_service = BillingService(db)
    try:
        payment_attempt, invoice = billing_service.process_payment(
            billing_account_id=data.billing_account_id,
            invoice_id=data.invoice_id,
            amount=data.amount,
            idempotency_key=data.idempotency_key,
            currency=data.currency,
            payment_method=data.payment_method,
            external_payment_id=data.external_payment_id,
        )
        db.commit()
        db.refresh(payment_attempt)
        return payment_attempt
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{payment_attempt_id}", response_model=PaymentAttemptResponse)
def get_payment_attempt(
    payment_attempt_id: UUID,
    db: Session = Depends(get_db),
):
    """Get a payment attempt by ID."""
    from domain.payment import PaymentAttempt

    payment_attempt = (
        db.query(PaymentAttempt)
        .filter(PaymentAttempt.id == payment_attempt_id)
        .first()
    )
    if not payment_attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment attempt {payment_attempt_id} not found",
        )
    return payment_attempt
