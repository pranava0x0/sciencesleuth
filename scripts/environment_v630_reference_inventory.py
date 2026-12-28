"""Reproduce the frozen Gaia query and pre-pixel reference feasibility inventory.

Default verifies frozen files without network or changes. --fetch downloads the
documented ESA query only if the CSV is absent. --write recreates the inventory.
Image-level selection remains in environment_v630_localization.py --references.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import urlencode
import numpy as np
import pandas as pd
from astropy.coordinates import SkyCoord
import astropy.units as u

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/stellar-depth'
QUERY="SELECT source_id,ra,dec,pmra,pmdec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,ruwe FROM gaiadr3.gaia_source WHERE phot_g_mean_mag<19.5 AND 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',357.2163264,51.4608792,0.2))"
URL='https://gea.esac.esa.int/tap-server/tap/sync?'+urlencode(dict(REQUEST='doQuery',LANG='ADQL',FORMAT='csv',QUERY=QUERY))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--fetch',action='store_true');parser.add_argument('--write',action='store_true');args=parser.parse_args()
    file=RAW/'gaia-dr3-wide-psf.csv'
    if not file.exists() and args.fetch:
        RAW.mkdir(parents=True,exist_ok=True);temporary=file.with_suffix('.csv.partial')
        subprocess.run(['curl','--location','--fail','--silent','--show-error','--max-time','90',URL,'-o',str(temporary)],check=True)
        temporary.rename(file)
    source=RAW/'gaia-dr3-wide-psf-source.json'
    sha=hashlib.sha256(file.read_bytes()).hexdigest()
    if source.exists():
        recorded=json.loads(source.read_text())
        assert recorded['query']==QUERY and recorded['url']==URL
        assert sha==recorded['sha256'],'Acquisition bytes differ from frozen catalog; preserve and review before using.'
    elif args.write:
        source.write_text(json.dumps(dict(url=URL,query=QUERY,sha256=sha),indent=2)+'\n')
    c=pd.read_csv(file,dtype={'source_id':str})
    # Catalog-only feasibility uses Gaia's catalog epoch positions. Proper-motion
    # propagation happens later, before image registration and pixel fitting.
    coordinates=SkyCoord(c.ra.to_numpy()*u.deg,c.dec.to_numpy()*u.deg)
    target=SkyCoord(357.2163264*u.deg,51.4608792*u.deg)
    eligible=c.phot_g_mean_mag.between(12.5,16)&(coordinates.separation(target).arcsec>=100)
    strict=[];dominant=[]
    for index in np.flatnonzero(eligible):
        separation=coordinates.separation(coordinates[index]).arcsec
        neighbors=(separation>0)&(separation<45)
        if not np.any(neighbors&(c.phot_g_mean_mag<18.5)):
            strict.append(c.source_id[index])
        if not np.any(neighbors&(c.phot_g_mean_mag<c.phot_g_mean_mag[index]+2)):
            dominant.append(c.source_id[index])
    result=dict(catalog_sources=len(c),strict_isolated_refs=strict,dominant_reference_ids=dominant,
                scope='Catalog-only feasibility before new pixel fitting; contrast rule defined in separate plan.')
    output=RAW/'reference-feasibility.json'
    if args.write:output.write_text(json.dumps(result,indent=2)+'\n')
    else:assert json.loads(output.read_text())==result,'Frozen reference selection does not reproduce.'
    print(json.dumps(dict(catalog_sources=len(c),initial_magnitude_distance_candidates=int(eligible.sum()),
        strict_isolated_references=len(strict),dominant_references=len(dominant),
        exact_frozen_inventory_reproduced=True,catalog_sha256=sha,
        reference_feasibility_sha256=hashlib.sha256(output.read_bytes()).hexdigest()),indent=2))

if __name__=='__main__':main()
