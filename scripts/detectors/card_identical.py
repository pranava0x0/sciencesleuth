"""Several charges for the same amount with one seller on one day (GAO-03-678G duplicate test; ACFE).
Fixed room rates and per-person fees explain many groups, so hotel groups are kept apart."""
from .card_splits import kind
from .common import CARD_LAYER, Query, between, day, records

NAME = 'card_identical'
CATEGORY = 'Duplicate or repeated charges'
QUESTION = 'Which agencies were charged the same amount several times by one seller on one day?'
PARAMS = {
    'start': '2022-01-01',
    'end': '2026-01-01',
    'min_amount': 2000,   # each charge at least this much
    'min_copies': 5,      # at least this many identical charges
}


def queries(p):
    return {'groups': Query(CARD_LAYER, f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND TRANSACTION_AMOUNT >= {p['min_amount']} "
                            "AND VENDOR_NAME NOT LIKE 'DISPUTE%'", ['AGENCY', 'VENDOR_NAME', 'TRANSACTION_DATE', 'TRANSACTION_AMOUNT', 'N'],
                            ['AGENCY', 'VENDOR_NAME', 'TRANSACTION_DATE', 'TRANSACTION_AMOUNT'], [('count', 'OBJECTID', 'n')],
                            having=f"COUNT(OBJECTID) >= {p['min_copies']}")}


def analyze(data, p):
    groups = []
    for r in records(data['groups']):
        if r['N'] < p['min_copies'] or r['TRANSACTION_AMOUNT'] < p['min_amount']:
            continue
        groups.append({'agency': r['AGENCY'], 'vendor': r['VENDOR_NAME'], 'date': day(r['TRANSACTION_DATE']), 'amount': r['TRANSACTION_AMOUNT'],
                       'copies': r['N'], 'total': round(r['N'] * r['TRANSACTION_AMOUNT'], 2), 'kind': kind(r['VENDOR_NAME']),
                       'round_amount': r['TRANSACTION_AMOUNT'] % 500 == 0})
    groups.sort(key=lambda g: -g['total'])
    flags = [g for g in groups if not g['kind']]
    lodging = [g for g in groups if g['kind'] == 'lodging']
    return {'summary': f"{len(groups)} groups of {p['min_copies']} or more identical charges of ${p['min_amount']:,} or more; "
                       f"{len(lodging)} are hotels and {len(flags)} are other sellers.",
            'lodging_groups': len(lodging), 'lodging_total': round(sum(g['total'] for g in lodging), 2), 'flags': flags}
