"""Build the page of charts that sums up the spending checks (standard library only).

Usage: python3 scripts/spending_checks_page.py [--check]
Reads docs/data/spending-checks.json, which holds totals and no vendor names.
"""
import html
import json
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / 'docs'
TITLE = 'What did our checks of local spending find?'
e = html.escape


def totals(limit):
    return [sum(v) for v in zip(*limit['years'].values())]


def usd(n):
    return f'${n // 1000000} million' if n >= 1000000 else f'${n:,}'


def short(n):
    return f'${n / 1e6:g}m' if n >= 1000000 else f'${n / 1000:g}k'


def columns(limit):
    counts, top = totals(limit), max(totals(limit))
    edge = (limit['limit'] - limit['from']) // limit['step']
    bars = []
    for i, n in enumerate(counts):
        lo, hi = limit['from'] + i * limit['step'], limit['from'] + (i + 1) * limit['step']
        name = f'Above {usd(lo)}, up to {usd(hi)}: {n:,} orders' if hi < 1000000 else f'Above ${lo:,}, up to ${hi:,}: {n:,} orders'
        cls = ' class="hot"' if i == edge - 1 else ' class="over"' if i == edge else ''
        label = f'<b>{n:,}</b>' if i in (edge - 1, edge) else ''
        bars.append(f'<li{cls} style="--v:{n / top:.4f}" title="{e(name)}"><span class="skip">{e(name)}</span>{label}<i></i></li>')
    last = limit['from'] + len(counts) * limit['step']
    return (f'<div class="limit-chart"><h4>{usd(limit["limit"])} limit</h4><p class="small">Above it: {e(limit["above"])}</p>'
            f'<ol class="columns" style="--n:{len(counts)};--edge:{edge}">{"".join(bars)}</ol>'
            f'<p class="scale" aria-hidden="true"><span>{short(limit["from"])}</span><span>{short(limit["limit"])}</span><span>{short(last)}</span></p></div>')


def bars(rows, hot=()):
    top = max(n for _, n in rows)
    return '<ul class="bars">' + ''.join(
        f'<li{" class=hot" if i in hot else ""} title="{e(k)}: {n:,}"><span>{e(k)}</span><i style="--v:{n / top:.4f}"></i><b>{n:,}</b></li>'
        for i, (k, n) in enumerate(rows)) + '</ul>'


def ranges(rows):
    out = []
    for r in rows:
        top = max(r['found'], r['chance_high']) * 1.1
        pos = lambda v: f'{100 * v / top:.1f}%'
        text = f'{r["found"]} found; {r["chance_mean"]:.0f} expected, range {r["chance_low"]} to {r["chance_high"]}'
        out.append(f'<li title="{text}"><span>Just under {usd(r["limit"])}</span>'
                   f'<div class="range" aria-hidden="true"><i style="left:{pos(r["chance_low"])};right:{100 - 100 * r["chance_high"] / top:.1f}%"></i><u style="left:{pos(r["found"])}"></u></div><b>{text}</b></li>')
    return '<ul class="ranges">' + ''.join(out) + '</ul>'


def table(head, rows):
    return ('<div class="connection"><table><thead><tr>' + ''.join(f'<th>{e(h)}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{e(str(c))}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>')


def build():
    d = json.loads((DOCS / 'data/spending-checks.json').read_text())
    s, r, c, f = d['sources'], d['repeats'], d['contracts'], d['vendor_signs']
    edge = {l['limit']: (totals(l)[(l['limit'] - l['from']) // l['step'] - 1], totals(l)[(l['limit'] - l['from']) // l['step']]) for l in d['limits']}
    two = sum(n for k, n in f['by_number_of_signs'] if k in ('Two', 'Three or more'))
    open_contracts = sum(n for k, n in c['outcomes'][2:])
    lead = (f'DC orders pile up at or just under the city’s spending limits, and {open_contracts} of the '
            f'{c["checked"]:,} contracts we checked were paid past $1 million without a Council filing we could match to them. Repeat orders to one vendor are about as common as chance would produce. The open cases need records we do not have.')
    return f'''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{TITLE} — Science Sleuth</title><link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=3"><link rel="stylesheet" href="spending-checks.css"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Results so far</p>
<h2>{TITLE}</h2>
<p>{e(lead)}</p>
<p>Splitting one purchase into smaller orders can avoid bidding or a Council vote. We looked for signs of that, and for vendors that keep getting the same work, in DC’s public records. A flagged record is a question and not a finding, so this page gives totals. Two cases are worth investigating and have their own pages: <a href="dc-film-office.html">eight film office orders that total exactly $750,000</a> and <a href="dc-auto-parts.html">two $1 million auto parts contracts that were each paid $2 million</a>.</p>
<h3>Do orders pile up at or just under the limits?</h3>
<p>Yes, at all three limits. Above $95,000 and up to $100,000 there are {edge[100000][0]:,} orders, and in the $5,000 above there are {edge[100000][1]:,}. That alone is not wrong. Some orders are set at the limit itself, and an order can draw on a contract that was already bid. On our page about <a href="dc-100k-line.html">$100,000 orders</a>, 506 of 633 orders for exactly that amount cite a contract.</p>
<figure><div class="limit-charts">{''.join(columns(l) for l in d['limits'])}</div><figcaption>DC <a href="{s['dc_orders']}">purchase orders</a> by amount, fiscal 2022 to December 2026. Dark bars end at the limit and include orders for exactly that amount. Each chart has its own scale. The rules above each limit are in the city’s <a href="{s['quote_rule']}">small purchase regulation</a>, <a href="{s['small_purchase_law']}">purchasing law</a> and <a href="{s['council_law']}">Home Rule Act</a>. <a href="data/spending-checks.json">Counts by year</a>.</figcaption></figure>
<h3>Does one vendor get several orders just under a limit?</h3>
<p>Sometimes, but about as often as chance would produce. We looked for an agency giving the same vendor two or more similar orders within 30 days, each just under a limit and together above it. Many vendors charge the same price each time. Once that is allowed for, both counts fall inside the range chance produces.</p>
<figure>{ranges(r['rows'])}<figcaption>Dot: groups found among {r['orders_checked']:,} orders that cite no contract. Bar: the range from 200 random shuffles that keep each vendor’s usual prices.</figcaption></figure>
<p>A citywide count cannot clear or prove any single group. The law <a href="{s['small_purchase_law']}">bars dividing a purchase</a> to stay under $100,000, so the test is whether the orders were really one purchase. Requests and quotes would show that.</p>
<h3>Which contracts were paid past $1 million?</h3>
<p>We compared the city’s <a href="{s['contracts']}">contract table</a> with its orders and <a href="{s['payments']}">payments</a>. We found {c['flagged']} contracts listed at $1 million or less that were paid more than $1.1 million within 12 months. A DC contract that spends over $1 million in 12 months <a href="{s['council_law']}">needs Council approval</a>. The inspector general <a href="{s['inspector_general']}">raised the same issue in 2023</a>. {c['outcomes'][0][1]} have a possible timing explanation, {c['outcomes'][1][1]} have a matching filing and {open_contracts} are unresolved.</p>
<figure>{bars(c['outcomes'], (2, 3))}<figcaption>Dark bars are unresolved. Council filing titles often leave out the contract number, so a missing match does not mean approval was skipped.</figcaption></figure>
<h3>Do a few vendors get much of the work?</h3>
<p>Using the same city <a href="{s['contracts']}">contracts</a> and <a href="{s['dc_orders']}">orders</a>, we scored {f['vendors']:,} DC vendors on six signs, such as winning without open competition. {two} had two or more. A high score can have ordinary causes, so it only helps choose which records to read.</p>
<figure>{bars(f['by_number_of_signs'], (2, 3))}<figcaption>Vendors by number of signs. Dark bars have two or more.</figcaption></figure>
<details><summary>How many vendors showed each sign</summary>{table(['Sign', 'Vendors'], [(k, f'{n:,}') for k, n in f['signs']])}<p>A vendor can show more than one sign.</p></details>
<p><strong>What this does not show.</strong> The files we checked lack quotes, approvals, delivery records and most refunds. A clean result here does not clear a purchase, and an open one is only worth investigating.</p>
<details><summary>How the checks work</summary><p><strong>Orders.</strong> The city file held {d['orders']['rows']:,} rows and {d['orders']['distinct']:,} distinct orders when we saved it on 28 December 2026. Fiscal 2027 had only begun.</p><p><strong>Repeat orders.</strong> {e(r['rule'])} {e(r['chance_rule'])} An earlier version of this test ignored usual prices and made the groups look rarer than they are; we replaced it.</p><p><strong>Contracts.</strong> {e(c['rule'])}</p><p><strong>Limits.</strong> The specific cases behind the limits are on the pages about <a href="dc-100k-line.html">$100,000 orders</a>, <a href="dc-million-line.html">Council review</a> and <a href="dc-caps.html">why the caps exist</a>.</p></details>
<p class="data-link"><a href="data/spending-checks.json">Download the totals</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/spending_checks_page.py">Page code</a></p>
<p class="small">Records retrieved 28 December 2026. Page updated 30 December 2026.</p>
</main><footer><a href="https://github.com/pranava0x0/sciencesleuth">Code & source data</a></footer><script src="navigation.js?v=3" defer></script></body></html>
'''


def main(check=False):
    out, text = DOCS / 'spending-checks.html', build()
    if check:
        ok = out.exists() and out.read_text() == text
        print('page is current' if ok else 'page is out of date')
        return ok
    out.write_text(text)
    return True


if __name__ == '__main__':
    sys.exit(0 if main('--check' in sys.argv) else 1)
