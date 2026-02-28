"""
Document generation router (Local Mode RAG).
"""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth.rbac import CAN_GENERATE, get_current_user
from api.database import get_db
from api.middleware.audit_log import log_action
from api.models.db_models import (
    AuditAction, Citation, GeneratedDocument, DocMode, User, UserRole,
)
from api.models.schemas import (
    CitationOut, GenerateRequest, GenerateResponse, GeneratedDocumentOut,
)
from api.services.kb_service import vector_search
from api.services.rag_service import compute_content_hash, generate_document

router = APIRouter(prefix="/api/generate", tags=["generate"])


@router.post("/local", response_model=GenerateResponse)
async def generate_local(
    request: Request,
    body: GenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(CAN_GENERATE),
):
    """
    Generate a document using ONLY local knowledge base.
    No internet access. Every claim backed by local citations.
    """
    # Team scoping
    effective_team = None
    if current_user.role != UserRole.admin and current_user.team:
        effective_team = current_user.team

    # Retrieve relevant chunks
    chunks = await vector_search(
        query=body.query,
        db=db,
        top_k=body.top_k_sources,
        team=effective_team,
        client_filter=body.client,
        min_score=0.25,
    )

    # Generate
    result = await generate_document(
        request=body,
        chunks=chunks,
        user_id=current_user.id,
        team=effective_team,
    )

    content_hash = compute_content_hash(result["content_md"])

    # Persist document
    doc = GeneratedDocument(
        title=result["title"],
        query=body.query,
        mode=DocMode.local,
        template=body.template,
        content_md=result["content_md"],
        content_hash=content_hash,
        created_by=current_user.id,
        team=effective_team,
        client=body.client,
        metadata_={"warnings": result["warnings"], "gaps": result["gaps"]},
    )
    db.add(doc)
    await db.flush()

    # Persist citations
    citation_outs = []
    for c in result["citations"]:
        citation = Citation(
            document_id=doc.id,
            chunk_id=c["chunk_id"],
            citation_type="local",
            claim_text=c.get("claim_text"),
            relevance_score=c.get("relevance_score"),
        )
        db.add(citation)
        citation_outs.append(CitationOut(
            id=uuid.uuid4(),  # placeholder
            citation_type="local",
            claim_text=c.get("claim_text"),
            relevance_score=c.get("relevance_score"),
            chunk_id=c["chunk_id"],
            source_title=c.get("source_title"),
            page_number=c.get("page_number"),
        ))

    await log_action(
        db, AuditAction.generate,
        user=current_user,
        resource_type="document",
        resource_id=doc.id,
        query=body.query,
        metadata={
            "mode": "local",
            "template": body.template.value,
            "citations_count": len(citation_outs),
            "gaps_count": len(result["gaps"]),
        },
    )
    await db.commit()
    await db.refresh(doc)

    doc_out = GeneratedDocumentOut(
        id=doc.id,
        title=doc.title,
        query=doc.query,
        mode=doc.mode,
        template=doc.template,
        content_md=doc.content_md,
        created_by=doc.created_by,
        team=doc.team,
        client=doc.client,
        citations=citation_outs,
        created_at=doc.created_at,
    )

    return GenerateResponse(
        document=doc_out,
        warnings=result["warnings"],
        gaps=result["gaps"],
    )


@router.get("/documents/{document_id}", response_model=GeneratedDocumentOut)
async def get_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from api.auth.rbac import require_team_access
    result = await db.execute(
        select(GeneratedDocument).where(GeneratedDocument.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")

    require_team_access(doc.team, current_user)

    await log_action(
        db, AuditAction.view_document,
        user=current_user,
        resource_type="document",
        resource_id=doc.id,
    )
    await db.commit()

    # Load citations
    cit_result = await db.execute(
        select(Citation).where(Citation.document_id == document_id)
    )
    citations_db = cit_result.scalars().all()
    citation_outs = [
        CitationOut(
            id=c.id,
            citation_type=c.citation_type,
            claim_text=c.claim_text,
            relevance_score=c.relevance_score,
            chunk_id=c.chunk_id,
            web_evidence_id=c.web_evidence_id,
        )
        for c in citations_db
    ]

    return GeneratedDocumentOut(
        id=doc.id,
        title=doc.title,
        query=doc.query,
        mode=doc.mode,
        template=doc.template,
        content_md=doc.content_md,
        created_by=doc.created_by,
        team=doc.team,
        client=doc.client,
        citations=citation_outs,
        created_at=doc.created_at,
    )
