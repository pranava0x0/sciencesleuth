"""Acquire targeted records. Save PDFs before extraction; omit payment account fields."""
import contextlib, hashlib, io, json, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from decimal import Decimal
import dc_school_source_check as capture

ROOT=capture.ROOT
LAYER="https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16"
API="https://contracts.ocp.dc.gov/api/contracts/"
PAY="https://vendorportal.dc.gov/api/payment/searchPublicPayments"
FIELDS="OBJECT_ID,PONUMBER,STATUS,CONTRACTNUMBER,SUPPLIER,POTOTAL,FISCALYEAR,AGENCY_ACRONYM,ORDEREDDATE,POTITLE,REQUISTIONNUMBER"
SAFE_PAYMENT=("AgencyName","PONumber","InvoiceNumber","InvoiceDate","VoucherAmount","PaymentDate","VoucherNumber","ContractNumber")
records=[]
def save_manifest():
    (ROOT/"manifest.json").write_text(json.dumps(records,indent=2)+"\n")
def acquire(name,url,payload=None,pages=()):
    with contextlib.redirect_stdout(io.StringIO()):
        record=capture.fetch(name,url,payload,pages)
    records.append(record);save_manifest()
    print("CAPTURE "+json.dumps({k:record[k] for k in ("name","source_url","status","error","original_sha256","extraction_status") if k in record}))
    if record.get("error"):raise ValueError(name+": "+record["error"])
    path=ROOT/record["original"]
    if path.suffix==".json":
        obj=json.loads(path.read_text())
        if isinstance(obj,dict) and obj.get("error"):raise ValueError(name+": API error envelope")
        return obj
    if record.get("extracted"):
        chunks=(ROOT/record["extracted"]).read_text().split("\f")
        for n in pages:
            if n<=len(chunks):print("FOLLOWUP_PAGE "+json.dumps(dict(name=name,page=n,text=chunks[n-1][:9000])))
    return record
def orders(name,where):
    out,last=[],0
    for page in range(30):
        url=LAYER+"/query?"+urllib.parse.urlencode(dict(where="("+where+") AND OBJECT_ID > "+str(last),outFields=FIELDS,orderByFields="OBJECT_ID",resultRecordCount=2000,f="json"))
        data=acquire(name+"-"+str(page),url)
        if not isinstance(data.get("features"),list):raise ValueError("Missing features: "+name)
        rows=[f["attributes"] for f in data["features"]]
        if not rows:
            if data.get("exceededTransferLimit"):raise ValueError("Empty continuing page")
            return out
        next_id=max(r["OBJECT_ID"] for r in rows)
        if next_id<=last:raise ValueError("Pagination did not advance")
        # OBJECT_ID repeats, so an id cut by the page end is read again in full.
        if data.get("exceededTransferLimit") and min(r["OBJECT_ID"] for r in rows)<next_id:
            rows=[r for r in rows if r["OBJECT_ID"]<next_id];next_id=max(r["OBJECT_ID"] for r in rows)
        last=next_id;out.extend(rows)
        if not data.get("exceededTransferLimit"):return out
    raise ValueError("Pagination cap reached: "+name)
def payments(po):
    body=urllib.parse.urlencode(dict(PONumber=po,chequeNumber="",voucherNumber="",supplierName="")).encode()
    try:
        req=urllib.request.Request(PAY,data=body,headers={"User-Agent":"Mozilla/5.0","Content-Type":"application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req,timeout=45) as response:raw=response.read(6000001)
        if len(raw)>6000000:raise ValueError("Payment response exceeds size bound")
        data=json.loads(raw)
        if not isinstance(data,list):raise ValueError("Expected payment list")
        scoped=[r for r in data if str(r.get("PONumber","")).strip().upper()==po]
        if len(scoped)!=len(data):raise ValueError("Payment endpoint returned out-of-scope rows")
        result=dict(source_url=PAY,request={"PONumber":po},retrieved_utc=datetime.now(timezone.utc).isoformat(),
                    source_sha256=hashlib.sha256(raw).hexdigest(),rows=[{k:r.get(k) for k in SAFE_PAYMENT} for r in scoped],
                    preservation="Account and payment-instrument fields omitted before saving; hash identifies original response.")
    except Exception as exc:result=dict(source_url=PAY,request={"PONumber":po},error=str(exc))
    suffix="-payments-error.json" if result.get("error") else "-payments-redacted.json"
    (ROOT/"original"/(po+suffix)).write_text(json.dumps(result,indent=2)+"\n")
    print("PAYMENT_ROWS "+json.dumps(result));return result
def contract(number):
    data=acquire("contract-search-"+number,API+"search",{"FilterBy":[{"name":"ContractNumber","value":number}],"OrderBy":[]})
    if not isinstance(data.get("results"),list):raise ValueError("Missing contract results")
    rows=[r for r in data["results"] if r.get("contractNumber")==number]
    print("CONTRACT_SEARCH "+json.dumps({"number":number,"rows":rows}))
    if number!="CW105702":return rows
    for i,row in enumerate(rows):
        detail=acquire("master-details-"+str(i),API+"details?id="+urllib.parse.quote(row["id"],safe=""))
        print("CONTRACT_DETAIL "+json.dumps(detail)[:18000])
        if row.get("currentOptionPeriod") not in ("Option 2","Base Period"):continue
        urls=set()
        def walk(value):
            if isinstance(value,dict):
                for v in value.values():
                    if isinstance(v,str) and "attachments/" in v:urls.add(urllib.parse.urljoin("https://contracts.ocp.dc.gov/",v))
                    else:walk(v)
            elif isinstance(value,list):
                for v in value:walk(v)
        walk(detail)
        for document in detail.get("documents",[]):
            if document.get("id"):
                urls.add("https://contracts.ocp.dc.gov/contracts/attachments/"+urllib.parse.quote(document["id"],safe=""))
        for j,url in enumerate(sorted(urls)[:3]):acquire("master-"+str(i)+"-"+str(j),url,pages=(1,2,3))
    return rows
def funding_pairs(rows):
    # Select the latest version first; old revisions cannot create extra orders.
    versions={}
    for r in rows:
        match=re.fullmatch(r"(.+?)(?:-V(\d+))?",r["PONUMBER"])
        root,version=match[1],int(match[2] or 1)
        versions[root]=max(version,versions.get(root,0))
    unique={}
    for r in rows:
        match=re.fullmatch(r"(.+?)(?:-V(\d+))?",r["PONUMBER"])
        root,version=match[1],int(match[2] or 1)
        if version!=versions[root] or r.get("AGENCY_ACRONYM")!="OCFO":continue
        if root in unique and any(unique[root].get(k)!=r.get(k) for k in ("POTOTAL","POTITLE","CONTRACTNUMBER","FISCALYEAR","STATUS")):
            raise ValueError("Conflicting current order rows: "+root)
        unique[root]=r
    groups={}
    for r in unique.values():
        if (r.get("STATUS") or "").lower().startswith("cancel"):continue
        title=r.get("POTITLE") or ""
        role=re.search(r"\b([ATQ]\d{3})\b",title)
        labels={name for name in ("Capital","Local") if re.search(r"\b"+name+r"\b",title,re.I)}
        if not role or len(labels)!=1:continue
        amount=Decimal(str(r["POTOTAL"])).quantize(Decimal(".01"))
        if amount<=0:continue
        key=(r["FISCALYEAR"],r["CONTRACTNUMBER"],role[1],str(amount))
        groups.setdefault(key,[]).append((next(iter(labels)),r))
    result=[]
    for key,members in sorted(groups.items()):
        if len(members)<2 or {label for label,r in members}!={"Capital","Local"}:continue
        result.append(dict(fiscal_year=key[0],contract=key[1],role=key[2],each_amount=key[3],orders=[r for label,r in members]))
    return result

def main():
    (ROOT/"original").mkdir(parents=True,exist_ok=True);(ROOT/"extracted").mkdir(exist_ok=True)
    result=dict(retrieved_utc=datetime.now(timezone.utc).isoformat(),school_orders=[],supplier_orders={},payments={})
    result["school_orders"]=orders("school-orders","PONUMBER LIKE 'PO726151%' OR CONTRACTNUMBER IN ('GAGA-2025-C-0142','GAGA-2025-T-0233','CW105702')")
    result["payments"]["PO726151"]=payments("PO726151")
    for label,where in [("ideacrew","UPPER(SUPPLIER) LIKE '%IDEACREW%'"),("ost","UPPER(SUPPLIER) IN ('OST, INC.','OST INC','OST, INC')"),("taoti","UPPER(SUPPLIER) LIKE '%TAOTI%'")]:
        result["supplier_orders"][label]=orders(label,where+" AND FISCALYEAR IN ('2022','2023','2024','2025','2026')")
    for number in ["CW105702","CW80966"]:contract(number)
    acquire("bulk-quantities","https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-C-0142%20MVS.pdf",pages=(3,9,10))
    acquire("dunbar-scope","https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-T-0233_Task%20Order_Dunbar%20HS_MVS_Fully%20Executed.pdf",pages=(1,10,11))
    (ROOT/"followup.json").write_text(json.dumps(result,indent=2)+"\n")
    print("FOLLOWUP_SUMMARY "+json.dumps(dict(school_rows=len(result["school_orders"]),suppliers={k:len(v) for k,v in result["supplier_orders"].items()},root=str(ROOT))))
    for name,rows in result["supplier_orders"].items():
        print("SUPPLIER_SAMPLE "+json.dumps(dict(name=name,rows=sorted(rows,key=lambda r:float(r.get("POTOTAL") or 0),reverse=True)[:12])))
    pairs=funding_pairs(result["supplier_orders"]["ost"])
    result["same_role_funding_pairs"]=pairs
    (ROOT/"followup.json").write_text(json.dumps(result,indent=2)+"\n")
    print("ROLE_PAIRS "+json.dumps(pairs))
    print("SCHOOL_ROWS "+json.dumps(result["school_orders"])[:26000]);save_manifest()
    if any(x.get("error") for x in result["payments"].values()):
        raise SystemExit("Required payment capture failed; diagnostics retained")
if __name__=="__main__":main()
