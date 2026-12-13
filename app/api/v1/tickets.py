
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_membership
from app.models.tenant_membership import TenantMembership
from app.models.ticket_triage import TicketTriageResult
from app.services.ticket_service import TicketService
from app.schemas.ticket import (
    TicketActivityResponse,
    TicketCreate,
    TicketMessageCreate,
    TicketResponse,
    TicketUpdate,
)
from app.schemas.triage import (
    EvidenceStrength,
    ModelConfidence,
    TriageEvidence,
    TriageResponse,
)
from app.services.triage_service import (
    TicketTriageService,
    TriageUnavailableError,
)
from app.services.triage_policy import (
    calculate_evidence_strength,
    derive_decision_confidence,
)

router = APIRouter()


def _triage_response(result: TicketTriageResult) -> TriageResponse:
    reported_model_confidence = result.model_confidence
    model_confidence = ModelConfidence(
        category=float(reported_model_confidence["category"]),
        intent=float(reported_model_confidence["intent"]),
        priority=float(reported_model_confidence["priority"]),
        sentiment=float(reported_model_confidence["sentiment"]),
        overall=float(reported_model_confidence["overall"]),
    )
    evidence = [
        TriageEvidence.model_validate(item)
        for item in result.evidence
    ]
    stored_evidence_strength = result.evidence_strength
    evidence_strength = (
        EvidenceStrength.model_validate(stored_evidence_strength)
        if stored_evidence_strength is not None
        else calculate_evidence_strength(item.field for item in evidence)
    )
    decision_confidence = result.decision_confidence or derive_decision_confidence(
        model_confidence,
        evidence_strength,
    )

    return TriageResponse(
        id=result.id,
        ticket_id=result.ticket_id,
        category=result.category,
        intent=result.intent,
        model_priority=result.model_priority,
        priority=result.priority,
        sentiment=result.sentiment,
        summary=result.summary,
        escalation_required=result.escalation_required,
        escalation_reasons=result.escalation_reasons,
        model_confidence=model_confidence,
        evidence_strength=evidence_strength,
        decision_confidence=decision_confidence,
        evidence=evidence,
        model_name=result.model_name,
        model_version=result.model_version,
        prompt_version=result.prompt_version,
        status=result.status,
        created_at=result.created_at,
    )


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


@router.post(
    "/{ticket_id}/triage",
    response_model=TriageResponse,
)
def triage_ticket(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    service = TicketTriageService(db)
    try:
        result = service.triage(
            membership.tenant_id,
            ticket_id,
            membership_user_id=membership.user_id,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail="Ticket not found") from error
    except TriageUnavailableError as error:
        detail = (
            str(error)
            if error.code == "llm_api_key_missing"
            else "Triage is temporarily unavailable"
        )
        raise HTTPException(
            status_code=503,
            detail=detail,
        ) from error

    return _triage_response(result)


@router.get(
    "/{ticket_id}/triage",
    response_model=TriageResponse,
)
def get_ticket_triage(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    service = TicketTriageService(db)
    result = service.get_latest(membership.tenant_id, ticket_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket triage result not found",
        )

    return _triage_response(result)
