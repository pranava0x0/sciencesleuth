"""Save source documents unchanged, then extract text or OCR into separate files.
Usage: python3 scripts/dc_school_source_check.py
The resulting source-audit/ directory is archived by the manually dispatched workflow.
"""
import hashlib
import json
import re
import shutil
import subprocess
import urllib.request
import urllib.parse
import base64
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
  },
  {
    "name": "dell-west-chester-2025-quote",
    "url": "https://www.westchesteroh.org/home/showpublisheddocument/15095/638942325912170000",
    "pages": [
      84,
      85
    ]
  },
  {
    "name": "dell-csuci-2025-quote",
    "url": "https://www.csuci.edu/its/compquotes/documents/20251211-p2425h.pdf",
    "pages": [
      1,
      2
    ]
  },
  {
    "name": "linked-school-orders-live",
    "url": "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16/query?where=PONUMBER%20IN%20('PO722484'%2C'PO722485'%2C'PO722492'%2C'PO712860'%2C'PO712808')&outFields=PONUMBER,POTOTAL,POTITLE,CONTRACTNUMBER,AGENCY_ACRONYM,SUPPLIER,ORDEREDDATE&f=pjson",
    "pages": []
  },
  {
    "name": "dell-williamson-2025-quote",
    "url": "https://public.destinyhosted.com/wilcodocs/2025/COM/20251125_1944/38619_Dell_Q-3000195743414.1_FY26_Bulk_order_1_Redacted.pdf",
    "pages": [
      1,
      2,
      11
    ]
  },
  {
    "name": "dell-weatherford-2025-quote",
    "url": "https://wc.edu/about/administration-departments/board-of-trustees/files/FInal%20Board%20Packet%20May%202025.pdf",
    "pages": [
      12,
      13
    ]
  }
]
def sha(data):
    return hashlib.sha256(data).hexdigest()

def needs_ocr(text):
    """A substantial text layer can still be corrupt: unexpected control bytes
    in an otherwise long extraction require OCR, while normal whitespace does not.
    Keep the native extraction unchanged for comparison."""
    return len(text.strip()) < 50 or sum(ord(c)<32 and c not in "\n\r\t\f" for c in text)>10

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
                    record.update(extracted=str(textpath.relative_to(ROOT)), extracted_sha256=sha(textpath.read_bytes()), native_text=str(textpath.relative_to(ROOT)), native_text_sha256=sha(textpath.read_bytes()), page_breaks=text.count("\f"))
                    record["extraction_status"] = "text layer extracted; not OCR" if len(text.strip()) >= 50 else "no usable text; OCR not run"
                    if needs_ocr(text):
                        if not shutil.which("tesseract"):
                            record["extraction_error"] = "OCR required but tesseract unavailable"
                        else:
                            folder = ROOT / "ocr" / name
                            folder.mkdir(parents=True)
                            subprocess.run(["pdftoppm", "-r", "150", "-png", str(path), str(folder / "page")],
                                           check=True, capture_output=True, timeout=180)
                            images = sorted(folder.glob("page-*.png"))
                            output = []
                            record.update(ocr=True, ocr_dpi=150, ocr_language="eng",
                                          ocr_engine=subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.splitlines()[0])
                            record["ocr_pages"] = []
                            for image in images:
                                destination = image.with_suffix("")
                                subprocess.run(["tesseract", str(image), str(destination), "-l", "eng"],
                                               check=True, capture_output=True, timeout=45)
                                page_text = destination.with_suffix(".txt")
                                output.append(page_text.read_text())
                                record["ocr_pages"].append(dict(image=str(image.relative_to(ROOT)), image_sha256=sha(image.read_bytes()),
                                                                 text=str(page_text.relative_to(ROOT)), text_sha256=sha(page_text.read_bytes())))
                            text = "\f".join(output)
                            textpath = folder / "combined.txt"
                            textpath.write_text(text)
                            record.update(extracted=str(textpath.relative_to(ROOT)), extracted_sha256=sha(textpath.read_bytes()),
                                          extraction_status="OCR extracted; needs page-image verification", page_breaks=len(images))
                            if sha(path.read_bytes()) != record["original_sha256"]:
                                raise ValueError("Original PDF changed during OCR")
                    chunks = text.split("\f")
                    for p in pages:
                        if p <= len(chunks):
                            print("SOURCE_PAGE " + json.dumps(dict(name=name, page=p, text=chunks[p-1][:11000])))
                    for index, chunk in enumerate(chunks):
                        if name == "laser-2023-agreement" and re.search(r"quotations|ordering clause|minimum order|ceiling", chunk, re.I):
                            print("SOURCE_CLAUSE " + json.dumps(dict(name=name, page=index + 1, text=chunk[:9000])))
                if result.returncode:
                    record["extraction_status"] = "failed; output is not validated text"
                    record["extraction_error"] = result.stderr[:1000]
        elif ext == ".json":
            obj = json.loads(data)
            if "search" in name:
                rows = obj.get("results") if isinstance(obj, dict) else None
                record["result_count"] = len(rows) if isinstance(rows, list) else None
                print("SOURCE_QUERY " + json.dumps(dict(name=name, response=obj if name != "supplier-directory" else {"count": len(obj)}))[:14000])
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
    # Search the supplier's complete catalogue as well as the order's reference.
    save(fetch("supplier-directory", "https://contracts.ocp.dc.gov/api/contracts/suppliers"))
    directory = ROOT / "original/supplier-directory.json"
    if directory.exists():
        names = json.loads(directory.read_text())
        if isinstance(names, list):
            for index, name in enumerate([n for n in names if isinstance(n, str) and "LASER ART" in n.upper()][:4]):
                key = "search-laser-supplier-" + str(index)
                save(fetch(key, "https://contracts.ocp.dc.gov/api/contracts/search",
                           {"FilterBy": [{"name": "Supplier", "value": name}], "OrderBy": []}))
                saved = ROOT / "original" / (key + ".json")
                if saved.exists():
                    result = json.loads(saved.read_text())
                    rows = result.get("results", [])
                    print("SUPPLIER_CONTRACTS " + json.dumps([{"number": r.get("contractNumber"), "start": r.get("startDate"), "end": r.get("endDate"), "id": r.get("id"), "title": r.get("title")} for r in rows]))
                    for count, row in enumerate(rows[:12]):
                        if not re.search(r"/20(?:1\d|2[0-2])$", row.get("startDate") or ""):
                            continue
                        detailkey = "laser-prior-detail-" + str(index) + "-" + str(count)
                        save(fetch(detailkey, "https://contracts.ocp.dc.gov/api/contracts/details?id=" + urllib.parse.quote(row["id"])))
    # The two cited OCR pages are also emitted as images for visual verification.
    for number in [2, 3]:
        candidates = sorted((ROOT / "ocr/laser-2023-agreement").glob("page-*.png"))
        if len(candidates) >= number:
            encoded = base64.b64encode(candidates[number - 1].read_bytes()).decode()
            for offset in range(0, len(encoded), 16000):
                print("OCR_IMAGE " + str(number) + " " + str(offset) + " " + encoded[offset:offset + 16000])
    (ROOT / "README.txt").write_text(
        "Original source bytes are in original/. Separate text-layer extraction is in extracted/.\n"
        "Text-layer extraction is attempted first. OCR page images and separate text are saved under ocr/ when needed.\n"
        "manifest.json records retrieval failures, URLs, SHA-256 hashes and extraction metadata.\n"
        "These files are evidence captures, not a finding that a purchase was improper.\n")
    required = records[:5]
    if any(r.get("error") or r.get("extraction_status") not in ("text layer extracted; not OCR", "OCR extracted; needs page-image verification") for r in required):
        raise SystemExit("Required source capture or text extraction incomplete; inspect preserved manifest")

if __name__ == "__main__":
    main()
