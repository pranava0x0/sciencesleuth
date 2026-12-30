"""Screen complete purchase-card snapshot by agency/merchant/NY day.
Amounts are reference bands, never a legal classification or misconduct finding.
No cardholder, invoice or requirement identifier exists in the source layer.
"""
import json,sqlite3,hashlib,re,collections,calendar
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from decimal import Decimal as D
from dc_history_acquire import ROOT,RAW,write,now
PC=ROOT/'data/raw/new/purchase-cards';OUT=RAW/'pcard-context';NY=ZoneInfo('America/New_York')
def day(t):return datetime.fromtimestamp(t/1000,NY).date().isoformat()
def cents(x):return int(round(float(x)*100))
def cleanrow(r):
 x=dict(r);x['OBJECTID']=int(x['OBJECTID']);x['date_america_new_york']=day(x['TRANSACTION_DATE']);return x
manifest=json.loads((PC/'manifest.json').read_text());assert manifest['count_matches_snapshot']
c=sqlite3.connect('file:'+str(PC/'purchase-cards.sqlite')+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
count=c.execute('select count(*),count(distinct OBJECTID) from cards').fetchone();assert count[0]==count[1]==manifest['rows']
years=collections.Counter();ranges=collections.defaultdict(list);nonmidnight=0;negative=zero=missingdate=0;precise=0
for r in c.execute('select OBJECTID,TRANSACTION_DATE,TRANSACTION_AMOUNT from cards'):
 t=r['TRANSACTION_DATE'];amount=r['TRANSACTION_AMOUNT'];negative+=amount<0;zero+=amount==0
 if abs(amount*100-round(amount*100))>1e-5:precise+=1
 if t is None:missingdate+=1;continue
 dt=datetime.fromtimestamp(t/1000,NY);years[str(dt.year)]+=1;ranges[str(dt.year)].append(t);nonmidnight+=bool(dt.hour or dt.minute or dt.second)
q='''select AGENCY,VENDOR_NAME,TRANSACTION_DATE,count(*) AS total_rows,
 sum(case when TRANSACTION_AMOUNT>0 and TRANSACTION_AMOUNT<=2500 then 1 else 0 end) AS n2500,
 sum(case when TRANSACTION_AMOUNT>0 and TRANSACTION_AMOUNT<=2500 then TRANSACTION_AMOUNT else 0 end) AS s2500,
 sum(case when TRANSACTION_AMOUNT>0 and TRANSACTION_AMOUNT<=5000 then 1 else 0 end) AS n5000,
 sum(case when TRANSACTION_AMOUNT>0 and TRANSACTION_AMOUNT<=5000 then TRANSACTION_AMOUNT else 0 end) AS s5000
 from cards where TRANSACTION_DATE is not null group by AGENCY,VENDOR_NAME,TRANSACTION_DATE
 having (n2500>=2 and s2500>2500.001) or (n5000>=2 and s5000>5000.001)'''
groups=[];byyear=collections.Counter();processor=re.compile(r'^(?:PAYPAL(?:\.COM)?|VENMO|SQUARE|STRIPE|CLOVER|TOAST|SUMUP|APPLE PAY)$',re.I)
for r in c.execute(q).fetchall():
 agency,vendor,t=r['AGENCY'],r['VENDOR_NAME'],r['TRANSACTION_DATE'];date=day(t);rows=[cleanrow(x) for x in c.execute('select * from cards where AGENCY=? AND VENDOR_NAME=? AND TRANSACTION_DATE=? order by OBJECTID',(agency,vendor,t))];refs=[]
 for reference in [2500,5000]:
  eligible=[x for x in rows if 0<cents(x['TRANSACTION_AMOUNT'])<=reference*100]
  if len(eligible)>=2 and sum(cents(x['TRANSACTION_AMOUNT']) for x in eligible)>reference*100:
   refs.append({'reference_amount_usd':reference,'positive_rows_at_or_below_reference':len(eligible),'eligible_positive_sum_usd':format(D(sum(cents(x['TRANSACTION_AMOUNT']) for x in eligible))/100,'.2f'),'rows_in_upper_10_percent_of_reference':sum(cents(x['TRANSACTION_AMOUNT'])>=reference*90 for x in eligible)})
 if not refs:continue
 neg=[cleanrow(x) for x in c.execute('select * from cards where AGENCY=? AND VENDOR_NAME=? AND TRANSACTION_DATE between ? and ? AND TRANSACTION_AMOUNT<0 order by TRANSACTION_DATE,OBJECTID',(agency,vendor,t-30*86400000,t+30*86400000))]
 amounts={cents(x['TRANSACTION_AMOUNT']) for x in rows if x['TRANSACTION_AMOUNT']>0};possible=[x['OBJECTID'] for x in neg if -cents(x['TRANSACTION_AMOUNT']) in amounts]
 ident=hashlib.sha256((agency+'\n'+vendor+'\n'+date).encode()).hexdigest()[:16]
 groups.append({'id':'pcard-'+ident,'agency':agency,'merchant_name_as_reported':vendor,'date_america_new_york':date,'year':int(date[:4]),'rows':rows,'reference_screens':refs,'generic_payment_processor':bool(processor.fullmatch(vendor.strip())),'negative_rows_same_agency_merchant_within_30days':neg,'possible_equal_amount_offset_row_ids':possible,'offset_interpretation':'Same amount/merchant/agency and nearby date only; absent cardholder/invoice identifiers prevent confirmed reversal or reissue linkage. These credits are not automatically netted against the candidate group.','review_status':'Machine screen; no shared requirement, same cardholder, applicable waiver or violation established.'});byyear[date[:4]]+=1
counts={'source_rows':count[0],'distinct_source_objectids':count[1],'negative_amount_rows':negative,'zero_amount_rows':zero,'missing_transaction_dates':missingdate,'non_midnight_america_new_york_timestamps':nonmidnight,'source_amounts_with_more_than_two_decimal_precision':precise,'candidate_agency_merchant_days':len(groups),'candidate_groups_by_year':dict(sorted(byyear.items())),'generic_processor_candidate_groups':sum(g['generic_payment_processor'] for g in groups)}
limitations=['One isolated source row is dated2000; the regular annual series starts2009, with no2001–08rows. The outlier does not establish historical coverage for those missing years.','Reference screens of $2,500/$5,000 are descriptive, not automatic legal limits for all years, cardholders or purchases. Historical policies and written delegations/waivers require independent checking.','The layer does not contain cardholder, item/purpose, invoice, post date or requirement identifiers. Same agency/merchant/day does not establish the same buyer, supplier behind a payment processor, or a split requirement.','Identical visible rows with distinct OBJECTIDs are retained. The known Sandy Dang case contains two otherwise-identical $5,000 charges that must not be deduplicated by visible fields.','Generic PAYPAL can combine unrelated recipients; original agency documentation is needed. Merchant category is not a reliable substitute for the actual goods/service determination.','Credits are retained as context. Equal amount and nearby date do not prove a reversal, refund or reissue of a particular positive charge.','An agency may have obtained a written temporary limit increase or prohibited-item waiver; absence from this dataset is not absence of approval.','No flagged-dollar total, probability of wrongdoing or public-loss estimate is computed. A public new lead requires additional documentary context.','OCP’s FY2026 oversight attachment page 252 reports a later policy change effective October 29, 2025 ($5,000 to $10,000 stated single-purchase threshold; $20,000 to $40,000 monthly cycle). The actual revised signed policy and separate services/construction treatment are unverified, and the row also contains a conflicting anticipated-end year. The live indexed policy URL retains a 2023 cover date with a $40,000 body figure, so it is not treated as an immutable historical version. Reference screens are not legal-limit determinations.']
write(OUT/'all-merchant-day-screens.json',{'updated_at':now(),'timezone':'America/New_York','counts':counts,'limitations':limitations,'groups':groups})
coverage={'updated_at':now(),'timezone':'America/New_York','source':manifest['source'],'source_snapshot_finished_utc':manifest['finished_utc'],'counts':counts,'year_coverage':[{'year':int(y),'rows':n,'earliest_ny_date':day(min(ranges[y])),'latest_ny_date':day(max(ranges[y]))} for y,n in sorted(years.items())],'limitations':limitations,'status':'Complete retrieved source snapshot and machine screening; no new misconduct finding.','reproduce':['python3 scripts/dc_purchase_cards_fetch.py','python3 scripts/dc_history_pcard_screen.py']}
write(ROOT/'docs/data/dc-purchase-card-coverage.json',coverage);print(json.dumps(counts,indent=2))
# Private triage order only; no fraud score. Specific merchants/fewer rows are easier to source-check.
ranked=sorted(groups,key=lambda g:(g['generic_payment_processor'],len(g['rows'])>5,-sum(x['rows_in_upper_10_percent_of_reference'] for x in g['reference_screens']),-g['year'],g['agency']))
write(OUT/'candidate-review-queue.json',[{'id':g['id'],'agency':g['agency'],'merchant':g['merchant_name_as_reported'],'date':g['date_america_new_york'],'amounts':[x['TRANSACTION_AMOUNT'] for x in g['rows']],'generic_processor':g['generic_payment_processor'],'possible_offset_ids':g['possible_equal_amount_offset_row_ids'],'status':g['review_status']} for g in ranked])
print('Private candidate queue written; amount matches are not misconduct findings')
