"""Agencies where an earlier audit found card splitting and today's data still shows a pile-up just
under the limit (GAO-17-276 on unresolved recommendations). A repeat pattern is a reason to ask what
the agency changed, not proof that splitting continues."""
from .card_bunching import PARAMS as BUNCH
from .common import records

NAME = 'repeat_findings'
CATEGORY = 'Repeat audit findings'
QUESTION = 'Do agencies with past card-splitting findings still show a pile-up under the limit?'
PARAMS = {'ratio_flag': BUNCH['agency_ratio_flag']}   # same agency test as card_bunching
INPUTS = {'agency_near': ('card_bunching', 'agency_near')}
STATIC = {'findings': 'data/evidence/dc-card-limits/repeat-agencies.json'}


def queries(p):
    return {}


def analyze(data, p):
    ag = {}
    for r in records(data['agency_near']):
        ag.setdefault(r['agency'], {'near': 0, 'base': 0})[r['band']] += r['n']
    rows = []
    for f in data['findings']['rows']:
        v = ag.get(f['agency'], {'near': 0, 'base': 0})
        ratio = round(8 * v['near'] / v['base'], 1) if v['base'] else None
        rows.append({'agency': f['agency'], 'past_finding': f['finding'], 'source': f['finding_source'], 'near_4900_4999': v['near'],
                     'base_4000_4799': v['base'], 'ratio': ratio, 'flag': bool(ratio and ratio >= p['ratio_flag'])})
    flags = [r for r in rows if r['flag']]
    return {'summary': f"{len(flags)} of {len(rows)} agencies with a past card-splitting finding still have {p['ratio_flag']}× or more charges per $100 "
                       f"just under $5,000 than from $4,000 to $4,799.", 'agencies': rows, 'flags': flags}
