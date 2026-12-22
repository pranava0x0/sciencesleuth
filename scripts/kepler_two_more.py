"""Does the dimming of K02770.01 and K03508.01 come from the target star?

Applies the tests of docs/kepler.html (K07833.01) to two more Kepler Objects of
Interest, without changing the method:

* light-curve check: local cubic baseline plus a box transit, as scripts/kepler_binary.py
* pixel test: baseline-fitted difference image, calibrated point-response fit,
  one shared sky position, bootstrap and leave-one-quarter-out errors, as
  scripts/kepler_pixels.py and scripts/kepler_results.py

    python3 scripts/kepler_two_more.py            # rebuild outputs from frozen inputs (standard library only)
    .venv-kepler/bin/python scripts/kepler_two_more.py --freeze
                                                  # rebuild frozen inputs from the raw MAST files
                                                  # (needs NumPy, SciPy, Astropy; run scripts/kepler_two_more_fetch.py first)

The freeze step runs the existing K07833.01 code itself: the source text of
kepler_pixels.py and kepler_results.py is executed with only the target's period,
epoch, duration and file folder substituted. Nothing else is altered.
Where the method cannot give an answer, the page says so. No planet is confirmed.
Python standard library only (default mode).
"""
import csv
import gzip
import html
import io
import json
import math
import os
import re
import sys
from bisect import bisect_left
from statistics import NormalDist
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/kepler-two-more'
DOCS = ROOT / 'docs'
TARGETS = ['K02770.01', 'K03508.01']
SECONDARY_DURATIONS = (0.5, 1.0, 2.0)          # multiples of the transit duration, as kepler_binary.py
SCAN_PHASES = [round(0.02 * k, 2) for k in range(1, 50)]   # coarse scan; the K07833.01 page used 2001
ARCHIVE_URL = 'https://exoplanetarchive.ipac.caltech.edu/cgi-bin/TblView/nph-tblView?app=ExoTbls&config=cumulative'


# ---------------------------------------------------------------- freeze (NumPy, SciPy, Astropy)

def raw_dir():
    env = os.environ.get('SLEUTH_RAW')
    candidates = [Path(env)] if env else [ROOT / 'data/raw']
    base = next((c for c in candidates if c.exists()), candidates[0])
    return base / 'new/kepler-two-more'


def write_gz(path, obj):
    raw = json.dumps(obj, separators=(',', ':'), allow_nan=False).encode()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0, compresslevel=9) as f:
        f.write(raw)
    path.write_bytes(buf.getvalue())


def read_gz(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def clean(v):
    """NaN and infinity become null; NumPy scalars become Python numbers."""
    import numpy as np
    if isinstance(v, np.ndarray):
        return clean(v.tolist())
    if isinstance(v, (np.floating, np.integer)):
        v = v.item()
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    return v


def load_method(period, epoch, duration, folder):
    """Run the unchanged K07833.01 modules with this target's constants and files."""
    scripts = ROOT / 'scripts'
    pixels = (scripts / 'kepler_pixels.py').read_text()
    old_raw = "RAW = ROOT / 'data/raw/kepler'"
    old_eph = 'PERIOD, EPOCH, DURATION = 172.820248, 302.0399, 7.343 / 24'
    assert old_raw in pixels and old_eph in pixels
    pixels = pixels.replace(old_raw, f'RAW = Path({str(folder)!r})')
    pixels = pixels.replace(old_eph, f'PERIOD, EPOCH, DURATION = {period!r}, {epoch!r}, {duration!r}')
    results = (scripts / 'kepler_results.py').read_text()
    results, count = re.subn(r'from kepler_pixels import \([^)]*\)', '', results)
    assert count == 1
    ns = {'__name__': 'kepler_unchanged', '__file__': str(scripts / 'kepler_pixels.py')}
    exec(compile(pixels, 'kepler_pixels.py', 'exec'), ns)
    exec(compile(results, 'kepler_results.py', 'exec'), ns)
    return ns


def numpy_measure_factory(np, quarters, period, epoch, duration):
    """Copies of measure, combine and phase from scripts/kepler_binary.py (module globals made arguments)."""
    def measure(center, duration=duration, window=1., degree=3):
        for q, t, y, e in quarters:
            lo, hi = np.searchsorted(t, [center - window, center + window]); dt = t[lo:hi] - center
            yy = y[lo:hi]; ee = e[lo:hi]; inside = abs(dt) <= duration / 2
            if inside.sum() < max(4, int(duration / .020434 * .55)) or (dt < -max(.25, duration)).sum() < 8 or (dt > max(.25, duration)).sum() < 8:
                continue
            x = np.column_stack([*(dt ** k for k in range(degree + 1)), -inside.astype(float)]); a = x / ee[:, None]
            iv = np.linalg.inv(a.T @ a); b = iv @ (a.T @ (yy / ee)); res = yy - x @ b
            err = np.sqrt(iv[-1, -1] * max(1, np.sum((res / ee) ** 2) / (len(dt) - 5)))
            return {'quarter': q, 'depth': float(b[-1] / b[0] * 1e6), 'error': float(err / b[0] * 1e6), 'n': int(inside.sum())}

    def combine(rows):
        w = np.array([1 / r['error'] ** 2 for r in rows]); return float(np.sum(w * [r['depth'] for r in rows]) / w.sum()), float(1 / np.sqrt(w.sum()))

    def phase(p, duration=duration, **kwargs):
        rs = []
        for n in range(-1, 9):
            r = measure(epoch + (n + p) * period, duration, **kwargs)
            if r:
                r['cycle'] = n; rs.append(r)
        if len(rs) < 4:
            return None
        d, e = combine(rs); return {'phase': float(p), 'depth': d, 'error': e, 'events': rs, 'z': d / e}
    return measure, combine, phase


def freeze_target(name, koi, raw, tmp_root):
    import numpy as np
    from astropy.io import fits
    period, epoch = float(koi['koi_period']), float(koi['koi_time0bk'])
    duration = float(koi['koi_duration']) / 24
    kepid = int(koi['kepid'])
    folder = tmp_root / name
    folder.mkdir()
    for p in raw.glob(f'kplr{kepid:09d}-*'):
        (folder / p.name).symlink_to(p)
    for p in raw.glob('kplr*_prf.fits'):
        (folder / p.name).symlink_to(p)
    ns = load_method(period, epoch, duration, folder)

    # --- light curve: quality-zero PDCSAP cadences, as scripts/kepler_binary.py
    quarters = []
    for p in sorted(folder.glob('*llc.fits')):
        with fits.open(p) as h:
            d = h[1].data
            m = (d['SAP_QUALITY'] == 0) & np.isfinite(d['TIME']) & np.isfinite(d['PDCSAP_FLUX']) & (d['PDCSAP_FLUX_ERR'] > 0)
            q = h[0].header['QUARTER']; t = d['TIME'][m].astype(float); y = d['PDCSAP_FLUX'][m].astype(float); e = d['PDCSAP_FLUX_ERR'][m].astype(float)
        med = float(np.median(y))
        quarters.append((q, np.round(t, 5), np.round(y / med, 7), np.round(e / med, 9)))
    # Keep only cadences inside the +-1 day windows the tests read.
    phases = [0.0, 0.5] + SCAN_PHASES
    centers = [epoch + (n + p) * period for p in phases for n in range(-1, 9)]
    kept = []
    for q, t, y, e in quarters:
        keep = np.zeros(len(t), bool)
        for c in centers:
            keep |= abs(t - c) <= 1.0
        kept.append((q, t[keep], y[keep], e[keep]))
    kept = [k for k in kept if len(k[1])]
    lc = dict(quarters=[dict(q=int(q), t=t.tolist(), y=y.tolist(), e=e.tolist()) for q, t, y, e in kept])

    # reference values from the original NumPy code on exactly the frozen numbers
    measure, combine, phase = numpy_measure_factory(np, kept, period, epoch, duration)
    prim = phase(0)
    reference = dict(primary=None)
    if prim:
        odd = [r for r in prim['events'] if r['cycle'] % 2 == 0]; even = [r for r in prim['events'] if r['cycle'] % 2 == 1]
        reference = dict(primary=dict(depth=prim['depth'], error=prim['error'], events=len(prim['events'])),
                         odd=combine(odd) if odd else None, even=combine(even) if even else None)
    sec = phase(0.5, duration)
    reference['secondary'] = dict(depth=sec['depth'], error=sec['error']) if sec else None

    # --- pixels: the unchanged K07833.01 pipeline
    events = ns['load_events']()
    analyzed = []
    skipped = []
    for e in events:
        r = ns['analyze'](e)
        if r is None:
            skipped.append(dict(quarter=int(e['quarter']), reason='too few cadences or no baseline within one day of the transit'))
        else:
            analyzed.append((e, r[0], r[1]))
    pixel = dict(events=[], skipped=skipped, n_events_with_pixels=len(events))
    out = dict(period=period, epoch=epoch, duration_hours=duration * 24, lc=lc, reference=reference, pixel=pixel)
    if not analyzed:
        return out, None
    evs = [a[0] for a in analyzed]; rows = [a[1] for a in analyzed]; arrs = [a[2] for a in analyzed]
    summarize = ns['summarize_depth']; offset = ns['offset']; joint_source = ns['joint_source']
    location, chi, onstar, amps = joint_source(evs, arrs)
    sens = []
    for window, degree in [(.6, 2), (1., 2), (1., 3), (1.5, 3), (2., 4)]:
        rs = [ns['analyze'](e, window, degree) for e in evs]
        if any(r is None for r in rs):
            sens.append(dict(half_window_days=window, degree=degree, usable=False)); continue
        pos, *_ = joint_source(evs, [r[1] for r in rs])
        sens.append(dict(half_window_days=window, degree=degree, usable=True, depth_ppm=summarize([r[0] for r in rs])[0], offset_arcsec=pos.tolist()))
    loo = []
    if len(evs) >= 2:
        for i, e in enumerate(evs):
            pos, *_ = joint_source(evs[:i] + evs[i + 1:], arrs[:i] + arrs[i + 1:])
            loo.append(dict(omitted_quarter=int(e['quarter']), offset_arcsec=pos.tolist()))
    # moving-block bootstrap, as scripts/kepler_results.py (300 resamples, seed 783301)
    rng = np.random.default_rng(783301); weights = [ns['difference_weights'](a) for a in arrs]; boot = []
    for it in range(300):
        images = []
        for e, a, w in zip(evs, arrs, weights):
            n = len(a['dt']); starts = rng.integers(0, n, size=int(np.ceil(n / 5)))
            ids = ((starts[:, None] + np.arange(5)) % n).ravel()[:n]
            images.append(a['diff'] + np.sum(w * np.nan_to_num(a['residual'][ids]), axis=0).reshape(a['diff'].shape))
        pos, *_ = joint_source(evs, arrs, images); boot.append(pos.tolist())
    boots = np.array(boot)
    # injection check of the sky mapping, as scripts/kepler_results.py
    injection = []
    for injected in [[0., 0.], [-2., 1.], [1., -3.]]:
        ims = []
        for e, a, amp in zip(evs, arrs, amps):
            ref = a['ref_fit'][:2]; jac = np.column_stack([offset(e['wcs'], ref + [1, 0], ref), offset(e['wcs'], ref + [0, 1], ref)])
            ims.append(amp * e['prf'].image(*(ref + np.linalg.solve(jac, injected))))
        rec, *_ = joint_source(evs, arrs, ims); injection.append(dict(injected_arcsec=injected, recovered_arcsec=rec.tolist()))

    # --- Gaia field around the target, with the same fixed-neighbor fits
    stars = list(csv.DictReader((raw / f'gaia-dr3-{name}.csv').open()))
    ra0, dec0 = float(koi['ra']), float(koi['dec'])
    def sep0(s):
        return math.hypot((float(s['ra']) - ra0) * math.cos(math.radians(dec0)), float(s['dec']) - dec0) * 3600
    host = min(stars, key=sep0)
    field = []
    for s in stars:
        east = (float(s['ra']) - float(host['ra'])) * math.cos(math.radians(float(host['dec']))) * 3600
        north = (float(s['dec']) - float(host['dec'])) * 3600
        east += (float(s['pmra'] or 0) - float(host['pmra'] or 0)) * (-4.5) / 1000      # J2016.0 to about J2011.5
        north += (float(s['pmdec'] or 0) - float(host['pmdec'] or 0)) * (-4.5) / 1000
        in_ap = in_stamp = 0
        for e in evs:
            ra_, dec_ = float(s['ra']), float(s['dec'])
            x, y = e['wcs'].all_world2pix([[ra_, dec_]], 0)[0]
            ap = e['aperture'].data
            xi, yi = int(round(x)), int(round(y))
            if 0 <= yi < ap.shape[0] and 0 <= xi < ap.shape[1]:
                in_stamp += 1
                in_ap += int((int(ap[yi, xi]) & 2) > 0)
        field.append(dict(source_id=s['source_id'], g_mag=float(s['phot_g_mean_mag']), east_arcsec=east, north_arcsec=north,
                          separation_arcsec=math.hypot(east, north), quarters_in_stamp=in_stamp, quarters_in_aperture=in_ap))
    field.sort(key=lambda s: s['separation_arcsec'])
    field = [s for s in field if s['separation_arcsec'] <= 24]
    picks = [s for s in field[1:4]]
    near_bright = [s for s in field[1:] if s['separation_arcsec'] <= 12]
    if near_bright:
        b = min(near_bright, key=lambda s: s['g_mag'])
        if b not in picks:
            picks.append(b)
    neighbor_fits = []
    for s in picks:
        score, _ = joint_source(evs, arrs, fixed_offset=[s['east_arcsec'], s['north_arcsec']])
        neighbor_fits.append(dict(source_id=s['source_id'], g_mag=s['g_mag'], separation_arcsec=s['separation_arcsec'], chi2=float(score)))

    # --- per-event pixel record, difference images kept for the page
    def rnd(a, k):
        return [[None if not np.isfinite(v) else round(float(v), k) for v in row] for row in a]
    for e, r, a in zip(evs, rows, arrs):
        ref = a['ref_fit'][:2]
        jac = np.column_stack([offset(e['wcs'], ref + [1, 0], ref), offset(e['wcs'], ref + [0, 1], ref)])
        pixel['events'].append(dict(
            quarter=int(r['quarter']), n=int(r['n']), center=float(r['center']), n_in=int(r['n_in']), n_total=int(r['n_total']),
            sap_depth_ppm=r['SAP_FLUX']['depth_ppm'], pdcsap_depth_ppm=r['PDCSAP_FLUX']['depth_ppm'], pdcsap_white_error_ppm=r['PDCSAP_FLUX']['white_error_ppm'],
            offset_from_reference_arcsec=r['offset_arcsec'], offset_from_target_position_arcsec=r['catalog_offset_arcsec'],
            difference_chi2_dof=r['difference_chi2_dof'], reference_fit_pixel=r['reference_fit'], difference_fit_pixel=r['difference_fit'],
            arcsec_per_pixel=jac.tolist(),
            reference_image=rnd(a['ref'], 1), difference_image=rnd(a['diff'], 3), difference_error=rnd(a['differr'], 3),
            aperture=e['aperture'].data.astype(int).tolist()))
    jk = np.array([r['offset_arcsec'] for r in loo]) if loo else None
    jack_std = (np.sqrt((len(jk) - 1) / len(jk) * np.sum((jk - jk.mean(axis=0)) ** 2, axis=0)).tolist() if jk is not None and len(jk) >= 2 else None)
    pixel.update(joint_offset_east_north_arcsec=location.tolist(), joint_chi2=float(chi), onstar_chi2=float(onstar),
                 bootstrap_std_arcsec=boots.std(axis=0, ddof=1).tolist(), bootstrap_resamples=300,
                 jackknife_std_arcsec=jack_std, leave_one_out=loo, sensitivity=sens, injection_checks=injection,
                 neighbor_fits=neighbor_fits, field=field, host_source_id=host['source_id'], host_g_mag=float(host['phot_g_mean_mag']),
                 depth_pdcsap_ppm=summarize(rows)[0], depth_pdcsap_white_error_ppm=summarize(rows)[1])
    return out, None


def parse_dv(text):
    """Pull the Data Validation report summary figures this page quotes."""
    def num(pattern, cast=float):
        m = re.search(pattern, text.replace('−', '-'))
        return cast(m.group(1)) if m else None
    t = text.replace('−', '-')
    return dict(
        mes=num(r'MES: ([\d.]+) Transits'), transits=num(r'Transits: (\d+)', int), depth_ppm=num(r'DoF: [\d.]+ Depth: ([\d.]+) \['), depth_err_ppm=num(r'DoF: [\d.]+ Depth: [\d.]+ \[([\d.]+)\]'),
        odd_even_sigma=num(r'Depth-sig: [\d.]+% \[([\d.]+)σ\]') or num(r'Depth-sig: [\d.]+% \[([\d.]+)'),
        secondary_depth_ppm=num(r'Sec Depth: ([\d.]+) \['), secondary_err_ppm=num(r'Sec Depth: [\d.]+ \[([\d.]+)\]'), secondary_mes=num(r'Sec MES: ([\d.]+)'),
        centroid_sig_pct=num(r'Centroid-sig: ([\d.]+)%'), centroid_so_arcsec=num(r'Centroid-so: ([\d.]+) arcsec'), centroid_so_sigma=num(r'Centroid-so: [\d.]+ arcsec \[([\d.]+)'),
        oot_offset_arcsec=num(r'OotOffset-rm: ([\d.]+) arcsec'), oot_offset_sigma=num(r'OotOffset-rm: [\d.]+ arcsec \[([\d.]+)'),
        kic_offset_arcsec=num(r'KicOffset-rm: ([\d.]+) arcsec'), kic_offset_sigma=num(r'KicOffset-rm: [\d.]+ arcsec \[([\d.]+)'),
        diff_image_quality=num(r'DiffImageQuality-fgm: ([\d.]+)'), diff_image_quality_counts=(re.search(r'DiffImageQuality-fgm: [\d.]+ \[([\d/]+)\]', t) or [None, None])[1],
        ghost=num(r'GhostDiagnostic-chr: (-?[\d.]+)'), report_date=(re.search(r'Date Generated: ([\w-]+ [\d:]+)', t) or [None, None])[1])


def freeze():
    import tempfile
    raw = raw_dir()
    EVID.mkdir(parents=True, exist_ok=True)
    koi_rows = {r['kepoi_name']: r for r in csv.DictReader((raw / 'koi-cumulative.csv').open())}
    keep = ['kepid', 'kepoi_name', 'kepler_name', 'ra', 'dec', 'koi_kepmag', 'koi_disposition', 'koi_pdisposition', 'koi_score', 'koi_fpflag_nt', 'koi_fpflag_ss',
            'koi_fpflag_co', 'koi_fpflag_ec', 'koi_comment', 'koi_period', 'koi_period_err1', 'koi_time0bk', 'koi_duration', 'koi_depth', 'koi_depth_err1',
            'koi_num_transits', 'koi_model_snr', 'koi_max_mult_ev', 'koi_bin_oedp_sig', 'koi_prad', 'koi_prad_err1', 'koi_prad_err2', 'koi_srad',
            'koi_steff', 'koi_dicco_msky', 'koi_dicco_msky_err', 'koi_dikco_msky', 'koi_dikco_msky_err', 'koi_fwm_stat_sig', 'koi_fwm_srao', 'koi_fwm_srao_err',
            'koi_fwm_sdeco', 'koi_fwm_sdeco_err', 'koi_dicco_mra', 'koi_dicco_mra_err', 'koi_dicco_mdec', 'koi_dicco_mdec_err', 'koi_dikco_mra', 'koi_dikco_mra_err',
            'koi_dikco_mdec', 'koi_dikco_mdec_err', 'koi_disp_prov', 'koi_vet_date', 'koi_datalink_dvs']
    archive = {n: {k: koi_rows[n][k] for k in keep} for n in TARGETS}
    dv = {n: parse_dv((raw / f'{n}-dvs.txt').read_text()) for n in TARGETS}
    (EVID / 'archive.json').write_text(json.dumps(dict(source='NASA Exoplanet Archive KOI cumulative table (TAP), rows for the two targets', koi=archive, dv=dv), indent=1) + '\n')
    with tempfile.TemporaryDirectory() as tmp:
        for name in TARGETS:
            print('freezing', name, flush=True)
            out, _ = freeze_target(name, koi_rows[name], raw, Path(tmp))
            lc = out.pop('lc')
            write_gz(EVID / f'{name}-lightcurve.json.gz', lc)
            (EVID / f'{name}-pixels.json').write_text(json.dumps(clean(out), separators=(',', ':'), allow_nan=False) + '\n')
    manifest = json.loads((EVID / 'manifest.json').read_text())
    print('frozen:', sum(p.stat().st_size for p in EVID.iterdir()), 'bytes; raw files in manifest:', len(manifest['files']))



# ---------------------------------------------------------------- rebuild (standard library only)

def solve_inverse(m):
    """Gauss-Jordan inverse with partial pivoting."""
    n = len(m)
    a = [list(row) + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(m)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(a[r][c]))
        a[c], a[p] = a[p], a[c]
        piv = a[c][c]
        a[c] = [v / piv for v in a[c]]
        for r in range(n):
            if r != c and a[r][c]:
                f = a[r][c]
                a[r] = [v - f * w for v, w in zip(a[r], a[c])]
    return [row[n:] for row in a]


class Lightcurve:
    """Pure-Python version of measure/combine/phase in scripts/kepler_binary.py."""

    def __init__(self, lc, period, epoch, duration):
        self.q = [(r['q'], r['t'], r['y'], r['e']) for r in lc['quarters']]
        self.period, self.epoch, self.duration = period, epoch, duration

    def fit(self, center, duration=None, window=1., degree=3):
        duration = self.duration if duration is None else duration
        for q, t, y, e in self.q:
            lo, hi = bisect_left(t, center - window), bisect_left(t, center + window)
            dt = [v - center for v in t[lo:hi]]
            inside = [abs(v) <= duration / 2 for v in dt]
            lim = max(.25, duration)
            if (sum(inside) < max(4, int(duration / .020434 * .55)) or sum(v < -lim for v in dt) < 8 or sum(v > lim for v in dt) < 8):
                continue
            yy, ee = y[lo:hi], e[lo:hi]
            k = degree + 2
            rows = [[v ** j for j in range(degree + 1)] + [-1.0 if ins else 0.0] for v, ins in zip(dt, inside)]
            ata = [[0.0] * k for _ in range(k)]; atb = [0.0] * k
            for r, yv, ev in zip(rows, yy, ee):
                w = 1 / ev ** 2
                for i in range(k):
                    atb[i] += r[i] * yv * w
                    for j in range(k):
                        ata[i][j] += r[i] * r[j] * w
            iv = solve_inverse(ata)
            b = [sum(iv[i][j] * atb[j] for j in range(k)) for i in range(k)]
            chi = sum(((yv - sum(c * x for c, x in zip(b, r))) / ev) ** 2 for r, yv, ev in zip(rows, yy, ee))
            err = math.sqrt(iv[-1][-1] * max(1, chi / (len(dt) - 5)))
            return dict(quarter=q, depth=b[-1] / b[0] * 1e6, error=err / b[0] * 1e6, n=sum(inside), _b=b, _dt=dt, _y=yy, _e=ee, _in=inside)
        return None

    def measure(self, center, duration=None, window=1., degree=3):
        r = self.fit(center, duration, window, degree)
        if r:
            r = {k: v for k, v in r.items() if not k.startswith('_')}
        return r

    @staticmethod
    def combine(rows):
        w = [1 / r['error'] ** 2 for r in rows]
        return sum(wi * r['depth'] for wi, r in zip(w, rows)) / sum(w), 1 / math.sqrt(sum(w))

    def phase(self, p, duration=None, **kwargs):
        rs = []
        for n in range(-1, 9):
            r = self.measure(self.epoch + (n + p) * self.period, duration, **kwargs)
            if r:
                r['cycle'] = n
                rs.append(r)
        if len(rs) < 4:
            return None
        d, e = self.combine(rs)
        return dict(phase=p, depth=d, error=e, events=rs, z=d / e)


def folded(lc):
    """Flatten each primary event with its own baseline, then average hourly across events."""
    pts = []
    for n in range(-1, 9):
        r = lc.fit(lc.epoch + n * lc.period)
        if not r:
            continue
        b = r['_b']
        for dt, y, e in zip(r['_dt'], r['_y'], r['_e']):
            base = sum(b[j] * dt ** j for j in range(len(b) - 1))
            pts.append((dt * 24, (y - base) / b[0] * 1e6, e / b[0] * 1e6))
    bins = {}
    for h, v, e in pts:
        bins.setdefault(math.floor(h), []).append((v, e))
    out = []
    for k in sorted(bins):
        vals = bins[k]
        if len(vals) < 4:
            continue
        w = [1 / e ** 2 for _, e in vals]
        out.append(dict(hour=k + .5, ppm=sum(wi * v for wi, (v, _) in zip(w, vals)) / sum(w), err=1 / math.sqrt(sum(w)), n=len(vals)))
    return out


def lc_analysis(name, arch, dv, lc, ref):
    period, epoch = float(arch['koi_period']), float(arch['koi_time0bk'])
    duration = float(arch['koi_duration']) / 24
    L = Lightcurve(lc, period, epoch, duration)
    prim = L.phase(0)
    out = dict(name=name, period_days=period, epoch_bkjd=epoch, duration_hours=duration * 24)
    if not prim:
        out.update(recovered=False, note='fewer than four transits could be measured')
        return out, L
    odd = [r for r in prim['events'] if r['cycle'] % 2 == 0]
    even = [r for r in prim['events'] if r['cycle'] % 2 == 1]
    od, oe = L.combine(odd) if odd else (None, None)
    ed, ee = L.combine(even) if even else (None, None)
    arch_depth, arch_err = float(arch['koi_depth']), float(arch['koi_depth_err1'])
    secondary = []
    for mult in SECONDARY_DURATIONS:
        s = L.phase(.5, duration * mult)
        if s:
            secondary.append(dict(duration_hours=duration * mult * 24, depth=s['depth'], error=s['error'], z=s['z'],
                                  upper_3sigma=max(0, s['depth']) + 3 * s['error'], events=len(s['events'])))
    scan = [r for p in SCAN_PHASES if (r := L.phase(p))]
    zs = sorted(r['z'] for r in scan)
    med = zs[len(zs) // 2] if zs else None
    mad = sorted(abs(z - med) for z in zs)[len(zs) // 2] if zs else None
    best = max(scan, key=lambda r: r['z']) if scan else None
    checks = []
    for w, dg in [(.6, 2), (1., 2), (1., 3)]:
        r = L.phase(0, window=w, degree=dg)
        if r:
            checks.append(dict(window_days=w, degree=dg, depth=r['depth'], error=r['error']))
    pos = sum(r['depth'] > 0 for r in prim['events'])
    out.update(
        events=[dict(cycle=r['cycle'], quarter=r['quarter'], depth=r['depth'], error=r['error']) for r in prim['events']],
        n_events=len(prim['events']), n_positive=pos, depth=prim['depth'], error=prim['error'], z=prim['z'],
        odd=dict(depth=od, error=oe, events=len(odd)), even=dict(depth=ed, error=ee, events=len(even)),
        odd_even_diff=(od - ed) if odd and even else None,
        odd_even_sigma=abs(od - ed) / math.hypot(oe, ee) if odd and even else None,
        archive_depth=arch_depth, archive_depth_err=arch_err,
        depth_vs_archive_sigma=(prim['depth'] - arch_depth) / math.hypot(prim['error'], arch_err),
        depth_ratio_to_archive=prim['depth'] / arch_depth,
        secondary=secondary, secondary_scan=dict(phases=len(scan), robust_z_scatter=1.4826 * mad if mad is not None else None,
                                                   max_z=best['z'] if best else None, max_z_phase=best['phase'] if best else None,
                                                   max_depth=best['depth'] if best else None,
                                                   fraction_at_least_as_deep_as_half_phase=(sum(r['depth'] >= secondary[1]['depth'] for r in scan) / len(scan)) if scan and len(secondary) > 1 else None),
        baseline_checks=checks, folded=folded(L), reference=ref)
    # agreement with the original NumPy code on the same frozen numbers
    diffs = []
    if ref.get('primary'):
        diffs += [abs(prim['depth'] - ref['primary']['depth']), abs(prim['error'] - ref['primary']['error'])]
    if ref.get('odd') and od is not None:
        diffs += [abs(od - ref['odd'][0]), abs(oe - ref['odd'][1])]
    if ref.get('even') and ed is not None:
        diffs += [abs(ed - ref['even'][0]), abs(ee - ref['even'][1])]
    if ref.get('secondary') and len(secondary) > 1:
        diffs += [abs(secondary[1]['depth'] - ref['secondary']['depth']), abs(secondary[1]['error'] - ref['secondary']['error'])]
    out['max_difference_from_numpy_ppm'] = max(diffs) if diffs else None
    out['recovered'] = bool(prim['z'] >= 7.1 and len(prim['events']) >= 4 and pos >= 0.75 * len(prim['events']))
    return out, L


def mean_sem(vals):
    n = len(vals)
    m = sum(vals) / n
    if n < 2:
        return m, None
    return m, math.sqrt(sum((v - m) ** 2 for v in vals) / (n - 1) / n)


def pixel_analysis(name, arch, dv, px, lc):
    p = px['pixel']
    evs = p['events']
    out = dict(name=name, usable_quarters=len(evs), skipped=p['skipped'])
    if len(evs) < 3 or 'joint_offset_east_north_arcsec' not in p:
        out.update(usable=False)
        return out
    east, north = p['joint_offset_east_north_arcsec']
    be, bn = p['bootstrap_std_arcsec']
    je, jn = p['jackknife_std_arcsec']
    se, sn = max(be, je), max(bn, jn)
    z = math.hypot(east / se, north / sn)
    dchi = p['onstar_chi2'] - p['joint_chi2']
    # chi-square increase for two fitted coordinates, as the equal-probability two-sided Gaussian sigma
    chi_sigma = NormalDist().inv_cdf(1 - math.exp(-max(dchi, 0) / 2) / 2)
    ref_to_target = [[e['offset_from_target_position_arcsec'][i] - e['offset_from_reference_arcsec'][i] for e in evs] for i in (0, 1)]
    rt_e, rt_en = mean_sem(ref_to_target[0]); rt_n, rt_nn = mean_sem(ref_to_target[1])
    vs_target = [east + rt_e, north + rt_n]
    per_q = [e['offset_from_reference_arcsec'] for e in evs]
    scatter = math.sqrt(sum(a * a + b * b for a, b in per_q) / len(per_q))
    host_g = p['host_g_mag']
    neighbors = []
    best_chi = p['joint_chi2']
    for f in p['neighbor_fits']:
        fld = next((s for s in p['field'] if s['source_id'] == f['source_id']), {})
        flux_ratio = 10 ** (-0.4 * (f['g_mag'] - host_g))
        neighbors.append(dict(source_id=f['source_id'], g_mag=f['g_mag'], separation_arcsec=f['separation_arcsec'],
                              delta_chi2=f['chi2'] - best_chi, flux_ratio_to_target=flux_ratio,
                              quarters_in_aperture=fld.get('quarters_in_aperture'), quarters_in_stamp=fld.get('quarters_in_stamp'),
                              depth_needed_ppm=lc['depth'] / (flux_ratio / (1 + flux_ratio)) if lc.get('depth') else None))
    in_aperture = [s for s in p['field'][1:] if s['quarters_in_aperture']]
    nearest_in_stamp = [s for s in p['field'][1:] if s['quarters_in_stamp']]
    out.update(
        usable=True, east_arcsec=east, north_arcsec=north, radius_arcsec=math.hypot(east, north),
        sigma_east=se, sigma_north=sn, bootstrap_std=[be, bn], jackknife_std=[je, jn], offset_sigma=z,
        delta_chi2_on_star=dchi, chi2_sigma=chi_sigma,
        vs_target_position=dict(east_arcsec=vs_target[0], north_arcsec=vs_target[1], radius_arcsec=math.hypot(*vs_target),
                                reference_star_shift_east=rt_e, reference_star_shift_north=rt_n),
        per_quarter=[dict(quarter=e['quarter'], east=e['offset_from_reference_arcsec'][0], north=e['offset_from_reference_arcsec'][1],
                          depth=e['pdcsap_depth_ppm'], depth_err=e['pdcsap_white_error_ppm'], chi2_dof=e['difference_chi2_dof'],
                          stamp=[len(e['difference_image']), len(e['difference_image'][0])]) for e in evs],
        per_quarter_rms_arcsec=scatter, sensitivity=p['sensitivity'], injection_checks=p['injection_checks'],
        injection_max_error_arcsec=max(abs(a - b) for i in p['injection_checks'] for a, b in zip(i['injected_arcsec'], i['recovered_arcsec'])),
        neighbors=neighbors, field=p['field'], n_in_aperture=len(in_aperture), in_aperture_sources=[s['source_id'] for s in in_aperture],
        n_in_stamp=len(nearest_in_stamp), host_source_id=p['host_source_id'], host_g_mag=host_g, bootstrap_resamples=p['bootstrap_resamples'],
        pixel_depth=p['depth_pdcsap_ppm'], pixel_depth_err=p['depth_pdcsap_white_error_ppm'], skipped_events=len(p['skipped']))
    return out


def radius_if_on_target(depth_ppm, arch):
    if depth_ppm is None or not math.isfinite(depth_ppm) or depth_ppm <= 0:
        return None
    return math.sqrt(depth_ppm / 1e6) * float(arch['koi_srad']) * 109.076


def verdict(lc, px, arch, dv):
    """Fixed rules, written in the script. 'on_target' needs every check to pass."""
    reasons_pass, reasons_fail, reasons_unclear = [], [], []
    if not lc.get('recovered'):
        reasons_unclear.append('the transit was not recovered cleanly by the light-curve method')
    else:
        reasons_pass.append('transit recovered')
        if abs(lc['depth_vs_archive_sigma']) >= 3:
            reasons_unclear.append('recovered depth differs from the archive by 3 sigma or more')
    if lc.get('odd_even_sigma') is not None:
        if lc['odd_even_sigma'] >= 3:
            reasons_fail.append('odd and even transits differ by 3 sigma or more')
        else:
            reasons_pass.append('odd and even transits agree')
    for s in lc.get('secondary', []):
        if s['z'] >= 4 and s['depth'] > 0:
            reasons_fail.append('a secondary dip at phase 0.5 reaches 4 sigma')
            break
    else:
        if lc.get('secondary'):
            reasons_pass.append('no secondary dip at phase 0.5')
        else:
            reasons_unclear.append('the secondary dip at phase 0.5 could not be measured')
    r = radius_if_on_target(lc['depth'], arch) if lc.get('depth') else None
    if r is not None and r > 15:
        reasons_fail.append('the implied size is larger than any planet')
    if not px.get('usable'):
        reasons_unclear.append('too few usable quarters for the pixel test')
    else:
        if px['offset_sigma'] >= 3 or px['chi2_sigma'] >= 3:
            reasons_fail.append('the dimming sits 3 sigma or more from the star')
        elif max(px['offset_sigma'], px['chi2_sigma']) >= 2.5:
            reasons_unclear.append(f"the dimming is within 3 sigma of the star only narrowly ({max(px['offset_sigma'], px['chi2_sigma']):.1f} sigma), and the 3 sigma line was set after the first run")
        else:
            reasons_pass.append('dimming within 3 sigma of the star')
        weak = [n for n in px['neighbors'] if n['delta_chi2'] < 25]
        if weak:
            reasons_unclear.append('a nearby star fits the pixels nearly as well as the target')
        else:
            reasons_pass.append('nearest Gaia neighbors fit much worse')
    dicco_sig = float(arch['koi_dicco_msky']) / float(arch['koi_dicco_msky_err']) if float(arch['koi_dicco_msky_err']) else 0
    if dicco_sig >= 3:
        reasons_unclear.append(f'the archive’s own out-of-transit offset is {dicco_sig:.1f}σ')
    if dv.get('diff_image_quality') is not None and dv['diff_image_quality'] < 0.5:
        reasons_unclear.append(f"only {dv['diff_image_quality_counts']} of the archive’s own difference images were usable")
    if reasons_fail:
        status = 'not_on_target'
    elif reasons_unclear:
        status = 'cannot_tell'
    else:
        status = 'on_target'
    return dict(status=status, passed=reasons_pass, failed=reasons_fail, unclear=reasons_unclear, implied_radius_earth=r)


def analyze():
    archive = json.loads((EVID / 'archive.json').read_text())
    manifest = json.loads((EVID / 'manifest.json').read_text())
    result = dict(title='Does the dimming of K02770.01 and K03508.01 come from the star Kepler was watching?',
                  data_checked=manifest['downloaded_utc'], targets={})
    for name in TARGETS:
        arch, dv = archive['koi'][name], archive['dv'][name]
        px = json.loads((EVID / f'{name}-pixels.json').read_text())
        lc_frozen = read_gz(EVID / f'{name}-lightcurve.json.gz')
        lc, _ = lc_analysis(name, arch, dv, lc_frozen, px['reference'])
        pxa = pixel_analysis(name, arch, dv, px, lc)
        v = verdict(lc, pxa, arch, dv)
        result['targets'][name] = dict(archive=arch, dv=dv, lightcurve=lc, pixels=pxa, verdict=v,
                                       kepid=arch['kepid'], files=sum(1 for f in manifest['files'] if arch['kepid'] in f['file']))
    result['manifest_files'] = len(manifest['files'])
    result['manifest_bytes'] = sum(f['bytes'] for f in manifest['files'])
    return round_floats(result)


def round_floats(v, k=4):
    if isinstance(v, float):
        return round(v, k)
    if isinstance(v, list):
        return [round_floats(x, k) for x in v]
    if isinstance(v, dict):
        return {a: round_floats(b, k) for a, b in v.items()}
    return v


# ---------------------------------------------------------------- chart

GREEN, RUST, INK, GREY, LINE = '#275441', '#9a4a2a', '#111', '#666', '#d8d4c8'


def nice_step(span, target=4):
    raw = span / target
    for s in (10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000):
        if s >= raw:
            return s
    return 2000


def chart(d, desktop):
    W, H = (720, 420) if desktop else (420, 470)
    fs, fs2 = (11, 10) if desktop else (11.5, 10.5)
    margin, gap = (14, 18) if desktop else (8, 10)
    cw = (W - 2 * margin - gap) / 2
    left = 40 if desktop else 36
    lc_top, lc_h = (70, 148) if desktop else (70, 160)
    loc_top, loc_h = (292, 68) if desktop else (306, 80)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'aria-labelledby="t d" font-family="system-ui,-apple-system,Segoe UI,sans-serif">',
           '<title id="t">Folded Kepler light curves and the position of the dimming for K02770.01 and K03508.01</title>',
           '<desc id="d">'
           + ' '.join(f"{n}: dip of {t['lightcurve']['depth']:.0f} parts per million; dimming {t['pixels']['radius_arcsec']:.2f} arcseconds from the reference star." if t['pixels'].get('usable') else f'{n}: pixel test not possible.' for n, t in d['targets'].items())
           + '</desc>', f'<rect width="{W}" height="{H}" fill="#fff"/>']
    for c, (name, t) in enumerate(d['targets'].items()):
        x0 = margin + c * (cw + gap)
        lc, px = t['lightcurve'], t['pixels']
        out.append(f'<text x="{x0:.1f}" y="20" font-size="{fs + 3}" font-weight="700" fill="{INK}">{name}</text>')
        out.append(f'<text x="{x0:.1f}" y="35" font-size="{fs2}" fill="{GREEN}">Measured dip {lc["depth"]:,.0f} ± {lc["error"]:,.0f} ppm (solid)</text>')
        out.append(f'<text x="{x0:.1f}" y="48" font-size="{fs2}" fill="{RUST}">NASA archive {lc["archive_depth"]:,.0f} ppm (dashed)</text>')
        # light-curve panel
        pl, pr = x0 + left, x0 + cw - 6
        bins = [b for b in lc['folded'] if abs(b['hour']) <= 20]
        depth = lc['depth']
        top_v = max(60.0, max(b['ppm'] + b['err'] for b in bins))
        bot_v = min(-depth * 1.45, min(b['ppm'] - b['err'] for b in bins))
        step = nice_step(top_v - bot_v)
        top_v = math.ceil(top_v / step) * step
        bot_v = math.floor(bot_v / step) * step
        X = lambda h: pl + (h + 20) / 40 * (pr - pl)
        Y = lambda v: lc_top + (top_v - v) / (top_v - bot_v) * lc_h
        v = bot_v
        while v <= top_v + 1e-9:
            out.append(f'<line x1="{pl:.1f}" x2="{pr:.1f}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{"#999" if v == 0 else LINE}" stroke-width="{1 if v == 0 else .7}"/>')
            out.append(f'<text x="{pl - 4:.1f}" y="{Y(v) + 3.5:.1f}" font-size="{fs2}" text-anchor="end" fill="{GREY}">{v:,.0f}</text>')
            v += step
        for h in (-20, -10, 0, 10, 20):
            out.append(f'<text x="{X(h):.1f}" y="{lc_top + lc_h + 14}" font-size="{fs2}" text-anchor="middle" fill="{GREY}">{h}</text>')
        out.append(f'<text x="{(pl + pr) / 2:.1f}" y="{lc_top + lc_h + 27}" font-size="{fs2}" text-anchor="middle" fill="{GREY}">hours from mid-dip (y axis: ppm)</text>')
        half = lc['duration_hours'] / 2
        ad = -lc['archive_depth']
        out.append(f'<polyline points="{X(-half):.1f},{Y(0):.1f} {X(-half):.1f},{Y(ad):.1f} {X(half):.1f},{Y(ad):.1f} {X(half):.1f},{Y(0):.1f}" fill="none" stroke="{RUST}" stroke-width="1.4" stroke-dasharray="4 3"/>')
        out.append(f'<polyline points="{X(-half):.1f},{Y(0):.1f} {X(-half):.1f},{Y(-depth):.1f} {X(half):.1f},{Y(-depth):.1f} {X(half):.1f},{Y(0):.1f}" fill="none" stroke="{GREEN}" stroke-width="1.6"/>')
        for b in bins:
            out.append(f'<line x1="{X(b["hour"]):.1f}" x2="{X(b["hour"]):.1f}" y1="{Y(b["ppm"] - b["err"]):.1f}" y2="{Y(b["ppm"] + b["err"]):.1f}" stroke="#9db3a6" stroke-width="1"/>')
            out.append(f'<circle cx="{X(b["hour"]):.1f}" cy="{Y(b["ppm"]):.1f}" r="2.2" fill="{GREEN}"/>')
        # location panel
        out.append(f'<text x="{x0:.1f}" y="{loc_top - 22}" font-size="{fs2 + .5}" font-weight="700" fill="{INK}">Where is the dimming?</text>')
        out.append(f'<text x="{x0:.1f}" y="{loc_top - 10}" font-size="{fs2}" fill="{GREY}">Distance from the target star, arcseconds</text>')
        lo, hi = x0 + 6, x0 + cw - 8
        axis_max = 16.0
        XS = lambda r: lo + r / axis_max * (hi - lo)
        for r in (0, 4, 8, 12, 16):
            out.append(f'<line x1="{XS(r):.1f}" x2="{XS(r):.1f}" y1="{loc_top}" y2="{loc_top + loc_h}" stroke="{LINE}" stroke-width=".7"/>')
            out.append(f'<text x="{XS(r):.1f}" y="{loc_top + loc_h + 12}" font-size="{fs2}" text-anchor="middle" fill="{GREY}">{r}</text>')
        ya, yb, yc = loc_top + loc_h * .14, loc_top + loc_h * .44, loc_top + loc_h * .84
        if px.get('usable'):
            r = px['radius_arcsec']
            e = 2 * max(px['sigma_east'], px['sigma_north'])
            out.append(f'<line x1="{XS(max(0, r - e)):.1f}" x2="{XS(min(axis_max, r + e)):.1f}" y1="{ya:.1f}" y2="{ya:.1f}" stroke="{GREEN}" stroke-width="1.5"/>')
            out.append(f'<circle cx="{XS(r):.1f}" cy="{ya:.1f}" r="4.2" fill="{GREEN}"/>')
        a = float(t['archive']['koi_dicco_msky']); ae = float(t['archive']['koi_dicco_msky_err'])
        out.append(f'<line x1="{XS(max(0, a - ae)):.1f}" x2="{XS(min(axis_max, a + ae)):.1f}" y1="{yb:.1f}" y2="{yb:.1f}" stroke="{RUST}" stroke-width="1.5"/>')
        out.append(f'<path d="M{XS(a):.1f} {yb - 4.5:.1f} l4.5 4.5 l-4.5 4.5 l-4.5 -4.5z" fill="{RUST}"/>')
        if px.get('usable'):
            for s in px['field'][1:]:
                if s['separation_arcsec'] <= axis_max:
                    fr = 10 ** (-0.4 * (s['g_mag'] - px['host_g_mag']))
                    rad = 2.2 + 3.2 * min(1.0, fr ** .5)
                    filled = s['quarters_in_aperture'] > 0
                    out.append(f'<circle cx="{XS(s["separation_arcsec"]):.1f}" cy="{yc:.1f}" r="{rad:.1f}" fill="{"#555" if filled else "#fff"}" stroke="#555" stroke-width="1.1"/>')
                    if fr >= 0.1:
                        out.append(f'<text x="{XS(s["separation_arcsec"]):.1f}" y="{yc - rad - 3:.1f}" font-size="{fs2 - .5}" text-anchor="middle" fill="#333">G {s["g_mag"]:.1f}</text>')
        # legend per column
        ly = loc_top + loc_h + 28
        gap_y = 13 if desktop else 12.5
        out.append(f'<circle cx="{x0 + 9:.1f}" cy="{ly - 3.5:.1f}" r="3.8" fill="{GREEN}"/><text x="{x0 + 18:.1f}" y="{ly:.1f}" font-size="{fs2}" fill="#222">Our fit of the dimming (bar 2σ)</text>')
        out.append(f'<path d="M{x0 + 9:.1f} {ly + gap_y - 8:.1f} l4 4 l-4 4 l-4 -4z" fill="{RUST}"/><text x="{x0 + 18:.1f}" y="{ly + gap_y:.1f}" font-size="{fs2}" fill="#222">NASA out-of-transit offset (1σ)</text>')
        out.append(f'<circle cx="{x0 + 9:.1f}" cy="{ly + 2 * gap_y - 3.5:.1f}" r="3.5" fill="#fff" stroke="#555"/><text x="{x0 + 18:.1f}" y="{ly + 2 * gap_y:.1f}" font-size="{fs2}" fill="#222">Gaia neighbor (filled: in aperture)</text>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


# ---------------------------------------------------------------- page

HEAD_MENU = ('<header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary>'
             '<nav aria-label="Main menu"><a href="./">All investigations</a><a href="dc-review.html">DC spending</a>'
             '<a href="./?category=science">Space &amp; environment</a><a href="shredded.html">Document reconstruction</a>'
             '<a href="ppp.html">Pandemic business loans</a><a href="federal.html">Federal contracts</a>'
             '<a href="dc-archive.html">Search DC records</a></nav></details></header>')
STYLE = ('.case{max-width:1120px;padding-top:35px;padding-bottom:45px}.case h2{max-width:760px;font:400 34px/1.15 Georgia,serif;margin:0 0 18px}'
         '.case>p,.case details p,.case details ul{max-width:800px}.case figure{margin:30px 0 35px}.case figure img{height:auto;width:100%}'
         '.case figcaption{font-size:12px;max-width:850px}.case details{border-top:1px solid var(--line);padding-top:15px;margin-top:25px}'
         '.case details summary{font-size:15px}.tw{overflow-x:auto}.case table{border-collapse:collapse;width:100%;font-size:13px;margin:12px 0}'
         '.case th,.case td{text-align:left;vertical-align:top;padding:6px 10px 6px 0;border-bottom:1px solid var(--line)}'
         '@media(max-width:700px){.case{padding-top:25px}.case h2{font-size:27px}.case table{font-size:12px}}')


def e(x):
    return html.escape(str(x))


def n0(x):
    return f'{x:,.0f}'.replace('-', '−')


def sg(x):
    return ('+' if round(x, 2) >= 0 else '−') + f'{abs(x):.2f}'


def date_long(iso):
    y, m, d = iso.split('-')
    months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
    return f'{int(d)} {months[int(m) - 1]} {y}'


def table(head, rows):
    return ('<div class="tw"><table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</tbody></table></div>')


def status_text(t):
    s = t['verdict']['status']
    r = t['verdict']['implied_radius_earth']
    if s == 'on_target':
        return f'we find it on the target star, with a depth that fits a planet-sized object (about {r:.1f} Earth radii if the star is the source)'
    return {'cannot_tell': 'we cannot tell where it comes from',
            'not_on_target': 'it does not look as if it comes from the target star'}[s]


def short_status(t):
    return {'on_target': 'On the target star', 'cannot_tell': 'Cannot tell', 'not_on_target': 'Not on the target star'}[t['verdict']['status']]


def page(d):
    T = d['targets']
    names = list(T)
    a, b = T[names[0]], T[names[1]]
    checked = date_long(d['data_checked'])
    def arch_status(t):
        ar = t['archive']
        flags = [f for f, k in [('not transit-like', 'koi_fpflag_nt'), ('stellar eclipse', 'koi_fpflag_ss'), ('centroid offset', 'koi_fpflag_co'), ('ephemeris match', 'koi_fpflag_ec')] if ar[k] == '1']
        return f"{ar['koi_disposition'].capitalize()}; " + ('flags: ' + ', '.join(flags) if flags else 'no false-positive flags')
    def per_target_line(n, t, first=False):
        lc, px = t['lightcurve'], t['pixels']
        unit = 'parts per million (ppm; 1,000 ppm is 0.1%)' if first else 'ppm'
        if not px.get('usable'):
            return f'<strong>{n}</strong>: the pixel test could not be run.'
        worst = max(px['offset_sigma'], px['chi2_sigma'])
        edge = f"; {worst:.1f} by a second measure" if t['verdict']['status'] == 'on_target' and worst >= 2.5 else ''
        return (f"<strong>{n}</strong> dips by {lc['depth']:,.0f} ± {lc['error']:,.0f} {unit}, NASA says {lc['archive_depth']:,.0f}. "
                f"The dimming sits {px['radius_arcsec']:.1f} arcseconds from the star ({px['offset_sigma']:.1f} standard errors{edge}), and {status_text(t)}.")
    def sec(t):
        lc = t['lightcurve']
        return next((s for s in lc['secondary']
                     if math.isclose(s['duration_hours'], lc['duration_hours'])), None)
    def row_limit(t):
        s = sec(t)
        return f"{s['upper_3sigma']:,.0f} ppm" if s else 'Not measured'
    def row_scan(t, scatter=False):
        scan = t['lightcurve']['secondary_scan']
        if scatter:
            value = scan['robust_z_scatter']
            return f"{value:.2f}" if value is not None else 'Not measured'
        return (f"{scan['max_z']:.1f}σ at phase {scan['max_z_phase']:.2f}"
                if scan['max_z'] is not None else 'Not measured')
    def row_secondary(t):
        s = sec(t)
        if s is None:
            return 'Not measured'
        return f"{n0(s['depth'])} ± {n0(s['error'])} ppm ({s['z']:.1f}σ)".replace('(-', '(−')
    def row_neighbors(t):
        ns = t['pixels']['neighbors']
        return f"{len(ns)} tested; each fits worse by Δχ² ≥ {min(x['delta_chi2'] for x in ns):,.0f}"
    rows = [
        ['NASA status', e(arch_status(a)), e(arch_status(b))],
        ['Orbit', f"{a['lightcurve']['period_days']:.1f} days", f"{b['lightcurve']['period_days']:.1f} days"],
        ['Dip depth, NASA', f"{a['lightcurve']['archive_depth']:,.0f} ppm", f"{b['lightcurve']['archive_depth']:,.0f} ppm"],
        ['Dip depth, ours', f"{a['lightcurve']['depth']:,.0f} ± {a['lightcurve']['error']:,.0f} ppm", f"{b['lightcurve']['depth']:,.0f} ± {b['lightcurve']['error']:,.0f} ppm"],
        ['Transits used', f"{a['lightcurve']['n_events']}", f"{b['lightcurve']['n_events']}"],
        ['Odd and even transits differ by', f"{a['lightcurve']['odd_even_sigma']:.1f}σ", f"{b['lightcurve']['odd_even_sigma']:.1f}σ"],
        ['Dip half an orbit later', row_secondary(a), row_secondary(b)],
        ['Dimming from the star', f"{a['pixels']['radius_arcsec']:.2f}″ ({a['pixels']['offset_sigma']:.1f}σ)", f"{b['pixels']['radius_arcsec']:.2f}″ ({b['pixels']['offset_sigma']:.1f}σ)"],
        ['Gaia neighbors', row_neighbors(a), row_neighbors(b)],
        ['Result', f"<strong>{e(short_status(a))}</strong>", f"<strong>{e(short_status(b))}</strong>"],
    ]
    # per-quarter pixel tables
    def quarter_table(t):
        return table(['Quarter', 'Dip depth (ppm)', 'Dimming east, north of star (″)', 'Fit quality (χ²/dof)'],
                     [[q['quarter'], f"{q['depth']:,.0f} ± {q['depth_err']:,.0f}", f"{sg(q['east'])}, {sg(q['north'])}", f"{q['chi2_dof']:.2f}"] for q in t['pixels']['per_quarter']])
    def neighbor_table(t):
        return table(['Gaia source', 'G mag', 'Distance (″)', 'In aperture', 'Worse fit by Δχ²'],
                     [[x['source_id'], f"{x['g_mag']:.1f}", f"{x['separation_arcsec']:.1f}", f"{x['quarters_in_aperture']} of {t['pixels']['usable_quarters']} quarters", f"{x['delta_chi2']:,.0f}"] for x in t['pixels']['neighbors']])
    def events_table(t):
        lc = t['lightcurve']
        return table(['Transit', 'Quarter', 'Depth (ppm)'], [[ev['cycle'] + 1, ev['quarter'], f"{ev['depth']:,.0f} ± {ev['error']:,.0f}"] for ev in lc['events']])
    def archive_rows():
        out = []
        for n, t in T.items():
            ar, dv, px = t['archive'], t['dv'], t['pixels']
            vt = px['vs_target_position']
            out.append([n, f"{float(ar['koi_dicco_msky']):.2f} ± {float(ar['koi_dicco_msky_err']):.2f}″", f"{float(ar['koi_dikco_msky']):.2f} ± {float(ar['koi_dikco_msky_err']):.2f}″",
                        f"{px['radius_arcsec']:.2f}″ ± about {max(px['sigma_east'], px['sigma_north']):.2f}″ (from the reference star)<br>{vt['radius_arcsec']:.2f}″ (from the catalog position)",
                        f"{dv['diff_image_quality_counts']}"])
        return table(['Target', 'NASA: from out-of-transit centroid', 'NASA: from catalog position', 'Ours', 'NASA usable difference images'], out)
    def fail_items():
        items = []
        for n, t in T.items():
            px, lc = t['pixels'], t['lightcurve']
            if px['skipped_events']:
                items.append(f"{n}: {px['skipped_events']} predicted transit(s) had no usable baseline within one day (quarter {', '.join(str(s['quarter']) for s in px['skipped'])}), so {px['usable_quarters']} of {px['usable_quarters'] + px['skipped_events']} were used in the pixel test.")
            items.append(f"{n}: the position scatter between single quarters is {px['per_quarter_rms_arcsec']:.1f} arcseconds (rms about the reference star); the joint fit has error bars of {px['sigma_east']:.2f} and {px['sigma_north']:.2f} arcseconds.")
            ps = px['per_quarter'][0]['stamp']
            items.append(f"{n}: difference-image stamps are only {ps[0]} by {ps[1]} pixels, so neighbors beyond the stamp are tested only through the faint outer wings of their images.")
        items.append(f"The phase scan uses {a['lightcurve']['secondary_scan']['phases']} phases, not the 2,001 used on the K07833.01 page, because the frozen inputs have to stay small.")
        items.append('The position fit assumes one star in the reference image. Where a bright neighbor shares the aperture, the reference position moves and every offset moves with it.')
        return items
    def conflict_text():
        parts = []
        for n, t in T.items():
            if t['verdict']['status'] == 'cannot_tell':
                parts.append(f"{n}: " + '; '.join(t['verdict']['unclear']) + '.')
        return ' '.join(parts)
    desc = f"Kepler light curves and pixel images for K02770.01 and K03508.01: does the dimming come from the target star?"
    cannot = [n for n, t in T.items() if t['verdict']['status'] == 'cannot_tell']
    unclear_para = (f"<p>{e(conflict_text())} These reasons keep the page from calling the dimming on-target" + (', although our own fit shows no significant offset.' if all(T[n]['pixels'].get('offset_sigma', 9) < 3 for n in cannot) else '.') + '</p>') if cannot else ''
    lc_a, lc_b = a['lightcurve'], b['lightcurve']
    body = f'''<p class="category">Space · Planet candidates</p>
<h2>{e(d['title'])}</h2>
<p>The Kepler space telescope looked for planets by watching for a star to dim briefly as something crossed in front of it. That dip is a transit. Here we ask whether the dimming of two NASA-listed candidates really comes from the star Kepler was watching, using the light-curve test and the pixel test (which asks where on the detector the missing light came from). {per_target_line(names[0], a, True)} {per_target_line(names[1], b)}</p>
<figure><picture><source media="(max-width:600px)" srcset="assets/kepler-two-more-mobile.svg"><img src="assets/kepler-two-more.svg" width="720" height="420" alt="Folded light curves of K02770.01 and K03508.01 with the measured dip depth, and the distance of the fitted dimming source from the target star, NASA's offset and nearby Gaia stars."></picture><figcaption>Dips are averaged by the hour across all transits after removing each transit’s slow baseline. Bars are statistical errors only.</figcaption></figure>
<p><strong>New check.</strong> <a href="kepler.html">The earlier page</a> ran two tests on one candidate, K07833.01. The light-curve test measures the dip again from NASA’s public Kepler files and compares odd and even transits and the time half an orbit later, when a second star eclipsing the first would dim it again. The pixel test subtracts images taken during the dip from images taken just before and after, and fits where on the detector the missing light came from. Here we ran the same code, unchanged, on two more candidates. NASA lists each as a Kepler Object of Interest (KOI): a star with a repeating dip that the pipeline flagged for follow-up. The only inputs changed were each star’s period, start time, dip duration and files. If the method failed on a target, we report that.</p>
<p>These two were picked from a short list of ideas on 20 December 2026, not from a search of all candidates. Both have long orbits ({a['lightcurve']['period_days']:.0f} and {b['lightcurve']['period_days']:.0f} days, against 173 for K07833.01) and neither has a false-positive flag in NASA’s table. This is a method test, not a discovery.</p>
{table(['Measure', names[0], names[1]], rows)}
{unclear_para}
<p><strong>What this does not show.</strong> It does not confirm either object as a planet. A dimming that sits on the target star can still be a faint second star that orbits it and eclipses it, and Kepler pixels cannot separate two stars closer than about an arcsecond. The tests use public pipeline data and a simple box-shaped dip, so our depths are not the same as NASA’s fitted depths. A neighbor outside the downloaded pixels is tested only weakly.</p>
<details><summary>Where the reused method fell short</summary><ul>{''.join(f'<li>{e(x)}</li>' for x in fail_items())}</ul></details>
<details><summary>Transit-by-transit and quarter-by-quarter tables</summary>
<h3>{names[0]}</h3>{events_table(a)}{quarter_table(a)}{neighbor_table(a)}
<h3>{names[1]}</h3>{events_table(b)}{quarter_table(b)}{neighbor_table(b)}</details>
<details><summary>Odd/even, half-orbit and baseline checks</summary>{table(['Check', names[0], names[1]], [
        ['Odd transits (1st, 3rd, …)', f"{lc_a['odd']['depth']:,.0f} ± {lc_a['odd']['error']:,.0f} ppm ({lc_a['odd']['events']} transits)", f"{lc_b['odd']['depth']:,.0f} ± {lc_b['odd']['error']:,.0f} ppm ({lc_b['odd']['events']} transits)"],
        ['Even transits (2nd, 4th, …)', f"{lc_a['even']['depth']:,.0f} ± {lc_a['even']['error']:,.0f} ppm ({lc_a['even']['events']} transits)", f"{lc_b['even']['depth']:,.0f} ± {lc_b['even']['error']:,.0f} ppm ({lc_b['even']['events']} transits)"],
        ['NASA’s odd/even figure', f"{a['dv']['odd_even_sigma']}σ", f"{b['dv']['odd_even_sigma']}σ"],
        ['Upper limit, equal-length dip at half orbit', row_limit(a), row_limit(b)],
        ['Strongest dip in the phase scan', row_scan(a), row_scan(b)],
        ['Scan scatter (1.0 = pure noise)', row_scan(a, True), row_scan(b, True)],
        ['Depth, other baselines', ', '.join(f"{c['depth']:,.0f}" for c in lc_a['baseline_checks']) + ' ppm', ', '.join(f"{c['depth']:,.0f}" for c in lc_b['baseline_checks']) + ' ppm'],
        ['Depth vs NASA', f"{lc_a['depth_vs_archive_sigma']:+.1f}σ ({lc_a['depth_ratio_to_archive']:.0%})", f"{lc_b['depth_vs_archive_sigma']:+.1f}σ ({lc_b['depth_ratio_to_archive']:.0%})"],
    ])}<p>Odd and even are counted from the first listed transit. “Dip half an orbit later” is a box fit at phase 0.5 with a duration equal to the transit. A dip at that time would suggest two similar stars eclipsing each other. The phase scan repeats the fit at {lc_a['secondary_scan']['phases']} other phases to show how large noise-only dips are for this star.</p></details>
<details><summary>Position tests and NASA’s own centroid figures</summary><p>NASA’s tables give two offsets for each candidate. One compares the dimming with the star’s average light at the same time (the out-of-transit centroid). The other compares it with the star’s catalog position. Fake sources injected at three known positions are recovered to within {max(1e-4, a['pixels']['injection_max_error_arcsec'], b['pixels']['injection_max_error_arcsec']):.4f} arcseconds, so the code maps pixels to sky correctly. This does not test the telescope’s calibration.</p>{archive_rows()}
<p>Position errors: the larger of a block bootstrap ({a['pixels']['bootstrap_resamples']} resamples) and leave-one-quarter-out scatter, for each axis. Significance is the offset divided by those errors, combined in quadrature. The rise in χ² when the dimming is forced onto the star gives a second figure for the same offset: {a['pixels']['chi2_sigma']:.1f}σ for {names[0]} and {b['pixels']['chi2_sigma']:.1f}σ for {names[1]}. It assumes independent noise and is the less cautious figure.</p></details>
<details><summary>Method, rules, sources and limits</summary>
<p>This page was drafted with an AI assistant (Claude). Every figure on it is computed by the reproduction script from the frozen inputs, not typed by hand.</p>
<p>Data: NASA Exoplanet Archive KOI cumulative table (<a href="{ARCHIVE_URL}">table</a>); Kepler long-cadence light curves and target-pixel files from <a href="https://archive.stsci.edu/pub/kepler/lightcurves/">MAST</a> ({a['files']} files for {names[0]}, {b['files']} for {names[1]}); Kepler pixel-response calibration files; NASA’s Data Validation summary reports for each star; Gaia DR3 stars within 40 arcseconds from the <a href="https://gea.esac.esa.int/archive/">ESA archive</a>, moved from 2016.0 to about 2011.5. In all, {d['manifest_files']} downloaded files, {d['manifest_bytes'] / 1e6:,.0f} MB, listed with addresses and SHA-256 checksums in <code>data/evidence/kepler-two-more/manifest.json</code>.</p>
<p>Method: only quality-zero cadences; a local cubic baseline within one day of each transit plus a box dip of NASA’s duration; fixed NASA period and start time. Pixel test: baseline fit to every pixel, a difference image, a calibrated pixel-response fit, and one shared sky position with a separate amplitude for each quarter. Gaia neighbors are fitted at their fixed positions with the same free amplitudes. The freeze step executes the source of <code>kepler_pixels.py</code> and <code>kepler_results.py</code> from the K07833.01 page with only the constants replaced; the default rebuild redoes the light-curve numbers in standard-library Python and checks them against that NumPy code (largest difference below {max(1e-4, a['lightcurve']['max_difference_from_numpy_ppm'], b['lightcurve']['max_difference_from_numpy_ppm']):.4f} ppm). Position fits, bootstraps and Gaia neighbor fits come from the freeze step and are stored with their errors.</p>
<p>Result rules, set in the script: the dip counts as recovered if it is at least 7.1σ (the Kepler search threshold) in at least four transits and positive in at least three-quarters of them. “Not on the target” if odd and even depths differ by 3σ or more, a half-orbit dip reaches 4σ, the dimming sits 3σ or more from the star, or the implied size is above 15 Earth radii. “Cannot tell” if the recovered depth differs from NASA’s by 3σ or more, fewer than three quarters give images, a Gaia neighbor fits within Δχ² of 25 of the target, NASA’s own out-of-transit offset is 3σ or more, or fewer than half of NASA’s difference images were usable. Otherwise “on the target”. The 3σ and 25 lines are conventional round values written into the script after the first run of the pixel fits, not before. Planet-sized size uses radius = √depth × star radius, which ignores limb darkening and dilution.</p>
<p>Limits: all errors are statistical and conditional on the baseline and pixel-response models. The phase scan is coarse. A close companion star is not excluded. For K02770.01, ExoFOP lists two high-resolution imaging observations: Robo-AO (LP600 band), with a listed contrast of 3.0 magnitudes at 3.0 arcseconds, and Lick IRCal (H band), 5.4 magnitudes at 1 arcsecond (<a href="https://exofop.ipac.caltech.edu/tess/target.php?id=KIC%2010917043">ExoFOP, KIC 10917043</a>). Those limits leave room for a fainter or closer companion. NASA’s catalog is itself a model, and the depths are not directly comparable to ours.</p>
<ul><li><a href="data/kepler-two-more.json">All computed results</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/kepler_two_more.py">Reproduction script</a></li><li>NASA’s validation summaries: <a href="https://exoplanetarchive.ipac.caltech.edu/data/KeplerData/{e(a['archive']['koi_datalink_dvs'] if 'koi_datalink_dvs' in a['archive'] else '')}">{names[0]}</a>, <a href="https://exoplanetarchive.ipac.caltech.edu/data/KeplerData/{e(b['archive']['koi_datalink_dvs'] if 'koi_datalink_dvs' in b['archive'] else '')}">{names[1]}</a></li></ul></details>
<p><a href="./">← All investigations</a></p>'''
    head = (f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<title>{e(d["title"])} — Science Sleuth</title>\n<meta name="description" content="{e(desc)}">\n'
            f'<link rel="stylesheet" href="style.css?v=4">\n<style>\n{STYLE}\n</style>\n<link rel="stylesheet" href="navigation.css?v=1"></head>\n<body>\n'
            f'<a class="skip" href="#case">Skip to investigation</a>\n{HEAD_MENU}\n<main id="case" class="case">\n')
    foot = f'\n</main>\n<footer><a href="./">Science Sleuth</a><span>Data checked {checked}</span></footer>\n<script src="navigation.js?v=1"></script></body></html>\n'
    return head + body + foot


def main():
    if '--freeze' in sys.argv:
        freeze()
    d = analyze()
    (DOCS / 'data/kepler-two-more.json').write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    (DOCS / 'assets/kepler-two-more.svg').write_text(chart(d, True))
    (DOCS / 'assets/kepler-two-more-mobile.svg').write_text(chart(d, False))
    (DOCS / 'kepler-two-more.html').write_text(page(d))
    for n, t in d['targets'].items():
        lc, px = t['lightcurve'], t['pixels']
        print(f"{n}: depth {lc['depth']:.0f}±{lc['error']:.0f} ppm (NASA {lc['archive_depth']:.0f}); offset {px['radius_arcsec']:.2f}\" ({px['offset_sigma']:.1f} sigma); {t['verdict']['status']}")


if __name__ == '__main__':
    main()
