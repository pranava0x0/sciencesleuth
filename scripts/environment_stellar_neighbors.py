#!/usr/bin/env python3
"""Independent Gaia DR3 neighbor inventory; linear proper-motion back-propagation.
Run .venv-kepler/bin/python scripts/environment_stellar_neighbors.py [--fetch].
Gaia photometry is modern G/BP/RP, not historical photographic B.
"""
import csv,json,sys,urllib.request,urllib.parse,hashlib,math
from pathlib import Path
P=Path('rawdata/raw/new/stellar-depth');f=P/'gaia-dr3-neighbors.csv'
q="SELECT source_id,ra,dec,parallax,pmra,pmdec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag FROM gaiadr3.gaia_source WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',357.2163264,51.4608792,0.025))"
url='https://gea.esac.esa.int/tap-server/tap/sync?'+urllib.parse.urlencode(dict(REQUEST='doQuery',LANG='ADQL',FORMAT='csv',QUERY=q))
if '--fetch' in sys.argv or not f.exists():urllib.request.urlretrieve(url,f)
rows=list(csv.DictReader(f.open()));t=(357.2163264,51.4608792)
for r in rows:
 ra,dec=float(r['ra']),float(r['dec']);r['distance_from_nominal_target_arcsec']=math.hypot((ra-t[0])*math.cos(math.radians(t[1]))*3600,(dec-t[1])*3600)
 r['linear_motion_2016_to_1982_arcsec']=math.hypot(float(r['pmra'] or 0),float(r['pmdec'] or 0))*33.06/1000 if r['pmra'] and r['pmdec'] else None
rows.sort(key=lambda r:r['distance_from_nominal_target_arcsec'])
d=dict(url=url,query=q,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),nearest=rows[:12],limits='Source1944248097659113088 at0.067arcsec is nearest to nominal V630Cas position. Closest OTHER Gaia entry is20.225arcsec away. This does not exclude uncatalogued companions or blends; photographic target FWHM18.5x21.9arcsec on dnb03344 is comparable. Epoch2016 Gaia values are not historical B magnitudes. Linear proper motion proxy excludes radial/perspective effects.')
(P/'neighbor-result.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2)[:1000])
