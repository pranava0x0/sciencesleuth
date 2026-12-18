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
if __name__=='__main__':globals()[sys.argv[1]]()
