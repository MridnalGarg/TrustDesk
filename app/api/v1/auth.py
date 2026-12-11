
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.auth import CurrentUserResponse, RegisterRequest, RegisterResponse, UserResponse
from app.services.auth_service import AuthService
from app.schemas.auth import LoginRequest, TokenResponse
from app.core.config import settings

from sqlalchemy import select
from app.api.deps import get_current_membership
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership

router = APIRouter()


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
):
    service = AuthService(db)

    try:
        user, tenant, membership = service.register(
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            tenant_name=payload.tenant_name,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return RegisterResponse(
        user=UserResponse.model_validate(user),
        tenant_id=tenant.id,
        tenant_name=tenant.name,
        role=membership.role,
    )

@router.post("/token", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
):
    service = AuthService(db)

    try:
        token = service.login(
            email=payload.email,
            password=payload.password,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

@router.get("/me", response_model=CurrentUserResponse)
def get_me(
    membership: TenantMembership = Depends(get_current_membership),
    db: Session = Depends(get_db),
):
    tenant = db.scalar(
        select(Tenant).where(Tenant.id == membership.tenant_id)
    )

    return CurrentUserResponse(
        user_id=membership.user.id,
        email=membership.user.email,
        full_name=membership.user.full_name,
        tenant_id=tenant.id,
        tenant_name=tenant.name,
        role=membership.role,
    )
