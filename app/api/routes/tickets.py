from fastapi import APIRouter
from app.services.ticket_service import TicketService
from app.schemas.ticket import TicketResponse

router = APIRouter()
service = TicketService()


@router.get("", response_model=list[TicketResponse])
def get_tickets():
    return service.get_all_tickets()