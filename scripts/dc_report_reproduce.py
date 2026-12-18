"""Fetch the published report manifest's exact documents and verify their hashes.
The manifest preserves attachments, revisions, year-only dates and later FY2025 reports.
"""
import concurrent.futures, hashlib, json, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/new';RAW.mkdir(parents=True,exist_ok=True)
HEAD={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'}
def retrieve(r):
 p=RAW/r['raw_file']
 if not p.exists():
  req=urllib.request.Request(r.get('document_url',r['url']),headers=HEAD)
  content=urllib.request.urlopen(req,timeout=90).read()
  assert content.startswith(b'%PDF'),r['title']
  assert hashlib.sha256(content).hexdigest()==r['sha256'],f"Source changed: {r['title']}"
  p.write_bytes(content)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256'],f"Hash mismatch: {p.name}"
 return p.name
if __name__=='__main__':
 rs=json.loads((ROOT/'docs/data/dc-report-inventory.json').read_text())['reports']
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:results=list(ex.map(retrieve,rs))
 print('Verified',len(results),'manifest entries;',len({r['sha256'] for r in rs}),'distinct PDFs')
