"""
Ingest router — upload documents for local knowledge base.
"""
import hashlib
import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth.rbac import CAN_INGEST, get_current_user, require_team_access
from api.config import get_settings
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import (
    AuditAction, IngestJob, Source, SourceType, User,
)
from api.models.schemas import IngestJobOut, SourceOut

router = APIRouter(prefix="/api/ingest", tags=["ingest"])
settings = get_settings()

ALLOWED_EXTENSIONS = {
    "pdf": SourceType.pdf,
    "docx": SourceType.docx,
    "pptx": SourceType.pptx,
    "txt": SourceType.txt,
    "md": SourceType.md,
    "csv": SourceType.csv,
}


def _detect_type(filename: str) -> SourceType:
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '.{ext}'. Allowed: {list(ALLOWED_EXTENSIONS)}",
        )
    return ALLOWED_EXTENSIONS[ext]


@router.post("/", response_model=IngestJobOut)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(...),
    author: Optional[str] = Form(None),
    source_date: Optional[str] = Form(None),
    client: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(CAN_INGEST),
):
    # Size limit check
    content = await file.read()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(413, f"File exceeds {settings.max_upload_size_mb} MB limit")

    source_type = _detect_type(file.filename)
    file_hash = hashlib.sha256(content).hexdigest()

    # Dedup: reject exact duplicate files
    existing = await db.execute(select(Source).where(Source.file_hash == file_hash))
    if existing.scalar_one_or_none():
        raise HTTPException(409, "Identical file already ingested (duplicate hash)")

    # Save to file store
    store_path = Path(settings.file_store_path) / current_user.team or "global"
    store_path.mkdir(parents=True, exist_ok=True)
    dest = store_path / f"{uuid.uuid4()}_{file.filename}"
    dest.write_bytes(content)

    # Create source record
    source = Source(
        title=title,
        author=author,
        source_date=source_date,
        client=client,
        category=category,
        source_type=source_type,
        file_hash=file_hash,
        file_path=str(dest.relative_to(settings.file_store_path)),
        team=current_user.team,
        uploaded_by=current_user.id,
        ingest_status="pending",
    )
    db.add(source)
    await db.flush()

    # Create ingest job record
    job = IngestJob(source_id=source.id, status="pending")
    db.add(job)
    await db.flush()

    # Dispatch Celery task
    from workers.ingest_worker.celery_app import app as celery_app
    task = celery_app.send_task(
        "ingest_worker.tasks.ingest_document",
        kwargs={
            "source_id": str(source.id),
            "job_id": str(job.id),
            "file_path": str(dest),
            "source_type": source_type.value,
        },
        queue="ingest",
    )
    job.celery_task_id = task.id

    await log_action(
        db, AuditAction.upload,
        user=current_user,
        resource_type="source",
        resource_id=source.id,
        metadata={
            "source_type": source_type.value,
            "file_hash_prefix": file_hash[:16],
            "title": title,
        },
    )
    await db.commit()
    await db.refresh(job)
    return job


@router.get("/jobs/{job_id}", response_model=IngestJobOut)
async def get_ingest_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(IngestJob).join(Source).where(IngestJob.id == job_id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.get("/sources", response_model=list[SourceOut])
async def list_sources(
    client: Optional[str] = None,
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Source)
    # Team isolation
    from api.models.db_models import UserRole
    if current_user.role != UserRole.admin and current_user.team:
        q = q.where(Source.team == current_user.team)
    if client:
        q = q.where(Source.client == client)
    if category:
        q = q.where(Source.category == category)
    result = await db.execute(q.order_by(Source.created_at.desc()))
    return result.scalars().all()


@router.delete("/sources/{source_id}", status_code=204)
async def delete_source(
    source_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(CAN_INGEST),
):
    result = await db.execute(select(Source).where(Source.id == source_id))
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(404, "Source not found")

    require_team_access(source.team, current_user)

    # Remove file
    if source.file_path:
        full_path = Path(settings.file_store_path) / source.file_path
        if full_path.exists():
            full_path.unlink()

    await log_action(
        db, AuditAction.delete_source,
        user=current_user,
        resource_type="source",
        resource_id=source.id,
        metadata={"file_hash_prefix": source.file_hash[:16]},
    )
    await db.delete(source)
    await db.commit()
