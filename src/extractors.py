"""Gemini extraction paths for text and rendered contract pages."""

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import pymupdf as fitz
from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError
from google.genai import types
from pydantic import ValidationError

from src.schema import ContractExtraction


MODEL_NAME = "gemini-3.5-flash-lite"
API_CALL_DELAY_SECONDS = 5
RATE_LIMIT_RETRY_SECONDS = 40
PROJECT_ROOT = Path(__file__).resolve().parent.parent
_API_CALL_LOCK = threading.Lock()
_LAST_API_CALL_AT: float | None = None
PROMPT = """Extract these contract fields from the provided document:
parties: full legal names of the contracting entities.
effective_date: the date the agreement takes effect; use YYYY-MM-DD when explicit,
otherwise preserve the exact descriptive text.
term: duration, expiration date, or renewal structure.
termination_for_convenience: any right or notice period to terminate without cause.
governing_law: state, province, or country law that governs the agreement.

For each field, set is_present to false and value, page_number, and source_quote to
null if the document does not state it. Do not infer omitted terms. If present, cite
one exact verbatim sentence from the document as source_quote and identify its
1-based page_number. Set confidence to high, medium, or low. Return only the
requested structured data."""
PROMPT += (
    "\n\nReturn JSON conforming to this schema:\n"
    + json.dumps(ContractExtraction.model_json_schema(), indent=2)
)


def _client() -> genai.Client:
    load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Copy .env.example to .env and add your key."
        )
    return genai.Client(api_key=api_key)


def _usage_as_dict(usage: Any) -> dict[str, Any] | None:
    if usage is None:
        return None
    if hasattr(usage, "model_dump"):
        return usage.model_dump(mode="json", exclude_none=True)
    if hasattr(usage, "__dict__"):
        return {
            key: value
            for key, value in vars(usage).items()
            if not key.startswith("_") and value is not None
        }
    return {"value": str(usage)}


def _parsed_response(response: Any) -> ContractExtraction:
    if response.text:
        return _parse_contract_json(response.text)
    raise ValueError("Gemini returned no response text to validate.")


def _parse_contract_json(raw_text: str) -> ContractExtraction:
    try:
        return ContractExtraction.model_validate_json(raw_text)
    except ValidationError as error:
        if not any(detail["type"] == "json_invalid" for detail in error.errors()):
            raise
        original_error = error

    text = raw_text.strip()
    fenced_json = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fenced_json:
        text = fenced_json.group(1)
    text = re.sub(
        r'(?<!\\)(?:\\\\)*\\(?!["\\/bfnrtu])',
        lambda match: match.group(0) + "\\",
        text,
    )
    try:
        return ContractExtraction.model_validate_json(text)
    except ValidationError as repaired_error:
        raise repaired_error from original_error


def _generate_with_retry(
    client: genai.Client,
    contents: Any,
) -> tuple[ContractExtraction, Any]:
    config = types.GenerateContentConfig(response_mime_type="application/json")
    for attempt in range(2):
        response = _generate_content_with_retry(client, contents, config)
        try:
            return _parsed_response(response), response
        except ValidationError as error:
            invalid_json = any(
                detail["type"] == "json_invalid" for detail in error.errors()
            )
            if not invalid_json or attempt == 1:
                raise
    raise RuntimeError("Gemini JSON retry ended without a response.")


def _rate_limited_generate_content(
    client: genai.Client,
    contents: Any,
    config: types.GenerateContentConfig,
) -> Any:
    global _LAST_API_CALL_AT
    with _API_CALL_LOCK:
        if _LAST_API_CALL_AT is not None:
            time.sleep(API_CALL_DELAY_SECONDS)
        try:
            return client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=config,
            )
        finally:
            _LAST_API_CALL_AT = time.monotonic()


def _is_rate_limit_error(error: APIError) -> bool:
    return (
        error.code == 429
        or (error.status or "").upper() == "RESOURCE_EXHAUSTED"
        or "RESOURCE_EXHAUSTED" in str(error).upper()
    )


def _generate_content_with_retry(
    client: genai.Client,
    contents: Any,
    config: types.GenerateContentConfig,
) -> Any:
    for attempt in range(2):
        try:
            return _rate_limited_generate_content(client, contents, config)
        except APIError as error:
            if not _is_rate_limit_error(error) or attempt == 1:
                raise
            print(
                f"Gemini rate limit reached; retrying in "
                f"{RATE_LIMIT_RETRY_SECONDS} seconds."
            )
            time.sleep(RATE_LIMIT_RETRY_SECONDS)
    raise RuntimeError("Gemini rate-limit retry ended without a response.")


def extract_text_based(
    pdf_path: str | Path,
) -> tuple[ContractExtraction, float, dict[str, Any] | None]:
    """Extract a PDF's text and ask Gemini for structured contract fields."""
    started = time.perf_counter()
    with fitz.open(pdf_path) as document:
        pages = [
            f"[PAGE {page_number}]\n{page.get_text('text')}"
            for page_number, page in enumerate(document, start=1)
        ]
    if not any(page.strip() for page in pages):
        raise ValueError(f"No extractable text found in PDF: {pdf_path}")

    client = _client()
    extraction, response = _generate_with_retry(
        client,
        f"{PROMPT}\n\nDOCUMENT TEXT:\n" + "\n\n".join(pages),
    )
    latency = time.perf_counter() - started
    return extraction, latency, _usage_as_dict(response.usage_metadata)


def extract_multimodal(
    pdf_path: str | Path,
) -> tuple[ContractExtraction, float, dict[str, Any] | None]:
    """Render PDF pages to PNG and ask Gemini's vision model for structured fields."""
    started = time.perf_counter()
    parts: list[types.Part] = []
    with fitz.open(pdf_path) as document:
        if not document.page_count:
            raise ValueError(f"PDF contains no pages: {pdf_path}")
        for page in document:
            image = page.get_pixmap(
                matrix=fitz.Matrix(2, 2),
                alpha=False,
            ).tobytes("png")
            parts.append(types.Part.from_bytes(data=image, mime_type="image/png"))
    prompt = (
        f"{PROMPT}\n\nThe attached page images are in document order; "
        f"there are {len(parts)} pages. Use their 1-based order for page_number."
    )

    client = _client()
    extraction, response = _generate_with_retry(client, [prompt, *parts])
    latency = time.perf_counter() - started
    return extraction, latency, _usage_as_dict(response.usage_metadata)
