"""Prepare a deterministic ten-contract subset from CUAD v1 annotations."""

import json
import re
import textwrap
from pathlib import Path
from typing import Any

import pymupdf
from datasets import load_dataset
from huggingface_hub import hf_hub_download
from huggingface_hub.errors import HfHubHTTPError


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CUAD_ROOT = PROJECT_ROOT / "data" / "cuad"
CONTRACTS_DIR = CUAD_ROOT / "contracts"
GROUND_TRUTH_DIR = CUAD_ROOT / "ground_truth"
LIMIT = 10
REPO_ID = "theatticusproject/cuad"
REMOTE_JSON_PATH = "CUAD_v1/CUAD_v1.json"

QUESTION_FIELDS = {
    "agreement date": "agreement_date",
    "effective date": "effective_date",
    "expiration date": "term",
    "renewal term": "term",
    "parties": "parties",
    "termination for convenience": "termination_for_convenience",
    "governing law": "governing_law",
}
FALLBACK_QUESTION_FIELDS = {
    "date of the agreement": "agreement_date",
    "parties to the agreement": "parties",
    "contract term": "term",
    "terminated for convenience": "termination_for_convenience",
    "law that governs the contract": "governing_law",
}
SCHEMA_FIELDS = (
    "parties",
    "effective_date",
    "term",
    "termination_for_convenience",
    "governing_law",
)


def _find_local_annotation() -> Path | None:
    candidates = (
        CUAD_ROOT / "CUAD_v1.json",
        CUAD_ROOT / "CUAD_v1" / "CUAD_v1.json",
    )
    return next((path for path in candidates if path.is_file()), None)


def _annotation_path() -> Path:
    local_path = _find_local_annotation()
    if local_path is not None:
        return local_path

    try:
        return Path(
            hf_hub_download(
                repo_id=REPO_ID,
                filename=REMOTE_JSON_PATH,
                repo_type="dataset",
            )
        )
    except (HfHubHTTPError, OSError) as error:
        raise RuntimeError(
            "Could not download CUAD annotations from Hugging Face. Download "
            f"{REMOTE_JSON_PATH} from https://huggingface.co/datasets/{REPO_ID} "
            f"and place it at {CUAD_ROOT / 'CUAD_v1.json'}, then retry."
        ) from error


def _field_for_question(question: str) -> str | None:
    normalized = " ".join(re.sub(r"[^\w\s]", " ", question.casefold()).split())
    category = re.search(r'related to\s+"([^"]+)"', question, re.IGNORECASE)
    if category:
        category_name = " ".join(
            re.sub(r"[^\w\s]", " ", category.group(1).casefold()).split()
        )
        if category_name in QUESTION_FIELDS:
            return QUESTION_FIELDS[category_name]
    return next(
        (
            field
            for phrase, field in FALLBACK_QUESTION_FIELDS.items()
            if phrase in normalized
        ),
        None,
    )


def _answer_texts(answers: Any) -> list[str]:
    if isinstance(answers, dict):
        texts = answers.get("text", [])
    elif isinstance(answers, list):
        texts = [
            answer.get("text", "") if isinstance(answer, dict) else str(answer)
            for answer in answers
        ]
    else:
        texts = []
    return list(dict.fromkeys(text.strip() for text in texts if text and text.strip()))


def _record_ground_truth(record: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    paragraphs = record.get("paragraphs", [])
    context = next(
        (
            paragraph.get("context", "")
            for paragraph in paragraphs
            if paragraph.get("context")
        ),
        record.get("context", ""),
    )
    if not context:
        raise ValueError(f"CUAD contract {record.get('title', '<untitled>')!r} has no text.")

    answers_by_field: dict[str, list[str]] = {
        field: [] for field in (*SCHEMA_FIELDS, "agreement_date")
    }
    question_groups = [
        paragraph.get("qas", []) for paragraph in paragraphs
    ]
    if not question_groups and record.get("question"):
        question_groups = [[record]]

    for questions in question_groups:
        for question in questions:
            field = _field_for_question(question.get("question", ""))
            if field is not None:
                answers_by_field[field].extend(_answer_texts(question.get("answers")))

    ground_truth: dict[str, Any] = {}
    for field in SCHEMA_FIELDS:
        answers = answers_by_field[field]
        if field == "effective_date" and not answers:
            answers = answers_by_field["agreement_date"]
        distinct_answers = list(dict.fromkeys(answers))
        present = bool(distinct_answers)
        ground_truth[field] = {
            "value": "; ".join(distinct_answers) if present else None,
            "is_present": present,
            "confidence": "high" if present else "low",
            "page_number": None,
            "source_quote": distinct_answers[0] if present else None,
        }
    return context, ground_truth


def _write_pdf(text: str, title: str, path: Path) -> None:
    document = pymupdf.open()
    page: pymupdf.Page | None = None
    y_position = 48.0

    def new_page() -> pymupdf.Page:
        nonlocal y_position
        page = document.new_page(width=612, height=792)
        page.insert_text(
            pymupdf.Point(42, 32),
            title[:110],
            fontsize=8,
            fontname="helv",
            color=(0.35, 0.35, 0.35),
        )
        y_position = 52.0
        return page

    for paragraph in text.splitlines():
        lines = textwrap.wrap(
            paragraph,
            width=95,
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
        for line in lines:
            if page is None or y_position > 748:
                page = new_page()
            page.insert_text(
                pymupdf.Point(42, y_position),
                line,
                fontsize=8.5,
                fontname="helv",
            )
            y_position += 11
        y_position += 3

    document.set_metadata({"title": title})
    document.save(path, garbage=4, deflate=True)
    document.close()


def _load_contract_rows(annotation_path: Path) -> Any:
    return load_dataset(
        "json",
        data_files={"train": str(annotation_path)},
        field="data",
        split="train",
    )


def prepare_cuad_subset(
    limit: int = LIMIT,
    *,
    annotation_path: str | Path | None = None,
) -> list[Path]:
    """Create PDF and ground-truth files for the first ``limit`` CUAD contracts."""
    if limit < 1:
        raise ValueError("CUAD subset size must be at least one.")

    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)
    existing_pdfs = sorted(CONTRACTS_DIR.glob("*.pdf"))
    existing_labels = {path.stem for path in GROUND_TRUTH_DIR.glob("*.json")}
    if (
        len(existing_pdfs) == limit
        and {path.stem for path in existing_pdfs} == existing_labels
    ):
        return existing_pdfs

    source_path = Path(annotation_path) if annotation_path else _annotation_path()
    contracts = _load_contract_rows(source_path)
    pdf_paths: list[Path] = []

    for index, record in enumerate(contracts, start=1):
        if len(pdf_paths) >= limit:
            break
        try:
            contract_text, ground_truth = _record_ground_truth(record)
        except ValueError:
            continue

        title = str(record.get("title") or f"cuad_contract_{index}")
        slug = re.sub(r"[^a-z0-9]+", "_", title.casefold()).strip("_")[:70]
        stem = f"{len(pdf_paths) + 1:02d}_{slug or 'contract'}"
        pdf_path = CONTRACTS_DIR / f"{stem}.pdf"
        json_path = GROUND_TRUTH_DIR / f"{stem}.json"

        _write_pdf(contract_text, title, pdf_path)
        json_path.write_text(
            json.dumps(ground_truth, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        pdf_paths.append(pdf_path)

    if len(pdf_paths) != limit:
        raise ValueError(
            f"Requested {limit} CUAD contracts, but only {len(pdf_paths)} usable "
            f"contracts were found in {source_path}."
        )
    return pdf_paths


if __name__ == "__main__":
    generated = prepare_cuad_subset()
    print(f"Prepared {len(generated)} CUAD contracts in {CONTRACTS_DIR}")
