"""Pydantic schemas for API request/response models."""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


# Organization schemas
class OrganizationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Billing account schemas
class BillingAccountCreate(BaseModel):
    organization_id: UUID
    name: str = Field(..., min_length=1, max_length=255)
    currency: str = Field(default="USD", min_length=3, max_length=3)


class BillingAccountResponse(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    currency: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Invoice schemas
class InvoiceCreate(BaseModel):
    billing_account_id: UUID
    invoice_number: str = Field(..., min_length=1, max_length=50)
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    description: Optional[str] = None


class InvoiceResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    invoice_number: str
    status: str
    amount: Decimal
    currency: str
    description: Optional[str]
    issued_at: Optional[datetime]
    paid_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Payment schemas
class PaymentCreate(BaseModel):
    billing_account_id: UUID
    invoice_id: UUID
    amount: Decimal = Field(..., gt=0)
    idempotency_key: str = Field(..., min_length=1, max_length=255)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    payment_method: Optional[str] = Field(None, max_length=50)
    external_payment_id: Optional[str] = Field(None, max_length=255)


class PaymentAttemptResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    invoice_id: UUID
    idempotency_key: str
    status: str
    amount: Decimal
    currency: str
    payment_method: Optional[str]
    external_payment_id: Optional[str]
    failure_reason: Optional[str]
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


# Ledger schemas
class LedgerEntryResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    entry_type: str
    amount: Decimal
    currency: str
    invoice_id: Optional[UUID]
    payment_attempt_id: Optional[UUID]
    description: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class BalanceResponse(BaseModel):
    billing_account_id: UUID
    currency: str
    balance: Decimal
    # balance > 0 means account owes money
    # balance < 0 means account has credit
