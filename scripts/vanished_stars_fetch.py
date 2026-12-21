#!/usr/bin/env python3
"""Download the public inputs for the vanished-stars check into a raw folder outside the repository.

    python3 scripts/vanished_stars_fetch.py            # download whatever is missing
    python3 scripts/vanished_stars.py --freeze         # then freeze compact inputs

Raw files go to $SLEUTH_RAW/vanished-stars (default
data/raw/new/vanished-stars in the repository). Re-runs keep completed files.

Sources (all open, no account):
  arXiv e-print sources of the three candidate-list papers (tables of coordinates);
  Scientific Reports supplement of the nine-transient paper (plate dates);
  Gaia DR3 through the ESA TAP service; Pan-STARRS DR2 through the MAST catalogs API;
  Digitized Sky Survey POSS-I red and blue cutouts from STScI;
  Harvard DASCH DR7 exposure list, reference-catalog and plate-cutout web API (api.starglass.cfa.harvard.edu).
Python standard library only.
"""
import base64
import csv
import io
import json
import os
import sys
import tarfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vanished_stars as vs  # noqa: E402

RAW = vs.RAW
UA = {'User-Agent': 'Mozilla/5.0 (science-sleuth reproducible check)'}
DASCH = 'https://api.starglass.cfa.harvard.edu/public/dasch/dr7/'
GAIA_TAP = 'https://gea.esac.esa.int/tap-server/tap/sync'
PS1 = 'https://catalogs.mast.stsci.edu/api/v0.1/panstarrs/dr2/mean.csv'
DSS = 'https://archive.stsci.edu/cgi-bin/dss_search'
ARXIV = {'2106.11780': 'nine', '2310.09035': 'triple', '1911.05068': 'list2020'}
SUPP = 'https://static-content.springer.com/esm/art%3A10.1038%2Fs41598-021-92162-7/MediaObjects/41598_2021_92162_MOESM1_ESM.pdf'


def get(url, data=None, headers=None, tries=4, timeout=180):
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    for k in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as exc:
            if k == tries - 1:
                raise
            print('  retry', url[:90], exc, flush=True)
            time.sleep(3 * (k + 1))


def keep(path, make):
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(make())
    return path


def papers():
    for aid, tag in ARXIV.items():
        d = RAW / 'arxiv' / aid
        if not (d / 'src.tar').exists():
            d.mkdir(parents=True, exist_ok=True)
            (d / 'src.tar').write_bytes(get('https://arxiv.org/e-print/' + aid))
        x = d / 'x'
        if not x.exists():
            x.mkdir()
            try:
                with tarfile.open(d / 'src.tar') as t:
                    t.extractall(x, filter='data') if sys.version_info >= (3, 12) else t.extractall(x)
            except tarfile.ReadError:
                import gzip
                (x / 'main.tex').write_bytes(gzip.decompress((d / 'src.tar').read_bytes()))
    keep(RAW / 'sr-supp.pdf', lambda: get(SUPP))


def gaia(cid, ra, dec):
    q = ('SELECT TOP 600 source_id,ra,dec,phot_g_mean_mag,pmra,pmdec FROM gaiadr3.gaia_source '
         "WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',%.7f,%.7f,%.6f))" % (ra, dec, vs.GAIA_RADIUS / 3600))
    body = urllib.parse.urlencode(dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', PHASE='RUN', QUERY=q)).encode()
    keep(RAW / 'gaia' / (cid + '.csv'), lambda: get(GAIA_TAP, data=body))


def ps1(cid, ra, dec):
    qs = urllib.parse.urlencode(dict(ra='%.7f' % ra, dec='%.7f' % dec, radius='%.6f' % (vs.PS1_RADIUS / 3600),
                                     columns='objID,raMean,decMean,nDetections,ng,nr,ni,gMeanPSFMag,rMeanPSFMag,iMeanPSFMag',
                                     pagesize=500), safe=',')
    keep(RAW / 'ps1' / (cid + '.csv'), lambda: get(PS1 + '?' + qs))


def dss(cid, ra, dec):
    for band in ('red', 'blue'):
        qs = urllib.parse.urlencode(dict(v='poss1_' + band, r='%.6f' % ra, d='%.6f' % dec, e='J2000', h=3, w=3,
                                         f='fits', c='none', fov='NONE', v3=''))
        path, none = RAW / 'dss' / ('%s-%s.fits' % (cid, band)), RAW / 'dss' / ('%s-%s.none' % (cid, band))
        if path.exists() or none.exists():
            continue
        body = get(DSS + '?' + qs)
        if body.startswith(b'SIMPLE'):
            path.write_bytes(body)
        else:
            none.write_bytes(body)  # the service answers with an error page when no plate covers the position


def post(url, payload):
    return get(url, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'Accept': 'application/json'})


def dasch(c):
    cid, ra, dec = c['id'], c['ra'], c['dec']
    pos = dict(ra_deg=ra, dec_deg=dec)
    keep(RAW / 'dasch' / (cid + '-exps.json'), lambda: post(DASCH + 'queryexps', pos))
    for ref in ('apass', 'atlas'):
        keep(RAW / 'dasch' / ('%s-cat-%s.json' % (cid, ref)),
             lambda: post(DASCH + 'querycat', dict(refcat=ref, radius_arcsec=vs.DASCH_CAT_RADIUS, **pos)))
    exps = vs.read_exposures(RAW / 'dasch' / (cid + '-exps.json'))
    for e in vs.pick_plates(exps, c):
        pid = vs.plate_id(e)
        keep(RAW / 'dasch' / ('%s-%s-s%d.fits.gz' % (cid, pid, e['solnum'])),
             lambda: base64.b64decode(json.loads(post(DASCH + 'cutout', dict(plate_id=pid, solution_number=e['solnum'],
                                                                           center_ra_deg=ra, center_dec_deg=dec)))))


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    papers()
    cands = vs.build_candidates(RAW, with_dates=False)
    for c in cands:
        print(c['id'], flush=True)
        gaia(c['id'], c['ra'], c['dec'])
        ps1(c['id'], c['ra'], c['dec'])
        dss(c['id'], c['ra'], c['dec'])
    # dates (2020 list: from the DSS red header) are needed to choose DASCH plates
    cands = vs.build_candidates(RAW, with_dates=True)
    for c in cands:
        print('DASCH', c['id'], c['poss_date'], flush=True)
        dasch(c)
    print('done', flush=True)


if __name__ == '__main__':
    main()
