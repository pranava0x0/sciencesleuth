"""Render quantity reconciliation and repeated-supplier follow-up with nearby source links."""
import html,json,re
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
e=html.escape
def read(name):return json.loads((ROOT/"docs/data"/name).read_text())
def a(url,label):return '<a href="'+e(url,quote=True)+'">'+e(label)+'</a>'
def money(value):return "$"+format(Decimal(str(value)),",.2f")
def table(headers,rows,url,label):
    return '<div class="connection"><table><caption>'+a(url,label)+'</caption><thead><tr>'+''.join('<th>'+e(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(str(x))+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def school_block():
    d=read("dc-school-reconciliation.json");p=read("dc-school-price-audit.json");b=d["bulk"];q=d["dunbar"]
    worksheet="data/dc-school-reconciliation.json";bulk=p["bulk"]["source_url"];dunbar=p["dunbar"]["source_url"]
    out='<section id="quantity-reconciliation"><h3>Do the quantities match?</h3>'
    out+='<p>The captured records show one bulk purchase order, '+e(b["purchase_orders"][0])+', and '+str(b["voucher_count"])+' payment vouchers. Contract, order and voucher totals all equal '+money(b["contract_total_usd"])+'. These are payments against one order, not separate itemized orders. '+a(worksheet,"Order and voucher worksheet")+'.</p>'
    out+='<p>The contract specifies '+format(b["contract_laptops"],",")+' laptops and the same number of warranty, repair-coverage and deployment units. It also specifies '+format(b["tag_quantity"],",")+' tags to be affixed to devices, '+format(b["tags_above_laptop_count"],",")+' more than the laptop count. The allocation of those extra tags needs explaining. '+a(bulk+"#page=3","Price schedule, page 3")+'; '+a(bulk+"#page=10","Tag deliverable, page 10")+'.</p>'
    rows=[]
    for r in sorted(d["payment_rows"],key=lambda r:r["VoucherNumber"]):
        amount=Decimal(r["VoucherAmount"].replace("$","").replace(",",""))
        equivalent=amount/Decimal("924.40")
        units=str(int(equivalent)) if equivalent==equivalent.to_integral_value() else "Tag allocation assumed"
        rows.append([r["VoucherNumber"],r["PaymentDate"],money(amount),units])
    out+='<details><summary>Payment amounts and calculated laptop equivalents</summary><p>If the '+money(p["bulk"]["items"][-1]["extended_usd"])+' payment is allocated to tags, the other payments equal '+(format(int(b["hypothetical_bundle_units"]),",") if b["hypothetical_bundle_units"] is not None else 'a non-integer number of')+' bundles at '+money(p["bulk"]["bundle_usd"])+'. That reproduces the authorized laptop count. It does not measure invoiced or delivered units. '+a(worksheet,"Calculation and original payment rows")+'.</p>'
    out+=table(["Voucher","Payment date","Amount","Calculated bundle equivalents"],rows,worksheet,"Payment rows and calculation assumption")
    out+='</details><p>Two vouchers, VOO94780 and VOO94783, each record $1,848.80 on 22 September 2025. All eleven invoice-number fields are blank. Different deliveries could explain the pair; matching invoices and receiving reports are needed to rule out a repeated charge. The order is still marked “Receiving” in the captured portal row, which may be an outdated status. '+a(worksheet,"Voucher pair, missing invoice fields and order status")+'.</p>'
    out+='<h4>Dunbar: two tables agree, but delivery is unverified</h4><p>The deliverables table and price schedule list the same quantities for each line. They authorize '+str(q["computers"])+' computers, '+str(q["monitors"])+' monitors and '+str(q["carts"])+' charging cart. The '+str(q["installation_units"])+' installation units equal the Lenovo and Dell count; the '+str(q["macbooks"])+' MacBooks have no separately stated installation quantity. '+a(dunbar+"#page=11","Both tables, page 11")+'.</p>'
    out+=table(["Line","Price-schedule quantity","Deliverable quantity"],[[r["item"],r["quantity"],q["deliverable_quantities"][i]] for i,r in enumerate(p["dunbar"]["items"])],dunbar+"#page=11","Dunbar order, page 11")
    out+='<p>Dunbar’s order identifies CW105702 as its parent supply agreement. The bulk laptops use GAGA-2025-C-0142, so Dunbar’s devices cannot be subtracted from the bulk quantity without a document linking the purchases. '+a(dunbar+"#page=1","Dunbar order, page 1")+'; '+a(bulk+"#page=1","Bulk contract, page 1")+'.</p>'
    parent=d["parent_contract"]
    out+='<details><summary>The parent agreement is not a fixed device order</summary><p>The published agreement allows individual task and delivery orders and states a $10 million annual ceiling. Its portal entries for the base and first option periods instead list $950,000. This disagreement needs clarification before using those entries as spending limits; neither figure tells us how many computers were received. '+a(parent["source_url"]+"#page=3","Agreement, pages 2–3")+'; '+a(parent["portal_source_url"],"Portal base-period entry")+'.</p></details>'
    out+='<p>No itemized invoices, signed receiving reports, asset serial lists or warranty-activation records were obtained for these purchases. The missing checks remain open even though the totals match. '+a(worksheet,"Records available and unavailable")+'; '+a("DC-RECORDS-REQUEST.md","Records-request draft")+'.</p></section>'
    return out
def methods_block():
    run=read("dc-spending-playbook-run.json");years=read("dc-supplier-years.json");roles=read("dc-repeated-role-orders.json")
    worksheet="data/dc-supplier-years.json";rolefile="data/dc-repeated-role-orders.json"
    out='<section id="spending-followup"><h3>Repeated orders worth checking</h3>'
    out+='<p>All '+str(len(run["checks"]))+' automated checks were rerun on their saved inputs. The separate yearly comparison covers '+format(years["coverage"]["input_orders"],",")+' order records from fiscal years 2022–2026. These are represented years, not a certified complete expenditure ledger. '+a("data/dc-spending-playbook-run.json","Run results and coverage")+'; '+a(worksheet,"Yearly order counts")+'.</p>'
    out+='<p>The school follow-up tests a different question: whether authorized items, invoices and deliveries agree. The payment dollars match the bulk contract, but invoice identifiers and receiving records are missing. '+a("dc-school-laptops.html#quantity-reconciliation","School quantity reconciliation")+'.</p>'
    out+='<h4>Staffing orders with the same role and amount</h4><p>'+str(len(roles["groups"]))+' groups of OST orders share a fiscal year, contract, role label and amount, with separate Capital and Local funding labels. For role T016, two orders in fiscal 2025 are $381,888 each; another pair appears in fiscal 2026 at the same amount. '+a(rolefile,"Order identifiers, titles and calculation")+'.</p>'
    out+=table(["Fiscal year","Role label","Distinct orders","Each order","Combined authorization"],[[g["fiscal_year"],g["role"],len(g["orders"]),money(g["each_amount"]),money(Decimal(g["each_amount"])*len(g["orders"]))] for g in roles["groups"]],rolefile,"Underlying orders and source query")
    out+='<p>These labels do not identify individual workers. Different staff, service dates or funding allocations can explain separate orders. The agency’s contract inventory describes the staffing arrangement as competitive and lists Local and Capital funding; the Council also records approval of a $40 million option. The next check needs staffing assignments, hours, invoices and funding allocations, not another count of equal amounts. '+a("https://dccouncil.gov/wp-content/uploads/2024/04/AT0_FY25_Attachment-I-Contracts-Grants-Final-4.5.24.pdf","Agency contract inventory")+'; '+a("https://dccouncil.gov/week-6-16-6-20-2025/","Council record, CA26-272")+'.</p>'
    out+='<details><summary>Suppliers with a large share in more than one year</summary><p>The screen selects a supplier with at least 25% of an agency’s recorded order value, at least $1 million and at least three orders in two or more fiscal years. It finds '+str(years["coverage"]["named_pairs_meeting_screen"])+' agency–supplier pairs. Standing service arrangements can explain the pattern; the award process remains unresolved. '+a(worksheet,"Rules, denominators and results")+'.</p>'
    names={"DOC":"Corrections","HBX":"Health Benefit Exchange","OCFO":"Chief Financial Officer","OUC":"Unified Communications","CFSA":"Child and Family Services","OLG":"Lottery","DDOT":"Transportation","DHS":"Human Services","DMPED":"Planning and Economic Development","DFHV":"For-Hire Vehicles","DACL":"Aging and Community Living","BOE":"Board of Elections"}
    out+=table(["Agency","Supplier","Years meeting screen","Share in those years"],[[names.get(r["agency"],r["agency"])+" ("+r["agency"]+")",r["supplier"],", ".join(y["fiscal_year"] for y in r["years"] if y["meets_screen"]),"; ".join(y["fiscal_year"]+": "+y["share_percent"]+"%" for y in r["years"] if y["meets_screen"])] for r in years["pairs"]],worksheet,"Annual supplier and agency totals")
    out+='<p>For IdeaCrew, the Council records a $13.5 million option for ongoing system support, development and staffing. That is relevant context for repeated Health Benefit Exchange orders. Bid evaluations, task-order allocations and amendments are still needed to assess how the work was awarded. '+a("https://dccouncil.gov/week-8-18-8-22-2025/","Council record, CA26-357")+'.</p></details>'
    out+='<details><summary>What the wider run can and cannot establish</summary>'
    out+=table(["Check","Result"],[[x["name"].replace("_"," "),x["summary"]] for x in run["checks"]],"data/dc-spending-playbook-run.json","Full run summaries; archived files retain inputs and parameters")
    out+='<p>The rerun uses saved evidence, while the school and selected-supplier follow-ups use new public queries. Invoice duplicates, delivered quantities, employee relationships and bid coordination cannot be cleared from those records. '+a(run["archive_url"],"Run archive")+'; '+a("data/dc-school-reconciliation.json","Unavailable school checks")+'.</p></details></section>'
    return out
def insert(page,start,end,block,before):
    content=start+block+end
    if start in page:
        return re.sub(re.escape(start)+r".*?"+re.escape(end),lambda m:content,page,flags=re.S)
    if before not in page:raise ValueError("Missing insertion marker")
    return page.replace(before,content+before,1)
def augment_methods(page):
    return insert(page,"<!-- spending-followup:start -->","<!-- spending-followup:end -->",methods_block(),'<h3 id="detection">')
def main():
    school=ROOT/"docs/dc-school-laptops.html";text=school.read_text()
    text=insert(text,"<!-- school-quantity:start -->","<!-- school-quantity:end -->",school_block(),'<section id="itemized-prices">')
    # Use authorization language where delivery has not been verified.
    text=text.replace("DC Public Schools bought 14,576 Lenovo laptops","DC Public Schools contracted for 14,576 Lenovo laptops")
    text=text.replace("That check passed: the Council deemed","The Council deemed")
    # Keep older numerical paragraphs linked as the new section is inserted.
    def cite_paragraph(match):
        paragraph=match.group(0)
        if re.search(r"\d",re.sub(r"<[^>]+>","",paragraph)) and "<a " not in paragraph:
            url="data/dc-school-laptops-followup.json"
            label="Contract and payment records"
            if "$362," in paragraph or "tags than laptops" in paragraph:
                url=read("dc-school-price-audit.json")["bulk"]["source_url"]+"#page=3";label="Contract price schedule"
            return paragraph[:-4]+" "+a(url,label)+".</p>"
        return paragraph
    text=re.sub(r"<p(?: [^>]*)?>.*?</p>",cite_paragraph,text,flags=re.S)
    def cite_table(match):
        value=match.group(0)
        if "<caption>" in value:return value
        key="bulk" if "14,576" in value else "dunbar"
        url=read("dc-school-price-audit.json")[key]["source_url"]
        return value.replace("<table>","<table><caption>"+a(url,"Contract price schedule")+"</caption>",1)
    text=re.sub(r"<table>.*?</table>",cite_table,text,flags=re.S)
    school.write_text(text)
    methods=ROOT/"docs/dc-fraud-methods.html";methods.write_text(augment_methods(methods.read_text()))
    for path in [ROOT/"docs/data/dc-school-reconciliation.json",school,methods]:
        text=path.read_text()
        for offset in range(0,len(text),10000):
            print("GENERATED_CHUNK "+json.dumps(dict(path=str(path.relative_to(ROOT)),offset=offset,text=text[offset:offset+10000])))
if __name__=="__main__":main()
