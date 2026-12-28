"""Audit saved derivatives without recovering masked identities. Standard library only.

Each ledger row references the input row and all matching contract rows. Exact
contract IDs establish a cited-agreement link, not supplier identity or delivery.
Normalised matches are recorded separately; ambiguous multi-ID fields are excluded.
"""
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from detectors.contracts import MASK, contract_key, rows

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ['data/evidence/dc-contract-list/contracts.json',
          'data/evidence/dc-contract-list/orders-by-contract.json']
OUT = ROOT / 'data/research/dc-linkage-integrity.json'


def audit(contracts, orders):
    by = defaultdict(list)
    for i, row in enumerate(contracts):
        if row['contract']:
            by[row['contract']].append(i)
    ledger, counts = [], Counter()
    for i, row in enumerate(orders):
        key = contract_key(row['contract'])
        previous = re.search(r'\bCW\s?-?(\d{4,6})\b', row['contract'].upper())
        previous_key = 'CW' + previous[1] if previous else ' '.join(row['contract'].upper().split())
        if key is None and previous_key in by:
            counts['formerly_matched_ambiguous_groups'] += 1
        basis = 'excluded' if key is None else 'exact' if row['contract'] in by else 'normalised' if key in by else 'excluded'
        candidates = by[row['contract']] if basis == 'exact' else by.get(key, [])
        masked = row['supplier'].startswith(MASK) or any(contracts[j]['vendor'].startswith(MASK) for j in candidates)
        vendors = {contracts[j]['vendor'] for j in candidates}
        state = ('unverified_masked' if masked else 'unverified_multiple_listed_vendors' if len(vendors) > 1
                 else 'same_public_string_only' if row['supplier'] in vendors else 'unverified_different_public_strings')
        counts[basis + '_groups'] += 1
        if candidates:
            counts[basis + '_masked_groups'] += int(masked)
            counts[basis + '_masked_strings_differ'] += int(masked and row['supplier'] not in vendors)
        # Log all links and ambiguous exclusions; unmatched counts remain explicit.
        if not candidates and key is not None:
            continue
        ledger.append(dict(order_row=i, contract=key, contract_rows=candidates, basis=basis,
                           supplier_link=state if candidates else 'unverified_no_contract_link',
                           reason='multiple_contract_ids' if key is None else None,
                           previous_contract=previous_key if key is None else key,
                           previous_contract_rows=by.get(previous_key, [])))
    return dict(counts=dict(counts), coverage=dict(contract_rows=len(contracts),
                masked_contract_rows=sum(r['vendor'].startswith(MASK) for r in contracts),
                grouped_order_rows=len(orders), masked_grouped_rows=sum(r['supplier'].startswith(MASK) for r in orders),
                orders=sum(r['orders'] for r in orders), masked_orders=sum(r['orders'] for r in orders if r['supplier'].startswith(MASK)),
                contract_ids_with_multiple_rows=sum(len(v)>1 for v in by.values())), ledger=ledger)


def main():
    snapshots = [json.loads((ROOT / p).read_text()) for p in INPUTS]
    result = audit(*(rows(s) for s in snapshots))
    result['inputs'] = [dict(path=p, sha256=hashlib.sha256((ROOT / p).read_bytes()).hexdigest(),
                             evidence_type='redacted_grouped_derivative') for p in INPUTS]
    result['limits'] = ['Placeholder numbers have independent scopes in the two inputs; equality and inequality cannot establish identity.',
                        'A repeated contract ID may describe option periods. All matching row indexes are retained; no first-row selection.',
                        'Different public strings may be aliases; neither same nor different strings verify legal identity.',
                        'No identity restoration or new pseudonym mapping was attempted. Original unredacted capture bytes are unavailable in this checkout.',
                        'Input fields and IDs are unchanged. This ledger adds linkage status only; no payment, delivery or misconduct inference.']
    OUT.write_text(json.dumps(result, separators=(',', ':')) + '\n')
    print(json.dumps(dict(coverage=result['coverage'], counts=result['counts'])))


if __name__ == '__main__':
    main()
