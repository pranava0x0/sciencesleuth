"""Fetch exact-target PS1/ExoFOP evidence over verified HTTPS, cache and hash it."""
from pathlib import Path
import json, hashlib, subprocess, urllib.parse, datetime
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'rawdata/raw/new/kepler-imaging'; OUT.mkdir(parents=True,exist_ok=True)
manifest=[]
def get(name,url):
 p=OUT/name
 if not p.exists():
  subprocess.run(['curl','--fail','-L','--max-time','90','--silent','--show-error',url,'-o',str(p)],check=True)
 manifest.append(dict(file=name,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size))
 return p
get('exofop-target.html','https://exofop.ipac.caltech.edu/tess/target.php?id=272708009')
get('ps1-files.txt','https://ps1images.stsci.edu/cgi-bin/ps1filenames.py?ra=296.785543&dec=42.880287&filters=grizy&type=stack')
p=get('ps1-aux-files.txt','https://ps1images.stsci.edu/cgi-bin/ps1filenames.py?ra=296.785543&dec=42.880287&filters=gr&type=stack,stack.mask,stack.wt')
for line in p.read_text().splitlines()[1:]:
 a=line.split(); band,typ,filename=a[4],a[6],a[7]
 if band not in ['g','r']:continue
 url='https://ps1images.stsci.edu/cgi-bin/fitscut.cgi?'+urllib.parse.urlencode(dict(ra=296.785543,dec=42.880287,size=1024,format='fits',red=filename))
 get(f'ps1-{band}-{typ}.fits',url)
for band in ['g','r']:
 get(f'ps1-{band}-full-mask.fits',f'https://ps1images.stsci.edu/rings.v3.skycell/2213/074/rings.v3.skycell.2213.074.stk.{band}.unconv.mask.fits')
q="SELECT source_id,ra,dec,pmra,pmdec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,ruwe FROM gaiadr3.gaia_source WHERE phot_g_mean_mag<21 AND 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',296.785543,42.880287,0.055))"
get('gaia-field.csv','https://gea.esac.esa.int/tap-server/tap/sync?'+urllib.parse.urlencode(dict(REQUEST='doQuery',LANG='ADQL',FORMAT='csv',QUERY=q)))
(OUT/'acquisition.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sources=manifest,blocked=dict(url='https://wsa.roe.ac.uk/',reason='curl exit 60: certificate subject name does not match host; no TLS bypass')),indent=2)+'\n')
print([(x['file'],x['bytes']) for x in manifest])
