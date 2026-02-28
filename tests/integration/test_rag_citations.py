"""
Integration tests for RAG citation extraction.
"""
import pytest
from api.services.rag_service import _extract_citations, _analyze_gaps, _extract_title
from api.models.schemas import ChunkResult
from api.models.db_models import SourceType
import uuid


def make_chunk(title: str, chunk_id: uuid.UUID = None, page: int = 1) -> ChunkResult:
    return ChunkResult(
        chunk_id=chunk_id or uuid.uuid4(),
        source_id=uuid.uuid4(),
        source_title=title,
        source_type=SourceType.pdf,
        page_number=page,
        slide_number=None,
        text=f"Content from {title}",
        score=0.85,
        metadata={},
    )


def test_extract_citation_by_source_title():
    chunk_id = uuid.uuid4()
    chunk = make_chunk("Nielsen Gen Z Rapport 2024", chunk_id, page=12)
    content = "Gen Z prefereert video content [Bron: Nielsen Gen Z Rapport 2024, p.12]"
    citations = _extract_citations(content, [chunk])
    assert len(citations) == 1
    assert citations[0]["source_title"] == "Nielsen Gen Z Rapport 2024"
    assert citations[0]["page_number"] == 12


def test_extract_multiple_citations():
    chunks = [
        make_chunk("Rapport A", page=3),
        make_chunk("Rapport B", page=7),
    ]
    content = (
        "Claim 1 [Bron: Rapport A, p.3]. "
        "Claim 2 [Bron: Rapport B, p.7]."
    )
    citations = _extract_citations(content, chunks)
    assert len(citations) == 2


def test_no_citations_returns_empty():
    chunk = make_chunk("Some Report")
    content = "This text has no citation markers."
    citations = _extract_citations(content, [chunk])
    assert citations == []


def test_analyze_gaps_finds_lacune():
    content = "Propositie is goed onderbouwd.\n⚠️ LACUNE: Geen data over doelgroep 55+\nKPI's ontbreken"
    warnings, gaps = _analyze_gaps(content)
    assert len(gaps) == 1
    assert "55+" in gaps[0]
    assert len(warnings) >= 1


def test_analyze_gaps_finds_aanname():
    content = "AANNAME (niet onderbouwd door bronnen): Doelgroep is gevoelig voor humor"
    warnings, gaps = _analyze_gaps(content)
    assert any("Aanname" in w for w in warnings)


def test_extract_title_from_h1():
    content = "# Campagne Briefing: Heineken Zomer 2025\n\nContent..."
    title = _extract_title(content, "fallback")
    assert title == "Campagne Briefing: Heineken Zomer 2025"


def test_extract_title_fallback():
    content = "No heading here, just content."
    title = _extract_title(content, "My Fallback Title")
    assert title == "My Fallback Title"
