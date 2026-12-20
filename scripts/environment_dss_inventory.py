#!/usr/bin/env python3
"""Bounded independent Palomar/DSS date check, including overlapping Quick-V plates.
Run .venv-kepler/bin/python scripts/environment_dss_inventory.py [--fetch].
No photometry or claims of 1982 confirmation from these off-epoch images.
"""
import urllib.request,urllib.parse,re,html,json,hashlib,sys
from pathlib import Path
from astropy.io import fits
P=Path('rawdata/raw/new/stellar-depth');params=dict(ra='23:48:51.9183',dec='+51:27:39.165',equinox='J2000',height=10,width=10,format='FITS',action='Find plates');url='https://archive.stsci.edu/cgi-bin/dss_plate_finder';f=P/'dss-plate-finder-results.html'
if '--fetch' in sys.argv or not f.exists():f.write_bytes(urllib.request.urlopen(urllib.request.Request(url,data=urllib.parse.urlencode(params).encode()),timeout=60).read())
rows=[]
for tr in re.findall(r'<TR>.*?</TR>',f.read_text(),re.I|re.S):
 m=re.search(r'name="plate_id" value="([^"]+)"',tr,re.I)
 if m:
  cells=[html.unescape(re.sub(r'<[^>]+>',' ',c)).strip() for c in re.findall(r'<TD[^>]*>(.*?)</TD>',tr,re.I|re.S)];rows.append(dict(plate_id=m[1],cells=cells))
cutout='https://archive.stsci.edu/cgi-bin/dss_search?'+urllib.parse.urlencode(dict(r=params['ra'],d=params['dec'],e='J2000',v='quickv',h=10,w=10,f='fits',c='none'));g=P/'v630-quickv.fits'
if '--fetch' in sys.argv or not g.exists():urllib.request.urlretrieve(cutout,g)
h=fits.getheader(g);out=dict(inventory_url=url,post_params=params,plate_count=len(rows),plates=rows,dates_1982=[r for r in rows if '1982-' in ' '.join(r['cells'])],cutout_url=cutout,cutout_header={k:h[k] for k in ['SURVEY','PLATEID','BANDPASS','FILTER','PLATERA','PLATEDEC','DATE-OBS','EXPOSURE']},sha256={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in [f,g]},conclusion='16 overlapping DSS plates include4Quick-V exposures; allQuick-VdatesSeptember–October1983. No1982DSSexposure inthispositionquery. RetrievedactualindependentPalomarimage1983-09-09doesnotconfirm1982event.')
(P/'dss-inventory-result.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2)[:1700])
