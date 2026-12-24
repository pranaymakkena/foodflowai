"""
Middleware for authentication, tenant isolation, and security.
"""

from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.auth import decode_token
from app.models.db_models import User

security = HTTPBearer()


class CurrentUser:
    """Dependency for getting current authenticated user."""

    def __init__(self, token_required: bool = True):
        self.token_required = token_required

    async def __call__(
        self,
        credentials: HTTPAuthorizationCredentials = Depends(security),
        db: Session = Depends(get_db),
    ) -> User:
        if not credentials:
            if self.token_required:
                raise HTTPException(status_code=401, detail="Not authenticated")
            return None

        payload = decode_token(credentials.credentials)

        if not payload:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        try:
            uid = int(user_id)
        except (ValueError, TypeError):
            raise HTTPException(status_code=401, detail="Invalid token payload")

        if payload.get("type", "access") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")

        user = db.query(User).filter(User.id == uid).first()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")

        # Revoked by password change / reset / "log out everywhere"
        if int(payload.get("tv", 0)) != int(user.token_version or 0):
            raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")

        if not user.is_active:
            raise HTTPException(status_code=403, detail="User is inactive")

        return user


class RoleRequired:
    """Dependency for role-based access control."""

    def __init__(self, *allowed_roles: str):
        self.allowed_roles = allowed_roles

    async def __call__(self, current_user: User = Depends(CurrentUser())) -> User:
        if current_user.role.value not in self.allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient permissions. Required roles: {', '.join(self.allowed_roles)}",
            )
        return current_user


class TenantAware:
    """Dependency for tenant isolation."""

    async def __call__(self, current_user: User = Depends(CurrentUser())) -> int:
        return current_user.organization_id


def verify_organization_access(user: User, organization_id: int) -> bool:
    return user.organization_id == organization_id
