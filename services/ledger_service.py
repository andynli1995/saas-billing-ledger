"""Ledger service for querying ledger entries and calculating balances."""

from decimal import Decimal
from typing import List
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from domain.ledger import LedgerEntry, LedgerEntryType


class LedgerService:
    """
    Service for querying ledger entries and calculating account balances.
    
    The ledger is append-only, so this service only provides read operations.
    All writes to the ledger are done through other services (invoice_service,
    payment_service) to ensure consistency.
    """

    def __init__(self, db: Session):
        self.db = db

    def get_balance(self, billing_account_id: UUID, currency: str = "USD") -> Decimal:
        """
        Calculate the current balance for a billing account.
        
        Balance = sum(DEBIT entries) - sum(CREDIT entries)
        A positive balance means the account owes money.
        A negative balance means the account has a credit.
        
        Args:
            billing_account_id: The billing account
            currency: Currency to calculate balance for (default: USD)
            
        Returns:
            Current balance (positive = owes money, negative = credit)
        """
        debit_sum = (
            self.db.query(func.sum(LedgerEntry.amount))
            .filter(
                LedgerEntry.billing_account_id == billing_account_id,
                LedgerEntry.currency == currency,
                LedgerEntry.entry_type == LedgerEntryType.DEBIT,
            )
            .scalar()
            or Decimal("0")
        )

        credit_sum = (
            self.db.query(func.sum(LedgerEntry.amount))
            .filter(
                LedgerEntry.billing_account_id == billing_account_id,
                LedgerEntry.currency == currency,
                LedgerEntry.entry_type == LedgerEntryType.CREDIT,
            )
            .scalar()
            or Decimal("0")
        )

        return debit_sum - credit_sum

    def get_ledger_entries(
        self,
        billing_account_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> List[LedgerEntry]:
        """
        Get ledger entries for a billing account, ordered by creation time.
        
        Args:
            billing_account_id: The billing account
            limit: Maximum number of entries to return (default: 100)
            offset: Number of entries to skip (default: 0)
            
        Returns:
            List of ledger entries, ordered by created_at (oldest first)
        """
        return (
            self.db.query(LedgerEntry)
            .filter(LedgerEntry.billing_account_id == billing_account_id)
            .order_by(LedgerEntry.created_at.asc())
            .limit(limit)
            .offset(offset)
            .all()
        )

    def get_ledger_entries_for_invoice(
        self, invoice_id: UUID
    ) -> List[LedgerEntry]:
        """
        Get all ledger entries associated with an invoice.
        
        Args:
            invoice_id: The invoice ID
            
        Returns:
            List of ledger entries for the invoice
        """
        return (
            self.db.query(LedgerEntry)
            .filter(LedgerEntry.invoice_id == invoice_id)
            .order_by(LedgerEntry.created_at.asc())
            .all()
        )
