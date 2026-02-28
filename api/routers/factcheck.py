"""
Fact-check router — per-claim verdict with evidence and confidence.
Dispatches to research worker (external mode) or uses local KB evidence.
"""
import hashlib
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.rbac import CAN_FACTCHECK, get_current_user
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import AuditAction, FactCheckResult, User, UserRole, VerdictStatus
from api.models.schemas import (
    ClaimVerdict, EvidenceOut, FactCheckRequest, FactCheckResponse,
)

router = APIRouter(prefix="/api/factcheck", tags=["factcheck"])


@router.post("/", response_model=FactCheckResponse)
async def factcheck_claims(
    request: Request,
    body: FactCheckRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(CAN_FACTCHECK),
):
    """
    Fact-check a list of claims.
    Dispatches to the isolated research worker which returns verdicts.
    """
    effective_team = current_user.team if current_user.role != UserRole.admin else None

    # Sanitize claims before dispatching
    from api.routers.research import _redact_claims
    sanitized = _redact_claims(body.claims, effective_team)

    # Dispatch fact-check job to research worker
    from workers.research_worker.celery_app import app as celery_app
    task = celery_app.send_task(
        "research_worker.tasks.factcheck_claims",
        kwargs={
            "claims": sanitized,
            "team": effective_team,
            "user_id": str(current_user.id),
        },
        queue="research",
    )

    # Wait for result (sync for now; can be made async with polling)
    raw_result = task.get(timeout=120)

    verdicts = []
    for v in raw_result.get("verdicts", []):
        # Persist
        claim_hash = hashlib.sha256(v["claim"].encode()).hexdigest()
        fc = FactCheckResult(
            document_id=body.document_id,
            claim_text=v["claim"],
            claim_hash=claim_hash,
            status=VerdictStatus(v["status"]),
            confidence=v["confidence"],
            rationale=v.get("rationale", ""),
            evidence_ids=v.get("evidence_ids", []),
            created_by=current_user.id,
        )
        db.add(fc)

        verdicts.append(ClaimVerdict(
            claim=v["claim"],
            status=VerdictStatus(v["status"]),
            confidence=v["confidence"],
            rationale=v.get("rationale", ""),
            evidence=[
                EvidenceOut(
                    url=e["url"],
                    title=e.get("title"),
                    domain=e.get("domain"),
                    retrieved_at=datetime.fromisoformat(e["retrieved_at"]),
                    snippet=e["snippet"],
                )
                for e in v.get("evidence", [])
            ],
        ))

    await log_action(
        db, AuditAction.factcheck,
        user=current_user,
        resource_type="factcheck",
        metadata={
            "claims_count": len(body.claims),
            "verdicts_count": len(verdicts),
        },
    )
    await db.commit()

    return FactCheckResponse(
        verdicts=verdicts,
        document_id=body.document_id,
        created_at=datetime.utcnow(),
    )
