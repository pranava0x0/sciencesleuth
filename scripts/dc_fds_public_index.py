"""Retrieve the public BEGA search form for named agencies and filing years.

This reads public filings only. It does not submit a disclosure or complaint,
request unavailable attachments, or infer a conflict from a name match.
Session cookies and request-verification tokens are never logged or exported.
"""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlencode, urljoin
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar
from datetime import datetime, timezone
import argparse
import hashlib
import json
import re
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw/new/history/dc-official-interests'
URL = 'https://efiler.bega.dc.gov/FDSSearch'


class Form(HTMLParser):
    def __init__(self):
        super().__init__(); self.hidden = {}; self.rows = []; self.row = None
        self.cell = None; self.link = None; self.table = False
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'input' and attrs.get('type') == 'hidden':
            self.hidden[attrs.get('name', '')] = attrs.get('value', '')
        if tag == 'table' and attrs.get('id') == 'tableSearchData': self.table = True
        if not self.table: return
        if tag == 'tr': self.row = {'cells': [], 'links': []}
        if tag in ('td', 'th'): self.cell = []
        if tag == 'a' and self.row is not None:
            self.row['links'].append(dict(url=urljoin(URL, attrs.get('href', '')),
                                          title=attrs.get('title', '')))
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            if self.row is not None: self.row['cells'].append(re.sub(r'\s+', ' ', ''.join(self.cell)).strip())
            self.cell = None
        if tag == 'tr' and self.row is not None:
            self.rows.append(self.row); self.row = None
        if tag == 'table': self.table = False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--agency', default='DCPS')
    parser.add_argument('--years', nargs='+', type=int, default=[2022, 2023, 2024, 2025])
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    headers = {'User-Agent': 'Mozilla/5.0'}
    records = []
    for year in args.years:
        response = opener.open(Request(URL, headers=headers), timeout=45).read().decode('utf-8-sig')
        form = Form(); form.feed(response)
        payload = dict(form.hidden, SearchType='1', Agency=args.agency,
                       Year=str(year), FilingStatus='Submitted')
        data = opener.open(Request(URL, data=urlencode(payload).encode(), headers={
            **headers, 'Content-Type': 'application/x-www-form-urlencoded', 'Referer': URL}),
            timeout=60).read()
        text = data.decode('utf-8-sig')
        result = Form(); result.feed(text)
        # Save useful public HTML without reusable request-verification tokens.
        clean = re.sub(r'<input\b[^>]*type="hidden"[^>]*>', '', text, flags=re.I)
        name = f'fds-{args.agency}-{year}'
        (OUT / (name + '.html')).write_text(clean)
        record = dict(source_url=URL, agency=args.agency, year=year,
                      search_type='DC Employee', status='Submitted',
                      retrieved_utc=datetime.now(timezone.utc).isoformat(),
                      original_response_sha256=hashlib.sha256(data).hexdigest(),
                      rows=result.rows)
        (OUT / (name + '.json')).write_text(json.dumps(record, indent=2) + '\n')
        records.append(record)
        print(args.agency, year, 'table rows', len(result.rows), flush=True)
        time.sleep(.7)
    print('Saved', len(records), 'public search results', flush=True)


if __name__ == '__main__': main()
