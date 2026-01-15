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
# Start dependencies
docker-compose up -d

# Install dependencies
pip install -r requirements.txt

# Run migrations (when available)
alembic upgrade head

# Start the API server
uvicorn api.main:app --reload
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

## Project Status

Currently in Phase 1: Project skeleton and infrastructure setup.
