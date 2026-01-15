"""Tests for domain model invariants and state transitions."""

from decimal import Decimal

import pytest

from domain.invoice import Invoice, InvoiceStatus
from domain.payment import PaymentAttempt, PaymentAttemptStatus


class TestInvoiceStateTransitions:
    """Test invoice state transition rules."""

    def test_draft_to_issued(self, db_session, billing_account):
        """Invoice can transition from DRAFT to ISSUED."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-001",
            amount=Decimal("100.00"),
            status=InvoiceStatus.DRAFT,
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.can_transition_to(InvoiceStatus.ISSUED)
        invoice.transition_to(InvoiceStatus.ISSUED)
        assert invoice.status == InvoiceStatus.ISSUED
        assert invoice.issued_at is not None

    def test_issued_to_paid(self, db_session, billing_account):
        """Invoice can transition from ISSUED to PAID."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-002",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.can_transition_to(InvoiceStatus.PAID)
        invoice.transition_to(InvoiceStatus.PAID)
        assert invoice.status == InvoiceStatus.PAID
        assert invoice.paid_at is not None

    def test_issued_to_failed(self, db_session, billing_account):
        """Invoice can transition from ISSUED to FAILED."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-003",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.can_transition_to(InvoiceStatus.FAILED)
        invoice.transition_to(InvoiceStatus.FAILED)
        assert invoice.status == InvoiceStatus.FAILED

    def test_issued_to_void(self, db_session, billing_account):
        """Invoice can transition from ISSUED to VOID."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-004",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.can_transition_to(InvoiceStatus.VOID)
        invoice.transition_to(InvoiceStatus.VOID)
        assert invoice.status == InvoiceStatus.VOID

    def test_failed_to_issued_retry(self, db_session, billing_account):
        """Failed invoice can be retried by transitioning back to ISSUED."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-005",
            amount=Decimal("100.00"),
            status=InvoiceStatus.FAILED,
        )
        db_session.add(invoice)
        db_session.commit()

        assert invoice.can_transition_to(InvoiceStatus.ISSUED)
        invoice.transition_to(InvoiceStatus.ISSUED)
        assert invoice.status == InvoiceStatus.ISSUED

    def test_paid_is_terminal(self, db_session, billing_account):
        """Paid invoice cannot transition to any other state."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-006",
            amount=Decimal("100.00"),
            status=InvoiceStatus.PAID,
        )
        db_session.add(invoice)
        db_session.commit()

        assert not invoice.can_transition_to(InvoiceStatus.DRAFT)
        assert not invoice.can_transition_to(InvoiceStatus.ISSUED)
        assert not invoice.can_transition_to(InvoiceStatus.FAILED)
        assert not invoice.can_transition_to(InvoiceStatus.VOID)

        with pytest.raises(ValueError):
            invoice.transition_to(InvoiceStatus.VOID)

    def test_void_is_terminal(self, db_session, billing_account):
        """Void invoice cannot transition to any other state."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-007",
            amount=Decimal("100.00"),
            status=InvoiceStatus.VOID,
        )
        db_session.add(invoice)
        db_session.commit()

        assert not invoice.can_transition_to(InvoiceStatus.DRAFT)
        assert not invoice.can_transition_to(InvoiceStatus.ISSUED)
        assert not invoice.can_transition_to(InvoiceStatus.PAID)
        assert not invoice.can_transition_to(InvoiceStatus.FAILED)

        with pytest.raises(ValueError):
            invoice.transition_to(InvoiceStatus.ISSUED)

    def test_invalid_transition_raises_error(self, db_session, billing_account):
        """Invalid state transitions raise ValueError."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-008",
            amount=Decimal("100.00"),
            status=InvoiceStatus.DRAFT,
        )
        db_session.add(invoice)
        db_session.commit()

        with pytest.raises(ValueError):
            invoice.transition_to(InvoiceStatus.PAID)


class TestPaymentAttemptStateTransitions:
    """Test payment attempt state transition rules."""

    def test_pending_to_succeeded(self, db_session, billing_account):
        """Payment attempt can transition from PENDING to SUCCEEDED."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-009",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        payment = PaymentAttempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            idempotency_key="test-key-1",
            amount=Decimal("100.00"),
            status=PaymentAttemptStatus.PENDING,
        )
        db_session.add(payment)
        db_session.commit()

        assert payment.can_transition_to(PaymentAttemptStatus.SUCCEEDED)
        payment.transition_to(PaymentAttemptStatus.SUCCEEDED)
        assert payment.status == PaymentAttemptStatus.SUCCEEDED
        assert payment.completed_at is not None

    def test_pending_to_failed(self, db_session, billing_account):
        """Payment attempt can transition from PENDING to FAILED."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-010",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        payment = PaymentAttempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            idempotency_key="test-key-2",
            amount=Decimal("100.00"),
            status=PaymentAttemptStatus.PENDING,
        )
        db_session.add(payment)
        db_session.commit()

        assert payment.can_transition_to(PaymentAttemptStatus.FAILED)
        payment.transition_to(PaymentAttemptStatus.FAILED, "Test failure")
        assert payment.status == PaymentAttemptStatus.FAILED
        assert payment.failure_reason == "Test failure"
        assert payment.completed_at is not None

    def test_terminal_states_cannot_transition(self, db_session, billing_account):
        """Terminal payment states cannot transition."""
        invoice = Invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-011",
            amount=Decimal("100.00"),
            status=InvoiceStatus.ISSUED,
        )
        db_session.add(invoice)
        db_session.commit()

        payment = PaymentAttempt(
            billing_account_id=billing_account.id,
            invoice_id=invoice.id,
            idempotency_key="test-key-3",
            amount=Decimal("100.00"),
            status=PaymentAttemptStatus.SUCCEEDED,
        )
        db_session.add(payment)
        db_session.commit()

        assert not payment.can_transition_to(PaymentAttemptStatus.PENDING)
        assert not payment.can_transition_to(PaymentAttemptStatus.FAILED)

        with pytest.raises(ValueError):
            payment.transition_to(PaymentAttemptStatus.FAILED)
