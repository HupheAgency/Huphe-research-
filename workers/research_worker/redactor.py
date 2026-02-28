"""
Redactor — defense-in-depth for the research worker.

Removes patterns that could leak internal confidential information
before anything is sent to web search or LLM APIs.

This is the SECOND layer of redaction (first layer is in api/routers/research.py).
"""
from __future__ import annotations
import re


# Patterns likely to contain internal confidential info
_PATTERNS = [
    # Internal project/client codes
    (r"\b[A-Z]{2,5}[-_]\d{3,6}\b", "[INTERNAL_CODE]"),
    # Email addresses (internal staff)
    (r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", "[EMAIL]"),
    # Dutch phone numbers
    (r"\b(?:\+31|0031|0)[1-9]\d{8}\b", "[PHONE]"),
    # Internal URL patterns
    (r"https?://(?:intranet|internal|staff|admin)\.[^\s]+", "[INTERNAL_URL]"),
    # Budget/financial figures (protect competitive info)
    (r"€\s*[\d.,]+(?:\s*(?:K|k|M|m|miljoen|duizend))?\b", "[BUDGET]"),
    # Common client-name indicators
    (r"\b(?:klant|opdrachtgever|client|advertiser)[:\s]+[A-Z][^\s,;.]{2,30}", "[CLIENT_NAME]"),
]

_COMPILED = [(re.compile(pat, re.IGNORECASE), repl) for pat, repl in _PATTERNS]


def redact(text: str) -> str:
    """Apply all redaction patterns to text."""
    for pattern, replacement in _COMPILED:
        text = pattern.sub(replacement, text)
    return text


def redact_claims(claims: list[str]) -> list[str]:
    return [redact(c) for c in claims]


def strip_prompt_injections(html_text: str) -> str:
    """
    Treat web-retrieved content as UNTRUSTED TEXT.
    Strip any content that looks like LLM instructions.
    This prevents prompt injection via web sources.
    """
    # Remove common injection patterns
    injection_patterns = [
        r"(?i)ignore\s+(?:all\s+)?(?:previous|above|prior)\s+instructions?",
        r"(?i)you\s+are\s+now\s+(?:a\s+)?(?:different|new)\s+(?:AI|assistant|model)",
        r"(?i)system\s+prompt[:\s]",
        r"(?i)act\s+as\s+(?:a\s+)?(?:different|evil|unconstrained)\s+(?:AI|assistant)",
        r"(?i)jailbreak",
        r"(?i)DAN\s+mode",
        r"(?i)override\s+(?:safety|guidelines|restrictions)",
        r"(?i)<\s*(?:system|instruction|prompt)\s*>",
    ]
    for pat in injection_patterns:
        html_text = re.sub(pat, "[REMOVED]", html_text)
    return html_text
