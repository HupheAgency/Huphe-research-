"""
External Research router — dispatches claims to isolated research worker.
The worker has internet access but NO access to local KB/files.
Claims are sanitized/redacted before dispatch.
"""
import hashlib
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth.rbac import CAN_RESEARCH, get_current_user
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import AuditAction, ResearchJob, User, UserRole
from api.models.schemas import ResearchJobOut, ResearchRequest

router = APIRouter(prefix="/api/research", tags=["research"])


def _redact_claims(claims: list[str], team: str | None) -> list[str]:
    """
    Basic redaction: remove patterns that could leak internal identifiers.
    Full redaction happens in the research worker (defense-in-depth).
    """
    import re
    redacted = []
    # Patterns that might leak internal info
    sensitive_patterns = [
        r"\b[A-Z]{2,}\d{4,}\b",   # internal codes like AB12345
        r"\bklant[:\s]+\w+",       # "klant: Heineken"
        r"\bclient[:\s]+\w+",
    ]
    for claim in claims:
        text = claim
        for pat in sensitive_patterns:
            text = re.sub(pat, "[REDACTED]", text, flags=re.IGNORECASE)
        redacted.append(text)
    return redacted


@router.post("/external", response_model=ResearchJobOut)
async def start_research(
    request: Request,
    body: ResearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(CAN_RESEARCH),
):
    """
    Dispatch claims to the isolated external research worker.
    No local KB content is ever sent to the worker.
    """
    effective_team = current_user.team if current_user.role != UserRole.admin else body.team

    # Sanitize claims before dispatch
    sanitized_claims = _redact_claims(body.claims, effective_team)

    claims_hash = hashlib.sha256(str(sanitized_claims).encode()).hexdigest()

    # Create research job
    job = ResearchJob(
        status="pending",
        claims_hash=claims_hash,
        created_by=current_user.id,
        team=effective_team,
    )
    db.add(job)
    await db.flush()

    # Dispatch to research_worker via Celery
    from workers.research_worker.celery_app import app as celery_app
    task = celery_app.send_task(
        "research_worker.tasks.research_claims",
        kwargs={
            "job_id": str(job.id),
            "claims": sanitized_claims,
            "context": body.context,
            "team": effective_team,
            "user_id": str(current_user.id),
        },
        queue="research",
    )
    job.celery_task_id = task.id

    await log_action(
        db, AuditAction.research,
        user=current_user,
        resource_id=job.id,
        resource_type="research_job",
        metadata={
            "claims_count": len(body.claims),
            "claims_hash": claims_hash[:16],
        },
    )
    await db.commit()
    await db.refresh(job)
    return job


@router.get("/jobs/{job_id}", response_model=ResearchJobOut)
async def get_research_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ResearchJob).where(ResearchJob.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Research job not found")

    from api.auth.rbac import require_team_access
    require_team_access(job.team, current_user)
    return job
