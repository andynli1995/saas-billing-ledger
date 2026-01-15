"""Background workers for async processing."""

import logging
import time
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from domain.payment import PaymentAttempt, PaymentAttemptStatus
from domain.webhook import WebhookEvent
from infra.database import SessionLocal
from infra.queue import Queue

logger = logging.getLogger(__name__)


class PaymentWorker:
    """
    Worker for processing payment attempts asynchronously.
    
    This worker:
    1. Processes payment attempts from the queue
    2. Simulates payment processing (in production, would call payment provider)
    3. Updates payment status and invoice status
    4. Is idempotent (safe to retry)
    """

    def __init__(self):
        self.queue = Queue("payments")
        self.db: Optional[Session] = None

    def process_payment_attempt(self, payment_attempt_id: UUID) -> None:
        """
        Process a single payment attempt.
        
        This method is idempotent: if the payment attempt is already
        in a terminal state, it will return without making changes.
        
        Args:
            payment_attempt_id: The payment attempt to process
        """
        db = SessionLocal()
        try:
            payment_attempt = (
                db.query(PaymentAttempt)
                .filter(PaymentAttempt.id == payment_attempt_id)
                .first()
            )

            if not payment_attempt:
                logger.warning(f"Payment attempt {payment_attempt_id} not found")
                return

            # Idempotency check: if already processed, skip
            if payment_attempt.status != PaymentAttemptStatus.PENDING:
                logger.info(
                    f"Payment attempt {payment_attempt_id} already processed with status {payment_attempt.status}"
                )
                return

            # Simulate payment processing
            # In production, this would call a payment provider API
            import random

            # Simulate 90% success rate
            if random.random() < 0.9:
                logger.info(f"Payment attempt {payment_attempt_id} succeeded")
                from services.payment_service import PaymentService

                payment_service = PaymentService(db)
                payment_service.mark_payment_succeeded(payment_attempt.id)
            else:
                logger.warning(f"Payment attempt {payment_attempt_id} failed")
                from services.payment_service import PaymentService

                payment_service = PaymentService(db)
                payment_service.mark_payment_failed(
                    payment_attempt.id, "Simulated payment failure"
                )

            db.commit()
        except Exception as e:
            logger.error(f"Error processing payment attempt {payment_attempt_id}: {e}")
            db.rollback()
            raise
        finally:
            db.close()

    def run(self, max_jobs: Optional[int] = None) -> None:
        """
        Run the worker, processing jobs from the queue.
        
        Args:
            max_jobs: Maximum number of jobs to process (None = infinite)
        """
        jobs_processed = 0
        logger.info("Payment worker started")

        while max_jobs is None or jobs_processed < max_jobs:
            try:
                job = self.queue.dequeue(timeout=1)
                if job:
                    payment_attempt_id = UUID(job["payment_attempt_id"])
                    self.process_payment_attempt(payment_attempt_id)
                    jobs_processed += 1
            except KeyboardInterrupt:
                logger.info("Payment worker stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in payment worker: {e}")
                time.sleep(1)  # Brief pause before retrying

        logger.info(f"Payment worker finished, processed {jobs_processed} jobs")


class WebhookWorker:
    """
    Worker for delivering webhook events.
    
    This worker:
    1. Processes webhook events from the queue
    2. Delivers webhooks to configured endpoints
    3. Is idempotent (deduplication via event_id)
    """

    def __init__(self):
        self.queue = Queue("webhooks")
        self.db: Optional[Session] = None

    def deliver_webhook(self, webhook_event_id: UUID) -> None:
        """
        Deliver a single webhook event.
        
        This method is idempotent: if the webhook has already been
        processed, it will return without making changes.
        
        Args:
            webhook_event_id: The webhook event to deliver
        """
        db = SessionLocal()
        try:
            webhook_event = (
                db.query(WebhookEvent)
                .filter(WebhookEvent.id == webhook_event_id)
                .first()
            )

            if not webhook_event:
                logger.warning(f"Webhook event {webhook_event_id} not found")
                return

            # Idempotency check: if already processed, skip
            if webhook_event.processed_at is not None:
                logger.info(
                    f"Webhook event {webhook_event_id} already processed at {webhook_event.processed_at}"
                )
                return

            # In production, this would make an HTTP request to the webhook URL
            # For now, we just mark it as processed
            logger.info(
                f"Delivering webhook event {webhook_event_id} (type: {webhook_event.event_type})"
            )

            # Simulate webhook delivery
            # In production: requests.post(webhook_url, json=webhook_event.payload)
            webhook_event.processed_at = datetime.utcnow()

            db.commit()
        except Exception as e:
            logger.error(f"Error delivering webhook event {webhook_event_id}: {e}")
            db.rollback()
            raise
        finally:
            db.close()

    def run(self, max_jobs: Optional[int] = None) -> None:
        """
        Run the worker, processing jobs from the queue.
        
        Args:
            max_jobs: Maximum number of jobs to process (None = infinite)
        """
        jobs_processed = 0
        logger.info("Webhook worker started")

        while max_jobs is None or jobs_processed < max_jobs:
            try:
                job = self.queue.dequeue(timeout=1)
                if job:
                    webhook_event_id = UUID(job["webhook_event_id"])
                    self.deliver_webhook(webhook_event_id)
                    jobs_processed += 1
            except KeyboardInterrupt:
                logger.info("Webhook worker stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in webhook worker: {e}")
                time.sleep(1)  # Brief pause before retrying

        logger.info(f"Webhook worker finished, processed {jobs_processed} jobs")
