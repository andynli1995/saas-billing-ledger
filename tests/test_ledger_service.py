"""Tests for ledger service balance calculations."""

from decimal import Decimal

import pytest

from domain.invoice import Invoice, InvoiceStatus
from domain.ledger import LedgerEntry, LedgerEntryType
from services.invoice_service import InvoiceService
from services.ledger_service import LedgerService


class TestLedgerService:
    """Test ledger service balance calculations."""

    def test_balance_starts_at_zero(self, db_session, billing_account):
        """New billing account has zero balance."""
        service = LedgerService(db_session)
        balance = service.get_balance(billing_account.id)
        assert balance == Decimal("0.00")

    def test_balance_after_invoice_issued(self, db_session, billing_account):
        """Balance increases (positive) when invoice is issued (DEBIT)."""
        invoice_service = InvoiceService(db_session)
        invoice = invoice_service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-001",
            amount=Decimal("100.00"),
        )
        invoice_service.issue_invoice(invoice.id)
        db_session.commit()

        ledger_service = LedgerService(db_session)
        balance = ledger_service.get_balance(billing_account.id)
        assert balance == Decimal("100.00")  # Positive = owes money

    def test_balance_after_payment(self, db_session, billing_account):
        """Balance decreases when invoice is paid (CREDIT)."""
        invoice_service = InvoiceService(db_session)
        invoice = invoice_service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-002",
            amount=Decimal("100.00"),
        )
        invoice_service.issue_invoice(invoice.id)
        invoice_service.mark_invoice_paid(invoice.id)
        db_session.commit()

        ledger_service = LedgerService(db_session)
        balance = ledger_service.get_balance(billing_account.id)
        assert balance == Decimal("0.00")  # DEBIT and CREDIT cancel out

    def test_balance_after_void(self, db_session, billing_account):
        """Balance decreases when invoice is voided (CREDIT reverses DEBIT)."""
        invoice_service = InvoiceService(db_session)
        invoice = invoice_service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-003",
            amount=Decimal("100.00"),
        )
        invoice_service.issue_invoice(invoice.id)
        invoice_service.void_invoice(invoice.id)
        db_session.commit()

        ledger_service = LedgerService(db_session)
        balance = ledger_service.get_balance(billing_account.id)
        assert balance == Decimal("0.00")  # DEBIT and CREDIT cancel out

    def test_balance_multiple_invoices(self, db_session, billing_account):
        """Balance correctly sums multiple invoices."""
        invoice_service = InvoiceService(db_session)

        # Issue two invoices
        invoice1 = invoice_service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-004",
            amount=Decimal("100.00"),
        )
        invoice_service.issue_invoice(invoice1.id)

        invoice2 = invoice_service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-005",
            amount=Decimal("50.00"),
        )
        invoice_service.issue_invoice(invoice2.id)

        # Pay one invoice
        invoice_service.mark_invoice_paid(invoice1.id)

        db_session.commit()

        ledger_service = LedgerService(db_session)
        balance = ledger_service.get_balance(billing_account.id)
        # 100 (DEBIT) - 100 (CREDIT) + 50 (DEBIT) = 50
        assert balance == Decimal("50.00")

    def test_get_ledger_entries(self, db_session, billing_account):
        """Service can retrieve ledger entries in order."""
        invoice_service = InvoiceService(db_session)
        invoice = invoice_service.create_invoice(
            billing_account_id=billing_account.id,
            invoice_number="INV-006",
            amount=Decimal("100.00"),
        )
        invoice_service.issue_invoice(invoice.id)
        invoice_service.mark_invoice_paid(invoice.id)
        db_session.commit()

        ledger_service = LedgerService(db_session)
        entries = ledger_service.get_ledger_entries(billing_account.id)

        assert len(entries) == 2
        assert entries[0].entry_type == LedgerEntryType.DEBIT
        assert entries[1].entry_type == LedgerEntryType.CREDIT
