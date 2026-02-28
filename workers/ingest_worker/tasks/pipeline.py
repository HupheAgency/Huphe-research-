"""
Main ingest pipeline Celery task.
Orchestrates: parse → chunk → embed → store (DB + Qdrant).
Runs in local_net — NO internet access.
"""
from __future__ import annotations
import logging
import uuid
from datetime import datetime, timezone

from celery import shared_task
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from workers.ingest_worker.tasks.parsers import parse_document
from workers.ingest_worker.tasks.chunker import build_chunks

logger = logging.getLogger(__name__)


def _get_db_session() -> Session:
    import os
    # Use synchronous engine for Celery tasks
    db_url = os.environ["DATABASE_URL"].replace("+asyncpg", "+psycopg2")
    engine = create_engine(db_url, pool_pre_ping=True)
    return Session(engine)


@shared_task(
    name="ingest_worker.tasks.ingest_document",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    acks_late=True,
)
def ingest_document(
    self,
    source_id: str,
    job_id: str,
    file_path: str,
    source_type: str,
) -> dict:
    """
    Full ingest pipeline:
      1. Parse document → pages/slides
      2. Chunk text
      3. Embed chunks (local model)
      4. Store chunks in Postgres
      5. Upsert vectors in Qdrant
      6. Update source status
    """
    from api.models.db_models import Source, Chunk, IngestJob
    import os

    logger.info("Starting ingest: source_id=%s type=%s", source_id, source_type)

    db = _get_db_session()
    try:
        # Update job status
        job = db.get(IngestJob, uuid.UUID(job_id))
        if job:
            job.status = "processing"
            db.commit()

        # Step 1: Parse
        pages = parse_document(file_path, source_type)
        logger.info("Parsed %d pages/slides", len(pages))

        # Get source metadata for chunk metadata
        source = db.get(Source, uuid.UUID(source_id))
        if not source:
            raise ValueError(f"Source {source_id} not found")

        source.page_count = len(pages)
        source.ingest_status = "processing"
        db.commit()

        # Step 2: Chunk
        raw_chunks = build_chunks(
            pages=pages,
            source_id=source_id,
            team=source.team,
            client=source.client,
            category=source.category,
        )

        # Step 3: Embed (batch)
        from sentence_transformers import SentenceTransformer
        embedding_model = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-m3")
        model = SentenceTransformer(embedding_model)
        texts = [c["text"] for c in raw_chunks]
        embeddings = model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False)

        # Step 4: Store in Postgres
        db_chunks = []
        for i, (chunk_data, embedding) in enumerate(zip(raw_chunks, embeddings)):
            chunk = Chunk(
                id=uuid.uuid4(),
                source_id=uuid.UUID(source_id),
                chunk_index=chunk_data["chunk_index"],
                page_number=chunk_data.get("page_number"),
                slide_number=chunk_data.get("slide_number"),
                text=chunk_data["text"],
                text_hash=chunk_data["text_hash"],
                token_count=chunk_data.get("token_count"),
                metadata_=chunk_data.get("metadata", {}),
            )
            db.add(chunk)
            db_chunks.append((chunk, embedding.tolist()))

            # Progress update every 50 chunks
            if job and i % 50 == 0:
                job.progress = int((i / len(raw_chunks)) * 80)
                db.commit()

        db.commit()

        # Step 5: Upsert to Qdrant
        qdrant_chunks = [
            {
                "chunk_id": str(chunk.id),
                "source_id": source_id,
                "embedding": emb,
                "team": source.team,
                "client": source.client,
                "category": source.category,
            }
            for chunk, emb in db_chunks
        ]
        _upsert_qdrant(qdrant_chunks)

        # Step 6: Mark complete
        source.ingest_status = "done"
        if job:
            job.status = "done"
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc)
        db.commit()

        logger.info(
            "Ingest complete: source_id=%s chunks=%d", source_id, len(db_chunks)
        )
        return {"status": "done", "source_id": source_id, "chunks": len(db_chunks)}

    except Exception as exc:
        logger.exception("Ingest failed: source_id=%s error=%r", source_id, exc)
        db.rollback()
        try:
            source = db.get(Source, uuid.UUID(source_id))
            if source:
                source.ingest_status = "failed"
                source.ingest_error = str(exc)[:500]
            job = db.get(IngestJob, uuid.UUID(job_id))
            if job:
                job.status = "failed"
                job.error_message = str(exc)[:500]
            db.commit()
        except Exception:
            pass
        raise self.retry(exc=exc)
    finally:
        db.close()


def _upsert_qdrant(chunks: list[dict]) -> None:
    import os
    from qdrant_client import QdrantClient, models as qmodels

    client = QdrantClient(
        host=os.environ.get("QDRANT_HOST", "qdrant"),
        port=int(os.environ.get("QDRANT_PORT", 6333)),
        api_key=os.environ.get("QDRANT_API_KEY"),
    )
    collection = os.environ.get("QDRANT_COLLECTION", "knowledge_base")
    dim = int(os.environ.get("EMBEDDING_DIM", 1024))

    try:
        client.get_collection(collection)
    except Exception:
        client.create_collection(
            collection_name=collection,
            vectors_config=qmodels.VectorParams(size=dim, distance=qmodels.Distance.COSINE),
        )

    points = [
        qmodels.PointStruct(
            id=c["chunk_id"],
            vector=c["embedding"],
            payload={k: v for k, v in c.items() if k != "embedding"},
        )
        for c in chunks
    ]
    # Batch upsert in groups of 100
    for i in range(0, len(points), 100):
        client.upsert(collection_name=collection, points=points[i:i+100])
