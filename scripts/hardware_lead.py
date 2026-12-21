"""Preserve contract sources, distinguish empty searches from acquisition failures."""
import base64,json,re,urllib.parse
from pathlib import Path
import dc_spending_followup_fetch as fetch
import dc_school_source_check as capture
ROOT=capture.ROOT
def required_list(obj,key):
    if not isinstance(obj,dict) or not isinstance(obj.get(key),list):
        raise ValueError('Missing or invalid '+key)
    return obj[key]
def matching_contracts(obj,number):
    base=re.sub(r'-V[0-9]+$','',number)
    return [r for r in required_list(obj,'results')
            if re.fullmatch(re.escape(base)+r'(?:-V[0-9]+)?',str(r.get('contractNumber','')))]
def validate_capture(record):
    if record.get('error') or record.get('extraction_error') or not record.get('extracted'):
        raise ValueError('Unread attachment: '+str(record.get('name'))+': '+str(record.get('error') or record.get('extraction_error') or 'no extracted text'))
    return record
def main():
    for name in ['original','extracted','ocr']: (ROOT/name).mkdir(parents=True,exist_ok=True)
    rows=fetch.orders("annies-history","UPPER(SUPPLIER) LIKE '%ANNIE%HARDWARE%'")
    print('HARDWARE_ORDERS '+json.dumps(rows),flush=True)
    for po in ['PO743068','PO743070','PO743072','PO742898','PO742901']:
        if fetch.payments(po).get('error'):raise ValueError('Payment acquisition failed: '+po)
    seen=set();successful=[]
    for number in ['BPA-PS-26-0029','C14711-V2','C14711','CW110259','CW106236']:
        search=fetch.acquire('search-'+number,fetch.API+'search',{'FilterBy':[{'name':'ContractNumber','value':number}],'OrderBy':[]})
        results=matching_contracts(search,number)
        print('HARDWARE_CONTRACT '+json.dumps(dict(number=number,returned_count=len(search['results']),rows=results)),flush=True)
        for i,row in enumerate(results):
            if row.get('currentOptionPeriod') not in ['Base Period','Option 3']:continue
            detail=fetch.acquire(number+'-detail-'+str(i),fetch.API+'details?id='+urllib.parse.quote(row['id'],safe=''))
            print('HARDWARE_DETAIL '+json.dumps(detail),flush=True)
            for j,doc in enumerate(required_list(detail,'documents')):
                if not doc.get('id'):raise ValueError('Document lacks ID')
                if doc['id'] in seen:continue
                seen.add(doc['id'])
                url='https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(doc['id'],safe='')
                record=capture.fetch(number+'-document-'+str(i)+'-'+str(j),url,pages=())
                fetch.records.append(record);fetch.save_manifest()
                successful.append(validate_capture(record))
    for record in successful:
        for key in ['native_text','extracted']:
            if not record.get(key):continue
            p=ROOT/record[key]
            print('HARDWARE_TEXT '+json.dumps(dict(file=str(p.relative_to(ROOT)),text=p.read_text()[:90000])),flush=True)
    print('HARDWARE_MANIFEST '+json.dumps(fetch.records),flush=True)
    for folder in ['original','extracted','ocr']:
        for p in (ROOT/folder).rglob('*'):
            if not p.is_file() or p.suffix not in ['.pdf','.txt','.json']:continue
            if folder=='ocr' and p.name!='combined.txt':continue
            data=base64.b64encode(p.read_bytes()).decode()
            for offset in range(0,len(data),12000):
                print('EVIDENCE_BLOB '+json.dumps(dict(path=str(p.relative_to(ROOT)),offset=offset,data=data[offset:offset+12000])),flush=True)
    print('HARDWARE_ARCHIVE',ROOT)
if __name__=='__main__':main()
