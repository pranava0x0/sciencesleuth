"""Read source documents for the hardware lead before drawing conclusions."""
import json,re,urllib.parse
from pathlib import Path
import dc_spending_followup_fetch as fetch
import dc_school_source_check as capture
ROOT=capture.ROOT
for name in ['original','extracted','ocr']: (ROOT/name).mkdir(parents=True,exist_ok=True)
rows=fetch.orders("annies-history","UPPER(SUPPLIER) LIKE '%ANNIE%HARDWARE%'")
print('HARDWARE_ORDERS '+json.dumps(rows),flush=True)
for po in ['PO743068','PO743070','PO743072','PO742898','PO742901']:
    fetch.payments(po)
for number in ['BPA-PS-26-0029','C14711','CW110259','CW106236']:
    search=fetch.acquire('search-'+number,fetch.API+'search',{'FilterBy':[{'name':'ContractNumber','value':number}],'OrderBy':[]})
    results=[x for x in search.get('results',[]) if x.get('contractNumber')==number]
    print('HARDWARE_CONTRACT '+json.dumps(dict(number=number,rows=results)),flush=True)
    for i,row in enumerate(results):
        if row.get('currentOptionPeriod') not in ['Base Period','Option 3']:continue
        detail=fetch.acquire(number+'-detail-'+str(i),fetch.API+'details?id='+urllib.parse.quote(row['id'],safe=''))
        print('HARDWARE_DETAIL '+json.dumps(detail),flush=True)
        for j,doc in enumerate(detail.get('documents',[])[:3]):
            if not doc.get('id'):continue
            url='https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(doc['id'],safe='')
            record=capture.fetch(number+'-document-'+str(i)+'-'+str(j),url,pages=())
            fetch.records.append(record);fetch.save_manifest()
for p in list((ROOT/'extracted').glob('*.txt'))+list((ROOT/'ocr').glob('*/combined.txt')):
    text=p.read_text()
    print('HARDWARE_TEXT '+json.dumps(dict(file=str(p.relative_to(ROOT)),text=text[:90000])),flush=True)
print('HARDWARE_MANIFEST '+json.dumps(fetch.records),flush=True)
import base64
for folder in ['original','extracted','ocr']:
    for p in (ROOT/folder).rglob('*'):
        if not p.is_file() or p.suffix not in ['.pdf','.txt']:continue
        if folder=='ocr' and p.name!='combined.txt':continue
        data=base64.b64encode(p.read_bytes()).decode()
        for offset in range(0,len(data),12000):
            print('EVIDENCE_BLOB '+json.dumps(dict(path=str(p.relative_to(ROOT)),offset=offset,data=data[offset:offset+12000])),flush=True)
print('HARDWARE_ARCHIVE',ROOT)
