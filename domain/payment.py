"""Payment attempt domain model with idempotency."""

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
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from infra.database import Base


class PaymentAttemptStatus(str, Enum):
    """
    Payment attempt lifecycle states.
    
    PENDING: Initial state, payment processing
    SUCCEEDED: Payment completed successfully
    FAILED: Payment failed (can be retried with new attempt)
    CANCELLED: Payment was cancelled
    """

    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PaymentAttempt(Base):
    """
    Represents a payment attempt with idempotency support.
    
    Idempotency is enforced via the idempotency_key, which must be unique
    per billing account. This ensures that retries of the same payment
    request do not create duplicate charges.
    
    Invariants:
    - Amount must be positive
    - Idempotency key must be unique per billing account
    - Each attempt must reference an invoice
    - Status transitions: PENDING -> SUCCEEDED/FAILED/CANCELLED
    """

    __tablename__ = "payment_attempts"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    billing_account_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("billing_accounts.id"),
        nullable=False,
        index=True,
    )
    invoice_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("invoices.id"),
        nullable=False,
        index=True,
    )
    idempotency_key = Column(String(255), nullable=False, index=True)
    status = Column(
        SQLEnum(PaymentAttemptStatus, name="payment_attempt_status"),
        nullable=False,
        default=PaymentAttemptStatus.PENDING,
        index=True,
    )
    amount = Column(Numeric(19, 4), nullable=False)
    currency = Column(String(3), nullable=False, default="USD")
    
    # Payment processing details
    payment_method = Column(String(50), nullable=True)  # e.g., "card", "ach", "wire"
    external_payment_id = Column(String(255), nullable=True)  # ID from payment provider
    failure_reason = Column(Text, nullable=True)  # Set when status is FAILED
    
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)  # Set when status changes to terminal

    __table_args__ = (
        CheckConstraint("amount > 0", name="payment_amount_positive"),
        UniqueConstraint(
            "billing_account_id",
            "idempotency_key",
            name="unique_idempotency_per_account",
        ),
    )

    def can_transition_to(self, new_status: PaymentAttemptStatus) -> bool:
        """
        Check if a status transition is valid.
        
        Returns True if the transition is allowed, False otherwise.
        """
        if self.status == PaymentAttemptStatus.PENDING:
            return new_status in (
                PaymentAttemptStatus.SUCCEEDED,
                PaymentAttemptStatus.FAILED,
                PaymentAttemptStatus.CANCELLED,
            )
        # Terminal states cannot transition
        return False

    def transition_to(self, new_status: PaymentAttemptStatus, failure_reason: Optional[str] = None) -> None:
        """
        Transition payment attempt to a new status.
        
        Raises ValueError if the transition is invalid.
        """
        if not self.can_transition_to(new_status):
            raise ValueError(
                f"Cannot transition payment attempt {self.id} from {self.status} to {new_status}"
            )

        self.status = new_status
        self.updated_at = datetime.utcnow()

        if new_status in (
            PaymentAttemptStatus.SUCCEEDED,
            PaymentAttemptStatus.FAILED,
            PaymentAttemptStatus.CANCELLED,
        ):
            if self.completed_at is None:
                self.completed_at = datetime.utcnow()

        if new_status == PaymentAttemptStatus.FAILED and failure_reason:
            self.failure_reason = failure_reason

    def __repr__(self):
        return (
            f"<PaymentAttempt(id={self.id}, invoice_id={self.invoice_id}, "
            f"status={self.status}, amount={self.amount})>"
        )
