#!/usr/bin/env python3
"""Hidden peaks of V745 Sgr and AG Sgr: from star-aligned image stacks to season trends and cycle fits.

  lasco   six-hourly LASCO C3 stacks -> season brightness and trend, daily points
  stereo  STEREO-A HI-1 level-2 images -> trend in each window
  fit     ground surveys + both spacecraft -> cycle length and dates of maximum

The config file is hidden-peaks.json: star positions, comparison stars and STEREO windows.
Brightness from the spacecraft is in each camera's own system. Use timing, not magnitudes.

Commands, in order (run with Python 3.9.6, numpy 1.26.4, scipy 1.13.1, astropy 6.0.1):
  hidden_peaks.py lasco  --config hidden-peaks.json --stacks stacks --results results --out lasco.json
  hidden_peaks.py stereo --config hidden-peaks.json --images hi1 --lists lists --out stereo.json
  hidden_peaks.py fit    --config hidden-peaks.json --lasco lasco.json --stereo stereo.json --ground ground --out fit.json
Add --aavso to the last one to use a local AAVSO export, as the main fits did.

Inputs that are not in this repository:
  stacks/SEASON_real/DAY_BLOCK.npz    star-aligned six-hourly medians (F image, s noise)
  results/det_SEASON_real.npz, zp_SEASON.npy, mask_SEASON.npy    pointing, zero points, pylon mask
  hi1/*_24h1A_br11.fts    STEREO-A HI-1 level 2; lists/tyc_1-4.tsv, hip.tsv    Tycho-2 and Hipparcos
  ground/asas3_KEY.txt, asassn_KEY.json, aavso_KEY.csv    ground surveys
"""
import argparse, collections, csv, datetime as dt, glob, json, os, warnings
from multiprocessing import Pool
import numpy as np
from scipy import ndimage as nd

D2R = np.pi / 180
RMAX = 6.9      # degrees from the Sun; stars further out read too faint
WIDTH = 25      # a maximum this many days or fewer from conjunction counts as hidden


def iso(jd):
    return (dt.datetime(2000, 1, 1, 12) + dt.timedelta(days=float(jd) - 2451545)).strftime('%Y-%m-%d')


def mag(f):
    return 10 - 2.5 * np.log10(f)        # flux 1 = magnitude 10


# ---------- geometry ----------
def unit(ra, de):
    ra, de = np.asarray(ra) * D2R, np.asarray(de) * D2R
    return np.stack([np.cos(de) * np.cos(ra), np.cos(de) * np.sin(ra), np.sin(de)], -1)


def tan(ra, de, r0, d0):
    ra, de, r0, d0 = [np.asarray(v) * D2R for v in (ra, de, r0, d0)]
    c = np.sin(d0) * np.sin(de) + np.cos(d0) * np.cos(de) * np.cos(ra - r0)
    c = np.where(c > .5, c, np.nan)
    return (np.cos(de) * np.sin(ra - r0) / c,
            (np.cos(d0) * np.sin(de) - np.sin(d0) * np.cos(de) * np.cos(ra - r0)) / c)


def untan(xi, et, r0, d0):
    r0, d0 = r0 * D2R, d0 * D2R
    q = np.cos(d0) - et * np.sin(d0)
    return (r0 + np.arctan2(xi, q)) / D2R % 360, np.arctan2(np.sin(d0) + et * np.cos(d0), np.hypot(xi, q)) / D2R


def sky2px(W, ra, de):                   # W = x0, y0, roll, scale, distortion, Sun RA, Sun Dec
    xi, et = tan(ra, de, W[5], W[6])
    x, y = -xi, et
    s = W[3] * (1 + W[4] * (x * x + y * y))
    c, n = np.cos(W[2]), np.sin(W[2])
    return float(W[0] + s * (x * c - y * n)), float(W[1] + s * (x * n + y * c))


def flat_terms(x, y):                    # vignetting terms multiplied by the season zero-point vector
    u, v = (x - 518.) / 500, (y - 532.) / 500
    r = np.hypot(u, v)
    return np.array([1., r, r**2, r**3, r**4, u, v])


# ---------- LASCO ----------
def cubic(F, x, y):
    j, i = max(0, int(round(y)) - 12), max(0, int(round(x)) - 12)
    box = F[j:int(round(y)) + 13, i:int(round(x)) + 13].astype(np.float32)
    return float(nd.map_coordinates(box, [[y - j], [x - i]], order=3)[0])


def read_season(job):
    season, stars, stacks, results = job
    d = np.load(f'{results}/det_{season}_real.npz')
    z = np.load(f'{results}/zp_{season}.npy')[:7]
    M = np.load(f'{results}/mask_{season}.npy')
    out = []
    for W, day, blk, jd in zip(d['W'], d['day'], d['blk'], d['jd']):
        g = None
        for q, (ra, de) in enumerate(stars):
            s = float(np.degrees(np.arccos(np.clip((unit(ra, de) * unit(W[5], W[6])).sum(-1), -1, 1))))
            if not 2 < s < RMAX:
                continue
            x, y = sky2px(W, ra, de)
            if not (12 < x < 1011 and 12 < y < 1011):
                continue
            i, j = int(round(x)), int(round(y))
            if not M[j - 2:j + 3, i - 2:i + 3].all():
                continue
            if g is None:
                g = np.load(f'{stacks}/{season}_real/{day}_{blk}.npz')
            c = 10 ** (-.4 * float(flat_terms(x, y) @ z) + 4)
            out.append((q, jd, cubic(g['F'], x, y) * c, float(g['s'][j // 4, i // 4]) * c))
    return season, np.array(out).reshape(-1, 4)


def season_row(season, A):
    T = A[A[:, 0] == 0]                  # star 0 is the target, the rest are comparison stars
    if len(T) < 10:
        return None
    dev, comps = collections.defaultdict(list), []
    for q in np.unique(A[A[:, 0] > 0][:, 0]):
        a = A[A[:, 0] == q]
        if len(a) < 20 or np.median(a[:, 2]) <= 0:
            continue
        m = mag(np.clip(a[:, 2], .05, None))
        m = m - np.median(m)
        comps.append((a[:, 1], m))
        for j, v in zip(a[:, 1], m):
            dev[round(j, 2)].append(v)
    jd = T[:, 1]
    cor = np.array([np.median(dev[round(j, 2)]) if len(dev[round(j, 2)]) >= 3 else 0. for j in jd])
    f, e = T[:, 2] * 10 ** (.4 * cor), np.clip(T[:, 3], .01, None)
    if not np.isfinite(np.median(f)) or np.median(f) <= 0:
        return None
    x = jd - jd.mean()
    slope = -1.0857 * np.polyfit(x, f / np.median(f), 1)[0]
    cs = [np.polyfit(a - a.mean(), m - np.array([np.median(dev[round(b, 2)]) for b in a]), 1)[0] for a, m in comps]
    es = np.hypot(1.4826 * np.median(abs(cs - np.median(cs))) if cs else np.nan,
                  1.0857 * np.median(e) / np.median(f) / np.sqrt((x**2).sum()))
    daily = []
    for d in np.unique(np.floor(jd)):
        k = np.floor(jd) == d
        ff = np.median(f[k])
        ee = max(1.253 * np.median(e[k]) / k.sum()**.5, .015 * abs(ff))
        if ff > 2 * ee:
            daily.append([round(jd[k].mean(), 2), round(mag(ff), 2), round(1.0857 * ee / ff, 2)])
    err = 1.0857 * 1.253 * 1.4826 * np.median(abs(f - np.median(f))) / np.median(f) / len(f)**.5
    r = lambda v, n: round(float(v), n) if np.isfinite(v) else None
    return dict(season=int(season), first=iso(jd.min()), last=iso(jd.max()), jd_mid=round(jd.mean(), 2),
                points=len(T), mag=r(mag(np.median(f)), 2), mag_err=r(err, 2), slope=r(slope, 4), slope_err=r(es, 4),
                comparison_stars=len(comps), daily=daily)


def lasco(a, cfg):
    seasons = sorted(int(os.path.basename(p)[4:8]) for p in glob.glob(f'{a.results}/det_*_real.npz'))
    out = {}
    for name, s in cfg['stars'].items():
        if 'comparison' not in s:
            continue
        stars = [(s['ra'], s['dec'])] + [tuple(c[:2]) for c in s['comparison']]
        with Pool(a.jobs) as p:
            R = p.map(read_season, [(y, stars, a.stacks, a.results) for y in seasons])
        out[name] = [r for r in (season_row(y, A) for y, A in R) if r]
    return out


# ---------- STEREO ----------
N, PIX = 75, 70.                         # cut-out half-width and pixel size (arcsec)
yy, xx = np.mgrid[:2 * N + 1, :2 * N + 1]
gauss = lambda a, b: np.exp(-((xx - a)**2 + (yy - b)**2) / 2)


def tycho(path):                         # RA, Dec, V, B-V from tab-separated Tycho-2 and Hipparcos lists
    def rd(f, k):
        out = []
        for l in open(f):
            p = l.rstrip('\n').split('\t')
            try:
                r, d, v = map(float, p[:3])
            except ValueError:
                continue
            try:
                bv = float(p[3]) * 1.15 if k else float(p[3]) - v
            except (ValueError, IndexError):
                bv = .8
            out.append((r, d, v, bv))
        return np.array(out)
    from scipy.spatial import cKDTree
    T = np.vstack([rd(f'{path}/tyc_{i}.tsv', 0) for i in (1, 2, 3, 4)])
    H = rd(f'{path}/hip.tsv', 1)
    d, _ = cKDTree(unit(T[:, 0], T[:, 1])).query(unit(H[:, 0], H[:, 1]))
    return np.vstack([T, H[d > 20 / 206265]])


def cutout(job):
    from astropy.io import fits
    from astropy.wcs import WCS
    warnings.filterwarnings('ignore')     # harmless header notes
    f, ra, de, Q = job
    g = np.arange(-N, N + 1) * PIX / 206265
    X, E = np.meshgrid(-g, g)
    h = fits.open(f)[0]
    x, y = WCS(h.header, key='A').all_world2pix(*untan(X, E, ra, de), 0)
    if not (20 < x[N, N] < 1003 and 20 < y[N, N] < 1003):
        return None
    z = np.nan_to_num(nd.map_coordinates(np.where(np.isfinite(h.data), h.data, 0).astype(float), [y, x], order=1, cval=np.nan))
    off = (x < 4) | (x > 1019) | (y < 4) | (y > 1019)
    z[off] = 0
    z = z - nd.median_filter(z, 21)
    q, c = np.clip(z, -1e9, np.percentile(z, 99.5)), np.clip(Q, 0, np.percentile(Q, 99.5))
    F = np.real(np.fft.ifft2(np.fft.fft2(q - q.mean()) * np.conj(np.fft.fft2(c - c.mean()))))
    F = np.fft.fftshift(F)[N - 4:N + 5, N - 4:N + 5]
    j = np.unravel_index(F.argmax(), F.shape)
    dy, dx = float(j[0] - 4), float(j[1] - 4)
    if 0 < j[0] < 8 and 0 < j[1] < 8:
        a, b, c, d = F[j[0] + 1, j[1]], F[j[0] - 1, j[1]], F[j[0], j[1] + 1], F[j[0], j[1] - 1]
        dy, dx = dy + (a - b) / 2 / (2 * F[j] - a - b), dx + (c - d) / 2 / (2 * F[j] - c - d)
    z[off] = np.nan
    return os.path.basename(f)[:8], nd.shift(z, (-dy, -dx), order=1, cval=np.nan)


def stereo_window(ra, de, files, C, jobs):
    xi, et = tan(C[:, 0], C[:, 1], ra, de)
    cx, cy = -xi * 206265 / PIX + N, et * 206265 / PIX + N
    k = (cx > 3) & (cx < 2 * N - 3) & (cy > 3) & (cy < 2 * N - 3) & (C[:, 2] < 11.5)
    cx, cy, m = cx[k], cy[k], (C[:, 2] - .45 * C[:, 3])[k]
    Q = sum(min(10 ** (-.4 * (v - 9)), 40) * gauss(a, b) for a, b, v in zip(cx, cy, m) if v < 9)
    days = collections.defaultdict(list)
    with Pool(jobs) as p:
        for r in p.map(cutout, [(f, ra, de, Q) for f in files]):
            if r:
                days[r[0]].append(r[1])

    def phot(im, a, b, skip):            # star, its neighbours and a level fitted together
        w = (np.hypot(xx - a, yy - b) < 4.5) & np.isfinite(im)
        if w.sum() < 45:
            return np.nan
        d = np.hypot(cx - a, cy - b)
        near = [i for i in np.where((d < 7) & (m < 9.8))[0] if i != skip and d[i] > 1.2]
        G = [gauss(p, q)[w] for p, q in [(a, b)] + [(cx[i], cy[i]) for i in near]] + [np.ones(w.sum())]
        return np.linalg.lstsq(np.stack(G, 1), im[w], rcond=None)[0][0]
    r = np.hypot(cx - N, cy - N)
    me = int(np.argmin(r)) if r.min() < 1.2 else -1
    idx = np.arange(len(cx))
    ref = [i for i in idx if 5.5 < m[i] < 8.3 and i != me and r[i] < 65 and
           not ((np.hypot(cx - cx[i], cy - cy[i]) < 3.5) & (idx != i) & (m < m[i] + 1.8)).any()]
    names, T, K = sorted(days), [], []
    for d in names:
        im = np.nanmedian(days[d], 0)
        T.append(phot(im, N, N, me))
        K.append([phot(im, cx[i], cy[i], i) for i in ref])
    T, K = np.array(T), np.array(K)
    K[K <= 0] = np.nan
    M = -2.5 * np.log10(K)
    ok = np.isfinite(M).sum(0) > .7 * len(names)
    M, mz = M[:, ok], m[ref][ok]
    dv = M - np.nanmedian(M, 0)
    sd = np.nanstd(dv - np.nanmedian(dv, 1)[:, None], 0)
    good = sd < 2 * np.nanmedian(sd)
    zp = np.nanmedian(M[:, good] - mz[good], 1)
    day = [dt.date(int(d[:4]), int(d[4:6]), int(d[6:])).toordinal() for d in names]
    chk, t = M[:, good] - zp[:, None], np.array(day) - day[0]     # elapsed days, so a missing day does not steepen a trend
    sl = [np.polyfit(t[np.isfinite(c)], c[np.isfinite(c)], 1)[0] for c in chk.T]
    mt = -2.5 * np.log10(T) - zp
    o = np.isfinite(mt)
    near = [s for s, v in zip(sl, np.nanmedian(chk, 0)) if abs(v - np.nanmedian(mt)) < 1]
    D = [f'{d[:4]}-{d[4:6]}-{d[6:]}' for d in names]
    return dict(first=D[0], last=D[-1], days=len(D), mean_mag=round(float(mt[o].mean()), 2),
                slope=round(float(np.polyfit(t[o], mt[o], 1)[0]), 4), slope_err=round(float(np.std(near or sl)), 4),
                steady_stars=int(good.sum()), daily=[[d, round(float(v), 2)] for d, v in zip(D, mt)])


def stereo(a, cfg):
    C, out = tycho(a.lists), {}
    for name, s in cfg['stars'].items():
        for w in s['stereo_windows']:
            lo, hi = [v.replace('-', '') for v in w]
            files = [f for f in sorted(glob.glob(f'{a.images}/*24h1A_br11.fts')) if lo <= os.path.basename(f)[:8] <= hi]
            out.setdefault(name, []).append(stereo_window(s['ra'], s['dec'], files, C, a.jobs))
    return out


# ---------- cycle fits ----------
VERSIONS = [('all data', 1, 1, 1, 0), ('no trends', 1, 0, 0, 0), ('no season brightness', 0, 1, 1, 0),
            ('ground only', 0, 0, 0, 0), ('all data, changing period', 1, 1, 1, 1)]


def ground(a, key):
    out = []
    for l in open(f'{a.ground}/asas3_{key}.txt'):
        p = l.split()
        try:
            if l[0] != '#' and p[11] in 'AB' and float(p[1]) < 20:
                out.append((0, float(p[0]) + 2450000, float(p[1])))
        except (IndexError, ValueError):
            pass
    out += [(1, q['hjd'], float(q['mag'])) for q in json.load(open(f'{a.ground}/asassn_{key}.json'))['results']
            if q['mag'] and float(q['mag_err'] or 9) < .3]
    f = f'{a.ground}/aavso_{key}.csv'     # not redistributed; get it from the AAVSO
    if a.aavso and os.path.exists(f):
        out += [(2, float(r['jd']), float(r['visual_mag_as_shown'])) for r in csv.DictReader(open(f))
                if r['visual_mag_as_shown'][0] != '<' and float(r['jd']) > 2456700]
    A = np.array(out)
    k = np.unique(np.c_[A[:, 0], np.floor(A[:, 1] / 10)], axis=0, return_inverse=True)[1].ravel()
    n = k.max() + 1                       # one median point per survey per ten days
    return (np.array([A[k == i, 1].mean() for i in range(n)]), np.array([np.median(A[k == i, 2]) for i in range(n)]),
            {s: int((A[:, 0] == i).sum()) for i, s in enumerate(('ASAS-3', 'ASAS-SN', 'AAVSO'))})


def fit(a, cfg):
    L, S, out = json.load(open(a.lasco)), json.load(open(a.stereo)), {}
    REF, sV, sC = 2455000, .5, .35
    for name, s in cfg['stars'].items():
        if 'comparison' not in s:
            continue
        t, m, count = ground(a, s['ground_key'])
        R = [r for r in L[name] if r['mag'] < 12.3 and r['slope_err'] is not None]
        jd, lv, sl, es = np.array([[r[k] for k in ('jd_mid', 'mag', 'slope', 'slope_err')] for r in R], float).T
        mid = lambda w: np.mean([dt.date.fromisoformat(w[k]).toordinal() + 1721425. for k in ('first', 'last')])
        hj, hs, he = np.array([[mid(w), w['slope'], np.hypot(w['slope_err'], .006)] for w in S[name]]).T
        arg = lambda x, P, h: 2 * np.pi * h * (x - REF) / P
        H = lambda x, P: np.column_stack([q(arg(x, P, h)) for h in (1, 2, 3) for q in (np.cos, np.sin)])
        dH = lambda x, P: np.column_stack([v for h in (1, 2, 3) for v in (-2 * np.pi * h / P * np.sin(arg(x, P, h)),
                                                                         2 * np.pi * h / P * np.cos(arg(x, P, h)))])

        def solve(P, k, qd, lev, tr, hi):
            ph = lambda x: x - qd * (x - REF)**2 / (2 * P)
            A, y = [np.c_[np.ones(len(t)), np.zeros(len(t)), H(ph(t), P)] / sV], [m / sV]
            if lev:
                A.append(np.c_[np.zeros(len(jd)), np.ones(len(jd)), k * H(ph(jd), P)] / sC)
                y.append(lv / sC)
            for on, x, v, e in ((tr, jd, sl, np.hypot(es, .01)), (hi, hj, hs, he)):
                if on:
                    A.append(np.c_[np.zeros((len(x), 2)), k * dH(ph(x), P)] / e[:, None])
                    y.append(v / e)
            A, y = np.vstack(A), np.concatenate(y)
            c = np.linalg.lstsq(A, y, rcond=None)[0]
            return ((y - A @ c)**2).sum(), c, len(y)
        rows = []
        for label, lev, tr, hi, pd in VERSIONS:
            best = min(((solve(P, k, qd, lev, tr, hi)[0], P, k, qd) for P in np.arange(348, 386, .5)
                        for k in ((.6, .8, 1., 1.3, 1.6) if lev or tr else (1.,))
                        for qd in (np.arange(-1.5e-3, 1.51e-3, 1.5e-4) if pd else (0.,))), key=lambda q: q[0])
            chi, P, k, qd = best
            _, c, n = solve(P, k, qd, lev, tr, hi)
            x = np.arange(0, P, .25)
            x0 = x[(H(x + REF, P) @ c[2:]).argmin()]
            jj = np.arange(2450000, 2461750, .5)
            u = (jj - REF) - qd * (jj - REF)**2 / (2 * P)
            T = [float(np.interp(x0 + i * P, u, jj)) for i in range(-14, 19) if u[0] < x0 + i * P < u[-1]]
            off = lambda T: min(((dt.date.fromisoformat(iso(T)) - dt.date.fromisoformat(f'{y}-{s["conjunction"]}')).days
                                 for y in range(int(iso(T)[:4]) - 1, int(iso(T)[:4]) + 2)), key=abs)
            hx = hj - qd * (hj - REF)**2 / (2 * P)
            want = k * dH(hx, P) @ c[2:]
            miss = np.abs(hs - want) / he
            rows.append(dict(label=label, period=float(P), period_change=float(round(qd, 6)), scale=k, chi2=round(chi), n=n,
                             epoch=round(REF + float(x0), 1),
                             stereo_expected_slope=[round(float(v), 3) for v in want], stereo_misfit_sigma=[round(float(v), 1) for v in miss],
                             ruled_out=bool(miss.max() > 4), maxima=[[iso(v), off(v)] for v in T]))
        hid = lambda r: [d for d, o in r['maxima'] if abs(o) <= WIDTH]
        for r in rows:
            r['hidden'] = len(hid(r))
        keep = [r for r in rows if not r['ruled_out']]
        near = lambda d, r: any(abs((dt.date.fromisoformat(d) - dt.date.fromisoformat(e)).days) < 60 for e in hid(r))
        out[name] = dict(ground_points=count, versions=rows,
                         hidden_in_all_surviving=[d for d in hid(keep[0]) if all(near(d, r) for r in keep)])
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('step', choices=('lasco', 'stereo', 'fit'))
    p.add_argument('--config', default='hidden-peaks.json')
    p.add_argument('--out', required=True)
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--aavso', action='store_true', help='also use a local AAVSO export')
    for q in ('stacks', 'results', 'images', 'lists', 'ground', 'lasco', 'stereo'):
        p.add_argument('--' + q)
    a = p.parse_args()
    np.seterr(all='ignore')
    json.dump({'lasco': lasco, 'stereo': stereo, 'fit': fit}[a.step](a, json.load(open(a.config))), open(a.out, 'w'))
