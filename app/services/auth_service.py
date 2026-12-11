
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.core.security import hash_password
from app.core.security import verify_password, create_access_token
from app.core.config import settings


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def register(self, email: str, password: str, full_name: str, tenant_name: str):
        normalized_email = email.strip().lower()

        existing_user = self.db.scalar(
            select(User).where(User.email == normalized_email)
        )

        if existing_user:
            raise ValueError("Email is already registered")

        try:
            user = User(
                email=normalized_email,
                password_hash=hash_password(password),
                full_name=full_name.strip(),
            )

            tenant = Tenant(name=tenant_name.strip())

            self.db.add_all([user, tenant])
            self.db.flush()

            membership = TenantMembership(
                user_id=user.id,
                tenant_id=tenant.id,
                role="owner",
            )

            self.db.add(membership)
            self.db.commit()

            self.db.refresh(user)
            self.db.refresh(tenant)
            self.db.refresh(membership)

            return user, tenant, membership

        except IntegrityError:
            self.db.rollback()
            raise ValueError("Registration failed. The email may already be registered.")

        except Exception:
            self.db.rollback()
            raise

    def login(self, email: str, password: str):
        normalized_email = email.strip().lower()

        user = self.db.scalar(
            select(User).where(User.email == normalized_email)
        )

        # Use the same error for unknown email and incorrect password.
        if not user or not verify_password(password, user.password_hash):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("Invalid email or password")

        membership = self.db.scalar(
            select(TenantMembership)
            .where(TenantMembership.user_id == user.id)
            .order_by(TenantMembership.created_at.asc())
        )

        if not membership:
            raise ValueError("Invalid email or password")

        token = create_access_token(
            user_id=user.id,
            tenant_id=membership.tenant_id,
            role=membership.role,
        )

        return token