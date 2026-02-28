"""
Authentication endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth.jwt_handler import hash_password, verify_password, create_access_token
from api.auth.rbac import get_current_user, ADMIN_ONLY
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import User, AuditAction, UserRole
from api.models.schemas import TokenResponse, UserCreate, UserOut
from api.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["auth"])
settings = get_settings()


@router.post("/token", response_model=TokenResponse)
async def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == form.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(form.password, user.hashed_pw):
        await log_action(
            db, AuditAction.login,
            ip_address=request.client.host if request.client else None,
            metadata={"success": False, "email_hash": hash_password(form.username)[:16]},
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    token = create_access_token(subject=user.email, role=user.role.value, team=user.team)

    await log_action(
        db, AuditAction.login, user=user,
        ip_address=request.client.host if request.client else None,
        metadata={"success": True},
    )
    await db.commit()

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post("/users", response_model=UserOut, dependencies=[Depends(ADMIN_ONLY)])
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_pw=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
        team=payload.team,
    )
    db.add(user)
    await db.flush()
    await log_action(
        db, AuditAction.user_created,
        user=current_user,
        resource_type="user",
        resource_id=user.id,
        metadata={"new_user_role": payload.role.value},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user
