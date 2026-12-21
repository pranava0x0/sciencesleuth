"""Download Washington "Agency Contracts" fiscal years 2022-2025 from data.wa.gov (Socrata, no key needed).

    SLEUTH_RAW=/path/to/data/raw/new python3 scripts/wa_sole_source_fetch.py

Writes fy2022.csv ... fy2025.csv and manifest.json (URL, row count, SHA-256, retrieval time)
to $SLEUTH_RAW/washington/. The files are large (about 130 MB together) and stay outside the
repository. scripts/wa_sole_source.py --freeze reads them. Python standard library only.
"""
import csv
import datetime
import hashlib
import io
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new'))
OUT = RAW / 'washington'
HOST = 'https://data.wa.gov'
DATASETS = {2022: 'pwse-3zea', 2023: 'mz6y-pfem', 2024: 's8d5-pj78', 2025: '6fx9-ncas'}
PAGE = 50_000
HEAD = {'User-Agent': 'Mozilla/5.0 (science-sleuth public-records check)'}


def get(url):
    for attempt in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=180).read()
        except Exception:
            if attempt == 3:
                raise
            time.sleep(4 * (attempt + 1))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    for fy, ident in DATASETS.items():
        path = OUT / f'fy{fy}.csv'
        meta = json.loads(get(f'{HOST}/api/views/{ident}.json'))
        expected = int(json.loads(get(f'{HOST}/resource/{ident}.json?$select=count(*)'))[0]['count'])
        if not path.exists():
            # Page by internal row id so the pages never overlap.
            chunks, header, offset = [], None, 0
            while offset < expected:
                text = get(f'{HOST}/resource/{ident}.csv?$limit={PAGE}&$offset={offset}&$order=:id').decode('utf-8')
                lines = list(csv.reader(io.StringIO(text)))
                header = header or lines[0]
                chunks += lines[1:]
                offset += PAGE
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator='\n', quoting=csv.QUOTE_ALL)
            w.writerow(header)
            w.writerows(chunks)
            path.write_text(buf.getvalue(), encoding='utf-8')
        n = sum(1 for _ in csv.DictReader(open(path, encoding='utf-8')))
        assert n == expected, (fy, n, expected)
        manifest.append(dict(fiscal_year=fy, dataset=ident, name=meta['name'], url=f'{HOST}/d/{ident}', api=f'{HOST}/resource/{ident}.csv',
                             rows=n, rows_updated_utc=datetime.datetime.fromtimestamp(meta.get('rowsUpdatedAt', 0), datetime.timezone.utc).strftime('%Y-%m-%d'),
                             file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        print(fy, ident, n)
    (OUT / 'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'), datasets=manifest), indent=1) + '\n')


if __name__ == '__main__':
    main()
