"""Screen all returned 2022–2025 PASS rows; amounts alone do not set priority."""
import json,re,hashlib,csv,io,os
from collections import defaultdict,Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from pathlib import Path
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from dc_dates import order_day  # noqa: E402  (order timestamps carry the Eastern offset twice)
ROOT=Path(__file__).resolve().parents[1];RAW=Path(os.environ.get('DC_ORDER_RAW',ROOT/'.private'));OUT=ROOT/'docs/data'
from site_privacy import scrub


def verified_orders(folder):
    manifest = json.loads((ROOT / 'data/research/dc-snapshot-recheck.json').read_text())['years']
    if [entry['year'] for entry in manifest] != list(range(2022, 2026)):
        raise ValueError('Incomplete purchase-order manifest')
    rows, hashes = {}, {}
    for entry in manifest:
        year = entry['year']
        path = folder / f'dc-all-{year}.json'
        if not path.is_file():
            raise ValueError(f'Missing {year} purchase orders. Set DC_ORDER_RAW to the verified snapshot.')
        data = path.read_bytes()
        hashes[year] = hashlib.sha256(data).hexdigest()
        if hashes[year] != entry['current_sha256']:
            raise ValueError(f'Wrong {year} purchase-order snapshot. No output written.')
        rows[year] = json.loads(data)
        if len(rows[year]) != entry['current_rows']:
            raise ValueError(f'Unexpected row count for {year}')
    return rows, hashes


def day(r):return order_day(r['ORDEREDDATE'])
def amount(rs):return str(sum(Decimal(str(r['POTOTAL'])) for r in rs).quantize(Decimal('.01')))
def valid_contract(s):return (s or '').strip().upper() not in ['', 'N/A','NA','NONE','NO','PO','PO ISSUE','NOT APPLICABLE']
def main():
 raw,hashes=verified_orders(RAW);versions={};conflicts=[]
 for r in sum(raw.values(),[]):
  k=(r['PONUMBER'] or '').strip()
  if not k:continue
  if k in versions and any(r[f]!=versions[k][f] for f in ['POTOTAL','SUPPLIER','ORDEREDDATE','REQUISTIONNUMBER']):conflicts.append(k)
  if k not in versions or (r['AGENCY_ACRONYM'] and not versions[k]['AGENCY_ACRONYM']):versions[k]=r
 assert not conflicts,conflicts
 rs=list(versions.values());assert len({re.sub(r'-V\d+$','',r['PONUMBER']) for r in rs})==len(rs)
 years=[]
 for y in raw:
  a=[r for r in rs if day(r).startswith(str(y))];positive=[r for r in a if r['POTOTAL']>0 and r['STATUS'].lower() not in ['cancelled','canceled']]
  years.append(dict(year=y,raw_rows=len(raw[y]),rows_without_po=sum(not (r['PONUMBER'] or '').strip() for r in raw[y]),orders=len(a),positive_orders=len(positive),near_10000=sum(9500<=r['POTOTAL']<10000 for r in positive),exactly_10000=sum(r['POTOTAL']==10000 for r in positive),minimum_date=min(day(r) for r in a),maximum_date=max(day(r) for r in a),sha256=hashes[y]))
 small=[r for r in rs if 0<r['POTOTAL']<=10000 and r['STATUS'].lower() not in ['cancelled','canceled']];daily=defaultdict(list)
 for r in small:daily[(r['SUPPLIER'],r['AGENCYCODE'],day(r))].append(r)
 groups=[];seen=set()
 for (vendor,agency,date),a in daily.items():
  candidates=[]
  for field,why in [('REQUISTIONNUMBER','Shared requisition'),('POTITLE','Same order title')]:
   sub=defaultdict(list)
   for r in a:
    if r[field]:sub[r[field]].append(r)
   candidates.extend((g,why) for g in sub.values() if len(g)>1 and Decimal(amount(g))>10000)
  near=[r for r in a if 9500<=r['POTOTAL']<=10000]
  if len(near)>1:candidates.append((near,'Repeated amounts near $10,000'))
  for g,why in candidates:
   key=tuple(sorted(r['PONUMBER'] for r in g))
   if key in seen:continue
   seen.add(key);revised=any(re.search(r'-V\d+$',r['PONUMBER']) for r in g)
   if all(r['AGENCYCODE']=='FK0' for r in g):continue # Individual tuition/support records are not useful vendor-splitting leads.
   missing=sum(not valid_contract(r['CONTRACTNUMBER']) for r in g)
   level='Related work' if why in ['Shared requisition','Same order title'] else 'Amount pattern'
   if revised:level='Check revision dates'
   orders=[dict(po=r['PONUMBER'],amount=r['POTOTAL'],title=r['POTITLE'],requisition=r['REQUISTIONNUMBER'],contract=r['CONTRACTNUMBER'],status=r['STATUS']) for r in sorted(g,key=lambda x:x['PONUMBER'])]
   groups.append(dict(id='g-'+hashlib.sha256('|'.join(key).encode()).hexdigest()[:10],year=int(date[:4]),date=date,vendor=vendor,agency=agency,agency_name=next((r['AGENCY_NAME'] for r in g if r['AGENCY_ACRONYM']),g[0]['AGENCY_NAME']),count=len(g),total=amount(g),reason=why,review_group=level,missing_contract_fields=missing,shared_requester=len({r['REQUESTER'] for r in g})==1,orders=orders,limitation='Contract fields and titles do not establish whether competitive requirements applied. Invoices and ordering authority are needed.'))
 groups.sort(key=lambda g:({'Related work':0,'Amount pattern':1,'Check revision dates':2}[g['review_group']],-g['count'],g['date'],g['vendor']))
 d=dict(years=years,groups=groups,coverage='All rows returned by the public PASS layer with ORDEREDDATE in calendar 2022–2025, without amount or vendor filters. This is the current published PO snapshot, not a complete historical transaction ledger.',source='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16',notes=['Dates use America/New_York, as declared by the ArcGIS layer metadata.','Agency lookup and commodity rows repeat purchase orders; one amount per full PO ID is retained. Rows without a usable PO number are counted separately and excluded from grouping.','This snapshot has one returned version per base PO. A revision date may replace the original award date.','The source describes a $2,500 publication floor but returns some smaller orders; coverage below that amount is not assured.','No person-to-person relationship is inferred from a requester field.','The list is a reproducible review screen, not a probability or determination of misconduct.','FK0 individual tuition/support records are excluded from vendor-splitting leads.'])
 (OUT/'dc-four-years.json').write_text(scrub(json.dumps(d,indent=2)+'\n'))
 buf=io.StringIO();w=csv.writer(buf,lineterminator="\n");w.writerow(['year','date','vendor','agency','reason','review_group','orders','total','po_ids'])
 for g in groups:w.writerow([g[k] for k in ['year','date','vendor','agency','reason','review_group','count','total']]+['; '.join(r['po'] for r in g['orders'])])
 (OUT/'dc-order-review.csv').write_text(scrub(buf.getvalue()))
 print('Years',years);print('Review groups',len(groups),Counter(g['review_group'] for g in groups))
if __name__=='__main__':main()
