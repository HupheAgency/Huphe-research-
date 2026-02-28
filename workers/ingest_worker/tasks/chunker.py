"""
Text chunking with configurable size and overlap.
Chunks are semantically split on sentence boundaries where possible.
"""
from __future__ import annotations
import hashlib
import os
import re
import logging
from typing import Generator

logger = logging.getLogger(__name__)

CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", 512))
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", 64))


def _split_sentences(text: str) -> list[str]:
    """Basic sentence splitter (punctuation-aware)."""
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s.strip() for s in sentences if s.strip()]


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Split text into overlapping chunks of approximately chunk_size tokens.
    Uses word tokenization as proxy for token count.
    """
    if not text.strip():
        return []

    words = text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk_words = words[start:end]
        chunk_text = " ".join(chunk_words)
        chunks.append(chunk_text)
        if end >= len(words):
            break
        start += chunk_size - chunk_overlap

    return chunks


def build_chunks(
    pages: list[dict],
    source_id: str,
    team: str | None = None,
    client: str | None = None,
    category: str | None = None,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[dict]:
    """
    Process page/slide blocks into chunks with full metadata.
    Returns list of chunk dicts ready for DB + Qdrant insertion.
    """
    all_chunks = []
    chunk_index = 0

    for page in pages:
        text = page["text"]
        sub_chunks = chunk_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        for sub_text in sub_chunks:
            if not sub_text.strip():
                continue
            text_hash = hashlib.sha256(sub_text.encode()).hexdigest()
            all_chunks.append({
                "source_id": source_id,
                "chunk_index": chunk_index,
                "page_number": page.get("page_number"),
                "slide_number": page.get("slide_number"),
                "text": sub_text,
                "text_hash": text_hash,
                "token_count": len(sub_text.split()),
                "metadata": page.get("metadata", {}),
                "team": team,
                "client": client,
                "category": category,
            })
            chunk_index += 1

    logger.info("Chunked into %d chunks (source_id=%s)", len(all_chunks), source_id)
    return all_chunks
