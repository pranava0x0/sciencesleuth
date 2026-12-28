"""Same-day charges with one seller that add up to more than the limit (split purchases; GAO-03-678G,
DoD IG card scenarios). Hotels, travel, registrations and marketplaces are set apart because a group
of charges there usually means several travelers, rooms or sellers."""
from .common import CARD_LAYER, LIMIT_CHANGE, Query, between, day, records

NAME = 'card_splits'
CATEGORY = 'Split purchases'
QUESTION = 'Which agencies made several charges with one seller on one day that add up past the limit?'
PARAMS = {
    'start': '2022-01-01',
    'end': LIMIT_CHANGE,          # $5,000 limit period
    'max_charge': 5000,           # each charge at or under the limit
    'min_charges': 3,             # at least this many charges on the day
    'min_total': 20000,           # together at least four times the limit
}
EXPLAINED = {
    'lodging': ['HOTEL', ' INN', 'SUITES', 'MARRIOTT', 'HILTON', 'HYATT', 'LODG', 'RESIDENCE', 'MOTEL', 'WYNDHAM', 'LA QUINTA', 'HOUSNG', 'HOUSING'],
    'travel': ['AIRLINE', 'AIRWAYS', 'DELTA AIR', 'UNITED AIR', 'AMERICAN AI', 'SOUTHWEST', 'JETBLUE', 'AMTRAK', 'TOURS', 'TRAVEL'],
    'registration': ['REGIST', 'CONFERENCE', 'EVENTBRITE', 'CVENT'],
    'marketplace': ['AMAZON', 'AMZN', 'PAYPAL', 'EBAY', 'WALMART.COM'],
}


def kind(vendor):
    v = ' ' + vendor.upper()
    for k, words in EXPLAINED.items():
        if any(w in v for w in words):
            return k
    return ''


def queries(p):
    return {'same_day': Query(CARD_LAYER, f"{between('TRANSACTION_DATE', p['start'], p['end'])} AND TRANSACTION_AMOUNT > 0 AND "
                              f"TRANSACTION_AMOUNT <= {p['max_charge']} AND VENDOR_NAME NOT LIKE '%DISPUTE%'",
                              ['agency', 'vendor', 'day_ms', 'n', 't', 'lo'], ['AGENCY', 'VENDOR_NAME', 'TRANSACTION_DATE'],
                              [('count', 'OBJECTID', 'n'), ('sum', 'TRANSACTION_AMOUNT', 't'), ('min', 'TRANSACTION_AMOUNT', 'lo')],
                              having=f"COUNT(OBJECTID) >= {p['min_charges']} AND SUM(TRANSACTION_AMOUNT) >= {p['min_total']}")}


def analyze(data, p):
    groups = []
    for r in records(data['same_day']):
        if r['n'] < p['min_charges'] or r['t'] < p['min_total'] or 'DISPUTE' in r['vendor'].upper():
            continue
        groups.append({'agency': r['agency'], 'vendor': r['vendor'], 'date': day(r['day_ms']), 'charges': r['n'],
                       'total': round(r['t'], 2), 'smallest': r['lo'], 'kind': kind(r['vendor'])})
    groups.sort(key=lambda g: -g['total'])
    flags = [g for g in groups if not g['kind']]
    kinds = {}
    for g in groups:
        kinds[g['kind'] or 'other'] = kinds.get(g['kind'] or 'other', 0) + 1
    by_agency = {}
    for g in flags:
        by_agency[g['agency']] = by_agency.get(g['agency'], 0) + 1
    return {'summary': f"{len(groups)} same-day groups pass the test; {len(flags)} are with sellers other than hotels, travel, "
                       f"registrations or marketplaces.", 'groups_by_kind': kinds,
            'flag_agencies': sorted(by_agency.items(), key=lambda kv: -kv[1]), 'flags': flags, 'explained': [g for g in groups if g['kind']]}
