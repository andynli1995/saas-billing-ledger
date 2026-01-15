"""Pytest configuration and fixtures."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from domain.invoice import Invoice
from domain.ledger import LedgerEntry
from domain.organization import BillingAccount, Organization
from domain.payment import PaymentAttempt
from domain.webhook import WebhookEvent
from infra.database import Base


@pytest.fixture
def db_engine():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def db_session(db_engine):
    """Create a database session for testing."""
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.rollback()
    session.close()


@pytest.fixture
def organization(db_session):
    """Create a test organization."""
    org = Organization(name="Test Organization")
    db_session.add(org)
    db_session.commit()
    db_session.refresh(org)
    return org


@pytest.fixture
def billing_account(db_session, organization):
    """Create a test billing account."""
    account = BillingAccount(
        organization_id=organization.id,
        name="Test Billing Account",
        currency="USD",
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)
    return account
