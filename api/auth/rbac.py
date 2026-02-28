"""
Role-Based Access Control (RBAC) dependency providers.

Roles hierarchy:
    admin > strateeg > account > creatief > researcher

Permissions matrix:
    admin:      full access, user management
    strateeg:   generate (all templates), search, ingest, factcheck
    account:    generate (klant_presentatie), search, ingest
    creatief:   generate (concept_richtingen), search
    researcher: search, factcheck, research (external mode)
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth.jwt_handler import decode_access_token
from api.database import get_db
from api.models.db_models import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_email: str = payload.get("sub")
        if not user_email:
            raise credentials_exc
    except JWTError:
        raise credentials_exc

    result = await db.execute(select(User).where(User.email == user_email))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise credentials_exc
    return user


def require_role(*allowed_roles: UserRole):
    """Factory: returns a dependency that enforces role membership."""
    async def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not permitted for this action.",
            )
        return current_user
    return _checker


def require_team_access(resource_team: Optional[str], user: User) -> None:
    """
    Enforce team-level data isolation.
    Admins bypass. Others must match team or resource_team must be None (global).
    """
    if user.role == UserRole.admin:
        return
    if resource_team is None:
        return  # Global resource, accessible to all
    if user.team != resource_team:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this resource (team mismatch).",
        )


# Role groups for convenience
ADMIN_ONLY = require_role(UserRole.admin)
ADMIN_OR_STRATEEG = require_role(UserRole.admin, UserRole.strateeg)
CAN_GENERATE = require_role(UserRole.admin, UserRole.strateeg, UserRole.account, UserRole.creatief)
CAN_INGEST = require_role(UserRole.admin, UserRole.strateeg, UserRole.account)
CAN_RESEARCH = require_role(UserRole.admin, UserRole.strateeg, UserRole.researcher)
CAN_FACTCHECK = require_role(UserRole.admin, UserRole.strateeg, UserRole.researcher)
