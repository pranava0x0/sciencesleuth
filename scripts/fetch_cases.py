"""Download public investigation inputs; reruns retain completed snapshots."""
import csv,io,json,urllib.request,urllib.parse,time,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/raw/new';RAW.mkdir(parents=True,exist_ok=True)
HEAD={'User-Agent':'Mozilla/5.0','Accept':'application/json'}
def fetch(url,payload=None):
    head=dict(HEAD)
    if payload is not None:head['Content-Type']='application/json'
    req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers=head)
    for attempt in range(3):
        try:return urllib.request.urlopen(req,timeout=90).read()
        except Exception:
            if attempt==2:raise
            time.sleep(2*(attempt+1))
def save(name,url,payload=None):
    path=RAW/name
    if not path.exists():path.write_bytes(fetch(url,payload))
    return path

def dc():
    base='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16/query?'
    where="POTOTAL >= 7500 AND POTOTAL <= 12500"
    def query(**kw):return base+urllib.parse.urlencode(dict(f='json',where=where,**kw))
    count=json.loads(fetch(query(returnCountOnly='true')))['count'];print('DC rows',count,flush=True)
    rows=[]
    for offset in range(0,count,1000):
        p=save('dc-orders-%06d.json'%offset,query(outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC',resultOffset=offset,resultRecordCount=1000))
        d=json.loads(p.read_bytes());assert 'error' not in d,d
        rows.extend(x['attributes'] for x in d['features'])
    assert len(rows)==count,(len(rows),count)
    (RAW/'dc-orders.json').write_text(json.dumps(rows));print('DC complete',len(rows),flush=True)
    selected="REQUISTIONNUMBER = 'RK216601' OR PONUMBER IN ('PO688517-V2','PO688518-V2','PO644926','PO645984')"
    save('dc-selected-live.json',base+urllib.parse.urlencode(dict(f='json',where=selected,outFields='*',returnGeometry='false')))

def ppp():
    url='https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/public_150k_plus_240930.csv'
    p=save('ppp-150k.csv',url)
    h=hashlib.sha256(p.read_bytes()).hexdigest()
    print('PPP complete',p.stat().st_size,h,flush=True)

def stellar():
    api='https://api.starglass.cfa.harvard.edu/public/dasch/dr7/'
    coords={'ra_deg':104.881621,'dec_deg':-4.091046}
    p=save('v960-catalog.json',api+'querycat',dict(refcat='apass',radius_arcsec=300,**coords))
    rows=list(csv.DictReader(json.loads(p.read_bytes())))
    rows.sort(key=lambda r:float(r['dra_asec'])**2+float(r['ddec_asec'])**2)
    print('DASCH nearest',rows[:3],flush=True)
    for i,row in enumerate(rows[:5]):
        payload=dict(refcat='apass',ref_number=int(row['ref_number']),gsc_bin_index=int(row['gsc_bin_index']))
        p=save('v960-lc-%d.json'%i,api+'lightcurve',payload)
        print('lightcurve',i,p.stat().st_size,flush=True)
    save('v960-exposures.json',api+'queryexps',coords)
def shreds():
    base='https://raw.githubusercontent.com/RazvanRanca/UnShredder/master/code/SampleDocs/'
    for local,remote in [('unshred-original.png','p01.png'),('unshred-scanned.jpg','p01Strips0.jpg'),('unshred-scanned1.jpg','p01Strips1.jpg')]:save(local,base+remote)

def v630():
    import base64
    api='https://api.starglass.cfa.harvard.edu/public/'
    coords=dict(ra_deg=357.2163264,dec_deg=51.4608792)
    p=save('v630-catalog-wide.json',api+'dasch/dr7/querycat',dict(refcat='apass',radius_arcsec=300,**coords))
    cats=list(csv.DictReader(json.loads(p.read_bytes())))
    save('v630-lc-0.json',api+'dasch/dr7/lightcurve',dict(refcat='apass',ref_number=11012032332196,gsc_bin_index=150572214))
    ids=['110120323691','423483551512647','423483871512513','5365106181']
    controls=[next(r for r in cats if r['ref_number']==n) for n in ids]
    (RAW/'v630-controls-catalog.json').write_text(json.dumps(controls,indent=2))
    for i,r in enumerate(controls):save('v630-control-%d.json'%i,api+'dasch/dr7/lightcurve',dict(refcat='apass',ref_number=int(r['ref_number']),gsc_bin_index=int(r['gsc_bin_index'])))
    for plate in ['dnb03276','dnb03315','dnb03343','dnb03373','dnb03400']:
        p=save('v630-'+plate+'-cutout.json',api+'dasch/dr7/cutout',dict(plate_id=plate,solution_number=0,center_ra_deg=coords['ra_deg'],center_dec_deg=coords['dec_deg']))
        (RAW/('v630-'+plate+'.fits.gz')).write_bytes(base64.b64decode(json.loads(p.read_bytes())))
    for plate in ['dnb03343','dnb03373']:save('v630-'+plate+'-meta.json',api+'plates/p/'+plate)
    save('v630-dnb03343-jacket_images.jpg',api+'plates/p/dnb03343/download?portion=all&image_type=jacket')

def dc_deep():
    base='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16/query?'
    where="UPPER(SUPPLIER) LIKE '%LASER ART%' OR UPPER(SUPPLIER) LIKE '%POINTE PLANNING%'"
    count=json.loads(fetch(base+urllib.parse.urlencode(dict(f='json',where=where,returnCountOnly='true'))))['count']
    rows=[]
    for offset in range(0,count,1000):
        p=save('dc-vendors-%05d.json'%offset,base+urllib.parse.urlencode(dict(f='json',where=where,outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC',resultOffset=offset,resultRecordCount=1000)))
        rows.extend(x['attributes'] for x in json.loads(p.read_text())['features'])
    assert len(rows)==count
    (RAW/'dc-vendors-all.json').write_text(json.dumps(rows))
    p=save('dc-laser-contracts.json','https://contracts.ocp.dc.gov/api/contracts/search',{'FilterBy':[{'name':'Supplier','value':'LASER ART INC'}],'OrderBy':[]})
    row=next(r for r in json.loads(p.read_text())['results'] if r['contractNumber']=='CW107849' and r['currentOptionPeriod']=='Base Period')
    p=save('dc-laser-contract-detail.json','https://contracts.ocp.dc.gov/api/contracts/details?id='+urllib.parse.quote(row['id']))
    for i,d in enumerate(json.loads(p.read_text())['documents']):save('dc-laser-2023-%d.pdf'%i,'https://contracts.ocp.dc.gov/contracts/attachments/'+urllib.parse.quote(d['id'],safe=''))
    for po in ['PO'+str(i) for i in range(668159,668169)]+['PO688517','PO688518']:
        save('dc-payments-'+po+'.json','https://contracts.ocp.dc.gov/api/payments/search',{'FilterBy':[{'name':'PONumber','value':po}],'OrderBy':[]})
    save('dc-pointe-all-payments.json','https://contracts.ocp.dc.gov/api/payments/search',{'FilterBy':[{'name':'Supplier','value':'7 POINTE PLANNING, INC.'}],'OrderBy':[]})
    save('dc-2019-detail.pdf','https://ocp.dc.gov/sites/default/files/dc/sites/ocp/publication/attachments/Report%20of%20Contracting%20Activity%20-%20Part%20II%20PO%20Report%20-%20January%2015%202019.REV__0.pdf')

def dc_citywide():
    base='https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16/query?'
    where="UPPER(SUPPLIER) LIKE '%VISION SECURITY%' OR UPPER(SUPPLIER) LIKE '%ROZETA JONES%' OR UPPER(SUPPLIER) LIKE '%KAARI HUGHS%'"
    count=json.loads(fetch(base+urllib.parse.urlencode(dict(f='json',where=where,returnCountOnly='true'))))['count']
    rows=[]
    for offset in range(0,count,1000):
        p=save('dc-expanded-vendors-%d.json'%offset,base+urllib.parse.urlencode(dict(f='json',where=where,outFields='*',returnGeometry='false',orderByFields='OBJECT_ID ASC',resultOffset=offset,resultRecordCount=1000)))
        rows.extend(x['attributes'] for x in json.loads(p.read_text())['features'])
    assert len(rows)==count
    (RAW/'dc-expanded-vendors.json').write_text(json.dumps(rows))
    for po in ['PO603595','PO603596','PO625571','PO625572','PO625573','PO625574','PO629153','PO629154','PO629155','PO629156','PO629157','PO614749','PO656346']:
        save('dc-payments-'+po+'.json','https://contracts.ocp.dc.gov/api/payments/search',{'FilterBy':[{'name':'PONumber','value':po}],'OrderBy':[]})
    save('dc-manager-case.pdf','https://www.bega.dc.gov/sites/bega/files/publication/attachments/23-0007P%20In%20re%20K.%20Barnes%20-%20Negotiated%20Disposition.signed_Redacted.pdf')
    save('dc-2019-july.pdf','https://ocp.dc.gov/sites/default/files/dc/sites/ocp/publication/attachments/Report%20of%20Contracting%20Activity%20-%20Part%20II%20PO%20Report%20-%20July%2015%202019.REV_.pdf')
    print('Expanded vendor rows:',len(rows))

def dc_review():
    evidence=json.loads((ROOT/'docs/data/dc-review-evidence.json').read_text())
    ids={r['po'] for r in evidence['mvs_payments']}|{evidence['bobb_payments']['po']}
    ids.update(v['po'] for g in evidence['order_priorities'] for v in g['payment_records'])
    for po in sorted(ids):
        save('dc-payments-'+po+'.json','https://contracts.ocp.dc.gov/api/payments/search',{'FilterBy':[{'name':'PONumber','value':po}],'OrderBy':[]})
    print('Payment searches',len(ids))

if __name__=='__main__':globals()[sys.argv[1]]()
