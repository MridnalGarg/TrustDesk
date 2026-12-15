from fastapi import FastAPI
from app.api.v1.tickets import router as ticket_router
from app.api.v1.customers import router as customer_router
from app.api.v1.orders import router as order_router
from app.api import knowledge
from app.api.v1.drafts import router as draft_router

app = FastAPI(title="TrustDesk Backend", version="1.0.0")

app.include_router(
    customer_router,
    prefix="/api/v1/customers",
    tags=["Customers"],
)

app.include_router(
    order_router,
    prefix="/api/v1/orders",
    tags=["Orders"],
)

app.include_router(
    ticket_router,
    prefix="/api/v1/tickets",
    tags=["Tickets"]
)

app.include_router(
    knowledge.router,
    prefix="/api/v1/knowledge",
    tags=["Knowledge"],
)

app.include_router(
    draft_router,
    prefix="/api/v1/drafts",
    tags=["Response Drafts"],
)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "trustdesk"}

from app.api.v1.auth import router as auth_router

app.include_router(
    auth_router,
    prefix="/api/v1/auth",
    tags=["Authentication"],
)