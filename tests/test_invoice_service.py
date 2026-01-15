"""Tests for invoice service workflows."""

from decimal import Decimal

import pytest

from domain.invoice import Invoice, InvoiceStatus
from domain.ledger import LedgerEntry, LedgerEntryType
from services.invoice_service import InvoiceService


class TestInvoiceService:
    """Test invoice service business logic."""

    def test_create_invoice(self, db_session, billing_account):
        """Service can create a new invoice in DRAFT status."""
        service = InvoiceService(db_session)
        invoice = service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-001",
            amount=Decimal("100.00"),
        )

        assert invoice.status == InvoiceStatus.DRAFT
        assert invoice.amount == Decimal("100.00")
        assert invoice.billing_account_id == billing_account.id

    def test_create_invoice_negative_amount_fails(self, db_session, billing_account):
        """Service rejects invoices with negative or zero amounts."""
        service = InvoiceService(db_session)

        with pytest.raises(ValueError, match="must be positive"):
            service.create_invoice(
                billing_account_id=billing_account.id,
                invoice_number="INV-002",
                amount=Decimal("-10.00"),
            )

        with pytest.raises(ValueError, match="must be positive"):
            service.create_invoice(
                billing_account_id=billing_account.id,
                invoice_number="INV-003",
                amount=Decimal("0.00"),
            )

    def test_create_invoice_duplicate_number_fails(self, db_session, billing_account):
        """Service rejects duplicate invoice numbers."""
        service = InvoiceService(db_session)
        service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-004",
            amount=Decimal("100.00"),
        )
        db_session.commit()

        with pytest.raises(ValueError, match="already exists"):
            service.create_invoice(
                billing_account_id=billing_account.id,
                invoice_number="INV-004",
                amount=Decimal("200.00"),
            )

    def test_issue_invoice_creates_debit_entry(self, db_session, billing_account):
        """Issuing an invoice creates a DEBIT ledger entry."""
        service = InvoiceService(db_session)
        invoice = service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-005",
            amount=Decimal("100.00"),
        )
        db_session.commit()

        service.issue_invoice(invoice.id)
        db_session.commit()

        # Verify invoice status
        invoice = db_session.query(Invoice).filter(Invoice.id == invoice.id).first()
        assert invoice.status == InvoiceStatus.ISSUED
        assert invoice.issued_at is not None

        # Verify ledger entry
        ledger_entries = (
            db_session.query(LedgerEntry)
            .filter(LedgerEntry.invoice_id == invoice.id)
            .all()
        )
        assert len(ledger_entries) == 1
        assert ledger_entries[0].entry_type == LedgerEntryType.DEBIT
        assert ledger_entries[0].amount == Decimal("100.00")

    def test_issue_invoice_wrong_status_fails(self, db_session, billing_account):
        """Cannot issue an invoice that is not in DRAFT status."""
        service = InvoiceService(db_session)
        invoice = service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-006",
            amount=Decimal("100.00"),
        )
        service.issue_invoice(invoice.id)
        db_session.commit()

        # Try to issue again
        with pytest.raises(ValueError):
            service.issue_invoice(invoice.id)

    def test_mark_invoice_paid_creates_credit_entry(self, db_session, billing_account):
        """Marking an invoice as paid creates a CREDIT ledger entry."""
        service = InvoiceService(db_session)
        invoice = service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-007",
            amount=Decimal("100.00"),
        )
        service.issue_invoice(invoice.id)
        db_session.commit()

        service.mark_invoice_paid(invoice.id)
        db_session.commit()

        # Verify invoice status
        invoice = db_session.query(Invoice).filter(Invoice.id == invoice.id).first()
        assert invoice.status == InvoiceStatus.PAID
        assert invoice.paid_at is not None

        # Verify ledger entries (DEBIT from issue, CREDIT from payment)
        ledger_entries = (
            db_session.query(LedgerEntry)
            .filter(LedgerEntry.invoice_id == invoice.id)
            .order_by(LedgerEntry.created_at.asc())
            .all()
        )
        assert len(ledger_entries) == 2
        assert ledger_entries[0].entry_type == LedgerEntryType.DEBIT
        assert ledger_entries[1].entry_type == LedgerEntryType.CREDIT

    def test_void_invoice_creates_credit_entry(self, db_session, billing_account):
        """Voiding an invoice creates a CREDIT ledger entry to reverse the DEBIT."""
        service = InvoiceService(db_session)
        invoice = service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-008",
            amount=Decimal("100.00"),
        )
        service.issue_invoice(invoice.id)
        db_session.commit()

        service.void_invoice(invoice.id)
        db_session.commit()

        # Verify invoice status
        invoice = db_session.query(Invoice).filter(Invoice.id == invoice.id).first()
        assert invoice.status == InvoiceStatus.VOID

        # Verify ledger entries (DEBIT from issue, CREDIT from void)
        ledger_entries = (
            db_session.query(LedgerEntry)
            .filter(LedgerEntry.invoice_id == invoice.id)
            .order_by(LedgerEntry.created_at.asc())
            .all()
        )
        assert len(ledger_entries) == 2
        assert ledger_entries[0].entry_type == LedgerEntryType.DEBIT
        assert ledger_entries[1].entry_type == LedgerEntryType.CREDIT
