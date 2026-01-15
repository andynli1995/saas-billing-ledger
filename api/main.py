"""FastAPI application entry point."""

from fastapi import FastAPI

from api import invoices, ledger, organizations, payments
from infra.config import settings

app = FastAPI(
    title="SaaS Billing Ledger",
    description="Production-minded SaaS billing and ledger service",
    version="0.1.0",
    debug=settings.debug,
)

# Register routers
app.include_router(organizations.router)
app.include_router(invoices.router)
app.include_router(payments.router)
app.include_router(ledger.router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}
