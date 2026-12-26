"""Read-only follow-up of a preselected screen in existing local caches.

Print aggregates only. No vendor, voucher, invoice, payment or account identifiers.
"""
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'data/raw/new/history'
REPEAT = HISTORY / 'payment-repeat'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def cents(amount):
    value = Decimal(str(amount).translate(str.maketrans({'$':'', ',':'','(':'-',')':''})))*100
    if value != value.to_integral_value():
        raise ValueError('fractional cent')
    return int(value)


def key(row, portal=False):
    if portal:
        return (row['PONumber'],row['PaymentDate'],cents(row['VoucherAmount']),cents(row['PaymentAmount']),
                row['VoucherNumber'] or None, row['ACHChequeNumber'] or None)
    return (row['poNumber'],row['paymentDate'],cents(row['voucherAmount']),cents(row['paymentAmount']),
            row['voucherNumber'] or None,row['paymentNumber'] or None)


def match(rows, portal):
    available = Counter(key(v,True) for v in portal)
    counts = Counter()
    for row in rows:
        k = key(row)
        if not available[k] or (not k[4] and not k[5]):
            counts['missing'] += 1
            continue
        available[k] -= 1
        counts['voucher' if k[4] else 'payment_only'] += 1
    return counts


def order_records():
    manifest = read(ROOT/'data/research/dc-snapshot-recheck.json')
    orders = defaultdict(set)
    for year in manifest['years']:
        path = ROOT/'.private'/f"dc-all-{year['year']}.json"
        if sha(path) != year['current_sha256']:
            raise ValueError('order snapshot changed')
        for row in read(path):
            po = (row['PONUMBER'] or '').strip()
            if po:
                orders[re.sub(r'-V\d+$','',po)].add(
                    (po, row['POTOTAL'],row['STATUS'],row['AGENCYCODE'],row['SUPPLIER']))
    return orders


def summarize(order, rows):
    # A payment can cover several vouchers. Never sum repeated payment totals.
    amounts = [cents(v['VoucherAmount']) for v in rows]
    voucher_ids = [r['VoucherNumber'] for r in rows if r['VoucherNumber']]
    types = {r['PaymentType'] for r in rows if r['PaymentType']}
    paid = {r['ACHChequeNumber'] for r in rows if r['ACHChequeNumber']}
    full_twice = len(rows)==2 and amounts==[order,order] and order>0
    return dict(rows=len(rows), missing_vouchers=len(rows)-len(voucher_ids),
                repeated_known_vouchers=len(voucher_ids)-len(set(voucher_ids)),
                negative_rows=sum(v < 0 for v in amounts),
                differing_payment_total=sum(cents(v['PaymentAmount'])!=a for v,a in zip(rows,amounts)),
                face_sum_above_order=sum(amounts)>order, full_face_twice=full_twice,
                channel_change=len(types)>1, different_payment_refs=len(paid)>1)


def main():
    selected = read(REPEAT/'selected-groups.json')
    screen = read(REPEAT/'screen.json')
    groups = screen['same_amount_multiple_voucher_date_groups']
    def dates(g):
        return [datetime.strptime(r['paymentDate'],'%m/%d/%Y') for r in g['rows']]
    eligible = [g for g in groups if cents(g['amount_usd']) >= 1000000 and
                (max(dates(g))-min(dates(g))).days <= 45]
    ranked = sorted(eligible, key=lambda g: -cents(g['amount_usd']))[:25]
    # The archived follow-up predates the known-voucher requirement. Compare
    # actual row lists, not the two versions' incompatible summary fields.
    current = ranked + [g for g in groups if max(dates(g)).year>=2023]
    if [g['rows'] for g in selected[:len(current)]] != [g['rows'] for g in current]:
        raise ValueError('selection changed')
    legacy = selected[len(current):]
    if any(len({r['voucherNumber'] for r in g['rows'] if r['voucherNumber']})!=1 or
           not any(not r['voucherNumber'] for r in g['rows']) for g in legacy):
        raise ValueError('unexpected selection difference')
    legacy_pos = {g['rows'][0]['poNumber'] for g in legacy}
    by_po = defaultdict(list)
    for g in selected:
        for r in g['rows']:
            by_po[r['poNumber']].append(r)
    raw = HISTORY/'streetcar-payments-by-contract.json'
    coverage = read(ROOT/'docs/data/dc-historical-payment-coverage.json')['payment_coverage']
    if sha(raw)!=coverage['sha256'] or screen['sha256']!=coverage['sha256']:
        raise ValueError('payment snapshot changed')
    payments = read(raw)
    if payments['filters'] or len(payments['results'])!=coverage['returned_rows']:
        raise ValueError('coverage mismatch')
    records = defaultdict(list)
    for r in payments['results']:
        if r['poNumber'] in by_po:
            records[r['poNumber']].append(r)
    del payments
    orders = order_records()
    stats, checks, alternate_hashes = Counter(), [], []
    for po, selected_rows in sorted(by_po.items()):
        if not re.fullmatch('PO[0-9]+',po):
            raise ValueError('unexpected order format')
        portal_file = REPEAT/(po+'-alternate.json')
        alt = read(portal_file)
        if alt['query']['PONumber']!=po or any(r['PONumber']!=po for r in alt['rows']):
            raise ValueError('wrong portal slice')
        alternate_hashes.append(sha(portal_file))
        subset, rows = records[po],alt['rows']
        if Counter(map(key,selected_rows))-Counter(map(key,subset)):
            raise ValueError('not in original export')
        matched = match(selected_rows,rows)
        stats.update(matched)
        stats['selected_rows'] += len(selected_rows)
        stats['alternate_rows'] += len(rows)
        stats['portal_invoice_present'] += sum(bool(r['InvoiceNumber']) for r in rows)
        stats['orders_with_negative_vouchers'] += any(cents(r['VoucherAmount'])<0 for r in rows)
        stats['orders_with_multiple_vendor_labels'] += len({r['vendorName'] for r in subset})>1
        stats['orders_with_exact_repeated_rows'] += len(set(map(key,subset))) < len(subset)
        stats['orders_complete_key_multiset'] += (Counter(map(key,subset)) ==
                                                  Counter(key(v,True) for v in rows))
        if len(orders[po])!=1:
            stats['order_missing_or_ambiguous'] += 1
            continue
        version, amount, status, agency, supplier = next(iter(orders[po]))
        total = cents(amount)
        if status.lower() in {'canceled','cancelled'}:
            stats['canceled'] += 1
            continue
        if not rows:
            stats['no_portal_rows'] += 1
            continue
        entry = summarize(total,rows)
        entry['legacy_missing_voucher_group'] = po in legacy_pos
        entry['complete_crosscheck'] = Counter(map(key,subset))==Counter(key(v,True) for v in rows)
        entry['selected_reconciled'] = not matched['missing']
        entry['same_agency_supplier_other_orders'] = sum(
            any((a,s)==(agency,supplier) for _,_,_,a,s in details)
            for number,details in orders.items() if number!=po and supplier)
        # Release a locator only for a fully cross-checked two-face exception.
        if entry['full_face_twice'] and entry['complete_crosscheck']:
            dates_sorted = sorted(rows,key=lambda v:datetime.strptime(v['PaymentDate'],'%m/%d/%Y'))
            entry.update(order=version, order_cents=total, order_status=status,
                         days_apart=(datetime.strptime(dates_sorted[1]['PaymentDate'],'%m/%d/%Y')-
                                     datetime.strptime(dates_sorted[0]['PaymentDate'],'%m/%d/%Y')).days,
                         channels=[v['PaymentType'] for v in dates_sorted],
                         same_label=len({v['vendorName'] for v in subset})==1,
                         payment_refs_present=all(v['ACHChequeNumber'] for v in rows),
                         invoice_dates_available=all(v['InvoiceDate'] for v in rows))
        checks.append(entry)
    return dict(screen_groups=len(groups),current_selection=len(current),legacy_groups=len(legacy),selected_groups=len(selected), orders=len(by_po), stats=dict(stats),
                original_payment_sha256=coverage['sha256'], selected_sha256=sha(REPEAT/'selected-groups.json'),
                portal_projection_set_sha256=hashlib.sha256(''.join(sorted(alternate_hashes)).encode()).hexdigest(),
                matched_orders=checks)


if __name__=='__main__':
    print(json.dumps(main(),indent=2))
