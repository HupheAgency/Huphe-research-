"""
Knowledge Base Service — vector search + full-text search over local chunks.
Connects to Qdrant for ANN vector search and PostgreSQL for FTS + metadata.
"""
from __future__ import annotations
import logging
import uuid
from typing import Optional

from qdrant_client import QdrantClient, models as qmodels
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from api.config import get_settings
from api.models.db_models import Chunk, Source
from api.models.schemas import ChunkResult
from api.services.embedding_service import embed_query

logger = logging.getLogger(__name__)
settings = get_settings()


def get_qdrant_client() -> QdrantClient:
    return QdrantClient(
        host=settings.qdrant_host,
        port=settings.qdrant_port,
        api_key=settings.qdrant_api_key,
    )


async def vector_search(
    query: str,
    db: AsyncSession,
    top_k: int = 10,
    team: Optional[str] = None,
    client_filter: Optional[str] = None,
    category_filter: Optional[str] = None,
    min_score: float = 0.3,
) -> list[ChunkResult]:
    """
    1. Embed query locally (no external calls).
    2. ANN search in Qdrant with metadata filters.
    3. Fetch chunk + source metadata from PostgreSQL.
    4. Return structured ChunkResult list.
    """
    query_vec = embed_query(query)
    qdrant = get_qdrant_client()

    # Build Qdrant filter
    must_conditions = []
    if team:
        must_conditions.append(
            qmodels.FieldCondition(key="team", match=qmodels.MatchValue(value=team))
        )
    if client_filter:
        must_conditions.append(
            qmodels.FieldCondition(key="client", match=qmodels.MatchValue(value=client_filter))
        )
    if category_filter:
        must_conditions.append(
            qmodels.FieldCondition(key="category", match=qmodels.MatchValue(value=category_filter))
        )

    qdrant_filter = qmodels.Filter(must=must_conditions) if must_conditions else None

    hits = qdrant.search(
        collection_name=settings.qdrant_collection,
        query_vector=query_vec,
        limit=top_k,
        score_threshold=min_score,
        query_filter=qdrant_filter,
        with_payload=True,
    )

    if not hits:
        return []

    # Fetch corresponding chunks + sources from Postgres
    chunk_ids = [uuid.UUID(h.payload["chunk_id"]) for h in hits]
    score_map = {uuid.UUID(h.payload["chunk_id"]): h.score for h in hits}

    stmt = (
        select(Chunk, Source)
        .join(Source, Chunk.source_id == Source.id)
        .where(Chunk.id.in_(chunk_ids))
    )
    rows = (await db.execute(stmt)).all()

    results = []
    for chunk, source in rows:
        results.append(
            ChunkResult(
                chunk_id=chunk.id,
                source_id=source.id,
                source_title=source.title,
                source_type=source.source_type,
                page_number=chunk.page_number,
                slide_number=chunk.slide_number,
                text=chunk.text,
                score=score_map.get(chunk.id, 0.0),
                metadata={
                    "author": source.author,
                    "source_date": str(source.source_date) if source.source_date else None,
                    "client": source.client,
                    "category": source.category,
                    "chunk_index": chunk.chunk_index,
                    **chunk.metadata_,
                },
            )
        )

    # Sort by score descending
    results.sort(key=lambda r: r.score, reverse=True)
    return results


async def store_chunks_in_qdrant(
    chunks: list[dict],
) -> None:
    """
    Upsert chunks into Qdrant collection.
    Each chunk dict must have: chunk_id, embedding, team, client, category.
    """
    qdrant = get_qdrant_client()

    # Ensure collection exists
    try:
        qdrant.get_collection(settings.qdrant_collection)
    except Exception:
        qdrant.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=qmodels.VectorParams(
                size=settings.embedding_dim,
                distance=qmodels.Distance.COSINE,
            ),
        )

    points = [
        qmodels.PointStruct(
            id=c["chunk_id"],
            vector=c["embedding"],
            payload={
                "chunk_id": c["chunk_id"],
                "source_id": c["source_id"],
                "team": c.get("team"),
                "client": c.get("client"),
                "category": c.get("category"),
            },
        )
        for c in chunks
    ]

    qdrant.upsert(collection_name=settings.qdrant_collection, points=points)
    logger.info("Upserted %d chunks into Qdrant", len(points))
