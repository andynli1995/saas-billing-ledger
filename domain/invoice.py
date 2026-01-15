"""Invoice domain model with explicit lifecycle."""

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
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from infra.database import Base


class InvoiceStatus(str, Enum):
    """
    Invoice lifecycle states.
    
    State transitions:
    - DRAFT: Initial state, can be modified
    - ISSUED: Finalized and sent to customer, cannot be modified
    - PAID: Payment received successfully
    - FAILED: Payment attempt failed
    - VOID: Invoice cancelled (cannot transition to PAID)
    
    Valid transitions:
    - DRAFT -> ISSUED
    - ISSUED -> PAID
    - ISSUED -> FAILED
    - ISSUED -> VOID
    - FAILED -> ISSUED (retry)
    """

    DRAFT = "draft"
    ISSUED = "issued"
    PAID = "paid"
    FAILED = "failed"
    VOID = "void"


class Invoice(Base):
    """
    Represents an invoice with explicit lifecycle management.
    
    Invariants:
    - Amount must be positive
    - Status transitions must be valid
    - Once ISSUED, invoice cannot be modified (except status)
    - Paid invoices cannot be voided
    """

    __tablename__ = "invoices"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    billing_account_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("billing_accounts.id"),
        nullable=False,
        index=True,
    )
    invoice_number = Column(String(50), nullable=False, unique=True, index=True)
    status = Column(
        SQLEnum(InvoiceStatus, name="invoice_status"),
        nullable=False,
        default=InvoiceStatus.DRAFT,
        index=True,
    )
    amount = Column(Numeric(19, 4), nullable=False)  # Supports up to 999,999,999,999.9999
    currency = Column(String(3), nullable=False, default="USD")
    description = Column(Text, nullable=True)
    issued_at = Column(DateTime, nullable=True)  # Set when transitioning to ISSUED
    paid_at = Column(DateTime, nullable=True)  # Set when transitioning to PAID
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("amount > 0", name="invoice_amount_positive"),
    )

    def can_transition_to(self, new_status: InvoiceStatus) -> bool:
        """
        Check if a status transition is valid.
        
        Returns True if the transition is allowed, False otherwise.
        """
        if self.status == InvoiceStatus.DRAFT:
            return new_status == InvoiceStatus.ISSUED
        elif self.status == InvoiceStatus.ISSUED:
            return new_status in (InvoiceStatus.PAID, InvoiceStatus.FAILED, InvoiceStatus.VOID)
        elif self.status == InvoiceStatus.FAILED:
            return new_status == InvoiceStatus.ISSUED  # Allow retry
        elif self.status == InvoiceStatus.PAID:
            return False  # Paid invoices are terminal
        elif self.status == InvoiceStatus.VOID:
            return False  # Void invoices are terminal
        return False

    def transition_to(self, new_status: InvoiceStatus) -> None:
        """
        Transition invoice to a new status.
        
        Raises ValueError if the transition is invalid.
        """
        if not self.can_transition_to(new_status):
            raise ValueError(
                f"Cannot transition invoice {self.id} from {self.status} to {new_status}"
            )

        self.status = new_status
        self.updated_at = datetime.utcnow()

        if new_status == InvoiceStatus.ISSUED and self.issued_at is None:
            self.issued_at = datetime.utcnow()
        elif new_status == InvoiceStatus.PAID and self.paid_at is None:
            self.paid_at = datetime.utcnow()

    def __repr__(self):
        return f"<Invoice(id={self.id}, invoice_number={self.invoice_number}, status={self.status}, amount={self.amount})>"
