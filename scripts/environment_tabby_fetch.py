"""Verified-HTTPS MAST inputs for a frozen test of the published 2019 brightening."""
from pathlib import Path
import json,hashlib,urllib.parse,urllib.request,datetime,sys
R=Path(__file__).resolve().parents[1];O=R/'rawdata/raw/new/tabby-recurrence';O.mkdir(parents=True,exist_ok=True);manifest=[]
def save(name,url,payload=None):
 p=O/name
 if not p.exists():
  data=None if payload is None else urllib.parse.urlencode({'request':json.dumps(payload)}).encode()
  p.write_bytes(urllib.request.urlopen(urllib.request.Request(url,data=data,headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/x-www-form-urlencoded'}),timeout=90).read())
 manifest.append(dict(file=name,url=url,payload=payload,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size));return p
def query(name,service,params):return json.loads(save(name,'https://mast.stsci.edu/api/v0/invoke',dict(service=service,params=params,format='json',pagesize=10000,page=1)).read_text())
def run():
 obs=query('target-observations.json','Mast.Caom.Filtered',{'columns':'*','filters':[{'paramName':'target_name','values':['185336364']},{'paramName':'obs_collection','values':['TESS']}]})
 tic=query('target-tic.json','Mast.Catalogs.Filtered.Tic',{'columns':'*','filters':[{'paramName':'ID','values':['185336364']}]})
 t=tic['data'][0]
 neighbors=query('nearby-tess-observations.json','Mast.Caom.Filtered.Position',{'columns':'*','filters':[{'paramName':'obs_collection','values':['TESS']},{'paramName':'sequence_number','values':[15]}],'position':f"{t['ra']},{t['dec']},1.0"})
 print('TIC', {k:t.get(k) for k in ['ID','ra','dec','Tmag','Teff','contratio']});print('target',[(x['obsid'],x['obs_id'],x.get('sequence_number'),x['t_min'],x['t_max']) for x in obs['data']]);print('neighbor rows',len(neighbors['data']))
 for x in obs['data']:
  if x.get('sequence_number') in [14,15]:
   prod=query(f"target-products-{x['obsid']}.json",'Mast.Caom.Products',{'obsid':x['obsid']})
   for p in prod['data']:
    uri=p['dataURI']
    if uri.endswith(('_lc.fits','_tp.fits')) and 'fast' not in uri:
     save(uri.split('/')[-1],'https://mast.stsci.edu/api/v0.1/Download/file?'+urllib.parse.urlencode({'uri':uri}))
 (O/'acquisition.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=manifest),indent=2)+'\n')
if __name__=='__main__':run()
