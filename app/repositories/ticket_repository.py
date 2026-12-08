class TicketRepository:

    def __init__(self):
        self.tickets = [
            {
                "ticket_id": "tkt_9001",
                "customer_id": "cus_1001",
                "order_id": "ord_5001",
                "channel": "email",
                "subject": "Received damaged earbuds",
                "body": "My earbuds arrived damaged. Can I get a replacement?",
                "created_at": "2026-06-28T10:15:00+05:30",
                "status": "open"
            }
        ]

    def get_all(self):
        return self.tickets