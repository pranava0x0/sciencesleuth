"""Cache every notice linked from DCPS's archived sole-source index.

Proposed awards, emergency determinations and cancellations remain distinct.
The catalog is an acquisition inventory, not a compliance finding.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
import hashlib
import json
import re
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw/new/history/dcps-sole-source'
INDEX = 'https://dcps.dc.gov/page/archived-sole-source-postings-fy26-older'
lock = threading.Lock()
last_request = 0.0


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []; self.current = None
    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.current = [dict(attrs).get('href', ''), []]
    def handle_data(self, text):
        if self.current is not None: self.current[1].append(text)
    def handle_endtag(self, tag):
        if tag == 'a' and self.current is not None:
            url, bits = self.current
            self.links.append((url, re.sub(r'\s+', ' ', ''.join(bits)).strip()))
            self.current = None


def get(url):
    global last_request
    with lock:
        delay = .4 - (time.monotonic() - last_request)
        if delay > 0: time.sleep(delay)
        last_request = time.monotonic()
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=45) as response:
        return response.read()


def acquire(url, suffix):
    file = OUT / (hashlib.sha256(url.encode()).hexdigest()[:16] + suffix)
    try:
        if not file.exists(): file.write_bytes(get(url))
        data = file.read_bytes()
        if suffix == '.pdf' and not data.startswith(b'%PDF'): raise ValueError('Not a PDF')
        return dict(url=url, file=str(file.relative_to(ROOT)), bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(), status='downloaded')
    except Exception as exc:
        return dict(url=url, status='failed', error=str(exc))


def notice(url, title):
    row = acquire(url, '.html'); row['title'] = title
    if row['status'] == 'downloaded':
        parser = Links(); parser.feed((ROOT / row['file']).read_text())
        row['attachments'] = [dict(url=urljoin(url, link), title=label)
                              for link, label in parser.links
                              if urlparse(link).path.lower().endswith(('.pdf', '.docx', '.xlsx', '.doc', '.xls'))]
    return row


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    index = acquire(INDEX, '.html')
    if index['status'] != 'downloaded': raise RuntimeError(index)
    parser = Links(); parser.feed((ROOT / index['file']).read_text())
    links = {urljoin(INDEX, url): title for url, title in parser.links
             if re.search(r'D\s*&\s*F|Determination\s+and\s+Findings', title, re.I)}
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(notice, url, title) for url, title in links.items()]):
            rows.append(future.result())
    rows.sort(key=lambda row: row['url'])
    (OUT / 'notices.json').write_text(json.dumps(dict(index=index, notices=rows), indent=2) + '\n')
    attachments = {a['url'] for row in rows for a in row.get('attachments', [])}
    documents = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(acquire, url, Path(urlparse(url).path).suffix.lower())
                                    for url in sorted(attachments)]):
            documents.append(future.result())
            if len(documents) % 20 == 0: print('Attachments', len(documents), '/', len(attachments), flush=True)
    result = dict(fetched_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Every D&F notice linked from the archived DCPS sole-source index.',
                  index=index, notices=len(rows), documents=sorted(documents, key=lambda row: row['url']))
    (OUT / 'documents.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'notices': len(rows), 'attachments': len(documents),
                      'failed': sum(row['status'] != 'downloaded' for row in documents)}), flush=True)


if __name__ == '__main__': main()
