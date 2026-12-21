"""Capture public delivery-source candidates before extraction. No authenticated records."""
import contextlib
import io
import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin
import dc_school_source_check as capture

SOURCES = [
    ("bulk-delivery-terms", "https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-C-0142%20MVS.pdf", [7,8,11,14]),
    ("dcps-2026-oversight", "https://dccouncil.gov/wp-content/uploads/2026/03/26.02.13-DCPS-Reponses-to-Preliminary-POH-Questions-1.pdf", [17,108]),
    ("award-page", "https://dcps.dc.gov/page/gaga-2025-c-0142-mvs-inc-student-and-staff-devices", []),
    ("vendor-public-portal", "https://vendorportal.dc.gov/", []),
]
def complete(record, pages):
    return not record.get("error") and (not pages or (bool(record.get("extracted")) and not record.get("extraction_error")))

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.urls=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href")
            if href:self.urls.append(href)
def main():
    (capture.ROOT/"original").mkdir(parents=True,exist_ok=True)
    (capture.ROOT/"extracted").mkdir(exist_ok=True)
    records=[]
    for name,url,pages in SOURCES:
        with contextlib.redirect_stdout(io.StringIO()):
            record=capture.fetch(name,url,pages=pages)
        record["inspection_complete"]=complete(record,pages)
        records.append(record)
        (capture.ROOT/"manifest.json").write_text(json.dumps(records,indent=2)+"\n")
        print("DELIVERY_CAPTURE "+json.dumps({k:record[k] for k in ("name","source_url","status","error","original_sha256","extraction_status","extraction_error") if k in record}))
        if record.get("extracted"):
            text=(capture.ROOT/record["extracted"]).read_text()
            # Publish only the record-location scan; full extracts stay in the archive.
            ids=("PO726151","VOO94780","VOO94783","GAGA-2025-C-0142","14,576")
            print("DELIVERY_INDEX "+json.dumps({"name":name,"identifiers":{x:text.count(x) for x in ids},"pages":len(text.rstrip("\f").split("\f"))}))
        elif record.get("original") and record["original"].endswith(".html"):
            parser=Links();parser.feed((capture.ROOT/record["original"]).read_text(errors="replace"))
            links=[urljoin(url,x) for x in parser.urls if re.search(r"invoice|receipt|receiv|attachment|\.pdf",x,re.I)]
            print("DELIVERY_LINKS "+json.dumps({"name":name,"links":links[:30]}))
    if any(not r["inspection_complete"] for r in records):raise SystemExit("One or more public-source captures failed; diagnostics preserved")
if __name__=="__main__":main()
