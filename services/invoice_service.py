"""Invoice service for managing invoice lifecycle."""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from domain.invoice import Invoice, InvoiceStatus
from domain.ledger import LedgerEntry, LedgerEntryType
from domain.webhook import WebhookEventType


class InvoiceService:
    """
    Service for managing invoice lifecycle and state transitions.
    
    This service enforces business rules around invoice creation,
    issuance, and state transitions. It ensures invariants are
    maintained throughout the invoice lifecycle.
    """

    def __init__(self, db: Session):
        self.db = db

    def create_invoice(
        self,
        billing_account_id: UUID,
        invoice_number: str,
        amount: Decimal,
        currency: str = "USD",
        description: Optional[str] = None,
    ) -> Invoice:
        """
        Create a new invoice in DRAFT status.
        
        Args:
            billing_account_id: The billing account this invoice belongs to
            invoice_number: Unique invoice number
            amount: Invoice amount (must be positive)
            currency: Currency code (default: USD)
            description: Optional invoice description
            
        Returns:
            Created invoice
            
        Raises:
            ValueError: If amount is not positive or invoice_number already exists
        """
        if amount <= 0:
            raise ValueError("Invoice amount must be positive")

        # Check for duplicate invoice number
        existing = (
            self.db.query(Invoice)
            .filter(Invoice.invoice_number == invoice_number)
            .first()
        )
        if existing:
            raise ValueError(f"Invoice number {invoice_number} already exists")

        invoice = Invoice(
            billing_account_id=billing_account_id,
            invoice_number=invoice_number,
            amount=amount,
            currency=currency,
            description=description,
            status=InvoiceStatus.DRAFT,
        )

        self.db.add(invoice)
        self.db.flush()  # Flush to get ID without committing

        return invoice

    def issue_invoice(self, invoice_id: UUID) -> Invoice:
        """
        Issue an invoice (transition from DRAFT to ISSUED).
        
        When an invoice is issued:
        1. Status transitions to ISSUED
        2. issued_at timestamp is set
        3. A DEBIT ledger entry is created
        
        Args:
            invoice_id: The invoice to issue
            
        Returns:
            Updated invoice
            
        Raises:
            ValueError: If invoice cannot be issued (wrong status, not found)
        """
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.DRAFT:
            raise ValueError(
                f"Cannot issue invoice {invoice_id} with status {invoice.status}"
            )

        # Transition to ISSUED
        invoice.transition_to(InvoiceStatus.ISSUED)

        # Create DEBIT ledger entry
        ledger_entry = LedgerEntry(
            billing_account_id=invoice.billing_account_id,
            entry_type=LedgerEntryType.DEBIT,
            amount=invoice.amount,
            currency=invoice.currency,
            invoice_id=invoice.id,
            description=f"Invoice {invoice.invoice_number} issued",
        )
        self.db.add(ledger_entry)

        # Create webhook event
        from services.webhook_service import WebhookService

        webhook_service = WebhookService(self.db)
        webhook_service.create_webhook_event(
            event_type=WebhookEventType.INVOICE_ISSUED,
            invoice_id=invoice.id,
        )

        self.db.flush()
        return invoice

    def mark_invoice_paid(self, invoice_id: UUID) -> Invoice:
        """
        Mark an invoice as paid (transition from ISSUED to PAID).
        
        When an invoice is paid:
        1. Status transitions to PAID
        2. paid_at timestamp is set
        3. A CREDIT ledger entry is created
        
        Args:
            invoice_id: The invoice to mark as paid
            
        Returns:
            Updated invoice
            
        Raises:
            ValueError: If invoice cannot be marked as paid
        """
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.ISSUED:
            raise ValueError(
                f"Cannot mark invoice {invoice_id} as paid with status {invoice.status}"
            )

        # Transition to PAID
        invoice.transition_to(InvoiceStatus.PAID)

        # Create CREDIT ledger entry
        ledger_entry = LedgerEntry(
            billing_account_id=invoice.billing_account_id,
            entry_type=LedgerEntryType.CREDIT,
            amount=invoice.amount,
            currency=invoice.currency,
            invoice_id=invoice.id,
            description=f"Invoice {invoice.invoice_number} paid",
        )
        self.db.add(ledger_entry)

        # Create webhook event
        from services.webhook_service import WebhookService

        webhook_service = WebhookService(self.db)
        webhook_service.create_webhook_event(
            event_type=WebhookEventType.INVOICE_PAID,
            invoice_id=invoice.id,
        )

        self.db.flush()
        return invoice

    def mark_invoice_failed(self, invoice_id: UUID) -> Invoice:
        """
        Mark an invoice payment as failed (transition from ISSUED to FAILED).
        
        Args:
            invoice_id: The invoice to mark as failed
            
        Returns:
            Updated invoice
            
        Raises:
            ValueError: If invoice cannot be marked as failed
        """
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.ISSUED:
            raise ValueError(
                f"Cannot mark invoice {invoice_id} as failed with status {invoice.status}"
            )

        invoice.transition_to(InvoiceStatus.FAILED)

        # Create webhook event
        from services.webhook_service import WebhookService

        webhook_service = WebhookService(self.db)
        webhook_service.create_webhook_event(
            event_type=WebhookEventType.INVOICE_FAILED,
            invoice_id=invoice.id,
        )

        self.db.flush()
        return invoice

    def void_invoice(self, invoice_id: UUID) -> Invoice:
        """
        Void an invoice (transition from ISSUED to VOID).
        
        When an invoice is voided:
        1. Status transitions to VOID
        2. A CREDIT ledger entry is created to reverse the DEBIT
        
        Args:
            invoice_id: The invoice to void
            
        Returns:
            Updated invoice
            
        Raises:
            ValueError: If invoice cannot be voided
        """
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.ISSUED:
            raise ValueError(
                f"Cannot void invoice {invoice_id} with status {invoice.status}"
            )

        # Transition to VOID
        invoice.transition_to(InvoiceStatus.VOID)

        # Create CREDIT ledger entry to reverse the DEBIT
        ledger_entry = LedgerEntry(
            billing_account_id=invoice.billing_account_id,
            entry_type=LedgerEntryType.CREDIT,
            amount=invoice.amount,
            currency=invoice.currency,
            invoice_id=invoice.id,
            description=f"Invoice {invoice.invoice_number} voided",
        )
        self.db.add(ledger_entry)

        # Create webhook event
        from services.webhook_service import WebhookService

        webhook_service = WebhookService(self.db)
        webhook_service.create_webhook_event(
            event_type=WebhookEventType.INVOICE_VOIDED,
            invoice_id=invoice.id,
        )

        self.db.flush()
        return invoice
