"""Webhook service for creating and queuing webhook events."""

import json
import time
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from domain.invoice import Invoice
from domain.payment import PaymentAttempt
from domain.webhook import WebhookEvent, WebhookEventType
from infra.queue import Queue


class WebhookService:
    """
    Service for creating and queuing webhook events.
    
    This service ensures webhook events are deduplicated via event_id
    and queued for async delivery.
    """

    def __init__(self, db: Session):
        self.db = db
        self.queue = Queue("webhooks")

    def create_webhook_event(
        self,
        event_type: WebhookEventType,
        invoice_id: Optional[UUID] = None,
        payment_attempt_id: Optional[UUID] = None,
        event_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> WebhookEvent:
        """
        Create a webhook event and queue it for delivery.
        
        Args:
            event_type: Type of webhook event
            invoice_id: Associated invoice ID (if applicable)
            payment_attempt_id: Associated payment attempt ID (if applicable)
            event_id: Optional event ID for deduplication (auto-generated if not provided)
            payload: Optional custom payload (auto-generated if not provided)
            
        Returns:
            Created webhook event
            
        Raises:
            ValueError: If neither invoice_id nor payment_attempt_id is provided
        """
        if not invoice_id and not payment_attempt_id:
            raise ValueError("Either invoice_id or payment_attempt_id must be provided")

        # Generate event_id if not provided
        if not event_id:
            event_id = str(uuid4())

        # Check for duplicate event_id
        existing = (
            self.db.query(WebhookEvent)
            .filter(WebhookEvent.event_id == event_id)
            .first()
        )
        if existing:
            return existing

        # Generate payload if not provided
        if not payload:
            payload = self._generate_payload(
                event_type, invoice_id, payment_attempt_id
            )

        webhook_event = WebhookEvent(
            event_id=event_id,
            event_type=event_type,
            invoice_id=invoice_id,
            payment_attempt_id=payment_attempt_id,
            payload=json.dumps(payload),
        )

        self.db.add(webhook_event)
        self.db.flush()

        # Queue for async delivery
        self.queue.enqueue({"webhook_event_id": str(webhook_event.id)})

        return webhook_event

    def _generate_payload(
        self,
        event_type: WebhookEventType,
        invoice_id: Optional[UUID],
        payment_attempt_id: Optional[UUID],
    ) -> Dict[str, Any]:
        """Generate webhook payload from event type and associated entities."""
        payload = {
            "event_type": event_type.value,
            "timestamp": time.time(),
        }

        if invoice_id:
            invoice = (
                self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
            )
            if invoice:
                payload["invoice"] = {
                    "id": str(invoice.id),
                    "invoice_number": invoice.invoice_number,
                    "status": invoice.status.value,
                    "amount": str(invoice.amount),
                    "currency": invoice.currency,
                }

        if payment_attempt_id:
            payment_attempt = (
                self.db.query(PaymentAttempt)
                .filter(PaymentAttempt.id == payment_attempt_id)
                .first()
            )
            if payment_attempt:
                payload["payment_attempt"] = {
                    "id": str(payment_attempt.id),
                    "status": payment_attempt.status.value,
                    "amount": str(payment_attempt.amount),
                    "currency": payment_attempt.currency,
                }

        return payload
