"""Total the city's purchase orders by cited contract number and fiscal year.

  python3 scripts/dc_orders_by_contract_fetch.py

Downloads every order row for fiscal years 2022-2026 (about 90,000), keeps one row per order number
(the layer repeats some orders with a blank agency), drops cancelled and zero-amount orders, and saves
one line per (contract number as typed, fiscal year, supplier, agency): orders and dollars.
Writes data/evidence/dc-contract-list/orders-by-contract.json. Standard library only."""
import json
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

from detectors.contracts import no_phone, public_name
from detectors.common import query_features

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data/evidence/dc-contract-list/orders-by-contract.json'
LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
YEARS = ['2022', '2023', '2024', '2025', '2026']
PAGE = 1000  # the server's own maximum
WHERE = 'FISCALYEAR IN (%s)' % ','.join(f"'{y}'" for y in YEARS)


def main():
    best, last = {}, 0
    while True:
        q = LAYER + '/query?' + urllib.parse.urlencode({
            'where': f'({WHERE}) AND OBJECT_ID > {last}', 'outFields': 'OBJECT_ID,PONUMBER,STATUS,CONTRACTNUMBER,SUPPLIER,POTOTAL,FISCALYEAR,AGENCY_ACRONYM',
            'orderByFields': 'OBJECT_ID', 'resultRecordCount': PAGE, 'f': 'json'})
        with urllib.request.urlopen(q, timeout=120) as r:
            feats = [f['attributes'] for f in query_features(json.load(r), LAYER)]
        if not feats:
            break
        ids = [a['OBJECT_ID'] for a in feats]
        if ids[0] <= last or any(b < a for a, b in zip(ids, ids[1:])):
            raise RuntimeError('Order pagination did not advance in OBJECT_ID order')
        # OBJECT_ID repeats (an order has one row per agency name and commodity), so an id cut by the page end is read again in full.
        full, last = len(ids) >= PAGE, ids[-1] - (1 if len(ids) >= PAGE else 0)
        if full and ids[0] > last:
            raise RuntimeError('One OBJECT_ID fills a whole page')
        for a in feats:
            k = a['PONUMBER']
            if k not in best or (not (best[k]['AGENCY_ACRONYM'] or '').strip() and (a['AGENCY_ACRONYM'] or '').strip()):
                best[k] = a
    groups, masked = defaultdict(lambda: [0, 0.0]), {}
    kept = 0
    for a in best.values():
        if (a['STATUS'] or '').lower().startswith('cancel') or not a['POTOTAL']:
            continue
        kept += 1
        name = ' '.join((a['SUPPLIER'] or '').split())
        name = public_name(name, masked.setdefault(name, len(masked) + 1))
        g = groups[(no_phone(a['CONTRACTNUMBER']), a['FISCALYEAR'], name, (a['AGENCY_ACRONYM'] or '').strip())]
        g[0] += 1
        g[1] += a['POTOTAL']
    rows = sorted([[c, fy, s, ag, n, round(t, 2)] for (c, fy, s, ag), (n, t) in groups.items()])
    body = {'source': LAYER, 'where': WHERE, 'retrieved': date.today().isoformat(), 'capture': 'Fetched by scripts/dc_orders_by_contract_fetch.py.',
            'rule': 'One row per order number; cancelled and zero-amount orders left out; grouped by contract number as typed, fiscal year, supplier and agency. Supplier names with no company word are replaced by numbered placeholders, and phone numbers typed in the contract field are removed.',
            'order_numbers': len(best), 'orders_kept': kept, 'fields': ['contract', 'fiscal_year', 'supplier', 'agency', 'orders', 'total'], 'rows': rows}
    OUT.write_text(json.dumps(body, separators=(',', ':')).replace('],[', '],\n[') + '\n')
    print(len(best), 'order numbers,', kept, 'kept,', len(rows), 'groups')


if __name__ == '__main__':
    main()
