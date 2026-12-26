"""CLI entry point for sample generation and contract extraction evaluation."""

import argparse
import json
from pathlib import Path
from typing import Any, Callable

from src.eval import evaluate_method, write_json_results, write_markdown_report
from src.extractors import extract_multimodal, extract_text_based
from src.load_cuad import prepare_cuad_subset
from src.sample_data import generate_samples
from src.schema import ContractExtraction
from src.validator import validate_extraction


PROJECT_ROOT = Path(__file__).resolve().parent
CONTRACTS_DIR = PROJECT_ROOT / "data" / "contracts"
GROUND_TRUTH_DIR = PROJECT_ROOT / "data" / "ground_truth"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
CUAD_ROOT = PROJECT_ROOT / "data" / "cuad"
EXTRACTORS: dict[
    str,
    Callable[[str | Path], tuple[ContractExtraction, float, dict[str, Any] | None]],
] = {
    "text_based": extract_text_based,
    "multimodal": extract_multimodal,
}


def _run(dataset: str) -> None:
    if dataset == "cuad":
        pdf_paths = prepare_cuad_subset()
        ground_truth_dir = CUAD_ROOT / "ground_truth"
        results_path = OUTPUTS_DIR / "cuad_results.json"
        report_path = OUTPUTS_DIR / "cuad_eval_report.md"
    else:
        pdf_paths = sorted(CONTRACTS_DIR.glob("*.pdf"))
        ground_truth_dir = GROUND_TRUTH_DIR
        results_path = OUTPUTS_DIR / "results.json"
        report_path = OUTPUTS_DIR / "eval_report.md"

    if not pdf_paths:
        raise FileNotFoundError(
            f"No PDFs found in {CONTRACTS_DIR}. Run --generate-samples first."
        )

    checkpointing = dataset == "cuad"
    if checkpointing and results_path.exists():
        results: dict[str, Any] = json.loads(results_path.read_text(encoding="utf-8"))
        if results.get("dataset") != dataset:
            raise ValueError(
                f"Checkpoint {results_path} does not contain dataset {dataset!r}."
            )
        if not isinstance(results.get("documents"), list):
            raise ValueError(f"Checkpoint {results_path} has no documents list.")
    else:
        results = {"dataset": dataset, "documents": [], "metrics": {}}

    documents_by_name = {
        entry["document"]: entry
        for entry in results["documents"]
        if isinstance(entry, dict) and isinstance(entry.get("document"), str)
    }
    results["dataset"] = dataset
    results.setdefault("metrics", {})

    for pdf_path in pdf_paths:
        ground_truth_path = ground_truth_dir / f"{pdf_path.stem}.json"
        if not ground_truth_path.exists():
            raise FileNotFoundError(
                f"Missing ground-truth JSON for {pdf_path.name}: {ground_truth_path}"
            )
        ground_truth = ContractExtraction.model_validate_json(
            ground_truth_path.read_text(encoding="utf-8")
        )
        document_result = documents_by_name.get(pdf_path.name)
        if document_result is None:
            document_result = {
                "document": pdf_path.name,
                "ground_truth": ground_truth.model_dump(mode="json"),
                "methods": {},
            }
            documents_by_name[pdf_path.name] = document_result
        else:
            document_result["ground_truth"] = ground_truth.model_dump(mode="json")
            document_result.setdefault("methods", {})

        for method, extractor in EXTRACTORS.items():
            if checkpointing and method in document_result["methods"]:
                print(f"Skipping completed {pdf_path.name} with {method}")
                continue

            extraction, latency, usage = extractor(pdf_path)
            validation = validate_extraction(extraction, pdf_path)
            document_result["methods"][method] = {
                "extraction": extraction.model_dump(mode="json"),
                "latency_seconds": latency,
                "usage_metadata": usage,
                "validation": validation,
            }
            print(f"Processed {pdf_path.name} with {method} ({latency:.2f}s)")

            if checkpointing:
                results["documents"] = [
                    documents_by_name[path.name]
                    for path in pdf_paths
                    if path.name in documents_by_name
                ]
                results["metrics"] = {}
                write_json_results(results, results_path)

    results["documents"] = [
        documents_by_name[pdf_path.name] for pdf_path in pdf_paths
    ]
    method_results: dict[str, list[dict[str, Any]]] = {
        name: [] for name in EXTRACTORS
    }

    for pdf_path in pdf_paths:
        document_result = documents_by_name[pdf_path.name]
        for method in EXTRACTORS:
            if method not in document_result["methods"]:
                raise RuntimeError(
                    f"Missing completed checkpoint for {pdf_path.name} with {method}."
                )
            output = document_result["methods"][method]
            method_results[method].append(
                {
                    "document": pdf_path.name,
                    "extraction": output["extraction"],
                    "ground_truth": document_result["ground_truth"],
                    "latency_seconds": output["latency_seconds"],
                    "usage_metadata": output.get("usage_metadata"),
                    "validation": output["validation"],
                }
            )

    summaries = {
        method: evaluate_method(method_results[method]) for method in EXTRACTORS
    }
    results["metrics"] = summaries
    write_json_results(results, results_path)
    report = write_markdown_report(summaries, report_path)
    print(report)
    print(f"Saved results to {results_path}")
    print(f"Saved evaluation report to {report_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate synthetic contracts or run the extraction evaluation."
    )
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument(
        "--generate-samples",
        action="store_true",
        help="Create five sample contract PDFs and ground-truth JSON files.",
    )
    actions.add_argument(
        "--run",
        action="store_true",
        help="Run both Gemini extractors, validate evidence, and evaluate results.",
    )
    parser.add_argument(
        "--dataset",
        choices=("synthetic", "cuad"),
        default="synthetic",
        help="Dataset to evaluate (default: synthetic).",
    )
    args = parser.parse_args()

    if args.generate_samples:
        if args.dataset != "synthetic":
            parser.error("--dataset cuad can only be used with --run.")
        pdfs, labels = generate_samples()
        print(f"Generated {len(pdfs)} PDFs in {CONTRACTS_DIR}")
        print(f"Generated {len(labels)} ground-truth JSON files in {GROUND_TRUTH_DIR}")
    else:
        _run(args.dataset)


if __name__ == "__main__":
    main()
