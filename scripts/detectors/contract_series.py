"""Several contracts under $1 million with one vendor and one agency whose periods start within 12
months and together pass $1 million. Aggregating related awards over a window is the standard
split-purchase test (GAO-04-87G, Audit Guide: Auditing and Investigating the Internal Control of
Government Purchase Card Programs), applied here to contracts and the Council line."""
import re
from collections import defaultdict
from .contracts import COUNCIL, COUNCIL_LIMIT, COUNCIL_SOURCE, council_filings, LINE, LIST, RULE, SOURCES, d, is_schedule, rows, vendor_key

NAME = 'contract_series'
CATEGORY = 'Strings of contracts under $1 million with one vendor'
QUESTION = 'Which vendors hold several contracts under $1 million with one agency that start within 12 months and together pass $1 million?'
PARAMS = {'window_days': 365, 'min_contracts': 3, 'line': LINE, 'short_days': 45, 'list_top': 40}
STATIC = {'contracts': LIST, 'council': COUNCIL}
STOP = set('THE OF AND FOR TO IN A AN FY FY22 FY23 FY24 FY25 FY26 CONTRACT SERVICES SERVICE EMERGENCY DC'.split())


def queries(p):
    return {}


def words(title):
    return {w for w in re.findall(r'[A-Z]{3,}', (title or '').upper()) if w not in STOP}


def analyze(data, p):
    groups = defaultdict(dict)
    over_line = defaultdict(list)
    for r in rows(data['contracts']):
        if not r['start'] or r['amount'] <= 0:
            continue
        k = (vendor_key(r['vendor']), r['agency'])
        if r['amount'] >= p['line']:
            over_line[k].append(r)
        elif not is_schedule(r['title']):
            cur = groups[k].get((r['contract'], r['period']))
            if not cur or r['amount'] > cur['amount']:
                groups[k][(r['contract'], r['period'])] = r
    out = []
    for (vk, agency), recs in groups.items():
        rs = sorted(recs.values(), key=lambda r: r['start'])
        best = None
        for i, first in enumerate(rs):
            win = [r for r in rs[i:] if (d(r['start']) - d(first['start'])).days < p['window_days']]
            if len({r['contract'] for r in win}) >= p['min_contracts'] and sum(r['amount'] for r in win) > p['line']:
                if not best or sum(r['amount'] for r in win) > sum(r['amount'] for r in best):
                    best = win
        if not best:
            continue
        total = sum(r['amount'] for r in best)
        short = [r for r in best if r['end'] and (d(r['end']) - d(r['start'])).days <= p['short_days']]
        ws = [words(r['title']) for r in best]
        common = set.intersection(*ws) if ws else set()
        pair_share = sum(1 for a in ws for b in ws if a is not b and a & b) / max(len(ws) * (len(ws) - 1), 1)
        amounts = [r['amount'] for r in best]
        filed = {r['contract']: council_filings(data.get('council'), r['contract']) for r in best}
        out.append({'contracts_searched_at_council': sum(v is not None for v in filed.values()), 'contracts_with_council_filing_by_number': sum(bool(v and v['by_number']) for v in filed.values()),
                    'council_filings_naming_vendor': max([v['by_vendor_name'] for v in filed.values() if v] or [0]),
                    'vendor': best[0]['vendor'], 'agency': agency or 'Agency not given', 'contracts': len({r['contract'] for r in best}), 'records': len(best),
                    'total': round(total, 2), 'from': best[0]['start'], 'to': max(r['end'] or r['start'] for r in best),
                    'one_month_or_less': len(short), 'same_amount_repeats': len(amounts) - len(set(amounts)), 'largest': max(amounts),
                    'titles_share_words': round(pair_share, 2), 'common_title_words': sorted(common)[:6],
                    'also_has_contract_over_line': bool([r for r in over_line.get((vk, agency), []) if abs((d(r['start']) - d(best[0]['start'])).days) < p['window_days']]),
                    'rows': [{'contract': r['contract'], 'period': r['period'], 'council_filings': filed[r['contract']], 'title': r['title'], 'start': r['start'], 'end': r['end'], 'amount': r['amount']} for r in best]})
    # Strongest pattern first: many short contracts with related titles, then dollars.
    out.sort(key=lambda g: (-(g['one_month_or_less'] >= 3), -(g['titles_share_words'] >= 0.5), -g['total']))
    monthly = [g for g in out if g['one_month_or_less'] >= 3]
    return {
        'summary': f"{len(out):,} vendor-and-agency pairs hold {p['min_contracts']} or more contracts under $1 million that start within 12 months and together pass $1 million. "
                   f"In {len(monthly)} of them, three or more of the contracts run a month or less; the largest such group is {monthly[0]['vendor']} at {monthly[0]['agency']} "
                   f"({monthly[0]['contracts']} contracts, ${monthly[0]['total'] / 1e6:.1f}m)." if monthly else f"{len(out):,} pairs; none with three or more contracts of a month or less.",
        'pairs': len(out), 'with_three_or_more_short_contracts': len(monthly), 'groups': out[:p['list_top']], 'flags': monthly,
        'rule': RULE, 'sources': SOURCES + [COUNCIL_SOURCE, {'label': 'GAO-04-87G purchase card audit guide', 'url': 'https://www.gao.gov/products/gao-04-87g'}],
        'limits': ['Different contracts for different work are ordinary. The title comparison is a rough guide to whether the work is related.',
                   'Standing agreements (supply schedule, blanket purchase agreements) are left out because their amount is a ceiling shared by many agencies.',
                   'Emergency contracts are limited by law to short terms, which can itself produce a string of them.',
                   'Vendor names are matched after removing punctuation and words such as Inc and LLC; two spellings of one vendor can be missed.',
                   COUNCIL_LIMIT],
    }
