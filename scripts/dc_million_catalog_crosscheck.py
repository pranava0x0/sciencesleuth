"""Cross-check the $1 million page's 'no Council record' orders against the full Council contract catalog.

The $1 million page searches the Council's document search for each order's contract number. Council
contract filings are usually titled by vendor, not contract number, so this script looks for a filing whose
title names the same vendor within 400 days of the order. A hit is a candidate only: the filing can be a
different contract with the same vendor. Standard library only; reads two files already in the repo.
"""
import json, re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOP = {'INC', 'LLC', 'THE', 'CORP', 'CORPORATION', 'COMPANY', 'CO', 'OF', 'AND', 'LP', 'LTD', 'DBA', 'D', 'B', 'A', 'L', 'P', 'PLLC', 'PC'}


def norm(s):
    return ' '.join(w for w in re.findall(r'[A-Z0-9]+', (s or '').upper().replace('&', ' AND ')) if w not in STOP)


def main():
    page = json.loads((ROOT / 'docs/data/dc-million-line.json').read_text())
    cat = json.loads((ROOT / 'docs/data/dc-council-contract-history.json').read_text())
    recs = [dict(r, _n=' ' + norm(r['title']) + ' ') for r in cat['records']]
    none = [r for r in page['near_orders'] if not r['council_records']]
    rows = []
    for r in none:
        v = norm(r['vendor'])
        if len(v) < 4:
            continue
        od = date.fromisoformat(r['date'][:10])
        hits = [c for c in recs if ' ' + v + ' ' in c['_n'] and abs((date.fromisoformat(c['introduction_date']) - od).days) <= 400]
        if hits:
            rows.append(dict(po=r['po'], date=r['date'][:10], vendor=r['vendor'], agency=r['agency'], amount=r['amount'], contract=r['contract'],
                             catalog_filings=[dict(number=c['number'], introduced=c['introduction_date'], title=c['title'], url=c['official_url']) for c in sorted(hits, key=lambda c: c['introduction_date'])]))
    out = dict(
        checked_on='2026-12-19',
        title='Near-$1 million orders with no Council record by contract number: same-vendor filings in the Council catalog',
        method='For each order on the $1 million page listed with no Council record, the vendor name (legal suffixes removed) was matched as a whole phrase against the titles of the 8,013 Council contract filings in dc-council-contract-history.json, within 400 days of the order date.',
        caution='A same-vendor filing near the order date is a candidate link, not proof that the order was reviewed: the filing can cover a different contract with the same vendor, and an order can fall under a filing outside the 400-day window. Vendor spellings that differ between the two sources are missed.',
        orders_without_record=len(none), orders_with_candidate_filing=len(rows), vendors=len({r['vendor'] for r in rows}), rows=rows,
        sources=dict(page_data='docs/data/dc-million-line.json', council_catalog='docs/data/dc-council-contract-history.json'))
    prev_path = ROOT / 'docs/data/dc-million-council-catalog-crosscheck.json'
    if prev_path.exists():  # keep the hand-read filing results and verdicts across rebuilds
        prev = json.loads(prev_path.read_text())
        by_po = {r['po']: r for r in prev.get('rows', [])}
        for r in rows:
            for k in ('verdict', 'verdict_note', 'filings_read', 'matched_filings'):
                if k in by_po.get(r['po'], {}):
                    r[k] = by_po[r['po']][k]
        for k in ('filing_read_method', 'verdict_counts', 'finding', 'anomalies', 'contract_label_observation'):
            if k in prev:
                out[k] = prev[k]
        out['caution'] = prev.get('caution', out['caution'])
    (ROOT / 'docs/data/dc-million-council-catalog-crosscheck.json').write_text(json.dumps(out, indent=2, ensure_ascii=False) + '\n')
    print(len(none), 'orders without record;', len(rows), 'with a same-vendor catalog filing;', out['vendors'], 'vendors')


if __name__ == '__main__':
    main()
