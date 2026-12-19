"""Card charges piled up just under a single-purchase limit (GAO-03-678G data-mining test; Tas 2023
bunching method). A pile-up is not proof of splitting: some sellers price at a round figure."""
from statistics import mean
from .common import CARD_LAYER, LIMIT_CHANGE, Query, between, records

NAME = 'card_bunching'
CATEGORY = 'Charges just under the card limit'
QUESTION = 'Do card charges pile up just under the card limit?'
PARAMS = {
    'start': '2022-01-01',            # first transaction date read
    'end': LIMIT_CHANGE,               # stop before the $10,000 limit took effect
    'limits': [2500, 5000],            # $5,000 citywide; $2,500 on some DCPS merchant categories
    'baseline_bins': 8,                # $100 bins compared against: the eight ending $300 under the limit
    'ratio_flag': 2.0,                 # citywide: flag if the last $100 bin holds this many times the baseline
    'agency_ratio_flag': 3.0,          # agency: flag if charges per $100 in $4,900-$4,999 reach this multiple of $4,000-$4,799
    'agency_min_near': 20,             # agency: ignore agencies with fewer charges than this in $4,900-$4,999
}


def queries(p):
    w = f"{between('TRANSACTION_DATE', p['start'], p['end'])}"
    return {
        'bins': Query(CARD_LAYER, f'{w} AND TRANSACTION_AMOUNT >= 1000 AND TRANSACTION_AMOUNT < 5500', ['bin100', 'n'],
                      ['FLOOR(TRANSACTION_AMOUNT/100)'], [('count', 'OBJECTID', 'n')]),
        'agency_near': Query(CARD_LAYER, f'{w} AND ((TRANSACTION_AMOUNT >= 4000 AND TRANSACTION_AMOUNT < 4800) OR '
                             f'(TRANSACTION_AMOUNT >= 4900 AND TRANSACTION_AMOUNT < 5000))', ['agency', 'band', 'n'],
                             ['AGENCY', "CASE WHEN TRANSACTION_AMOUNT >= 4900 THEN 'near' ELSE 'base' END"],
                             [('count', 'OBJECTID', 'n')], having='COUNT(OBJECTID) >= 5'),
    }


def analyze(data, p):
    bins = {int(r['bin100']): r['n'] for r in records(data['bins'])}
    limits = []
    for lim in p['limits']:
        near = lim // 100 - 1
        base_bins = range(near - p['baseline_bins'] - 1, near - 1)
        base = mean(bins.get(b, 0) for b in base_bins)
        ratio = bins.get(near, 0) / base if base else 0
        limits.append({'limit': lim, 'last_bin': f'${near * 100:,}-${near * 100 + 99:,}', 'charges': bins.get(near, 0),
                       'baseline_per_bin': round(base, 1), 'ratio': round(ratio, 2), 'flag': ratio >= p['ratio_flag']})
    ag = {}
    for r in records(data['agency_near']):
        ag.setdefault(r['agency'], {'near': 0, 'base': 0})[r['band']] += r['n']
    flags = []
    for a, v in ag.items():
        if v['near'] >= p['agency_min_near'] and v['base']:
            ratio = 8 * v['near'] / v['base']  # $100 band against an $800 band
            if ratio >= p['agency_ratio_flag']:
                flags.append({'agency': a, 'near_4900_4999': v['near'], 'base_4000_4799': v['base'], 'ratio': round(ratio, 1)})
    flags.sort(key=lambda f: -f['near_4900_4999'])
    five = limits[-1]
    return {'summary': f"{five['charges']:,} charges fall in {five['last_bin']}, {five['ratio']}× the average $100 bin from $4,000 to $4,799; "
                       f"{len(flags)} agencies pass the agency test.",
            'limits': limits, 'flags': flags}
