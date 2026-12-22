"""Compare suppliers within each recorded agency/fiscal year.
Spec: all saved FY2022–2026 rows contribute to agency-year denominators. Select
exact-name pairs with >=25% of recorded value, >=$1m and >=3 orders in >=2 years.
These are review priorities, not competition findings.
"""
from collections import defaultdict
from decimal import Decimal
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data/evidence/dc-contract-list/order-amounts.json"
OUT=ROOT/"docs/data/dc-supplier-years.json"
PARAMS=dict(min_share="0.25",min_annual_usd="1000000",min_orders=3,min_years=2)
def analyze(data,params=None):
    p=params or PARAMS;totals=defaultdict(Decimal);year_counts=defaultdict(int)
    pairs=defaultdict(lambda:defaultdict(lambda:dict(orders=0,amount=Decimal(0))))
    missing_agency=0
    for raw in data["rows"]:
        r=dict(zip(data["fields"],raw));amount=Decimal(str(r["total"]))
        if not amount.is_finite() or amount<=0:raise ValueError("Expected finite positive latest-order totals")
        year=str(r["fiscal_year"]);year_counts[year]+=1;agency=r["agency"].strip()
        if not agency:missing_agency+=1;continue
        supplier=data["suppliers"][r["supplier"]];totals[(agency,year)]+=amount
        bucket=pairs[(agency,supplier)][year];bucket["orders"]+=1;bucket["amount"]+=amount
    results=[]
    for (agency,supplier),years in pairs.items():
        values=[]
        for year,r in sorted(years.items()):
            share=r["amount"]/totals[(agency,year)]
            qualifies=share>=Decimal(p["min_share"]) and r["amount"]>=Decimal(p["min_annual_usd"]) and r["orders"]>=p["min_orders"]
            values.append(dict(fiscal_year=year,orders=r["orders"],order_total_usd=str(r["amount"].quantize(Decimal(".01"))),
                               agency_order_total_usd=str(totals[(agency,year)].quantize(Decimal(".01"))),
                               share_percent=str((share*100).quantize(Decimal(".01"))),meets_screen=qualifies))
        count=sum(v["meets_screen"] for v in values)
        if count>=p["min_years"] and not supplier.startswith("Payee that may be an individual"):
            results.append(dict(agency=agency,supplier=supplier,qualifying_years=count,years=values))
    results.sort(key=lambda r:(-r["qualifying_years"],-sum(Decimal(y["order_total_usd"]) for y in r["years"] if y["meets_screen"]),r["agency"],r["supplier"]))
    return dict(source_url=data["source"],source_retrieved=data["retrieved"],source_where=data["where"],
                source_file="data/evidence/dc-contract-list/order-amounts.json",params=p,
                coverage=dict(input_orders=len(data["rows"]),orders_by_fiscal_year=dict(sorted(year_counts.items())),
                              agency_years=len(totals),missing_agency_orders=missing_agency,named_pairs_meeting_screen=len(results)),
                interpretation="Share of recorded latest purchase-order amounts, not paid expenditure or market share. A multiyear service contract, essential service or central purchasing arrangement can explain the pattern.",
                limits=["Fiscal years are represented, not certified complete.","Exact supplier spellings are kept separate; aliases can understate a supplier's share.",
                        "The compact source has no order identifiers, bidder counts or procedure fields; candidate-specific live orders and award documents are needed.",
                        "Latest revised totals and fiscal-year labels are not a history of original awards. Masked payees remain in denominators but are not named candidates."],pairs=results)
def main():
    data=analyze(json.loads(SOURCE.read_text()));data["source_sha256"]=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    OUT.write_text(json.dumps(data,indent=2)+"\n");print("SUPPLIER_YEARS "+json.dumps(data))
if __name__=="__main__":main()
