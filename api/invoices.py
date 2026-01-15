"""Invoice API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.schemas import InvoiceCreate, InvoiceResponse
from infra.database import get_db
from services.invoice_service import InvoiceService

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.post("", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
def create_invoice(
    data: InvoiceCreate,
    db: Session = Depends(get_db),
):
    """Create a new invoice in DRAFT status."""
    invoice_service = InvoiceService(db)
    try:
        invoice = invoice_service.create_invoice(
            billing_account_id=data.billing_account_id,
            invoice_number=data.invoice_number,
            amount=data.amount,
            currency=data.currency,
            description=data.description,
        )
        db.commit()
        db.refresh(invoice)
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: UUID,
    db: Session = Depends(get_db),
):
    """Get an invoice by ID."""
    from domain.invoice import Invoice

    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoice {invoice_id} not found",
        )
    return invoice


@router.post("/{invoice_id}/issue", response_model=InvoiceResponse)
def issue_invoice(
    invoice_id: UUID,
    db: Session = Depends(get_db),
):
    """Issue an invoice (transition from DRAFT to ISSUED)."""
    invoice_service = InvoiceService(db)
    try:
        invoice = invoice_service.issue_invoice(invoice_id)
        db.commit()
        db.refresh(invoice)
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{invoice_id}/void", response_model=InvoiceResponse)
def void_invoice(
    invoice_id: UUID,
    db: Session = Depends(get_db),
):
    """Void an invoice (transition from ISSUED to VOID)."""
    invoice_service = InvoiceService(db)
    try:
        invoice = invoice_service.void_invoice(invoice_id)
        db.commit()
        db.refresh(invoice)
        return invoice
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
