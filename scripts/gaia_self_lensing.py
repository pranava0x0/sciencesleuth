"""Gravitational self-lensing search for edge-on Gaia DR4 compact-object binaries.

Standard library only (Python 3.9+ compatible). Reads frozen reduced inputs from
data/evidence/gaia-self-lensing/{catalog.json,photometry.json.xz} (built by scripts/gaia_self_lensing_fetch.py)
and writes docs/data/gaia-self-lensing.json.

    python3 scripts/gaia_self_lensing.py

Searches three groups of edge-on binaries with a dark companion (black-hole table, faint 13 <= G <= 15,
and massive or supplementary-table systems) in TESS Sectors 1-107 and ZTF DR23. SLB5 and SLB6 are the
positive controls. The detection threshold is set just above the highest score in two comparison sets:
the same stars half an orbit away, and 27 binaries with i <= 60 deg that were not matched to the targets.
Because the threshold is set from those scores, no comparison score can pass it, so that is not evidence
of a low false-alarm rate.

A central transit counts as ruled out only when every timing trial across the orbit's uncertainty has
TESS data and every one of those trials excludes the predicted pulse.
"""
import bisect
import json
import lzma
import math
import os
import statistics
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID_DIR = ROOT / 'data/evidence/gaia-self-lensing'
CATALOG_PATH = EVID_DIR / 'catalog.json'
PHOT_PATH = EVID_DIR / 'photometry.json.xz'
OUT_PATH = ROOT / 'docs/data/gaia-self-lensing.json'

GAIA_REF_BJD = 2457936.875   # Gaia DR4 J2017.5 reference epoch (TCB)
AU_KM = 1.495978707e8
RSUN_KM = 695700.0
AU_RSUN = AU_KM / RSUN_KM    # 215.032156 R_sun per AU
FOUR_GM_C2_KM = 5.906487     # 4 G M_sun / c^2 in km
WIDTHS_HR = (2.0, 3.5, 5.0, 8.0, 12.0)
MIN_SCORE_FLOOR = 6.0        # pre-set minimum repeatable detection statistic
# ZTF times are heliocentric MJD (UTC). Barycentric dynamical time differs by 69.2 s (UTC to TDB)
# plus at most about 5 s (Sun to barycentre), which is not corrected.
ZTF_TIME_ERROR_S = 75.0


def thiele_innes_to_campbell(A, B, F, G):
    """Convert Gaia Thiele-Innes elements (A, B, F, G in mas) to Campbell elements.

    Follows the ESA Gaia NSS sign convention (Binnendijk 1960; Halbwachs et al. 2023),
    placing pos_ascending_node in [0, 180) deg for purely astrometric solutions.
    """
    u = 0.5 * (A * A + B * B + F * F + G * G)
    v = A * G - B * F
    disc = math.sqrt(max(0.0, u * u - v * v))
    a0 = math.sqrt(max(0.0, u + disc))
    if a0 == 0.0:
        return dict(a0_mas=0.0, inclination_deg=0.0, arg_periastron_deg=0.0, pos_ascending_node_deg=0.0)
    cos_i = max(-1.0, min(1.0, v / (a0 * a0)))
    inc = math.degrees(math.acos(cos_i))
    wpO = math.atan2(B - F, A + G)
    wmO = math.atan2(-B - F, A - G)
    omega = 0.5 * (wpO + wmO)
    Omega = 0.5 * (wpO - wmO)
    if Omega < 0.0:
        Omega += math.pi
        omega += math.pi
    elif Omega >= math.pi:
        Omega -= math.pi
        omega -= math.pi
    return dict(
        a0_mas=a0,
        inclination_deg=inc,
        arg_periastron_deg=math.degrees(omega) % 360.0,
        pos_ascending_node_deg=math.degrees(Omega) % 360.0,
    )


def campbell_to_thiele_innes(a0_mas, inclination_deg, arg_periastron_deg, pos_ascending_node_deg):
    """Forward map from Campbell orbital elements to Thiele-Innes constants (A, B, F, G in mas)."""
    inc = math.radians(inclination_deg)
    om = math.radians(arg_periastron_deg)
    Om = math.radians(pos_ascending_node_deg)
    ci = math.cos(inc)
    co, so = math.cos(om), math.sin(om)
    cO, sO = math.cos(Om), math.sin(Om)
    A = a0_mas * (co * cO - so * sO * ci)
    B = a0_mas * (co * sO + so * cO * ci)
    F = a0_mas * (-so * cO - co * sO * ci)
    G = a0_mas * (-so * sO + co * cO * ci)
    return A, B, F, G


def solve_kepler(mean_anomaly_rad, ecc):
    """Solve M = E - e sin(E) for eccentric anomaly E in radians."""
    M = mean_anomaly_rad % (2.0 * math.pi)
    E = M if ecc < 0.8 else math.pi
    for _ in range(60):
        f = E - ecc * math.sin(E) - M
        fp = 1.0 - ecc * math.cos(E)
        dE = f / fp
        E -= dE
        if abs(dE) < 1e-13:
            break
    return E


def conjunction_epoch_bjd(t_peri_days, period_days, ecc, arg_periastron_deg, branch='superior', ref_bjd=GAIA_REF_BJD):
    """Predict BJD epoch and true anomaly for a specified orbital phase branch.

    In Gaia DR4 spectroscopic (SB1) and joint (AstroSpectroSB1) conventions, arg_periastron
    is omega_1 of the luminous primary star (radial velocity v_rad = gamma + K1 [cos(nu + omega_1) + e cos(omega_1)]).
    Line-of-sight distance of the luminous primary away from Earth is Z_1 = r_1 sin(i) sin(nu + omega_1):
      - 'superior'     : nu + omega_1 = +90 deg  (luminous star farthest, compact companion in front -> lensing)
      - 'inferior'     : nu + omega_1 = +270 deg (luminous star closest, compact companion behind -> anti-control)
      - 'quadrature_1' : nu + omega_1 = 0 deg
      - 'quadrature_2' : nu + omega_1 = 180 deg
    """
    angles = {'superior': 90.0, 'inferior': 270.0, 'quadrature_1': 0.0, 'quadrature_2': 180.0}
    u_deg = angles[branch]
    om = math.radians(arg_periastron_deg)
    nu = math.radians(u_deg) - om
    E = 2.0 * math.atan2(math.sqrt(max(0.0, 1.0 - ecc)) * math.sin(nu / 2.0),
                         math.sqrt(1.0 + ecc) * math.cos(nu / 2.0))
    M = (E - ecc * math.sin(E)) % (2.0 * math.pi)
    t_conj = ref_bjd + t_peri_days + (M / (2.0 * math.pi)) * period_days
    return t_conj, nu


def mass_from_rv_function(m1_msun, period_days, k1_kms, ecc, inclination_deg):
    """Companion mass (solar) from spectroscopic mass function when m2 is omitted from a catalog row."""
    if not (m1_msun and m1_msun > 0 and period_days and period_days > 0 and k1_kms and k1_kms > 0):
        return None
    sin_i = abs(math.sin(math.radians(inclination_deg)))
    if sin_i < 0.05:
        return None
    # f(M) [Msun] = 1.036149e-7 * (1 - e^2)^(3/2) * K1^3 [km/s] * P [d]
    fm = 1.036149e-7 * ((1.0 - ecc * ecc) ** 1.5) * (k1_kms ** 3) * period_days
    m2 = max(0.5, 2.0 * fm / (sin_i ** 3))
    for _ in range(80):
        m2 = ((fm * ((m1_msun + m2) ** 2)) ** (1.0 / 3.0)) / sin_i
    return m2


def wd_zero_temp_radius_rsun(m_wd_msun):
    """Eggleton zero-temperature white-dwarf radius in R_sun (Verbunt & Rappaport 1988); 0 for NS/BH."""
    if m_wd_msun is None or m_wd_msun <= 0.0 or m_wd_msun >= 1.43:
        return 0.0
    mch = 1.44
    mp = 0.00057
    t1 = max(0.0, (mch / m_wd_msun) ** (2.0 / 3.0) - (m_wd_msun / mch) ** (2.0 / 3.0))
    t2 = 1.0 + 3.5 * ((m_wd_msun / mp) ** (-2.0 / 3.0)) + (m_wd_msun / mp) ** (-1.0)
    return 0.0114 * math.sqrt(t1) * (t2 ** (-2.0 / 3.0))


def lensing_expectations(ent, branch='superior'):
    """Expected Einstein radius, WD transit depth, net self-lensing magnification, and crossing chord duration."""
    P = ent['period_days']
    ecc = ent.get('eccentricity') or 0.0
    om = ent['arg_periastron_deg'] if ent.get('arg_periastron_deg') is not None else 90.0
    inc = ent.get('inclination_deg') or 90.0
    m1 = ent.get('m1_msun') or ent.get('mass_flame_msun') or 1.0
    m1_source = ('gaia_nss_masses' if ent.get('m1_msun') else
                 'gaia_flame' if ent.get('mass_flame_msun') else 'assumed_1msun')
    m2 = ent.get('m2_msun')
    m2_source = 'gaia_catalog'
    if m2 is None and ent.get('rv_semi_amplitude_kms'):
        m2 = mass_from_rv_function(m1, P, ent['rv_semi_amplitude_kms'], ecc, inc)
        m2_source = 'rv_mass_function'
    if m2 is None:
        m2 = 1.0
        m2_source = 'assumed_1msun'

    r1 = ent.get('radius_flame_rsun') or ent.get('radius_gspphot_rsun') or ent.get('tic_radius_rsun')
    r1_source = ('gaia_flame' if ent.get('radius_flame_rsun') else
                 'gaia_gspphot' if ent.get('radius_gspphot_rsun') else
                 'tic' if ent.get('tic_radius_rsun') else 'ms_scaling')
    if not r1 or r1 <= 0.0:
        r1 = max(0.3, m1 ** 0.8)

    # In an eccentric orbit the two conjunctions have different separations and speeds
    _, nu_sup = conjunction_epoch_bjd(ent.get('t_periastron_days') or 0.0, P, ecc, om, branch)
    a_au = ((m1 + m2) * ((P / 365.25) ** 2)) ** (1.0 / 3.0)
    # Instantaneous separation at superior conjunction: r = a (1 - e^2) / (1 + e cos(nu))
    d_conj_au = a_au * (1.0 - ecc * ecc) / max(0.05, 1.0 + ecc * math.cos(nu_sup))
    re_rsun = math.sqrt(FOUR_GM_C2_KM * m2 * d_conj_au * AU_KM) / RSUN_KM
    r2_rsun = wd_zero_temp_radius_rsun(m2)

    lensing_ppm = 2.0e6 * ((re_rsun / r1) ** 2)
    occult_ppm = 1.0e6 * ((r2_rsun / r1) ** 2)
    net_disk_ppm = lensing_ppm - occult_ppm
    # Central peak with linear limb darkening u = 0.5 scales brightness at disk center by 1 / (1 - u/3) = 1.2
    central_peak_ppm = 1.2 * net_disk_ppm if net_disk_ppm > 0 else net_disk_ppm

    # Transverse speed at superior conjunction: v_t = (2 pi a / P) * (1 + e cos(nu)) / sqrt(1 - e^2)
    speed_factor = (1.0 + ecc * math.cos(nu_sup)) / math.sqrt(max(1e-4, 1.0 - ecc * ecc))
    # Crossing the full disc, 2 R1, at speed 2 pi a / P takes R1 P / (pi a)
    t_cross_hr = 24.0 * (r1 * P) / (math.pi * a_au * AU_RSUN * speed_factor)
    graze_deg = math.degrees(math.asin(min(1.0, r1 / (d_conj_au * AU_RSUN))))
    impact_b_nominal = (d_conj_au * AU_RSUN * abs(math.cos(math.radians(inc)))) / r1

    return {
        'm1_used_msun': m1,
        'm1_source': m1_source,
        'm2_used_msun': m2,
        'm2_source': m2_source,
        'r1_used_rsun': r1,
        'r1_source': r1_source,
        'r2_compact_rsun': r2_rsun,
        'a_au': a_au,
        'd_conj_au': d_conj_au,
        'einstein_radius_rsun': re_rsun,
        'lensing_only_ppm': lensing_ppm,
        'occultation_ppm': occult_ppm,
        'predicted_net_disk_ppm': net_disk_ppm,
        'predicted_central_peak_ppm': central_peak_ppm,
        'central_crossing_hr': t_cross_hr,
        'grazing_inclination_offset_deg': graze_deg,
        'nominal_impact_parameter': impact_b_nominal,
    }


def synthetic_pulse_ppm(dt_days, exp_model, impact_b=0.5, u_ld=0.5):
    """Analytic limb-darkened top-hat / chord self-lensing minus occultation profile (in ppm)."""
    r1 = exp_model['r1_used_rsun']
    t_cross_d = exp_model['central_crossing_hr'] / 24.0
    if t_cross_d <= 0 or impact_b >= 1.0 + (exp_model['einstein_radius_rsun'] / r1):
        return 0.0
    # Normalized projected separation z in units of R_1
    z = math.hypot(impact_b, 2.0 * dt_days / t_cross_d)
    if z <= 1.0:
        mu = math.sqrt(max(0.0, 1.0 - z * z))
        ld_factor = (1.0 - u_ld * (1.0 - mu)) / (1.0 - u_ld / 3.0)
        return exp_model['predicted_net_disk_ppm'] * ld_factor
    # Point-source magnification tail outside the stellar limb: A(u_E) - 1 ~ 2 / u_E^4
    u_e = z * r1 / max(1e-6, exp_model['einstein_radius_rsun'])
    if u_e > 1.2:
        tail = (u_e * u_e + 2.0) / (u_e * math.sqrt(u_e * u_e + 4.0)) - 1.0
        return min(max(0.0, exp_model['lensing_only_ppm']), tail * 1e6)
    return 0.0


def prepare_sector_index(sec):
    """Build prefix sums over a reduced TESS sector's binned flux arrays for O(log N) window queries."""
    t0 = sec['t_start_bjd']
    bins = sec['bins']
    ts = []
    pn = [0]
    p_sci = [0.0]
    p_sap = [0.0]
    p_bkg = [0.0]
    p_cen = [0.0]
    p_ncen = [0]
    for row in bins:
        dt, sci, _err, n_c, sap, bkg, cen = row
        ts.append(t0 + dt)
        pn.append(pn[-1] + n_c)
        p_sci.append(p_sci[-1] + n_c * sci)
        p_sap.append(p_sap[-1] + n_c * sap)
        p_bkg.append(p_bkg[-1] + n_c * bkg)
        if cen is not None:
            p_cen.append(p_cen[-1] + n_c * cen)
            p_ncen.append(p_ncen[-1] + n_c)
        else:
            p_cen.append(p_cen[-1])
            p_ncen.append(p_ncen[-1])
    return {
        'sector': sec['sector'],
        'provenance': sec['provenance'],
        't_start': sec['t_start_bjd'],
        't_end': sec['t_end_bjd'],
        'cadence_days': sec['cadence_min'] / 1440.0,
        'noise_stats': sec['noise_stats'],
        'bins': bins,
        'ts': ts,
        'pn': pn,
        'p_sci': p_sci,
        'p_sap': p_sap,
        'p_bkg': p_bkg,
        'p_cen': p_cen,
        'p_ncen': p_ncen,
    }


def interval_mean(sidx, ta, tb, arr_key='p_sci'):
    ts = sidx['ts']
    ia = bisect.bisect_left(ts, ta)
    ib = bisect.bisect_right(ts, tb)
    n = sidx['pn'][ib] - sidx['pn'][ia]
    if n <= 0:
        return 0, None
    val = (sidx[arr_key][ib] - sidx[arr_key][ia]) / n
    return n, val


def eval_sector_event(sidx, t_ev, w_hr, detailed=False):
    """Evaluate local sliding top-hat excess flux at t_ev for pulse width w_hr.

    Uses linear-drift-invariant excess df = f_in - 0.5 * (f_bef + f_aft) and vetoes
    eclipse-shoulder / heartbeat-trough artifacts using outer baseline windows [-2.5w, +2.5w].
    """
    w_key = f'{w_hr:.1f}'
    ns = sidx['noise_stats'].get(w_key)
    if ns is None:
        return None
    w_d = w_hr / 24.0
    if t_ev < sidx['t_start'] + 1.5 * w_d or t_ev > sidx['t_end'] - 1.5 * w_d:
        return None
    min_cad = max(1, int(0.42 * w_d / max(1e-4, sidx['cadence_days'])))

    n0, fbef = interval_mean(sidx, t_ev - 1.5 * w_d, t_ev - 0.5 * w_d, 'p_sci')
    n1, fin = interval_mean(sidx, t_ev - 0.5 * w_d, t_ev + 0.5 * w_d, 'p_sci')
    n2, faft = interval_mean(sidx, t_ev + 0.5 * w_d, t_ev + 1.5 * w_d, 'p_sci')
    if n0 < min_cad or n1 < min_cad or n2 < min_cad:
        return None

    df = fin - 0.5 * (fbef + faft)
    med_bg = ns['median_ppm']
    mad_bg = max(1.0, ns['mad_sigma_ppm'])
    raw_z = (df - med_bg) / mad_bg

    # Slope-invariant localized-pulse check: reject eclipse shoulders and broad sinusoidal crests
    localized_pulse = True
    if df > 0.0:
        nm2, fm2 = interval_mean(sidx, t_ev - 2.5 * w_d, t_ev - 1.5 * w_d, 'p_sci')
        np2, fp2 = interval_mean(sidx, t_ev + 1.5 * w_d, t_ev + 2.5 * w_d, 'p_sci')
        if nm2 >= min_cad and np2 >= min_cad:
            # Outer linear baseline L(k*w) anchored at (-2w, fm2) and (+2w, fp2)
            l0 = 0.5 * (fm2 + fp2)
            slope_per_w = 0.25 * (fp2 - fm2)
            df_outer = fin - l0
            r_bef = fbef - (l0 - slope_per_w)
            r_aft = faft - (l0 + slope_per_w)
            # 1) Eclipse-shoulder veto: pulse must rise above outer baseline and neither flank may be a deep trough
            if df_outer < 0.40 * df or min(r_bef, r_aft) < -max(0.60 * df, 2.5 * mad_bg):
                localized_pulse = False
            # 2) Broad multi-day wave crest veto: a smooth wave drops ~4x farther at +/-2w than at +/-1w
            if df_outer > 2.6 * df and df > 3.0 * mad_bg:
                localized_pulse = False
        else:
            # Near sector edge where one outer window is absent: check half-width averaged troughs in [-2w, +2w]
            slope_per_d = (faft - fbef) / (2.0 * w_d)
            base0 = 0.5 * (fbef + faft)
            half_w = 0.5 * w_d
            min_half_cad = max(1, min_cad // 2)
            trough_lim = -max(1.35 * df, 4.0 * mad_bg * 1.41421356)
            for k_step in (-3, -2, -1, 1, 2, 3):
                tc_sub = t_ev + 0.5 * k_step * w_d
                n_sub, f_sub = interval_mean(sidx, tc_sub - 0.5 * half_w, tc_sub + 0.5 * half_w, 'p_sci')
                if n_sub >= min_half_cad and (f_sub - (base0 + slope_per_d * (tc_sub - t_ev))) < trough_lim:
                    localized_pulse = False
                    break

        # Always check for an adjacent deep eclipse trough (half-width averaged) anywhere in [-2.2w, +2.2w]
        if localized_pulse:
            slope_per_d = (faft - fbef) / (2.0 * w_d)
            base0 = 0.5 * (fbef + faft)
            half_w = 0.5 * w_d
            min_half_cad = max(1, min_cad // 2)
            trough_lim = -max(1.5 * df, 4.5 * mad_bg * 1.41421356)
            for k_step in (-4, -3, -2, -1, 1, 2, 3, 4):
                tc_sub = t_ev + 0.5 * k_step * w_d
                n_sub, f_sub = interval_mean(sidx, tc_sub - 0.5 * half_w, tc_sub + 0.5 * half_w, 'p_sci')
                if n_sub >= min_half_cad and (f_sub - (base0 + slope_per_d * (tc_sub - t_ev))) < trough_lim:
                    localized_pulse = False
                    break

    z = raw_z if (df <= 0.0 or localized_pulse) else 0.0

    if not detailed:
        return z, df, mad_bg, localized_pulse

    # Extra diagnostics: rising vs falling half (FRED flare test), SAP excess, background excess, centroid shift
    _, frise = interval_mean(sidx, t_ev - 0.5 * w_d, t_ev, 'p_sci')
    _, ffall = interval_mean(sidx, t_ev, t_ev + 0.5 * w_d, 'p_sci')
    _, ftail = interval_mean(sidx, t_ev + 0.5 * w_d, t_ev + 1.0 * w_d, 'p_sci')
    _, sap_bef = interval_mean(sidx, t_ev - 1.5 * w_d, t_ev - 0.5 * w_d, 'p_sap')
    _, sap_in = interval_mean(sidx, t_ev - 0.5 * w_d, t_ev + 0.5 * w_d, 'p_sap')
    _, sap_aft = interval_mean(sidx, t_ev + 0.5 * w_d, t_ev + 1.5 * w_d, 'p_sap')
    sap_df = (sap_in - 0.5 * (sap_bef + sap_aft)) if (sap_in is not None and sap_bef is not None and sap_aft is not None) else None

    _, bkg_bef = interval_mean(sidx, t_ev - 1.5 * w_d, t_ev - 0.5 * w_d, 'p_bkg')
    _, bkg_in = interval_mean(sidx, t_ev - 0.5 * w_d, t_ev + 0.5 * w_d, 'p_bkg')
    _, bkg_aft = interval_mean(sidx, t_ev + 0.5 * w_d, t_ev + 1.5 * w_d, 'p_bkg')
    bkg_df = (bkg_in - 0.5 * (bkg_bef + bkg_aft)) if (bkg_in is not None and bkg_bef is not None and bkg_aft is not None) else 0.0

    ts = sidx['ts']
    ia = bisect.bisect_left(ts, t_ev - 0.5 * w_d)
    ib = bisect.bisect_right(ts, t_ev + 0.5 * w_d)
    nc_in = sidx['p_ncen'][ib] - sidx['p_ncen'][ia]
    cen_in = ((sidx['p_cen'][ib] - sidx['p_cen'][ia]) / nc_in) if nc_in > 0 else None

    asym = None
    tail_ratio = None
    if frise is not None and ffall is not None and abs(df) > 1e-3:
        base = 0.5 * (fbef + faft)
        asym = abs((frise - base) - (ffall - base)) / max(20.0, abs(df))
        if ftail is not None:
            tail_ratio = (ftail - fbef) / max(20.0, abs(df))

    return {
        'sector': sidx['sector'],
        'provenance': sidx['provenance'],
        't_event_bjd': round(t_ev, 5),
        'z': round(z, 3),
        'raw_z': round(raw_z, 3),
        'amp_ppm': round(df, 1),
        'mad_sigma_ppm': round(mad_bg, 1),
        'localized_pulse': localized_pulse,
        'sap_amp_ppm': round(sap_df, 1) if sap_df is not None else None,
        'bkg_amp_ppm': round(bkg_df, 1),
        'centroid_shift_arcsec': round(cen_in, 3) if cen_in is not None else None,
        'half_asymmetry': round(asym, 3) if asym is not None else None,
        'post_tail_ratio': round(tail_ratio, 3) if tail_ratio is not None else None,
    }


def combine_event_zs(zs):
    """Repeatable multi-conjunction test statistic and Stouffer sum."""
    n = len(zs)
    if n == 0:
        return None, None, None
    stouffer = sum(zs) / math.sqrt(n)
    med_z = math.sqrt(n) * statistics.median(zs)
    if n == 1:
        return None, stouffer, med_z
    if n == 2:
        # Both covered conjunctions must brighten together to count as a repeating signal
        rep = min(stouffer, math.sqrt(2.0) * min(zs))
        return rep, stouffer, med_z
    return min(stouffer, med_z), stouffer, med_z


def pulse_response(exp_model, w_hr, offset_hr=0.0):
    """Share of the predicted disc-averaged pulse that the sliding window measures for a central crossing.

    Windows shorter than the crossing subtract part of the pulse, and a mistimed window misses part of it.
    """
    net = exp_model['predicted_net_disk_ppm']
    if net <= 0:
        return 0.0
    w_d = w_hr / 24.0

    def mean(lo, hi, n=40):
        return sum(synthetic_pulse_ppm(lo + (hi - lo) * (i + 0.5) / n, exp_model, impact_b=0.0) for i in range(n)) / n
    off = offset_hr / 24.0
    inside = mean(off - 0.5 * w_d, off + 0.5 * w_d)
    flanks = 0.5 * (mean(off - 1.5 * w_d, off - 0.5 * w_d) + mean(off + 0.5 * w_d, off + 1.5 * w_d))
    return max(0.0, (inside - flanks) / net)


def weakest_response(exp_model, w_hr, max_offset_hr):
    """Lowest response for any timing offset up to the grid's largest gap; it is not always at the edge."""
    return min(pulse_response(exp_model, w_hr, max_offset_hr * i / 8.0) for i in range(9))


def sampled_response(sidx, t_ev, w_hr, exp_model, offset_d):
    """Share of the predicted pulse measured with the real timestamps when the pulse peaks at t_ev + offset_d."""
    w_d = w_hr / 24.0

    def mean(lo, hi):
        ia, ib = bisect.bisect_left(sidx['ts'], lo), bisect.bisect_right(sidx['ts'], hi)
        weight = total = 0.0
        for k in range(ia, ib):
            n = sidx['bins'][k][3]
            weight += n
            total += n * synthetic_pulse_ppm(sidx['ts'][k] - t_ev - offset_d, exp_model, impact_b=0.0)
        return total / weight
    flanks = 0.5 * (mean(t_ev - 1.5 * w_d, t_ev - 0.5 * w_d) + mean(t_ev + 0.5 * w_d, t_ev + 1.5 * w_d))
    return (mean(t_ev - 0.5 * w_d, t_ev + 0.5 * w_d) - flanks) / exp_model['predicted_net_disk_ppm']


def trial_limit(sindices, tc_try, P_try, w_hr, exp_model, max_offset_hr):
    """(95% limit, weakest response with the real timestamps) for one trial, or None when no event has data."""
    w_d = w_hr / 24.0
    off = max_offset_hr / 24.0
    weight = total = 0.0
    response = [0.0, 0.0, 0.0]
    for sidx in sindices:
        k_min = math.ceil((sidx['t_start'] + 1.5 * w_d - tc_try) / P_try)
        k_max = math.floor((sidx['t_end'] - 1.5 * w_d - tc_try) / P_try)
        for k in range(k_min, k_max + 1):
            tev = tc_try + k * P_try
            r = eval_sector_event(sidx, tev, w_hr)
            if r is not None:
                v = 1.0 / (r[2] * r[2])
                weight += v
                total += r[1] * v
                for i, o in enumerate((-off, 0.0, off)):
                    response[i] += v * sampled_response(sidx, tev, w_hr, exp_model, o)
    if not weight:
        return None
    return max(0.0, total / weight) + 1.96 / math.sqrt(weight), max(0.0, min(response) / weight)


def scan_tess_branch(ent, sindices, exp_model, branch='superior'):
    """Scan the +/-3 sigma_Tc x +/-3.5 sigma_P x 5-width grid for one orbital phase branch."""
    if not sindices:
        return {
            'branch': branch,
            'covered': False,
            'n_events': 0,
            'repeatable_score': None,
            'single_event_z': None,
            'stouffer_z': None,
            'median_amp_ppm': None,
            'best_width_hr': None,
            'best_period_days': None,
            'best_tc0_bjd': None,
            'limit95_obs_ppm': None,
            'limit95_undiluted_ppm': None,
            'timing_coverage_fraction': 0.0,
            'timing_range_complete': False,
            'pulse_response': None,
            'excludes_central_pulse': False,
            'events': [],
        }

    P0 = ent['period_days']
    sP = ent['period_err_days']
    tp = ent['t_periastron_days']
    ecc = ent['eccentricity']
    om = ent['arg_periastron_deg']
    s_tc = ent['sigma_tc0_days']
    tc0, _ = conjunction_epoch_bjd(tp, P0, ecc, om, branch)

    # Cap grid step range so period scan never wraps by more than 0.22 orbits across the baseline
    max_dp = min(3.5 * sP, 0.22 * P0 / max(1.0, 2200.0 / P0))
    max_dtc = min(3.0 * s_tc, 0.22 * P0)
    dtc_grid = [max_dtc * (i - 6) / 6.0 for i in range(13)] if max_dtc > 1e-4 else [0.0]
    dp_grid = [max_dp * (j - 14) / 14.0 for j in range(29)] if max_dp > 1e-6 else [0.0]

    best_rep = None
    best_single = None

    # Nominal width closest to expected central crossing duration for 95% upper limit calculation
    t_cross = exp_model['central_crossing_hr']
    w_nom = min(WIDTHS_HR, key=lambda w: abs(w - t_cross))
    n_trials = len(dtc_grid) * len(dp_grid)
    n_covered = 0
    worst_limit = None
    worst_offset_hr = 0.0
    # The grid must reach 3 sigma in conjunction time and in period, or part of the range was never tried
    range_complete = max_dtc >= 3.0 * s_tc * 0.999 and max_dp >= 3.0 * sP * 0.999
    dtc_step = dtc_grid[1] - dtc_grid[0] if len(dtc_grid) > 1 else 0.0
    dp_step = dp_grid[1] - dp_grid[0] if len(dp_grid) > 1 else 0.0

    for w_hr in WIDTHS_HR:
        w_d = w_hr / 24.0
        for dtc in dtc_grid:
            tc_try = tc0 + dtc
            for dp in dp_grid:
                P_try = P0 + dp
                if P_try <= 0:
                    continue
                zs, amps, sigs, ev_locs = [], [], [], []
                for sidx in sindices:
                    k_min = math.ceil((sidx['t_start'] + 1.5 * w_d - tc_try) / P_try)
                    k_max = math.floor((sidx['t_end'] - 1.5 * w_d - tc_try) / P_try)
                    for k in range(k_min, k_max + 1):
                        tev = tc_try + k * P_try
                        r = eval_sector_event(sidx, tev, w_hr, detailed=False)
                        if r is not None:
                            zs.append(r[0])
                            amps.append(r[1])
                            sigs.append(r[2])
                            ev_locs.append((sidx, tev))
                if not zs:
                    continue
                if w_hr == w_nom:
                    # Inverse-variance weighted mean excess flux at nominal crossing duration
                    inv_v = sum(1.0 / (s * s) for s in sigs)
                    w_amp = sum(a / (s * s) for a, s in zip(amps, sigs)) / inv_v
                    # Each trial is a possible true ephemeris, so keep the weakest limit over all of them
                    n_covered += 1
                    lim = max(0.0, w_amp) + 1.96 / math.sqrt(inv_v)
                    if worst_limit is None or lim > worst_limit:
                        worst_limit = lim
                    far = max(abs(round((tev - tc_try) / P_try)) for _, tev in ev_locs)
                    worst_offset_hr = max(worst_offset_hr, 12.0 * (dtc_step + far * dp_step))

                rep, stouf, med_z = combine_event_zs(zs)
                if rep is not None:
                    if best_rep is None or rep > best_rep[0]:
                        best_rep = (rep, stouf, med_z, w_hr, P_try, tc_try, amps, ev_locs)
                elif len(zs) == 1:
                    if best_single is None or zs[0] > best_single[0]:
                        best_single = (zs[0], w_hr, P_try, tc_try, amps, ev_locs)

    dil = (ent.get('crowding') or {}).get('flux_ratio_42arcsec') or 0.0
    lim_obs, lim_undil = None, None
    response = weakest_response(exp_model, w_nom, worst_offset_hr)
    fully_excluded = False
    if worst_limit is not None:
        pred = exp_model['predicted_net_disk_ppm']
        if n_covered == n_trials and range_complete and 12.0 * dtc_step > 0 and worst_limit * (1.0 + dil) < pred:
            # The limit is low enough to matter: repeat on a grid fine enough not to miss the pulse
            fine = max(1, math.ceil(worst_offset_hr / (w_nom / 8.0)))
            worst_offset_hr /= fine
            n_dtc, n_dp = 12 * fine + 1, 28 * fine + 1
            n_trials, n_covered = n_dtc * n_dp, 0
            response = 1.0  # measured below from the real timestamps
            for i in range(n_dtc):
                for j in range(n_dp):
                    tc_try = tc0 - max_dtc + i * dtc_step / fine
                    P_try = P0 - max_dp + j * dp_step / fine
                    got = trial_limit(sindices, tc_try, P_try, w_nom, exp_model, worst_offset_hr)
                    if got is not None:
                        n_covered += 1
                        worst_limit = max(worst_limit, got[0])
                        response = min(response, got[1])
            fully_excluded = n_covered == n_trials and worst_limit * (1.0 + dil) < pred * response
        lim_obs = worst_limit
        lim_undil = lim_obs * (1.0 + dil)
    coverage = {
        'timing_coverage_fraction': math.floor(1e4 * n_covered / n_trials) / 1e4,  # never rounds up to 1
        'timing_range_complete': range_complete,
        'max_grid_offset_hr': round(worst_offset_hr, 2),
        'pulse_response': round(response, 4),
        'excludes_central_pulse': fully_excluded,
    }

    if best_rep is not None:
        rep, stouf, med_z, w_hr, P_best, tc_best, amps, ev_locs = best_rep
        detailed_events = [eval_sector_event(sidx, tev, w_hr, detailed=True) for sidx, tev in ev_locs]
        return {
            'branch': branch,
            'covered': True,
            'n_events': len(detailed_events),
            'repeatable_score': round(rep, 3),
            'single_event_z': None,
            'stouffer_z': round(stouf, 3),
            'rowan_median_z': round(med_z, 3),
            'median_amp_ppm': round(statistics.median(amps), 1),
            'best_width_hr': w_hr,
            'nominal_width_hr': w_nom,
            'best_period_days': round(P_best, 6),
            'best_tc0_bjd': round(tc_best, 5),
            'nominal_tc0_bjd': round(tc0, 5),
            'limit95_obs_ppm': round(lim_obs, 1) if lim_obs is not None else None,
            'limit95_undiluted_ppm': round(lim_undil, 1) if lim_undil is not None else None,
            **coverage,
            'events': detailed_events,
        }

    if best_single is not None:
        sz, w_hr, P_best, tc_best, amps, ev_locs = best_single
        detailed_events = [eval_sector_event(sidx, tev, w_hr, detailed=True) for sidx, tev in ev_locs]
        return {
            'branch': branch,
            'covered': True,
            'n_events': 1,
            'repeatable_score': None,
            'single_event_z': round(sz, 3),
            'stouffer_z': round(sz, 3),
            'rowan_median_z': round(sz, 3),
            'median_amp_ppm': round(amps[0], 1),
            'best_width_hr': w_hr,
            'nominal_width_hr': w_nom,
            'best_period_days': round(P_best, 6),
            'best_tc0_bjd': round(tc_best, 5),
            'nominal_tc0_bjd': round(tc0, 5),
            'limit95_obs_ppm': round(lim_obs, 1) if lim_obs is not None else None,
            'limit95_undiluted_ppm': round(lim_undil, 1) if lim_undil is not None else None,
            **coverage,
            'events': detailed_events,
        }

    return {
        'branch': branch,
        'covered': False,
        'n_events': 0,
        'repeatable_score': None,
        'single_event_z': None,
        'stouffer_z': None,
        'median_amp_ppm': None,
        'best_width_hr': None,
        'nominal_width_hr': w_nom,
        'best_period_days': None,
        'best_tc0_bjd': None,
        'nominal_tc0_bjd': round(tc0, 5),
        'limit95_obs_ppm': None,
        'limit95_undiluted_ppm': None,
        **coverage,
        'events': [],
    }


def scan_ztf_branch(ent, ztf_obj, exp_model, branch='superior'):
    """Phase-folded ZTF DR23 conjunction check across the orbital uncertainty envelope."""
    pts = (ztf_obj or {}).get('points') or []
    if len(pts) < 30:
        return {'branch': branch, 'covered': False, 'n_in_window': 0, 'z_score': None, 'limit95_ppm': None}

    P0 = ent['period_days']
    sP = ent['period_err_days']
    tp = ent['t_periastron_days']
    ecc = ent['eccentricity']
    om = ent['arg_periastron_deg']
    s_tc = ent['sigma_tc0_days']
    tc0, _ = conjunction_epoch_bjd(tp, P0, ecc, om, branch)

    w_hr = max(3.5, min(16.0, exp_model['central_crossing_hr']))
    half_w = 0.5 * w_hr / 24.0
    max_dp = min(3.5 * sP, 0.20 * P0 / max(1.0, 2200.0 / P0))
    max_dtc = min(3.0 * s_tc, 0.20 * P0)
    dtc_grid = [max_dtc * (i - 4) / 4.0 for i in range(9)] if max_dtc > 1e-4 else [0.0]
    dp_grid = [max_dp * (j - 8) / 8.0 for j in range(17)] if max_dp > 1e-6 else [0.0]

    # Robust global scatter of ZTF relative fluxes for this star
    fluxes = [p[1] for p in pts]
    med_all = statistics.median(fluxes)
    mad_all = max(1000.0, 1.4826 * statistics.median([abs(x - med_all) for x in fluxes]))

    best = None
    for dtc in dtc_grid:
        tc_try = tc0 + dtc
        for dp in dp_grid:
            P_try = P0 + dp
            if P_try <= 0:
                continue
            in_vals = []
            in_nights = set()
            for dt_2458k, fl_ppm, err_ppm, _filt in pts:
                t_bjd = 2458000.0 + dt_2458k
                dph = ((t_bjd - tc_try + 0.5 * P_try) % P_try) - 0.5 * P_try
                if abs(dph) <= half_w:
                    sig = max(err_ppm, mad_all)
                    in_vals.append((fl_ppm - med_all, sig))
                    in_nights.add(int(round(t_bjd)))
            if len(in_vals) >= 3 and len(in_nights) >= 2:
                inv_v = sum(1.0 / (s * s) for _, s in in_vals)
                w_mean = sum(v / (s * s) for v, s in in_vals) / inv_v
                w_err = 1.0 / math.sqrt(inv_v)
                z = w_mean / w_err
                if best is None or z > best[0]:
                    best = (z, w_mean, w_err, len(in_vals), len(in_nights), P_try, tc_try)

    if best is None:
        return {'branch': branch, 'covered': False, 'n_in_window': 0, 'z_score': None, 'limit95_ppm': None}
    z, w_mean, w_err, n_pts, n_nights, P_best, tc_best = best
    return {
        'branch': branch,
        'covered': True,
        'window_hr': round(w_hr, 2),
        'n_in_window': n_pts,
        'n_distinct_nights': n_nights,
        'z_score': round(z, 3),
        'mean_amp_ppm': round(w_mean, 0),
        'err_ppm': round(w_err, 0),
        'limit95_ppm': round(max(0.0, w_mean) + 1.96 * w_err, 0),
        'best_period_days': round(P_best, 6),
        'best_tc0_bjd': round(tc_best, 5),
    }


def build_stacked_profile(sindices, best_tc0, best_P, max_half_days=0.65, bin_minutes=20.0):
    """Build a 20-minute phase-folded stacked profile around the best conjunction ephemeris for plotting."""
    if not sindices or best_tc0 is None or best_P is None:
        return []
    bin_d = bin_minutes / 1440.0
    n_bins = int(round(2.0 * max_half_days / bin_d))
    buckets = [[] for _ in range(n_bins)]
    for sidx in sindices:
        t0 = sidx['t_start']
        for dt, sci, err, n_c, _sap, _bkg, _cen in sidx['bins']:
            t_bjd = t0 + dt
            dph = ((t_bjd - best_tc0 + 0.5 * best_P) % best_P) - 0.5 * best_P
            if abs(dph) < max_half_days:
                # Subtract local out-of-pulse baseline in [0.25, 0.65] d if available
                idx = int((dph + max_half_days) / bin_d)
                if 0 <= idx < n_bins:
                    w = 1.0 / max(10.0, err) ** 2
                    buckets[idx].append((dph, sci, w, n_c))

    # Compute local baseline offset from flanks |dph| in [0.22, max_half_days]
    flank_vals = [sci for b in buckets for dph, sci, _w, _nc in b if abs(dph) >= 0.22]
    base_off = statistics.median(flank_vals) if flank_vals else 0.0

    out = []
    for i, b in enumerate(buckets):
        if not b:
            continue
        w_sum = sum(w for _, _, w, _ in b)
        dt_mean = sum(dph * w for dph, _, w, _ in b) / w_sum
        fl_mean = sum((sci - base_off) * w for _, sci, w, _ in b) / w_sum
        fl_err = 1.0 / math.sqrt(w_sum)
        out.append([round(dt_mean * 24.0, 3), round(fl_mean, 1), round(fl_err, 1), sum(nc for _, _, _, nc in b)])
    return out


def meets_kawahara_selection(ent):
    """Whether a target meets the published cuts of Kawahara et al. (arXiv:2612.16695), section 2.

    Uses the companion mass listed here. It cannot show whether they had usable photometry for the star.
    """
    def num(key, default):
        return ent[key] if ent.get(key) is not None else default
    g, logg = num('g_mag', 99.0), num('logg_cgs', -9.0)
    period, inc, s_inc = ent['period_days'], ent['inclination_deg'], num('inclination_err_deg', 99.0)
    m2 = num('m2_msun', -1.0)
    if not (g < 13.0 and num('significance', 0.0) > 10 and num('gof', 99.0) < 5
            and ent['parallax_mas'] / ent['parallax_err_mas'] > 10):
        return False
    first = (50 <= period <= 1000 and 80 <= inc <= 100 and s_inc < 5 and 0.3 <= m2 <= 1.4
             and (g < 12 or logg >= 3.5))
    second = 0.5 <= period < 3000 and 70 < inc < 110 and s_inc < 10 and 1.2 <= m2 <= 100 and logg >= 3.5
    return first or second


def vet_candidate_branch(res, crowding):
    """Apply automatic time-symmetry (flare), SAP/PDCSAP, background, and crowding diagnostics."""
    evs = res.get('events') or []
    if not evs:
        return {'passes_vetting': False, 'flags': ['no_covered_conjunctions']}
    flags = []
    asyms = [e['half_asymmetry'] for e in evs if e.get('half_asymmetry') is not None]
    tails = [e['post_tail_ratio'] for e in evs if e.get('post_tail_ratio') is not None]
    med_asym = statistics.median(asyms) if asyms else 0.0
    med_tail = statistics.median(tails) if tails else 0.0
    if med_asym > 0.70 or med_tail > 0.65:
        flags.append('asymmetric_flare_like_profile')
    if med_tail < -0.65:
        flags.append('post_event_eclipse_drop')

    sap_amps = [e['sap_amp_ppm'] for e in evs if e.get('sap_amp_ppm') is not None]
    sci_amp = res.get('median_amp_ppm') or 0.0
    if sap_amps and sci_amp > 0:
        med_sap = statistics.median(sap_amps)
        if med_sap < 0.35 * sci_amp:
            flags.append('sap_pdcsap_mismatch')

    # bkg_amp_ppm is fractional change of sky background relative to median sky background itself;
    # flag only severe >10% localized scattered-light spikes accompanied by SAP >> PDCSAP discrepancy
    bkg_amps = [abs(e.get('bkg_amp_ppm') or 0.0) for e in evs]
    if bkg_amps and statistics.median(bkg_amps) > 100000.0:
        flags.append('scattered_light_background_spike')

    fr42 = (crowding or {}).get('flux_ratio_42arcsec') or 0.0
    if fr42 > 0.5:
        flags.append(f'crowded_aperture_dilution_{fr42:.2f}')

    hard_fail = any(f in flags for f in (
        'asymmetric_flare_like_profile', 'post_event_eclipse_drop',
        'sap_pdcsap_mismatch', 'scattered_light_background_spike',
    ))
    return {
        'passes_vetting': not hard_fail,
        'median_half_asymmetry': round(med_asym, 3),
        'median_post_tail_ratio': round(med_tail, 3),
        'median_sap_amp_ppm': round(statistics.median(sap_amps), 1) if sap_amps else None,
        'flags': flags,
    }


def analyse_target(job):
    """Search one star. Takes (catalog entry, its photometry) so that stars can run in parallel."""
    ent, pstar = job
    sid = ent['source_id']
    thiele_check = None
    exp = lensing_expectations(ent)
    exp_far = lensing_expectations(ent, 'inferior')
    sindices = [prepare_sector_index(s) for s in (pstar.get('tess_sectors') or [])]
    ztf_obj = pstar.get('ztf') or {}

    if ent.get('thiele_innes_verification'):
        tv = ent['thiele_innes_verification']
        comp = thiele_innes_to_campbell(tv['a_mas'], tv['b_mas'], tv['f_mas'], tv['g_mas'])
        thiele_check = {
            'source_id': sid,
            'name': ent['name'],
            'computed': comp,
            'published': {
                'a0_mas': tv['published_a0_mas'],
                'inclination_deg': tv['published_inclination_deg'],
                'arg_periastron_deg': tv['published_arg_periastron_deg'],
                'pos_ascending_node_deg': tv['published_pos_ascending_node_deg'],
            },
            'max_abs_diff': max(
                abs(comp['a0_mas'] - tv['published_a0_mas']),
                abs(comp['inclination_deg'] - tv['published_inclination_deg']),
                abs(comp['arg_periastron_deg'] - tv['published_arg_periastron_deg']),
                abs(comp['pos_ascending_node_deg'] - tv['published_pos_ascending_node_deg']),
            ),
        }

    if ent.get('has_rv_phase', True):
        sup_tess = scan_tess_branch(ent, sindices, exp, 'superior')
        ctrl_tess = scan_tess_branch(ent, sindices, exp, 'inferior')
        lens_branches = [sup_tess]
        sup_ztf = scan_ztf_branch(ent, ztf_obj, exp, 'superior')
        ctrl_ztf = scan_ztf_branch(ent, ztf_obj, exp, 'inferior')
    else:
        # Pure astrometric orbit without RVs: either conjunction (90 or 270) could have the compact object in front;
        # quadrature phases (0 and 180) serve as the same-star non-conjunction negative control.
        c1 = scan_tess_branch(ent, sindices, exp, 'superior')
        c2 = scan_tess_branch(ent, sindices, exp_far, 'inferior')
        lens_branches = [c1, c2]  # either could be the lensing side, so both must be excluded
        sup_tess = c1 if ((c1.get('repeatable_score') or c1.get('single_event_z') or -99) >=
                          (c2.get('repeatable_score') or c2.get('single_event_z') or -99)) else c2
        q1 = scan_tess_branch(ent, sindices, exp, 'quadrature_1')
        q2 = scan_tess_branch(ent, sindices, exp, 'quadrature_2')
        ctrl_tess = q1 if ((q1.get('repeatable_score') or q1.get('single_event_z') or -99) >=
                           (q2.get('repeatable_score') or q2.get('single_event_z') or -99)) else q2

        z1 = scan_ztf_branch(ent, ztf_obj, exp, 'superior')
        z2 = scan_ztf_branch(ent, ztf_obj, exp_far, 'inferior')
        sup_ztf = z1 if ((z1.get('z_score') or -99) >= (z2.get('z_score') or -99)) else z2
        zq1 = scan_ztf_branch(ent, ztf_obj, exp, 'quadrature_1')
        zq2 = scan_ztf_branch(ent, ztf_obj, exp, 'quadrature_2')
        ctrl_ztf = zq1 if ((zq1.get('z_score') or -99) >= (zq2.get('z_score') or -99)) else zq2

    if sup_tess['branch'] == 'inferior':
        exp = exp_far  # report the model for the conjunction that is listed
    vet = vet_candidate_branch(sup_tess, ent.get('crowding'))
    vet_ctrl = vet_candidate_branch(ctrl_tess, ent.get('crowding'))
    rec = {
        'source_id': sid,
        'name': ent['name'],
        'tic': ent.get('tic'),
        'stratum': ent['stratum'],
        'role': ent['role'],
        'prior_ref': ent.get('prior_ref'),
        'catalog_table': ent['catalog_table'],
        'solution_type': ent['solution_type'],
        'combination_method': ent.get('combination_method'),
        'bh_confidence_level': ent.get('bh_confidence_level'),
        'has_rv_phase': ent.get('has_rv_phase', True),
        'g_mag': ent['g_mag'],
        'tmag': ent.get('tmag'),
        'ra': ent['ra'],
        'dec': ent['dec'],
        'parallax_mas': ent['parallax_mas'],
        'period_days': ent['period_days'],
        'period_err_days': ent['period_err_days'],
        'eccentricity': ent['eccentricity'],
        'inclination_deg': ent['inclination_deg'],
        'inclination_err_deg': ent['inclination_err_deg'],
        'arg_periastron_deg': ent['arg_periastron_deg'],
        'rv_semi_amplitude_kms': ent.get('rv_semi_amplitude_kms'),
        'fluxratio_upper': ent.get('fluxratio_upper'),
        'teff_k': ent.get('teff_k'),
        'logg_cgs': ent.get('logg_cgs'),
        'ruwe': ent.get('ruwe'),
        'gaia_vari_eclipsing_flag': ent.get('gaia_vari_eclipsing_flag', False),
        'sigma_t_2022_days': ent['sigma_t_2022_days'],
        'n_tess_sectors_total': ent.get('n_tess_sectors_total', 0),
        'n_tess_sectors_near_conjunction': ent.get('n_tess_sectors_near_conjunction', 0),
        'n_ztf_epochs': ent.get('n_ztf_epochs', 0),
        'crowding': ent.get('crowding'),
        'model': exp,
        'tess_superior': sup_tess,
        'tess_anti_control': ctrl_tess,
        'ztf_superior': sup_ztf,
        'ztf_anti_control': ctrl_ztf,
        'every_lensing_branch_excluded': all(b['excludes_central_pulse'] for b in lens_branches),
        'meets_kawahara_selection': meets_kawahara_selection(ent),
        'vetting': vet,
        'vetting_anti_control': vet_ctrl,
    }
    return rec, thiele_check


def run(catalog, photometry):
    stars_phot = photometry['stars']
    jobs = [(ent, stars_phot.get(ent['source_id'], {})) for ent in catalog['entries']]
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        done = list(pool.map(analyse_target, jobs, chunksize=4))
    results = [rec for rec, _ in done]
    thiele_checks = [check for _, check in done if check]

    # Calibrate empirical false-alarm distribution across both mandatory negative controls
    # Apply the same vetting filter to negative controls as to search targets (apples-to-apples)
    anti_scores = [
        r['tess_anti_control']['repeatable_score']
        for r in results
        if r['role'] == 'search_target' and r['tess_anti_control']['repeatable_score'] is not None
    ]
    anti_scores_vetted = [
        r['tess_anti_control']['repeatable_score']
        for r in results
        if r['role'] == 'search_target'
        and r['tess_anti_control']['repeatable_score'] is not None
        and r['vetting_anti_control']['passes_vetting']
    ]
    inc_ctrl_scores = []
    inc_ctrl_scores_vetted = []
    for r in results:
        if r['role'] == 'inclination_control':
            if r['tess_superior']['repeatable_score'] is not None:
                inc_ctrl_scores.append(r['tess_superior']['repeatable_score'])
                if r['vetting']['passes_vetting']:
                    inc_ctrl_scores_vetted.append(r['tess_superior']['repeatable_score'])
            if r['tess_anti_control']['repeatable_score'] is not None:
                inc_ctrl_scores.append(r['tess_anti_control']['repeatable_score'])
                if r['vetting_anti_control']['passes_vetting']:
                    inc_ctrl_scores_vetted.append(r['tess_anti_control']['repeatable_score'])

    all_null_scores = anti_scores_vetted + inc_ctrl_scores_vetted
    max_anti = max(anti_scores) if anti_scores else 0.0
    max_anti_vetted = max(anti_scores_vetted) if anti_scores_vetted else 0.0
    max_inc = max(inc_ctrl_scores) if inc_ctrl_scores else 0.0
    max_inc_vetted = max(inc_ctrl_scores_vetted) if inc_ctrl_scores_vetted else 0.0
    max_null = max(all_null_scores) if all_null_scores else 0.0
    calibrated_threshold = max(MIN_SCORE_FLOOR, round(max_null + 0.5, 2))

    ztf_null_scores = [
        r['ztf_anti_control']['z_score']
        for r in results
        if r['role'] in ('search_target', 'inclination_control') and r['ztf_anti_control'].get('z_score') is not None
    ] + [
        r['ztf_superior']['z_score']
        for r in results
        if r['role'] == 'inclination_control' and r['ztf_superior'].get('z_score') is not None
    ]
    max_ztf_null = max(ztf_null_scores) if ztf_null_scores else 0.0
    ztf_threshold = max(5.0, round(max_ztf_null + 0.5, 2))

    # Classify every benchmark and search target against the calibrated threshold and build stacked profiles for key stars
    for r in results:
        sup = r['tess_superior']
        score = sup.get('repeatable_score')
        sz = sup.get('single_event_z')
        z_ztf = r['ztf_superior'].get('z_score')
        passes_tess = bool(score is not None and score >= calibrated_threshold and r['vetting']['passes_vetting'])
        passes_ztf = bool(z_ztf is not None and z_ztf >= ztf_threshold)
        r['detected_repeatable_tess'] = passes_tess
        r['detected_ztf'] = passes_ztf
        r['detected'] = passes_tess or passes_ztf

        r['excludes_central_transit'] = not r['detected'] and r.pop('every_lensing_branch_excluded')

        # Save stacked TESS pulse profile for positive controls, passing targets, or top leads (score >= 4.2 or single_z >= 4.0)
        if (r['role'] in ('positive_control', 'literature_bh_benchmark') or r['detected']
                or (score is not None and score >= 4.2) or (sz is not None and sz >= 4.0)):
            pstar = stars_phot.get(r['source_id'], {})
            sindices = [prepare_sector_index(s) for s in (pstar.get('tess_sectors') or [])]
            r['stacked_profile_20min'] = build_stacked_profile(
                sindices, sup.get('best_tc0_bjd'), sup.get('best_period_days')
            )

    search_targets = [r for r in results if r['role'] == 'search_target']
    benchmarks = [r for r in results if r['role'] in ('positive_control', 'literature_bh_benchmark')]
    inc_controls = [r for r in results if r['role'] == 'inclination_control']

    tess_covered = [r for r in search_targets if r['tess_superior']['covered']]
    tess_multi = [r for r in search_targets if (r['tess_superior']['n_events'] or 0) >= 2]
    tess_single = [r for r in search_targets if (r['tess_superior']['n_events'] or 0) == 1]
    ztf_covered = [r for r in search_targets if r['ztf_superior']['covered']]
    ztf_rescued = [r for r in search_targets if not r['tess_superior']['covered'] and r['ztf_superior']['covered']]
    central_excluded = [r for r in search_targets if r['excludes_central_transit']]
    new_detections = [r for r in search_targets if r['detected']]

    def below_threshold(branch, vetting):
        """Weak brightening that survives the shape checks. The same rule is applied to the comparison scores."""
        return vetting['passes_vetting'] and (
            (branch.get('repeatable_score') or 0.0) >= 4.5 or (branch.get('single_event_z') or 0.0) >= 4.0)

    subthreshold_leads = [r for r in search_targets
                          if not r['detected'] and below_threshold(r['tess_superior'], r['vetting'])]
    n_control_weak = sum(below_threshold(r['tess_anti_control'], r['vetting_anti_control']) for r in search_targets)

    def conjunction_sectors(r):
        return len({e['sector'] for e in r['tess_superior']['events']})

    above_but_rejected = [
        r for r in search_targets if not r['vetting']['passes_vetting'] and max(
            r['tess_superior'].get('repeatable_score') or 0.0,
            r['tess_superior'].get('single_event_z') or 0.0) >= calibrated_threshold]

    full_coverage = [r for r in search_targets if r['tess_superior']['timing_coverage_fraction'] >= 1.0
                     and r['tess_superior']['timing_range_complete']]
    ztf_error_share = [ZTF_TIME_ERROR_S / 3600.0 / r['model']['central_crossing_hr'] for r in ztf_covered]

    summary = {
        'n_benchmarks': len(benchmarks),
        'n_search_targets': len(search_targets),
        'n_inclination_controls': len(inc_controls),
        'n_tess_covered_targets': len(tess_covered),
        'n_tess_multi_conjunction_targets': len(tess_multi),
        'n_tess_single_conjunction_targets': len(tess_single),
        'n_ztf_covered_targets': len(ztf_covered),
        'n_ztf_only_rescued_targets': len(ztf_rescued),
        'n_any_photometry_covered_targets': sum(1 for r in search_targets if r['tess_superior']['covered'] or r['ztf_superior']['covered']),
        'n_lt10_conjunction_sectors': sum(1 for r in search_targets if conjunction_sectors(r) < 10),
        'n_meeting_kawahara_selection': sum(1 for r in search_targets if r['meets_kawahara_selection']),
        'n_outside_kawahara_selection': sum(1 for r in search_targets if not r['meets_kawahara_selection']),
        'n_full_timing_coverage_targets': len(full_coverage),
        'ztf_time_standard': 'heliocentric MJD (UTC), not corrected to barycentric',
        'ztf_time_error_s': ZTF_TIME_ERROR_S,
        'ztf_time_error_max_share_of_crossing': round(max(ztf_error_share), 4) if ztf_error_share else None,
        'threshold_note': ('Set 0.5 above the highest comparison score that passed the shape checks. No comparison '
                           'score can pass it, so that says nothing about the false-alarm rate.'),
        'calibrated_tess_threshold': calibrated_threshold,
        'calibrated_ztf_threshold': ztf_threshold,
        'negative_controls': {
            'anti_conjunction_n_tested': len(anti_scores),
            'anti_conjunction_n_vetted': len(anti_scores_vetted),
            'anti_conjunction_max_score': round(max_anti, 3),
            'anti_conjunction_vetted_max_score': round(max_anti_vetted, 3),
            'anti_conjunction_median_score': round(statistics.median(anti_scores), 3) if anti_scores else None,
            'inclination_control_n_stars': len(inc_controls),
            'inclination_control_n_branch_tests': len(inc_ctrl_scores),
            'inclination_control_max_score': round(max_inc, 3),
            'inclination_control_vetted_max_score': round(max_inc_vetted, 3),
            'inclination_control_median_score': round(statistics.median(inc_ctrl_scores), 3) if inc_ctrl_scores else None,
            'ztf_null_n_tests': len(ztf_null_scores),
            'ztf_null_max_z': round(max_ztf_null, 3),
        },
        'n_above_threshold_but_failed_shape_checks': len(above_but_rejected),
        'above_threshold_but_failed_ids': [r['source_id'] for r in above_but_rejected],
        'n_new_detections': len(new_detections),
        'new_detection_ids': [r['source_id'] for r in new_detections],
        'n_weak_comparison_scores_same_rule': n_control_weak,
        'n_subthreshold_or_single_leads': len(subthreshold_leads),
        'subthreshold_lead_ids': [r['source_id'] for r in subthreshold_leads],
        'n_central_transit_excluded': len(central_excluded),
        'median_limit95_undiluted_ppm': (
            round(statistics.median([r['tess_superior']['limit95_undiluted_ppm']
                                     for r in tess_covered if r['tess_superior']['limit95_undiluted_ppm'] is not None]), 1)
            if any(r['tess_superior']['limit95_undiluted_ppm'] is not None for r in tess_covered) else None
        ),
    }

    return {
        'title': 'Do edge-on dark companions in Gaia DR4 beyond the bright-star TESS cut magnify their stars at conjunction?',
        'retrieved': catalog.get('retrieved'),
        'release': catalog.get('release'),
        'sources': catalog.get('sources'),
        'selection': catalog.get('selection'),
        'counts_by_stratum': catalog.get('counts_by_stratum'),
        'thiele_innes_verification': thiele_checks,
        'summary': summary,
        'benchmarks': benchmarks,
        'targets': search_targets,
        'inclination_controls': inc_controls,
    }


def rounded(obj):
    if isinstance(obj, float):
        return round(obj, 6) if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rounded(v) for v in obj]
    return obj


def load_photometry():
    with lzma.open(PHOT_PATH, 'rt', encoding='utf-8') as packed:
        return json.load(packed)


def compact(out):
    """One record per line, without per-event details for the comparison tests."""
    for group in ('benchmarks', 'targets', 'inclination_controls'):
        for r in out[group]:
            r['tess_anti_control'].pop('events', None)
            if group == 'inclination_controls':
                r['tess_superior'].pop('events', None)
    parts = []
    for key, value in rounded(out).items():
        if key in ('benchmarks', 'targets', 'inclination_controls'):
            rows = ',\n'.join(json.dumps(r, separators=(',', ':')) for r in value)
            parts.append(f'{json.dumps(key)}: [\n{rows}\n]')
        else:
            parts.append(f'{json.dumps(key)}: {json.dumps(value, indent=1)}')
    return '{\n' + ',\n'.join(parts) + '\n}\n'


def main():
    catalog = json.loads(CATALOG_PATH.read_text())
    photometry = load_photometry()
    out = run(catalog, photometry)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(compact(out))
    s = out['summary']
    b_txt = ', '.join(
        f"{b['name']}: score={b['tess_superior']['repeatable_score']}"
        for b in out['benchmarks']
    )
    print(f"Benchmarks: {b_txt}")
    print(
        f"Searched {s['n_search_targets']} targets ({s['n_tess_covered_targets']} TESS, {s['n_ztf_covered_targets']} ZTF; "
        f"{s['n_ztf_only_rescued_targets']} ZTF-only). Threshold={s['calibrated_tess_threshold']} "
        f"(max anti-conj={s['negative_controls']['anti_conjunction_max_score']}, "
        f"max i<=60 ctrl={s['negative_controls']['inclination_control_max_score']}). "
        f"Detections={s['n_new_detections']}, leads={s['n_subthreshold_or_single_leads']}, "
        f"central transits ruled out={s['n_central_transit_excluded']}."
    )


if __name__ == '__main__':
    main()
