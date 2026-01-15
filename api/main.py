"""FastAPI application entry point."""

from fastapi import FastAPI

from infra.config import settings

app = FastAPI(
    title="SaaS Billing Ledger",
    description="Production-minded SaaS billing and ledger service",
    version="0.1.0",
    debug=settings.debug,
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}
