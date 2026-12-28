"""Save one compact row per city purchase order for the amount tests (digits, duplicates, outsize orders).

  python3 scripts/dc_order_amounts_fetch.py

Downloads every order row for fiscal years 2022-2026, keeps one row per order number (the layer repeats
some orders with a blank agency), drops cancelled and zero-amount orders, and writes
data/evidence/dc-contract-list/order-amounts.json: agency, supplier (as an index into a name list),
fiscal year, order day, total, and whether a contract number is cited. No requester names are saved, and supplier names with no company word
(possible individuals) are replaced by numbered placeholders.
Standard library only."""
import json
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import dc_dates
from detectors.contracts import public_name

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data/evidence/dc-contract-list/order-amounts.json'
LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
YEARS = ['2022', '2023', '2024', '2025', '2026']
WHERE = 'FISCALYEAR IN (%s)' % ','.join(f"'{y}'" for y in YEARS)


def main():
    best, last = {}, 0
    while True:
        q = LAYER + '/query?' + urllib.parse.urlencode({
            'where': f'({WHERE}) AND OBJECT_ID > {last}', 'outFields': 'OBJECT_ID,PONUMBER,STATUS,CONTRACTNUMBER,SUPPLIER,POTOTAL,FISCALYEAR,AGENCY_ACRONYM,ORDEREDDATE',
            'orderByFields': 'OBJECT_ID', 'resultRecordCount': 2000, 'f': 'json'})
        with urllib.request.urlopen(q, timeout=120) as r:
            feats = [f['attributes'] for f in json.load(r).get('features', [])]
        if not feats:
            break
        last = feats[-1]['OBJECT_ID']
        for a in feats:
            k = a['PONUMBER']
            if k not in best or (not (best[k]['AGENCY_ACRONYM'] or '').strip() and (a['AGENCY_ACRONYM'] or '').strip()):
                best[k] = a
    names, rows, masked = {}, [], {}
    for a in best.values():
        if (a['STATUS'] or '').lower().startswith('cancel') or not a['POTOTAL'] or a['POTOTAL'] <= 0:
            continue
        s = ' '.join((a['SUPPLIER'] or '').split())
        s = public_name(s, masked.setdefault(s, len(masked) + 1))
        rows.append([(a['AGENCY_ACRONYM'] or '').strip(), names.setdefault(s, len(names)), a['FISCALYEAR'],
                     dc_dates.order_day(a['ORDEREDDATE']) if a['ORDEREDDATE'] else '', round(a['POTOTAL'], 2), 1 if (a['CONTRACTNUMBER'] or '').strip() else 0])
    rows.sort()
    body = {'source': LAYER, 'where': WHERE, 'retrieved': date.today().isoformat(), 'capture': 'Fetched by scripts/dc_order_amounts_fetch.py.',
            'rule': 'One row per order number; cancelled, zero and negative orders left out. A revised order shows only its latest total. Supplier names with no company word are replaced by numbered placeholders.',
            'orders': len(rows), 'suppliers': list(names), 'fields': ['agency', 'supplier', 'fiscal_year', 'day', 'total', 'cites_contract'], 'rows': rows}
    OUT.write_text(json.dumps(body, separators=(',', ':')).replace('],[', '],\n[') + '\n')
    print(len(rows), 'orders,', len(names), 'suppliers')


if __name__ == '__main__':
    main()
