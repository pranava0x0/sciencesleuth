#!/usr/bin/env python3
"""Freeze primary DC court follow-up documents for the 2004 OHR audit.

Run with system python3 (PyMuPDF installed). --fetch downloads public PDFs.
The previously acquired files have a transport limitation recorded in the
manifest. New downloads use the canonical official host with TLS verification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/raw/new/history/astra-depth"
SOURCES = {
    "white-2011-testweb": "09-BG-1012_10-BG-795_MTD.PDF",
    "wilburn-testweb": "07-CV-287.PDF",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for stem, tail in SOURCES.items():
        url = "https://testweb.dccourts.gov/sites/default/files/pdf-opinions/" + tail
        canonical = url.replace("testweb.", "www.")
        path = OUT / (stem + ".pdf")
        if args.fetch:
            with urllib.request.urlopen(canonical, timeout=30) as response:
                body = response.read()
            if not body.startswith(b"%PDF"):
                raise ValueError(f"Not a PDF: {url}")
            path.write_bytes(body)
        body = path.read_bytes()
        assert body.startswith(b"%PDF")
        document = fitz.open(path)
        pages = [page.get_text() for page in document]
        (OUT / (stem + ".pages.json")).write_text(json.dumps(pages, indent=2))
        manifest.append({"file": str(path.relative_to(ROOT)), "url": canonical if args.fetch else url,
                         "canonical_url": canonical, "pages": len(pages),
                         "sha256": hashlib.sha256(body).hexdigest(),
                         "transport_limitation": None if args.fetch else "Official testweb hostname certificate mismatch; certificate verification disabled for initial public retrieval. Canonical host returned HTTP403. Subsequent fetches require verified TLS.",
                         "retrieved_utc_date": "2026-12-19"})
    (OUT / "court-source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
