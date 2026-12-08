from fastapi import FastAPI
from app.api.routes.tickets import router as ticket_router

app = FastAPI(title="TrustDesk Backend", version="1.0.0")

app.include_router(
    ticket_router,
    prefix="/api/v1/tickets",
    tags=["Tickets"]
)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "trustdesk"}
