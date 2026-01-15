"""Billing service for orchestrating billing workflows."""

from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from domain.invoice import Invoice
from domain.payment import PaymentAttemptStatus
from services.invoice_service import InvoiceService
from services.payment_service import PaymentService


class BillingService:
    """
    High-level service for orchestrating billing workflows.
    
    This service coordinates between invoice and payment services to
    provide complete billing workflows. It ensures that the entire
    billing process (create invoice -> issue -> pay) is handled correctly.
    """

    def __init__(self, db: Session):
        self.db = db
        self.invoice_service = InvoiceService(db)
        self.payment_service = PaymentService(db)

    def create_and_issue_invoice(
        self,
        billing_account_id: UUID,
        invoice_number: str,
        amount: Decimal,
        currency: str = "USD",
        description: Optional[str] = None,
    ) -> tuple:
        """
        Create and immediately issue an invoice.
        
        This is a convenience method that combines create_invoice and
        issue_invoice into a single operation.
        
        Args:
            billing_account_id: The billing account
            invoice_number: Unique invoice number
            amount: Invoice amount
            currency: Currency code (default: USD)
            description: Optional invoice description
            
        Returns:
            Tuple of (invoice, ledger_entry) created
        """
        invoice = self.invoice_service.create_invoice(
            billing_account_id=billing_account_id,
            invoice_number=invoice_number,
            amount=amount,
            currency=currency,
            description=description,
        )
        self.db.flush()

        issued_invoice = self.invoice_service.issue_invoice(invoice.id)
        return issued_invoice

    def process_payment(
        self,
        billing_account_id: UUID,
        invoice_id: UUID,
        amount: Decimal,
        idempotency_key: str,
        currency: str = "USD",
        payment_method: Optional[str] = None,
        external_payment_id: Optional[str] = None,
    ) -> tuple:
        """
        Process a payment for an invoice.
        
        This method:
        1. Creates a payment attempt (with idempotency)
        2. Simulates payment processing (in a real system, this would call a payment provider)
        3. Marks the payment as succeeded or failed
        
        For this system, we simulate payment processing by randomly
        succeeding or failing. In production, this would integrate with
        a real payment provider.
        
        Args:
            billing_account_id: The billing account making the payment
            invoice_id: The invoice being paid
            amount: Payment amount
            idempotency_key: Unique key for idempotency
            currency: Currency code (default: USD)
            payment_method: Optional payment method
            external_payment_id: Optional external payment provider ID
            
        Returns:
            Tuple of (payment_attempt, invoice) after processing
        """
        # Create payment attempt (idempotent)
        payment_attempt = self.payment_service.create_payment_attempt(
            billing_account_id=billing_account_id,
            invoice_id=invoice_id,
            amount=amount,
            idempotency_key=idempotency_key,
            currency=currency,
            payment_method=payment_method,
        )

        # If payment attempt already exists and is in terminal state, return it
        if payment_attempt.status != PaymentAttemptStatus.PENDING:
            invoice = (
                self.db.query(Invoice)
                .filter(Invoice.id == invoice_id)
                .first()
            )
            return payment_attempt, invoice

        # Simulate payment processing
        # In a real system, this would call a payment provider API
        # For now, we'll simulate a successful payment
        # TODO: Replace with actual payment provider integration
        import random

        # Simulate 90% success rate
        if random.random() < 0.9:
            payment_attempt = self.payment_service.mark_payment_succeeded(
                payment_attempt.id, external_payment_id
            )
        else:
            payment_attempt = self.payment_service.mark_payment_failed(
                payment_attempt.id, "Simulated payment failure"
            )

        invoice = (
            self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        )
        return payment_attempt, invoice
