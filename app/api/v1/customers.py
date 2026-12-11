from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, get_db
from app.models.tenant_membership import TenantMembership
from app.schemas.customer import CustomerCreate, CustomerResponse, CustomerUpdate
from app.services.customer_service import CustomerService

router = APIRouter()


@router.post("", response_model=CustomerResponse, status_code=201)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    try:
        return CustomerService(db).create_customer(membership.tenant_id, payload)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("", response_model=list[CustomerResponse])
def get_customers(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    return CustomerService(db).get_all_customers(
        membership.tenant_id,
        limit=limit,
        offset=offset,
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    customer = CustomerService(db).get_customer(membership.tenant_id, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.patch("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: UUID,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    customer = CustomerService(db).update_customer(
        membership.tenant_id,
        customer_id,
        payload,
    )
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer
