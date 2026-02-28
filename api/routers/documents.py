"""
Documents & Sources retrieval router.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.rbac import get_current_user, require_team_access
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import (
    AuditAction, GeneratedDocument, Source, User, UserRole,
)
from api.models.schemas import GeneratedDocumentOut, SourceOut

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("/", response_model=list[GeneratedDocumentOut])
async def list_documents(
    client: Optional[str] = None,
    mode: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(GeneratedDocument)
    if current_user.role != UserRole.admin and current_user.team:
        q = q.where(GeneratedDocument.team == current_user.team)
    if client:
        q = q.where(GeneratedDocument.client == client)
    if mode:
        q = q.where(GeneratedDocument.mode == mode)

    result = await db.execute(q.order_by(GeneratedDocument.created_at.desc()).limit(100))
    docs = result.scalars().all()

    return [
        GeneratedDocumentOut(
            id=d.id, title=d.title, query=d.query, mode=d.mode,
            template=d.template, content_md=d.content_md,
            created_by=d.created_by, team=d.team, client=d.client,
            citations=[], created_at=d.created_at,
        )
        for d in docs
    ]


@router.get("/sources/{source_id}", response_model=SourceOut)
async def get_source(
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Source).where(Source.id == source_id))
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(404, "Source not found")

    require_team_access(source.team, current_user)

    await log_action(
        db, AuditAction.view_source,
        user=current_user,
        resource_type="source",
        resource_id=source.id,
    )
    await db.commit()
    return source
