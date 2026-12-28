"""Fetch city payment records for year-end purchase orders of the three agencies studied in dc-year-end.

    python3 scripts/dc_year_end_fetch.py

Writes one response per purchase order under $SLEUTH_RAW/yearend/ and a manifest. Orders are
the first orders (no revision suffix) placed 17-30 September in fiscal years 2023-2025 by the
focus agencies (FEMS, DGS, OCTO), plus as many evenly spaced other first orders of each for comparison.
Existing files are not fetched again. Python standard library only.
"""
import datetime
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dc_year_end as ye

URL = 'https://contracts.ocp.dc.gov/api/payments/search'
HEAD = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Content-Type': 'application/json'}


def fetch(po):
    body = json.dumps({'FilterBy': [{'name': 'PONumber', 'value': po}], 'OrderBy': []}).encode()
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(URL, data=body, headers=HEAD), timeout=90).read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def main():
    out = ye.RAW / 'yearend'
    out.mkdir(parents=True, exist_ok=True)
    pos = [r['PONUMBER'] for r in ye.payment_targets(ye.load_orders())]
    manifest = []
    for po in pos:
        p = out / f'{po}.json'
        if not p.exists():
            p.write_bytes(fetch(po))
            time.sleep(0.25)
        manifest.append(dict(po=po, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    # One supplier-wide search, for the FEMS order whose title says "URGENT FY24 YEAR END" and that has no payment under its own number.
    p = out / f'supplier-{ye.EXAMPLE_SUPPLIER_SLUG}.json'
    if not p.exists():
        body = json.dumps({'FilterBy': [{'name': 'Supplier', 'value': ye.EXAMPLE_SUPPLIER}], 'OrderBy': []}).encode()
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, data=body, headers=HEAD), timeout=90).read())
    manifest.append(dict(supplier=ye.EXAMPLE_SUPPLIER, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    (out / 'manifest.json').write_text(json.dumps(dict(
        retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), url=URL, orders=len(pos), records=manifest), indent=1))
    print('orders', len(pos))


if __name__ == '__main__':
    main()
