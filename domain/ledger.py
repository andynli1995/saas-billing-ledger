"""Append-only ledger entry domain model."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from infra.database import Base


class LedgerEntryType(str, Enum):
    """
    Ledger entry types.
    
    DEBIT: Money owed (increases balance)
    CREDIT: Money received (decreases balance)
    """

    DEBIT = "debit"
    CREDIT = "credit"


class LedgerEntry(Base):
    """
    Append-only ledger entry.
    
    Ledger entries are immutable once created. They provide an audit trail
    of all financial transactions. Corrections are made through new entries,
    not modifications.
    
    Invariants:
    - Entries are immutable (no updates after creation)
    - Amount must be positive
    - Each entry must reference an invoice or payment attempt
    - Entries are ordered by created_at for balance calculations
    """

    __tablename__ = "ledger_entries"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    billing_account_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("billing_accounts.id"),
        nullable=False,
        index=True,
    )
    entry_type = Column(
        SQLEnum(LedgerEntryType, name="ledger_entry_type"),
        nullable=False,
    )
    amount = Column(Numeric(19, 4), nullable=False)
    currency = Column(String(3), nullable=False, default="USD")
    
    # Reference to the source transaction
    invoice_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("invoices.id"),
        nullable=True,
        index=True,
    )
    payment_attempt_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("payment_attempts.id"),
        nullable=True,
        index=True,
    )
    
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)

    __table_args__ = (
        CheckConstraint("amount > 0", name="ledger_amount_positive"),
        CheckConstraint(
            "invoice_id IS NOT NULL OR payment_attempt_id IS NOT NULL",
            name="ledger_must_reference_transaction",
        ),
        Index("idx_ledger_billing_account_created", "billing_account_id", "created_at"),
    )

    def __repr__(self):
        return (
            f"<LedgerEntry(id={self.id}, type={self.entry_type}, "
            f"amount={self.amount}, billing_account_id={self.billing_account_id})>"
        )
