"""Count paired voucher faces in local, hash-verified public extracts. Aggregates only."""
from collections import Counter, defaultdict
from datetime import datetime
import json
from zoneinfo import ZoneInfo
import re
import sys

from dc_repeat_reconcile import cents, read, sha, ROOT, HISTORY, REPEAT

EASTERN = ZoneInfo('America/New_York')
PROTOCOL = '7ebb49ba01a3c981fa27ff2587dd2b2cef05ce6cccd9c4a06b1103fc454c2506'


def base_po(s):
    return re.sub(r'-V\d+$','',(s or '').strip())


def norm(s):
    return ' '.join((s or '').upper().split())


def contract_id(s):
    token = norm(s)
    if not any(ch.isdigit() for ch in token) or set(token)=={'0'}:
        return ''
    return token


def order_set():
    files = read(ROOT/'data/research/dc-snapshot-recheck.json')['years']
    if [r['year'] for r in files]!=list(range(2022,2026)):
        raise ValueError('order years')
    orders,abbreviations = defaultdict(set),defaultdict(set)
    dates = defaultdict(set)
    for item in files:
        path = ROOT/'.private'/f"dc-all-{item['year']}.json"
        if sha(path)!=item['current_sha256']:
            raise ValueError('order snapshot')
        for r in read(path):
            key = base_po(r['PONUMBER'])
            if key:
                dates[key].add(r['ORDEREDDATE'])
                abbreviations[key].add(norm(r['AGENCY_ACRONYM']))
                orders[key].add((r['PONUMBER'],r['POTOTAL'],norm(r['STATUS']),
                                 norm(r['AGENCY_NAME']),norm(r['SUPPLIER']),norm(r['AGENCYCODE'])))
    return orders,abbreviations,dates,[r['current_sha256'] for r in files]


def category(rows, orders):
    a,b = rows
    if a['paymentDate']==b['paymentDate']:
        return 'same_date'
    for k in ('agencyName','vendorName'):
        if not norm(a[k]) or norm(a[k])!=norm(b[k]):
            return 'mixed_or_blank_'+k
    x,y = [cents(r['voucherAmount']) for r in rows]
    if min(x,y)<=0:
        return 'nonpositive'
    if x!=y:
        return 'unequal'
    p,q = [norm(r['paymentNumber']) for r in rows]
    if not p or not q or p==q:
        return 'missing_or_reused_payment_ref'
    if not orders:
        return 'order_absent'
    if len(orders)>1:
        return 'ambiguous_order'
    _,value,status,*_ = next(iter(orders))
    try:
        total = cents(value) if value is not None else 0
    except ValueError:
        return 'subcent_order'
    if status in ('CANCELED','CANCELLED') or not status or total<=0:
        return 'cancelled_unknown_or_nonpositive'
    if any(cents(r['paymentAmount'])!=x for r in rows):
        return 'payment_total_differs'
    return 'full' if x==total else 'half' if x*2==total else 'other'


def traits(rows,order,shared,other_supplier,previous):
    a,b = rows
    v,w = [norm(r['voucherNumber']) for r in rows]
    kind = 'missing' if not v or not w else 'repeated' if v==w else 'distinct'
    name = norm(a['vendorName'])==order[4]
    agency = norm(a['agencyName'])==order[3]
    gap = abs((datetime.strptime(a['paymentDate'],'%m/%d/%Y')-
               datetime.strptime(b['paymentDate'],'%m/%d/%Y')).days)
    return dict(pairs=1,**{kind:1},shared_reference=int(shared),prior_screen=int(previous),
                same_contract=int(bool(contract_id(a['contractNumber'])) and
                                  contract_id(a['contractNumber'])==contract_id(b['contractNumber'])),
                supplier_match=int(name),agency_match=int(agency),both_labels=int(name and agency),
                supplier_other_orders=int(other_supplier),within45=int(gap<=45),
                clean_labels_distinct_unshared=int(name and agency and kind=='distinct' and not shared))


def sensitivity(pair,dates):
    # Compare calendar days. A payment date without a time cannot establish
    # ordering within a day. Ambiguous dates never pass the restriction.
    a,b = [r.get('id') for r in pair]
    relation = 'unknown' if any(i is None or not str(i).strip() for i in (a,b)) else (
        'same' if a==b else 'different')
    ordered = {datetime.fromtimestamp(ms/1000,EASTERN).date() for ms in dates if ms is not None}
    chronology = 'unknown'
    if len(ordered)==1 and None not in dates:
        earliest = min(datetime.strptime(r['paymentDate'],'%m/%d/%Y').date() for r in pair)
        chronology = 'early' if earliest < next(iter(ordered)) else 'consistent'
    return dict(response=relation,chronology=chronology)


def diagnose(records):
    """Descriptive sensitivities after the initial comparison. Release no labels."""
    out = {}
    for label in ('full','half'):
        group = [r for r in records if r['label']==label]
        def rates(subset):
            return dict(n=len(subset),repeated=sum(r['repeat'] for r in subset),
                        distinct=sum(r['distinct'] for r in subset),
                        missing=sum(r['missing'] for r in subset))
        clean = [r for r in group if r['linked'] and not r['shared'] and not r['old']]
        first_by_supplier = {}
        for r in clean:  # by_po sorted lexically, before splitting into strata
            first_by_supplier.setdefault(r['supplier'],r)
        stats = dict(label_agreement=sum(r['linked'] for r in group),
                     outside_both_unshared_linked=rates(clean),
                     one_per_supplier=rates(list(first_by_supplier.values())))
        for field,levels in (('response',('same','different','unknown')),
                             ('chronology',('early','consistent','unknown'))):
            stats[field] = {k:rates([r for r in group if r[field]==k]) for k in levels}
        for name,pool in [('both_checks',group),('both_checks_linked',clean)]:
            stats[name] = rates([r for r in pool if r['response']=='different'
                                 and r['chronology']=='consistent'])
        for key in ('supplier','agency','date_pair','contract'):
            sizes = Counter(r[key] for r in group if r[key])
            largest = max(sizes.values(),default=0)
            stats[key] = dict(groups=len(sizes),largest=largest,
                              excluding_all_largest=rates([r for r in group
                                                         if r[key] and sizes[r[key]]<largest]))
        stats['linked_unshared_with_digit_no_other_order'] = rates(
            [r for r in clean if r['numeric_refs'] and not r['voucher_elsewhere']])
        stats['linked_unshared_without_matching_contract'] = rates(
            [r for r in clean if not r['contract']])
        out[label] = stats
    return out


def main():
    protocol = ROOT/'data/research/summer-fragment-protocol-2026-12-26.md'
    if sha(protocol)!=PROTOCOL:
        raise ValueError('protocol')
    raw = HISTORY/'streetcar-payments-by-contract.json'
    info = read(ROOT/'docs/data/dc-historical-payment-coverage.json')['payment_coverage']
    screen = read(REPEAT/'screen.json')
    if sha(raw)!=info['sha256'] or info['sha256']!=screen['sha256']:
        raise ValueError('payment source changed')
    groups = screen['same_amount_multiple_voucher_date_groups']
    old = {base_po(r['poNumber']) for g in groups for r in g['rows']}
    prior = {base_po(r['order']) for r in read(ROOT/'data/research/dc-repeat-reconciliation.json')['matched_orders']
             if r.get('order')}
    if len(prior)!=2:
        raise ValueError('prior group changed')
    orders,abbreviations,dates,hashes = order_set()
    providers = Counter((o[5],o[4]) for options in orders.values() if len(options)==1
                        for o in options if o[4] and o[5])
    payments = read(raw)
    rows = payments['results']
    if payments['filters'] or len(rows)!=info['returned_rows'] or len(groups)!=417:
        raise ValueError('unexpected extract')
    by_po = defaultdict(list)
    references, voucher_counts = Counter(), Counter()
    quality = Counter()
    for r in rows:
        po = base_po(r['poNumber'])
        if po:
            by_po[po].append(r)
        else:
            quality['no_order_rows']+=1
        if norm(r['voucherNumber']):
            voucher_counts[norm(r['voucherNumber'])]+=1
        if norm(r['paymentNumber']):
            references[r['paymentDate'],norm(r['paymentNumber'])]+=1
        quality['negative_voucher_rows']+=cents(r['voucherAmount'])<0
        quality['versioned_payment_rows']+=po!=(r['poNumber'] or '').strip()
    reasons,counts = Counter(),defaultdict(Counter)
    diagnostics = []
    for po,pair in sorted(by_po.items()):
        if len(pair)!=2:
            continue
        quality['two_row_negative']+=any(cents(r['voucherAmount'])<0 for r in pair)
        quality['identical_pairs']+=pair[0]==pair[1]
        options = orders.get(po,set())
        label = category(pair,options)
        reasons[label]+=1
        if label not in ('full','half','other'):
            continue
        order, = options
        shared = any(references[r['paymentDate'],norm(r['paymentNumber'])]>1 for r in pair)
        fields = traits(pair,order,shared,providers[order[5],order[4]]>1,po in old)
        counts[label].update(fields)
        suffix = re.search(r'\(([^)]+)\)$',norm(pair[0]['agencyName']))
        agrees = bool(fields['agency_match'] or (suffix and abbreviations[po]=={suffix[1]}))
        diagnostics.append(dict(**sensitivity(pair,dates[po]),label=label,repeat=fields.get('repeated',0),
            distinct=fields.get('distinct',0),missing=fields.get('missing',0),shared=shared,
            supplier=order[4],agency=order[5],contract=contract_id(pair[0]['contractNumber']) if fields['same_contract'] else None,
            date_pair=tuple(sorted(r['paymentDate'] for r in pair)),old=po in prior or po in old,
            linked=bool(fields['supplier_match'] and agrees),
            numeric_refs=all(any(c.isdigit() for c in norm(r['voucherNumber'])) for r in pair),
            voucher_elsewhere=any(voucher_counts[norm(r['voucherNumber'])] >
                                  (2 if fields.get('repeated') else 1) for r in pair)))
        if po not in prior:
            counts[label+'_without_prior'].update(fields)
        if po not in prior and po not in old:
            counts[label+'_outside_both'].update(fields)
    return dict(protocol=PROTOCOL,payment_sha256=info['sha256'],order_sha256=hashes,
                screen_sha256=sha(REPEAT/'screen.json'),rows=len(rows),screen_groups=len(groups),
                order_keys=len(by_po),two_row_orders=sum(reasons.values()),quality=quality,
                exclusive_outcomes=reasons,comparisons=counts,diagnostics=diagnose(diagnostics))


if __name__=='__main__':
    output = main()
    if '--verify' in sys.argv:
        if output!=read(ROOT/'data/research/dc-two-rows.json'):
            raise ValueError('aggregate comparison changed')
        print('Matched aggregate DC receipt.')
    else:
        print(json.dumps(output,indent=2,sort_keys=True))
