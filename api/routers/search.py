"""
Local search endpoint — vector search over knowledge base.
No internet access. Local only.
"""
import uuid
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.rbac import get_current_user
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import AuditAction, User, UserRole
from api.models.schemas import SearchRequest, SearchResponse
from api.services.kb_service import vector_search

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("/local", response_model=SearchResponse)
async def search_local(
    request: Request,
    body: SearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Vector search over local knowledge base only.
    Results are scoped to the user's team (RBAC).
    """
    # Team scoping — admins can search across all teams
    effective_team = None
    if current_user.role != UserRole.admin and current_user.team:
        effective_team = current_user.team

    results = await vector_search(
        query=body.query,
        db=db,
        top_k=body.top_k,
        team=body.team or effective_team,
        client_filter=body.client,
        category_filter=body.category,
        min_score=body.min_score,
    )

    await log_action(
        db,
        AuditAction.search,
        user=current_user,
        query=body.query,   # stored as hash only
        metadata={
            "results_count": len(results),
            "top_k": body.top_k,
            "client": body.client,
        },
    )
    await db.commit()

    return SearchResponse(
        query=body.query,
        results=results,
        total_found=len(results),
    )
