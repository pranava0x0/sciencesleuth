"""Build docs/dc-caps.html: why each DC spending cap exists, how agencies lawfully pass it, who approves
that, and whether passing it matters, from data/evidence/dc-caps/caps.json and the newest detector run.
Run scripts/run_detectors.py first. Standard library only."""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/data'
REPO = 'https://github.com/pranava0x0/sciencesleuth'
e = html.escape
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
AG = {'Department of Public Works': 'Public Works', 'Unknown New Agency': 'Agency not named in the file', 'Metropolitan Police Department': 'Police',
      'Office of Contracting & Procurement': 'Contracting and Procurement', 'District of Columbia Public Schools': 'DCPS',
      'Child & Family Services Administration': 'Child and Family Services', 'Office of the Secretary': 'Office of the Secretary',
      'DEPUTY MAYOR FOR PUBLIC SAFETY & JUSTICE': 'Deputy Mayor for Public Safety and Justice', 'Department of Youth Rehabilitation Services': 'Youth Rehabilitation Services',
      'Fire & Emergency Medical Services': 'Fire and EMS', 'Office of the Mayor': "Mayor's office", 'Office of the State Superintendent of Education': 'OSSE',
      'Department of Parks & Recreation': 'Parks and Recreation', 'Homeland Security/Emergency Management': 'Homeland Security and Emergency Management',
      'Department of Employment Services': 'Employment Services', 'DC National Guard': 'National Guard', 'Commission on Arts & Humanities': 'Arts and Humanities',
      'DDOT': 'Transportation (DDOT)', 'DCPL': 'Public Library', 'DOEE': 'Energy and Environment', 'DHS': 'Human Services', 'OUC': 'Unified Communications',
      'DGS': 'General Services', 'CFSA': 'Child and Family Services', 'DOES': 'Employment Services', 'DMV': 'Motor Vehicles', 'HBX': 'Health Benefit Exchange',
      'OCTO': 'Chief Technology Officer'}
SELLER = {'AMK WEW CC CATERING': 'Convention center catering', "IN *PINKE'S E.A.T.S LL": "Pinke's E.A.T.S.", 'TST* RED ROOSTER - OVE': 'Red Rooster Overtown',
          'US MINT COIN SALES-HQ': 'US Mint coin sales', 'CROWN AWARDS INC': 'Crown Awards'}
CAT = {'CATERERS': 'Caterers', 'EATING PLACES RESTAURANTS': 'Restaurants', 'FAST FOOD RESTAURANTS': 'Fast food', 'GROCERY STORES SUPERMARKETS': 'Grocery stores',
       'BAKERIES': 'Bakeries'}


def ag(a):
    return e(AG.get(a, a))


def long_date(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def money(x):
    return f'${x / 1e6:,.1f}m' if abs(x) >= 1e6 else f'${x:,.0f}'


def table(head, rows):
    return ('<div class="connection"><table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>')


def rule_block(cap, src):
    audits = ''.join(f'<li><a href="{e(src[s]["url"])}">{e(src[s]["name"])}</a> ({e(src[s]["date"])}): {e(f)}</li>' for s, f in cap['audits'])
    return (f'<ul><li><strong>Why it exists:</strong> {e(cap["why"])}</li><li><strong>How an agency can lawfully go past it:</strong> {e(cap["lawful_exceedance"])}</li>'
            f'<li><strong>Who approves:</strong> {e(cap["who_approves"])}</li><li><strong>What the public record shows:</strong> {e(cap["public_record"])}</li></ul>'
            f'<details><summary>What audits found before</summary><ul>{audits}</ul></details>')


def build():
    latest = json.loads((DATA / 'detectors/latest.json').read_text())
    folder = DATA / latest['folder']
    r = {n: json.loads((folder / f'{n}.json').read_text())['result'] for n in ('card_cap', 'card_food', 'card_awards', 'order_council', 'card_splits', 'card_bunching')}
    caps = json.loads((ROOT / 'data/evidence/dc-caps/caps.json').read_text())
    src, by = caps['sources'], {c['id']: c for c in caps['caps']}
    run_date = latest['run_date']
    cc, fo, aw, oc = r['card_cap'], r['card_food'], r['card_awards'], r['order_council']
    yrs = {y['year']: y for y in cc['by_year']}
    recent = [yrs[y] for y in (2022, 2023, 2024, 2025)]
    early = [yrs[y] for y in range(2009, 2014)]
    snow = cc['emergency_2016']
    year_rows = [[str(y['year']), f"${y['limit_at_year_end']:,}", f"{y['over_n']:,}", money(y['over_total']), f"{y['share_of_charges']:.2%}", f"{y['share_of_dollars']:.1%}"]
                 for y in cc['by_year'] if y['year'] <= 2025]
    agency_rows = [[ag(f['agency']), f"{f['charges']}", money(f['total']), f"${f['largest']:,.2f}"] for f in cc['flags']]
    food_rows = [[e(CAT.get(c[0], c[0])), f'{c[1]:,}', money(c[2]), f'${c[3]:,.2f}'] for c in fo['categories']]
    food_flags = [[ag(f['agency']), e(SELLER.get(f['vendor'], f['vendor'].title())), long_date(f['date']), f"${f['amount']:,.2f}", e(f['public_context'])] for f in fo['flags']]
    mint = [x for x in aw['over_card_limit'] if x[2] == 'US MINT COIN SALES-HQ']
    mint_t = sum(x[4] for x in mint)
    near = ', '.join(f'{ag(a)} {n}' for a, n in aw['near_limit']['by_agency'])
    kinds = oc['kinds']
    order_rows = [[e(o['po']), ag(o['agency']), money(o['amount']), e(kinds.get(o['kind'], o['kind'])), e(o['note']),
                   ', '.join(f'<a href="https://lims.dccouncil.gov/Legislation/{e(x[0])}">{e(x[0])}</a>'
                             + (' (for a different contract)' if x[2].startswith('Different contract') else '') for x in o['records']) or 'None']
                  for o in oc['orders']]
    lc = oc['line_comparison']
    cnt = oc['counts']
    fort = next(o for o in oc['orders'] if o['contract'] == 'DCKA-2018-C-0006')
    big_food = [f for f in fo['flags']]
    food_ctx = sum(1 for f in big_food if f['public_context'] != 'none found')
    catering = max(big_food, key=lambda f: f['amount'])
    words = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine'}
    num = lambda n: words.get(n, str(n))
    sp, bu = r['card_splits'], r['card_bunching']
    total_dollars = cc['total'] / cc['share_of_dollars']
    summary = [
        ['<a href="#card-limit">Card limit</a>', f"{cc['charges']} charges, {money(cc['total'])} in 2022–2025", 'Small and below 2009–2013 levels, but rising each year; approvals are not public'],
        ['<a href="#council">$1 million Council approval</a>', f"{len(oc['orders'])} most-revised large orders checked", f"The largest money: {oc['counts']['after_the_fact']} approved after the work began, {oc['counts']['none_found']} with no filing found"],
        ['<a href="#food">Food</a>', f"{fo['charges']:,} charges, {money(fo['total'])}", f'Mostly small; {num(len(big_food))} charges of $10,000 or more, {num(food_ctx)} with public context'],
        ['<a href="#awards">Award items ($50)</a>', f"{aw['charges']} charges, {money(aw['total'])}", f"The cap cannot be tested; Police coin purchases are {mint_t / aw['total']:.0%} of the money"],
        ['<a href="#splitting">Splitting</a>', f"{len(sp['flags'])} same-day groups outside hotels, travel, registrations and online marketplaces", 'A pile-up under $5,000 that is larger at a few agencies'],
    ]
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Why do DC's spending caps exist, and does passing them matter? — Science Sleuth</title><meta name="description" content="The card limit, the food rule, the $50 award cap, the splitting rule and Council approval over $1 million: why each exists, how agencies lawfully pass it, and how often they do."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Spending caps</p>
<h2>Why do DC's spending caps exist, and does passing them matter?</h2>
<p>Each cap keeps a kind of spending inside a check: competition for card buys, the Council for contracts over $1 million, and narrow exceptions for food and gifts. Agencies can pass most of them lawfully with an approval, but for card limits, food and awards those approvals are not published. Of the five, the $1 million Council rule involves the most money, and it is the one where public records show approvals given after the work began.</p>
{table(['Cap', 'What the checks found', 'Does it matter?'], summary)}

<h3 id="card-limit">Why does the card limit exist, and how often is it passed?</h3>
<p>{e(by['card_limit']['cap'])}. Sources: the <a href="https://cfo.dc.gov/sites/default/files/dc/sites/ocfo/publication/attachments/Final%20Report%20OLG%20P-Card%20Audit.pdf">2021 CFO audit</a> (PDF p. 6) and <a href="https://lims.dccouncil.gov/Hearings/API/Public/DownloadAttachment/150FE589-4E5E-4EB6-9B52-6764F4F6742B">OCP's oversight attachments</a> (PDF p. 252).</p>
{rule_block(by['card_limit'], src)}
<p><strong>How often:</strong> {cc['charges']} charges in 2022–2025 were above the default limit on their date, {money(cc['total'])} or {cc['share_of_dollars']:.1%} of card dollars. The share of charges rose each year, from {recent[0]['share_of_charges']:.2%} in 2022 to {recent[3]['share_of_charges']:.2%} in 2025. From 2009 to 2013, when the limit was $2,500, it was {min(y['share_of_charges'] for y in early):.1%} to {max(y['share_of_charges'] for y in early):.1%} of charges.</p>
<p><strong>Is it a big deal?</strong> Mostly not, on size. The FY2012 auditors, who checked charges against each cardholder's own limit, reported charges past those limits totaling $11,850. The file shows {yrs[2012]['over_n']} charges ({money(yrs[2012]['over_total'])}) in calendar 2012 above the $2,500 default. The gap suggests most charges above the default were on cards with raised limits, though the auditors may have tested a sample. The exceptions worth asking about are the few far above any ordinary raised limit: Public Works' dealer charges, a {money(catering['amount'])} catering charge and the Police coin purchase, each in the <a href="dc-case-studies.html">case studies</a>.</p>
<p><strong>Emergencies:</strong> in 2016, {snow['charges']} Contracting and Procurement charges over $5,000 from mid-January to May total {money(snow['total'])}, paid to snow-removal, equipment and paving firms after Winter Storm Jonas. That is most of the {money(yrs[2016]['over_total'])} above the limit that year. The DC Auditor reviewed that spending and found the cards were briefly shut off at their maximum limit; the Chief Procurement Officer had waived card rules for the emergency. The COVID-19 emergency does not appear at all. The inspector general counted about $244 million paid with emergency cards from March 2020 to September 2021, with limits lifted, but the public card file holds {money(yrs[2020]['all_total'])} in all charges for 2020 and {money(yrs[2021]['all_total'])} for 2021. The emergency cards are not in the public file.</p>
{table(['Agency', 'Charges past the limit, 2022–2025', 'Total', 'Largest'], agency_rows)}
<details><summary>Charges past the limit in effect, by year</summary>{table(['Year', 'Default limit at year end', 'Charges past it', 'Total', 'Share of charges', 'Share of dollars'], year_rows)}<p>The limit rose from $2,500 to $5,000 on 2 September 2014, so 2014 mixes both. The $10,000 limit from 29 October 2025 rests on one Contracting and Procurement attachment, not a policy text, so the 2025 count is less certain. 2026 is partial and left out.</p></details>

<h3 id="council">Why do contracts over $1 million need Council approval, and do the biggest orders have it?</h3>
<p>{e(by['council_1m']['cap'])}.</p>
{rule_block(by['council_1m'], src)}
<p><strong>What the checks found:</strong> we searched the Council's records for the contract number on each of the {len(oc['orders'])} orders of $1 million or more with the most versions. {oc['counts']['each_step']} have a filing for each option or increase. {oc['counts']['after_the_fact']} were approved after the work began, through acts that pay for "goods and services received and to be received". {num(cnt['filed_amount_exceeded']).capitalize()} {'is' if cnt['filed_amount_exceeded'] == 1 else 'are'} above the amount the Council received. {num(cnt['term_unclear']).capitalize()} cannot be checked against the term the Council received: the order file shows only each order's latest revision date, which falls near or after the end of the term, and that is not the award date. {cnt['none_found']} have no filing that names the number, including the {money(fort['amount'])} order at Transportation for the I-295/Malcolm X Avenue interchange (<a href="dc-case-studies.html#fort-myer">case study</a>). One number looks like a grant.</p>
<p><strong>Is it a big deal?</strong> Yes, more than the other caps. The sums are in the millions, the inspector general called contracts over $1 million without approval "pervasive" in 2023, and DCPS alone awarded 46 non-emergency contracts over $1 million, about $350 million, without pre-approval. After-the-fact approval is lawful, but the Council then approves money already spent. In the $1 million line study, {lc['just_over']['found']} of {lc['just_over']['searched']} orders just over $1 million that we searched had a filing, against {lc['just_under']['found']} of {lc['just_under']['searched']} just under it. Only {lc['just_over']['searched']} of the {lc['just_over']['orders']} orders just over the line were searched, and they were not chosen at random, so this is a rough check rather than a measure.</p>
<details><summary>The {len(oc['orders'])} orders and their Council records</summary>{table(['Order', 'Agency', 'Amount', 'What the records show', 'Note', 'Council filings'], order_rows)}<p>Searched in the Council's legislative system on 20 December 2026 with document text included. A filing that writes the number differently would be missed.</p></details>

<h3 id="food">Why can't agencies buy food for staff, and how much food do cards buy?</h3>
<p>{e(by['food']['cap'])}.</p>
{rule_block(by['food'], src)}
<p><strong>How much:</strong> {fo['charges']:,} charges at caterers, restaurants, fast food, bakeries and grocery stores in 2022–2025 total {money(fo['total'])}, about {fo['total'] / total_dollars:.1%} of card dollars. Parks and Recreation spends the most, which may reflect its programs for residents.</p>
<p><strong>Is it a big deal?</strong> Mostly not, on size. {num(len(big_food)).capitalize()} charges reach $10,000; {num(food_ctx)} {'has' if food_ctx == 1 else 'have'} public context and {num(len(big_food) - food_ctx)} {'does' if len(big_food) - food_ctx == 1 else 'do'} not. Past audits questioned $145,193 in staff food during the 2016 storm and $426,638 in catering during COVID-19, so large catering charges are where past problems were found.</p>
{table(['Seller category', 'Charges', 'Total', 'Largest'], food_rows)}
{table(['Agency', 'Seller', 'Date', 'Amount', 'Public context'], food_flags)}

<h3 id="awards">Why is a gift to an employee capped at $50, and what do award purchases look like?</h3>
<p>{e(by['awards']['cap'])}.</p>
{rule_block(by['awards'], src)}
<p><strong>What the checks found:</strong> {aw['charges']} charges at trophy, plaque, medal and engraving sellers and the US Mint total {money(aw['total'])} in 2022–2025. Police coin purchases from the US Mint are {money(mint_t)} of that, in {len(mint)} charges. {aw['near_limit']['charges']} award charges sit between $4,500 and $4,999.99 ({near}); Parks and Recreation and DCPS run youth sports and school events, where trophies go to residents rather than employees; we have not checked these charges one by one.</p>
<p><strong>Is it a big deal?</strong> The $50 cap cannot be tested from the card file, because it shows neither item counts nor recipients. The Police coin purchase is the one to ask about: see the <a href="dc-case-studies.html#us-mint">case study</a>.</p>

<h3 id="splitting">Why is splitting a purchase barred, and how often does it seem to happen?</h3>
<p>{e(by['splitting']['cap'])}.</p>
{rule_block(by['splitting'], src)}
<p><strong>What the checks found:</strong> charges between $4,900 and $4,999.99 are {bu['limits'][-1]['ratio']} times as common as the average $100 range from $4,000 to $4,799.99, and {len(sp['flags'])} same-day groups with sellers other than hotels and travel add up past $20,000 (<a href="dc-detectors.html#splits">splitting check</a>). A pile-up can also come from sellers who price at round figures.</p>

<p><strong>What this does not show.</strong> Raised card limits, food exceptions and award approvals are not published, so a charge above a default cap is not by itself a broken rule. We have not seen card files, receipts or contract files.</p>
<details><summary>Method, limits and sources</summary><p>Rules and past findings are in <a href="{REPO}/blob/main/data/evidence/dc-caps/caps.json">caps.json</a>, read on {long_date(caps['retrieved'])}. Counts come from the checks <code>card_cap</code>, <code>card_food</code>, <code>card_awards</code> and <code>order_council</code> in <a href="{REPO}/tree/main/scripts/detectors">scripts/detectors</a>, run on {long_date(run_date)} (<a href="data/detectors/{run_date}/index.json">results</a>). Card inputs were read from the city's card layer in a browser; the Council search used the Council's legislative system. Food categories are matched with wildcards between words, because the layer writes some category names with two spaces.</p><p><a href="{REPO}/blob/main/scripts/dc_caps_page.py">Reproduction code</a></p><p>This page was drafted with an AI assistant (Claude).</p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(run_date)}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    (ROOT / 'docs/dc-caps.html').write_text(page)


if __name__ == '__main__':
    build()
