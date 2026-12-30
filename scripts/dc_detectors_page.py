"""Build docs/dc-detectors.html from the newest detector run (docs/data/detectors/latest.json).
Run scripts/run_detectors.py first. Standard library only."""
import html
import json
from pathlib import Path

import dc_card_outliers as outliers

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/data'
REPO = 'https://github.com/pranava0x0/sciencesleuth'
e = html.escape
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
AG = {'District of Columbia Public Schools': 'DCPS', 'Fire & Emergency Medical Services': 'Fire and EMS', 'Department of Parks & Recreation': 'Parks and Recreation',
      'Department of Employment Services': 'Employment Services', 'Unknown New Agency': 'Agency not named in the file', 'Department of Public Works': 'Public Works',
      'Metropolitan Police Department': 'Police', 'Office of the State Superintendent of Education': 'OSSE', 'Office of the Mayor': "Mayor's office",
      'District Department of Transportation': 'Transportation (DDOT)', 'Office of the Tenant Advocate': 'Tenant Advocate',
      'DC Lottery & Charitable Games Control Board': 'Lottery', 'DC Taxicab Commission': 'Taxicab Commission', 'DC Department of Human Resources': 'Human Resources',
      'Department of Human Services': 'Human Services', 'Office on Asian/Pacific Affairs': 'Asian and Pacific Islander Affairs',
      'Child & Family Services Administration': 'Child and Family Services', 'Office of the Attorney General': 'Attorney General',
      'Department of Youth Rehabilitation Services': 'Youth Rehabilitation Services', 'District Department of the Environment': 'Energy and Environment',
      'EOM': "Mayor's office", 'DGS': 'General Services', 'DHS': 'Human Services', 'DDOT': 'Transportation (DDOT)', 'FEMS': 'Fire and EMS', 'DPW': 'Public Works',
      'DCPS': 'DCPS', 'DMV': 'Motor Vehicles', 'DOH': 'Health', 'OCP': 'Contracting and Procurement', 'DBH': 'Behavioral Health', 'DACL': 'Aging and Community Living',
      'OUC': 'Unified Communications', 'DYRS': 'Youth Rehabilitation Services', 'MPD': 'Police', 'DOEE': 'Energy and Environment', 'DMPED': 'Deputy Mayor for Planning and Economic Development',
      'DOC': 'Corrections', 'DCPL': 'Public Library', 'OCFO': 'Chief Financial Officer', 'HBX': 'Health Benefit Exchange', 'OCTO': 'Chief Technology Officer',
      'CFSA': 'Child and Family Services', 'DOES': 'Employment Services', 'DHCD': 'Housing and Community Development', 'OVSJG': 'Victim Services and Justice Grants',
      'DME': 'Deputy Mayor for Education', 'CAH': 'Arts and Humanities', 'ONSE': 'Neighborhood Safety and Engagement', 'DSLBD': 'Small and Local Business Development',
      'DFHV': 'For-Hire Vehicles', 'DPR': 'Parks and Recreation', 'DCCOUNCIL': 'Council', 'MOLA': 'Mayor\'s Office of Legal Counsel', 'DCNG': 'National Guard',
      'OCTFME': 'Cable Television, Film, Music and Entertainment', 'OP': 'Planning', 'HSEMA': 'Homeland Security and Emergency Management', 'OSSE': 'OSSE'}
SELLER = {'STOCKBRIDGE CONSULTING': 'Stockbridge Consulting', 'METROPOLITAN': 'Metropolitan Office Products', 'METROPOLITAN OFFICE': 'Metropolitan Office Products',
          'ABC TECHNICAL SOLUTION': 'ABC Technical Solutions', 'AUDACY OPERATIONS, INC': 'Audacy (radio)', 'ABC SUPPLY': 'ABC Supply', 'U.S. OFFICE SOLUTIONS': 'US Office Solutions',
          'IN *PRECISION CAPITAL': 'Precision Capital', 'ELLEVEN22 PR': 'Elleven22 PR', 'TOTAL OFFICE PRODUCTS,': 'Total Office Products', 'SENODA INC': 'Senoda Inc',
          'PROJECT LEAD THE WAY,': 'Project Lead the Way', 'IN *EDCONNECTIVE': 'EdConnective', 'MASTERS': 'Masters (auto and truck dealer code)',
          'US MINT COIN SALES-HQ': 'US Mint coin sales', '2500 PENN': '2500 Penn', 'UD PCS': 'UD PCS', 'SQ *NORTHERN VIRGINIA': 'Northern Virginia (Square seller)',
          'NUCLEAR REG COMM FEES': 'Nuclear Regulatory Commission fees', 'KEYSTONE NEWPORT NEWS': 'Keystone Newport News',
          'FORT MYER CONSTRUCTION CORP': 'Fort Myer Construction', 'SMOOT GILBANE III MLK A Joint Venture': 'Smoot Gilbane III MLK joint venture',
          'VERMONT ENERGY INVESTMENT CORP': 'Vermont Energy Investment Corp', 'GREATER WASHINGTON URBAN LEAGUE': 'Greater Washington Urban League',
          'ARCHER WESTERN CONSTRUCTION LLC': 'Archer Western Construction', 'CHIARAMONTE CONSTRUCTION COMP': 'Chiaramonte Construction',
          'CAPITOL PAVING OF DC INC': 'Capitol Paving of DC', 'MICROSOFT CORPORATION': 'Microsoft', 'CAPITOL BRIDGE LLC': 'Capitol Bridge',
          'Modaxo Traffic Management USA Inc.': 'Modaxo Traffic Management', 'IDEACREW,INC': 'IdeaCrew', 'SCIENCE APPLICATIONS INTERNATI': 'Science Applications International',
          'DC ARENA LIMITED PARTNERSHIP': 'DC Arena LP', 'UNITY HEALTH CARE INC.': 'Unity Health Care',
          'The Community Partnership For The Prevention of Homelessness': 'Community Partnership for the Prevention of Homelessness'}
GAO = 'https://www.gao.gov/assets/a76724.html'
AG = {**outliers.AG, **AG}
SELLER = {**outliers.SELLER, **SELLER, 'AMK WEW CC CATERING': 'Convention center catering', 'CHILDRENS NATL.MEDICAL': "Children's National hospital"}


def ag(a):
    return e(AG.get(a, a))


def sel(s):
    return e(SELLER.get(s, s.title()))


def long_date(iso):
    y, m, d = iso.split('-')
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def money(x):
    return f'${x / 1e6:,.1f}m' if x >= 1e6 else f'${x:,.0f}'


def and_list(xs):
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]


def table(head, rows):
    return ('<div class="connection"><table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>')


def method(d, text):
    p = d['params']
    thresholds = ', '.join(f'<code>{e(k)}</code> = {e(json.dumps(v))}' for k, v in p.items() if k not in ('holidays', 'words'))
    src = f"{REPO}/blob/main/scripts/detectors/{d['name']}.py"
    inputs = '; '.join(f"{e(k)} read {e(v['retrieved'] or '')}" for k, v in d['inputs'].items())
    return (f'<details><summary>How this check works</summary><p>{text}</p><p>Thresholds: {thresholds}.</p>'
            f'<p>Inputs: {inputs}. <a href="{src}">Detector code</a> · <a href="data/detectors/{d["run_date"]}/{d["name"]}.json">Results file</a></p></details>')


def sections(r):
    out = []
    b = r['card_bunching']
    res = b['result']
    five, two = res['limits'][-1], res['limits'][0]
    rows = [[ag(f['agency']), f"{f['near_4900_4999']:,}", f"{f['base_4000_4799']:,}", f"{f['ratio']}×"] for f in res['flags']]
    out.append(f'''<h3 id="bunching">Do card charges pile up just under the card limit?</h3>
<p>Yes, at $5,000. From January 2022 to late October 2025, {five['charges']:,} charges fall between $4,900 and $4,999.99, about {five['ratio']:.0f} times the average $100 range from $4,000 to $4,799.99. The last $100 range under $2,500 holds {two['ratio']} times its baseline, below this check's threshold; the <a href="dc-card-limits.html">card limit page</a> finds a pile-up in the last $10 under $2,500. Ten agencies pass the agency test; DCPS has the most charges.</p>
{table(['Agency', '$4,900–$4,999', '$4,000–$4,799', 'Charges per $100, near against base'], rows)}
{method(b, 'Counts charges in $100 ranges from the card layer, then compares the range just under each limit with the eight ranges that end $300 under it. For agencies, charges per $100 from $4,900 to $4,999.99 are compared with charges per $100 from $4,000 to $4,799.99. Sellers that price at round figures can produce a pile-up without any split.')}''')
    s = r['card_splits']
    res = s['result']
    top = res['flags'][:8]
    dcps = dict(res['flag_agencies']).get('District of Columbia Public Schools', 0)
    rows = [[ag(f['agency']), sel(f['vendor']), long_date(f['date']), f"{f['charges']}", money(f['total'])] for f in top]
    out.append(f'''<h3 id="splits">Which agencies made several charges with one seller on one day that add up past the limit?</h3>
<p>Mostly DCPS. {len(res['flags']) + len(res['explained'])} groups of three or more charges, each at or under $5,000 and together $20,000 or more, appear before the limit change. {len(res['explained'])} are hotels, travel, conference registrations or online marketplaces. Of the other {len(res['flags'])}, {dcps} are DCPS, mostly office and classroom suppliers. The largest is 15 charges with Stockbridge Consulting on 5 December 2023.</p>
{table(['Agency', 'Seller', 'Date', 'Charges', 'Total'], rows)}
{method(s, 'Groups card charges by agency, seller and transaction date. A group passes if it has at least three charges, each at or under the $5,000 limit, that together reach $20,000. Seller names containing hotel, travel, registration or marketplace words are set apart. Several charges on one day can also be separate orders by different staff; the file does not name cardholders.')}''')
    o = r['card_over_limit']
    res = o['result']
    rows = [[ag(f['agency']), sel(f['vendor']), f"{f['charges']}", money(f['total'])] for f in res['flags']]
    out.append(f'''<h3 id="over-limit">Which card charges are far above the card limit?</h3>
<p>{res['charges']} charges in 2022–2025 are over $10,000, totaling {money(res['total'])}. Six agency and seller pairs reach $50,000; Public Works charges filed under an auto and truck dealer code are the largest. Some cards carry raised limits, so each charge needs its approved limit before it means anything.</p>
{table(['Agency', 'Seller', 'Charges over $10,000', 'Total'], rows)}
{method(o, 'Sums charges over $10,000 by agency and seller. The <a href="dc-card-outliers.html">card outlier page</a> has the record numbers and dates for the largest pairs.')}''')
    cp = r['card_cap']
    res = cp['result']
    rows = [[ag(f['agency']), f"{f['charges']}", money(f['total'])] for f in res['flags']]
    yrs = {y['year']: y for y in res['by_year']}
    out.append(f'''<h3 id="cap">How often do card charges go past the limit in effect on the day?</h3>
<p>{res['charges']} charges in 2022–2025, {money(res['total'])} or {res['share_of_dollars']:.1%} of card dollars. The share of charges rose from {yrs[2022]['share_of_charges']:.2%} in 2022 to {yrs[2025]['share_of_charges']:.2%} in 2025, below the 1% to 2% of 2009–2013. In 2016, {money(res['emergency_2016']['total'])} was Contracting and Procurement paying snow contractors after Winter Storm Jonas. The COVID-19 emergency cards, about $244 million by the inspector general's count, are not in the public file. Raised limits are not published, so no charge here can be matched to its approval (<a href="dc-caps.html#card-limit">why the limit exists</a>).</p>
{table(['Agency', 'Charges past the limit', 'Total'], rows)}
{method(cp, 'Counts charges above the default limit on their own date: $2,500 before 2 September 2014, $5,000 until 29 October 2025 and $10,000 after. Agencies pass at $100,000 or 25 such charges in 2022–2025.')}''')
    i = r['card_identical']
    res = i['result']
    rows = [[ag(f['agency']), sel(f['vendor']), long_date(f['date']), f"{f['copies']} × ${f['amount']:,.2f}"] for f in res['flags']]
    out.append(f'''<h3 id="identical">Which agencies were charged the same amount several times by one seller on one day?</h3>
<p>Hotels, mostly. Of {len(res['flags']) + res['lodging_groups']} groups of five or more identical charges of $2,000 or more, {res['lodging_groups']} are hotel rooms at one nightly rate, all but one on the Tenant Advocate's cards. The largest, 25 charges on 23 September 2024, came three days after a gas explosion at 1433 Columbia Road; the agency told the Council it housed 200 displaced tenants after it (<a href="dc-case-studies.html#tenant-advocate">case study</a>). The other {len(res['flags'])} include DCPS charges from EdConnective: eight for exactly $2,500 on 14 August 2023 and six more on 13 September 2023.</p>
{table(['Agency', 'Seller', 'Date', 'Charges'], rows)}
{method(i, 'Groups charges of $2,000 or more by agency, seller, transaction date and amount, and keeps groups of five or more. Exact repeats can be one fee per person, such as a training seat, rather than a duplicate.')}''')
    m = r['card_merchant_categories']
    res = m['result']
    rows = [[e(outliers.CAT.get(c[0], c[0].capitalize())), f'{c[1]}', money(c[2])] for c in res['categories']]
    out.append(f'''<h3 id="categories">How much did DC cards spend in merchant categories auditors watch?</h3>
<p>About {money(res['total'])} in 2022–2025, mostly gift and souvenir shops and private clubs. A category describes the seller, not the purchase.</p>
{table(['Merchant category', 'Charges', 'Total'], rows)}
{method(m, 'Sums charges whose merchant category name contains words that point to personal goods, following the <a href="' + GAO + '">GAO purchase card audit guide</a>. Hotel-casino brand codes are lodging and are left out.')}''')
    fd = r['card_food']
    res = fd['result']
    rows = [[ag(f['agency']), sel(f['vendor']), long_date(f['date']), money(f['amount']), e(f['public_context'])] for f in res['flags']]
    out.append(f'''<h3 id="food">How much do DC cards spend on food, and do large charges have a public explanation?</h3>
<p>{money(res['total'])} in {res['charges']:,} charges at caterers, restaurants, fast food, bakeries and grocery stores in 2022–2025. Five charges reach $10,000, and one has public context. Food for staff is barred unless an exception applies, such as an emergency or a program for residents (<a href="dc-caps.html#food">the food rule</a>).</p>
{table(['Agency', 'Seller', 'Date', 'Amount', 'Public context'], rows)}
{method(fd, 'Sums charges in five food seller categories, matched with wildcards between words because the layer writes some names with two spaces, and lists single charges of $5,000 or more. A category describes the seller, not who ate.')}''')
    aw = r['card_awards']
    res = aw['result']
    rows = [[ag(a[0]), f'{a[1]}', money(a[2])] for a in res['by_agency'][:6]]
    out.append(f'''<h3 id="awards">Where does award and trophy money go?</h3>
<p>{money(res['total'])} in {res['charges']} charges at award sellers in 2022–2025, and Police coin purchases from the US Mint are {money(sum(x[4] for x in res['over_card_limit'] if x[2] == 'US MINT COIN SALES-HQ'))} of it. {res['near_limit']['charges']} award charges sit between $4,500 and $4,999.99. A tangible award to an employee is capped at $50, which the card file cannot test (<a href="dc-caps.html#awards">the award rule</a>).</p>
{table(['Agency', 'Charges', 'Total'], rows)}
{method(aw, 'Sums charges whose seller name contains mint, trophy, award, plaque, medal or engrave words, leaving out sellers that match by accident and contest entry fees.')}''')
    w = r['weekend_holiday']
    res = w['result']
    rows = [[ag(f['agency']), f"{f['charges']:,}", f"{f['weekend_holiday']}", f"{f['share']:.1%}"] for f in res['flags']]
    out.append(f'''<h3 id="weekend">Which agencies have an unusual share of card charges on weekends and holidays?</h3>
<p>The Tenant Advocate, at {res['flags'][0]['share']:.1%} of its 2025 charges, against {res['citywide_share']:.1%} citywide. Most of its large repeated charges are hotel stays (see the identical-charge check below), which can post on any day. Police work every day of the week, so a higher share there is expected.</p>
{table(['Agency', 'Charges in 2025', 'On a weekend or holiday', 'Share'], rows)}
{method(w, f"Counts 2025 charges dated on the {res['days']} Saturdays, Sundays and city holidays of the year, for agencies with at least 100 charges. An agency passes at 1.5 times the citywide share. The file does not say whether its transaction date is the day of purchase or the day the charge posted, which can be a day or two later.")}''')
    rf = r['repeat_findings']
    res = rf['result']
    rows = [[ag(f['agency']), f"{f['ratio']}×" if f['ratio'] else 'none', e(f['past_finding'])] for f in res['agencies']]
    out.append(f'''<h3 id="repeat">Do agencies with past card-splitting findings still show a pile-up under the limit?</h3>
<p>{len(res['flags'])} of {len(res['agencies'])} do: {and_list([ag(f['agency']) for f in res['flags']])} each have three or more times as many charges per $100 just under $5,000 as from $4,000 to $4,799.99.</p>
{table(['Agency', 'Charges per $100, near against base', 'Earlier finding'], rows)}
{method(rf, 'Uses the agency counts from the pile-up check and the list of earlier audit findings on the <a href="dc-card-limits.html">card limit page</a>.')}''')
    v = r['order_revisions']
    res = v['result']
    rows = [[e(f['order']), ag(f['agency']), sel(f['supplier']), money(f['total'])] for f in res['flags'][:8]]
    out.append(f'''<h3 id="revisions">Which large purchase orders were revised many times?</h3>
<p>{res['large']['heavily_revised']} of {res['large']['orders']:,} orders of $1 million or more placed in 2022–2025 ({res['large']['share']:.1%}) are on a fifth version or later, against {res['small']['share']:.1%} of smaller orders. The largest is a Transportation order with Fort Myer Construction on its twelfth version, at {money(res['flags'][0]['total'])}, for rebuilding the I-295/Malcolm X Avenue interchange. The order file keeps only the latest version of each order, so it shows how often an order changed, not how much it grew.</p>
{table(['Order and version', 'Agency', 'Supplier', 'Current total'], rows)}
{method(v, 'Reads the version number at the end of each order number (for example -V12). Orders with no agency and orders with a zero total are left out. A records request for the first version would show the original amount.')}''')
    oc = r['order_council']
    res = oc['result']
    rows = [[e(o['po']), ag(o['agency']), money(o['amount']), e(res['kinds'].get(o['kind'], o['kind']))] for o in res['orders']]
    out.append(f'''<h3 id="council">Do the most-revised large orders have the Council approvals the $1 million rule requires?</h3>
<p>Not all of them in public records. Of {len(res['orders'])} orders of $1 million or more with the most versions, {res['counts']['each_step']} have a filing for each option or increase, {res['counts']['after_the_fact']} were approved after the work began, {res['counts']['filed_amount_exceeded']} {'is' if res['counts']['filed_amount_exceeded'] == 1 else 'are'} above the amount filed, {res['counts']['term_unclear']} cannot be checked against the filed term because the order file shows only the latest revision date, and {res['counts']['none_found']} have no filing found (<a href="dc-caps.html#council">the rule and the filings</a>).</p>
{table(['Order', 'Agency', 'Amount', 'What the Council records show'], rows)}
{method(oc, 'Searches the Council legislative system for each contract number, with document text included, and reads the filings found. A filing that writes the number differently would be missed; grants are outside the rule.')}''')
    l = r['order_labels']
    res = l['result']
    rows = [[ag(f['agency']), f"{f['orders']}", money(f['total']), f"{f['share_of_agency']:.1%}"] for f in res['flags'][:10]]
    none = res['no_contract'][:6]
    none_txt = ', '.join(f"{ag(n['agency'])} ({n['none_share']:.0%})" for n in none)
    dup = res['duplicate_listings'][0] if res['duplicate_listings'] else []
    out.append(f'''<h3 id="labels">Which agencies place the most orders labeled sole source or emergency?</h3>
<p>General Services and Human Services. Order titles that say sole source, emergency or letter contract cover {money(sum(k['total'] for k in res['keyword']))} across {sum(k['orders'] for k in res['keyword']):,} orders in 2022–2025; General Services has {res['flags'][0]['orders']} of them and Human Services {money(res['flags'][1]['total'])}. Emergency and sole-source awards are allowed when they are justified, so a title word alone does not say whether one was.</p>
{table(['Agency', 'Labeled orders', 'Total', 'Share of agency order dollars'], rows)}
<p>Orders with no contract number make up a quarter or more of order dollars at {len(res['no_contract'])} agencies with $10 million or more in orders, led by {none_txt}. Several of these agencies award many grants, which may explain orders without a contract number; we have not checked them order by order.</p>
{method(l, f"Searches order titles for the words sole source, emergency and letter contract. Contract numbers are not used to find non-competitive awards: General Services numbers such as DCAM-22-NC-… mark non-construction work. The order file lists one set of Mayor's office orders under {len(dup)} office acronyms; those copies are counted once.")}''')
    vs = r['vendor_share']
    res = vs['result']
    rows = [[ag(f['agency']), sel(f['supplier']), money(f['total']), f"{f['share']:.0%}"] for f in res['flags']]
    out.append(f'''<h3 id="vendor-share">Which suppliers hold the largest share of an agency's purchase orders?</h3>
<p>In {len(res['flags'])} agencies, one supplier holds a quarter or more of 2022–2025 order dollars. Most are single large programs, such as the DC Arena order at the economic development office and the energy efficiency program at Energy and Environment. Vermont Energy Investment Corp runs the Sustainable Energy Utility that DC law requires, under one cost-reimbursement contract with one order a year; in fiscal 2022 it was paid $31.6m against a $57.7m order (<a href="dc-veic.html">case study</a>).</p>
{table(['Agency', 'Supplier', 'Orders 2022–2025', 'Share of agency'], rows)}
{method(vs, 'Sums orders by agency and supplier, keeps pairs of $75 million or more, and divides by the agency total for the same years. A large share shows where one company matters most to an agency; it is not a sign of a problem by itself.')}''')
    return '\n'.join(out)


def build():
    latest = json.loads((DATA / 'detectors/latest.json').read_text())
    folder = DATA / latest['folder']
    index = json.loads((folder / 'index.json').read_text())
    r = {d['name']: json.loads((folder / f"{d['name']}.json").read_text()) for d in index['detectors']}
    run_date = latest['run_date']
    anchor = {'card_bunching': 'bunching', 'card_splits': 'splits', 'card_over_limit': 'over-limit', 'card_cap': 'cap', 'card_identical': 'identical',
              'card_merchant_categories': 'categories', 'card_food': 'food', 'card_awards': 'awards', 'weekend_holiday': 'weekend', 'repeat_findings': 'repeat',
              'order_revisions': 'revisions', 'order_council': 'council', 'order_labels': 'labels', 'vendor_share': 'vendor-share'}
    index['detectors'] = [d for d in index['detectors'] if d['name'] in anchor]   # contract and order-amount checks are on dc-record-checks.html
    rows = [[f'<a href="#{anchor[d["name"]]}">{e(d["category"])}</a>', f"{d['flags']}"] for d in index['detectors']]
    words = {10: 'Ten', 11: 'Eleven', 12: 'Twelve', 13: 'Thirteen', 14: 'Fourteen'}
    count = words.get(len(index['detectors']), str(len(index['detectors'])))
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Card purchases and orders worth checking — Science Sleuth</title><meta name="description" content="Repeatable checks on DC's public card and purchase-order records, with thresholds, code and what each one flags."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending · Automated checks</p>
<h2>Card purchases and orders worth checking</h2>
<p class="answer"><strong>Repeated school purchases are the first follow-up.</strong> The card records show same-day groups, but do not identify the individual school or cardholder. Invoices are needed to distinguish separate needs from one divided purchase. The broader checks below locate transactions to examine; they do not establish misuse. <a href="dc-card-limits.html">School purchases and refunds</a> · <a href="dc-case-studies.html">Specific transactions</a>.</p>
{table(['Check', 'Flags'], rows)}
{sections(r)}
<p>Six more checks, on contract ceilings, contract series, orders past listed amounts, leading digits, repeated orders and outsize orders, are on the <a href="dc-record-checks.html">page about audit checks</a> with the published methods they come from.</p>
<p>Why each cap exists, how agencies lawfully pass it and whether passing it matters: <a href="dc-caps.html">spending caps</a>.</p>
<p><strong>What this does not show.</strong> The card file names no cardholder and no item, and the order file keeps only the latest version of each order. We have not seen receipts, approvals or contract files for the flagged items.</p>
<details><summary>Method, limits and sources</summary><p>Each check is a Python module in <a href="{REPO}/tree/main/scripts/detectors">scripts/detectors</a> with its thresholds written at the top. <code>python3 scripts/run_detectors.py</code> reads the saved inputs in <a href="{REPO}/tree/main/data/evidence/detectors">data/evidence/detectors</a> and writes results to <a href="data/detectors/{run_date}/index.json">data/detectors/{run_date}/</a>; adding <code>--fetch</code> asks the city's map server for fresh grouped counts first. The saved inputs were first read in a browser on {long_date(run_date)} because the build machine could not reach the city's server. A <code>--fetch</code> run on 20 December 2026 returned the same rows for every card check and for the order checks, except the count of orders with no contract number: the first capture did not record which placeholder entries it counted, so that input was fetched again with the list now written in the detector. Card dates are the file's transaction dates. The card data is missing most of December 2024 and February 2023. A purchasing office document gives 29 October 2025 as the date the card limit rose to $10,000, so the pile-up and split checks stop before then; in the records, charges above $5,000 become common from December 2025. Tests: <code>python3 scripts/test_detectors.py</code>.</p><p>This page was drafted with an AI assistant (Claude).</p></details>
<p><a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {long_date(run_date)}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    (ROOT / 'docs/dc-detectors.html').write_text(page)


if __name__ == '__main__':
    build()
