"""
Document parsers for PDF, DOCX, PPTX, TXT, MD, CSV.
Returns list of dicts: {text, page_number, slide_number, metadata}
"""
from __future__ import annotations
import csv
import io
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def parse_pdf(file_path: str) -> list[dict]:
    """Extract text per page from PDF using pdfplumber."""
    import pdfplumber
    pages = []
    with pdfplumber.open(file_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            text = text.strip()
            if text:
                pages.append({
                    "text": text,
                    "page_number": page_num,
                    "slide_number": None,
                    "metadata": {"page_width": page.width, "page_height": page.height},
                })
    logger.info("PDF: extracted %d pages from %s", len(pages), file_path)
    return pages


def parse_docx(file_path: str) -> list[dict]:
    """Extract text per paragraph block from DOCX."""
    from docx import Document
    doc = Document(file_path)
    blocks = []
    current_text = []
    page_num = 1

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            if current_text:
                blocks.append({
                    "text": "\n".join(current_text),
                    "page_number": page_num,
                    "slide_number": None,
                    "metadata": {"style": para.style.name if para.style else ""},
                })
                current_text = []
                page_num += 1
            continue
        current_text.append(text)

    if current_text:
        blocks.append({
            "text": "\n".join(current_text),
            "page_number": page_num,
            "slide_number": None,
            "metadata": {},
        })

    logger.info("DOCX: extracted %d blocks from %s", len(blocks), file_path)
    return blocks


def parse_pptx(file_path: str) -> list[dict]:
    """Extract text per slide from PPTX."""
    from pptx import Presentation
    prs = Presentation(file_path)
    slides = []

    for slide_num, slide in enumerate(prs.slides, 1):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                texts.append(shape.text.strip())
        if texts:
            slides.append({
                "text": "\n".join(texts),
                "page_number": None,
                "slide_number": slide_num,
                "metadata": {"slide_layout": slide.slide_layout.name},
            })

    logger.info("PPTX: extracted %d slides from %s", len(slides), file_path)
    return slides


def parse_txt(file_path: str) -> list[dict]:
    """Extract text from plain text/Markdown files."""
    text = Path(file_path).read_text(encoding="utf-8", errors="replace").strip()
    if not text:
        return []
    return [{"text": text, "page_number": 1, "slide_number": None, "metadata": {}}]


def parse_csv(file_path: str) -> list[dict]:
    """Convert CSV rows to text blocks (every N rows = 1 block)."""
    ROWS_PER_BLOCK = 20
    blocks = []
    with open(file_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    for i in range(0, len(rows), ROWS_PER_BLOCK):
        chunk_rows = rows[i : i + ROWS_PER_BLOCK]
        text_parts = []
        for row in chunk_rows:
            text_parts.append(", ".join(f"{k}: {v}" for k, v in row.items() if v))
        blocks.append({
            "text": "\n".join(text_parts),
            "page_number": (i // ROWS_PER_BLOCK) + 1,
            "slide_number": None,
            "metadata": {"row_start": i, "row_end": i + len(chunk_rows)},
        })

    logger.info("CSV: extracted %d blocks from %s", len(blocks), file_path)
    return blocks


PARSERS = {
    "pdf": parse_pdf,
    "docx": parse_docx,
    "pptx": parse_pptx,
    "txt": parse_txt,
    "md": parse_txt,
    "csv": parse_csv,
}


def parse_document(file_path: str, source_type: str) -> list[dict]:
    parser = PARSERS.get(source_type)
    if not parser:
        raise ValueError(f"No parser for source_type: {source_type}")
    return parser(file_path)
