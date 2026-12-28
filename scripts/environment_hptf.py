"""Reconcile HPTF recommendation 10 against original contract and public vouchers.

Reads frozen primary-source files. Optional --fetch obtains scoped payment headers
with normal TLS verification. Amounts are not a determination of recoverable debt.
"""
import argparse
import collections
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/raw/new/history'
OUT = RAW / 'astra-depth'

def read(path):
    return json.loads(path.read_text())

def money(value):
    return Decimal(value.replace('$', '').replace(',', ''))

def source(path, url, pages=None):
    return dict(file=str(path.relative_to(ROOT)), url=url, pdf_pages=pages,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())

def fetch(url, payload=None):
    req = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(),
                                 headers={'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json'})
    return urllib.request.urlopen(req, timeout=60).read()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    broad = read(RAW / 'streetcar-payments-by-contract.json')
    assert broad['filters'] == [], 'Broad-source scope changed'
    rows = [r for r in broad['results'] if (r.get('contractNumber') or '').strip().upper() == 'CW35134']
    assert len(rows) == len({r['voucherNumber'] for r in rows}) == 9
    audit = read(RAW / 'report-4e88a5babb58a973.pages.json')
    contract = read(OUT / 'cw35134-base-signed.ocr.json')
    assert '$2,352,000' in audit[17] and 'PASS' in audit[15] and '$9.4 million' in audit[15]
    assert '4002' in contract['4'] and '$7,840.00' in contract['4']
    assert Decimal(300) * Decimal(7840) == Decimal(2352000)
    grouped = collections.defaultdict(list)
    for r in rows:
        grouped[r['poNumber']].append(r)
    po_records = read(OUT / 'cw35134-pass-matches.json')
    po_index = {x['row']['PONUMBER']: x['row'] for x in po_records}
    payment_sources = []
    groups = []
    for po, rs in sorted(grouped.items()):
        p = OUT / (po + '-hptf-payments.json')
        payload = {'FilterBy': [{'name': 'PONumber', 'value': po}], 'OrderBy': []}
        if args.fetch and not p.exists():
            p.write_bytes(fetch('https://contracts.ocp.dc.gov/api/payments/search', payload))
        if p.exists():
            scoped = read(p)
            assert scoped['filters'][0]['value'] == po
            assert {r['voucherNumber'] for r in scoped['results']} == {r['voucherNumber'] for r in rs}
            payment_sources.append(dict(**source(p, 'https://contracts.ocp.dc.gov/api/payments/search'), payload=payload))
        details = []
        for r in rs:
            p = OUT / (r['voucherNumber'] + '-hptf-detail.json')
            url = 'https://contracts.ocp.dc.gov/api/payments/details?id=' + urllib.parse.quote(r['id'], safe='')
            if args.fetch and not p.exists():
                p.write_bytes(fetch(url))
            d = read(p)
            assert d['voucherNumber'] == r['voucherNumber'] and d['voucherAmount'] == r['voucherAmount']
            payment_sources.append(source(p, url))
            details.append({k: d[k] for k in ['voucherNumber', 'invoiceDate', 'paymentDate', 'voucherAmount']})
        total = sum((money(r['voucherAmount']) for r in rs), Decimal(0))
        groups.append(dict(po=po, voucher_count=len(rs), voucher_total_usd=str(total),
                           po_total_usd=str(po_index[po]['POTOTAL']), po_title=po_index[po]['POTITLE'], vouchers=details))
    source_rows = [
        source(RAW / 'report-4e88a5babb58a973.pdf', read(RAW / 'report-4e88a5babb58a973.pdf.source.json')['url'], [16,17,18,28,39]),
        source(RAW / 'report-9e6ec8467f276711.pdf', 'https://www.oig.dc.gov/sites/default/files/Reports/DCOIG_Report_2026-ES-01.pdf', [7,44]),
        source(OUT / 'cw35134-base-signed.pdf', 'https://contracts.ocp.dc.gov/contracts/attachments/' + read(OUT / 'cw35134-detail.json')['documents'][0]['id'], [2,5,11,12,16]),
        source(OUT / 'cw35134-b23-0711-original-packet.pdf', read(OUT / 'cw35134-b23-0711-original-packet.source.json')['url'], [4,7,15,37]),
    ]
    result = dict(
        generated_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        conclusion='The OIG recovery recommendation became Closed-Unresolved; the public sources do not establish a refund or an outstanding enforceable balance.',
        finding=dict(report='20-1-23DB', recommendation=10, amount_usd='2352000',
                     attribution='OIG calls this improper payments. DHCD disputes that characterization.',
                     payment_basis='PDF p16 reports PASS data showed approximately $9.4 million billed and received over five years; the published report does not provide an invoice-level derivation of the separate $2.352 million figure.'),
        contract=dict(number='CW35134', contractor='Tax Credit Asset Management',
                      type='Requirements contract with fixed unit prices',
                      option_four_start='2019-11-10', option_four_end='2020-11-09',
                      monitoring_clin='4002', estimated_projects=300, unit_price_usd='7840', estimated_line_total_usd='2352000',
                      option_total_usd='2861460', modification_8_usd='953820', modification_10_usd='1907640',
                      qualification='Estimated quantities are not a representation of quantities required or ordered. C.5.3 nevertheless requires monitoring and annual site visits; C.5.8 requires meetings. Equal estimate and recommended recovery does not prove the audit substituted a ceiling for actual payments.',
                      audit_clin_discrepancy='Recommendation 10 says CLIN 1002 during option four; signed contract page 5 identifies option-four monitoring as CLIN 4002. Footnote 16 correctly lists 4002.'),
        response=dict(pdf_page=39, position='DHCD agreed improper payments should be recovered but denied that payments were improper, asserting services were performed as directed.',
                      report_date_dispute='DHCD says monthly reports were produced in 2016 and furnished to OIG in July 2021. OIG says reports produced July 8, 2021 could not be relied upon and did not count HPTF compliance services.'),
        status=[dict(year=2024, status='Open-Unresolved / Disagreed', pdf_page=53),
                dict(year=2025, status='Closed-Unresolved', pdf_page=44, legend_page=7,
                     meaning='Closed without agency implementation. The general legend lists possible reasons; this source does not identify a case-specific reason.')],
        voucher_groups=groups,
        limitations=['Portal records contain payment headers, not invoices, service periods, CLIN allocations, deliverable acceptance, or bank confirmations.',
                     'Invoice dates cannot establish service periods. The February 2019 voucher precedes option four; the April 2021 voucher postdates it, but neither can be allocated solely by dates.',
                     'PO623914 matches modification 10 amount exactly. The other PO commitments and observed vouchers do not reconcile the full option-year value.',
                     'The nine vouchers are an incomplete public window compared with the audit five-year $9.4 million population; no missing amount is labeled unpaid or recovered.',
                     'No negative voucher in these matches is not proof no recovery, offset, settlement, or reclassification occurred.',
                     'The 2022 loan-servicing evaluation excludes asset management and concerns CW70389, not a resolution of CW35134 recommendation 10.'],
        sources=source_rows, payment_sources=payment_sources,
        broad_payment_source=source(RAW / 'streetcar-payments-by-contract.json', 'https://contracts.ocp.dc.gov/api/payments/search'),
    )
    (OUT / 'hptf-reconciliation.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(voucher_groups=[{k: g[k] for k in ['po','voucher_count','voucher_total_usd','po_total_usd']} for g in groups], conclusion=result['conclusion']), indent=2))

if __name__ == '__main__':
    main()
