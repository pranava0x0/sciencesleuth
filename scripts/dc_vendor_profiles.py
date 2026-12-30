"""What DC bought from each named vendor, under which contracts, and who the vendor is.

Three layers per vendor, each with its own source link:
  1. Orders: every purchase-order row for the vendor (title, purchase category, agency,
     cited contract), from the city's public purchase-order layer.
  2. Contracts: every record the city's contract list returns for the vendor, plus any
     contract number cited on its orders: title, period, amount, contract type, how it was
     competed, and the documents posted with it (award, determinations and findings).
  3. Background: company facts gathered by hand into
     data/evidence/dc-vendor-profiles/background/<key>.json, each with a source URL and quote.

Add a vendor by adding one entry to data/evidence/dc-vendor-profiles/vendors.json.

  python3 scripts/dc_vendor_profiles.py --fetch            # refresh orders and contracts (network)
  python3 scripts/dc_vendor_profiles.py --fetch --only samu
  python3 scripts/dc_vendor_profiles.py                    # rebuild docs/ from frozen inputs

Standard library only. Requester names and contracting staff names are in the sources; they
are not saved or published here.
"""
import argparse
import csv
import html
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dc_dates as dd  # noqa: E402
from detectors.common import query_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'data/evidence/dc-vendor-profiles'
DOCS = ROOT / 'docs'
LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
CONTRACTS = 'https://contracts.ocp.dc.gov'
UA = {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json'}
FIRST_YEAR, LAST_YEAR = 2022, 2025
ORDER_FIELDS = 'PONUMBER,STATUS,COMMODITYCODE,COMMODITYNAME,CONTRACTNUMBER,SUPPLIER,ORDEREDDATE,POTOTAL,FISCALYEAR,POTITLE,AGENCY_ACRONYM,AGENCY_NAME,OBJECT_ID'
NO_CONTRACT = {'', 'N/A', 'NA', 'NONE', 'TBD', 'PO', 'SMALL PURCHASE', 'N.A.', 'NO CONTRACT', '0', 'N/A.'}
e = html.escape


def get(url, payload=None, tries=3):
    for i in range(tries):
        try:
            data = json.dumps(payload).encode() if payload is not None else None
            with urllib.request.urlopen(urllib.request.Request(url, data, UA), timeout=90) as r:
                return json.load(r)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def order_query(where):
    return LAYER + '/query?' + urllib.parse.urlencode({'where': where, 'outFields': ORDER_FIELDS, 'orderByFields': 'OBJECT_ID', 'f': 'json'})


def fetch_orders(v):
    names = ' OR '.join("UPPER(SUPPLIER) LIKE '%s'" % p.upper().replace("'", "''") for p in v['order_supplier_like'])
    where = f"({names}) AND {dd.order_between('ORDEREDDATE', f'{FIRST_YEAR}-01-01', f'{LAST_YEAR + 1}-01-01')}"
    rows, offset = [], 0
    while True:
        d = get(order_query(where) + f'&resultOffset={offset}&resultRecordCount=1000')
        feats = [f['attributes'] for f in query_features(d, LAYER)]
        ids = [r['OBJECT_ID'] for r in feats]
        if ids and ((rows and ids[0] <= rows[-1]['OBJECT_ID'])
                    or any(b <= a for a, b in zip(ids, ids[1:]))):
            raise RuntimeError('Order pagination did not advance in OBJECT_ID order')
        rows += feats
        if len(feats) < 1000 and not d.get('exceededTransferLimit'):
            break
        offset += len(feats)
    out = []
    for r in rows:
        out.append({
            'po': r['PONUMBER'], 'status': r['STATUS'], 'date': dd.order_day(r['ORDEREDDATE']),
            'fiscal_year': r['FISCALYEAR'], 'agency': (r['AGENCY_ACRONYM'] or '').strip(), 'agency_name': (r['AGENCY_NAME'] or '').strip(),
            'title': ' '.join((r['POTITLE'] or '').split()), 'category': ' '.join((r['COMMODITYNAME'] or '').split()),
            'contract': ' '.join((r['CONTRACTNUMBER'] or '').split()), 'supplier': ' '.join((r['SUPPLIER'] or '').split()),
            'total': r['POTOTAL'] or 0.0, 'object_id': r['OBJECT_ID']})
    return {'source': LAYER, 'where': where, 'query': order_query(where), 'retrieved': date.today().isoformat(), 'rows': out}


def clean_contract(r, det):
    docs = [{'name': d['name'], 'url': f"{CONTRACTS}/contracts/attachments/{urllib.parse.quote(d['id'], safe='')}"} for d in (det or {}).get('documents') or []]
    def iso(s):
        m = re.match(r'(\d+)/(\d+)/(\d{4})', s or '')
        return f'{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}' if m else ''
    return {'contract': r['contractNumber'], 'title': ' '.join((r.get('title') or '').split()), 'vendor': r.get('vendor'),
            'agencies': [a for a in (r.get('agencyNames') or []) if a], 'period': r.get('currentOptionPeriod'), 'start': iso(r.get('startDate')),
            'end': iso(r.get('endDate')), 'award': iso(r.get('awardDate')),
            'amount': float(re.sub(r'[^0-9.\-]', '', r.get('contractAmount') or '') or 0),
            'contract_type': (det or {}).get('contractType'), 'market_type': (det or {}).get('marketType'), 'documents': docs}


def fetch_contracts(v, orders, suppliers):
    names = [s for s in suppliers if any(re.search(p, s, re.I) for p in v['contract_supplier_regex'])]
    found, searches = {}, []
    for n in names:
        payload = {'FilterBy': [{'name': 'Supplier', 'value': n}], 'OrderBy': []}
        res = get(CONTRACTS + '/api/contracts/search', payload)['results']
        searches.append({'filter': 'Supplier', 'value': n, 'results': len(res)})
        for r in res:
            found[r['id']] = (r, 'supplier name')
    cited = sorted({o['contract'] for o in orders if o['contract'].upper() not in NO_CONTRACT})
    listed_numbers = {r['contractNumber'] for r, _ in found.values()}
    cited_missing = []
    for c in cited:
        if c in listed_numbers:
            continue
        res = get(CONTRACTS + '/api/contracts/search', {'FilterBy': [{'name': 'ContractNumber', 'value': c}], 'OrderBy': []})['results']
        res = [r for r in res if r['contractNumber'] == c]
        searches.append({'filter': 'ContractNumber', 'value': c, 'results': len(res)})
        if not res:
            cited_missing.append(c)
        for r in res:
            found[r['id']] = (r, 'number cited on an order')
    rows = []
    for rid, (r, how) in found.items():
        det = get(CONTRACTS + '/api/contracts/details?id=' + urllib.parse.quote(rid))
        row = clean_contract(r, det)
        row['found_by'] = how
        rows.append(row)
    rows.sort(key=lambda r: (r['start'], r['contract']))
    return {'source': CONTRACTS + '/contracts/search', 'api': CONTRACTS + '/api/contracts/search', 'retrieved': date.today().isoformat(),
            'supplier_names_matched': names, 'searches': searches, 'cited_numbers_not_in_list': cited_missing, 'rows': rows}


def fetch(only):
    cfg = json.loads((EV / 'vendors.json').read_text())
    suppliers = get(CONTRACTS + '/api/contracts/suppliers')
    for v in cfg['vendors']:
        if only and v['key'] not in only:
            continue
        d = EV / v['key']
        d.mkdir(parents=True, exist_ok=True)
        orders = fetch_orders(v)
        contracts = fetch_contracts(v, orders['rows'], suppliers)
        # Keep the previous pair if either acquisition fails.
        (d / 'orders.json').write_text(json.dumps(orders, indent=1) + '\n')
        (d / 'contracts.json').write_text(json.dumps(contracts, indent=1) + '\n')
        print(v['key'], len(orders['rows']), 'order rows,', len(contracts['rows']), 'contract records')


# ---------- build ----------

def one_row_per_order(rows):
    """The layer repeats some orders with a blank agency. Keep the row that names an agency."""
    best = {}
    for r in rows:
        k = r['po']
        if k not in best or (not best[k]['agency'] and r['agency']):
            best[k] = r
    return list(best.values())


def category_name(c):
    c = re.sub(r'^\d+\s*:\s*', '', c).strip(' ,')
    c = re.sub(r'\s*\(not otherwise classified\)', '', c, flags=re.I)
    return (c[:1].upper() + c[1:].lower()) if c else 'No category given'


def doc_kind(name):
    n = name.lower()
    for kind, pat in [('Emergency justification', r'emer'), ('Sole-source justification', r'sole'),
                      ('Vendor responsibility finding', r'responsib'), ('Price finding', r'price'),
                      ('Contract award', r'award|contract|executed|signed'), ('Modification', r'\bmod')]:
        if re.search(pat, n):
            return kind
    return 'Other document'


def summarize(v, orders, contracts, background, notes_all):
    rows = [r for r in one_row_per_order(orders['rows']) if not r['status'].lower().startswith('cancel') and r['total']]
    total = sum(r['total'] for r in rows)
    cats, agencies = defaultdict(lambda: [0, 0.0, []]), defaultdict(lambda: [0, 0.0])
    for r in rows:
        c = cats[category_name(r['category'])]
        c[0] += 1; c[1] += r['total']; c[2].append(r)
        a = agencies[r['agency_name'] or r['agency'] or 'Agency not given']
        a[0] += 1; a[1] += r['total']
    cat_rows = []
    for name, (n, t, rs) in sorted(cats.items(), key=lambda kv: -kv[1][1]):
        ex = sorted(rs, key=lambda r: -r['total'])[:3]
        cat_rows.append({'category': name, 'orders': n, 'total': round(t, 2), 'share': round(t / total, 4) if total else 0,
                         'examples': [{'po': r['po'], 'title': r['title'], 'total': r['total'], 'agency': r['agency'], 'date': r['date']} for r in ex]})
    with_contract = [r for r in rows if r['contract'].upper() not in NO_CONTRACT]
    own = [c for c in contracts['rows'] if c['found_by'] == 'supplier name' or any(re.search(p, c.get('vendor') or '', re.I) for p in v['contract_supplier_regex'])]
    other = [c for c in contracts['rows'] if c not in own]
    listed = {c['contract']: c for c in own}
    notes = {n['contract']: n for n in notes_all.get('notes', []) if n['vendor_key'] == v['key']}
    by_contract = defaultdict(lambda: [0, 0.0])
    for r in with_contract:
        by_contract[r['contract']][0] += 1; by_contract[r['contract']][1] += r['total']
    in_list = sum(t for c, (n, t) in by_contract.items() if c in listed)
    crow = []
    for c in own:
        n, t = by_contract.get(c['contract'], (0, 0.0))
        crow.append({**c, 'orders_citing': n, 'orders_total': round(t, 2), 'document_kinds': sorted({doc_kind(d['name']) for d in c['documents']}), 'note': notes.get(c['contract'])})
    other_numbers = {c['contract'] for c in other}
    other_rows = [{'contract': c['contract'], 'listed_vendor': c.get('vendor'), 'title': c['title'], 'orders': by_contract.get(c['contract'], (0, 0.0))[0],
                   'total': round(by_contract.get(c['contract'], (0, 0.0))[1], 2)} for c in {c['contract']: c for c in other}.values()
                  if by_contract.get(c['contract'], (0, 0.0))[0]]
    cited_unlisted = [{'contract': c, 'orders': n, 'total': round(t, 2)} for c, (n, t) in sorted(by_contract.items(), key=lambda kv: -kv[1][1]) if c not in listed and c not in other_numbers]
    return {
        'key': v['key'], 'name': v['name'], 'pages': v.get('pages', []),
        'orders': {'rows': len(rows), 'total': round(total, 2), 'first': min((r['date'] for r in rows), default=''), 'last': max((r['date'] for r in rows), default=''),
                   'no_contract_orders': len(rows) - len(with_contract), 'no_contract_total': round(total - sum(r['total'] for r in with_contract), 2),
                   'cited_and_listed_total': round(in_list, 2), 'query': orders['query'], 'retrieved': orders['retrieved'],
                   'supplier_spellings': sorted({r['supplier'] for r in rows})},
        'categories': cat_rows,
        'agencies': [{'agency': a, 'orders': n, 'total': round(t, 2)} for a, (n, t) in sorted(agencies.items(), key=lambda kv: -kv[1][1])],
        'contracts': {'rows': crow, 'other_vendor': other_rows, 'listed_total': round(sum(c['amount'] for c in own), 2), 'retrieved': contracts['retrieved'],
                      'supplier_names_matched': contracts['supplier_names_matched'], 'cited_not_listed': cited_unlisted,
                      'market_types': dict(Counter(c['market_type'] or 'Not stated' for c in own)),
                      'contract_types': dict(Counter(c['contract_type'] or 'Not stated' for c in own))},
        'background': background,
        'cross_contract_findings': [f for f in notes_all.get('cross_contract_findings', [])
                                    if (set(f.get('contracts', [])) | {q.get('contract') for q in f.get('quotes', [])}) & set(listed)],
        'order_rows': sorted(rows, key=lambda r: (r['date'], r['po'])),
    }


def money(x):
    return f'${x / 1e6:.1f}m' if abs(x) >= 1e6 else f'${x:,.0f}'


def long_date(iso):
    if not iso:
        return ''
    y, m, d = iso.split('-')
    return f"{int(d)} {['January','February','March','April','May','June','July','August','September','October','November','December'][int(m) - 1]} {y}"


TOPIC = [('identity', 'Who it is'), ('business', 'What it does'), ('nonprofit_filing', 'Non-profit filings'), ('certification', 'DC certifications'),
         ('exclusion', 'Exclusion lists'), ('federal', 'Federal contracts'), ('performance', 'Record of delivered work'),
         ('oversight', 'Audits and oversight'), ('litigation', 'Disputes and court cases'), ('news', 'News coverage')]


def vendor_html(s):
    o, c, b = s['orders'], s['contracts'], s['background']
    out = [f'<section class="vendor" id="{e(s["key"])}"><h3>{e(s["name"])}</h3>']
    if b and b.get('summary'):
        out.append(f'<p>{e(b["summary"])}</p>')
    # orders
    if o['rows']:
        top = s['categories'][:6]
        out.append(f'<h4>What the orders were for</h4><p>{o["rows"]:,} orders, {money(o["total"])}, from {long_date(o["first"])} to {long_date(o["last"])} '
                   f'(<a href="{e(o["query"])}">source query</a>, read {long_date(o["retrieved"])}). The category is the one the buying agency chose; the title is what the agency typed.</p>')
        out.append('<div class="connection"><table><thead><tr><th>Purchase category</th><th>Orders</th><th>Total</th><th>Largest order in the category</th></tr></thead><tbody>')
        for r in top:
            x = r['examples'][0]
            out.append(f'<tr><td>{e(r["category"])}</td><td>{r["orders"]:,}</td><td>{money(r["total"])} ({r["share"] * 100:.0f}%)</td>'
                       f'<td>{e(x["title"] or "No title")} · {e(x["agency"])} · {money(x["total"])} · {e(x["po"])}</td></tr>')
        rest = s['categories'][6:]
        if rest:
            out.append(f'<tr><td>{len(rest)} other categories</td><td>{sum(r["orders"] for r in rest):,}</td><td>{money(sum(r["total"] for r in rest))}</td><td></td></tr>')
        out.append('</tbody></table></div>')
        ag = s['agencies'][:4]
        out.append('<p>Largest buyers: ' + '; '.join(f'{e(a["agency"])} ({a["orders"]:,} orders, {money(a["total"])})' for a in ag) + '.</p>')
    else:
        out.append('<h4>What the orders were for</h4><p>No purchase orders under this name from 2022 to 2025. Its purchases on this site are card charges.</p>')
    # contracts
    out.append('<h4>Which contracts the orders cite</h4>')
    if o['rows']:
        out.append(f'<p>{o["no_contract_orders"]:,} of the {o["rows"]:,} orders ({money(o["no_contract_total"])}) name no contract. '
                   f'Orders worth {money(o["cited_and_listed_total"])} cite a number that is in the city’s contract list.</p>')
    if c['rows']:
        mt = ', '.join(f'{n} {k}' for k, n in sorted(c['market_types'].items(), key=lambda kv: -kv[1]))
        out.append(f'<p>The <a href="{CONTRACTS}/contracts/search">city’s contract list</a> has {len(c["rows"])} records for this vendor, {money(c["listed_total"])} in listed amounts '
                   f'(read {long_date(c["retrieved"])}). How each was offered, as the list records it: {e(mt)}.</p>')
        show = sorted(c['rows'], key=lambda r: -r['amount'])
        cf = s.get('cross_contract_findings', [])
        if cf:
            out.append('<p><b>What the posted documents say.</b> We read the awards and written justifications the procurement office posted. Each point links to the document quoted.</p><ul>')
            for f in cf:
                q = [x for x in f.get('quotes', []) if x.get('url')]
                out.append(f'<li>{e(f["statement"])}' + ''.join(f' <a href="{e(x["url"])}">{e(x["contract"])}</a>: “{e(x["quote"])}”' for x in q[:2]) + '</li>')
            out.append('</ul>')
        read = [r for r in show if r.get('note')]
        if read:
            out.append(f'<details><summary>Contract by contract: what the documents say about {len(read)} of them</summary>')
            for r in read:
                n = r['note']
                parts = [n.get(k, '') for k in ('what_it_buys', 'how_awarded', 'term_and_price', 'responsibility_check')]
                srcs = []
                for f in n.get('facts', []):
                    if f.get('url') and f['url'] not in [u for u, _ in srcs]:
                        srcs.append((f['url'], doc_kind(f.get('document', ''))))
                out.append(f'<p><b>{e(r["contract"])}, {e(r["title"])} ({money(r["amount"])}).</b> ' + ' '.join(e(x.rstrip('.')) + '.' for x in parts if x)
                           + (' Documents read: ' + ', '.join(f'<a href="{e(u)}">{e(k.lower())}</a>' for u, k in srcs[:5]) + '.' if srcs else '') + '</p>')
            out.append('</details>')
        out.append(f'<details><summary>All {len(show)} contract records, largest first</summary><div class="connection"><table><thead><tr><th>Contract</th><th>What it is for</th><th>Agency</th><th>Period</th><th>Amount</th><th>Type and competition</th><th>Orders citing it</th><th>Documents posted</th></tr></thead><tbody>')
        for r in show:
            docs = '<br>'.join(f'<a href="{e(d["url"])}">{e(doc_kind(d["name"]))}</a>' for d in r['documents'][:8]) or 'None posted'
            if len(r['documents']) > 8:
                docs += f'<br>and {len(r["documents"]) - 8} more'
            cites = f'{r["orders_citing"]} ({money(r["orders_total"])})' if r['orders_citing'] else 'None'
            out.append(f'<tr><td>{e(r["contract"])}<br>{e(r["period"] or "")}</td><td>{e(r["title"])}</td><td>{e("; ".join(a for a in r["agencies"] if a))}</td>'
                       f'<td>{e(r["start"])} to {e(r["end"])}</td><td>{money(r["amount"])}</td><td>{e(r["contract_type"] or "Not stated")}; {e(r["market_type"] or "not stated")}</td><td>{cites}</td><td>{docs}</td></tr>')
        out.append('</tbody></table></div></details>')
    else:
        out.append(f'<p>The <a href="{CONTRACTS}/contracts/search">city’s contract list</a> has no record under this vendor’s name (read {long_date(c["retrieved"])}). The list does not hold every small purchase.</p>')
    if c.get('other_vendor'):
        out.append('<p>Orders also cite contract numbers that the list gives to a different vendor: ' + '; '.join(
            f'{e(r["contract"])} ({e(r["listed_vendor"] or "")}, “{e(r["title"])}”; {r["orders"]} orders, {money(r["total"])})' for r in c['other_vendor']) + '. The order field is typed by hand, so this may be a typing error; the two names may also be related organisations.</p>')
    if c['cited_not_listed']:
        x = c['cited_not_listed']
        out.append(f'<details><summary>{len(x)} contract numbers cited on orders but not in the contract list</summary><p>The order’s contract field is typed by hand, so a number can be mistyped, or can belong to a schedule or cooperative agreement the list does not hold.</p><p>'
                   + '; '.join(f'{e(r["contract"])} ({r["orders"]} orders, {money(r["total"])})' for r in x[:40]) + '</p></details>')
    # background
    if b:
        out.append('<h4>Who the vendor is</h4>')
        unopened = [f for f in b.get('facts', []) if f.get('confidence') == 'search-snippet-only']
        facts = [f for f in b.get('facts', []) if f not in unopened]  # only sources that were opened and quoted go in the text
        for key, label in TOPIC:
            fs = [f for f in facts if f.get('topic') == key]
            if not fs:
                continue
            out.append(f'<p><b>{label}.</b> ' + ' '.join(
                f'{e(f["statement"].rstrip("."))}. <a href="{e(f["source_url"])}">{e(f.get("source_title") or "Source")}</a>'
                + (f' ({e(str(f["source_date"]))})' if f.get('source_date') else '')
                + '.' for f in fs) + '</p>')
        nf = b.get('not_found', []) + b.get('could_not_check', [])
        nf += [f'Seen only as a search result, page not opened, so not relied on: {f["source_title"]} ({f["source_url"]})' for f in unopened]
        if nf:
            out.append('<details><summary>Checks that found nothing or could not be run</summary><ul>' + ''.join(f'<li>{link(x)}</li>' for x in nf) + '</ul></details>')
    else:
        out.append('<h4>Who the vendor is</h4><p>Background not yet gathered.</p>')
    if s['pages']:
        out.append('<p>On this site: ' + ', '.join(f'<a href="{e(p[0])}">{e(p[1])}</a>' for p in s['pages']) + '.</p>')
    out.append('</section>')
    return ''.join(out)


def link(text):
    return re.sub(r'(https?://[^\s)]+?)([.,;:]?(?=[\s)]|$))', lambda m: f'<a href="{e(m[1])}">{e(urllib.parse.urlparse(m[1]).netloc)}</a>{m[2]}', e(text).replace('&amp;', '&')) if 'http' in text else e(text)


def build():
    cfg = json.loads((EV / 'vendors.json').read_text())
    out = []
    np_ = EV / 'contract-notes.json'
    notes_all = json.loads(np_.read_text()) if np_.exists() else {}
    for v in cfg['vendors']:
        d = EV / v['key']
        if not (d / 'orders.json').exists():
            continue
        bg = EV / 'background' / f'{v["key"]}.json'
        out.append(summarize(v, json.loads((d / 'orders.json').read_text()), json.loads((d / 'contracts.json').read_text()),
                             json.loads(bg.read_text()) if bg.exists() else None, notes_all))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['vendor', 'purchase_order', 'date', 'fiscal_year', 'agency', 'status', 'title', 'category', 'contract_cited', 'total'])
    for s in out:
        for r in s['order_rows']:
            w.writerow([s['name'], r['po'], r['date'], r['fiscal_year'], r['agency'], r['status'], r['title'], r['category'], r['contract'], f'{r["total"]:.2f}'])
    (DOCS / 'data/dc-vendor-orders.csv').write_text(buf.getvalue())
    pub = {'title': 'What DC bought from each named vendor, under which contracts, and who the vendor is',
           'years': [FIRST_YEAR, LAST_YEAR], 'sources': {'orders': LAYER, 'contracts': CONTRACTS + '/contracts/search'},
           'rules': 'One row per order number; cancelled and zero-amount orders left out. A contract counts as listed when its exact number is in the city contract list. Requester and staff names are not kept.',
           'reproduce': 'python3 scripts/dc_vendor_profiles.py --fetch && python3 scripts/dc_vendor_profiles.py',
           'vendors': [{k: v for k, v in s.items() if k != 'order_rows'} for s in out]}
    (DOCS / 'data/dc-vendor-profiles.json').write_text(json.dumps(pub, indent=1) + '\n')
    nav = (DOCS / 'dc-vendors.html').read_text()
    header = nav[nav.index('<header'):nav.index('</header>') + 9]
    coverage = ''.join(f'<li>{e(x)}</li>' for x in notes_all.get('coverage_notes', []))
    n_orders, n_contracts = sum(s['orders']['rows'] for s in out), sum(len(s['contracts']['rows']) for s in out)
    toc = ' · '.join(f'<a href="#{e(s["key"])}">{e(s["name"])}</a>' for s in out)
    page = f'''<!doctype html><html lang="en"><head><meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>What did DC buy from these vendors, and who are they? — Science Sleuth</title><link rel="stylesheet" href="style.css?v=7"><link rel="stylesheet" href="case.css"><link rel="stylesheet" href="dc-review.css"><link rel="stylesheet" href="navigation.css?v=1"><style>.vendor{{border-top:2px solid #111;margin-top:34px;padding-top:6px}}.vendor h4{{font:600 17px/1.3 -apple-system,BlinkMacSystemFont,sans-serif;margin:22px 0 6px}}.vendor table{{font-size:14px}}.vendor td,.vendor th{{vertical-align:top;text-align:left;padding:6px 10px 6px 0}}.vendor p{{max-width:780px}}</style></head><body>{header}<main class="case"><p class="category">DC spending</p><h2>What did DC buy from these vendors, and who are they?</h2><p>The other DC pages count orders and dollars. This page shows, for {len(out)} vendors named on them, what the {n_orders:,} orders were for, which of the city’s {n_contracts:,} contract records they fall under, and what public records say about each company. It is new work by this site from public sources. Nothing here is a finding against a vendor.</p><p>{toc}</p><p><a href="data/dc-vendor-orders.csv">Every order row (CSV)</a> · <a href="data/dc-vendor-profiles.json">All figures and sources (JSON)</a></p><details><summary>How to read this page, and its limits</summary><ul><li>Orders are from the city’s public purchase-order layer, {FIRST_YEAR} to {LAST_YEAR}, one row per order number, with cancelled and zero-amount orders left out. Totals here can differ slightly from pages that count every row.</li><li>The purchase category and the title are typed by the buying agency. They describe the purchase in a few words and are not an invoice.</li><li>The contract list is the city procurement office’s public list. “Open” means offered on the open market. “Set Aside” means the competition was limited to the city’s certified local businesses. The list is kept by the Office of Contracting and Procurement; agencies that buy for themselves, such as the Department of General Services (numbers starting DCAM) and DC Public Schools (GAGA), are mostly not in it. A missing record does not show that no contract exists.</li><li>Documents are the files the procurement office posted with each contract. A “vendor responsibility finding” is the contracting officer’s written check that the vendor can perform; we link it and have not graded it.</li><li>Company background is from public registries, filings, oversight reports and news, each linked. A lawsuit, protest or news story is not a finding. Where a check found nothing, the page says so.</li><li>Names of city staff and company officers appear in the sources and are left out here.</li>{coverage}</ul></details>{''.join(vendor_html(s) for s in out)}</main><script src="navigation.js?v=1"></script></body></html>'''
    (DOCS / 'dc-vendor-profiles.html').write_text(page)
    print('built', len(out), 'vendors,', n_orders, 'orders,', n_contracts, 'contract records')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--fetch', action='store_true')
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    if a.fetch:
        fetch(a.only)
    build()
