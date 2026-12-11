from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_membership, get_db
from app.models.tenant_membership import TenantMembership
from app.schemas.order import OrderCreate, OrderResponse
from app.services.order_service import OrderService

router = APIRouter()


@router.post("", response_model=OrderResponse, status_code=201)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    try:
        return OrderService(db).create_order(membership.tenant_id, payload)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("", response_model=list[OrderResponse])
def get_orders(
    status: str | None = None,
    customer_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    return OrderService(db).get_all_orders(
        membership.tenant_id,
        status=status,
        customer_id=customer_id,
        limit=limit,
        offset=offset,
    )


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    order = OrderService(db).get_order(membership.tenant_id, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
