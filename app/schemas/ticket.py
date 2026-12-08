from pydantic import BaseModel
from datetime import datetime

class TicketResponse(BaseModel):
    ticket_id: str
    customer_id: str
    order_id: str
    channel: str
    subject: str
    body: str
    created_at: datetime
    status: str