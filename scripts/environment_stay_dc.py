#!/usr/bin/env python3
"""Reproduce STAY DC source acquisition and bounded payment-status reconciliation.

Only public aggregate records are used. No applicant identities or presumed
cross-year transaction matches. Requires PyMuPDF; all HTTPS verifies TLS.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/new/history/astra-depth"
BASE = "https://cfo.dc.gov/sites/default/files/dc/sites/ocfo/publication/attachments/"
TAILS = {
    2021: "DC%20UG%20FS%202021.pdf",
    2022: "DC%20Government%20-%20UG%20S22.pdf",
    2023: "DC%20UG%20Single%20Audit%20FY%202023.pdf",
    2024: "FY%202024%20Single-Audit%20of%20Federal%20Awards%20Programs.pdf",
    2025: "DC%20UG%20FS%202025.pdf",
}
OIG_URL = "https://www.oig.dc.gov/sites/default/files/Reports/Closeout%20Letter%20-%20District%20Contracted%20Services%20-%20%28TIG%20Sig%29%20-%20signed.pdf"


def acquire(path, url, fetch):
    if fetch:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/pdf"})
        with urllib.request.urlopen(request, timeout=45) as response:
            body = response.read()
        if not body.startswith(b"%PDF"):
            raise ValueError(f"Not a PDF: {url}")
        path.write_bytes(body)
    body = path.read_bytes()
    assert body.startswith(b"%PDF")
    pages = [page.get_text() for page in fitz.open(path)]
    path.with_suffix(".pages.json").write_text(json.dumps(pages, indent=2))
    return pages, {"url": url, "file": str(path.relative_to(ROOT)),
                   "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                   "pages": len(pages), "transport": "HTTPS with certificate verification"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pages, manifest = {}, []
    for year, tail in TAILS.items():
        pages[year], info = acquire(OUT / f"dc-single-audit-{year}.pdf", BASE + tail, args.fetch)
        manifest.append(info)
    oig_path = ROOT / "data/raw/new/history/report-f0d0860221b600b0.pdf"
    oig_pages, info = acquire(oig_path, OIG_URL, args.fetch or not oig_path.exists())
    manifest.append(info)

    # Checks anchor hand transcription to original native text, not search snippets.
    checks = []
    for year, page, expected in [(2021, 59, "$27,564"), (2021, 60, "$15,900"),
                                 (2022, 63, "$315,572"), (2022, 64, "$319,764"),
                                 (2022, 64, "$4,192"), (2022, 64, "Local funds"),
                                 (2023, 76, "$7,165"), (2024, 142, "2023-010"),
                                 (2024, 142, "Corrected."), (2025, 120, "2024-004")]:
        ok = expected in pages[year][page - 1]
        assert ok, (year, page, expected)
        checks.append({"year": year, "pdf_page": page, "expected": expected, "passed": ok})
    for expected in ["$2,681,278.32", "$2,310,218.82", "$371,059.50", "$111,341.07", "$259,718.43", "$136,892.00"]:
        assert expected in oig_pages[5]

    d = Decimal
    assert d("2681278.32") - d("2310218.82") == d("371059.50")
    assert d("371059.50") - d("111341.07") == d("259718.43")
    assert d("315572") + d("4192") == d("319764")
    result = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "scope": "Aggregate historical audit findings and reported responses through the FY 2025 Single Audit, published August 24, 2026; no payment-level recovery ledger obtained.",
        "reproduce": "python3 scripts/environment_stay_dc.py (add --fetch to reacquire official PDFs with verified TLS)",
        "sources": manifest,
        "checks": checks,
        "historical_2021_duplicate_payments": {
            "source_pdf_page": 6, "source": OIG_URL,
            "memo_date": "2021-11-18", "balance_as_of": "October 2021 as stated in source",
            "issued_count": 342, "issued_usd": "2681278.32",
            "cancelled_before_cashing_count": 285, "cancelled_before_cashing_usd": "2310218.82",
            "not_stopped_count": 57, "not_stopped_usd": "371059.50",
            "recovered_usd": "111341.07", "unrecovered_at_snapshot_usd": "259718.43",
            "current_unrecovered_usd": None,
        },
        "historical_2021_wrong_recipient_payments": {
            "source_pdf_page": 6, "source": OIG_URL,
            "not_stopped_count": 15, "unrecovered_at_snapshot_usd": "136892.00",
            "current_unrecovered_usd": None,
        },
        "oig_internal_arithmetic_note": {
            "page_7_reported_total_usd": "396614.40",
            "page_6_components_sum_usd": str(d("259718.43") + d("136892.00")),
            "difference_usd": str(d("396614.40") - d("259718.43") - d("136892.00")),
            "interpretation": "Small unresolved printed discrepancy; not evidence of missing money or misconduct. Use attributed approximate $396,600, or individual components, if needed.",
        },
        "fy2022_payment_errors": {
            "finding": "2022-004", "pdf_pages": [63, 64, 127, 159],
            "known_unrecovered_errors_at_audit_usd": "315572",
            "separate_sample_improper_payments_usd": "4192",
            "finding_questioned_costs_usd": "319764",
            "agency_review_population_usd_rounded": "120100000",
            "agency_review_date": "January 2023",
            "planned_action": "Reclass identified erroneous payments from federal ERA to local funds by September 30, 2023; request return of four separate sampled payments.",
            "completed_reclassification_verified": False,
            "current_unrecovered_usd": None,
            "subsequent_refund_receipts_found": False,
            "do_not_add_to_2021_cohorts": "No payment identifiers or cross-period overlap reconciliation available.",
        },
        "eligibility_finding_lineage": [
            {"fiscal_year": 2021, "finding": "2021-004", "pdf_pages": [58, 59, 60, 61],
             "questioned_costs_usd": "27564", "qualification": "Mixed sample eligibility/documentation issues. $15,900 refund requested and promised; receipt not established."},
            {"fiscal_year": 2022, "finding": "2022-004", "predecessor": "2021-004", "pdf_pages": [62, 63, 64, 127],
             "questioned_costs_usd": "319764", "qualification": "Includes separate $315,572 payment-error population and $4,192 sampled differences."},
            {"fiscal_year": 2023, "finding": "2023-010", "predecessor": "2022-004", "pdf_pages": [75, 76, 77, 142],
             "questioned_costs_usd": "7165", "qualification": "New sample largely FRSP documentation; DHS disputes that household assistance was ineligible. No recovery ledger for prior $315,572."},
            {"fiscal_year": 2024, "finding": "2023-010", "pdf_pages": [142], "management_prior_findings_status": "Corrected",
             "qualification": "Status does not identify a refund or settled balance for the FY2022 payment errors."},
            {"fiscal_year": 2025, "finding": None, "qualification": "No 2022-004/2023-010 entry or $315,572 receipt identified. Separate ERA reporting finding 2024-004 marked Corrected at PDF page 120."},
        ],
        "exclusions": ["No resident identities", "No presumption of recipient or vendor wrongdoing", "No cross-year loss total", "No inference that accounting reclassification returns cash", "No assumption that an omitted or corrected finding proves repayment"],
    }
    # Inventory is a reproducible coverage check, not proof of repayment absence.
    result["later_document_search"] = {
        str(year): {term: [i + 1 for i, text in enumerate(pages[year]) if term.lower() in text.lower()]
                    for term in ["315,572", "315.6", "STAY DC", "2022-004", "2023-010"]}
        for year in [2023, 2024, 2025]
    }
    for row in result["eligibility_finding_lineage"]:
        source = manifest[row["fiscal_year"] - 2021]
        row["source_url"] = source["url"]
        row["source_sha256"] = source["sha256"]
        row["source_file"] = source["file"]
    (OUT / "stay-dc-reconciliation.json").write_text(json.dumps(result, indent=2) + "\n")
    (ROOT / "docs/data/dc-stay-followup.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"sources": len(manifest), "source_checks_passed": len(checks),
                      "current_recovery_status": "Not established by retrieved sources",
                      "output": str((OUT / "stay-dc-reconciliation.json").relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
