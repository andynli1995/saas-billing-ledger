"""Organization and billing account API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.schemas import (
    BillingAccountCreate,
    BillingAccountResponse,
    OrganizationCreate,
    OrganizationResponse,
)
from domain.organization import BillingAccount, Organization
from infra.database import get_db

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    data: OrganizationCreate,
    db: Session = Depends(get_db),
):
    """Create a new organization."""
    organization = Organization(name=data.name)
    db.add(organization)
    db.commit()
    db.refresh(organization)
    return organization


@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: UUID,
    db: Session = Depends(get_db),
):
    """Get an organization by ID."""
    organization = db.query(Organization).filter(Organization.id == organization_id).first()
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Organization {organization_id} not found",
        )
    return organization


@router.post(
    "/{organization_id}/billing-accounts",
    response_model=BillingAccountResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_billing_account(
    organization_id: UUID,
    data: BillingAccountCreate,
    db: Session = Depends(get_db),
):
    """Create a new billing account for an organization."""
    # Verify organization exists
    organization = db.query(Organization).filter(Organization.id == organization_id).first()
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Organization {organization_id} not found",
        )

    # Verify organization_id matches
    if data.organization_id != organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Organization ID in path does not match request body",
        )

    billing_account = BillingAccount(
        organization_id=data.organization_id,
        name=data.name,
        currency=data.currency,
    )
    db.add(billing_account)
    db.commit()
    db.refresh(billing_account)
    return billing_account


@router.get("/{organization_id}/billing-accounts", response_model=list[BillingAccountResponse])
def list_billing_accounts(
    organization_id: UUID,
    db: Session = Depends(get_db),
):
    """List all billing accounts for an organization."""
    # Verify organization exists
    organization = db.query(Organization).filter(Organization.id == organization_id).first()
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Organization {organization_id} not found",
        )

    billing_accounts = (
        db.query(BillingAccount)
        .filter(BillingAccount.organization_id == organization_id)
        .all()
    )
    return billing_accounts


@router.get("/billing-accounts/{billing_account_id}", response_model=BillingAccountResponse)
def get_billing_account(
    billing_account_id: UUID,
    db: Session = Depends(get_db),
):
    """Get a billing account by ID."""
    billing_account = (
        db.query(BillingAccount)
        .filter(BillingAccount.id == billing_account_id)
        .first()
    )
    if not billing_account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Billing account {billing_account_id} not found",
        )
    return billing_account
