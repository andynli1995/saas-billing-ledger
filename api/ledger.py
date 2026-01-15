"""Ledger API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from api.schemas import BalanceResponse, LedgerEntryResponse
from infra.database import get_db
from services.ledger_service import LedgerService

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get(
    "/billing-accounts/{billing_account_id}/balance",
    response_model=BalanceResponse,
)
def get_balance(
    billing_account_id: UUID,
    currency: str = Query(default="USD", min_length=3, max_length=3),
    db: Session = Depends(get_db),
):
    """Get the current balance for a billing account."""
    from domain.organization import BillingAccount

    # Verify billing account exists
    billing_account = (
        db.query(BillingAccount)
        .filter(BillingAccount.id == billing_account_id)
        .first()
    )
    if not billing_account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Billing account {billing_account_id} not found",
        )

    ledger_service = LedgerService(db)
    balance = ledger_service.get_balance(billing_account_id, currency)
    return BalanceResponse(
        billing_account_id=billing_account_id,
        currency=currency,
        balance=balance,
    )


@router.get(
    "/billing-accounts/{billing_account_id}/entries",
    response_model=list[LedgerEntryResponse],
)
def get_ledger_entries(
    billing_account_id: UUID,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """Get ledger entries for a billing account."""
    from domain.organization import BillingAccount

    # Verify billing account exists
    billing_account = (
        db.query(BillingAccount)
        .filter(BillingAccount.id == billing_account_id)
        .first()
    )
    if not billing_account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Billing account {billing_account_id} not found",
        )

    ledger_service = LedgerService(db)
    entries = ledger_service.get_ledger_entries(billing_account_id, limit, offset)
    return entries
