"""Build docs/dc-fraud-methods.html: the published methods for finding fraud in government spending
data, which of them DC's public records support, and what six checks built on them flag.

  python3 scripts/run_detectors.py && python3 scripts/dc_methods_page.py

Reads the latest detector results. Method and case notes are below with their sources; only sources
that were opened and read are used. Standard library only."""
import json
import re
from html import escape as e

import dc_detectors_page as dp

ROOT, DATA, REPO = dp.ROOT, dp.DATA, dp.REPO
NAMES = ['contract_ceilings', 'contract_series', 'contract_spend', 'order_digits', 'order_duplicates', 'order_outsize']
ACFE = 'https://mn.gov/mmb-stat/documents/internal-control/fraud-awareness-week/2026-ACFE-report-to-the-nations.pdf'
GAO = 'https://gao.gov/assets/a76776.html'
KLEVEN = 'https://eml.berkeley.edu/~saez/course/kleven_annualreview.pdf'
CARRIL = 'https://rcarril.com/carrilJMP.pdf'
NFI = 'https://gov.uk/government/publications/national-fraud-initiative-reports/national-fraud-initiative-report-2022-2024-html'
OCP = 'https://open-contracting.org/wp-content/uploads/2024/12/OCP2024-RedFlagProcurement-1.pdf'
IACRC = 'https://guide.iacrc.org/detection/red-flags-of-corruption-bid-rigging-and-other-schemes/automated-tests-for-collusive-bidding-and-data-required-to-conduct-them/'
GTAG = 'https://www.theiia.org/en/content/guidance/recommended/supplemental/gtags/gtag-fraud-prevention-and-detection-in-an-automated-world/'
PREDICATION = 'https://www.acfe.com/~/-/media/9560BECA7A1441B5B3CD9A6E14CE7B89.ashx'


def a(url, text):
    return f'<a href="{url}">{text}</a>'


# How selected cases were found. Offices and places only; no personal names.
CASES = [
    ['Dixon, Illinois, comptroller (about $53.7m over about 22 years)', 'By accident: a clerk covering for the comptroller opened a bank statement for an account nobody could place',
     'A bank account outside the city’s books; one person both moved the money and reconciled the bank statements',
     a('https://www.nbcnews.com/nightly-news/did-small-town-treasurer-commit-big-time-fraud-fund-horse-flna1b6021875', 'NBC News')],
    ['DC Public Schools purchase cards, fiscal 2001', 'By audit: the DC Auditor reviewed about $6.3m of card payments',
     'Purchases split to stay under the $2,500 single-purchase limit; $684,518 paid with no supporting documents',
     a('https://dcauditor.org/wp-content/uploads/2023/08/DCA082003.pdf', 'DC Auditor, 2003')],
    ['DC Public Schools office-supply vendor (jury verdict; bribes over at least five years)', 'Not stated in the Inspector General’s release',
     'Order quantities inflated and less delivered; the same two officials signed for receipt',
     a('https://oig.dc.gov/newsroom/press-release/vendor-office-supplies-found-guilty-bribery-dcps', 'DC Inspector General')],
    ['DC technology office bribery, 2009', 'Not stated in the source read',
     'An order for 2,000 software licences at $104,166 when the seller had quoted 500 for $36,845; contract workers billed who did not exist',
     a('https://www.computerworld.com/article/1482672/d-c-s-top-it-security-official-charged-with-bribery.html', 'Computerworld')],
    ['Washington State Office of Administrative Hearings cards ($878,115 questioned, 2019–2023)', 'By data analysis: the State Auditor “used a new data analysis tool to identify questionable transactions”',
     'Card purchases out of pattern for the office', a('https://sao.wa.gov/node/2270', 'Washington State Auditor')],
    ['Chicago red-light camera contract (about $124m)', 'A former employee of the vendor was a source in the complaint; how it first surfaced is not established in what was read',
     'One vendor with a long tie to an official on the evaluation committee', a('https://occrp.org/en/news/us-trappers-become-the-trapped-in-red-light-camera-bribe-case', 'OCCRP')],
    ['English councils, duplicate creditor payments 2022–24 (819 found, about £11m)', 'By data matching in the National Fraud Initiative',
     'The same invoice and amount paid twice', a(NFI, 'UK Cabinet Office')],
]

# Method, published source, fields it needs, whether DC's public files have them, and the check on this site.
METHODS = [
    ['Pile-up under a threshold (bunching estimate with a fitted curve, resampled interval and placebo windows)', a(KLEVEN, 'Kleven 2016') + '; ' + a(CARRIL, 'Carril'),
     'Amounts and the threshold', 'Yes', '<a href="#ceilings">Contract ceilings</a>; <a href="dc-detectors.html#bunching">card limits</a>'],
    ['Split purchases: same seller, same day, together over the limit, by the same cardholder or the same department', a(GAO, 'GAO-04-87G'),
     'Buyer, seller, date, amount', 'Partly: no cardholder, so agency stands in', '<a href="dc-detectors.html#splits">Card splits</a>; <a href="#series">contract series</a>'],
    ['Spending against the authorised ceiling', 'Standard contract audit test', 'Orders or payments by contract; ceiling', 'Yes', '<a href="#spend">Orders past listed amounts</a>'],
    ['Digit tests: first two digits against Benford’s law; round endings', a('https://ideascripting.com/node/6', 'Nigrini, summarised'), 'Thousands of amounts per group', 'Yes, with weak meaning for capped or fixed prices', '<a href="#digits">Order digits</a>'],
    ['Duplicates: same supplier, date and amount; same invoice twice', a(GTAG, 'IIA GTAG 13') + '; ' + a(NFI, 'National Fraud Initiative'), 'Invoice number, supplier, date, amount', 'Partly: orders only, no invoice numbers', '<a href="#duplicates">Repeated orders</a>'],
    ['Relative size factor: largest amount for a supplier against the second largest', a('https://ideascripting.com/node/6', 'Nigrini, summarised'), 'Supplier and amount', 'Yes', '<a href="#outsize">Outsize orders</a>'],
    ['Award-level risk flags: non-open procedure, direct awards near a threshold, amendments, one supplier’s share', a(OCP, 'Open Contracting Partnership, 73 red flags'),
     'Procedure type, supplier, amendments', 'Partly: no bidder counts or advertisement dates', '<a href="dc-detectors.html#labels">Sole-source and emergency labels</a>; <a href="dc-detectors.html#revisions">revisions</a>; <a href="dc-detectors.html#vendor-share">supplier share</a>'],
    ['Supplier and employee matching: shared addresses, phone numbers or bank accounts', a(GTAG, 'IIA GTAG 13') + '; ' + a(IACRC, 'IACRC'), 'Supplier addresses and bank accounts; employee records', 'No', 'Not possible from public files'],
    ['Bid screens: spread of bids, gap between the two lowest, identical bids', a(IACRC, 'IACRC') + '; ' + a('https://sonar.ch/documents/305523/files/WP_SES_484.pdf', 'Imhof 2017'), 'Every bid on every tender', 'No: only awards are public', 'Needs a records request'],
]


def case_examples():
    return '<div class="case-examples">' + ''.join(
        '<section><h4>' + row[0] + '</h4><p>' + row[2] + '.</p><p><strong>How it surfaced:</strong> ' + row[1] + '.</p><p>' + row[3] + '</p></section>'
        for row in CASES) + '</div>'


def pct(x):
    return f'{x:.0%}'


def sections(r):
    out = []
    c = r['contract_ceilings']
    res = c['result']
    b = res['bunching']
    rows = [[dp.money(x['amount']), f"{x['records']:,}", f"{x['standing_agreements']:,}", e('; '.join(f'{n} ({k})' for n, k in x['top_agencies'][:2]))] for x in res['repeated_amounts']]
    arows = [[e(x['agency']), f"{x['just_under']} of {x['contracts_in_band']}", pct(x['share']), pct(x['other_agencies_share'])] for x in res['flags']]
    out.append(f'''<h3 id="ceilings">How many contract amounts sit just under the $1 million Council line?</h3>
<p>{res['near_line']:,} of {res['records']:,} records in the city’s contract list are from $900,000 up to $1 million. A smooth curve fitted to the amounts on either side predicts {b['expected']:.0f}, so the count is {b['ratio']} times the prediction (95% interval {b['interval_95'][0]} to {b['interval_95'][1]}). Windows just under $500,000, $750,000 and $1.5 million, where no rule applies, hold {dp.and_list([str(x['ratio']) for x in res['round_placebos']])} times their predictions, so round numbers alone do not explain it. {res['exactly_at_line']} records are exactly $1 million and {res['just_over']} are within $100,000 above it.</p>
<p>Most of the excess is at a few exact amounts. {sum(x['standing_agreements'] for x in res['repeated_amounts']):,} of the records at these amounts are standing agreements such as the DC Supply Schedule, where the amount is a ceiling that agencies order against.</p>
{dp.table(['Amount', 'Records', 'Standing agreements', 'Agencies with the most'], rows)}
<p>{len(res['flags'])} of {len(res['agencies'])} agencies put a larger share of their own $500,000-to-$2 million contracts just under the line than the other agencies do, after false-discovery control across agencies. Standing agreements are left out and each contract counts once.</p>
{dp.table(['Agency', 'Contracts just under the line', 'Share', 'Other agencies'], arows)}
<p>A ceiling under $1 million is lawful. A study of the federal threshold’s rise from $100,000 to $150,000 found a similar pile-up that contract splitting did not explain ({a(CARRIL, 'Carril')}). The pile-up shows where the rule shapes amounts. The next two checks ask whether spending stayed under the ceilings.</p>
{dp.method(c, 'Counts records in $50,000 ranges from $300,000 to $2 million, fits a cubic curve leaving out $900,000 to $1.05 million, and compares the range under the line with the curve. The interval resamples the curve’s residuals 1,000 times with a fixed seed. Each agency’s share is compared with all other agencies’ by a one-sided binomial test, and the Benjamini–Hochberg rule keeps the false-discovery rate at 5%. Each option year is its own record in the list. This is new work by this site.')}''')
    s = r['contract_series']
    res = s['result']
    rows = [[e(g['vendor']), e(g['agency']), f"{g['contracts']}", f"{g['one_month_or_less']}", dp.money(g['total']), f"{dp.long_date(g['from'])} to {dp.long_date(g['to'])}",
             f"{g['contracts_with_council_filing_by_number']} of {g['contracts_searched_at_council']}"] for g in res['groups'][:12]]
    f0 = res['flags'][0]
    out.append(f'''<h3 id="series">Which vendors hold several contracts under $1 million with one agency in one year that together pass $1 million?</h3>
<p>{res['pairs']} vendor-and-agency pairs hold three or more contracts, each under $1 million, that start within 12 months and together pass $1 million. In {res['with_three_or_more_short_contracts']} pairs, three or more of the contracts last a month or less: {dp.and_list([e(g['vendor']) + ' (' + str(g['contracts']) + ' contracts, ' + dp.money(g['total']) + ')' for g in res['flags']])}, all at Human Services and all for the migrant reception and shelter response. A Council search by contract number found no filing naming any contract in the first twelve groups below.</p>
{dp.table(['Vendor', 'Agency', 'Contracts', 'A month or less', 'Together', 'Start dates', 'Council filing names the contract'], rows)}
<p>Separate contracts for separate work are ordinary, and emergency contracts are short by law. DC law forbids dividing a requirement to use small-purchase procedures (D.C. Code 2-354.07, up to $100,000). We found no matching sentence in the $1 million Council rule (D.C. Code 1-204.51), which counts spending over 12 months on a contract. Whether these were one requirement is a question for the contract files; the <a href="dc-vendor-profiles.html">vendor page</a> shows what the posted documents say for the largest group.</p>
{dp.method(s, 'Groups the contract list by vendor and agency after removing punctuation and words such as Inc and LLC, leaves out standing agreements, and finds the 365-day window with the largest total among contracts under $1 million. Contract titles are compared by shared words. The split rule in GAO’s card audit guide (same seller, short period, together over the limit) is applied here to contracts. This is new work by this site.')}''')
    sp = r['contract_spend']
    res = sp['result']
    cc = res['council_counts']
    rows = [[e(x['contract']), e(x['listed_vendor'].title() if x['listed_vendor'].isupper() else x['listed_vendor']), e(x['title']), x['fiscal_year'], dp.money(x['orders_total']), dp.money(x['largest_listed_amount']), e(x['council'])]
            for x in res['flags'][:16]]
    out.append(f'''<h3 id="spend">Which contracts listed under $1 million have orders of more than $1 million in one fiscal year?</h3>
<p>{res['contracts']} contracts whose every listed amount is under $1 million have purchase orders totalling more than $1 million in a single fiscal year ({res['contract_years']} contract-years). In {res['single_supplier_contract_years']} contract-years all the orders went to one supplier. For those, a Council filing names the contract number in {cc['names the contract']}, names only the vendor in {cc['names the vendor only']} (which can be a different contract), and none was found for {cc['none found']}; {cc['not searched']} were not searched.</p>
{dp.table(['Contract', 'Listed vendor', 'Title', 'Fiscal year', 'Orders', 'Largest listed amount', 'Council filing'], rows)}
<p>The Council must approve a contract of more than $1 million in a 12-month period before award (D.C. Code 1-204.51). An order total above a listed amount can have ordinary causes: the list can hold one agency’s ceiling while several agencies order, a modification can be missing from the list, and an order shows the amount ordered, not paid. Each row is a question for the contract file and the Council record.</p>
{dp.method(sp, 'Reads the contract number out of each order’s hand-typed contract field, sums orders by contract and fiscal year, and keeps contracts whose largest listed amount in any period is under $1 million. The Council’s legislation system is then searched for the contract number in titles and document text, and for the vendor name where nothing names the number. This is new work by this site.')}''')
    dg = r['order_digits']
    res = dg['result']
    rows = [[f"{x['digits']}", f"{x['orders']:,}", f"{x['expected']:,}", e('; '.join(f'{n:,} from {k}' for k, n in x['by_size'][:2]))] for x in res['pairs'][:6]]
    arows = [[dp.ag(x['agency']), f"{x['orders']:,}", f"{x['lead_pair_orders']:,}", f"{x['lead_pair_share']:.1%}", f"{x['other_agencies_share']:.1%}"] for x in res['flags']]
    top = res['pairs'][0]
    out.append(f'''<h3 id="digits">Which leading digits appear in purchase order totals more often than Benford’s law predicts?</h3>
<p>Totals that begin with 99. Of {res['orders']:,} orders from fiscal 2022 to 2026, {top['orders']:,} begin with 99 against {top['expected']:,} expected. Most are between $9,900 and $9,999; others are just under $100,000 and $1 million. The other common pairs are round figures (50, 70, 90, 75). {pct(res['whole_dollar_share'])} of totals are whole dollars and {pct(res['ends_00_share_over_1000'])} of totals of $1,000 or more end in 00.</p>
{dp.table(['First two digits', 'Orders', 'Expected', 'Where most fall'], rows)}
<p>{len(res['flags'])} of {len(res['agencies'])} agencies with 1,000 or more orders use totals beginning 99 more than the other agencies do, after false-discovery control.</p>
{dp.table(['Agency', 'Orders', 'Begin with 99', 'Share', 'Other agencies'], arows)}
<p>This test shows where people or rules set the amounts. It does not show fraud. Order totals include ceilings, fixed grants and catalogue prices, which depart from Benford’s law with nothing wrong. We have not checked why so many orders are just under $10,000.</p>
{dp.method(dg, 'Takes the first two significant digits of each order total of $10 or more and compares their frequencies with log10(1 + 1/d). The mean absolute deviation is ' + str(res['mad']) + '; Nigrini’s rule-of-thumb bands call anything above 0.0022 nonconforming, and Cerqueti and Lupi show the bands depend on sample size. Agencies are compared on the share of totals beginning 99 by a one-sided binomial test with Benjamini–Hochberg control at 5%. This is new work by this site.')}''')
    du = r['order_duplicates']
    res = du['result']
    rows = [[dp.ag(x['agency']), e(x['supplier'].title() if x['supplier'].isupper() else x['supplier']), dp.long_date(x['day']), f"{x['orders']}", dp.money(x['total']), dp.money(x['combined'])] for x in res['flags'][:14]]
    brow = [[dp.ag(x[0]), f"{x[1]}", dp.money(x[2])] for x in res['by_agency'][:6]]
    out.append(f'''<h3 id="duplicates">Which agencies issued two or more orders to one supplier on one day for exactly the same amount?</h3>
<p>{res['sets']:,} sets of orders share an agency, supplier, day and a total of $5,000 or more: {res['orders']:,} orders worth {dp.money(res['combined'])}. In {res['flag_count']} sets each order is just under $100,000 or just under $1 million, so the set together passes a threshold that each order stays under.</p>
{dp.table(['Agency', 'Supplier', 'Day', 'Orders', 'Each', 'Together'], rows)}
{dp.table(['Agency', 'Sets', 'Dollars in sets'], brow)}
<p>These are orders, not payments, and the file has no invoice numbers. Identical orders can fund two buildings, two schools or two budget lines. In one UK National Fraud Initiative pilot a council cleared 428 of 456 duplicate matches, and the programme says no assumption can be made that a match is fraud or error.</p>
{dp.method(du, 'Groups orders by agency, supplier, order day and exact total. A set is listed among the threshold cases when each order is from $90,000 to under $100,000, or from $900,000 to under $1 million with the set passing $1 million. Supplier names with no company word may be people and are not printed. This is new work by this site.')}''')
    ou = r['order_outsize']
    res = ou['result']
    rows = [[dp.ag(x['agency']), e(x['supplier'].title() if x['supplier'].isupper() else x['supplier']), f"{x['orders']}", dp.money(x['largest']), dp.money(x['second']), f"{x['ratio']}×", 'Yes' if x['largest_cites_contract'] else 'No'] for x in res['rows'][:12]]
    out.append(f'''<h3 id="outsize">For which suppliers is one order at least ten times the next largest?</h3>
<p>Of {res['pairs_tested']:,} agency-and-supplier pairs with five or more orders, {res['pairs_listed']} have a largest order of $100,000 or more that is at least ten times the second largest. In {res['flag_count']} the largest order cites no contract number.</p>
{dp.table(['Agency', 'Supplier', 'Orders', 'Largest', 'Second largest', 'Ratio', 'Largest cites a contract'], rows)}
<p>Nigrini’s use for this ratio is finding keying errors, such as an extra zero, and one inflated invoice. A system purchase followed by small maintenance orders gives the same ratio. Each row is an entry to compare with its contract.</p>
{dp.method(ou, 'For each agency and supplier with five or more orders in fiscal 2022 to 2026, divides the largest order total by the second largest. This is new work by this site.')}''')
    folder = json.loads((DATA / 'detectors/latest.json').read_text())['folder'].rstrip('/')
    cited = []
    for name, section in zip(NAMES, out):
        link = a('data/' + folder + '/' + name + '.json', 'Calculation and input records')
        def cite(match):
            paragraph = match.group(1)
            return '<p>' + paragraph + ' ' + link + '.</p>' if re.search(r'\d', re.sub(r'<[^>]+>', '', paragraph)) and '<a ' not in paragraph else match.group(0)
        section = re.sub(r'<p>(.*?)</p>', cite, section, flags=re.S)
        cited.append(section.replace('<table>', '<table><caption>' + link + '</caption>'))
    return '\n'.join(cited)


def build():
    latest = json.loads((DATA / 'detectors/latest.json').read_text())
    folder = DATA / latest['folder']
    r = {n: json.loads((folder / f'{n}.json').read_text()) for n in NAMES}
    run_date = latest['run_date']
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>How do auditors look for fraud in spending records? — Science Sleuth</title><meta name="description" content="School payment and staffing-order follow-ups, with the underlying records and broader purchasing checks."><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css?v=4"><link rel="stylesheet" href="navigation.css?v=1"><style>.connection td,.connection th{{min-width:130px;vertical-align:top}}</style></head><body>
<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a><a href="./?category=science">Space & environment</a><a href="shredded.html">Document reconstruction</a><a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a><a href="dc-archive.html">Search DC records</a></nav></details></header>
<main class="case">
<p class="category">DC spending</p>
<h2>How do auditors look for fraud in spending records?</h2>
<p class="answer"><strong>Start with the payments and the work they paid for.</strong> The school records contain matching vouchers; staffing orders repeat the same role and amount across funding sources. Both need underlying invoices and delivery or timesheet records. Amounts clustered near a limit are a weaker lead. <a href="data/dc-school-reconciliation.json">School payment rows</a> · <a href="data/dc-repeated-role-orders.json">Staffing orders</a>.</p>
<details class="reference"><summary>Background: audit methods and earlier cases</summary><h3 id="detection">How is fraud in organisations usually found?</h3>
<p>By tips. In the Association of Certified Fraud Examiners’ 2026 study of 2,402 cases, 43% were found through a tip, 15% by internal audit and 13% by management review. Automated data monitoring found 3% and 4% were found by accident. Cases found by data monitoring had run a median of 7 months, against 12 months for all cases and 24 for cases first reported by law enforcement. Where proactive data analysis was in place the median loss was $70,000, against $150,000 without it. The 336 cases at government organizations had a median loss of $110,000; the 109 at local governments, $79,000 ({a(ACFE, 'ACFE, Occupational Fraud 2026')}).</p>
<p>The sample is cases that fraud examiners worked on, so it says nothing about fraud nobody found. It describes how these reported cases were detected; it cannot establish that monitoring caused shorter cases.</p>
<h3 id="cases">How were known municipal cases found, and what did the data look like?</h3>
{case_examples()}
<p>These are earlier investigations by the named authorities and reporters.</p>
<h3 id="methods">Which methods exist, and which can DC's public files support?</h3>
{dp.table(['Method', 'Published source', 'Fields it needs', 'In DC’s public files?', 'Check on this site'], METHODS)}
<p>DC’s public files have no supplier addresses or bank accounts, no employee or approver identifiers, no line items, no cardholder and no bids. That rules out the tests that caught the vendor-and-employee cases above. Open Contracting Partnership’s guide makes the general point: “the indicator signals a risk – it is not evidence that illicit behavior is present” ({a(OCP, 'Red flags in public procurement, 2024')}).</p>
<h3 id="standards">What standard does a flag have to meet before it supports anything?</h3>
<p>Follow-up on the documents. GAO’s card audit guide says flagged transactions “should always be submitted to follow-up procedures” ({a(GAO, 'GAO-04-87G')}). Fraud examiners’ standards require predication before an examination: “the totality of circumstances that would lead a reasonable, professionally trained and prudent individual to believe a fraud has occurred, is occurring or will occur” ({a(PREDICATION, 'ACFE standards guidance')}). The checks below also follow three rules from the research: thresholds are fixed in code before results are read, each threshold test is shown with placebo windows where no rule applies, and when many agencies are tested at once the false-discovery rate is held at 5%.</p>
</details>
{sections(r)}
<h3 id="jurisdiction">Do these thresholds apply outside DC?</h3>
<p>No. Each line is a District rule: Council approval over $1 million in 12 months (D.C. Code 1-204.51), small purchases up to $100,000 (D.C. Code 2-354.07), and a card limit that was $5,000 until 28 October 2025 and $10,000 after. Limits differ between governments and within one city: an <a href="https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/Micro%20Purchase%20and%20Small%20Purchase%20two%20pager%20%28PDF%29.pdf">education office guide</a> gives school meal sponsors a $100,000 small purchase threshold at DCPS and $250,000, the federal figure, at charter and private schools. The checks read their lines from <a href="{REPO}/blob/main/data/rules/thresholds.json">one rules file</a> that records each limit with its jurisdiction, citation and dates. A check stops if asked for a jurisdiction with no entry, or for a limit whose source has not been read.</p>
<p><strong>What this does not show.</strong> Selected contract and approval documents have been examined. Itemized invoices, delivery records and staffing allocations remain missing for the school and staffing follow-ups. The contract list is the procurement office’s and leaves out most agencies that buy for themselves. The order file keeps only the latest version of each order.</p>
<details><summary>Method, limits and sources</summary><p>Each check is a Python module in <a href="{REPO}/tree/main/scripts/detectors">scripts/detectors</a> with its thresholds at the top; <code>python3 scripts/run_detectors.py</code> reruns them on the saved inputs in <a href="{REPO}/tree/main/data/evidence/dc-contract-list">data/evidence/dc-contract-list</a>. The inputs were read on {dp.long_date(run_date)}: the city’s <a href="https://contracts.ocp.dc.gov/contracts/search">contract list</a> (6,762 records), <a href="https://opendata.dc.gov/datasets/purchase-orders">purchase orders</a> for fiscal 2022 to 2026 (83,842 orders after removing cancelled, zero and repeated rows) and the Council’s <a href="https://lims.dccouncil.gov">legislation system</a>. Supplier names with no company word are replaced by placeholders in the saved files because they may be people. Tests: <code>python3 scripts/test_detectors.py</code>.</p>
<p>Not relied on: figures seen only in search summaries, including Nigrini’s lower conformity bands, a Czech study’s figure on anonymous owners, Justice Department releases that would not load, and a city audit whose report link was broken. Sources disagree on how two large cases began, so those cases are left out of the table.</p>
<p>Other sources read: {a('https://www.aeaweb.org/articles?id=10.1257/pol.20150511', 'Palguta and Pertold 2017')} on Czech thresholds; {a('https://ideas.repec.org/a/spr/empeco/v64y2023i1d10.1007_s00181-022-02250-4.html', 'Tas 2023')} on per-authority bunching in EU contracts; {a('https://ar5iv.labs.arxiv.org/html/2202.05237', 'Cerqueti and Lupi')} on digit-test bands; {a('https://www.journalofaccountancy.com/issues/2022/sep/using-benfords-law-reveal-journal-entry-irregularities/', 'Journal of Accountancy 2022')}.</p>
<p>This page was drafted with an AI assistant (Claude).</p></details>
<p><a href="dc-detectors.html">Automated checks on cards and orders</a> · <a href="dc-review.html">← DC spending investigations</a></p>
</main><footer><a href="./">Science Sleuth</a><span>Data checked {dp.long_date(run_date)}</span></footer><script src="navigation.js?v=1"></script></body></html>
'''
    from dc_spending_followup_page import augment_methods
    page = augment_methods(page)
    (ROOT / 'docs/dc-fraud-methods.html').write_text(page)
    print('wrote docs/dc-fraud-methods.html')


if __name__ == '__main__':
    build()
