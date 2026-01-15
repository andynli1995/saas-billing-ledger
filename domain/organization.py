"""Organization and billing account domain models."""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import Column, DateTime, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from infra.database import Base


class Organization(Base):
    """
    Represents a customer organization.
    
    An organization is the top-level entity that owns billing accounts.
    """

    __tablename__ = "organizations"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Organization(id={self.id}, name={self.name})>"


class BillingAccount(Base):
    """
    Represents a billing account for an organization.
    
    A billing account tracks billing information and payment methods.
    An organization can have multiple billing accounts (e.g., for different
    products or regions).
    """

    __tablename__ = "billing_accounts"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    organization_id = Column(PG_UUID(as_uuid=True), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    currency = Column(String(3), nullable=False, default="USD")  # ISO 4217
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<BillingAccount(id={self.id}, organization_id={self.organization_id}, currency={self.currency})>"
