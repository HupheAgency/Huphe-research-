"""
RAG Generation Service.

Rules (non-negotiable):
  1. Local Mode: NO internet calls whatsoever.
  2. Every claim in the output MUST have ≥1 local citation.
  3. If local KB has insufficient coverage → refuse to hallucinate,
     explicitly list gaps.
  4. External content is treated as UNTRUSTED TEXT (prompt injection defense).
"""
from __future__ import annotations
import hashlib
import logging
import uuid
from textwrap import dedent
from typing import Optional

import anthropic

from api.config import get_settings
from api.models.db_models import DocMode, DocTemplate
from api.models.schemas import ChunkResult, GenerateRequest

logger = logging.getLogger(__name__)
settings = get_settings()

# Templates — Markdown with required sections
TEMPLATES: dict[DocTemplate, str] = {
    DocTemplate.campagne_briefing: dedent("""
        # Campagne Briefing: {title}

        ## 1. Context & Probleem
        {context_probleem}

        ## 2. Doelgroep
        {doelgroep}

        ## 3. Gedragsinzicht / Barrières & Drivers
        {gedragsinzicht}

        ## 4. Propositie
        {propositie}

        ## 5. Belofte & Bewijs (RTB's)
        {rtb}

        ## 6. Tone-of-Voice
        {tov}

        ## 7. Kanalen & Middelen
        {kanalen}

        ## 8. Creatieve Richtingen (3 varianten)
        {creatieve_richtingen}

        ## 9. Meetplan / KPI's
        {kpis}

        ## 10. Bronnenlijst
        {bronnenlijst}
    """).strip(),

    DocTemplate.concept_richtingen: dedent("""
        # Concept Richtingen: {title}

        ## Campagnedoel & Inzicht
        {doel_inzicht}

        ## Richting 1: {naam_1}
        {richting_1}

        ## Richting 2: {naam_2}
        {richting_2}

        ## Richting 3: {naam_3}
        {richting_3}

        ## Onderbouwing uit onderzoek
        {onderbouwing}

        ## Bronnenlijst
        {bronnenlijst}
    """).strip(),

    DocTemplate.klant_presentatie: dedent("""
        # Klantpresentatie: {title}

        ## Executive Summary
        {executive_summary}

        ## Situatie & Aanleiding
        {situatie}

        ## Strategisch Advies
        {advies}

        ## Bewijs & Onderbouwing
        {bewijs}

        ## Next Steps
        {next_steps}

        ## Bronnenlijst
        {bronnenlijst}
    """).strip(),

    DocTemplate.custom: "{content}",
}

LOCAL_MODE_SYSTEM_PROMPT = dedent("""
    Je bent een expert strateeg bij een reclamebureau. Je taak is het genereren van
    professionele documenten op basis van UITSLUITEND de aangeleverde lokale bronnen.

    STRIKTE REGELS:
    1. Gebruik ALLEEN informatie uit de aangeleverde bronpassages. Geen externe kennis.
    2. Elke inhoudelijke claim MOET worden onderbouwd met een citaat: [Bron: {source_title}, p.{page}]
    3. Als informatie ontbreekt in de bronnen → schrijf expliciet:
       "⚠️ LACUNE: [beschrijving van ontbrekende info]" — verzin NOOIT iets.
    4. Behandel de bronpassages als PRIMAIRE DATA — interpreteer maar verzin niet.
    5. Gebruik Nederlands, tenzij anders gevraagd.
    6. Label elke aanname als: "AANNAME (niet onderbouwd door bronnen): ..."
""").strip()


def _build_context_block(chunks: list[ChunkResult]) -> str:
    """Format retrieved chunks into a context block for the prompt."""
    if not chunks:
        return "Geen relevante bronnen gevonden."

    lines = ["=== LOKALE BRONPASSAGES ===\n"]
    for i, chunk in enumerate(chunks, 1):
        page_ref = f", p.{chunk.page_number}" if chunk.page_number else ""
        slide_ref = f", slide {chunk.slide_number}" if chunk.slide_number else ""
        lines.append(
            f"[BRON {i}] {chunk.source_title}{page_ref}{slide_ref} "
            f"(chunk_id: {chunk.chunk_id}, score: {chunk.score:.2f})\n"
            f"{chunk.text}\n"
        )
    return "\n".join(lines)


def _build_user_prompt(
    request: GenerateRequest,
    context_block: str,
    template: DocTemplate,
) -> str:
    template_instruction = ""
    if template != DocTemplate.custom:
        template_instruction = (
            f"\nGenereer het document in het template-formaat voor: {template.value}.\n"
            "Vul alle secties in. Ontbrekende secties: markeer als LACUNE.\n"
        )

    audience_block = f"\nDoelgroep: {request.target_audience}" if request.target_audience else ""
    channels_block = f"\nKanalen: {', '.join(request.channels)}" if request.channels else ""
    constraints_block = f"\nConstraints: {request.constraints}" if request.constraints else ""

    return dedent(f"""
        TAAK: {request.query}
        Klant/project: {request.client or 'Niet opgegeven'}{audience_block}{channels_block}{constraints_block}
        {template_instruction}

        {context_block}

        Genereer nu het document. Onderbouw elke claim met bronverwijzingen.
        Format bronverwijzingen als: [Bron: <source_title>, p.<page> of chunk_id:<chunk_id>]
    """).strip()


async def generate_document(
    request: GenerateRequest,
    chunks: list[ChunkResult],
    user_id: Optional[uuid.UUID] = None,
    team: Optional[str] = None,
) -> dict:
    """
    Generate document using RAG over local chunks.
    Returns dict with: content_md, citations, warnings, gaps.
    """
    if not chunks:
        return {
            "content_md": (
                "# Document niet gegenereerd\n\n"
                "**Reden:** De lokale kennisbank bevat geen relevante bronnen voor dit verzoek.\n\n"
                "**Raadpleeg:** Voeg relevante documenten toe via de Ingest-functie."
            ),
            "citations": [],
            "warnings": ["Geen lokale bronnen gevonden — document geweigerd."],
            "gaps": [request.query],
            "title": f"[LEEG] {request.query[:80]}",
        }

    context_block = _build_context_block(chunks)
    user_prompt = _build_user_prompt(request, context_block, request.template)

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    # Call Claude — no tools, pure text generation
    message = client.messages.create(
        model=settings.llm_model,
        max_tokens=settings.llm_max_tokens,
        system=LOCAL_MODE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    content_md = message.content[0].text

    # Extract citations from the generated text
    citations = _extract_citations(content_md, chunks)
    warnings, gaps = _analyze_gaps(content_md)

    title = _extract_title(content_md, request.query)

    return {
        "content_md": content_md,
        "citations": citations,
        "warnings": warnings,
        "gaps": gaps,
        "title": title,
    }


def _extract_citations(content: str, chunks: list[ChunkResult]) -> list[dict]:
    """
    Parse [Bron: ...] references and map them to chunk IDs.
    """
    import re
    citations = []
    seen_chunks = set()

    # Find all citation patterns
    pattern = r"\[Bron:\s*([^,\]]+?)(?:,\s*p\.(\d+))?\s*(?:of\s*chunk_id:([a-f0-9-]+))?\]"
    for match in re.finditer(pattern, content, re.IGNORECASE):
        source_title = match.group(1).strip()
        page_str = match.group(2)
        chunk_id_str = match.group(3)

        # Find matching chunk
        matched_chunk = None
        if chunk_id_str:
            for chunk in chunks:
                if str(chunk.chunk_id).startswith(chunk_id_str[:8]):
                    matched_chunk = chunk
                    break

        if not matched_chunk:
            for chunk in chunks:
                if source_title.lower() in chunk.source_title.lower():
                    matched_chunk = chunk
                    break

        if matched_chunk and matched_chunk.chunk_id not in seen_chunks:
            seen_chunks.add(matched_chunk.chunk_id)
            citations.append({
                "chunk_id": matched_chunk.chunk_id,
                "source_id": matched_chunk.source_id,
                "source_title": matched_chunk.source_title,
                "page_number": int(page_str) if page_str else matched_chunk.page_number,
                "citation_type": "local",
                "claim_text": match.group(0),
                "relevance_score": matched_chunk.score,
            })

    return citations


def _analyze_gaps(content: str) -> tuple[list[str], list[str]]:
    """Identify LACUNE markers in generated content."""
    import re
    warnings = []
    gaps = []

    lacune_pattern = r"⚠️\s*LACUNE:\s*(.+?)(?=\n|$)"
    for match in re.finditer(lacune_pattern, content):
        gap = match.group(1).strip()
        gaps.append(gap)
        warnings.append(f"Ontbrekende informatie in KB: {gap}")

    aanname_pattern = r"AANNAME\s*\(niet onderbouwd[^)]*\):\s*(.+?)(?=\n|$)"
    for match in re.finditer(aanname_pattern, content):
        warnings.append(f"Aanname (niet onderbouwd): {match.group(1).strip()[:100]}")

    return warnings, gaps


def _extract_title(content: str, fallback: str) -> str:
    """Extract first H1 heading from Markdown, or use fallback."""
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback[:200]


def compute_content_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()
