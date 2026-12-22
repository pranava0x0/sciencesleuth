"""Build the card-outlier page from frozen inputs in data/evidence/dc-card-outliers/.

Three checks from the GAO purchase card audit guide that the card-limit page does not cover:
charges far above the card limits, identical charges on the same day, and merchant categories
auditors watch. Inputs were read from the city's card transactions layer in a browser and
transcribed. Standard library only. Run: python3 scripts/dc_card_outliers.py
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'data/evidence/dc-card-outliers'
DOCS = ROOT / 'docs'
e = html.escape
GAO = 'https://www.gao.gov/assets/a76724.html'
DODIG = 'https://www.dodig.mil/Portals/48/Documents/Components/PO/APO/Fraud-Resources/GenFraudScenarios/PurchaseCards.pdf'
OCP_PHQ = 'https://dccouncil.gov/wp-content/uploads/2026/02/OCP-FY25-26-Performance-Oversight-Pre-Hearing-Questions.pdf'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
AG = {'Department of Public Works': 'Public Works', 'Metropolitan Police Department': 'Police', 'DEPUTY MAYOR FOR PUBLIC SAFETY & JUSTICE': 'Deputy Mayor for Public Safety',
      'Department of Youth Rehabilitation Services': 'Youth Rehabilitation Services', 'Department of Motor Vehicles': 'Motor Vehicles',
      'Office of the Tenant Advocate': 'Tenant Advocate', 'District of Columbia Public Schools': 'DCPS', 'Commission on Arts & Humanities': 'Arts and Humanities',
      'Office of the Mayor': "Mayor's office", 'Department of Parks & Recreation': 'Parks and Recreation', 'Office of Administrative Hearings': 'Administrative Hearings'}
SELLER = {'MASTERS': 'Masters (auto and truck dealer code)', 'US MINT COIN SALES-HQ': 'US Mint coin sales', 'AMK WEW CC CATERING': 'Convention center catering',
          'CHILDRENS NATL.MEDICAL': "Children's National hospital", 'APPLE FORD OF LYNCHBUR': 'Apple Ford of Lynchburg', 'S COMM INC': 'S Comm Inc',
          'HOTEL ARBORETUM': 'Hotel Arboretum', 'IN *EDCONNECTIVE': 'EdConnective', 'TST* BLUEJACKET': 'Bluejacket', 'TST* PENN SOCIAL': 'Penn Social',
          'IVY CITY TAVERN': 'Ivy City Tavern', 'SQ *GREENSPUR INC': 'Greenspur', 'TST* UNION STAGE PRESE': 'Union Stage', 'TAFFERS TAVERN- PENN C': "Taffer's Tavern"}
CAT = {'GIFT CARD NOVELTY AND SOUVENIR SHOPS': 'Gift, novelty and souvenir shops', 'CLUBS-CNTRY MBRSHIP(ATHLET REC SPRTS PRIVATE GOLF': 'Clubs and private golf',
       'BAR LOUNGE DISCO NIGHTCLUB TAVERN-ALCOHOLIC DRINKS': 'Bars and nightclubs', 'BARBER AND BEAUTY SHOPS': 'Barber and beauty shops',
       'HEALTH AND BEAUTY SPAS': 'Health and beauty spas', 'CLOCK JEWELRY WATCH AND SILVERWARE STORE': 'Jewelry and watch stores', 'CRUISE LINES': 'Cruise lines',
       'TIMESHARES': 'Timeshares', 'PACKAGE STORES BEER WINE LIQUOR': 'Liquor stores'}


def long_date(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def money(x):
    return f'${x / 1e6:.1f}m' if x >= 1e6 else f'${x:,.0f}'


def load(n):
    return json.loads((EV / n).read_text())


def build():
    over, dup, mcc = load('over-limit.json'), load('identical-charges.json'), load('merchant-categories.json')
    pairs = over['pairs']
    masters = [r for r in over['rows'] if r['vendor'] == 'MASTERS']
    mint = [r for r in over['rows'] if r['vendor'].startswith('US MINT')]
    out = dict(retrieved=over['retrieved'], layer=over['layer'], recheck=load('live-recheck.json'), over_limit=dict(summary=over['summary'], pairs=pairs,
               pairs_total=round(sum(p['total'] for p in pairs), 2), masters=dict(count=len(masters), total=round(sum(r['amount'] for r in masters), 2),
               date=masters[0]['date'], objectids=[r['objectid'] for r in masters], mcc=masters[0]['mcc']),
               mint=dict(count=len(mint), total=round(sum(r['amount'] for r in mint), 2), first=min(r['date'] for r in mint), last=max(r['date'] for r in mint)),
               pass_check=over['pass_check']), identical=dup, merchant_categories=mcc)
    (DOCS / 'data').mkdir(exist_ok=True)
    (DOCS / 'data/dc-card-outliers.json').write_text(json.dumps(out, indent=2) + '\n')
    (DOCS / 'dc-card-outliers.html').write_text(page(out))


def table(head, rows):
    return f'<div class="connection"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{"".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)}</tbody></table></div>'


def page(d):
    o = d['over_limit']
    s10, s5 = o['summary']['over_10000'], o['summary']['5000_to_10000']
    m, mint = o['masters'], o['mint']
    pair_rows = [[e(AG.get(p['agency'], p['agency'])), e(SELLER.get(p['vendor'], p['vendor'])), f"{p['count']}", money(p['total'])] for p in o['pairs']]
    dup = d['identical']
    dup_rows = [[e(AG.get(g['agency'], g['agency'])), e(SELLER.get(g['vendor'], g['vendor'])), long_date(g['date']), f"{g['count']} × ${g['amount']:,.0f}"] for g in dup['largest']]
    mc = d['merchant_categories']
    cat_rows = [[e(CAT.get(c['mcc'], c['mcc'])), f"{c['count']}", money(c['total'])] for c in mc['by_category']]
    bars = mc['bar_category_examples']
    casino = mc['casino_hotels']
    bar_names = ', '.join(f"{e(SELLER.get(b['vendor'], b['vendor']))} ({e(AG.get(b['agency'], b['agency']))})" for b in bars[:5])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Which DC card charges stand out for reasons other than the limit? — Science Sleuth</title><meta name="description" content="Card charges far above the card limits, identical charges on the same day, and merchant categories auditors watch, in DC's public card records for 2022–2025."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Government purchase cards</p>
<h2>Which DC card charges stand out for reasons other than the limit?</h2>
<p>Two sets of charges stand out in DC's public card records for 2022–2025. Public Works has {m['count']} charges totaling {money(m['total'])} with one auto and truck dealer on {long_date(m['date'])}, and the police department has {mint['count']} charges totaling {money(mint['total'])} with US Mint coin sales. Each is far above the $5,000 single-purchase limit that applied then. The <a href="{GAO}">GAO purchase card audit guide</a> lists both checks used here: charges above the limit, and several charges for the same amount.</p>
<h3>Which charges are far above the card limits?</h3>
<p>{s10['count']} charges in 2022–2025 are over $10,000 ({money(s10['total'])}), and {s5['count']} more fall between $5,000 and $10,000 ({money(s5['total'])}). Some cards carry higher limits; OCP's answers to the Council refer to separate citywide and emergency cards (<a href="{OCP_PHQ}">question 45</a>). Six agency and seller pairs account for {money(o['pairs_total'])} of the charges over $10,000.</p>
{table(['Agency', 'Seller', 'Charges over $10,000', 'Total'], pair_rows)}
<p>The Public Works charges are ten for $88,300 and one for $35,320, all dated {long_date(m['date'])} and filed under auto and truck dealers. Nine of their record numbers run in sequence. {e(o['pass_check'])} The record lists the seller’s state as Missouri. The $35,320 is exactly 4 percent of the other ten combined ($883,000), so the likeliest reading is ten vehicles at one price plus a card fee, on a card with a raised limit. No record we found confirms that; the card statement would.</p>
<p>The police charges are nine for $24,960 from {long_date(mint['first'])} to 1 December 2022 and one for $16,000 in May 2023, filed under government services. The record does not say what was bought. A $640 credit from the same seller is dated 5 December 2022.</p>
<h3>Which charges repeat the same amount on the same day?</h3>
<p>Mostly ones with a plain explanation. Among charges of $2,000 or more, the groups of three or more identical charges with one seller on one day are mostly hotel nights on the Tenant Advocate's cards, conference registrations at one fee per person, and card-dispute rebills. The Public Works and police groups above are the exceptions.</p>
{table(['Agency', 'Seller', 'Date', 'Charges'], dup_rows)}
<h3>Which charges fall in merchant categories auditors watch?</h3>
<p>Few, and they are small. The <a href="{GAO}">GAO guide</a> and the <a href="{DODIG}">Defense Department inspector general</a> suggest pulling charges whose merchant category points to personal goods. In 2022–2025, the categories below hold about $360,000 in all. Hotel-casino codes such as Bellagio or Harrah's are lodging codes, used mostly for conference travel ({casino['count']} charges, {money(casino['total'])}), so they are left out.</p>
{table(['Merchant category', 'Charges', 'Total'], cat_rows)}
<p>The largest charges in the bar category are mostly event spaces and restaurants: {bar_names}. A category describes the seller, not the purchase, so none of these shows personal use.</p>
<p>Public records explain some of these charges and leave others open. The convention center catering charge was posted on 4 April 2025, five days before the Mayor's Salute to Public Service there on 9 April, and the Tenant Advocate's hotel charges follow displacements its emergency housing program covers. The Public Works and police charges have no public explanation (<a href="dc-case-studies.html">case studies</a>).</p>
<p><strong>What this does not show.</strong> The card file names no cardholder and no item. We have not seen statements, receipts or limit approvals for any of these charges, and none is a finding of misuse.</p>
<details><summary>Method, limits and sources</summary><p>Grouped queries on the city's <a href="{d['layer']}">card transactions layer</a> were read in a browser on {long_date(d['retrieved'])} and saved as <a href="https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/dc-card-outliers">frozen inputs</a>. On {long_date(d['recheck']['date'])} the same queries were run by script against the live layer and returned the same counts and totals. Years are calendar years by transaction date. The over-limit counts include charges after the late-October 2025 move to a $10,000 limit; every charge in the table is over $10,000. The identical-charge check covers charges of $2,000 or more. The merchant-category check matched words such as liquor, bar, jewelry, beauty, golf, gift, cruise and timeshare in the category name. Seller names that look like a private person are not shown. The card data is missing most of December 2024 and February 2023.</p><p><a href="data/dc-card-outliers.json">Results file</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_card_outliers.py">Reproduction code</a></p><p>This page was drafted with an AI assistant (Claude).</p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(d['retrieved'])}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''


if __name__ == '__main__':
    build()
