"""Extract evidence items from full text (preferred) or the abstract.

Every item must carry a verbatim QUOTE from the text it was extracted from.
We check the quote against the stored text; items whose quote cannot be found
are kept but marked verified=False and are excluded from synthesis by default.
This is our main defence against invented content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from ..screening.parsing import ResponseParseError, parse_model_output, strict_json_schema

PROMPT_VERSION = "evidence-v1"
CATEGORIES = ("objective", "method", "dataset", "metric", "result", "limitation", "future_work")
MAX_CHARS_PER_REQUEST = 12_000
MIN_QUOTE_CHARS = 15

SYSTEM_PROMPT = """You extract research evidence from ONE scientific paper for a literature review.
Rules:
- Use only the text provided. Never add facts from memory.
- Every item needs "quote": an EXACT, contiguous copy (15-300 characters) of the supporting text.
- "page" is the page number shown as [Page N] before the quoted text, or null for an abstract.
- "statement" is a short, neutral paraphrase of what the quote says.
- If the text says nothing for a category, return no item for it.
- Reply with a single JSON object and nothing else."""


class ExtractedItem(BaseModel):
    category: Literal["objective", "method", "dataset", "metric", "result", "limitation", "future_work"]
    statement: str = Field(min_length=5, max_length=600)
    quote: str = Field(min_length=1, max_length=600)
    page: int | None


class ExtractionOutput(BaseModel):
    items: list[ExtractedItem]


EXTRACTION_SCHEMA = strict_json_schema(ExtractionOutput)


@dataclass
class EvidenceItem:
    category: str
    statement: str
    quote: str
    page: int | None
    basis: str          # "full_text" or "abstract"
    verified: bool


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def chunk_pages(pages: list[dict], max_chars: int = MAX_CHARS_PER_REQUEST) -> list[list[dict]]:
    """Group consecutive pages so each request stays below max_chars (long pages are split)."""
    chunks, current, size = [], [], 0
    for page in pages:
        text = page["text"]
        pieces = [text[i:i + max_chars] for i in range(0, len(text), max_chars)] or [""]
        for piece in pieces:
            if current and size + len(piece) > max_chars:
                chunks.append(current)
                current, size = [], 0
            current.append({"page_number": page["page_number"], "text": piece})
            size += len(piece)
    if current:
        chunks.append(current)
    return chunks


def verify_quote(quote: str, claimed_page: int | None, pages: list[dict]) -> tuple[bool, int | None]:
    """Return (found, page). If the quote is on a different page than claimed, the page is corrected."""
    needle = _normalise(quote)
    if len(needle) < MIN_QUOTE_CHARS:
        return False, claimed_page
    ordered = sorted(pages, key=lambda p: p["page_number"] != claimed_page)
    for page in ordered:
        if needle in _normalise(page["text"]):
            return True, page["page_number"]
    return False, claimed_page


def _prompt(title: str, segments: list[dict], basis: str) -> str:
    if basis == "abstract":
        body = f"Abstract:\n{segments[0]['text']}"
    else:
        body = "\n\n".join(f"[Page {s['page_number']}]\n{s['text']}" for s in segments)
    categories = ", ".join(CATEGORIES)
    return (f"Paper title: {title}\nCategories: {categories}\n\n{body}\n\n"
            'Return JSON: {"items": [{"category": ..., "statement": ..., "quote": ..., "page": ...}]}')


def extract_evidence(title: str, *, pages: list[dict] | None, abstract: str,
                     provider) -> tuple[list[EvidenceItem], list[str]]:
    """Return (items, errors). Uses full-text pages when available, else the abstract."""
    if pages:
        basis, chunks = "full_text", chunk_pages(pages)
    elif abstract:
        basis, chunks = "abstract", [[{"page_number": None, "text": abstract}]]
    else:
        return [], ["No full text and no abstract: nothing to extract from."]
    items: list[EvidenceItem] = []
    errors: list[str] = []
    for chunk in chunks:
        try:
            response = provider.generate(SYSTEM_PROMPT, _prompt(title, chunk, basis), json_schema=EXTRACTION_SCHEMA)
            output = parse_model_output(response.text, ExtractionOutput)
        except ResponseParseError as exc:
            errors.append(str(exc))
            continue
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            continue
        for item in output.items:
            found, page = verify_quote(item.quote, item.page, chunk)
            items.append(EvidenceItem(item.category, item.statement.strip(), item.quote.strip(),
                                      page if basis == "full_text" else None, basis, found))
    return items, errors
