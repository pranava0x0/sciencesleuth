"""Acquire authentic manuscript fragments from institutional IIIF manifests.

No composite reconstructions or scholarly transcriptions are solver inputs.
Institutional metadata is kept separately for provenance/hypothesis attribution.
Research copies only; rights metadata remains in each manifest.
"""
from pathlib import Path
import urllib.request,json,hashlib,datetime
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/raw/new/shred-archival';OUT.mkdir(parents=True,exist_ok=True)
ITEMS=['MS-TS-NS-00324-00111','MS-TS-AS-00146-00092','MS-TS-AS-00155-00259','MS-TS-00020-00137']
def fetch(url):return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read()
records=[]
for item in ITEMS:
 url='https://cudl.lib.cam.ac.uk/iiif/'+item;p=OUT/(item+'.json')
 if not p.exists():p.write_bytes(fetch(url))
 d=json.loads(p.read_bytes());records.append(dict(file=p.name,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 for canvas in d['sequences'][0]['canvases']:
  resource=canvas['images'][0]['resource'];url=resource['service']['@id']+'/full/full/0/default.jpg';label=canvas['label'];p=OUT/'fragments'/item/(label+'.jpg');p.parent.mkdir(parents=True,exist_ok=True)
  if not p.exists():p.write_bytes(fetch(url))
  records.append(dict(file=str(p.relative_to(OUT)),url=url,manifest_native_width=canvas['width'],manifest_native_height=canvas['height'],actual_download_width=Image.open(p).width,actual_download_height=Image.open(p).height,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
  print(item,label,p.stat().st_size,flush=True)
(OUT/'acquisition.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=records,purpose='Private research on authentic historical fragment joins; no publication permission inferred.'),indent=2)+'\n')
