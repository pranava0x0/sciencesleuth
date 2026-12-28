"""Build the four-vendor comparison page from frozen inputs in data/evidence/dc-vendors/.

Inputs were read from the city's map server (purchase orders and card charges, grouped by
agency and year), the DC Auditor's FY2025 payment CSV and the repository's Council contract
catalog. Standard library only. Run: python3 scripts/dc_vendors.py
"""
import html
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'data/evidence/dc-vendors/profiles.json'
DOCS = ROOT / 'docs'
LIMS = 'https://lims.dccouncil.gov/Legislation/'
e = html.escape
AGENCY = {'DDOT': 'the transportation department (DDOT)', 'DOES': 'the employment services department (DOES)', 'DCPS': 'DC Public Schools', 'DHS': 'the Department of Human Services', 'DGS': 'the Department of General Services'}

PAGES = {  # where the site already covers each vendor
    'ABC Technical Solutions': ('dc-card-limits.html', 'card charges just under $5,000'),
    'SAMU First Response / SAMU Foundation': ('dc-million-line.html', 'orders just under $1 million'),
    'MDM Office Systems': ('dc-card-limits.html', 'card charges just under $5,000 (Bayne and MDM section)'),
    'Bayne LLC': ('dc-card-limits.html', 'card charges just under $5,000 (Bayne and MDM section)'),
}
SHORT = {'ABC Technical Solutions': 'ABC Technical Solutions', 'Bayne LLC': 'Bayne', 'MDM Office Systems': 'MDM Office Systems',
         'SAMU First Response / SAMU Foundation': 'SAMU First Response'}


def long_date(iso):
    y, m, dd = iso.split('-')
    return f"{int(dd)} {['January','February','March','April','May','June','July','August','September','October','November','December'][int(m) - 1]} {y}"


def money(x):
    return f'${x / 1e6:.1f}m' if x >= 1e6 else f'${x:,.0f}'


def summarize(v):
    po = [r for r in v['purchase_orders']['rows'] if r['agency']]
    blank = [r for r in v['purchase_orders']['rows'] if not r['agency']]
    by_ag = Counter()
    for r in po:
        by_ag[r['agency']] += r['total']
    card = v['card']['rows']
    card_ag = Counter()
    for r in card:
        card_ag[r['agency']] += r['total']
    odca = v['odca_fy25']['rows'][0] if v['odca_fy25']['rows'] else None
    years = sorted({r['year'] for r in po})
    return dict(name=v['name'], short=SHORT[v['name']], orders=sum(r['rows'] for r in po), order_total=round(sum(r['total'] for r in po), 2),
                blank_rows=sum(r['rows'] for r in blank), blank_total=round(sum(r['total'] for r in blank), 2),
                agencies=len(by_ag), top_agencies=[[a, round(t, 2)] for a, t in by_ag.most_common(3)], order_years=years,
                card_charges=sum(r['charges'] for r in card), card_total=round(sum(r['total'] for r in card), 2),
                card_top=[[a, round(t, 2)] for a, t in card_ag.most_common(1)], dcps_card=sum(r['charges'] for r in card if r['agency'] == 'District of Columbia Public Schools'),
                odca_fy25=odca['supplier_total_cleared'] if odca else None, odca_rank=odca['rank_by_total_received'] if odca else None,
                council=[dict(number=c['number'], date=c.get('introduction_date') or c.get('introduced'), title=c['title']) for c in v['council_filings']],
                library_mentions=len(v['library_mentions']), notes=v['notes'], page=PAGES[v['name']],
                po_query=v['purchase_orders']['query_url'], card_query=v['card']['query_url'])


def build():
    src = json.loads(EV.read_text())
    rows = [summarize(v) for v in src['vendors']]
    sos = src.get('standard_office_supply_card')
    out = dict(standard_office_supply_card=sos, retrieved=src['retrieved'], title='Four vendors in purchase orders, card charges, payments and Council filings', vendors=rows,
               sources=dict(purchase_orders='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16',
                            card='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Public_Service_WebMercator/MapServer/50',
                            odca='https://dcauditor.org/wp-content/uploads/2026/11/FY25-ODCA-Payment-Dashboard-Data.csv',
                            council_catalog='data/dc-council-contract-history.json', frozen='https://github.com/pranava0x0/sciencesleuth/blob/main/data/evidence/dc-vendors/profiles.json'),
               reproduce='python3 scripts/dc_vendors.py')
    (DOCS / 'data/dc-vendors.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'dc-vendors.html').write_text(page(out))
    return out


def page(d):
    V = {v['short']: v for v in d['vendors']}
    abc, bay, mdm, samu = V['ABC Technical Solutions'], V['Bayne'], V['MDM Office Systems'], V['SAMU First Response']
    head = ['Vendor', 'Orders 2022–2025', 'Card charges 2022–2025', 'Paid in FY2025', 'Council filings']
    body = ''.join(
        f"<tr><td>{e(v['short'])}</td><td>{v['orders']:,} ({money(v['order_total'])})</td><td>{v['card_charges']:,}"
        f"{' (' + money(v['card_total']) + ')' if v['card_charges'] else ''}</td><td>{money(v['odca_fy25']) if v['odca_fy25'] else '—'}</td><td>{len(v['council'])}</td></tr>"
        for v in d['vendors'])
    table = f'<div class="connection"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{body}</tbody></table></div>'
    filings = lambda v: ', '.join(f'<a href="{LIMS}{e(c["number"])}">{e(c["number"])}</a> ({e(c["date"][:4])})' for c in sorted(v['council'], key=lambda c: c['date']))
    sources = ''.join(f"<li>{e(v['short'])}: <a href=\"{e(v['po_query'])}\">order query</a> · <a href=\"{e(v['card_query'])}\">card query</a></li>" for v in d['vendors'])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>How much did DC spend with four vendors from these checks? — Science Sleuth</title><meta name="description" content="Purchase orders, card charges, Auditor payment totals and Council filings for ABC Technical Solutions, Bayne, MDM Office Systems and SAMU First Response."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Vendor records</p>
<h2>How much did DC spend with four vendors from these checks?</h2>
<p>Four companies come up in the checks on this site. Each record set counts something different: purchase orders are commitments, card charges are small purchases, and the DC Auditor's figure is money actually paid in fiscal 2025. They should not be added together.</p>
{table}
<p class="small">Order counts are order rows, including cancelled and zero-amount rows, from the <a href="{d['sources']['purchase_orders']}">city's purchase-order records</a>. Card counts are from the <a href="{d['sources']['card']}">card transactions layer</a>. The Council filings column counts proposed contracts in the Council's legislation list whose title names the vendor; a contract approved under another name, by emergency act or below the $1 million filing threshold is not counted. Paid amounts are cleared payments in the <a href="{d['sources']['odca']}">DC Auditor's fiscal 2025 data</a>, which do not include card charges.</p>
<p>What the orders were for, which contracts they cite and who each vendor is: <a href="dc-vendor-profiles.html">what DC bought from these vendors</a>.</p>
<h3>What does each record set show for these vendors?</h3>
<p><strong>ABC Technical Solutions</strong> sells to {abc['agencies']} agencies by purchase order, most to {e(AGENCY.get(abc['top_agencies'][0][0], abc['top_agencies'][0][0]))} and {e(AGENCY.get(abc['top_agencies'][1][0], abc['top_agencies'][1][0]))}. It has {abc['card_charges']} card charges, {abc['dcps_card']} of them at DC Public Schools. No Council filing names it. Its card charges just under $5,000 are covered on <a href="{abc['page'][0]}">the card-limit page</a>.</p>
<p><strong>SAMU First Response</strong> has {samu['orders']} orders, all from the Department of Human Services in {samu['order_years'][0]}–{samu['order_years'][-1]}, and was paid {money(samu['odca_fy25'])} in fiscal 2025. The Council's contract list has no filing naming it; the emergency act that approved one SAMU contract in 2023 is covered on <a href="{samu['page'][0]}">the $1 million page</a>.</p>
<p><strong>Bayne</strong> has {bay['orders']} orders across {bay['agencies']} agencies and no card charges in these years. The Council received one proposed Bayne contract a year from 2020 to 2024: {filings(bay)}.</p>
<p><strong>MDM Office Systems</strong> has {mdm['orders']} orders and no card charges under its own name. Its Council filings are all from 2006 to 2009: {filings(mdm)}. Two of those titles describe it as doing business as Standard Office Supply; the card data has 2,266 charges ($1.7m) under Standard Office Supply names in 2022–2025, but nothing in the card data links them to MDM, so they are not counted here. Only {d['standard_office_supply_card']['dcps']['near_4900_4999']} of the {d['standard_office_supply_card']['dcps']['charges']} at DCPS fall from $4,900 to $4,999.99.</p>
<p><strong>What this does not show.</strong> None of these figures is a finding of wrongdoing. Totals are commitments or payments, not losses, and we have not read the contracts behind them.</p>
<details><summary>Method, limits and sources</summary><p>Orders and card charges were grouped by agency and year on the city's map server and read in a browser on {long_date(d['retrieved'])}, then saved as <a href="{d['sources']['frozen']}">frozen inputs</a>. Supplier names were matched by pattern and checked by hand; names that belong to other companies were dropped. The order records repeat every Youth Rehabilitation Services order with a blank agency name; rows with no agency name ({abc['blank_rows']} for ABC, {mdm['blank_rows']} for MDM) are left out. The records keep only the latest version of a revised order, so each order counts once at its current total. Cancelled and zero-amount rows are included here, which is why SAMU has 37 rows on this page and 36 orders on the $1 million page. A rerun from a full download on 20 December 2026 returned the same four row counts and totals. Auditor payment rows were copied from the published CSV. Council filings are titles in the Council's contract list that name the vendor; audit and ethics report titles were also searched and none names these vendors, but report text was not searched.</p><ul class="small">{sources}</ul><p><a href="data/dc-vendors.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_vendors.py">Reproduction code</a></p><p>This page was drafted with an AI assistant (Claude).</p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(d['retrieved'])}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


if __name__ == '__main__':
    o = build()
    for v in o['vendors']:
        print(v['short'], v['orders'], round(v['order_total']), v['card_charges'], v['odca_fy25'], len(v['council']))
