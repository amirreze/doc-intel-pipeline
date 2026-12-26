"""Evidence checks for extracted source quotations."""

import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import pymupdf as fitz

from src.schema import ContractExtraction


FUZZY_THRESHOLD = 0.88


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def _quote_matches(quote: str, document_text: str) -> tuple[bool, float]:
    normalized_quote = _normalize(quote)
    normalized_document = _normalize(document_text)
    if normalized_quote in normalized_document:
        return True, 1.0

    sentences = re.split(r"(?<=[.!?])\s+", normalized_document)
    best_similarity = max(
        (
            SequenceMatcher(None, normalized_quote, sentence).ratio()
            for sentence in sentences
        ),
        default=0.0,
    )
    return best_similarity >= FUZZY_THRESHOLD, best_similarity


def validate_extraction(
    extraction: ContractExtraction,
    pdf_path: str | Path,
) -> dict[str, dict[str, Any]]:
    """Verify quoted evidence and report a status for every extracted field."""
    with fitz.open(pdf_path) as document:
        document_text = "\n".join(page.get_text("text") for page in document)

    report: dict[str, dict[str, Any]] = {}
    for field_name in ContractExtraction.model_fields:
        field = getattr(extraction, field_name)
        if not field.is_present:
            report[field_name] = {
                "status": "MISSING_IN_DOC",
                "reason": "The extraction marks this field as absent.",
                "similarity": None,
            }
            continue

        if not field.source_quote:
            report[field_name] = {
                "status": "HALLUCINATION_RISK",
                "reason": "A present field has no source quote to verify.",
                "similarity": 0.0,
            }
            continue

        matches, similarity = _quote_matches(field.source_quote, document_text)
        report[field_name] = {
            "status": "VERIFIED" if matches else "HALLUCINATION_RISK",
            "reason": (
                "Source quote found in document text."
                if matches
                else "Source quote not found or sufficiently similar in document text."
            ),
            "similarity": round(similarity, 4),
        }
    return report
