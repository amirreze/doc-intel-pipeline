# Document Intelligence Pipeline

Extracts five contract fields with Gemini 3.5 Flash Lite, verifies source quotes,
and evaluates text-based and multimodal extraction against labeled contracts.

## Setup and run

Requires Python 3.11 or newer. From the project root in PowerShell:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add GEMINI_API_KEY to .env

python run_pipeline.py --generate-samples
python run_pipeline.py --run
python run_pipeline.py --run --dataset cuad
```

`--dataset synthetic` is the default and uses five generated contracts. The
optional CUAD path prepares ten real contracts on first use by downloading the
CUAD v1 annotations from the public
[Hugging Face dataset](https://huggingface.co/datasets/theatticusproject/cuad).
If the download is unavailable, place `CUAD_v1.json` in `data/cuad/` and rerun.
CUAD is licensed CC BY 4.0; follow its attribution terms.

Gemini requests are spaced by five seconds. CUAD runs checkpoint each completed
contract/method pair to `outputs/cuad_results.json`, so an interrupted run skips
completed pairs on restart. A rate-limit response is retried once after 40
seconds. The synthetic outputs remain `outputs/results.json` and
`outputs/eval_report.md`; CUAD writes `outputs/cuad_results.json` and
`outputs/cuad_eval_report.md`.

## Evaluations

Measured summaries from the saved results. F1 is the overall micro-averaged fuzzy
match score; exact F1 is also shown. Effective dates are compared by parsed
calendar dates when available, so ISO dates match equivalent written dates.
Hallucination flags count unverified source quotes.

### Synthetic subset (5 contracts)

| Method | Precision | Recall | F1 | Exact F1 | Avg latency (s) | Hallucination flags |
|---|---:|---:|---:|---:|---:|---:|
| text_based | 0.955 | 0.955 | 0.955 | 0.182 | 7.19 | 0 |
| multimodal | 0.909 | 0.909 | 0.909 | 0.136 | 12.97 | 0 |

### CUAD subset (10 contracts)

| Method | Precision | Recall | F1 | Exact F1 | Avg latency (s) | Hallucination flags |
|---|---:|---:|---:|---:|---:|---:|
| text_based | 0.897 | 0.854 | 0.875 | 0.075 | 8.22 | 1 |
| multimodal | 0.825 | 0.805 | 0.815 | 0.074 | 14.42 | 3 |

**Takeaways:** On these saved subsets, text-based extraction has higher overall
F1 and lower average latency than multimodal extraction. Both methods had zero
hallucination flags on the synthetic set; on CUAD, text-based had one flag
compared with three for multimodal. These are small evaluation subsets, not
general performance guarantees. Per-field metrics are in the generated reports.

## Architecture

```mermaid
flowchart TD
    CLI[run_pipeline.py] --> SELECT{Dataset}
    SELECT --> SYN[Sample generator]
    SELECT --> CUAD[CUAD loader]
    SYN --> CORPUS[(Contract PDFs + ground-truth JSON)]
    CUAD --> CORPUS
    CORPUS --> TEXT[Text extractor]
    CORPUS --> VISION[Multimodal extractor]
    TEXT --> VALIDATE[Quote validator]
    VISION --> VALIDATE
    VALIDATE --> EVAL[Metrics and evaluation]
    EVAL --> SYNOUT[outputs/results.json + eval_report.md]
    EVAL --> CUADOUT[outputs/cuad_results.json + cuad_eval_report.md]
```

- `src/schema.py`: Pydantic extraction models.
- `src/sample_data.py` and `src/load_cuad.py`: synthetic and CUAD data preparation.
- `src/extractors.py`: Gemini text and page-image extraction, throttling, and
  rate-limit/JSON retries.
- `src/validator.py`: evidence quote verification.
- `src/eval.py`: per-field and overall metrics, including date-aware matching.
- `run_pipeline.py`: dataset selection, execution, CUAD checkpointing, and reports.

The `.gitignore` excludes `.env`, `venv/`, `__pycache__/`, and generated
`outputs/`; `.env.example` remains available as a safe template.
