"""Corpus metrics and Markdown reporting for extraction results."""

import calendar
import json
import re
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from src.schema import ContractExtraction


FIELD_NAMES = tuple(ContractExtraction.model_fields)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
FUZZY_THRESHOLD = 0.75
_MATCH_STOP_WORDS = {
    "a",
    "an",
    "and",
    "at",
    "before",
    "beginning",
    "begins",
    "by",
    "current",
    "duration",
    "either",
    "for",
    "from",
    "given",
    "gives",
    "initial",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "period",
    "periods",
    "the",
    "then",
    "this",
    "to",
    "under",
    "will",
    "written",
}
_TOKEN_ALIASES = {
    "3": "three",
    "absent": "unless",
    "continuing": "continue",
    "continues": "continue",
    "continued": "continue",
    "days": "day",
    "ended": "end",
    "ending": "end",
    "followed": "continue",
    "ninety": "90",
    "parties": "party",
    "renewals": "renewal",
    "years": "year",
}
_MONTH_NUMBERS = {
    month.casefold(): number
    for number in range(1, 13)
    for month in (calendar.month_name[number], calendar.month_abbr[number])
}
_MONTH_NUMBERS["sept"] = 9
_MONTH_PATTERN = "|".join(
    re.escape(month)
    for month in sorted(_MONTH_NUMBERS, key=len, reverse=True)
)
_DATE_PATTERNS = (
    re.compile(r"\b(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})\b"),
    re.compile(
        rf"\b(?P<month>{_MONTH_PATTERN})\.?\s+"
        r"(?P<day>\d{1,2})(?:st|nd|rd|th)?\s*,?\s*(?P<year>\d{4})\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?(?:\s+day)?\s+"
        rf"(?:of\s+)?(?P<month>{_MONTH_PATTERN})\.?\s*,?\s*"
        r"(?P<year>\d{4})\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?P<month>\d{1,2})[/-](?P<day>\d{1,2})[/-](?P<year>\d{4})\b"
    ),
)


def _normalized_value(value: str | None) -> str:
    if value is None:
        return ""
    without_punctuation = re.sub(r"[^\w\s]", " ", value.casefold())
    return " ".join(without_punctuation.split())


def _extract_dates(value: str | None) -> set[str]:
    if value is None:
        return set()
    dates: set[str] = set()
    for pattern in _DATE_PATTERNS:
        for match in pattern.finditer(value):
            parts = match.groupdict()
            month_text = parts["month"]
            month = (
                _MONTH_NUMBERS[month_text.casefold()]
                if not month_text.isdigit()
                else int(month_text)
            )
            try:
                dates.add(
                    date(
                        int(parts["year"]),
                        month,
                        int(parts["day"]),
                    ).isoformat()
                )
            except ValueError:
                continue
    return dates


def _effective_dates_match(predicted: str | None, expected: str | None) -> bool:
    predicted_dates = _extract_dates(predicted)
    expected_dates = _extract_dates(expected)
    if predicted_dates or expected_dates:
        return bool(predicted_dates & expected_dates)
    return _values_match(predicted, expected)


def _values_match(predicted: str | None, expected: str | None) -> bool:
    predicted_text = _normalized_value(predicted)
    expected_text = _normalized_value(expected)
    if not predicted_text or not expected_text:
        return False
    if predicted_text == expected_text:
        return True

    similarity = SequenceMatcher(None, predicted_text, expected_text).ratio()
    predicted_tokens = {
        _TOKEN_ALIASES.get(token, token)
        for token in predicted_text.split()
        if token not in _MATCH_STOP_WORDS
    }
    expected_tokens = {
        _TOKEN_ALIASES.get(token, token)
        for token in expected_text.split()
        if token not in _MATCH_STOP_WORDS
    }
    predicted_tokens.discard("")
    expected_tokens.discard("")
    if not predicted_tokens or not expected_tokens:
        return similarity >= FUZZY_THRESHOLD
    token_coverage = len(predicted_tokens & expected_tokens) / min(
        len(predicted_tokens), len(expected_tokens)
    )
    return max(similarity, token_coverage) >= FUZZY_THRESHOLD


def _counts_and_metrics(
    predictions: list[tuple[bool, bool, bool]],
) -> dict[str, int | float]:
    true_positives = sum(
        predicted and expected and correct
        for predicted, expected, correct in predictions
    )
    false_positives = sum(
        predicted and not correct for predicted, _, correct in predictions
    )
    false_negatives = sum(
        expected and not correct for _, expected, correct in predictions
    )
    precision = (
        true_positives / (true_positives + false_positives)
        if true_positives + false_positives
        else 0.0
    )
    recall = (
        true_positives / (true_positives + false_negatives)
        if true_positives + false_negatives
        else 0.0
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def evaluate_method(
    method_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate per-field and micro-averaged metrics for one extractor."""
    per_field: dict[str, list[tuple[bool, bool, bool]]] = {
        name: [] for name in FIELD_NAMES
    }
    exact_per_field: dict[str, list[tuple[bool, bool, bool]]] = {
        name: [] for name in FIELD_NAMES
    }
    latencies: list[float] = []
    hallucination_counts = {name: 0 for name in FIELD_NAMES}

    for result in method_results:
        extraction = ContractExtraction.model_validate(result["extraction"])
        ground_truth = ContractExtraction.model_validate(result["ground_truth"])
        latencies.append(float(result["latency_seconds"]))
        validation = result["validation"]

        for name in FIELD_NAMES:
            predicted = getattr(extraction, name)
            expected = getattr(ground_truth, name)
            predicted_present = bool(predicted.is_present and _normalized_value(predicted.value))
            expected_present = bool(expected.is_present and _normalized_value(expected.value))
            exact_match = (
                predicted_present
                and expected_present
                and _normalized_value(predicted.value) == _normalized_value(expected.value)
            )
            values_match = (
                _effective_dates_match(predicted.value, expected.value)
                if name == "effective_date"
                else _values_match(predicted.value, expected.value)
            )
            correct = (
                predicted_present
                and expected_present
                and values_match
            )
            per_field[name].append(
                (predicted_present, expected_present, correct)
            )
            exact_per_field[name].append(
                (predicted_present, expected_present, exact_match)
            )
            if validation[name]["status"] == "HALLUCINATION_RISK":
                hallucination_counts[name] += 1

    field_metrics = {
        name: _counts_and_metrics(values) for name, values in per_field.items()
    }
    exact_field_metrics = {
        name: _counts_and_metrics(values)
        for name, values in exact_per_field.items()
    }
    overall = _counts_and_metrics(
        [prediction for values in per_field.values() for prediction in values]
    )
    exact_overall = _counts_and_metrics(
        [prediction for values in exact_per_field.values() for prediction in values]
    )
    return {
        "per_field": field_metrics,
        "overall": overall,
        "exact_match_per_field": exact_field_metrics,
        "exact_match_overall": exact_overall,
        "average_latency_seconds": (
            sum(latencies) / len(latencies) if latencies else 0.0
        ),
        "hallucination_flag_count": sum(hallucination_counts.values()),
        "hallucination_flags_per_field": hallucination_counts,
    }


def _metric_row(
    method: str,
    field_name: str,
    metrics: dict[str, Any],
    exact_f1: float,
    latency: float,
    hallucinations: int,
) -> str:
    return (
        f"| {method} | {field_name} | {metrics['precision']:.3f} | "
        f"{metrics['recall']:.3f} | {metrics['f1']:.3f} | {exact_f1:.3f} | "
        f"{latency:.2f} | "
        f"{hallucinations} |"
    )


def write_markdown_report(
    summaries: dict[str, dict[str, Any]],
    path: str | Path,
) -> str:
    """Write and return a concise comparison table."""
    lines = [
        "# Document Extraction Evaluation",
        "",
        "Fuzzy matches use punctuation/case-normalized text with SequenceMatcher "
        "similarity or shorter-side token coverage >= 0.75. Exact F1 requires "
        "identical normalized values.",
        "",
        "| Method | Field | Precision | Recall | F1 | Exact F1 | Avg latency (s) | Hallucination flags |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method, summary in summaries.items():
        for field_name in FIELD_NAMES:
            lines.append(
                _metric_row(
                    method,
                    field_name,
                    summary["per_field"][field_name],
                    summary["exact_match_per_field"][field_name]["f1"],
                    summary["average_latency_seconds"],
                    summary["hallucination_flags_per_field"][field_name],
                )
            )
        lines.append(
            _metric_row(
                method,
                "Overall (micro)",
                summary["overall"],
                summary["exact_match_overall"]["f1"],
                summary["average_latency_seconds"],
                summary["hallucination_flag_count"],
            )
        )
    report = "\n".join(lines) + "\n"
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report, encoding="utf-8")
    return report


def write_json_results(results: dict[str, Any], path: str | Path) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def regenerate_from_saved_results(
    results_path: str | Path | None = None,
    report_path: str | Path | None = None,
) -> str:
    """Recompute metrics and report from saved extraction results, without API calls."""
    input_path = Path(results_path) if results_path else PROJECT_ROOT / "outputs" / "results.json"
    output_path = Path(report_path) if report_path else PROJECT_ROOT / "outputs" / "eval_report.md"
    results = json.loads(input_path.read_text(encoding="utf-8"))

    method_results: dict[str, list[dict[str, Any]]] = {}
    for document in results["documents"]:
        ground_truth = document["ground_truth"]
        for method, output in document["methods"].items():
            method_results.setdefault(method, []).append(
                {
                    "extraction": output["extraction"],
                    "ground_truth": ground_truth,
                    "latency_seconds": output["latency_seconds"],
                    "validation": output["validation"],
                }
            )

    summaries = {
        method: evaluate_method(items)
        for method, items in method_results.items()
    }
    results["metrics"] = summaries
    write_json_results(results, input_path)
    return write_markdown_report(summaries, output_path)


if __name__ == "__main__":
    print(regenerate_from_saved_results())
