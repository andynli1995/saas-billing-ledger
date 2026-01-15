"""Webhook event domain model with deduplication."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Column,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from infra.database import Base


class WebhookEventType(str, Enum):
    """Types of webhook events."""

    INVOICE_ISSUED = "invoice.issued"
    INVOICE_PAID = "invoice.paid"
    INVOICE_FAILED = "invoice.failed"
    INVOICE_VOIDED = "invoice.voided"
    PAYMENT_SUCCEEDED = "payment.succeeded"
    PAYMENT_FAILED = "payment.failed"


class WebhookEvent(Base):
    """
    Represents a webhook event with deduplication support.
    
    Webhook events are deduplicated using the event_id, which should be
    provided by the caller. This prevents processing the same event multiple
    times if webhooks are retried.
    
    Invariants:
    - Event ID must be unique (enforced by database constraint)
    - Each event must reference a source entity (invoice or payment)
    - Events are immutable once created
    """

    __tablename__ = "webhook_events"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    event_id = Column(String(255), nullable=False, unique=True, index=True)
    event_type = Column(
        SQLEnum(WebhookEventType, name="webhook_event_type"),
        nullable=False,
        index=True,
    )
    
    # Reference to the source entity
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
    
    payload = Column(Text, nullable=False)  # JSON payload
    processed_at = Column(DateTime, nullable=True)  # Set when event is processed
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)

    __table_args__ = (
        CheckConstraint(
            "invoice_id IS NOT NULL OR payment_attempt_id IS NOT NULL",
            name="webhook_must_reference_entity",
        ),
        Index("idx_webhook_created", "created_at"),
    )

    def __repr__(self):
        return (
            f"<WebhookEvent(id={self.id}, event_id={self.event_id}, "
            f"event_type={self.event_type})>"
        )
