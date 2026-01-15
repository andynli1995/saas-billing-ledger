# Architecture Documentation

## Overview

This is a single-service SaaS billing and ledger system designed for correctness, maintainability, and explicit domain modeling. The architecture prioritizes clarity over abstraction and makes tradeoffs explicit.

## System Boundaries

### Domain Layer (`/domain`)

The domain layer contains the core business models and rules:

- **Organization**: Top-level customer entity
- **BillingAccount**: Billing account for an organization (supports multiple accounts per org)
- **Invoice**: Invoice with explicit lifecycle (DRAFT → ISSUED → PAID/FAILED/VOID)
- **LedgerEntry**: Append-only ledger entries (DEBIT/CREDIT)
- **PaymentAttempt**: Payment attempts with idempotency keys
- **WebhookEvent**: Webhook events with deduplication

**Key Principles:**
- Models enforce invariants (e.g., positive amounts, valid state transitions)
- State transitions are explicit and validated
- No business logic in models (only state management)

### Services Layer (`/services`)

The services layer orchestrates business workflows:

- **InvoiceService**: Manages invoice lifecycle and creates ledger entries
- **PaymentService**: Handles payment attempts with idempotency
- **LedgerService**: Provides read-only access to ledger entries and balances
- **BillingService**: High-level orchestration of billing workflows
- **WebhookService**: Creates and queues webhook events

**Key Principles:**
- Services coordinate between domain models
- Business rules are enforced in services, not in models
- Services are stateless (state lives in database)
- All database writes go through services

### Infrastructure Layer (`/infra`)

The infrastructure layer provides technical capabilities:

- **Database**: SQLAlchemy models, session management
- **Redis**: Queue abstraction for background jobs
- **Config**: Environment-based configuration
- **Workers**: Background workers for async processing

**Key Principles:**
- Infrastructure is swappable (e.g., queue implementation)
- No business logic in infrastructure
- Infrastructure failures are handled gracefully

### API Layer (`/api`)

The API layer is thin and boring:

- Routes delegate to services
- Request/response validation via Pydantic
- No business logic in routes

**Key Principles:**
- Routes are thin wrappers around services
- Validation happens at the API boundary
- Errors are translated to HTTP status codes

## Data Flow

### Invoice Lifecycle

1. **Create Invoice** (DRAFT)
   - API: `POST /invoices`
   - Service: `InvoiceService.create_invoice()`
   - Result: Invoice in DRAFT status

2. **Issue Invoice** (DRAFT → ISSUED)
   - API: `POST /invoices/{id}/issue`
   - Service: `InvoiceService.issue_invoice()`
   - Actions:
     - Transition invoice to ISSUED
     - Create DEBIT ledger entry
     - Create webhook event (queued)

3. **Process Payment** (ISSUED → PAID)
   - API: `POST /payments`
   - Service: `BillingService.process_payment()`
   - Actions:
     - Create payment attempt (idempotent)
     - Queue payment for async processing
     - Worker processes payment
     - On success: Transition invoice to PAID, create CREDIT ledger entry
     - On failure: Transition invoice to FAILED
     - Create webhook events (queued)

4. **Void Invoice** (ISSUED → VOID)
   - API: `POST /invoices/{id}/void`
   - Service: `InvoiceService.void_invoice()`
   - Actions:
     - Transition invoice to VOID
     - Create CREDIT ledger entry (reverses DEBIT)
     - Create webhook event (queued)

### Ledger Entries

Ledger entries are append-only and immutable:

- **DEBIT**: Created when invoice is issued (money owed)
- **CREDIT**: Created when invoice is paid or voided (money received or reversed)

Balance calculation:
```
balance = sum(DEBIT entries) - sum(CREDIT entries)
```

A positive balance means the account owes money.
A negative balance means the account has a credit.

### Idempotency

**Payment Attempts:**
- Idempotency key is unique per billing account
- Duplicate requests with same key return existing attempt
- Enforced via database unique constraint

**Webhook Events:**
- Event ID is unique across all events
- Duplicate event IDs return existing event
- Enforced via database unique constraint

## Failure Modes

### Database Failures

- All database operations use transactions
- Failed operations roll back automatically
- Services handle database errors and raise appropriate exceptions

### Queue Failures

- Jobs are queued but not guaranteed to be processed immediately
- Workers retry failed jobs (basic retry, no exponential backoff yet)
- Failed jobs remain in queue for manual inspection

### Payment Processing Failures

- Payment attempts are created synchronously
- Actual processing happens asynchronously
- Failed payments transition invoice to FAILED status
- Failed invoices can be retried by creating new payment attempts

### Webhook Delivery Failures

- Webhook events are queued for async delivery
- Failed deliveries are not retried automatically (would need retry logic)
- Events remain in queue for manual inspection

## Tradeoffs

### Single Service vs Microservices

**Chosen: Single Service**

**Rationale:**
- Money operations require strong consistency
- Distributed transactions add complexity and failure modes
- A well-structured monolith is easier to reason about
- Can split later if needed (service boundaries are clear)

**Tradeoff:**
- Less horizontal scalability (but sufficient for most use cases)
- All components share the same database

### Synchronous vs Asynchronous Payment Processing

**Chosen: Hybrid (sync creation, async processing)**

**Rationale:**
- Payment attempt creation is synchronous (for immediate feedback)
- Actual payment processing is asynchronous (can take time)
- Idempotency ensures safe retries

**Tradeoff:**
- Payment status is not immediately available (requires polling)
- Could add webhook/event system for real-time updates

### Simple Queue vs Robust Queue System

**Chosen: Simple Redis-based queue**

**Rationale:**
- Minimal dependencies
- Sufficient for current needs
- Easy to understand and debug

**Tradeoff:**
- No built-in retry strategies
- No dead letter queue
- Could migrate to Celery/RQ later if needed

### Append-Only Ledger vs Mutable Records

**Chosen: Append-only ledger**

**Rationale:**
- Provides audit trail
- Prevents accidental data loss
- Corrections made through new entries, not modifications

**Tradeoff:**
- More storage required (but storage is cheap)
- Balance calculations require summing entries

## Non-Goals

This system explicitly does NOT include:

- Real payment provider integration (simulated)
- Authentication/authorization (out of scope)
- Multi-currency conversion (single currency per account)
- Complex retry strategies (basic retry only)
- Event sourcing (traditional relational model)
- Microservices (single service architecture)
- Real-time webhooks (queued for async delivery)

## Future Considerations

If this system were to evolve, consider:

1. **Payment Provider Integration**: Replace simulation with real provider (Stripe, etc.)
2. **Retry Strategies**: Add exponential backoff for failed jobs
3. **Dead Letter Queue**: Handle permanently failed jobs
4. **Webhook Retries**: Automatic retry with backoff for webhook delivery
5. **Event System**: Real-time events for payment status updates
6. **Multi-Currency**: Support currency conversion and multi-currency accounts
7. **Authentication**: Add API key or OAuth authentication
8. **Rate Limiting**: Protect API endpoints from abuse

These are explicitly deferred to keep the current system focused and maintainable.
