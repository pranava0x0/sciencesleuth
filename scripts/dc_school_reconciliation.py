"""Reconcile recorded authorizations and payments without inventing receipt quantities.
Spec: validate exact contract/PO and unique vouchers; retain equal-amount candidates.
Divide payments into hypothetical bundle and tag equivalents only as an explicit
allocation assumption. Compare signed schedule quantities with deliverables; report
invoice, receiving and serial-number tests as unavailable when those records are absent.
"""
from collections import defaultdict
from decimal import Decimal
from datetime import datetime
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def money(value):
    result=Decimal(str(value).replace("$","").replace(",","").replace("(","-").replace(")",""))
    if not result.is_finite():raise ValueError("Nonfinite amount")
    return result
def analyze(source,prices):
    payment=source["payment_snapshot"]
    if payment.get("error"):raise ValueError("Payment source failed")
    rows=payment["rows"]
    if not rows:raise ValueError("No payment rows; cannot reconcile")
    seen=set();repeats=defaultdict(list);invoice=defaultdict(list)
    for r in rows:
        if r["PONumber"]!="PO726151" or r["ContractNumber"]!="GAGA-2025-C-0142":raise ValueError("Out-of-scope payment")
        key=r.get("VoucherNumber")
        if not key or key in seen:raise ValueError("Missing or repeated voucher identifier")
        seen.add(key);amount=money(r["VoucherAmount"])
        repeats[(datetime.strptime(r["PaymentDate"],"%m/%d/%Y").date().isoformat(),amount)].append(key)
        if str(r.get("InvoiceNumber") or "").strip():invoice[str(r["InvoiceNumber"]).strip()].append(key)
    paid=sum(money(r["VoucherAmount"]) for r in rows)
    bulk=prices["bulk"];tags=bulk["items"][-1]
    tag_total=money(tags["extended_usd"]);bundle=money(bulk["bundle_usd"])
    units=(paid-tag_total)/bundle
    exact=units==units.to_integral_value()
    orders=[r for r in source["school_orders"]["rows"] if r["CONTRACTNUMBER"]=="GAGA-2025-C-0142" and not str(r["STATUS"]).lower().startswith("cancel")]
    distinct={}
    for r in orders:
        if r["PONUMBER"] in distinct and distinct[r["PONUMBER"]]!=r:raise ValueError("Conflicting order rows")
        distinct[r["PONUMBER"]]=r
    if not distinct:raise ValueError("No matching purchase orders")
    order_total=sum(money(r["POTOTAL"]) for r in distinct.values())
    dunbar=prices["dunbar"]["items"]
    return dict(
        source_url=payment["source_url"],sources="data/evidence/dc-school-reconciliation/sources.json",
        retrieved_utc=source["retrieved_utc"],archive_url=source["archive_url"],
        bulk=dict(contract="GAGA-2025-C-0142",purchase_orders=list(distinct),
                  order_statuses={k:r["STATUS"] for k,r in distinct.items()},
                  contract_total_usd=bulk["total_usd"],order_total_usd=str(order_total.quantize(Decimal(".01"))),
                  voucher_total_usd=str(paid.quantize(Decimal(".01"))),voucher_count=len(rows),
                  totals_equal=paid==order_total==money(bulk["total_usd"]),
                  contract_laptops=bulk["quantity"],component_quantities={r["item"]:r["quantity"] for r in bulk["items"]},
                  hypothetical_bundle_units=str(units) if exact else None,
                  allocation_assumption="Allocate the contract's $4,500 tag amount to tags and all other voucher dollars to $924.40 laptop bundles. These are calculated equivalents, not invoice or receiving quantities.",
                  tag_quantity=tags["quantity"],tags_above_laptop_count=tags["quantity"]-bulk["quantity"],
                  tag_difference_usd=str((money(tags["unit_usd"])*(tags["quantity"]-bulk["quantity"])).quantize(Decimal(".01")))),
        payment_rows=rows,order_rows=list(distinct.values()),
        duplicate_amount_candidates=[dict(date=k[0],amount_usd=str(k[1].quantize(Decimal(".01"))),vouchers=v) for k,v in sorted(repeats.items()) if len(v)>1],
        invoice_check=dict(missing_invoice_numbers=sum(not str(r.get("InvoiceNumber") or "").strip() for r in rows),
                           status="unavailable" if not invoice else "partial",
                           repeated_identifiers={k:v for k,v in invoice.items() if len(v)>1}),
        actual_quantity_check=dict(invoice_quantities=None,received_quantities=None,asset_serials=None,warranty_activations=None,
                                   status="not established",reason="No itemized invoices, receiving reports, serial lists or warranty activation records were obtained."),
        dunbar=dict(task_order="GAGA-2025-T-0233",parent_contract="CW105702",
                    schedule_quantities=[r["quantity"] for r in dunbar],deliverable_quantities=source["dunbar_deliverables"],
                    quantities_equal=[r["quantity"] for r in dunbar]==source["dunbar_deliverables"],
                    computers=dunbar[0]["quantity"]+dunbar[1]["quantity"]+dunbar[5]["quantity"],
                    installation_units=dunbar[2]["quantity"],windows_devices=dunbar[0]["quantity"]+dunbar[1]["quantity"],
                    macbooks=dunbar[5]["quantity"],monitors=dunbar[3]["quantity"],carts=dunbar[4]["quantity"],
                    relationship="Separate task order under CW105702; do not subtract its devices from the GAGA-2025-C-0142 bulk contract."),
        parent_contract=source["parent_contract"],
        checks=[
            dict(test="Contract / order / voucher dollars",result="match" if paid==order_total==money(bulk["total_usd"]) else "difference",source="bulk"),
            dict(test="Duplicate voucher identifiers",result="none in captured rows",source="payment_snapshot"),
            dict(test="Same date and amount, different vouchers",result="review underlying invoices",source="duplicate_amount_candidates"),
            dict(test="Repeated invoice or billed item",result="unavailable",source="invoice_check"),
            dict(test="Items received, serial numbers and warranty activation",result="unavailable",source="actual_quantity_check"),
            dict(test="Dunbar schedule / deliverables quantities",result="match" if [r["quantity"] for r in dunbar]==source["dunbar_deliverables"] else "difference",source="dunbar"),
            dict(test="Split-purchase inference from voucher count",result="not supported: payment installments are not separate purchase orders",source="bulk"),
            dict(test="Bid coordination and employee/vendor relationships",result="unavailable: no bid-level or relationship records",source="actual_quantity_check")
        ])
def main():
    source=json.loads((ROOT/"data/evidence/dc-school-reconciliation/sources.json").read_text())
    prices=json.loads((ROOT/"docs/data/dc-school-price-audit.json").read_text())
    result=analyze(source,prices)
    (ROOT/"docs/data/dc-school-reconciliation.json").write_text(json.dumps(result,indent=2)+"\n")
    print("SCHOOL_RECONCILIATION "+json.dumps(result))
if __name__=="__main__":main()
