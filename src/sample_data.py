"""Generate a small synthetic contract corpus and exact ground-truth labels."""

import json
from pathlib import Path
from typing import Any

import pymupdf as fitz


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_DIR = PROJECT_ROOT / "data" / "contracts"
GROUND_TRUTH_DIR = PROJECT_ROOT / "data" / "ground_truth"


def _field(
    value: str | None,
    quote: str | None,
    page_number: int | None,
    *,
    present: bool = True,
) -> dict[str, Any]:
    return {
        "value": value,
        "is_present": present,
        "confidence": "high" if present else "low",
        "page_number": page_number,
        "source_quote": quote,
    }


CONTRACTS: list[dict[str, Any]] = [
    {
        "filename": "01_northridge_redfield.pdf",
        "title": "COMMERCIAL SERVICES AGREEMENT",
        "style": {"title_size": 16, "accent": (0.12, 0.28, 0.48), "align": 0},
        "pages": [
            (
                "COMMERCIAL SERVICES AGREEMENT\n"
                "This Commercial Services Agreement (the \"Agreement\") is made by and "
                "between Northridge Analytics LLC, a Delaware limited liability company, "
                "and Redfield Logistics, Inc., a New York corporation (collectively, the "
                "\"Parties\").\n\n"
                "1. SERVICES. Northridge Analytics LLC will provide shipment forecasting, "
                "route analysis, and monthly performance reporting to Redfield Logistics, "
                "Inc. The services and delivery milestones are further described in "
                "Schedule A. Each party will appoint a project contact authorized to "
                "coordinate routine work and approvals.\n\n"
                "2. FEES AND INVOICING. Customer will pay the fees stated in Schedule A. "
                "Undisputed invoices are due within thirty (30) days after receipt. "
                "Customer must notify Provider in writing of a disputed amount and the "
                "basis for the dispute within fifteen (15) days.\n\n"
                "3. EFFECTIVE DATE. The Effective Date of this Agreement is April 1, 2025."
            ),
            (
                "4. TERM. The initial term begins on the Effective Date and continues "
                "for twenty-four (24) months, ending March 31, 2027, unless earlier "
                "terminated under this Agreement. The Parties may extend the term by "
                "signing a written renewal.\n\n"
                "5. TERMINATION. Either party may terminate this Agreement for "
                "convenience by giving the other party sixty (60) days' written notice. "
                "Either party may terminate for a material breach that remains uncured "
                "for thirty (30) days after written notice.\n\n"
                "6. CONFIDENTIALITY. Each party will protect the other party's "
                "confidential information using reasonable care and will use it only to "
                "perform or receive the services.\n\n"
                "7. GOVERNING LAW. This Agreement is governed by the laws of the State "
                "of New York, without regard to its conflict-of-laws principles.\n\n"
                "The persons signing below represent that they are authorized to bind "
                "their respective organizations."
            ),
        ],
        "ground_truth": {
            "parties": _field(
                "Northridge Analytics LLC; Redfield Logistics, Inc.",
                'This Commercial Services Agreement (the "Agreement") is made by and between Northridge Analytics LLC, a Delaware limited liability company, and Redfield Logistics, Inc., a New York corporation (collectively, the "Parties").',
                1,
            ),
            "effective_date": _field(
                "2025-04-01",
                "The Effective Date of this Agreement is April 1, 2025.",
                1,
            ),
            "term": _field(
                "24 months, ending March 31, 2027",
                "The initial term begins on the Effective Date and continues for twenty-four (24) months, ending March 31, 2027, unless earlier terminated under this Agreement.",
                2,
            ),
            "termination_for_convenience": _field(
                "Either party may terminate for convenience with 60 days' written notice.",
                "Either party may terminate this Agreement for convenience by giving the other party sixty (60) days' written notice.",
                2,
            ),
            "governing_law": _field(
                "New York",
                "This Agreement is governed by the laws of the State of New York, without regard to its conflict-of-laws principles.",
                2,
            ),
        },
    },
    {
        "filename": "02_cedar_peak_lumen.pdf",
        "title": "SOFTWARE SUBSCRIPTION TERMS",
        "style": {"title_size": 14, "accent": (0.35, 0.24, 0.12), "align": 1},
        "pages": [
            (
                "SOFTWARE SUBSCRIPTION TERMS\n"
                "These Software Subscription Terms (Terms) are entered into by Cedar Peak "
                "Software, Inc. (Provider) and Lumen Retail Group LLC (Subscriber). "
                "Provider and Subscriber may each be called a Party.\n\n"
                "A. SUBSCRIPTION. Provider grants Subscriber a limited, non-exclusive "
                "right to access the inventory planning platform for its internal "
                "business operations. Subscriber is responsible for its user accounts "
                "and for maintaining the confidentiality of login credentials.\n\n"
                "B. SUBSCRIPTION CHARGES. Subscriber will pay the annual subscription "
                "charge set out in the applicable order form. Provider may suspend "
                "access for an undisputed invoice that remains unpaid ten (10) days "
                "after written notice.\n\n"
                "C. START DATE. These Terms take effect on September 15, 2024."
            ),
            (
                "D. SUBSCRIPTION PERIOD. The subscription starts on the Start Date and "
                "continues through August 31, 2026 (the Initial Period). The parties "
                "may renew for additional one-year periods by signing an order form "
                "before the then-current period expires.\n\n"
                "E. SUPPORT. Provider will make commercially reasonable efforts to "
                "respond to support requests during its published business hours. "
                "Subscriber will provide information reasonably needed to investigate "
                "a reported issue.\n\n"
                "F. CONFIDENTIAL INFORMATION. A receiving party may use confidential "
                "information only to perform under these Terms and must protect it "
                "from unauthorized disclosure.\n\n"
                "The parties have caused these Terms to be accepted by their authorized "
                "representatives."
            ),
        ],
        "ground_truth": {
            "parties": _field(
                "Cedar Peak Software, Inc.; Lumen Retail Group LLC",
                "These Software Subscription Terms (Terms) are entered into by Cedar Peak Software, Inc. (Provider) and Lumen Retail Group LLC (Subscriber).",
                1,
            ),
            "effective_date": _field(
                "2024-09-15",
                "These Terms take effect on September 15, 2024.",
                1,
            ),
            "term": _field(
                "Through August 31, 2026; renewable for one-year periods.",
                "The subscription starts on the Start Date and continues through August 31, 2026 (the Initial Period).",
                2,
            ),
            "termination_for_convenience": _field(
                None, None, None, present=False
            ),
            "governing_law": _field(
                None,
                None,
                None,
                present=False,
            ),
        },
    },
    {
        "filename": "03_meridian_harborview.pdf",
        "title": "PROFESSIONAL SERVICES CONTRACT",
        "style": {"title_size": 15, "accent": (0.20, 0.39, 0.29), "align": 0},
        "pages": [
            (
                "PROFESSIONAL SERVICES CONTRACT\n"
                "This Professional Services Contract is between Meridian Clinical "
                "Systems, LLC (\"Meridian\") and Harborview Care Network, Inc. "
                "(\"Harborview\").\n\n"
                "1. PROJECT. Meridian will configure the appointment coordination "
                "module and provide implementation assistance to Harborview. The "
                "parties will jointly approve a project plan and identify the "
                "personnel who require access to the system.\n\n"
                "2. FEES. Harborview will pay the implementation fee and recurring "
                "charges in the statement of work. Charges are exclusive of applicable "
                "taxes. Each party will maintain complete records relating to amounts "
                "charged under this Contract.\n\n"
                "3. COMMENCEMENT. This Contract is effective as of January 15, 2025."
            ),
            (
                "4. DURATION. The Contract will remain in force for an initial period "
                "of one (1) year from the Commencement Date and will renew automatically "
                "for successive one-year periods unless either party gives notice of "
                "nonrenewal at least ninety (90) days before the current period ends.\n\n"
                "5. TERMINATION WITHOUT CAUSE. Either party may end this Contract "
                "without cause by providing thirty (30) days' prior written notice to "
                "the other party. A party may also terminate for a substantial breach "
                "if the breach is not corrected within thirty (30) days of notice.\n\n"
                "6. DATA HANDLING. Each party will use appropriate administrative and "
                "technical safeguards for information received from the other party. "
                "The parties will promptly cooperate regarding any confirmed incident.\n\n"
                "The parties' authorized representatives have signed this Contract."
            ),
        ],
        "ground_truth": {
            "parties": _field(
                "Meridian Clinical Systems, LLC; Harborview Care Network, Inc.",
                'This Professional Services Contract is between Meridian Clinical Systems, LLC ("Meridian") and Harborview Care Network, Inc. ("Harborview").',
                1,
            ),
            "effective_date": _field(
                "2025-01-15",
                "This Contract is effective as of January 15, 2025.",
                1,
            ),
            "term": _field(
                "One year, automatically renewing for successive one-year periods absent 90-day nonrenewal notice.",
                "The Contract will remain in force for an initial period of one (1) year from the Commencement Date and will renew automatically for successive one-year periods unless either party gives notice of nonrenewal at least ninety (90) days before the current period ends.",
                2,
            ),
            "termination_for_convenience": _field(
                "Either party may terminate without cause with 30 days' prior written notice.",
                "Either party may end this Contract without cause by providing thirty (30) days' prior written notice to the other party.",
                2,
            ),
            "governing_law": _field(None, None, None, present=False),
        },
    },
    {
        "filename": "04_atlas_vireo.pdf",
        "title": "SUPPLY AND PURCHASE AGREEMENT",
        "style": {"title_size": 15, "accent": (0.43, 0.19, 0.18), "align": 2},
        "pages": [
            (
                "SUPPLY AND PURCHASE AGREEMENT\n"
                "Supply and Purchase Agreement dated March 3, 2025, by Atlas Components "
                "Ltd. (Supplier) and Vireo Mobility, Inc. (Buyer).\n\n"
                "1 | PRODUCTS. Supplier shall manufacture and sell the electronic "
                "control units described in each purchase order accepted by Supplier. "
                "Buyer shall provide current specifications and reasonable forecasts. "
                "A purchase order does not amend this Agreement unless both parties "
                "expressly agree in a signed writing.\n\n"
                "2 | PRICE AND DELIVERY. Prices are stated in the applicable purchase "
                "order and include standard packaging. Delivery dates are estimates "
                "unless an order expressly identifies a date as firm. Risk of loss "
                "passes in accordance with the shipping term stated on the order.\n\n"
                "3 | COMMENCEMENT. This Agreement is effective on the date of the last "
                "signature below."
            ),
            (
                "4 | DURATION. The initial duration of this Agreement is three (3) "
                "years beginning on its effective date. It will thereafter continue "
                "for successive one-year renewal periods unless either party gives "
                "written notice of non-renewal at least ninety (90) days before the "
                "end of the then-current period.\n\n"
                "5 | ENDING THE AGREEMENT. Buyer may terminate this Agreement for "
                "convenience on one hundred twenty (120) days' written notice. Either "
                "party may terminate for an uncured material breach after thirty (30) "
                "days' written notice.\n\n"
                "6 | GOVERNING LAW. The laws of the Province of Ontario and the "
                "federal laws of Canada applicable therein govern this Agreement, "
                "excluding rules that would require another jurisdiction's laws.\n\n"
                "Each signatory confirms authority to execute this Agreement."
            ),
        ],
        "ground_truth": {
            "parties": _field(
                "Atlas Components Ltd.; Vireo Mobility, Inc.",
                "Supply and Purchase Agreement dated March 3, 2025, by Atlas Components Ltd. (Supplier) and Vireo Mobility, Inc. (Buyer).",
                1,
            ),
            "effective_date": _field(
                "Date of the last signature",
                "This Agreement is effective on the date of the last signature below.",
                1,
            ),
            "term": _field(
                "Three years, followed by successive one-year renewals absent 90-day non-renewal notice.",
                "The initial duration of this Agreement is three (3) years beginning on its effective date.",
                2,
            ),
            "termination_for_convenience": _field(
                "Buyer may terminate for convenience on 120 days' written notice.",
                "Buyer may terminate this Agreement for convenience on one hundred twenty (120) days' written notice.",
                2,
            ),
            "governing_law": _field(
                "Province of Ontario and applicable federal laws of Canada",
                "The laws of the Province of Ontario and the federal laws of Canada applicable therein govern this Agreement, excluding rules that would require another jurisdiction's laws.",
                2,
            ),
        },
    },
    {
        "filename": "05_summit_ember.pdf",
        "title": "BRAND STRATEGY SERVICES AGREEMENT",
        "style": {"title_size": 14, "accent": (0.34, 0.27, 0.46), "align": 1},
        "pages": [
            (
                "BRAND STRATEGY SERVICES AGREEMENT\n"
                "This Brand Strategy Services Agreement (Agreement) is between Summit "
                "Creative Studio LLC (Studio) and Ember Foods Corporation (Client).\n\n"
                "I. SCOPE. Studio will provide brand positioning, packaging design "
                "concepts, and campaign planning as described in the project brief. "
                "Client will give timely feedback and supply accurate product "
                "information. Deliverables are subject to Client's written approval.\n\n"
                "II. COMPENSATION. Client will pay the project fees in the attached "
                "schedule. Invoices are due within fifteen (15) days. Work requested "
                "outside the agreed scope may require a written change order.\n\n"
                "III. START OF SERVICES. This Agreement becomes effective on the date "
                "of the last signature."
            ),
            (
                "IV. ENGAGEMENT PERIOD. Services begin on the effective date and "
                "continue on a month-to-month basis until ended under this section. "
                "The parties may agree in writing to a fixed project end date.\n\n"
                "V. TERMINATION. Either party may terminate this Agreement without "
                "cause by giving forty-five (45) days' written notice. Client will pay "
                "for services performed and approved expenses incurred through the "
                "termination date.\n\n"
                "VI. OWNERSHIP AND CONFIDENTIALITY. Following full payment, Client "
                "will own final approved deliverables. Each party will keep the "
                "other's non-public business information confidential.\n\n"
                "VII. APPLICABLE LAW. This Agreement and any dispute arising from it "
                "are governed by the laws of the State of California, without regard "
                "to conflict-of-law rules.\n\n"
                "Each party has caused an authorized representative to sign below."
            ),
        ],
        "ground_truth": {
            "parties": _field(
                "Summit Creative Studio LLC; Ember Foods Corporation",
                "This Brand Strategy Services Agreement (Agreement) is between Summit Creative Studio LLC (Studio) and Ember Foods Corporation (Client).",
                1,
            ),
            "effective_date": _field(
                "Date of the last signature",
                "This Agreement becomes effective on the date of the last signature.",
                1,
            ),
            "term": _field(
                "Month-to-month until terminated; parties may agree to a fixed end date.",
                "Services begin on the effective date and continue on a month-to-month basis until ended under this section.",
                2,
            ),
            "termination_for_convenience": _field(
                "Either party may terminate without cause with 45 days' written notice.",
                "Either party may terminate this Agreement without cause by giving forty-five (45) days' written notice.",
                2,
            ),
            "governing_law": _field(
                "California",
                "This Agreement and any dispute arising from it are governed by the laws of the State of California, without regard to conflict-of-law rules.",
                2,
            ),
        },
    },
]


def _write_pdf(contract: dict[str, Any], path: Path) -> None:
    document = fitz.open()
    style = contract["style"]
    for page_number, page_text in enumerate(contract["pages"], start=1):
        page = document.new_page(width=612, height=792)
        page.draw_line(
            fitz.Point(54, 54),
            fitz.Point(558, 54),
            color=style["accent"],
            width=1.5,
        )
        page.insert_textbox(
            fitz.Rect(54, 66, 558, 108),
            contract["title"],
            fontsize=style["title_size"],
            fontname="hebo",
            color=style["accent"],
            align=style["align"],
        )
        remaining_space = page.insert_textbox(
            fitz.Rect(54, 122, 558, 718),
            page_text,
            fontsize=10.5,
            fontname="helv",
            lineheight=1.35,
            color=(0.12, 0.12, 0.12),
        )
        if remaining_space < 0:
            raise ValueError(
                f"Sample contract page {page_number} overflows its text area."
            )
        page.insert_text(
            fitz.Point(540, 758),
            f"{page_number} / 2",
            fontsize=8,
            fontname="helv",
            color=(0.45, 0.45, 0.45),
        )
    document.save(path)
    document.close()


def generate_samples() -> tuple[list[Path], list[Path]]:
    """Create five synthetic two-page contracts and their matching JSON labels."""
    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)
    pdf_paths: list[Path] = []
    json_paths: list[Path] = []

    for contract in CONTRACTS:
        pdf_path = CONTRACTS_DIR / contract["filename"]
        ground_truth_path = GROUND_TRUTH_DIR / f"{pdf_path.stem}.json"
        _write_pdf(contract, pdf_path)
        ground_truth_path.write_text(
            json.dumps(contract["ground_truth"], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        pdf_paths.append(pdf_path)
        json_paths.append(ground_truth_path)

    return pdf_paths, json_paths


if __name__ == "__main__":
    pdfs, labels = generate_samples()
    print(f"Generated {len(pdfs)} contracts and {len(labels)} ground-truth files.")
