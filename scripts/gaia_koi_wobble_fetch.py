"""Download the inputs for the Gaia DR4 check of long-period Kepler giant-planet candidates.

Standard library only. Needs network access to the NASA Exoplanet Archive and the Gaia archive.

    python3 scripts/gaia_koi_wobble_fetch.py            # resumes; raw files go to rawdata/gaia-koi-wobble/
    python3 scripts/gaia_koi_wobble_fetch.py --reduce   # only rebuild the frozen input from raw files

Raw per-star files (about 200 KB each) stay local. The reduced input, one averaged position per
Gaia transit, is written to data/evidence/gaia-koi-wobble/normal_points.json and is what
scripts/gaia_koi_wobble.py reads.
"""
import argparse
import csv
import datetime
import io
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'rawdata/gaia-koi-wobble'
EVID = ROOT / 'data/evidence/gaia-koi-wobble'
EXO_TAP = 'https://exoplanetarchive.ipac.caltech.edu/TAP/sync'
GAIA_TAP = 'https://gea.esac.esa.int/tap-server/tap/sync'
GAIA_DATA = 'https://gea.esac.esa.int/data-server/data'
UA = {'User-Agent': 'sciencesleuth-reproduction/1.0'}

P_MIN, P_MAX, RADIUS_MIN = 150.0, 2000.0, 5.0     # days, days, Earth radii
MATCH_RADIUS = 2.0                                # arcseconds
KOI_QUERY = ("select kepid,kepoi_name,kepler_name,koi_disposition,koi_period,koi_time0bk,koi_prad,koi_depth,"
             "koi_duration,koi_impact,koi_num_transits,koi_model_snr,koi_smass,koi_srad,koi_steff,koi_kepmag,ra,dec "
             f"from cumulative where koi_disposition in ('CANDIDATE','CONFIRMED') and koi_period between {P_MIN} and {P_MAX} "
             f"and koi_prad >= {RADIUS_MIN} order by kepoi_name")
# Named extra targets. Boyajian's star tests the fit against a published limit; the two KOIs
# are published stellar companions that must be recovered whatever their catalogue radius.
EXTRA_KOIS = ('K02677.01', 'K05833.01', 'K05850.01')
BOYAJIAN = dict(source_id='2081900940499099136', name="Boyajian's star (KIC 8462852)", ra=301.56432, dec=44.45684)


def get(url, data=None, tries=8, timeout=300):
    """GET or POST with patient retries: the Gaia archive often answers 503 while it is busy."""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as err:
            wait = min(240, 10 * 2 ** k)
            print(f'  retry {k + 1}/{tries} in {wait}s: {err}', file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f'failed after {tries} tries: {url[:120]}')


def gaia_tap(query):
    return get(GAIA_TAP, dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=query)).decode()


def rows_of(text):
    return list(csv.DictReader(io.StringIO(text)))


def fetch_kois():
    path = RAW / 'koi.csv'
    if not path.exists():
        base = get(EXO_TAP + '?' + urllib.parse.urlencode(dict(query=KOI_QUERY, format='csv'))).decode()
        names = ','.join(f"'{n}'" for n in EXTRA_KOIS)
        extra_q = KOI_QUERY.split(' where ')[0] + f' where kepoi_name in ({names})'
        extra = get(EXO_TAP + '?' + urllib.parse.urlencode(dict(query=extra_q, format='csv'))).decode()
        seen, out = set(), []
        for r in rows_of(base) + rows_of(extra):
            if r['kepoi_name'] not in seen:
                seen.add(r['kepoi_name'])
                out.append(r)
        with path.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
    return rows_of(path.read_text())


GAIA_COLS = ('source_id,ra,dec,parallax,parallax_error,pmra,pmdec,phot_g_mean_mag,bp_rp,ruwe,astrometric_excess_noise,'
             'astrometric_matched_transits,ipd_frac_multi_peak,blended,astrometric_params')


def fetch_matches(kois):
    """Brightest Gaia DR4 source within MATCH_RADIUS of each Kepler host position."""
    path = RAW / 'gaia_match.json'
    done = json.loads(path.read_text()) if path.exists() else {}
    hosts = {}
    for r in kois:
        hosts.setdefault(r['kepid'], (float(r['ra']), float(r['dec'])))
    todo = [k for k in hosts if k not in done]
    for i in range(0, len(todo), 10):
        batch = todo[i:i + 10]
        where = ' OR '.join(f"1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{hosts[k][0]:.6f},{hosts[k][1]:.6f},{MATCH_RADIUS / 3600:.7f}))" for k in batch)
        found = rows_of(gaia_tap(f'SELECT {GAIA_COLS} FROM gaiadr4.gaia_source WHERE {where}'))
        for k in batch:
            ra, dec = hosts[k]
            near = []
            for g in found:
                sep = 3600 * math.hypot((float(g['ra']) - ra) * math.cos(math.radians(dec)), float(g['dec']) - dec)
                if sep <= MATCH_RADIUS and g['phot_g_mean_mag']:
                    near.append(dict(g, sep=round(sep, 3)))
            near.sort(key=lambda g: float(g['phot_g_mean_mag']))
            done[k] = dict(match=near[0] if near else None, n_within=len(near))
        path.write_text(json.dumps(done, indent=0))
        print(f'matched {min(i + 10, len(todo))}/{len(todo)} hosts', file=sys.stderr)
    return done


def fetch_orbit_tables(source_ids):
    """Rows for our stars in Gaia's own binary-orbit and planet-candidate tables."""
    path = RAW / 'gaia_orbit_tables.json'
    if path.exists():
        return json.loads(path.read_text())
    tables = [r['table_name'] for r in rows_of(gaia_tap("SELECT table_name FROM tap_schema.tables WHERE schema_name='gaiadr4'"))]
    wanted = [t for t in tables if 'nss' in t or 'exoplanet' in t]
    out = dict(tables=wanted, rows={})
    ids = sorted(source_ids)
    for t in wanted:
        hits = []
        for i in range(0, len(ids), 100):
            try:
                hits += rows_of(gaia_tap(f"SELECT * FROM {t} WHERE source_id IN ({','.join(ids[i:i + 100])})"))
            except RuntimeError as err:
                out.setdefault('failed', []).append(f'{t}: {err}')
                break
        if hits:
            out['rows'][t] = hits
    path.write_text(json.dumps(out, indent=0))
    return out


def fetch_epochs(source_id):
    path = RAW / 'epoch' / f'{source_id}.csv'
    if path.exists() and path.stat().st_size > 500:
        return True
    url = f'{GAIA_DATA}?ID=Gaia+DR4+{source_id}&RETRIEVAL_TYPE=EPOCH_ASTROMETRY&FORMAT=csv'
    try:
        body = get(url, tries=6)
    except RuntimeError as err:
        print(f'  no epoch astrometry for {source_id}: {err}', file=sys.stderr)
        return False
    if not body.startswith(b'solution_id'):
        print(f'  unexpected answer for {source_id}: {body[:80]!r}', file=sys.stderr)
        return False
    path.write_bytes(body)
    return True


def arr(cell, cast=float):
    cell = cell.strip().strip('()')
    return [cast(x) for x in cell.split(',')] if cell else []


def boolean(x):
    return x.strip().lower() == 'true'


def reduce_star(source_id):
    """One weighted-mean along-scan position per transit from the CCD measurements Gaia itself used."""
    path = RAW / 'epoch' / f'{source_id}.csv'
    if not path.exists():
        return None
    pts = []
    for r in rows_of(path.read_text()):
        t_ns, th = arr(r['obs_time_tcb']), arr(r['scan_pos_angle'])
        w, s, used = arr(r['centroid_pos_al']), arr(r['centroid_pos_error_al']), arr(r['used_by_agis_al'], boolean)
        keep = [i for i in range(len(w)) if i < len(used) and used[i] and s[i] > 0 and math.isfinite(w[i]) and math.isfinite(s[i])]
        if len(keep) < 3 or not r['parallax_factor_al']:
            continue
        wt = [1 / s[i] ** 2 for i in keep]
        mean = sum(wt[j] * w[i] for j, i in enumerate(keep)) / sum(wt)
        scatter = math.sqrt(sum((w[i] - mean) ** 2 for i in keep) / (len(keep) - 1) / len(keep))
        theta = math.radians(sum(th[i] for i in keep) / len(keep))
        day = sum(t_ns[i] for i in keep) / len(keep) / 86400e9          # days since J2010.0 (TCB)
        pts.append([round(day, 5), round(math.sin(theta), 7), round(math.cos(theta), 7), round(float(r['parallax_factor_al']), 6),
                    round(mean, 5), round(1 / math.sqrt(sum(wt)), 5), round(scatter, 5), len(keep)])
    pts.sort()
    return pts


def build_reduced(kois, matches, orbit_tables):
    stars, targets = {}, []
    for r in kois:
        m = matches.get(r['kepid'], {}).get('match')
        targets.append(dict({k: r[k] for k in r}, source_id=m['source_id'] if m else None, n_gaia_within=matches.get(r['kepid'], {}).get('n_within', 0)))
        if m and m['source_id'] not in stars:
            pts = reduce_star(m['source_id'])
            if pts:
                stars[m['source_id']] = dict(gaia={k: m[k] for k in m}, points=pts)
    pts = reduce_star(BOYAJIAN['source_id'])
    if pts:
        stars[BOYAJIAN['source_id']] = dict(gaia=dict(source_id=BOYAJIAN['source_id']), points=pts)
    ids = set(stars)
    tables = {t: [row for row in rows if row.get('source_id') in ids] for t, rows in orbit_tables.get('rows', {}).items()}
    out = dict(retrieved=datetime.date.today().isoformat(), release='Gaia DR4',
               sources=dict(koi=EXO_TAP, koi_query=KOI_QUERY, extra_kois=EXTRA_KOIS, gaia_tap=GAIA_TAP,
                            epoch=GAIA_DATA + '?ID=Gaia+DR4+<source_id>&RETRIEVAL_TYPE=EPOCH_ASTROMETRY&FORMAT=csv'),
               selection=dict(period_days=[P_MIN, P_MAX], radius_min_earth=RADIUS_MIN, match_radius_arcsec=MATCH_RADIUS),
               point_fields=['day_since_J2010_TCB', 'sin_scan', 'cos_scan', 'parallax_factor_al', 'al_mas', 'formal_error_mas', 'scatter_error_mas', 'n_ccd'],
               gaia_tables_checked=orbit_tables.get('tables', []), gaia_tables_failed=orbit_tables.get('failed', []),
               gaia_table_rows={t: r for t, r in tables.items() if r},
               targets=targets, stars=stars)
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / 'normal_points.json').write_text(json.dumps(out, separators=(',', ':')) + '\n')
    print(f'{len(targets)} candidates, {len(stars)} stars with epoch astrometry', file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reduce', action='store_true', help='rebuild the frozen input from raw files only')
    ap.add_argument('--workers', type=int, default=3)
    a = ap.parse_args()
    (RAW / 'epoch').mkdir(parents=True, exist_ok=True)
    kois = fetch_kois()
    print(f'{len(kois)} candidates in the sample', file=sys.stderr)
    if a.reduce:
        matches = json.loads((RAW / 'gaia_match.json').read_text())
        tables = (json.loads((RAW / 'gaia_orbit_tables.json').read_text()) if (RAW / 'gaia_orbit_tables.json').exists()
                  else dict(tables=[], rows={}, failed=['all tables: no saved orbit-table download']))
    else:
        matches = fetch_matches(kois)
        ids = sorted({m['match']['source_id'] for m in matches.values() if m['match']} | {BOYAJIAN['source_id']})
        with ThreadPoolExecutor(a.workers) as pool:
            ok = list(pool.map(fetch_epochs, ids))
        print(f'epoch astrometry for {sum(ok)}/{len(ids)} stars', file=sys.stderr)
        try:
            tables = fetch_orbit_tables(ids)
        except RuntimeError as err:
            print(f'orbit tables not fetched: {err}', file=sys.stderr)
            tables = dict(tables=[], rows={}, failed=[f'all tables: {err}'])    # a failed lookup is recorded, not read as absence
    build_reduced(kois, matches, tables)


if __name__ == '__main__':
    main()
