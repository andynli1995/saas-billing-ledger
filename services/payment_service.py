"""Payment service for handling payment attempts with idempotency."""

from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from domain.invoice import Invoice, InvoiceStatus
from domain.payment import PaymentAttempt, PaymentAttemptStatus


class PaymentService:
    """
    Service for processing payment attempts with idempotency.
    
    This service ensures that duplicate payment requests (identified
    by idempotency_key) do not create multiple charges. It also
    enforces that payments can only be made against ISSUED invoices.
    """

    def __init__(self, db: Session):
        self.db = db

    def create_payment_attempt(
        self,
        billing_account_id: UUID,
        invoice_id: UUID,
        amount: Decimal,
        idempotency_key: str,
        currency: str = "USD",
        payment_method: Optional[str] = None,
    ) -> PaymentAttempt:
        """
        Create a new payment attempt or return existing one if idempotency_key matches.
        
        Idempotency: If a payment attempt with the same billing_account_id and
        idempotency_key already exists, return that attempt instead of creating
        a new one.
        
        Args:
            billing_account_id: The billing account making the payment
            invoice_id: The invoice being paid
            amount: Payment amount (must match invoice amount)
            idempotency_key: Unique key for idempotency (per billing account)
            currency: Currency code (default: USD)
            payment_method: Optional payment method identifier
            
        Returns:
            Payment attempt (new or existing)
            
        Raises:
            ValueError: If invoice not found, wrong status, or amount mismatch
        """
        if amount <= 0:
            raise ValueError("Payment amount must be positive")

        # Check for existing payment attempt with same idempotency key
        existing = (
            self.db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.billing_account_id == billing_account_id,
                PaymentAttempt.idempotency_key == idempotency_key,
            )
            .first()
        )
        if existing:
            # Validate that request parameters match the existing attempt
            # This ensures idempotency only works for identical requests
            if existing.invoice_id != invoice_id:
                raise ValueError(
                    f"Idempotency key {idempotency_key} already used for invoice {existing.invoice_id}, "
                    f"but request specifies invoice {invoice_id}"
                )
            if existing.amount != amount:
                raise ValueError(
                    f"Idempotency key {idempotency_key} already used for amount {existing.amount}, "
                    f"but request specifies amount {amount}"
                )
            if existing.currency != currency:
                raise ValueError(
                    f"Idempotency key {idempotency_key} already used for currency {existing.currency}, "
                    f"but request specifies currency {currency}"
                )
            return existing

        # Validate invoice
        invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
        if not invoice:
            raise ValueError(f"Invoice {invoice_id} not found")

        if invoice.billing_account_id != billing_account_id:
            raise ValueError(
                f"Invoice {invoice_id} does not belong to billing account {billing_account_id}"
            )

        if invoice.status != InvoiceStatus.ISSUED:
            raise ValueError(
                f"Cannot create payment for invoice {invoice_id} with status {invoice.status}"
            )

        if invoice.amount != amount:
            raise ValueError(
                f"Payment amount {amount} does not match invoice amount {invoice.amount}"
            )

        if invoice.currency != currency:
            raise ValueError(
                f"Payment currency {currency} does not match invoice currency {invoice.currency}"
            )

        # Create payment attempt
        payment_attempt = PaymentAttempt(
            billing_account_id=billing_account_id,
            invoice_id=invoice_id,
            idempotency_key=idempotency_key,
            amount=amount,
            currency=currency,
            payment_method=payment_method,
            status=PaymentAttemptStatus.PENDING,
        )

        self.db.add(payment_attempt)
        self.db.flush()

        return payment_attempt

    def mark_payment_succeeded(
        self,
        payment_attempt_id: UUID,
        external_payment_id: Optional[str] = None,
    ) -> PaymentAttempt:
        """
        Mark a payment attempt as succeeded.
        
        This transitions the payment attempt to SUCCEEDED status and
        marks the associated invoice as PAID.
        
        Args:
            payment_attempt_id: The payment attempt to mark as succeeded
            external_payment_id: Optional external payment provider ID
            
        Returns:
            Updated payment attempt
            
        Raises:
            ValueError: If payment attempt cannot be marked as succeeded
        """
        payment_attempt = (
            self.db.query(PaymentAttempt)
            .filter(PaymentAttempt.id == payment_attempt_id)
            .first()
        )
        if not payment_attempt:
            raise ValueError(f"Payment attempt {payment_attempt_id} not found")

        if payment_attempt.status != PaymentAttemptStatus.PENDING:
            raise ValueError(
                f"Cannot mark payment attempt {payment_attempt_id} as succeeded with status {payment_attempt.status}"
            )

        # Transition payment attempt
        payment_attempt.transition_to(PaymentAttemptStatus.SUCCEEDED)
        if external_payment_id:
            payment_attempt.external_payment_id = external_payment_id

        # Mark invoice as paid (this will create ledger entries)
        from services.invoice_service import InvoiceService

        invoice_service = InvoiceService(self.db)
        invoice_service.mark_invoice_paid(payment_attempt.invoice_id)

        # Create webhook event
        from services.webhook_service import WebhookService

        webhook_service = WebhookService(self.db)
        webhook_service.create_webhook_event(
            event_type=WebhookEventType.PAYMENT_SUCCEEDED,
            payment_attempt_id=payment_attempt.id,
        )

        self.db.flush()
        return payment_attempt

    def mark_payment_failed(
        self,
        payment_attempt_id: UUID,
        failure_reason: str,
    ) -> PaymentAttempt:
        """
        Mark a payment attempt as failed.
        
        This transitions the payment attempt to FAILED status and
        marks the associated invoice as FAILED.
        
        Args:
            payment_attempt_id: The payment attempt to mark as failed
            failure_reason: Reason for failure
            
        Returns:
            Updated payment attempt
            
        Raises:
            ValueError: If payment attempt cannot be marked as failed
        """
        payment_attempt = (
            self.db.query(PaymentAttempt)
            .filter(PaymentAttempt.id == payment_attempt_id)
            .first()
        )
        if not payment_attempt:
            raise ValueError(f"Payment attempt {payment_attempt_id} not found")

        if payment_attempt.status != PaymentAttemptStatus.PENDING:
            raise ValueError(
                f"Cannot mark payment attempt {payment_attempt_id} as failed with status {payment_attempt.status}"
            )

        # Transition payment attempt
        payment_attempt.transition_to(PaymentAttemptStatus.FAILED, failure_reason)

        # Mark invoice as failed
        from services.invoice_service import InvoiceService

        invoice_service = InvoiceService(self.db)
        invoice_service.mark_invoice_failed(payment_attempt.invoice_id)

        # Create webhook event
        from services.webhook_service import WebhookService

        webhook_service = WebhookService(self.db)
        webhook_service.create_webhook_event(
            event_type=WebhookEventType.PAYMENT_FAILED,
            payment_attempt_id=payment_attempt.id,
        )

        self.db.flush()
        return payment_attempt

    def cancel_payment_attempt(self, payment_attempt_id: UUID) -> PaymentAttempt:
        """
        Cancel a payment attempt.
        
        This transitions the payment attempt to CANCELLED status.
        The invoice status is not changed.
        
        Args:
            payment_attempt_id: The payment attempt to cancel
            
        Returns:
            Updated payment attempt
            
        Raises:
            ValueError: If payment attempt cannot be cancelled
        """
        payment_attempt = (
            self.db.query(PaymentAttempt)
            .filter(PaymentAttempt.id == payment_attempt_id)
            .first()
        )
        if not payment_attempt:
            raise ValueError(f"Payment attempt {payment_attempt_id} not found")

        if payment_attempt.status != PaymentAttemptStatus.PENDING:
            raise ValueError(
                f"Cannot cancel payment attempt {payment_attempt_id} with status {payment_attempt.status}"
            )

        payment_attempt.transition_to(PaymentAttemptStatus.CANCELLED)
        self.db.flush()
        return payment_attempt
