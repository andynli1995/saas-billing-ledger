# SaaS Billing Ledger

A production-minded SaaS billing and ledger service that prioritizes correctness, explicit domain modeling, and failure safety.

## Architecture

This is a single-service architecture with clear boundaries:

- `/domain` - Core domain models and business rules
- `/services` - Business workflows and orchestration
- `/infra` - Infrastructure code (database, queues, external clients)
- `/api` - Thin API layer (routes, request/response models)

Business logic does not live in routes. Workers are idempotent and retry-safe. Ledger entries are append-only.

## Technology Stack

- Python 3.11+
- FastAPI for the API layer
- PostgreSQL for persistence
- SQLAlchemy for ORM
- Redis for queue/background jobs
- pytest for testing
- Docker Compose for local development

## Development Setup

```bash
# Start dependencies (PostgreSQL and Redis)
docker-compose up -d

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start the API server
uvicorn api.main:app --reload

# In separate terminals, start workers:
python scripts/run_worker.py payment
python scripts/run_worker.py webhook
```

## API Usage Examples

### Create Organization and Billing Account

```bash
# Create organization
curl -X POST http://localhost:8000/organizations \
  -H "Content-Type: application/json" \
  -d '{"name": "Acme Corp"}'

# Create billing account
curl -X POST http://localhost:8000/organizations/{org_id}/billing-accounts \
  -H "Content-Type: application/json" \
  -d '{
    "organization_id": "{org_id}",
    "name": "Primary Account",
    "currency": "USD"
  }'
```

### Create and Issue Invoice

```bash
# Create invoice (DRAFT)
curl -X POST http://localhost:8000/invoices \
  -H "Content-Type: application/json" \
  -d '{
    "billing_account_id": "{account_id}",
    "invoice_number": "INV-001",
    "amount": "100.00",
    "currency": "USD",
    "description": "Monthly subscription"
  }'

# Issue invoice (DRAFT → ISSUED)
curl -X POST http://localhost:8000/invoices/{invoice_id}/issue
```

### Process Payment

```bash
# Process payment (idempotent)
curl -X POST http://localhost:8000/payments \
  -H "Content-Type: application/json" \
  -d '{
    "billing_account_id": "{account_id}",
    "invoice_id": "{invoice_id}",
    "amount": "100.00",
    "idempotency_key": "payment-123",
    "currency": "USD"
  }'

# Payment is queued for async processing
# Check status:
curl http://localhost:8000/payments/{payment_attempt_id}
```

### Query Ledger

```bash
# Get account balance
curl http://localhost:8000/ledger/billing-accounts/{account_id}/balance

# Get ledger entries
curl http://localhost:8000/ledger/billing-accounts/{account_id}/entries?limit=100
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=domain --cov=services --cov=api
```

## Design Decisions

### Why a single service?

This system handles money-adjacent operations. Splitting into microservices would introduce distributed transaction complexity and failure modes that are unnecessary at this stage. A well-structured monolith is easier to reason about and maintain.

### Why explicit domain models?

Money operations require clear invariants. Explicit models make these invariants visible and testable. We avoid implicit behavior that could lead to incorrect state transitions.

### Why append-only ledger?

Ledger entries are immutable. This ensures auditability and prevents accidental data loss. Corrections are made through new entries, not modifications.

### Non-Goals

- Real payment processing (we simulate payment attempts)
- External payment provider SDKs
- Event sourcing (we use a traditional relational model)
- Microservices
- Premature scaling patterns

## Key Features

- **Explicit Domain Models**: Clear lifecycle states and invariants
- **Idempotent Operations**: Payment attempts and webhooks are deduplicated
- **Append-Only Ledger**: Immutable audit trail of all transactions
- **Async Processing**: Background workers for payments and webhooks
- **State Transition Validation**: Invalid transitions are prevented
- **Comprehensive Tests**: Behavior-focused tests for core workflows

## Project Status

**Complete**: All core phases implemented:
- ✅ Phase 1: Project skeleton and infrastructure
- ✅ Phase 2: Core domain models
- ✅ Phase 3: Business workflows and invariants
- ✅ Phase 4: API layer
- ✅ Phase 5: Async processing and retry safety
- ✅ Phase 6: Tests for behavior and failure modes
- ✅ Phase 7: Documentation and final polish

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed architecture documentation.
