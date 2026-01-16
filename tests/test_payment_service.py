"""Tests for payment service with idempotency."""

from decimal import Decimal

import pytest

from domain.invoice import Invoice, InvoiceStatus
from domain.payment import PaymentAttempt, PaymentAttemptStatus
from services.payment_service import PaymentService


class TestPaymentService:
    """Test payment service with idempotency."""

    def test_create_payment_attempt(self, db_session, billing_account):
        """Service can create a payment attempt."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-001",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)
        payment = service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-1",
        )

        assert payment.status == PaymentAttemptStatus.PENDING
        assert payment.amount == Decimal("100.00")
        assert payment.invoice_id == invoice.id

    def test_idempotency_returns_existing(self, db_session, billing_account):
        """Creating payment with same idempotency key returns existing attempt."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-002",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)
        payment1 = service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-2",
        )
        db_session.commit()

        # Create again with same idempotency key
        payment2 = service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-2",
        )

        assert payment1.id == payment2.id
        assert payment1.idempotency_key == payment2.idempotency_key

    def test_idempotency_rejects_different_invoice(self, db_session, billing_account):
        """Idempotency key with different invoice_id raises error."""
        invoice1 = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-008",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        invoice2 = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-009",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice1)
        db_session.add(invoice2)
        db_session.commit()

        service = PaymentService(db_session)
        service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice1.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-8",
        )
        db_session.commit()

        # Retry with different invoice
        with pytest.raises(ValueError, match="already used for invoice"):
            service.create_payment_attempt(
                billing_account_id=billing_account.id,
                invoice_id=invoice2.id,
                amount=Decimal("100.00"),
                idempotency_key="test-key-8",
            )

    def test_idempotency_rejects_different_amount(self, db_session, billing_account):
        """Idempotency key with different amount raises error."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-010",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)
        service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-9",
        )
        db_session.commit()

        # Retry with same idempotency key but different amount
        # The idempotency check catches this before invoice validation runs
        with pytest.raises(ValueError, match="already used for amount"):
            service.create_payment_attempt(
                billing_account_id=billing_account.id,
                invoice_id=invoice.id,
                amount=Decimal("200.00"),  # Different from original attempt
                idempotency_key="test-key-9",
            )

    def test_idempotency_rejects_different_currency(self, db_session, billing_account):
        """Idempotency key with different currency raises error."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-011",
            amount=Decimal("100.00"),
            currency="USD",
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)
        service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-10",
            currency="USD",
        )
        db_session.commit()

        # Retry with different currency
        with pytest.raises(ValueError, match="already used for currency"):
            service.create_payment_attempt(
                billing_account_id=billing_account.id,
                invoice_id=invoice.id,
                amount=Decimal("100.00"),
                idempotency_key="test-key-10",
                currency="EUR",  # Different currency
            )

    def test_payment_amount_mismatch_fails(self, db_session, billing_account):
        """Payment amount must match invoice amount."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-003",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)

        with pytest.raises(ValueError, match="does not match"):
            service.create_payment_attempt(
                billing_account_id=billing_account.id,
                invoice_id=invoice.id,
                amount=Decimal("50.00"),  # Wrong amount
                idempotency_key="test-key-3",
            )

    def test_payment_currency_mismatch_fails(self, db_session, billing_account):
        """Payment currency must match invoice currency."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-004",
            amount=Decimal("100.00"),
            currency="USD",
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)

        with pytest.raises(ValueError, match="does not match"):
            service.create_payment_attempt(
                billing_account_id=billing_account.id,
                invoice_id=invoice.id,
                amount=Decimal("100.00"),
                idempotency_key="test-key-4",
                currency="EUR",  # Wrong currency
            )

    def test_payment_draft_invoice_fails(self, db_session, billing_account):
        """Cannot create payment for invoice in DRAFT status."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-005",
            amount=Decimal("100.00"),
            status=InvoiceStatus.DRAFT,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)

        with pytest.raises(ValueError, match="status"):
            service.create_payment_attempt(
                billing_account_id=billing_account.id,
                invoice_id=invoice.id,
                amount=Decimal("100.00"),
                idempotency_key="test-key-5",
            )

    def test_mark_payment_succeeded_updates_invoice(self, db_session, billing_account):
        """Marking payment as succeeded updates invoice to PAID."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-006",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)
        payment = service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-6",
        )
        db_session.commit()

        service.mark_payment_succeeded(payment.id)
        db_session.commit()

        # Verify payment status
        payment = (
            db_session.query(PaymentAttempt)
            .filter(PaymentAttempt.id == payment.id)
            .first()
        )
        assert payment.status == PaymentAttemptStatus.SUCCEEDED

        # Verify invoice status
        invoice = db_session.query(Invoice).filter(Invoice.id == invoice.id).first()
        assert invoice.status == InvoiceStatus.PAID

    def test_mark_payment_failed_updates_invoice(self, db_session, billing_account):
        """Marking payment as failed updates invoice to FAILED."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-007",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        service = PaymentService(db_session)
        payment = service.create_payment_attempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            amount=Decimal("100.00"),
            idempotency_key="test-key-7",
        )
        db_session.commit()

        service.mark_payment_failed(payment.id, "Test failure reason")
        db_session.commit()

        # Verify payment status
        payment = (
            db_session.query(PaymentAttempt)
            .filter(PaymentAttempt.id == payment.id)
            .first()
        )
        assert payment.status == PaymentAttemptStatus.FAILED
        assert payment.failure_reason == "Test failure reason"

        # Verify invoice status
        invoice = db_session.query(Invoice).filter(Invoice.id == invoice.id).first()
        assert invoice.status == InvoiceStatus.FAILED
