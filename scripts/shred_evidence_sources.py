"""Preserve primary catalog/policy evidence and honest access outcomes.

No challenge solving, credential use or image access-gate circumvention. Met
and Duke images are acquired by separate source-screen scripts. This inventory
does not presume that an institution-wide policy clears every specific image.
"""
from pathlib import Path
from urllib.request import urlopen
import datetime,hashlib,json
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-evidence-next/sources';B.mkdir(parents=True,exist_ok=True)
SOURCES={
 'heidelberg-249-catalog.html':'https://www.ub.uni-heidelberg.de/papyri/view/p_kopt_249/',
 'heidelberg-319-catalog.html':'https://www.ub.uni-heidelberg.de/papyri/view/p_kopt_319/',
 'heidelberg-326-catalog.html':'https://www.ub.uni-heidelberg.de/papyri/view/p_kopt_326/',
 'heidelberg-rights.html':'https://www.ub.uni-heidelberg.de/helios/digi/nutzung/',
 'heidelberg-249-viewer.html':'https://digi.ub.uni-heidelberg.de/diglit/p_kopt_249',
 'heidelberg-319-viewer.html':'https://digi.ub.uni-heidelberg.de/diglit/p_kopt_319',
 'onb-10616-catalog.html':'https://onb.digital/result/1007D662',
 'onb-iiif-documentation.html':'https://iiif.onb.ac.at/api/',
 'columbia-apis-reproduction.html':'https://www.columbia.edu/cu/lweb/projects/digital/apis/permissions.html',
 'penn-genizah-collection.html':'https://www.library.upenn.edu/collections/notable/cairo-genizah-collections-penn',
 'yale-reuse.html':'https://library.yale.edu/policies/reuse',
 'met-epiphanius-volume2-metadata.json':'https://archive.org/metadata/monasteryofepiph02winl',
 'met-epiphanius-volume2-ocr.txt':'https://archive.org/download/monasteryofepiph02winl/monasteryofepiph02winl_djvu.txt',
 'met-epiphanius-publisher-volume1.html':'https://libmma.contentdm.oclc.org/digital/collection/p15324coll10/id/165767/'
}
rows=[]
for name,u in SOURCES.items():
 p=B/name;r=dict(url=u,file=name)
 try:
  if not p.exists():
   response=urlopen(u,timeout=25);raw=response.read();p.write_bytes(raw);r['http_status']=response.status;r['final_url']=response.url
  else:raw=p.read_bytes();r['cached']=True
  r.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
  txt=raw.decode(errors='replace');r['challenge_or_denial_detected']=any(x in txt for x in ['Access Denied: error code','Making sure you','Challenge is loading'])
 except Exception as e:r['access_error']=f'{type(e).__name__}: {e}'
 rows.append(r);print(name,r.get('bytes'),r.get('challenge_or_denial_detected'),r.get('access_error',''),flush=True)
(B/'receipt.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),reading_scope='Catalog/policy pages and selected bibliographic/OCR entries only. Downloaded complete OCR is not a claim to have read the whole book.',sources=rows),indent=2)+'\n')
