"""
Unit tests for text chunking logic.
"""
import pytest
from workers.ingest_worker.tasks.chunker import chunk_text, build_chunks


def test_chunk_basic():
    text = "word " * 600  # 600 words
    chunks = chunk_text(text, chunk_size=100, chunk_overlap=20)
    assert len(chunks) > 1
    # All chunks should be <= chunk_size words
    for chunk in chunks:
        assert len(chunk.split()) <= 100


def test_chunk_overlap():
    words = [f"w{i}" for i in range(200)]
    text = " ".join(words)
    chunks = chunk_text(text, chunk_size=50, chunk_overlap=10)
    # Verify overlap: last words of chunk N should appear in chunk N+1
    if len(chunks) > 1:
        end_words = set(chunks[0].split()[-10:])
        start_words = set(chunks[1].split()[:10])
        assert len(end_words & start_words) > 0


def test_empty_text_returns_empty():
    assert chunk_text("", chunk_size=100, chunk_overlap=20) == []
    assert chunk_text("   ", chunk_size=100, chunk_overlap=20) == []


def test_short_text_is_single_chunk():
    text = "Hello world, this is a short text."
    chunks = chunk_text(text, chunk_size=100, chunk_overlap=20)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_build_chunks_assigns_metadata():
    pages = [
        {"text": "word " * 100, "page_number": 1, "slide_number": None, "metadata": {}},
        {"text": "word " * 100, "page_number": 2, "slide_number": None, "metadata": {}},
    ]
    chunks = build_chunks(pages, source_id="test-id", team="team_a", client="acme")
    assert all(c["source_id"] == "test-id" for c in chunks)
    assert all(c["team"] == "team_a" for c in chunks)
    assert all(c["client"] == "acme" for c in chunks)
    assert all(c["text_hash"] for c in chunks)
    # chunk_index should be sequential
    indices = [c["chunk_index"] for c in chunks]
    assert indices == list(range(len(chunks)))
