
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_membership
from app.models.tenant_membership import TenantMembership
from app.services.ticket_service import TicketService
from app.schemas.ticket import (
    TicketActivityResponse,
    TicketCreate,
    TicketMessageCreate,
    TicketResponse,
    TicketUpdate,
)

router = APIRouter()


@router.get("", response_model=list[TicketResponse])
def get_tickets(
    status: str | None = None,
    customer_id: UUID | None = None,
    order_id: UUID | None = None,
    channel: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    service = TicketService(db)

    return service.get_all_tickets(
        membership.tenant_id,
        status=status,
        customer_id=customer_id,
        order_id=order_id,
        channel=channel,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=TicketResponse, status_code=201)
def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    service = TicketService(db)

    try:
        return service.create_ticket(membership.tenant_id, payload)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    ticket = TicketService(db).get_ticket(
        membership.tenant_id,
        ticket_id,
    )

    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return ticket


@router.patch("/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: UUID,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    service = TicketService(db)

    try:
        ticket = service.update_ticket(
            membership.tenant_id,
            ticket_id,
            payload,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return ticket


@router.get(
    "/{ticket_id}/history",
    response_model=list[TicketActivityResponse],
)
def get_ticket_history(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    history = TicketService(db).get_ticket_history(
        membership.tenant_id,
        ticket_id,
    )

    if history is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return history


@router.post(
    "/{ticket_id}/messages",
    response_model=TicketActivityResponse,
    status_code=201,
)
def add_ticket_message(
    ticket_id: UUID,
    payload: TicketMessageCreate,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    activity = TicketService(db).add_message(
        membership.tenant_id,
        ticket_id,
        payload,
        membership.user_id
    )

    if activity is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return activity
