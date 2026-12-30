"""Build the pages on DC film office orders and Public Works auto parts contracts (standard library only).

Usage: python3 scripts/dc_two_cases_page.py [--check]
Reads docs/data/dc-film-office.json and docs/data/dc-auto-parts.json. Names companies as the city lists them, never people.
"""
import html
import json
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

DOCS = Path(__file__).resolve().parent.parent / 'docs'
e = html.escape
LAW = 'https://code.dccouncil.gov/us/dc/council/code/sections/2-354.07'
OIG = 'https://www.oig.dc.gov/sites/default/files/Documents/OIG%20Management%20Implication%20Report%2023-R-002%20--%20Contracts%20in%20Excess%20of%20%241%20Million%20Awarded%20Without%20Council%20Approval.pdf'
COUNCIL = 'https://code.dccouncil.gov/us/dc/council/code/sections/1-204.51'
FILM_TITLE = 'Why did eight DC film office orders add up to exactly $750,000?'
AUTO_TITLE = 'Why were two $1 million DC auto parts contracts each paid $2 million?'


NUM = ['None', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'All']


def day(s):
    d = date.fromisoformat(s)
    return f'{d.day} {d:%B %Y}'


def usd(n):
    return f'${n:,.2f}' if n != int(n) else f'${int(n):,}'


def link(d, orders):
    """City records for these orders, as a readable table."""
    where = 'PONUMBER IN (' + ','.join(f"'{o}'" for o in orders) + ')'
    fields = 'PONUMBER,SUPPLIER,POTITLE,POTOTAL,ORDEREDDATE,CONTRACTNUMBER,REQUISTIONNUMBER'
    return e(d['sources']['orders'] + '/query?' + urlencode({'where': where, 'outFields': fields, 'returnGeometry': 'false', 'f': 'html'}))


def table(head, rows):
    """Cells are already HTML."""
    return ('<div class="connection records"><table><thead><tr>' + ''.join(f'<th>{e(h)}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>')


def shell(title, category, lead, body, updated):
    return f'''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} — Science Sleuth</title><link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=3"><link rel="stylesheet" href="spending-checks.css"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a></nav></details></header>
<main class="case">
<p class="category">{e(category)}</p>
<h2>{e(title)}</h2>
<p>{e(lead)}</p>
{body}
<p class="small">City records read {day(updated)}. Totals and comparisons are our own calculations from those records.</p>
<p><a href="spending-checks.html">What did our checks of local spending find?</a> · <a href="dc-review.html">DC spending</a></p>
</main><footer><a href="https://github.com/pranava0x0/sciencesleuth">Code & source data</a></footer><script src="navigation.js?v=3" defer></script></body></html>
'''


def limit_bars(rows, limit, top):
    """Horizontal bars with a dashed line at the limit. rows: (label, value, tooltip)."""
    out = ''.join(f'<li title="{e(tip)}"><span>{e(label)}</span><div class="track"><i style="width:{100 * v / top:.2f}%"></i><u style="left:{100 * limit / top:.2f}%"></u></div><b>{usd(v)}</b></li>' for label, v, tip in rows)
    return f'<ul class="limit-bars">{out}</ul>'


def dots(rows, limit):
    """Orders by date (across) and amount (up), with a dashed line at the limit."""
    start, end, top = date(2021, 10, 1), date(2027, 1, 1), 120000
    span = (end - start).days
    marks = ''.join(
        f'<i style="left:{100 * (date.fromisoformat(d) - start).days / span:.2f}%;bottom:{100 * a / top:.2f}%" title="{e(v)}, {day(d)}: {usd(a)}"></i>'
        for d, a, v in rows)
    grid = ''.join(f'<span class="y" style="bottom:{100 * v / top:.2f}%">{"$" + str(v // 1000) + "k" if v else "$0"}</span>' for v in (0, 50000, 100000))
    years = ''.join(f'<span class="x" style="left:{100 * (date(y, 1, 1) - start).days / span:.2f}%">{y}</span>' for y in range(2022, 2027))
    return f'<div class="dots" role="img" aria-label="{len(rows)} orders by date and amount; none is above $100,000"><u style="bottom:{100 * limit / top:.2f}%"></u>{grid}{years}{marks}</div>'


def film():
    d = json.loads((DOCS / 'data/dc-film-office.json').read_text())
    prog, o = d['program'], d['office']
    total = sum(r[4] for r in prog)
    six_orders = sum(r[1] for r in d['six'])
    six_band = sum(r[3] for r in d['six'])
    none_cited = sum(1 for r in prog if r[7].lower() == 'n/a')
    lead = (f'In February 2023, DC’s film and TV office placed eight orders for one program within nine days. They total exactly {usd(total)}, and each is under $100,000, '
            'where fuller bidding rules begin. That is unusual and worth investigating. The public records do not say why.')
    rate = sorted(((n, 100 * k / t, t, k) for n, t, k in d['agencies']), key=lambda r: -r[1])
    top = rate[0][1] * 1.08
    agency = ''.join(f'<li{" class=hot" if n.startswith("Film") else ""} title="{k} of {t} orders"><span>{e(n)}</span><i style="--v:{p / top:.4f}"></i><b>{p:.1f}%</b></li>' for n, p, t, k in rate)
    so = d['shared_owner']
    same = ''.join(f'<tr><td>{e(job)}</td><td>{usd(a)}</td><td>' + '<br>'.join(f'{day(x[1])}, {e(x[2])} ({x[0]})' for x in rows) + '</td></tr>' for job, a, rows in d['same_price'])
    all_same = [x[0] for _, _, rows in d['same_price'] for x in rows]
    where = "POTOTAL>100000 AND AGENCY_ACRONYM<>'OCTFME' AND FISCALYEAR IN ('2022','2023','2024','2025','2026','2027') AND (SUPPLIER LIKE 'CAPITOL SERVICES MAN%' OR SUPPLIER LIKE 'CAPITAL BUSINESS SOL%' OR SUPPLIER LIKE '%COLES GROUP%')"
    larger = e(d['sources']['orders'] + '/query?' + urlencode({'where': where, 'outFields': 'PONUMBER,SUPPLIER,AGENCY_ACRONYM,POTOTAL,ORDEREDDATE,CONTRACTNUMBER', 'returnGeometry': 'false', 'f': 'html'}))
    body = f'''<h3>What were the eight orders?</h3>
<p>All eight titles say “Cultural Creative Activations”. Four companies got them, and all were paid in full by the end of October 2023. {NUM[none_cited]} of the eight orders do not cite a contract.</p>
<figure>{limit_bars([(f'{r[3]} · {r[2]}', r[4], f'{r[0]}, {day(r[1])}: {usd(r[4])}') for r in sorted(prog, key=lambda r: -r[4])], 100000, 110000)}<figcaption>Dashed line: $100,000. Amounts from the <a href="{link(d, [r[0] for r in prog])}">city’s records for these eight orders</a>.</figcaption></figure>
<details><summary>Order numbers, dates and requests</summary>{table(['Order', 'Date', 'Company', 'Service', 'Amount', 'Last paid', 'Contract field', 'Request'], [(r[0], day(r[1]), e(r[2]), e(r[3]), usd(r[4]), day(r[6]), e(r[7]), r[8]) for r in prog])}<p>Payments are in the city’s <a href="{d['sources']['payments']}">payment search</a>, by order number.</p></details>
<h3>Why does $100,000 matter?</h3>
<p>DC agencies may use a simpler process for purchases up to <a href="{LAW}">$100,000</a>. Above that, fuller bidding rules apply. The same law says a single need should not be divided to stay under the amount. The orders do not show whether this was one need or several.</p>
<h3>What could explain it?</h3>
<ul><li><strong>Separate services.</strong> The titles list rentals, catering, public relations, production and a talent agency. One budget can pay for several services, each quoted on its own.</li><li><strong>Earlier contracts.</strong> Two of the orders cite a contract number, so their prices may have been set before.</li><li><strong>Local firms.</strong> DC reserves many small purchases for <a href="https://code.dccouncil.gov/us/dc/council/code/sections/2-218.44">certified small local businesses</a>, which narrows the field.</li></ul>
<h3>Does the office often buy just under $100,000?</h3>
<p>More often than similar agencies. {o['in_band']} of its {o['orders']} orders since October 2021, or {100 * o['in_band'] / o['orders']:.1f}%, were for $85,000 to $100,000. At ten agencies with a similar number of orders, the share ran from {rate[-1][1]:.1f}% to {[r for r in rate if not r[0].startswith('Film')][0][1]:.1f}%.</p>
<figure><ul class="bars">{agency}</ul><figcaption>Share of each agency’s orders between $85,000 and $100,000, from the city’s <a href="{d['sources']['orders']}">purchase orders</a>, {e(o['period'])}. {e(d['agencies_rule'])}</figcaption></figure>
<h3>Who gets these orders?</h3>
<p>Six companies got {six_band} of the {o['in_band']} orders in that range. Since October 2021 they have had {six_orders} orders from the office, and none was above $100,000. (Two orders to The Coles Group before then were larger.) The office used {o['vendors']} vendors over the same period.</p>
<figure>{dots(d['six_orders'], 100000)}<figcaption>Each dot is one order to the six companies. Dashed line: $100,000.</figcaption></figure>
{table(['Company', 'Orders', 'Total', '$85,000 to $100,000', 'Cite no contract', 'Largest order'], [(e(r[0]), r[1], usd(round(r[2])), r[3], r[4], usd(r[5])) for r in d['six']])}
<p>Over the same period, three of these companies also had <a href="{larger}">orders above $100,000</a> from other DC agencies, so small orders are not all they do.</p>
<h3>Why do the same jobs keep the same price?</h3>
<p>Four jobs that {e(so['companies'][0])} did for the office were ordered from {e(so['companies'][1])} in early 2024 at the same prices. The city’s <a href="{so['register']}">company ownership table</a> gives the same owner name for both (company files {so['files'][0]} and {so['files'][1]}). The order records do not say why the orders went to a different company. The last report we found for {e(so['companies'][0])} in the <a href="{so['companies_register']}">company register</a> was filed in March 2023, so the ownership entry may be out of date.</p>
<details><summary>The four jobs, order by order</summary><div class="connection records"><table><thead><tr><th>Job</th><th>Price</th><th>Orders</th></tr></thead><tbody>{same}</tbody></table></div><p><a href="{link(d, all_same)}">City records for these orders</a>. Titles vary slightly from year to year.</p></details>
<p>Two companies also received matching $95,000 orders for “production and event management” in each of three fiscal years. In October 2025 the two orders came four days apart. The city’s records do not say how the two orders differ.</p>
{table(['Date', 'Company', 'Amount', 'Contract field', 'Order'], [(day(r[1]), e(r[2]), usd(r[3]), e(r[4]), r[0]) for r in d['pairs']])}
<p class="small"><a href="{link(d, [r[0] for r in d['pairs']])}">City records for these six orders</a>. The last one is a revised order, so its date is the revision date.</p>
<h3>What would answer the question?</h3>
<p>The requests, the list of companies asked to quote, each quote, and the document that approved the $750,000. We did not find these in public records. We have not asked the office or the companies for comment.</p>
<p><strong>What this does not show.</strong> Nothing here shows that the office or any company did anything wrong. We searched the web and X and found no earlier report about these orders.</p>
<p class="data-link"><a href="data/dc-film-office.json">Download the figures</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_two_cases_page.py">Page code</a></p>'''
    return shell(FILM_TITLE, 'DC spending · Film and TV office', lead, body, d['read'])


def auto():
    d = json.loads((DOCS / 'data/dc-auto-parts.json').read_text())
    rows = d['orders']
    listed = {c[0]: c for c in d['contracts']}
    paid = {}
    for r in rows:
        paid[r[2]] = paid.get(r[2], 0) + r[4]
    over = [c for c in listed if paid.get(c, 0) > listed[c][3]]
    assert over == ['CW123186', 'CW131490'], over
    lead = ('DC’s Public Works department has two auto parts contracts with NAPA’s parent company listed at $1 million each. Each was paid $2 million within a year. '
            'DC contracts above $1 million a year normally go to the Council. We found neither contract number in the list of filings sent to the Council, but most of its titles leave the number out.')
    body = f'''<h3>What do the records show?</h3>
<p>Since January 2024 the department has placed 12 orders of exactly $1,000,000 for NAPA parts, and {usd(round(sum(r[4] for r in rows)))} has been paid. Two contracts, {over[0]} and {over[1]}, each had two of those orders, and all four orders were paid in full. That is how the city’s contract field reads; four of the 12 orders cite contracts that are missing from its contract table.</p>
<figure>{limit_bars([(f'{c} · started {day(listed[c][1])}', paid[c], f'{c}: listed at {usd(listed[c][3])}, paid {usd(paid[c])}') for c in over], 1000000, 2200000)}<figcaption>Paid on each contract. Dashed line: the $1,000,000 listed for it in the city’s <a href="{d['sources']['contracts']}">contract table</a>. Orders are in the <a href="{link(d, [r[0] for r in rows if r[2] in over])}">city’s purchase records</a>.</figcaption></figure>
<h3>Why does $1 million matter?</h3>
<p>A DC contract that spends more than $1 million in 12 months <a href="{COUNCIL}">needs Council approval</a>. A contract for exactly $1 million does not. The rule applies to each contract, so several separate $1 million contracts are not a problem by themselves. In 2023 DC’s inspector general <a href="{OIG}">said</a> an early review suggested that contracts above $1 million without Council approval were a widespread problem. The contracts it counted were for schools, not Public Works.</p>
<h3>What could explain it?</h3>
<ul><li><strong>A change we cannot see.</strong> The ceilings may have been raised, with approval, in papers that are not in the public table.</li><li><strong>Filed another way.</strong> We searched the titles of <a href="data/dc-council-contract-history.json">8,013 contract filings</a> sent to the Council from 1999 to 17 December 2026, and Council web pages through a search engine. Neither contract number appeared. Most titles leave out the contract number, and we have not searched the Council’s bills and resolutions for these two.</li><li><strong>A larger contract ending.</strong> A $6 million contract, CW116016, ended in March 2025. The $1 million contracts, the first of which began that January, may have been a way to keep parts coming. In 2025 the department <a href="https://dccouncil.gov/wp-content/uploads/2025/06/KT0_FY26_Attachment-I.pdf">told the Council</a> it was looking for a parts supplier other than NAPA for fiscal 2026. It has since placed five more of these orders in that fiscal year.</li><li><strong>A shared purchasing agreement.</strong> Ten of the 12 <a href="{link(d, [r[0] for r in rows])}">order titles</a> name Sourcewell, which <a href="https://www.sourcewell-mn.gov/en-US/cooperative-purchasing-basics">bids out agreements</a> that other governments can use. That can explain how the supplier was chosen. It does not settle whether the Council needed to approve the amounts.</li></ul>
<p>The fire department’s NAPA contract shows one way this can be handled. In 2024 the Council took up an <a href="https://dccouncil.gov/legislative-requests-for-november-26-2024-legislative-meeting/">emergency approval of payments</a> on it.</p>
<h3>All 12 orders</h3>
{table(['Date', 'Order', 'Contract', 'Ordered', 'Paid', 'Last paid'], [(day(r[1]), r[0], r[2], usd(r[3]), usd(r[4]), day(r[5])) for r in rows])}
<p class="small"><a href="{link(d, [r[0] for r in rows])}">City records for these orders</a>; payments are in the <a href="{d['sources']['payments']}">payment search</a> by order number.</p>
<details><summary>The contracts as the city lists them</summary>{table(['Contract', 'Start', 'End', 'Listed amount', 'Title'], [(c[0], day(c[1]), day(c[2]), usd(c[3]), e(c[4])) for c in d['contracts']])}<p>No order cites CW124306. CW112199, CW114152, CW137193 and CW138207 are not in the contract table. CW131490 appears three times with different dates and the same amount; we show one row.</p></details>
<h3>What would answer the question?</h3>
<p>Both contracts with every change made to them, and what was sent to the Council. We have not asked the department or the company for comment.</p>
<p><strong>What this does not show.</strong> A missing filing in the lists we could search does not mean approval was missing. Nothing here shows that the department or the company did anything wrong.</p>
<p class="data-link"><a href="data/dc-auto-parts.json">Download the figures</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_two_cases_page.py">Page code</a></p>'''
    return shell(AUTO_TITLE, 'DC spending · Public Works contracts', lead, body, d['read'])


def main(check=False):
    ok = True
    for name, build in (('dc-film-office.html', film), ('dc-auto-parts.html', auto)):
        path, text = DOCS / name, build()
        if check:
            same = path.exists() and path.read_text() == text
            print(f'{name} is {"current" if same else "out of date"}')
            ok = ok and same
        else:
            path.write_text(text)
    return ok


if __name__ == '__main__':
    sys.exit(0 if main('--check' in sys.argv) else 1)
