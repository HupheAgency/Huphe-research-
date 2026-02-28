"""
Integration tests for document parsing.
"""
import io
import tempfile
import os
import pytest

from workers.ingest_worker.tasks.parsers import parse_txt, parse_csv
from workers.ingest_worker.tasks.chunker import chunk_text, build_chunks


def test_parse_txt_file():
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write("This is a test document.\nIt has multiple lines.\nEach line has content.")
        tmp_path = f.name
    try:
        pages = parse_txt(tmp_path)
        assert len(pages) == 1
        assert "test document" in pages[0]["text"]
        assert pages[0]["page_number"] == 1
    finally:
        os.unlink(tmp_path)


def test_parse_csv_file():
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
        f.write("name,value,category\n")
        for i in range(30):
            f.write(f"item_{i},{i*10},cat_{i%3}\n")
        tmp_path = f.name
    try:
        pages = parse_csv(tmp_path)
        assert len(pages) >= 1
        assert "item_0" in pages[0]["text"]
    finally:
        os.unlink(tmp_path)


def test_build_chunks_pipeline():
    """Full pipeline: pages → chunks with metadata."""
    pages = [
        {
            "text": " ".join([f"word{i}" for i in range(300)]),
            "page_number": 1,
            "slide_number": None,
            "metadata": {"style": "Normal"},
        }
    ]
    chunks = build_chunks(
        pages, source_id="test-source-id",
        team="agency", client="acme", category="research"
    )
    assert len(chunks) > 0
    assert all(c["source_id"] == "test-source-id" for c in chunks)
    assert all(len(c["text"]) > 0 for c in chunks)
    assert all(c["text_hash"] for c in chunks)
    # Verify no duplicate chunk indices
    indices = [c["chunk_index"] for c in chunks]
    assert len(indices) == len(set(indices))


def test_large_document_chunking():
    """Documents with 1000+ words should produce multiple non-empty chunks."""
    pages = [{
        "text": " ".join([f"word{i}" for i in range(1000)]),
        "page_number": i + 1, "slide_number": None, "metadata": {}
    } for i in range(5)]

    chunks = build_chunks(pages, source_id="large-doc", chunk_size=100, chunk_overlap=20)
    # Should produce at least 45 chunks (5 pages × 1000 words / 100 chunk_size ≈ 50)
    assert len(chunks) >= 45
