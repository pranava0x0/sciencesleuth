"""Build the case-study pages from data/evidence/dc-pattern-context/: docs/dc-veic.html (the
Sustainable Energy Utility contract) and docs/dc-case-studies.html (public context for the other
patterns the checks flag). Inputs were read in a browser on the dates they carry. Standard library
only. Run: python3 scripts/dc_pattern_context.py"""
import html
import json
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dc_dates import order_day  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'data/evidence/dc-pattern-context'
DOCS = ROOT / 'docs'
REPO = 'https://github.com/pranava0x0/sciencesleuth'
e = html.escape
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
HEAD = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — Science Sleuth</title><meta name="description" content="{desc}"><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">'''
FOOT = '''<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Sources read {date}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


def long_date(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def money(x):
    return f'${x / 1e6:,.1f}m' if abs(x) >= 1e6 else f'${x:,.0f}'


def table(head, rows):
    return ('<div class="connection"><table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>')


def load(name):
    return json.loads((EV / name).read_text())


def link(src, key):
    s = src[key]
    return f'<a href="{e(s["url"])}">{e(s["name"])}</a>'


def veic_share():
    """VEIC's share of DOEE order dollars, 2022-2025, from the latest vendor-share check."""
    latest = json.loads((DOCS / 'data/detectors/latest.json').read_text())
    res = json.loads((DOCS / 'data' / latest['folder'] / 'vendor_share.json').read_text())['result']
    return next(f['share'] for f in res['flags'] if f['supplier'].startswith('VERMONT ENERGY'))


def veic_numbers():
    orders = load('veic-orders.json')
    pays = load('veic-po650904-payments.json')
    rows = [dict(zip(orders['fields'], r)) for r in orders['rows']]
    for r in rows:
        r['date'] = order_day(r['ordereddate_ms'])   # the layer's order timestamps carry the Eastern offset twice
    window = [r for r in rows if r['fiscal_year'] in ('2022', '2023', '2024', '2025')]
    p = [dict(zip(pays['fields'], r)) for r in pays['rows']]
    by_month = OrderedDict()
    for r in sorted(p, key=lambda r: r['payment_date']):
        b = by_month.setdefault(r['payment_date'][:7], [0, 0.0, set()])
        b[0] += 1
        b[1] += r['amount']
        b[2].add(r['payment_date'])
    po = next(r for r in rows if r['ponumber'].startswith('PO650904'))
    return dict(orders=rows, window_total=round(sum(r['pototal'] for r in window), 2), payments=p, by_month=by_month,
                paid=round(sum(r['amount'] for r in p), 2), po=po, orders_retrieved=orders['retrieved'], payments_retrieved=pays['retrieved'])


def veic_page():
    v, n = load('veic.json'), veic_numbers()
    s = v['sources']
    po, paid = n['po'], n['paid']
    contract_orders = [r for r in n['orders'] if r['contract'] and '2016-C-0002' in r['contract']]
    order_rows = [[e(r['ponumber']), e(r['fiscal_year']), money(r['pototal']), e(r['contract'])] for r in contract_orders]
    month_rows = []
    for ym, (k, t, days) in n['by_month'].items():
        y, m = ym.split('-')
        month_rows.append([f'{MONTHS[int(m) - 1]} {y}', f'{k}', f'{len(days)}', money(t)])
    limit_rows = [[e(a), e(b), e(c), link(s, d) + (' · ' + link(s, f) if f else '')] for a, b, c, d, f in v['limits']]
    review_rows = [[link(s, k).replace(e(s[k]['name']), e(who)), e(found)] for who, k, found in v['reviews']]
    share = paid / po['pototal']
    why_rows = [[link(s, k).replace(e(s[k]['name']), e(who)), e(txt)] for who, k, txt in v['why_reviewed']]
    concern_rows = [[e(y), e(cn), e(resp), e(now) + ' (' + ' · '.join(link(s, k) for k in (k1, k2) if k) + ')', f'<strong>{e(st)}</strong>'] for y, cn, resp, now, k1, k2, st in v['concerns']]
    since_txt = ' '.join(f'{e(a)}: {e(b)} ({link(s, k)}).' for a, b, k in v['since'])
    out = {'orders_2022_2025': n['window_total'], 'po650904_total': po['pototal'], 'po650904_paid': paid,
           'po650904_vouchers': len(n['payments']), 'paid_share': round(share, 4), 'retrieved': v['retrieved']}
    page = HEAD.format(title="Why does one company hold most of Energy and Environment's purchase orders?",
                       desc="Vermont Energy Investment Corp runs DC's Sustainable Energy Utility: the law behind it, why it is paid in many vouchers, its limits and who has reviewed it.") + f'''
<p class="category">DC spending · Case study</p>
<h2>Why does one company hold most of Energy and Environment's purchase orders?</h2>
<p>Because DC law requires one Sustainable Energy Utility, and Vermont Energy Investment Corp has run it under the same contract since 2017. Its orders in 2022–2025 total {money(n['window_total'])}, {veic_share():.0%} of the agency's order dollars. Each order is a yearly ceiling, not a payment: the fiscal 2022 order was {money(po['pototal'])} and {money(paid)} was paid against it, in {len(n['payments'])} vouchers.</p>
<h3>What does the law require?</h3>
<p>The Clean and Affordable Energy Act of 2008 has DOEE contract with one Sustainable Energy Utility to cut energy use, add renewable energy, serve low-income buildings and create jobs, with “minimum performance benchmarks” for each ({link(s, 'code_01')}). The contract “shall be performance-based,” with “financial incentives” for beating benchmarks, “financial penalties” for missing them, and it is “revocable” if benchmarks are missed ({link(s, 'code_02')}). It is paid from an assessment on electricity use that the utility can pass on to customers ({link(s, 'code_10')}).</p>
<h3>Why does the money show up as one order a year and many payments?</h3>
<p>The contract says work in a fiscal year cannot start until DOEE issues that year's purchase order ({link(s, 'contract')}, clause B.5.1). The order file has one order a year under this contract:</p>
{table(['Order and version', 'Fiscal year', 'Current total', 'Contract field as typed'], order_rows)}
<p>The contract field is typed by hand, which is why it reads DOEE, D0EE (with a zero) or DCOEE in different years.</p>
<p>Each order is then paid as costs come in. The District awards “a cost reimbursement, fixed fee contract that also includes at-risk compensation,” and each invoice covers “costs incurred since the prior invoice” ({link(s, 'contract14')}, B.1 and G.2.3.1). Programs such as Solar for All, home electrification and the DC DRIVE fleet program are billed as separate line items. That fits what the payment records show: batches of five to seven vouchers on one day, about once a month. The vouchers are not labeled by program, so which voucher paid which line is not public.</p>
{table(['Month', 'Vouchers', 'Payment days', 'Paid'], month_rows)}
<p>The total, {money(paid)}, matches the $31.6 million the DCSEU Advisory Board reports as spent in fiscal 2022 ({link(s, 'board22')}). The 20 vouchers in October 2022 came after the fiscal year closed; they are most likely the year's last invoices.</p>
<h3>Is it paid by milestones?</h3>
<p>No. It is cost reimbursement plus a fixed fee of 4% of costs, with performance incentives on top. Most incentives are paid only after option year 5, which ends on 30 September 2026, and $500,000 of that year's money is held back for them ({link(s, 'contract')}). DOEE told the Council in 2024 that the cumulative incentive decision “will be made after the conclusion of Option Year 5” ({link(s, 'doee2024')}).</p>
<h3>What limits apply, and why?</h3>
{table(['Limit', 'What it says', 'Why', 'Source'], limit_rows)}
<h3>What was behind the 2018 and 2020 reviews?</h3>
{table(['Review', 'Why and how it was done'], why_rows)}
<h3>Do those concerns still hold?</h3>
<p>Two of the 2020 concerns still hold because DOEE chose not to act on them, and one 2018 concern has been replaced by a larger gap in independent evaluation.</p>
{table(['Year', 'Concern', 'Response then', 'Where it stands now', 'Status'], concern_rows)}
<p>Newer changes the reviews did not cover: {since_txt}</p>
<h3>Has anyone looked into it?</h3>
<p>Yes. The inspector general, the DC Auditor and the program's own advisory board have each reviewed it, mostly on oversight and benchmarks rather than payments. We found no news coverage and no record of incentives paid or penalties applied.</p>
{table(['Review', 'What it found'], review_rows)}
<details><summary>Questions the records leave open</summary><ul>{''.join(f'<li>{e(q)}</li>' for q in v['open'])}</ul><p>The records that would answer them are DOEE's incentive and penalty determinations for option years 1 to 5, the independent evaluator contract, and the invoices behind the fiscal 2022 vouchers.</p></details>
<p><strong>What this does not show.</strong> A large share for one supplier here follows from the law, not from a choice among bidders each year. We have not seen invoices, the evaluator's reports or DOEE's benchmark determinations.</p>
<details><summary>Method, limits and sources</summary><p>Orders were read from the city's {link(s, 'orders')} (supplier name starting “VERMONT ENERGY”) on {long_date(n['orders_retrieved'])}; the layer keeps only the latest version of each order, dated by that version. Payments for PO650904 were read from the {link(s, 'payments')} on {long_date(n['payments_retrieved'])} and summed here; the portal masks bank numbers. Contract clauses were read in DOEE's posted copies, which show modifications through M23. Quotes are each source's own words. Other sources: {link(s, 'res2018')}.</p><p><a href="data/dc-veic.json">Results file</a> · <a href="{REPO}/tree/main/data/evidence/dc-pattern-context">Frozen inputs</a> · <a href="{REPO}/blob/main/scripts/dc_pattern_context.py">Reproduction code</a></p><p>This page was drafted with an AI assistant (Claude).</p></details>
''' + FOOT.format(date=long_date(v['retrieved']))
    (DOCS / 'dc-veic.html').write_text(page)
    (DOCS / 'data/dc-veic.json').write_text(json.dumps(out, indent=1) + '\n')
    return out


def cases_page():
    from dc_linked_purchases import render as linked_purchases
    c = load('case-studies.json')
    order = {'Explained': 0, 'Likely': 1, 'Partly': 2, 'Open': 3}
    cases = sorted(c['cases'], key=lambda x: order[x['status']])
    summary = [['<a href="dc-veic.html">Vermont Energy Investment Corp at Energy and Environment</a>', 'Explained']] + [
        [f'<a href="#{x["id"]}">{e(x["question"])}</a>', e(x['status'])] for x in cases]
    parts = []
    for x in cases:
        rules = ''.join(f'<li><a href="{e(r["url"])}">{e(r["rule"])}</a></li>' for r in x['rules'])
        src = ''.join(f'<li><a href="{e(s["url"])}">{e(s["name"])}</a> ({e(s["date"])}): {e(s["claim"])}</li>' for s in x['sources'])
        parts.append(f'''<h3 id="{x['id']}">{e(x['question'])}</h3>
<p>{e(x['answer'])}</p>
<p><strong>Why it's worth a look:</strong> {e(x['why'])}</p>
<p><strong>Compared with the norm:</strong> {e(x['norm'])}</p>
<p><strong>Against the rules:</strong> {e(x['verdict'])}</p>
<p><strong>The cap behind it:</strong> {e(x['cap']['text'])} <a href="dc-caps.html#{x['cap']['anchor']}">Why the cap exists and how often it is passed</a>.</p>
<details><summary>Rules, records and remaining questions</summary><p>Rules that apply:</p><ul>{rules}</ul><ul><li><strong>What the data shows:</strong> {e(x['data'])}</li><li><strong>Ordinary explanation:</strong> {e(x['ordinary'])}</li><li><strong>What would make it a problem:</strong> {e(x['problem'])}</li><li><strong>Records that would settle it:</strong> {e(x['records'])}</li></ul><p>What public sources say:</p><ul>{src}</ul></details>''')
    page = HEAD.format(title='What do public records say about the patterns the checks flag?',
                       desc="Press releases, Council records, audits and news that explain or leave open the unusual DC card charges and purchase orders.") + f'''
<p class="category">DC spending · Case studies</p>
<h2>What do public records say about the patterns the checks flag?</h2>
<p>Public records give a likely explanation for six of the nine patterns and leave three open. For each one, this page says why it stood out, how it compares with other agencies and years, and which rule it is measured against. In no case does the public record show a rule broken; in three, a charge is far above the card limit and the approval that would allow it is not public. Each source line is that source's own claim; how it fits the record is our reading.</p>
{linked_purchases()}
{table(['Pattern', 'Status'], summary)}
<p>Each pattern is measured against a cap: the card limit, the food rule, the $50 award cap, the splitting rule or Council approval over $1 million. <a href="dc-caps.html">Spending caps</a> explains why each exists, how agencies lawfully pass it and how often they do.</p>
{''.join(parts)}
<p><strong>What this does not show.</strong> A matching date or event is not proof of what a charge paid for. The card file names no cardholder and no item.</p>
<details><summary>Method, limits and sources</summary><p>Sources were searched and read on {long_date(c['retrieved'])}: agency pages and releases, Council records, inspector general and DC Auditor reports, news and vendor pages. Searches that found nothing are noted under each pattern. The patterns come from the <a href="dc-detectors.html">automated checks</a> and the <a href="dc-card-outliers.html">card outlier page</a>.</p><p><a href="{REPO}/blob/main/data/evidence/dc-pattern-context/case-studies.json">Sources file</a> · <a href="{REPO}/blob/main/scripts/dc_pattern_context.py">Reproduction code</a></p><p>This page was drafted with an AI assistant (Claude).</p></details>
''' + FOOT.format(date=long_date(c['retrieved']))
    (DOCS / 'dc-case-studies.html').write_text(page)


if __name__ == '__main__':
    print(veic_page())
    cases_page()
