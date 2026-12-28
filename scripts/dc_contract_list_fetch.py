"""Save the city's whole public contract list for the contract-level detectors.

  python3 scripts/dc_contract_list_fetch.py

One request returns every record (about 6,800). Kept: contract number, option period, title, vendor,
agency, start, end and award dates, amount. Writes data/evidence/dc-contract-list/contracts.json.
Standard library only."""
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

from detectors.contracts import vendor_public

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data/evidence/dc-contract-list/contracts.json'
API = 'https://contracts.ocp.dc.gov/api/contracts/search'
FIELDS = ['contract', 'period', 'title', 'vendor', 'agency', 'start', 'end', 'award', 'amount']


def iso(s):
    m = re.match(r'(\d+)/(\d+)/(\d{4})', s or '')
    return f'{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}' if m else ''


def vendor(x, masked={}):
    """Vendor names that look like a person’s are not kept; they are saved as numbered placeholders."""
    name = ' '.join((x.get('vendor') or '').split())
    return vendor_public(name, masked.setdefault(name, len(masked) + 1))


def main():
    req = urllib.request.Request(API, json.dumps({'FilterBy': [], 'OrderBy': []}).encode(), {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=180) as r:
        res = json.load(r)['results']
    rows = sorted([[x['contractNumber'], x.get('currentOptionPeriod') or '', ' '.join((x.get('title') or '').split()), vendor(x),
                    '; '.join(a for a in (x.get('agencyNames') or []) if a), iso(x.get('startDate')), iso(x.get('endDate')), iso(x.get('awardDate')),
                    float(re.sub(r'[^0-9.\-]', '', x.get('contractAmount') or '') or 0)] for x in res])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    body = {'source': 'https://contracts.ocp.dc.gov/contracts/search', 'api': API, 'request': 'POST {"FilterBy":[],"OrderBy":[]}',
            'retrieved': date.today().isoformat(), 'capture': 'Fetched by scripts/dc_contract_list_fetch.py.', 'fields': FIELDS, 'rows': rows}
    OUT.write_text(json.dumps(body, separators=(',', ':')).replace('],[', '],\n[') + '\n')
    print(len(rows), 'contract records saved')


if __name__ == '__main__':
    main()
