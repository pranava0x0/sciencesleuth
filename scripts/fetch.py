"""Fetch missing snapshots. Delete selected local raw files explicitly to refresh them."""
import urllib.request,urllib.parse,json,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1];raw=root/'data/raw';raw.mkdir(parents=True,exist_ok=True)
urls={'dracula.txt':'https://www.gutenberg.org/ebooks/345.txt.utf-8','holmes.txt':'https://www.gutenberg.org/ebooks/1661.txt.utf-8','retractions.csv':'https://gitlab.com/crossref/retraction-watch-data/-/raw/main/retraction_watch.csv','kepler.json':'https://exoplanetarchive.ipac.caltech.edu/TAP/sync?'+urllib.parse.urlencode({'query':'select kepid,kepoi_name,koi_disposition,koi_pdisposition,koi_score,koi_period,koi_prad,koi_insol,koi_model_snr from cumulative','format':'json'}),'met-search.json':'https://collectionapi.metmuseum.org/public/collection/v1.1/search?q=Amarna&departmentId=10&limit=40'}
for name,url in urls.items():
 p=raw/name
 if not p.exists():
  b=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=120).read()
  if name.endswith('.json'):json.loads(b)
  elif name.endswith('.csv'):assert b.startswith(b'Record ID,')
  else:assert b'Project Gutenberg' in b
  tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_bytes(b);tmp.replace(p)
 (raw/(name+'.url')).write_text(url)
 print(name,p.stat().st_size)
subprocess.run([sys.executable,'scripts/fetch_met.py'],cwd=root,check=True)
