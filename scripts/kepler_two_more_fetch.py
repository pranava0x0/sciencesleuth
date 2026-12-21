"""Download the public inputs for the K02770.01 / K03508.01 check.

Standard library only. Raw files go outside the repository (SLEUTH_RAW, default
the sibling checkout's data/raw) under new/kepler-two-more/. A manifest with URL,
size and SHA-256 for every file is written to data/evidence/kepler-two-more/.
Run: python3 scripts/kepler_two_more_fetch.py
"""
import concurrent.futures
import datetime
import hashlib
import json
import os
import shutil
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'data/evidence/kepler-two-more'
UA = {'User-Agent': 'Mozilla/5.0 ScienceSleuth reproducible research'}
TARGETS = {'K02770.01': 10917043, 'K03508.01': 6697817}
# Kepler point-response files are per module.output; these cover every quarter of both stars.
PRF_MODULES = ['07.3', '09.3', '17.3', '19.3', '08.3', '12.3', '14.3', '18.3']
TAP_ARCHIVE = 'https://exoplanetarchive.ipac.caltech.edu/TAP/sync'
TAP_GAIA = 'https://gea.esac.esa.int/tap-server/tap/sync'
MAST = 'https://archive.stsci.edu/pub/kepler'
CONE_DEG = 40 / 3600  # about ten Kepler pixels


def raw_dir():
    env = os.environ.get('SLEUTH_RAW')
    candidates = [Path(env)] if env else [ROOT / 'data/raw', ROOT.parent / 'sciencesleuthing/data/raw']
    base = next((c for c in candidates if c.exists()), candidates[0])
    path = base / 'new/kepler-two-more'
    path.mkdir(parents=True, exist_ok=True)
    return path


def get(url, timeout=120):
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except Exception:
            if attempt == 2:
                raise
    return b''


def download(dest, name, url, records):
    path = dest / name
    if not path.exists():
        path.write_bytes(get(url))
    body = path.read_bytes()
    records.append(dict(file=name, url=url, bytes=len(body), sha256=hashlib.sha256(body).hexdigest()))
    return path


def listing(kind, kepid):
    url = f'{MAST}/{kind}/{kepid // 100000:04d}/{kepid:09d}/'
    html = get(url).decode()
    suffix = '_llc.fits' if kind == 'lightcurves' else '_lpd-targ.fits.gz'
    names = sorted({part.split('"')[0] for part in html.split('href="')[1:]
                    if part.startswith('kplr') and part.split('"')[0].endswith(suffix)})
    return url, names


def main():
    dest = raw_dir()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    records = []
    names = ','.join(f"'{n}'" for n in TARGETS)
    url = TAP_ARCHIVE + '?' + urllib.parse.urlencode(dict(
        query=f'select * from cumulative where kepoi_name in ({names})', format='csv'))
    download(dest, 'koi-cumulative.csv', url, records)
    import csv
    koi = {r['kepoi_name']: r for r in csv.DictReader((dest / 'koi-cumulative.csv').open())}
    jobs = []
    for name, kepid in TARGETS.items():
        row = koi[name]
        query = ('select source_id,ra,dec,phot_g_mean_mag,pmra,pmdec,parallax,ruwe from gaiadr3.gaia_source '
                 f"where 1=contains(point('ICRS',ra,dec),circle('ICRS',{row['ra']},{row['dec']},{CONE_DEG:.6f})) "
                 'order by phot_g_mean_mag')
        url = TAP_GAIA + '?' + urllib.parse.urlencode(dict(
            REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=query))
        download(dest, f'gaia-dr3-{name}.csv', url, records)
        dv = row['koi_datalink_dvs']
        download(dest, f'{name}-dvs.pdf', 'https://exoplanetarchive.ipac.caltech.edu/data/KeplerData/' + dv, records)
        for kind in ['lightcurves', 'target_pixel_files']:
            base, files = listing(kind, kepid)
            jobs += [(dest, f, base + f, records) for f in files]
    for module in PRF_MODULES:
        f = f'kplr{module}_2011265_prf.fits'
        jobs.append((dest, f, f'{MAST}/fpc/prf/{f}', records))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda j: download(*j), jobs))
    # The PDF has no text extractor here; reuse the text extracted earlier for the same two reports.
    for name in TARGETS:
        for earlier in [ROOT / f'data/raw/{name}-pdf.txt', ROOT.parent / f'sciencesleuthing/data/raw/{name}-pdf.txt']:
            if earlier.exists() and not (dest / f'{name}-dvs.txt').exists():
                shutil.copy(earlier, dest / f'{name}-dvs.txt')
        text = dest / f'{name}-dvs.txt'
        if text.exists():
            body = text.read_bytes()
            records.append(dict(file=text.name, url='text extracted from the report above', bytes=len(body),
                                sha256=hashlib.sha256(body).hexdigest()))
    records.sort(key=lambda r: r['file'])
    (EVIDENCE / 'manifest.json').write_text(json.dumps(dict(
        downloaded_utc=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'),
        raw_dir='data/raw/new/kepler-two-more', files=records), indent=1) + '\n')
    print(f'{len(records)} files; {sum(r["bytes"] for r in records):,} bytes in {dest}')


if __name__ == '__main__':
    main()
