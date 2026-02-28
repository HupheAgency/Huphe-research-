"""
Embedding service using local sentence-transformers model.
No external API calls — fully self-hosted.
"""
from __future__ import annotations
import logging
from functools import lru_cache
from typing import Union

import numpy as np

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_model():
    """Lazy-load the embedding model (cached singleton)."""
    from sentence_transformers import SentenceTransformer
    from api.config import get_settings
    settings = get_settings()
    logger.info("Loading embedding model: %s", settings.embedding_model)
    return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed a list of texts using local sentence-transformer.
    Returns list of float vectors.
    """
    if not texts:
        return []
    model = _get_model()
    embeddings: np.ndarray = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return embeddings.tolist()


def embed_query(query: str) -> list[float]:
    """Embed a single query string."""
    return embed_texts([query])[0]
