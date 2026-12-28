"""Fetch the rule text and payment records used by the $100,000 small-purchase page.

Saves every response under $SLEUTH_RAW/hundredk/ (default data/raw/new/hundredk/) and
writes manifest.json with the URL, request body and SHA-256 of each file.
Needs the unfiltered purchase-order download (dc-all-2022.json ... dc-all-2025.json).
Python standard library only.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new'))
OUT = RAW / 'hundredk'
HEAD = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json', 'Content-Type': 'application/json'}
API = 'https://contracts.ocp.dc.gov/api/'
CODE = 'https://code.dccouncil.gov/us/dc/council/code/sections/'
NONE = {'', 'N/A', 'NA', 'NONE', 'TBD', 'N/S', 'NTP', 'SMALL PURCHASE', 'N\\A', '-', 'NOT APPLICABLE'}
EXAMPLE_VENDORS = ['CITYBRIDGE EDUCATION', 'CitySchools Collaborative', 'ASSOCIATION OF PUBLIC SAFETY']
manifest = []


def fetch(url, payload=None):
    req = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(), headers=HEAD)
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=90).read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def save(name, url, payload=None):
    p = OUT / name
    if not p.exists():
        p.write_bytes(fetch(url, payload))
        time.sleep(.3)
    manifest.append(dict(file=name, url=url, payload=payload, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    return p


def live_orders():
    v = {}
    for y in range(2022, 2026):
        for r in json.loads((RAW / f'dc-all-{y}.json').read_text()):
            k = (r['PONUMBER'] or '').strip()
            if k and (k not in v or (r['AGENCY_ACRONYM'] and not v[k]['AGENCY_ACRONYM'])):
                v[k] = r
    return [r for r in v.values() if r['POTOTAL'] > 0 and r['STATUS'].lower() not in ('cancelled', 'canceled')]


def repeat_groups(rows):
    """Same supplier, agency and fiscal year, two or more orders of $99,000-$99,999.99, contract field empty or N/A."""
    g = defaultdict(list)
    for r in rows:
        if 99_000 <= r['POTOTAL'] < 100_000 and (r['CONTRACTNUMBER'] or '').strip().upper() in NONE:
            g[(r['SUPPLIER'].strip(), r['AGENCY_NAME'], r['FISCALYEAR'])].append(r)
    return [v for v in g.values() if len(v) >= 2 and sum(r['POTOTAL'] for r in v) > 100_000]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    save('2-354.07.html', CODE + '2-354.07')
    save('2-354.02.html', CODE + '2-354.02')
    save('2-354.01.html', CODE + '2-354.01')
    save('dcmr-27-1800.html', 'https://dcregs.dc.gov/Common/DCMR/SectionList.aspx?SectionNumber=27-1800')
    pos = sorted({re.split(r'-V\d+$', r['PONUMBER'])[0] for g in repeat_groups(live_orders()) for r in g})
    for po in pos:
        save(f'payments-{po}.json', API + 'payments/search', {'FilterBy': [{'name': 'PONumber', 'value': po}], 'OrderBy': []})
    for v in EXAMPLE_VENDORS:
        slug = re.sub(r'[^a-z0-9]+', '-', v.lower()).strip('-')
        save(f'payments-supplier-{slug}.json', API + 'payments/search', {'FilterBy': [{'name': 'Supplier', 'value': v}], 'OrderBy': []})
        save(f'contracts-supplier-{slug}.json', API + 'contracts/search', {'FilterBy': [{'name': 'Supplier', 'value': v}], 'OrderBy': []})
    when = max(datetime.fromtimestamp((OUT / m['file']).stat().st_mtime, timezone.utc) for m in manifest)
    (OUT / 'manifest.json').write_text(json.dumps(dict(retrieved_utc=when.isoformat(), records=manifest), indent=1))
    print('files', len(manifest), 'purchase orders', len(pos))


if __name__ == '__main__':
    main()
