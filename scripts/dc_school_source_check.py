"""Save source documents unchanged, then extract their text separately. No OCR or installation.
Usage: python3 scripts/dc_school_source_check.py
The resulting source-audit/ directory is archived by the manually dispatched workflow.
"""
import hashlib
import json
import shutil
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("source-audit") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
SOURCES = [
  {
    "name": "laser-2023-agreement",
    "url": "https://contracts.ocp.dc.gov/contracts/attachments/Q1cxMDc4NDnCpkJhc2UgUGVyaW9kwqZ7ODU2RkMxNjAtNDcyMy00NjVGLThBMDEtMkI2OTBCMzk1MTQyfQ%3D%3D",
    "pages": [
      1,
      2,
      3
    ]
  },
  {
    "name": "2025-student-staff",
    "url": "https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-C-0142%20MVS.pdf",
    "pages": [
      1,
      3,
      5,
      8,
      9,
      11
    ]
  },
  {
    "name": "2025-dunbar",
    "url": "https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-T-0233_Task%20Order_Dunbar%20HS_MVS_Fully%20Executed.pdf",
    "pages": [
      1,
      3,
      5,
      8,
      9,
      11
    ]
  },
  {
    "name": "2024-emergency",
    "url": "https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2024-E-0478_MVS_Contract.pdf",
    "pages": [
      1,
      3,
      5,
      8,
      9,
      11
    ]
  },
  {
    "name": "phelps-2018-order-report",
    "url": "https://ocp.dc.gov/sites/default/files/dc/sites/ocp/publication/attachments/Report%20of%20Contracting%20Activity%20-%20Part%20II%20PO%20Report%20-%20January%2015%202019.REV__0.pdf",
    "pages": [
      413
    ]
  },
  {
    "name": "procurement-procedures-manual",
    "url": "https://www.governmentattic.org/60docs/GovDCppmUndate.pdf",
    "pages": [
      25,
      40
    ]
  }
]
def sha(data):
    return hashlib.sha256(data).hexdigest()

def fetch(name, url, payload=None, pages=()):
    record = dict(name=name, source_url=url, retrieved_utc=datetime.now(timezone.utc).isoformat(), ocr=False, request_payload=payload)
    try:
        body = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(url, data=body, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=25) as response:
            data = response.read(60_000_001)
            if len(data) > 60_000_000:
                raise ValueError("Document exceeds 60 MB capture limit")
            record.update(final_url=response.url, status=response.status, content_type=response.headers.get("Content-Type"))
        ext = ".pdf" if data.startswith(b"%PDF") else ".json" if data[:1] in (b"{", b"[") else ".html"
        path = ROOT / "original" / (name + ext)
        path.write_bytes(data)  # Preserve original bytes before any extraction.
        record.update(original=str(path.relative_to(ROOT)), original_sha256=sha(data), bytes=len(data))
        if pages and ext != ".pdf":
            record["error"] = "Expected PDF; saved response bytes for diagnosis"
        if ext == ".pdf":
            if not shutil.which("pdftotext"):
                record["extraction_status"] = "not run: pdftotext unavailable; original retained"
            else:
                textpath = ROOT / "extracted" / (name + ".txt")
                result = subprocess.run(["pdftotext", "-layout", str(path), str(textpath)], capture_output=True, text=True, timeout=90)
                record["extraction_command"] = "pdftotext -layout"
                record["extraction_exit"] = result.returncode
                record["engine_version"] = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True).stderr.strip()
                if result.returncode == 0 and textpath.exists():
                    text = textpath.read_text()
                    record.update(extracted=str(textpath.relative_to(ROOT)), extracted_sha256=sha(textpath.read_bytes()), page_breaks=text.count("\f"))
                    record["extraction_status"] = "text layer extracted; not OCR" if len(text.strip()) >= 50 else "no usable text; OCR not run"
                    chunks = text.split("\f")
                    for p in pages:
                        if p <= len(chunks):
                            print("SOURCE_PAGE " + json.dumps(dict(name=name, page=p, text=chunks[p-1][:11000])))
                if result.returncode:
                    record["extraction_status"] = "failed; output is not validated text"
                    record["extraction_error"] = result.stderr[:1000]
        elif ext == ".json":
            obj = json.loads(data)
            if "search" in name:
                rows = obj.get("results") if isinstance(obj, dict) else None
                record["result_count"] = len(rows) if isinstance(rows, list) else None
                print("SOURCE_QUERY " + json.dumps(dict(name=name, response=obj))[:14000])
            else:
                print("SOURCE_QUERY " + json.dumps(dict(name=name, response=obj))[:14000])
    except Exception as exc:
        record["error"] = str(exc)
    return record

def main():
    (ROOT / "original").mkdir(parents=True, exist_ok=True)
    (ROOT / "extracted").mkdir(exist_ok=True)
    records = []
    def save(record):
        records.append(record)
        (ROOT / "manifest.json").write_text(json.dumps(records, indent=2) + "\n")
        print("SOURCE_STATUS " + json.dumps(record))
    for item in SOURCES:
        save(fetch(item["name"], item["url"], pages=item["pages"]))
    for number in ["C1652", "C1652-V5"]:
        save(fetch("search-" + number, "https://contracts.ocp.dc.gov/api/contracts/search",
                   {"FilterBy": [{"name": "ContractNumber", "value": number}], "OrderBy": []}))
    (ROOT / "README.txt").write_text(
        "Original source bytes are in original/. Separate text-layer extraction is in extracted/.\n"
        "No OCR was run. Empty or failed extraction must not be treated as an empty document.\n"
        "manifest.json records retrieval failures, URLs, SHA-256 hashes and extraction metadata.\n"
        "These files are evidence captures, not a finding that a purchase was improper.\n")
    required = records[:5]
    if any(r.get("error") or r.get("extraction_status") != "text layer extracted; not OCR" for r in required):
        raise SystemExit("Required source capture or text extraction incomplete; inspect preserved manifest")

if __name__ == "__main__":
    main()
