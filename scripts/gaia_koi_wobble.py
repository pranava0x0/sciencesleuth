"""Does Gaia DR4 see the wobble of stars that host long-period Kepler giant-planet candidates?

A transit fixes the period, the phase and (nearly) the edge-on tilt of the orbit, so the star's
reflex motion along Gaia's scan direction is linear in two unknowns:

    offset = (A sin(theta) + B cos(theta)) * sin(2 pi (t - t_transit) / P)

fitted together with position, proper motion and parallax. The amplitude sqrt(A^2 + B^2) gives the
mass of an unseen companion, or an upper limit on it. A circular orbit is assumed; a second fit
frees the phase.

Needs NumPy and SciPy (requirements-kepler.txt). Reads data/evidence/gaia-koi-wobble/normal_points.json
(built by scripts/gaia_koi_wobble_fetch.py) and writes docs/data/gaia-koi-wobble.json.

    python3 scripts/gaia_koi_wobble.py

A mass limit here assumes the transit ephemeris is right, the companion is dark and the orbit is
close to circular. It does not confirm any candidate as a planet.
"""
import datetime
import json
import math
from pathlib import Path

import numpy as np
from scipy import optimize, stats

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence/gaia-koi-wobble/normal_points.json'
OUT = ROOT / 'docs/data/gaia-koi-wobble.json'
STAR_PARAMS = ROOT / 'data/evidence/gaia-koi-wobble/gaia_star_parameters.json'

BKJD0 = 2454833.0            # Kepler times are BJD minus this
GAIA0 = 2455197.5            # Gaia epoch times are days since J2010.0 (TCB)
REF_DAY = (2017.5 - 2010.0) * 365.25
MJUP = 9.5463e-4             # Jupiter mass in solar masses
ALPHA_FAMILY = 0.01          # chance of any false alarm in the whole sample that we accept
N_TESTS = 2                  # fits per candidate (transit-timed and free-timing) that share that allowance
MIN_TRANSITS = 30
WRONG_DRAWS = 2000           # random wrong periods and phases tried on each star
ORBIT_TABLES = {'nss_two_body_orbit', 'nss_acceleration_astro', 'nss_non_linear_spectro', 'gaia_exoplanet_candidates'}
AU_KM = 1.495978707e8
BOYAJIAN_ID = '2081900940499099136'
# Madurga-Favieres et al. 2026 (MNRAS 550, stag1273): transit time, star mass and allowed period windows;
# 776.1 d is the recurrence proposed by Socas-Navarro 2026 (arXiv:2609.02726).
BOYAJIAN = dict(t0_bjd=2458730.164, mass=1.19, periods=[1029.7, 1035.1, 1301.6, 1345.0, 1368.3, 776.1],
                published_limit_mjup=[3.29, 3.77])


def design(pts, period=None, t0_day=None, free_phase=False):
    t, s, c, pf = pts[:, 0], pts[:, 1], pts[:, 2], pts[:, 3]
    yr = (t - REF_DAY) / 365.25
    cols = [s, c, pf, s * yr, c * yr]
    if period:
        ph = 2 * np.pi * (t - t0_day) / period
        cols += [s * np.sin(ph), c * np.sin(ph)]
        if free_phase:
            cols += [s * np.cos(ph), c * np.cos(ph)]
    return np.column_stack(cols)


def wls(X, y, err):
    w = 1 / err
    beta, *_ = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)
    cov = np.linalg.inv((X * w[:, None]).T @ (X * w[:, None]))
    chi2 = float(np.sum(((y - X @ beta) * w) ** 2))
    return beta, cov, chi2


def jitter_for(X, y, formal):
    """Extra noise (mas), added in quadrature, that brings the reduced chi-squared of the fit to 1."""
    dof = len(y) - X.shape[1]

    def excess(j):
        return wls(X, y, np.hypot(formal, j))[2] - dof
    if excess(0.0) <= 0:
        return 0.0
    hi = 0.05
    while excess(hi) > 0:
        hi *= 2
        if hi > 1e3:
            return hi
    return float(optimize.brentq(excess, 0.0, hi, xtol=1e-6))


def fit(pts, period, t0_day, free_phase=False):
    """Fit one ephemeris to one star. Returns the orbit terms, their covariance, the statistic S and its
    probability under no orbit. Because the noise level is set from the same residuals, S / k is compared
    with an F distribution with k and n - p degrees of freedom (k = 2, or 4 with a free phase), which has
    heavier tails than chi-squared when a star has few visits."""
    y, formal = pts[:, 4], pts[:, 5]
    X = design(pts, period, t0_day, free_phase)
    jit = jitter_for(X, y, formal)
    beta, cov, chi2 = wls(X, y, np.hypot(formal, jit))
    k = 4 if free_phase else 2
    orb, oc = beta[5:], cov[5:, 5:]
    S = float(orb @ np.linalg.solve(oc, orb))
    p_value = float(stats.f.sf(S / k, k, len(y) - X.shape[1]))
    if free_phase:
        amp = float(math.sqrt((orb[0] ** 2 + orb[1] ** 2 + orb[2] ** 2 + orb[3] ** 2)))
    else:
        amp = float(math.hypot(orb[0], orb[1]))
    sigma = float(math.sqrt(np.trace(oc) / k))
    return dict(orbit=[float(v) for v in orb], amp_mas=amp, sigma_mas=sigma, S=S, k=k, p_value=p_value, jitter_mas=jit,
                parallax_mas=float(beta[2]), n=len(y), chi2=chi2)


def quick_S(pts, period, t0_day, jitter, free_phase=False, accel=False):
    """Orbit statistic with the noise level held fixed (fast; used for scans and wrong-ephemeris draws)."""
    X = design(pts, period, t0_day, free_phase)
    if accel:
        yr = (pts[:, 0] - REF_DAY) / 365.25
        X = np.column_stack([X[:, :5], pts[:, 1] * yr ** 2, pts[:, 2] * yr ** 2, X[:, 5:]])
    k = 4 if free_phase else 2
    beta, cov, _ = wls(X, pts[:, 4], np.hypot(pts[:, 5], jitter))
    orb, oc = beta[-k:], cov[-k:, -k:]
    return float(orb @ np.linalg.solve(oc, orb)), orb, oc


def edge_on_shape(t, period, t_conj, ecc, omega):
    """Sky offset of the star (in units of its orbit size) for an edge-on orbit of eccentricity `ecc`
    whose companion crosses in front at t_conj. It is zero at both conjunctions for any eccentricity."""
    nu_c = math.pi / 2 - omega                                   # true anomaly at the transit
    E_c = 2 * math.atan2(math.sqrt(1 - ecc) * math.sin(nu_c / 2), math.sqrt(1 + ecc) * math.cos(nu_c / 2))
    t_peri = t_conj - (E_c - ecc * math.sin(E_c)) * period / (2 * math.pi)
    M = 2 * np.pi * (t - t_peri) / period
    E = M.copy()
    for _ in range(60):
        E = E - (E - ecc * np.sin(E) - M) / (1 - ecc * np.cos(E))
    return (np.cos(E) - ecc) * math.cos(omega) - math.sqrt(1 - ecc ** 2) * np.sin(E) * math.sin(omega)


def eccentric_fit(pts, period, t0_day, jitter):
    """Best edge-on eccentric orbit tied to the transit time: grid over eccentricity and orientation,
    with the size and sky direction fitted linearly. Returns chi-squared and the best values."""
    err = np.hypot(pts[:, 5], jitter)
    base = design(pts)
    best = None
    for ecc in np.arange(0.0, 0.91, 0.05):
        for om in np.radians(np.arange(0, 360, 5)):
            sh = edge_on_shape(pts[:, 0], period, t0_day, float(ecc), float(om))
            X = np.column_stack([base, pts[:, 1] * sh, pts[:, 2] * sh])
            beta, _, chi2 = wls(X, pts[:, 4], err)
            if best is None or chi2 < best[0]:
                best = (chi2, float(ecc), float(np.degrees(om)), float(math.hypot(beta[5], beta[6])))
            if ecc == 0:
                break
    return dict(chi2=best[0], eccentricity=best[1], omega_deg=best[2], size_mas=best[3])


def transit_shape_fit(pts, t, plx, star):
    """Orbit shape required by the transit, then the Gaia fit at that shape.

    A transit's duration fixes the star's density if the orbit is circular. When the density found that way is far above
    the star's real density, the companion must be crossing fast, near the close point of a stretched orbit. The smallest
    eccentricity that works has the close point at the transit (omega = 90 degrees):
    (density_circular / density_star) ** (1/3) = sqrt((1 + e) / (1 - e)).
    `star` holds the Kepler table's circular-orbit a/R and ranges for the star's radius and mass."""
    P, t0, a_r = t['period'], t['t0_day'], star['kepler_table']['koi_dor']
    rho_circ = (a_r / 215.032) ** 3 * (365.25 / P) ** 2          # solar units
    R, M = star['star_radius_rsun'], star['star_mass_msun']

    def at(radius, mass, sign=0.0):
        g2 = (rho_circ / (mass / radius ** 3)) ** (2 / 3)
        ecc = (g2 - 1) / (g2 + 1)
        sh = edge_on_shape(pts[:, 0], P, t0, ecc, math.pi / 2)
        X = np.column_stack([design(pts), pts[:, 1] * sh, pts[:, 2] * sh])
        jit = jitter_for(X, pts[:, 4], pts[:, 5])
        beta, cov, chi2 = wls(X, pts[:, 4], np.hypot(pts[:, 5], jit))
        orb, oc = beta[5:], cov[5:, 5:]
        S = float(orb @ np.linalg.solve(oc, orb))
        size, sigma = float(math.hypot(*orb)), float(math.sqrt(np.trace(oc) / 2))
        m2 = companion_mass(size + sign * sigma, plx, P, mass)
        a1 = (size + sign * sigma) / plx
        K = 2 * math.pi * a1 * AU_KM / (P * 86400 * math.sqrt(1 - ecc ** 2))
        return dict(eccentricity=ecc, S=S, p_value=float(stats.f.sf(S / 2, 2, len(pts) - X.shape[1])), size_mas=size, sigma_mas=sigma,
                    jitter_mas=jit, mass_msun=m2, rv_semi_amplitude_kms=K, star_radius=radius, star_mass=mass)
    best, low, high = at(R['value'], M['value']), at(R['low'], M['low'], -1.0), at(R['high'], M['high'], 1.0)
    best.update(density_circular_solar=rho_circ, density_star_solar=M['value'] / R['value'] ** 3,
                eccentricity_range=[low['eccentricity'], high['eccentricity']], mass_range_msun=[low['mass_msun'], high['mass_msun']],
                rv_range_kms=[low['rv_semi_amplitude_kms'], high['rv_semi_amplitude_kms']],
                companion_radius_rsun=star['kepler_table']['koi_ror'] * R['value'],
                companion_radius_range_rsun=[star['kepler_table']['koi_ror'] * R['low'], star['kepler_table']['koi_ror'] * R['high']],
                kepler_transits_observed=star['kepler_transits_observed'],
                next_transits_utc=[(datetime.datetime(2000, 1, 1, 12) + datetime.timedelta(days=BKJD0 + star['kepler_table']['koi_time0bk'] + k * P - 2451545.0)).strftime('%Y-%m-%d')
                                   for k in range(8, 10)])
    return best


def ellipse_axes(o):
    """Semi-major and semi-minor axes of the sky ellipse traced by the four free-phase terms."""
    A, B, C, D = o
    u, v = A * A + B * B + C * C + D * D, A * D - B * C
    a = math.sqrt((u + math.sqrt(max(u * u - 4 * v * v, 0.0))) / 2)
    return a, (abs(v) / a if a else 0.0)


def wrong_ephemeris_fraction(pts, f, source_id):
    """Share of random wrong periods (150 to 2000 d) and phases that fit this star at least as well."""
    rng = np.random.default_rng(int(source_id) % (2 ** 32))
    draws = [quick_S(pts, rng.uniform(150, 2000), rng.uniform(0, 2000), f['jitter_mas'])[0] for _ in range(WRONG_DRAWS)]
    return float(np.mean(np.array(draws) >= f['S']))


def detail(pts, t, f):
    """Extra checks and chart data for a star whose wobble passes the detection rule."""
    P, t0, jit = t['period'], t['t0_day'], f['jitter_mas']
    A, B = f['orbit']
    S_acc = quick_S(pts, P, t0, jit, accel=True)[0]
    S4, orb4, oc4 = quick_S(pts, P, t0, jit, free_phase=True)
    periods = np.arange(150.0, 2500.0, 2.0)
    scan = [quick_S(pts, p, t0, jit, free_phase=True)[0] for p in periods]
    half = pts[:, 0] < np.median(pts[:, 0])
    halves = [fit(pts[sel], P, t0)['orbit'] for sel in (half, ~half)]
    # Residuals from the five-parameter part of the full fit, divided by how much of the wobble each scan direction sees.
    X = design(pts, P, t0)
    beta = wls(X, pts[:, 4], np.hypot(pts[:, 5], jit))[0]
    resid = pts[:, 4] - X[:, :5] @ beta[:5]
    proj = (A * pts[:, 1] + B * pts[:, 2]) / f['amp_mas']
    keep = np.abs(proj) > 0.5
    phase = ((pts[:, 0] - t0) / P) % 1.0
    points = [[round(float(ph), 4), round(float(r / g), 4), round(float(e / abs(g)), 4)]
              for ph, r, g, e in zip(phase[keep], resid[keep], proj[keep], np.hypot(pts[keep, 5], jit))]
    S4_acc = quick_S(pts, P, t0, jit, free_phase=True, accel=True)[0]
    rng = np.random.default_rng(int(t['source_id']) % (2 ** 32) + 1)
    random_periods = [quick_S(pts, rng.uniform(150, 2000), 0.0, jit, free_phase=True)[0] for _ in range(1000)]
    near = periods[np.array(scan) > max(scan) - 4]
    semi_major, semi_minor = ellipse_axes(orb4)
    err = np.hypot(pts[:, 5], jit)
    chi2_none = wls(design(pts), pts[:, 4], err)[2]
    chi2_free = wls(design(pts, P, t0, True), pts[:, 4], err)[2]
    chi2_circ = wls(X, pts[:, 4], err)[2]
    ecc = eccentric_fit(pts, P, t0, jit)
    size = max(semi_major, ecc['size_mas'] * (1 + ecc['eccentricity'])) if t['fit']['S'] < 0.5 * S4 else f['amp_mas']
    a1 = f['amp_mas'] / f['parallax_mas']
    plx = to_float(t.get('gaia', {}).get('parallax'))
    m_free = companion_mass(semi_major, plx, P, t.get('star_mass_used') or t['star_mass'] or 1.0) if plx else None
    return dict(S_with_acceleration=S_acc, S_free_phase=S4, S_free_phase_with_acceleration=S4_acc,
                random_period_fraction_free=float(np.mean(np.array(random_periods) >= S4)),
                scan_period_range=[float(near.min()), float(near.max())], free_semi_major_mas=semi_major, free_axis_ratio=semi_minor / semi_major if semi_major else None,
                mass_free_mjup=m_free / MJUP if m_free else None,
                chi2=dict(no_orbit=chi2_none, circular_at_transit=chi2_circ, eccentric_at_transit=ecc['chi2'], free_phase=chi2_free, n=len(pts)),
                eccentric=ecc, free_phase_terms=[float(v) for v in orb4],
                free_phase_errors=[float(v) for v in np.sqrt(np.diag(oc4))],
                best_scan_period=float(periods[int(np.argmax(scan))]), scan_periods=[float(p) for p in periods[::10]], scan_S=[float(v) for v in scan[::10]],
                half_fits=[[float(v) for v in h] for h in halves], position_angle_deg=float(np.degrees(np.arctan2(A, B)) % 180),
                star_orbit_au=a1, rv_semi_amplitude_kms=float(2 * np.pi * a1 * AU_KM / (P * 86400)),
                mass_error_mjup=(t.get('mass_fit_mjup') or 0) * f['sigma_mas'] / f['amp_mas'] if f['amp_mas'] else None,
                folded_points=sorted(points), n_points_used=int(keep.sum()))


def amplitude_limit(amp, cov2, conf=0.95):
    """Upper limit on the true amplitude: the `conf` credible bound for a flat prior on (A, B).
    Uses the larger principal error of (A, B), so the limit holds for any orbit orientation.
    It never falls below about 2.4 times that error, however small the fitted amplitude."""
    sig = math.sqrt(float(np.linalg.eigvalsh(cov2)[-1]))
    return sig * math.sqrt(float(stats.ncx2.ppf(conf, 2, (amp / sig) ** 2)))


def companion_mass(alpha_mas, parallax_mas, period_days, star_mass):
    """Mass (solar) of a dark companion that moves the star by alpha_mas at this period."""
    if not (parallax_mas and parallax_mas > 0 and star_mass and star_mass > 0):
        return None
    a1 = alpha_mas / parallax_mas                     # au
    pyr = period_days / 365.25
    m2 = a1 * star_mass ** (2 / 3) / pyr ** (2 / 3)
    for _ in range(60):
        m2 = a1 * (star_mass + m2) ** (2 / 3) / pyr ** (2 / 3)
    return m2


def control(stars, tested, n, runs=200):
    """How often the detection rule fires when quiet stars are given other candidates' periods and random timing.
    Also records the strongest transit-timed score and the smallest probability seen in any scrambled fit.
    Quiet stars are those that do not pass at their own period and that Gaia does not list as moving."""
    quiet = [t for t in tested if not t['detected'] and not t['gaia_lists_motion']]
    periods = np.array([t['period'] for t in tested])
    rng = np.random.default_rng(20261222)
    threshold = ALPHA_FAMILY / (N_TESTS * n)
    fires, strongest, smallest_p, by_star = [], 0.0, 1.0, {}
    for _ in range(runs):
        k = 0
        for t in quiet:
            pts, P, t0 = stars[t['source_id']], float(rng.choice(periods)), float(rng.uniform(0, 2000))
            f2, f4 = fit(pts, P, t0), fit(pts, P, t0, free_phase=True)
            strongest, smallest_p = max(strongest, f2['S']), min(smallest_p, f2['p_value'], f4['p_value'])
            if f2['p_value'] < threshold or f4['p_value'] < threshold:
                k += 1
                by_star[t['name']] = by_star.get(t['name'], 0) + 1
        fires.append(k)
    return dict(runs=runs, quiet_stars=len(quiet), runs_with_any_pass=int(np.sum(np.array(fires) > 0)), total_passes=int(np.sum(fires)),
                passes_by_star=by_star, strongest_circular_S=strongest, smallest_p=smallest_p)


def to_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def run(src):
    stars = {sid: np.array(s['points'], float) for sid, s in src['stars'].items()}
    targets = []
    for t in src['targets']:
        sid = t.get('source_id')
        usable = sid in stars and len(stars[sid]) >= MIN_TRANSITS
        targets.append(dict(name=t['kepoi_name'], kepler_name=t.get('kepler_name') or '', disposition=t['koi_disposition'], source_id=sid,
                            period=float(t['koi_period']), t0_day=float(t['koi_time0bk']) + BKJD0 - GAIA0, radius_earth=to_float(t['koi_prad']),
                            n_transits_kepler=to_float(t.get('koi_num_transits')), star_mass=to_float(t.get('koi_smass')), star_radius=to_float(t.get('koi_srad')),
                            kepmag=to_float(t.get('koi_kepmag')), n_gaia_within=t.get('n_gaia_within'), usable=usable))
    tested = [t for t in targets if t['usable']]
    for t in tested:
        t['fit'] = fit(stars[t['source_id']], t['period'], t['t0_day'])
        t['free_phase'] = fit(stars[t['source_id']], t['period'], t['t0_day'], free_phase=True)

    # Null: every star fitted with every other target's period and phase.
    null = []
    for sid, pts in stars.items():
        if len(pts) < MIN_TRANSITS or sid == BOYAJIAN_ID:
            continue
        for t in tested:
            if t['source_id'] != sid:
                null.append(fit(pts, t['period'], t['t0_day'])['S'])
    null = np.sort(np.array(null))
    n = len(tested)
    threshold = ALPHA_FAMILY / (N_TESTS * n)
    failed = src.get('gaia_tables_failed')
    star_params = {}
    if STAR_PARAMS.exists() and src.get('use_star_params', True):
        sp = json.loads(STAR_PARAMS.read_text())
        star_params = {sid: dict(zip(sp['columns'], v)) for sid, v in sp['stars'].items()}
    checked = {str(x).split('.')[-1] for x in src.get('gaia_tables_checked', [])}
    unchecked = sorted((ORBIT_TABLES - checked) | (ORBIT_TABLES & {str(x).split(':')[0].split('.')[-1] for x in failed or []}))
    for t in tested:
        f, g = t['fit'], src['stars'][t['source_id']]['gaia']
        f['wrong_ephemeris_fraction'] = wrong_ephemeris_fraction(stars[t['source_id']], f, t['source_id'])
        X = design(stars[t['source_id']], t['period'], t['t0_day'])
        cov2 = wls(X, stars[t['source_id']][:, 4], np.hypot(stars[t['source_id']][:, 5], f['jitter_mas']))[1][5:, 5:]
        f['amp95_mas'] = amplitude_limit(f['amp_mas'], cov2)
        plx, plx_err = to_float(g.get('parallax')), to_float(g.get('parallax_error'))
        t['gaia'] = dict(g_mag=to_float(g.get('phot_g_mean_mag')), ruwe=to_float(g.get('ruwe')), parallax=plx, parallax_error=plx_err,
                         sep_arcsec=to_float(g.get('sep')), matched_transits=to_float(g.get('astrometric_matched_transits')))
        ok = plx and plx_err and plx / plx_err >= 5
        # Star mass: Gaia DR4's own estimate where it has one (the Kepler table's can be far off for evolved stars), else the table, else 1.
        ap = star_params.get(t['source_id'])
        t['star_mass_kepler_table'], t['star_radius_kepler_table'] = t['star_mass'], t.get('star_radius')
        t['star_mass_gaia'], t['star_radius_gaia'] = (ap['mass_flame'], ap['radius_flame']) if ap else (None, None)
        mass = t['star_mass_gaia'] or t['star_mass'] or 1.0
        t['star_mass_source'] = 'gaia' if t['star_mass_gaia'] else 'kepler table' if t['star_mass'] else 'assumed'
        t['star_mass_assumed'] = t['star_mass_source'] == 'assumed'
        t['star_mass_used'] = mass
        if t['star_radius_gaia'] and t.get('star_radius') and t['radius_earth']:
            t['radius_earth_gaia_star'] = t['radius_earth'] * t['star_radius_gaia'] / t['star_radius']
        m95_table = companion_mass(f['amp95_mas'], plx, t['period'], t['star_mass'] or 1.0) if ok else None
        t['mass95_mjup_kepler_table_star'] = m95_table / MJUP if m95_table else None
        m95 = companion_mass(f['amp95_mas'], plx, t['period'], mass) if ok else None
        mfit = companion_mass(f['amp_mas'], plx, t['period'], mass) if ok else None
        t['mass95_mjup'] = m95 / MJUP if m95 else None
        t['mass_fit_mjup'] = mfit / MJUP if mfit else None
        t['gaia_tables'] = sorted(k.split('.')[-1] for k, rows in src.get('gaia_table_rows', {}).items() if any(r.get('source_id') == t['source_id'] for r in rows))
        t['detected_circular'] = bool(f['p_value'] < threshold)
        t['detected_free_phase'] = bool(t['free_phase']['p_value'] < threshold)
        t['detected'] = t['detected_circular'] or t['detected_free_phase']
        t['gaia_lists_motion'] = bool(set(t['gaia_tables']) & ORBIT_TABLES)
        # A failed lookup is not an absence: say which orbit tables could not be checked for this run.
        t['gaia_tables_unchecked'] = unchecked

    for t in tested:
        if t['detected']:
            t['detail'] = detail(stars[t['source_id']], t, t['fit'])
            star_file = EVID.parent / f"k{t['name'][1:6]}_star.json"
            if star_file.exists() and t['gaia']['parallax']:
                t['transit_shape'] = transit_shape_fit(stars[t['source_id']], t, t['gaia']['parallax'], json.loads(star_file.read_text()))

    out = dict(title='Does Gaia DR4 see the wobble of stars with long-period Kepler giant-planet candidates?',
               retrieved=src.get('retrieved'), release=src.get('release'), sources=src.get('sources'), selection=src.get('selection'),
               n_candidates=len(targets), n_tested=n, n_untested=len(targets) - n,
               detection_rule=f'F-test p below {ALPHA_FAMILY}/({N_TESTS} x {n}) in the transit-timed fit or the free-timing fit', p_threshold=threshold, control=control(stars, tested, n),
               null=dict(n=len(null), quantiles={str(q): float(np.quantile(null, q)) for q in (0.5, 0.9, 0.99, 0.999)} if len(null) else {},
                         chi2_quantiles={str(q): float(stats.chi2.ppf(q, 2)) for q in (0.5, 0.9, 0.99, 0.999)}),
               gaia_tables_checked=src.get('gaia_tables_checked', []), gaia_tables_failed=failed, gaia_tables_unchecked=unchecked,
               gaia_table_hits={t: sorted({r.get('source_id') for r in rows}) for t, rows in src.get('gaia_table_rows', {}).items()},
               targets=targets)
    if BOYAJIAN_ID in stars:
        b = []
        for P in BOYAJIAN['periods']:
            pts = stars[BOYAJIAN_ID]
            t0 = BOYAJIAN['t0_bjd'] - GAIA0
            f = fit(pts, P, t0)
            cov2 = wls(design(pts, P, t0), pts[:, 4], np.hypot(pts[:, 5], f['jitter_mas']))[1][5:, 5:]
            a95 = amplitude_limit(f['amp_mas'], cov2)
            b.append(dict(period=P, amp_mas=f['amp_mas'], sigma_mas=f['sigma_mas'], S=f['S'], p_value=f['p_value'], amp95_mas=a95,
                          mass95_mjup=companion_mass(a95, f['parallax_mas'], P, BOYAJIAN['mass']) / MJUP, jitter_mas=f['jitter_mas'], n=f['n']))
        out['boyajian'] = dict(star_mass=BOYAJIAN['mass'], published_limit_mjup=BOYAJIAN['published_limit_mjup'], fits=b)
    return out


def rounded(o):
    if isinstance(o, float):
        return float(f'{o:.4g}') if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: rounded(v) for k, v in o.items()}
    if isinstance(o, list):
        return [rounded(v) for v in o]
    return o


def main():
    out = run(json.loads(EVID.read_text()))
    OUT.write_text(json.dumps(rounded(out), indent=1) + '\n')
    det = [t['name'] + ('' if t['gaia_lists_motion'] else ' (not in Gaia motion tables)') for t in out['targets'] if t.get('detected')]
    print(f"{out['n_tested']} tested, {out['n_untested']} without usable Gaia data, {len(det)} detections: {', '.join(det)}")


if __name__ == '__main__':
    main()
