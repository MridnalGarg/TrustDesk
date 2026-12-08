from app.repositories.ticket_repository import TicketRepository

class TicketService:

    def __init__(self):
        self.repository = TicketRepository()

    def get_all_tickets(self):
        return self.repository.get_all()