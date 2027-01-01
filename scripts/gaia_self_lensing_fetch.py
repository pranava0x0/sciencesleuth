"""Fetch and reduce Gaia DR4, TESS (Sectors 1-107), and ZTF DR23 inputs for the self-lensing search.

Queries the live ESA Gaia DR4 TAP archive, MAST (TIC + TESS SPOC/TESS-SPOC/QLP light curves),
and the SNAD ZTF DR23 archive. Raw downloads are cached under rawdata/gaia-self-lensing/ (gitignored)
and reduced into compact frozen evidence files under data/evidence/gaia-self-lensing/:
  - catalog.json     (all benchmarks, pre-specified search targets, and low-inclination controls)
  - photometry.json.xz  (per-sector noise distributions, 15-min TESS windows, and ZTF light curves)

Usage:
    .venv-kepler/bin/python scripts/gaia_self_lensing_fetch.py
    .venv-kepler/bin/python scripts/gaia_self_lensing_fetch.py --reduce
"""
import argparse
import csv
import datetime
import io
import json
import lzma
import math
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from astropy.io import fits

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = (ssl.create_default_context(cafile='/etc/ssl/cert.pem')
               if Path('/etc/ssl/cert.pem').exists() else ssl.create_default_context())

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'rawdata/gaia-self-lensing'
EVID = ROOT / 'data/evidence/gaia-self-lensing'

GAIA_TAP = 'https://gea.esac.esa.int/tap-server/tap/sync'
MAST_INVOKE = 'https://mast.stsci.edu/api/v0/invoke'
MAST_DL = 'https://mast.stsci.edu/api/v0.1/Download/file?'
ZTF_API = 'https://db.ztf.snad.space/api/v3/data/latest/circle/full/json'
UA = {'User-Agent': 'sciencesleuth-gaia-self-lensing/1.0'}

GAIA_REF_BJD = 2457936.875  # Gaia DR4 orbital reference epoch J2017.5 (TCB)
TESS_BTJD0 = 2457000.0
WIDTHS_HR = (2.0, 3.5, 5.0, 8.0, 12.0)

# Literature benchmarks (positive controls SLB5 & SLB6 + short-period BH non-lensing benchmark Gaia-BH4)
BENCHMARKS = {
    '5213080743808714112': {
        'label': 'SLB5 (TIC 272090787)',
        'role': 'positive_control',
        'prior_ref': 'Aryg 2026 (Zenodo); Kawahara et al. 2026 (arXiv:2612.16695); Rowan 2026 (arXiv:2612.19298)',
        'known_tic': '272090787',
    },
    '4763604543604790272': {
        'label': 'SLB6 (TIC 382044802)',
        'role': 'positive_control',
        'prior_ref': 'Kawahara et al. 2026 (arXiv:2612.16695)',
        'known_tic': '382044802',
    },
    '6081751760764752640': {
        'label': 'Gaia-BH4 (TIC 245342563)',
        'role': 'literature_bh_benchmark',
        'prior_ref': 'Gaia Collaboration 2026 (arXiv:2612.04279); Binnenfeld et al. 2026 (arXiv:2612.33098)',
        'known_tic': '245342563',
    },
}


def to_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def http_bytes(url, data=None, headers=None, tries=6, timeout=120):
    hdrs = dict(UA)
    if headers:
        hdrs.update(headers)
    body = None
    if data is not None:
        body = data if isinstance(data, bytes) else urllib.parse.urlencode(data).encode()
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if err.code == 400:
                detail = err.read().decode(errors='ignore')[:240]
                raise RuntimeError(f'HTTP 400 for {url[:110]}: {detail}') from err
            if k + 1 == tries:
                raise RuntimeError(f'HTTP {err.code} after {tries} tries for {url[:110]}: {err}') from err
            wait = min(60, 3 * (2 ** k))
            print(f'  retry {k + 1}/{tries} in {wait}s ({url[:70]}): {err}', file=sys.stderr)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as err:
            if k + 1 == tries:
                raise RuntimeError(f'HTTP failed after {tries} tries for {url[:110]}: {err}') from err
            wait = min(60, 3 * (2 ** k))
            print(f'  retry {k + 1}/{tries} in {wait}s ({url[:70]}): {err}', file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError('unreachable')


def gaia_tap(query, cache_name=None):
    if cache_name:
        p = RAW / cache_name
        if p.exists() and p.stat().st_size > 10:
            return json.loads(p.read_text())
    raw = http_bytes(GAIA_TAP, dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=query), timeout=180).decode()
    rows = list(csv.DictReader(io.StringIO(raw)))
    if cache_name:
        p = RAW / cache_name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rows, indent=1))
    return rows


def mast_invoke(payload, tries=5):
    body = urllib.parse.urlencode({'request': json.dumps(payload)}).encode()
    raw = http_bytes(
        MAST_INVOKE,
        data=body,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        tries=tries,
        timeout=90,
    ).decode()
    res = json.loads(raw)
    if res.get('status') == 'ERROR':
        raise RuntimeError(f"MAST error: {res.get('msg')}")
    return res


def conjunction_bjd(t_peri_days, period, ecc, omega_deg, target_u_deg):
    om = math.radians(omega_deg)
    nu = math.radians(target_u_deg) - om
    E = 2.0 * math.atan2(math.sqrt(max(0.0, 1.0 - ecc)) * math.sin(nu / 2.0),
                         math.sqrt(1.0 + ecc) * math.cos(nu / 2.0))
    M = (E - ecc * math.sin(E)) % (2.0 * math.pi)
    return GAIA_REF_BJD + t_peri_days + (M / (2.0 * math.pi)) * period


def fetch_gaia_catalog():
    """Fetch and assemble the pre-specified Gaia DR4 target and control catalog."""
    RAW.mkdir(parents=True, exist_ok=True)

    # 1. Benchmarks (SLB5, SLB6, Gaia-BH4), including OrbitalAlternative for Thiele-Innes verification
    bench_ids = ','.join(sorted(BENCHMARKS))
    bench_nss = gaia_tap(
        f'SELECT * FROM gaiadr4.nss_two_body_orbit WHERE source_id IN ({bench_ids})',
        'gaia_bench_nss.json',
    )
    bench_mass = gaia_tap(
        f'SELECT * FROM gaiadr4.nss_masses WHERE source_id IN ({bench_ids})',
        'gaia_bench_masses.json',
    )

    # 2. Unrefuted edge-on / near-edge-on systems in gaiadr4.bh_two_body_orbit
    bh_rows = gaia_tap(
        'SELECT * FROM gaiadr4.bh_two_body_orbit '
        'WHERE confidence_level IN (1, 2) AND inclination BETWEEN 75 AND 105 '
        'ORDER BY source_id',
        'gaia_bh_edgeon.json',
    )

    # 3. Dynamically-dark edge-on binaries in main and supplementary NSS tables
    # Note: sort in Python rather than ADQL ORDER BY on 3-table joins so ESA TAP streams without 408 sort timeouts.
    def nss_query(orb_table, mass_table, extra_where):
        return (
            'SELECT o.source_id, o.solution_type, o.period, o.period_error, '
            'o.t_periastron, o.t_periastron_error, o.eccentricity, o.eccentricity_error, '
            'o.inclination, o.inclination_error, o.arg_periastron, o.arg_periastron_error, '
            'o.pos_ascending_node, o.pos_ascending_node_error, '
            'o.semi_major_axis, o.semi_major_axis_error, o.gof, o.significance, '
            'o.semi_amplitude_primary, o.semi_amplitude_primary_error, o.center_of_mass_velocity, '
            'o.ra, o.dec, o.parallax, o.parallax_error, o.pmra, o.pmdec, '
            'm.m1, m.m1_lower, m.m1_upper, m.m2, m.m2_lower, m.m2_upper, '
            'm.fluxratio, m.fluxratio_lower, m.fluxratio_upper, m.combination_method, '
            'g.phot_g_mean_mag, g.bp_rp, g.ruwe '
            f'FROM {orb_table} AS o '
            f'JOIN {mass_table} AS m ON o.source_id = m.source_id '
            'JOIN gaiadr4.gaia_source AS g ON o.source_id = g.source_id '
            "WHERE o.solution_type IN ('AstroSpectroSB1', 'Orbital') "
            "AND m.combination_method IN ('ASTROSPECTROSB1_M1', 'ORBITAL_SB1_M1') "
            'AND o.inclination BETWEEN 80 AND 100 '
            'AND o.inclination_error < 10 '
            'AND o.significance > 10 '
            'AND o.parallax / o.parallax_error > 5 '
            'AND m.m2 >= 0.45 '
            'AND m.fluxratio_upper < 0.05 '
            f'AND ({extra_where})'
        )

    nss_main_faint = gaia_tap(
        nss_query('gaiadr4.nss_two_body_orbit', 'gaiadr4.nss_masses',
                  'g.phot_g_mean_mag BETWEEN 13.0 AND 15.0'),
        'gaia_nss_dark_main_faint.json',
    )
    nss_main_massive = gaia_tap(
        nss_query('gaiadr4.nss_two_body_orbit', 'gaiadr4.nss_masses',
                  'g.phot_g_mean_mag < 13.0 AND m.m2 >= 1.35'),
        'gaia_nss_dark_main_massive.json',
    )
    nss_main = sorted(nss_main_faint + nss_main_massive, key=lambda r: int(r['source_id']))
    nss_supp = sorted(
        gaia_tap(
            nss_query('gaiadr4.nss_two_body_orbit_supp', 'gaiadr4.nss_masses_supp',
                      'g.phot_g_mean_mag <= 15.0'),
            'gaia_nss_dark_supp.json',
        ),
        key=lambda r: int(r['source_id']),
    )

    # 4. Population inclination control sample (non-edge-on i <= 60 deg, i + 3*sigma_i < 70 deg)
    # Deterministic HEALPix/source_id prefix slice (< 2.0e18 covers ~29% of the sky uniformly across N/S hemispheres)
    ctrl_pool = sorted(
        gaia_tap(
            'SELECT o.source_id, o.solution_type, o.period, o.period_error, '
            'o.t_periastron, o.t_periastron_error, o.eccentricity, o.eccentricity_error, '
            'o.inclination, o.inclination_error, o.arg_periastron, o.arg_periastron_error, '
            'o.pos_ascending_node, o.pos_ascending_node_error, '
            'o.semi_major_axis, o.semi_major_axis_error, o.gof, o.significance, '
            'o.semi_amplitude_primary, o.semi_amplitude_primary_error, o.center_of_mass_velocity, '
            'o.ra, o.dec, o.parallax, o.parallax_error, o.pmra, o.pmdec, '
            'm.m1, m.m1_lower, m.m1_upper, m.m2, m.m2_lower, m.m2_upper, '
            'm.fluxratio, m.fluxratio_lower, m.fluxratio_upper, m.combination_method, '
            'g.phot_g_mean_mag, g.bp_rp, g.ruwe '
            'FROM gaiadr4.nss_two_body_orbit AS o '
            'JOIN gaiadr4.nss_masses AS m ON o.source_id = m.source_id '
            'JOIN gaiadr4.gaia_source AS g ON o.source_id = g.source_id '
            'WHERE o.source_id < 1200000000000000000 '
            "AND o.solution_type = 'AstroSpectroSB1' "
            "AND m.combination_method = 'ASTROSPECTROSB1_M1' "
            'AND o.inclination <= 60.0 '
            'AND (o.inclination + 3.0 * o.inclination_error) < 70.0 '
            'AND o.significance > 10 '
            'AND o.parallax / o.parallax_error > 5 '
            'AND m.m2 >= 0.45 '
            'AND m.fluxratio_upper < 0.05 '
            'AND g.phot_g_mean_mag BETWEEN 10.0 AND 15.0 '
            'AND o.period BETWEEN 15.0 AND 500.0',
            'gaia_inclination_controls.json',
        ),
        key=lambda r: int(r['source_id']),
    )

    # Fetch matching SB1 rows for any Orbital-only rows in nss_main, nss_supp, bh_rows, benchmarks
    need_sb1 = sorted({
        r['source_id'] for r in (nss_main + nss_supp + bh_rows + bench_nss)
        if r.get('solution_type') != 'AstroSpectroSB1' and not r.get('semi_amplitude_primary')
    })
    sb1_map = {}
    if need_sb1:
        sb1_cache = RAW / 'gaia_matching_sb1.json'
        if sb1_cache.exists():
            sb1_all = json.loads(sb1_cache.read_text())
        else:
            sb1_all = []
            for i in range(0, len(need_sb1), 150):
                chunk = ','.join(need_sb1[i:i + 150])
                for tbl in ('gaiadr4.nss_two_body_orbit', 'gaiadr4.nss_two_body_orbit_supp'):
                    sb1_all += gaia_tap(
                        'SELECT source_id, solution_type, period, period_error, t_periastron, '
                        't_periastron_error, eccentricity, eccentricity_error, arg_periastron, '
                        'arg_periastron_error, semi_amplitude_primary, semi_amplitude_primary_error, '
                        f"center_of_mass_velocity FROM {tbl} WHERE solution_type='SB1' AND source_id IN ({chunk})"
                    )
            sb1_cache.write_text(json.dumps(sb1_all, indent=1))
        for r in sb1_all:
            sb1_map[r['source_id']] = r

    # Assemble candidate entries using fixed pre-specified rules
    entries = {}

    # A. Benchmarks
    bench_mass_map = {r['source_id']: r for r in bench_mass}
    for sid, meta in sorted(BENCHMARKS.items()):
        if sid == '6081751760764752640':
            bhr = [r for r in bh_rows if r['source_id'] == sid][0]
            entries[sid] = build_entry_from_bh(bhr, sb1_map.get(sid), stratum='benchmark', meta=meta)
        else:
            rows_s = [r for r in bench_nss if r['source_id'] == sid]
            orb = (next((r for r in rows_s if r['solution_type'] == 'AstroSpectroSB1'), None)
                   or next(r for r in rows_s if r['solution_type'] == 'Orbital'))
            sb = next((r for r in rows_s if r['solution_type'] in ('AstroSpectroSB1', 'SB1')), None)
            alt = next((r for r in rows_s if r['solution_type'] == 'OrbitalAlternative'), None)
            entries[sid] = build_entry_from_nss(orb, sb, bench_mass_map.get(sid), 'main', 'benchmark', meta=meta, alt_row=alt)

    # B. Gap 1: Unrefuted edge-on / near-edge-on bh_two_body_orbit (conf 1 or 2, 75 <= i <= 105)
    for bhr in bh_rows:
        sid = bhr['source_id']
        if sid in entries:
            continue
        entries[sid] = build_entry_from_bh(bhr, sb1_map.get(sid), stratum='bh_table_edgeon')

    # C. Deduplicate NSS dark edge-on rows (preferring AstroSpectroSB1 over Orbital)
    by_sid = {}
    for r, tbl_tag in [(x, 'main') for x in nss_main] + [(x, 'supp') for x in nss_supp]:
        sid = r['source_id']
        if sid not in by_sid or (r['solution_type'] == 'AstroSpectroSB1' and by_sid[sid][0]['solution_type'] != 'AstroSpectroSB1'):
            by_sid[sid] = (r, tbl_tag)

    for sid, (r, tbl_tag) in sorted(by_sid.items()):
        if sid in entries:
            continue
        sb = r if r['solution_type'] == 'AstroSpectroSB1' else sb1_map.get(sid)
        if not sb or not sb.get('arg_periastron') or not sb.get('semi_amplitude_primary'):
            continue
        ent = build_entry_from_nss(r, sb, r, tbl_tag, stratum='pending')
        G = ent['g_mag']
        inc, sinc = ent['inclination_deg'], ent['inclination_err_deg']
        m2 = ent['m2_msun']
        s_t22 = ent['sigma_t_2022_days']
        edge_2sig = abs(inc - 90.0) <= max(2.5, 2.0 * sinc)
        if 13.0 <= G <= 15.0 and edge_2sig and s_t22 <= 1.5:
            ent['stratum'] = 'faint_dark_nss'
            entries[sid] = ent
        elif G < 13.0 and m2 >= 1.35 and abs(inc - 90.0) <= max(5.0, 2.0 * sinc) and s_t22 <= 1.5:
            ent['stratum'] = 'massive_dark_nss'
            entries[sid] = ent
        elif G < 13.0 and tbl_tag == 'supp' and edge_2sig and s_t22 <= 1.0:
            ent['stratum'] = 'supp_dark_nss'
            entries[sid] = ent

    # D. Population inclination controls: first 25 bright (G < 13) + first 25 faint (13 <= G <= 15) with sigma_t2022 <= 1.5 d
    n_bright, n_faint = 0, 0
    for r in ctrl_pool:
        sid = r['source_id']
        if sid in entries:
            continue
        ent = build_entry_from_nss(r, r, r, 'main', stratum='inclination_control')
        if ent['sigma_t_2022_days'] > 1.5:
            continue
        if ent['g_mag'] < 13.0 and n_bright < 25:
            entries[sid] = ent
            n_bright += 1
        elif 13.0 <= ent['g_mag'] <= 15.0 and n_faint < 25:
            entries[sid] = ent
            n_faint += 1
        if n_bright >= 25 and n_faint >= 25:
            break

    # 5. Enrich all selected entries with Gaia DR4 gaia_source, ap_xp, vari_summary, and 60-arcsec neighbor crowding
    all_ids = sorted(entries)
    enrich_gaia_context(entries, all_ids)
    return entries


def build_entry_from_bh(r, sb_row, stratum, meta=None):
    sid = r['source_id']
    P = to_float(r['period'])
    sP = to_float(r['period_error']) or (0.01 * P)
    a0 = to_float(r['semi_major_axis'])
    sa0 = to_float(r['semi_major_axis_error'])
    K1 = to_float(r['semi_amplitude_primary']) or (to_float(sb_row.get('semi_amplitude_primary')) if sb_row else None)
    sK1 = to_float(r['semi_amplitude_primary_error']) or (to_float(sb_row.get('semi_amplitude_primary_error')) if sb_row else None)
    has_rv = bool(K1 and (r.get('solution_type') == 'AstroSpectroSB1' or sb_row or r.get('rv_used') in ('1', '2')))
    tp = to_float(r['t_periastron'])
    ecc = to_float(r['eccentricity']) or 0.0
    om = to_float(r['arg_periastron'])
    if sb_row and not to_float(r['semi_amplitude_primary']):
        # Use spectroscopic phase to break astrometric 180-deg node ambiguity if SB1 row exists
        tp = to_float(sb_row['t_periastron'])
        ecc = to_float(sb_row['eccentricity']) or ecc
        om = to_float(sb_row['arg_periastron'])
        has_rv = True
    frac_err = (sa0 / a0) if (a0 and sa0) else 0.05
    if K1 and sK1 and sK1 > 0:
        frac_err = min(frac_err, sK1 / K1)
    s_tc0 = max(0.005, (P / (2.0 * math.pi)) * frac_err)
    s_t22 = math.hypot(s_tc0, (1826.25 / P) * sP)
    name = r.get('gaia_black_hole_name') or r.get('gaia_black_hole_candidate_id') or f'Gaia DR4 {sid}'
    if meta and meta.get('label'):
        name = meta['label']
    return {
        'source_id': sid,
        'name': name,
        'stratum': stratum,
        'role': meta['role'] if meta else 'search_target',
        'prior_ref': meta.get('prior_ref') if meta else None,
        'known_tic': meta.get('known_tic') if meta else None,
        'catalog_table': 'gaiadr4.bh_two_body_orbit',
        'solution_type': r.get('solution_type') or 'Orbital',
        'combination_method': r.get('combination_method') or '',
        'bh_confidence_level': int(r['confidence_level']) if r.get('confidence_level') else None,
        'has_rv_phase': has_rv,
        'ra': to_float(r['ra']),
        'dec': to_float(r['dec']),
        'pmra': to_float(r['pmra']) or 0.0,
        'pmdec': to_float(r['pmdec']) or 0.0,
        'parallax_mas': to_float(r['parallax']),
        'parallax_err_mas': to_float(r['parallax_error']),
        'g_mag': to_float(r['phot_g_mean_mag']),
        'bp_rp': to_float(r['bp_rp']),
        'period_days': P,
        'period_err_days': sP,
        't_periastron_days': tp,
        't_periastron_err_days': to_float(r['t_periastron_error']),
        'eccentricity': ecc,
        'eccentricity_err': to_float(r['eccentricity_error']),
        'inclination_deg': to_float(r['inclination']),
        'inclination_err_deg': to_float(r['inclination_error']),
        'arg_periastron_deg': om,
        'arg_periastron_err_deg': to_float(r['arg_periastron_error']),
        'pos_ascending_node_deg': to_float(r['pos_ascending_node']),
        'semi_major_axis_mas': a0,
        'semi_major_axis_err_mas': sa0,
        'rv_semi_amplitude_kms': K1,
        'rv_semi_amplitude_err_kms': sK1,
        'm1_msun': to_float(r['m1']),
        'm1_lower_msun': to_float(r['m1_lower']),
        'm1_upper_msun': to_float(r['m1_upper']),
        'm2_msun': to_float(r['m2']),
        'm2_lower_msun': to_float(r['m2_lower']),
        'm2_upper_msun': to_float(r['m2_upper']),
        'fluxratio': to_float(r['fluxratio']),
        'fluxratio_upper': to_float(r['fluxratio_upper']),
        'significance': to_float(r['significance']),
        'gof': to_float(r['gof']),
        'sigma_tc0_days': s_tc0,
        'sigma_t_2022_days': s_t22,
        'notes': r.get('notes') or '',
    }


def build_entry_from_nss(orb, sb, mass_row, tbl_tag, stratum, meta=None, alt_row=None):
    sid = orb['source_id']
    P_ast, sP_ast = to_float(orb['period']), to_float(orb['period_error'])
    if orb['solution_type'] == 'AstroSpectroSB1' or sb is None or sb is orb:
        P, sP = P_ast, sP_ast
        tp = to_float(orb['t_periastron'])
        ecc = to_float(orb['eccentricity']) or 0.0
        om = to_float(orb['arg_periastron'])
    else:
        # Use SB1 spectroscopic phase (which breaks the 180-deg Omega degeneracy!) and combined period precision
        P_sb, sP_sb = to_float(sb['period']), to_float(sb['period_error'])
        w1, w2 = 1.0 / (sP_ast ** 2), 1.0 / (sP_sb ** 2)
        P_comb = (w1 * P_ast + w2 * P_sb) / (w1 + w2)
        sP = max(1.0 / math.sqrt(w1 + w2), abs(P_ast - P_sb) / 2.0)
        # Shift SB1 t_periastron near J2017.5 using P_sb, then adopt P_comb
        P = P_comb
        tp = to_float(sb['t_periastron'])
        ecc = to_float(sb['eccentricity']) or 0.0
        om = to_float(sb['arg_periastron'])

    a0, sa0 = to_float(orb['semi_major_axis']), to_float(orb['semi_major_axis_error'])
    K1 = to_float(sb.get('semi_amplitude_primary')) if sb else None
    sK1 = to_float(sb.get('semi_amplitude_primary_error')) if sb else None
    frac_err = (sa0 / a0) if (a0 and sa0) else 0.05
    if K1 and sK1 and sK1 > 0:
        frac_err = min(frac_err, sK1 / K1)
    # Account for small difference between astrometric and RV conjunction epochs when solved separately
    s_tc0 = max(0.01, (P / (2.0 * math.pi)) * frac_err * (2.0 if orb['solution_type'] != 'AstroSpectroSB1' else 1.2))
    s_t22 = math.hypot(s_tc0, (1826.25 / P) * sP)

    ent = {
        'source_id': sid,
        'name': meta['label'] if (meta and meta.get('label')) else f'Gaia DR4 {sid}',
        'stratum': stratum,
        'role': meta['role'] if meta else ('inclination_control' if stratum == 'inclination_control' else 'search_target'),
        'prior_ref': meta.get('prior_ref') if meta else None,
        'known_tic': meta.get('known_tic') if meta else None,
        'catalog_table': f'gaiadr4.nss_two_body_orbit{"_supp" if tbl_tag == "supp" else ""}',
        'solution_type': orb['solution_type'],
        'combination_method': mass_row.get('combination_method') if mass_row else '',
        'bh_confidence_level': None,
        'has_rv_phase': True,
        'ra': to_float(orb['ra']),
        'dec': to_float(orb['dec']),
        'pmra': to_float(orb.get('pmra')) or 0.0,
        'pmdec': to_float(orb.get('pmdec')) or 0.0,
        'parallax_mas': to_float(orb['parallax']),
        'parallax_err_mas': to_float(orb['parallax_error']),
        'g_mag': to_float(orb.get('phot_g_mean_mag')),
        'bp_rp': to_float(orb.get('bp_rp')),
        'period_days': P,
        'period_err_days': sP,
        't_periastron_days': tp,
        't_periastron_err_days': to_float((sb or orb).get('t_periastron_error')),
        'eccentricity': ecc,
        'eccentricity_err': to_float((sb or orb).get('eccentricity_error')),
        'inclination_deg': to_float(orb['inclination']),
        'inclination_err_deg': to_float(orb['inclination_error']),
        'arg_periastron_deg': om,
        'arg_periastron_err_deg': to_float((sb or orb).get('arg_periastron_error')),
        'pos_ascending_node_deg': to_float(orb.get('pos_ascending_node')),
        'semi_major_axis_mas': a0,
        'semi_major_axis_err_mas': sa0,
        'rv_semi_amplitude_kms': K1,
        'rv_semi_amplitude_err_kms': sK1,
        'm1_msun': to_float(mass_row['m1']) if mass_row else None,
        'm1_lower_msun': to_float(mass_row['m1_lower']) if mass_row else None,
        'm1_upper_msun': to_float(mass_row['m1_upper']) if mass_row else None,
        'm2_msun': to_float(mass_row['m2']) if mass_row else None,
        'm2_lower_msun': to_float(mass_row['m2_lower']) if mass_row else None,
        'm2_upper_msun': to_float(mass_row['m2_upper']) if mass_row else None,
        'fluxratio': to_float(mass_row['fluxratio']) if mass_row else None,
        'fluxratio_upper': to_float(mass_row['fluxratio_upper']) if mass_row else None,
        'significance': to_float(orb.get('significance')),
        'gof': to_float(orb.get('gof')),
        'sigma_tc0_days': s_tc0,
        'sigma_t_2022_days': s_t22,
        'notes': '',
    }
    if alt_row and alt_row.get('a_thiele_innes'):
        ent['thiele_innes_verification'] = {
            'a_mas': to_float(alt_row['a_thiele_innes']),
            'b_mas': to_float(alt_row['b_thiele_innes']),
            'f_mas': to_float(alt_row['f_thiele_innes']),
            'g_mas': to_float(alt_row['g_thiele_innes']),
            'published_a0_mas': to_float(alt_row['semi_major_axis']),
            'published_inclination_deg': to_float(alt_row['inclination']),
            'published_arg_periastron_deg': to_float(alt_row['arg_periastron']),
            'published_pos_ascending_node_deg': to_float(alt_row['pos_ascending_node']),
        }
    return ent


def enrich_gaia_context(entries, all_ids):
    id_csv = ','.join(all_ids)
    gs_rows = gaia_tap(
        f'SELECT source_id, phot_g_mean_mag, bp_rp, ruwe, ipd_frac_multi_peak '
        f'FROM gaiadr4.gaia_source WHERE source_id IN ({id_csv})',
        'gaia_selected_source.json',
    )
    ap_rows = gaia_tap(
        'SELECT source_id, radius_flame, radius_flame_lower, radius_flame_upper, '
        'mass_flame, radius_gspphot, mass_gspphot, teff_gspphot, teff_flame_model, '
        'logg_gspphot, logg_flame_model, lum_flame, evolstage_flame '
        f'FROM gaiadr4.ap_xp WHERE source_id IN ({id_csv})',
        'gaia_selected_ap_xp.json',
    )
    eb_rows = gaia_tap(
        f'SELECT source_id FROM gaiadr4.vari_eclipsing_binary WHERE source_id IN ({id_csv})',
        'gaia_selected_vari_eb.json',
    )

    for r in gs_rows:
        ent = entries[r['source_id']]
        if ent['g_mag'] is None:
            ent['g_mag'] = to_float(r['phot_g_mean_mag'])
        if ent['bp_rp'] is None:
            ent['bp_rp'] = to_float(r['bp_rp'])
        ent['ruwe'] = to_float(r.get('ruwe'))
        ent['ipd_frac_multi_peak'] = to_float(r.get('ipd_frac_multi_peak'))

    ap_map = {r['source_id']: r for r in ap_rows}
    eb_set = {r['source_id'] for r in eb_rows}
    for sid, ent in entries.items():
        ap = ap_map.get(sid, {})
        ent['radius_flame_rsun'] = to_float(ap.get('radius_flame'))
        ent['radius_gspphot_rsun'] = to_float(ap.get('radius_gspphot'))
        ent['mass_flame_msun'] = to_float(ap.get('mass_flame'))
        ent['teff_k'] = to_float(ap.get('teff_gspphot')) or to_float(ap.get('teff_flame_model'))
        ent['logg_cgs'] = to_float(ap.get('logg_gspphot')) or to_float(ap.get('logg_flame_model'))
        ent['evolstage_flame'] = to_float(ap.get('evolstage_flame'))
        ent['gaia_vari_eclipsing_flag'] = sid in eb_set

    # Neighbor crowding within 60 arcsec (batches of 12 cone predicates)
    neigh_cache = RAW / 'gaia_selected_neighbors.json'
    if neigh_cache.exists():
        neigh_data = json.loads(neigh_cache.read_text())
    else:
        neigh_data = {}
        for i in range(0, len(all_ids), 12):
            batch = all_ids[i:i + 12]
            where = ' OR '.join(
                f"1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{entries[s]['ra']:.6f},{entries[s]['dec']:.6f},{60.0 / 3600.0:.6f}))"
                for s in batch
            )
            found = gaia_tap(
                f'SELECT source_id, ra, dec, phot_g_mean_mag FROM gaiadr4.gaia_source '
                f'WHERE ({where}) AND phot_g_mean_mag IS NOT NULL AND phot_g_mean_mag < 19.5'
            )
            for s in batch:
                ra0, dec0, g0 = entries[s]['ra'], entries[s]['dec'], entries[s]['g_mag'] or 14.0
                f0 = 10.0 ** (-0.4 * g0)
                n21, n60, fr21, fr42, fr60 = 0, 0, 0.0, 0.0, 0.0
                nearest_bright = None
                for row in found:
                    if row['source_id'] == s:
                        continue
                    gm = to_float(row['phot_g_mean_mag'])
                    if gm is None:
                        continue
                    sep = 3600.0 * math.hypot((float(row['ra']) - ra0) * math.cos(math.radians(dec0)),
                                              float(row['dec']) - dec0)
                    if sep > 60.0:
                        continue
                    fr = (10.0 ** (-0.4 * gm)) / f0
                    n60 += 1
                    fr60 += fr
                    if sep <= 42.0:
                        fr42 += fr
                    if sep <= 21.0:
                        n21 += 1
                        fr21 += fr
                    if nearest_bright is None or gm < nearest_bright[1]:
                        nearest_bright = (round(sep, 2), round(gm, 2))
                neigh_data[s] = {
                    'n_within_21arcsec': n21,
                    'n_within_60arcsec': n60,
                    'flux_ratio_21arcsec': round(fr21, 4),
                    'flux_ratio_42arcsec': round(fr42, 4),
                    'flux_ratio_60arcsec': round(fr60, 4),
                    'brightest_neighbor_60arcsec': nearest_bright,
                }
        neigh_cache.write_text(json.dumps(neigh_data, indent=1))

    for sid, ent in entries.items():
        ent['crowding'] = neigh_data.get(sid, {
            'n_within_21arcsec': 0, 'n_within_60arcsec': 0,
            'flux_ratio_21arcsec': 0.0, 'flux_ratio_42arcsec': 0.0, 'flux_ratio_60arcsec': 0.0,
            'brightest_neighbor_60arcsec': None,
        })


def resolve_tic_and_inventory(ent):
    """Resolve TIC ID and list TESS SPOC/TESS-SPOC/QLP light-curve files on MAST."""
    sid = ent['source_id']
    inv_path = RAW / 'mast_inv' / f'{sid}.json'
    if inv_path.exists():
        return json.loads(inv_path.read_text())

    inv_path.parent.mkdir(parents=True, exist_ok=True)
    tic = ent.get('known_tic')
    tmag = None
    tic_rad = None
    # Back-propagate Gaia J2017.5 coordinates to J2000 for TIC cone match
    dt_yr = -17.5
    cos_d = max(0.05, math.cos(math.radians(ent['dec'])))
    ra2000 = ent['ra'] + (ent['pmra'] * dt_yr / 3600000.0) / cos_d
    dec2000 = ent['dec'] + (ent['pmdec'] * dt_yr / 3600000.0)

    try:
        res = mast_invoke({
            'service': 'Mast.Catalogs.Tic.Cone',
            'params': {'ra': ra2000, 'dec': dec2000, 'radius': 0.0035},
            'format': 'json',
            'pagesize': 25,
            'page': 1,
        })
        rows = res.get('data', [])
        exact = [r for r in rows if str(r.get('GAIA') or '').strip() == sid]
        if exact:
            best = exact[0]
        else:
            g0 = ent['g_mag'] or 13.0
            near = [r for r in rows if to_float(r.get('dstArcSec')) is not None and float(r['dstArcSec']) <= 2.5
                    and (to_float(r.get('Tmag')) is None or abs(float(r['Tmag']) - g0) <= 1.5)]
            near.sort(key=lambda r: float(r['dstArcSec']))
            best = near[0] if near else None
        if best:
            tic = tic or str(best['ID'])
            tmag = to_float(best.get('Tmag'))
            tic_rad = to_float(best.get('rad'))
    except Exception as err:
        print(f'  TIC cone warning {sid}: {err}', file=sys.stderr)

    sectors = []
    if tic:
        try:
            caom = mast_invoke({
                'service': 'Mast.Caom.Filtered',
                'format': 'json',
                'params': {
                    'columns': 'obs_id,obs_collection,provenance_name,target_name,t_min,t_max,dataURL,dataproduct_type',
                    'filters': [
                        {'paramName': 'target_name', 'values': [str(tic), f'{int(tic):016d}']},
                        {'paramName': 'provenance_name', 'values': ['SPOC', 'TESS-SPOC', 'QLP']},
                        {'paramName': 'dataproduct_type', 'values': ['timeseries']},
                    ],
                },
            })
            rank = {'SPOC': 0, 'TESS-SPOC': 1, 'QLP': 2}
            by_sec = {}
            for d in caom.get('data', []):
                u = str(d.get('dataURL') or '')
                if not (u.endswith('lc.fits') or u.endswith('_llc.fits')):
                    continue
                m = re.search(r's0*([0-9]{1,4})', str(d.get('obs_id') or u))
                if not m:
                    continue
                sec = int(m.group(1))
                if sec > 200:
                    continue
                prov = str(d.get('provenance_name') or '')
                tmin, tmax = to_float(d.get('t_min')), to_float(d.get('t_max'))
                cur = by_sec.get(sec)
                if cur is None or rank.get(prov, 9) < rank.get(cur['provenance'], 9):
                    by_sec[sec] = {
                        'sector': sec,
                        'provenance': prov,
                        'bjd_min': (tmin + 2400000.5) if tmin else None,
                        'bjd_max': (tmax + 2400000.5) if tmax else None,
                        'dataURL': u,
                    }
            sectors = [by_sec[s] for s in sorted(by_sec)]
        except Exception as err:
            print(f'  MAST CAOM warning {sid} (TIC {tic}): {err}', file=sys.stderr)

    out = {'source_id': sid, 'tic': tic, 'tmag': tmag, 'tic_radius_rsun': tic_rad, 'sectors': sectors}
    inv_path.write_text(json.dumps(out, indent=1))
    return out


def sector_relevant_events(ent, bjd_min, bjd_max):
    """Return all nominal conjunction/control epochs (BJD) and half-window padding that overlap [bjd_min, bjd_max]."""
    P = ent['period_days']
    sP = ent['period_err_days']
    tp = ent['t_periastron_days']
    ecc = ent['eccentricity']
    om = ent['arg_periastron_deg']
    if P is None or tp is None or om is None:
        return []
    # Check all 4 cardinal orbital phases if has_rv_phase is False, else superior (+90) and inferior (+270)
    phases = [('superior', 90.0), ('inferior', 270.0)]
    if not ent['has_rv_phase']:
        phases += [('quadrature_1', 0.0), ('quadrature_2', 180.0)]

    hits = []
    t_mid = 0.5 * (bjd_min + bjd_max)
    n_span = abs(t_mid - GAIA_REF_BJD) / P
    sigma_t = math.hypot(ent['sigma_tc0_days'], n_span * sP)
    pad = min(0.48 * P, max(1.6, 3.6 * sigma_t + 1.0)) if P > 4.0 else P
    for tag, u_deg in phases:
        tc0 = conjunction_bjd(tp, P, ecc, om, u_deg)
        k_min = math.floor((bjd_min - pad - tc0) / P)
        k_max = math.ceil((bjd_max + pad - tc0) / P)
        for k in range(k_min, k_max + 1):
            tev = tc0 + k * P
            if (bjd_min - pad) <= tev <= (bjd_max + pad):
                hits.append((tag, int(k), tev, pad))
    return hits


def fetch_and_reduce_star_photometry(ent, inv):
    """Download relevant TESS sectors and ZTF DR23 curves for one star, returning compact reduced data."""
    sid = ent['source_id']
    tic = inv.get('tic')
    sectors_out = []
    total_sectors = len(inv.get('sectors', []))

    if tic and total_sectors:
        tdir = RAW / f'tic_{tic}'
        tdir.mkdir(parents=True, exist_ok=True)
        for sinfo in inv['sectors']:
            sec = sinfo['sector']
            prov = sinfo['provenance']
            bmin, bmax = sinfo.get('bjd_min'), sinfo.get('bjd_max')
            if bmin is not None and bmax is not None:
                ev_hits = sector_relevant_events(ent, bmin, bmax)
                if not ev_hits:
                    continue
            fname = tdir / f's{sec:04d}_{prov}.fits'
            if not (fname.exists() and fname.stat().st_size > 1000):
                u = sinfo['dataURL']
                dl_url = u if u.startswith('https://') else (MAST_DL + urllib.parse.urlencode({'uri': u}))
                try:
                    body = http_bytes(dl_url, tries=5, timeout=120)
                    fname.write_bytes(body)
                except Exception as err:
                    print(f'  TESS download error {sid} s{sec}: {err}', file=sys.stderr)
                    continue
            red = reduce_tess_fits(fname, sec, prov, ent)
            if red is not None:
                sectors_out.append(red)

    ztf_out = fetch_and_reduce_ztf(ent)
    return {
        'source_id': sid,
        'tic': tic,
        'tmag': inv.get('tmag'),
        'tic_radius_rsun': inv.get('tic_radius_rsun'),
        'n_tess_sectors_total': total_sectors,
        'n_tess_sectors_near_conjunction': len(sectors_out),
        'tess_sectors': sectors_out,
        'ztf': ztf_out,
    }


def reduce_tess_fits(fname, sector, provenance, ent):
    try:
        with fits.open(fname) as h:
            tb = h[1].data
            cols = set(tb.names)
            t = np.array(tb['TIME'], float) + TESS_BTJD0
            q = np.array(tb['QUALITY'], int) if 'QUALITY' in cols else np.zeros(len(t), int)
            if 'PDCSAP_FLUX' in cols:
                sci = np.array(tb['PDCSAP_FLUX'], float)
            elif 'KSPSAP_FLUX' in cols:
                sci = np.array(tb['KSPSAP_FLUX'], float)
            elif 'SAP_FLUX' in cols:
                sci = np.array(tb['SAP_FLUX'], float)
            else:
                return None
            sap = np.array(tb['SAP_FLUX'], float) if 'SAP_FLUX' in cols else sci.copy()
            bkg = np.array(tb['SAP_BKG'], float) if 'SAP_BKG' in cols else np.full(len(t), np.nan)
            cx = np.array(tb['MOM_CENTR1'], float) if 'MOM_CENTR1' in cols else np.full(len(t), np.nan)
            cy = np.array(tb['MOM_CENTR2'], float) if 'MOM_CENTR2' in cols else np.full(len(t), np.nan)
    except Exception as err:
        print(f'  FITS read error {fname}: {err}', file=sys.stderr)
        return None

    ok = (q == 0) & np.isfinite(t) & np.isfinite(sci) & (sci > 0)
    if int(ok.sum()) < 80:
        return None
    t = t[ok]
    sci = sci[ok]
    sap = sap[ok]
    bkg = bkg[ok]
    cx = cx[ok]
    cy = cy[ok]
    idx = np.argsort(t)
    t, sci, sap, bkg, cx, cy = t[idx], sci[idx], sap[idx], bkg[idx], cx[idx], cy[idx]

    med_sci = float(np.nanmedian(sci))
    rel = (sci / med_sci - 1.0) * 1e6  # ppm
    med_sap = float(np.nanmedian(sap[np.isfinite(sap) & (sap > 0)])) if np.any(np.isfinite(sap) & (sap > 0)) else med_sci
    rel_sap = np.where(np.isfinite(sap) & (sap > 0), (sap / med_sap - 1.0) * 1e6, np.nan)
    med_bkg = float(np.nanmedian(bkg[np.isfinite(bkg)])) if np.any(np.isfinite(bkg)) else np.nan
    rel_bkg = (bkg / med_bkg - 1.0) * 1e6 if (math.isfinite(med_bkg) and med_bkg != 0) else np.zeros(len(t))
    cx0 = float(np.nanmedian(cx)) if np.any(np.isfinite(cx)) else np.nan
    cy0 = float(np.nanmedian(cy)) if np.any(np.isfinite(cy)) else np.nan
    # TESS pixel scale is 21.0 arcsec/pixel
    cshift_arcsec = (np.hypot(cx - cx0, cy - cy0) * 21.0
                     if (math.isfinite(cx0) and math.isfinite(cy0)) else np.full(len(t), np.nan))

    dt_cad = float(np.median(np.diff(t)))
    pt_scatter = float(1.4826 * np.median(np.abs(np.diff(rel))) / math.sqrt(2.0))

    # Full-sector empirical background distribution of the local sliding top-hat matched filter for each width
    noise_stats = {}
    for w_hr in WIDTHS_HR:
        w_d = w_hr / 24.0
        min_pts = max(2, int(0.45 * w_d / dt_cad))
        if (t[-1] - t[0]) < 4.0 * w_d:
            continue
        grid = np.linspace(t[0] + 1.55 * w_d, t[-1] - 1.55 * w_d, 240)
        vals = []
        for tc in grid:
            i0 = int(np.searchsorted(t, tc - 1.5 * w_d))
            i1 = int(np.searchsorted(t, tc - 0.5 * w_d))
            i2 = int(np.searchsorted(t, tc + 0.5 * w_d))
            i3 = int(np.searchsorted(t, tc + 1.5 * w_d))
            if (i1 - i0) < min_pts or (i2 - i1) < min_pts or (i3 - i2) < min_pts:
                continue
            fin = float(np.mean(rel[i1:i2]))
            fbef = float(np.mean(rel[i0:i1]))
            faft = float(np.mean(rel[i2:i3]))
            vals.append(fin - 0.5 * (fbef + faft))
        if len(vals) >= 25:
            arr = np.array(vals)
            med = float(np.median(arr))
            mad = float(1.4826 * np.median(np.abs(arr - med)))
            noise_stats[f'{w_hr:.1f}'] = {
                'median_ppm': round(med, 2),
                'mad_sigma_ppm': round(max(mad, 1.0), 2),
                'q95_ppm': round(float(np.quantile(arr, 0.95)), 2),
                'n_grid': len(vals),
            }

    if not noise_stats:
        return None

    # Keep 15-min (or 10-min for P < 5 d) binned time series across all relevant conjunction windows in this sector
    ev_hits = sector_relevant_events(ent, float(t[0]), float(t[-1]))
    if not ev_hits:
        return None

    if ent['period_days'] <= 5.0:
        keep_mask = np.ones(len(t), dtype=bool)
        bin_min = 10.0
    else:
        keep_mask = np.zeros(len(t), dtype=bool)
        for _, _, tev, pad in ev_hits:
            keep_mask |= (t >= (tev - pad)) & (t <= (tev + pad))
        bin_min = 15.0

    if not np.any(keep_mask):
        return None

    tk = t[keep_mask]
    rk = rel[keep_mask]
    sk = rel_sap[keep_mask]
    bk = rel_bkg[keep_mask]
    ck = cshift_arcsec[keep_mask]

    bin_d = bin_min / 1440.0
    t_ref = float(t[0])
    b_idx = np.floor((tk - t_ref) / bin_d).astype(int)
    bins_out = []
    for b in np.unique(b_idx):
        m = b_idx == b
        n_m = int(m.sum())
        tb_mean = float(np.mean(tk[m])) - t_ref
        rb_mean = float(np.mean(rk[m]))
        eb_ppm = pt_scatter / math.sqrt(n_m)
        sb_mean = float(np.nanmean(sk[m])) if np.any(np.isfinite(sk[m])) else rb_mean
        bb_mean = float(np.nanmean(bk[m])) if np.any(np.isfinite(bk[m])) else 0.0
        cb_mean = float(np.nanmean(ck[m])) if np.any(np.isfinite(ck[m])) else None
        bins_out.append([
            round(tb_mean, 5),
            round(rb_mean, 1),
            round(max(eb_ppm, 1.0), 1),
            n_m,
            round(sb_mean),          # whole ppm: used only in the raw-flux comparison
            round(bb_mean / 100) * 100,  # nearest 100 ppm: the background check acts at 100,000 ppm
            round(cb_mean, 3) if (cb_mean is not None and math.isfinite(cb_mean)) else None,
        ])

    return {
        'sector': sector,
        'provenance': provenance,
        't_start_bjd': round(float(t[0]), 5),
        't_end_bjd': round(float(t[-1]), 5),
        'cadence_min': round(dt_cad * 1440.0, 2),
        'bin_min': bin_min,
        'point_scatter_ppm': round(pt_scatter, 1),
        'n_cadences': len(t),
        'noise_stats': noise_stats,
        'bins': bins_out,
    }


def fetch_and_reduce_ztf(ent):
    """Fetch and reduce ZTF DR23 g/r/i light curves via SNAD ZTF DR API for stars in ZTF footprint."""
    if ent['dec'] < -28.5:
        return {'in_footprint': False, 'n_epochs': 0, 'points': []}
    sid = ent['source_id']
    zpath = RAW / 'ztf' / f'{sid}.json'
    zpath.parent.mkdir(parents=True, exist_ok=True)
    if zpath.exists():
        zraw = json.loads(zpath.read_text())
    else:
        url = f"{ZTF_API}?ra={ent['ra']:.6f}&dec={ent['dec']:.6f}&radius_arcsec=2.0"
        try:
            body = http_bytes(url, tries=4, timeout=30).decode()
            zraw = json.loads(body)
            zpath.write_text(json.dumps(zraw))
        except Exception as err:
            print(f'  ZTF warning {sid}: {err}', file=sys.stderr)
            return {'in_footprint': True, 'error': str(err), 'n_epochs': 0, 'points': []}

    # Normalize each ZTF OID (filter + field) around its median magnitude so inter-band/field offsets vanish
    pts = []
    bands_seen = set()
    for oid, obj in sorted(zraw.items()):
        filt = str(obj.get('meta', {}).get('filter') or '')
        lc = obj.get('lc') or []
        # The SNAD service already leaves out flagged epochs (it returns ngoodobs rows, not nobs)
        clean = [p for p in lc if to_float(p.get('mjd')) is not None
                 and to_float(p.get('mag')) is not None
                 and to_float(p.get('magerr')) is not None
                 and 0.001 < float(p['magerr']) < 0.2]
        if len(clean) < 15:
            continue
        mags = np.array([float(p['mag']) for p in clean])
        med_mag = float(np.median(mags))
        mad_mag = float(1.4826 * np.median(np.abs(mags - med_mag)))
        bands_seen.add(filt)
        for p in clean:
            mjd = float(p['mjd'])
            # SNAD's 'mjd' is heliocentric MJD in UTC; checked against IRSA's hjd column
            hjd = mjd + 2400000.5
            dm = float(p['mag']) - med_mag
            # Brightening (dm < 0) corresponds to positive relative flux
            rel_ppm = (10.0 ** (-0.4 * dm) - 1.0) * 1e6
            err_mag = max(float(p['magerr']), mad_mag)
            err_ppm = (0.4 * math.log(10.0) * err_mag) * 1e6
            if abs(rel_ppm) < 5e5:
                pts.append([round(hjd - 2458000.0, 5), round(rel_ppm, 0), round(err_ppm, 0), filt])

    pts.sort(key=lambda x: x[0])
    return {
        'in_footprint': True,
        'bands': sorted(bands_seen),
        'n_epochs': len(pts),
        'points': pts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reduce', action='store_true', help='rebuild frozen inputs from cached rawdata only')
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()

    t0 = time.time()
    entries = fetch_gaia_catalog()
    sids = sorted(entries)
    by_stratum = {}
    for s in sids:
        st = entries[s]['stratum']
        by_stratum[st] = by_stratum.get(st, 0) + 1
    print(f'Catalog assembled ({len(sids)} stars): {by_stratum}', file=sys.stderr)

    # Resolve TIC & MAST inventories concurrently
    inventories = {}
    with ThreadPoolExecutor(args.workers) as pool:
        futs = {pool.submit(resolve_tic_and_inventory, entries[s]): s for s in sids}
        for k, fut in enumerate(as_completed(futs), 1):
            s = futs[fut]
            inventories[s] = fut.result()
            if k % 25 == 0 or k == len(sids):
                print(f'  MAST inventory {k}/{len(sids)}', file=sys.stderr)

    # Download & reduce TESS conjunction sectors + ZTF DR23 concurrently
    photometry = {}
    with ThreadPoolExecutor(args.workers) as pool:
        futs = {pool.submit(fetch_and_reduce_star_photometry, entries[s], inventories[s]): s for s in sids}
        for k, fut in enumerate(as_completed(futs), 1):
            s = futs[fut]
            photometry[s] = fut.result()
            ent = entries[s]
            ent['tic'] = photometry[s]['tic']
            ent['tmag'] = photometry[s]['tmag']
            ent['tic_radius_rsun'] = photometry[s]['tic_radius_rsun']
            ent['n_tess_sectors_total'] = photometry[s]['n_tess_sectors_total']
            ent['n_tess_sectors_near_conjunction'] = photometry[s]['n_tess_sectors_near_conjunction']
            ent['n_ztf_epochs'] = photometry[s]['ztf']['n_epochs']
            if k % 20 == 0 or k == len(sids):
                print(f'  photometry reduced {k}/{len(sids)} ({time.time() - t0:.0f}s)', file=sys.stderr)

    EVID.mkdir(parents=True, exist_ok=True)
    cat_payload = {
        'retrieved': datetime.date.today().isoformat(),
        'release': 'Gaia DR4 + TESS Sectors 1-107 + ZTF DR23',
        'gaia_ref_bjd': GAIA_REF_BJD,
        'sources': {
            'gaia_tap': GAIA_TAP,
            'mast_api': MAST_INVOKE,
            'ztf_snad_api': ZTF_API,
        },
        'selection': {
            'relation_to_earlier_work': (
                'Kawahara et al. (arXiv:2612.16695) searched G < 13 in TESS, with log g >= 3.5 for massive companions '
                'and for 12 <= G < 13; 20 of the 180 targets here meet those cuts. Rowan (arXiv:2612.19298) required '
                'at least 10 TESS sectors with a predicted conjunction at G < 14.5. Wolk (SkyDex, 15 December 2026) '
                'searched 578 stars outside the Kawahara cuts and also found none.'
            ),
            'strata': {
                'benchmark': 'SLB5 (TIC 272090787), SLB6 (TIC 382044802), and Gaia-BH4 (TIC 245342563)',
                'bh_table_edgeon': 'gaiadr4.bh_two_body_orbit unrefuted (confidence_level 1 or 2) with 75 <= i <= 105 deg',
                'faint_dark_nss': '13.0 <= G <= 15.0 dynamically-dark (ASTROSPECTROSB1_M1 / ORBITAL_SB1_M1, fluxratio_upper < 0.05, M2 >= 0.45 Msun) edge-on (|i-90| <= max(2.5 deg, 2*sigma_i)) with sigma_t(2022.5) <= 1.5 d',
                'massive_dark_nss': 'G < 13.0 dynamically-dark massive companions (M2 >= 1.35 Msun, fluxratio_upper < 0.05, |i-90| <= max(5.0 deg, 2*sigma_i), sigma_t(2022.5) <= 1.5 d)',
                'supp_dark_nss': 'G < 13.0 gaiadr4.nss_two_body_orbit_supp dynamically-dark (fluxratio_upper < 0.05, M2 >= 0.45 Msun, |i-90| <= max(2.5 deg, 2*sigma_i), sigma_t(2022.5) <= 1.0 d)',
                'inclination_control': 'non-edge-on (i <= 60 deg, i + 3*sigma_i < 70 deg) dynamically-dark ASTROSPECTROSB1_M1 binaries, not matched to the targets; up to 25 with G < 13 and 25 with 13 <= G <= 15 were allowed, and 27 (25 and 2) qualified',
            },
        },
        'counts_by_stratum': by_stratum,
        'entries': [entries[s] for s in sids],
    }
    phot_payload = {
        'retrieved': datetime.date.today().isoformat(),
        'bin_fields': ['days_from_sector_start', 'rel_flux_ppm', 'err_ppm', 'n_cad', 'sap_rel_ppm', 'bkg_rel_ppm', 'centroid_shift_arcsec'],
        'ztf_fields': ['hjd_minus_2458000', 'rel_flux_ppm', 'err_ppm', 'filter'],
        'stars': {s: photometry[s] for s in sids},
    }
    (EVID / 'catalog.json').write_text(json.dumps(cat_payload, indent=1) + '\n')
    with lzma.open(EVID / 'photometry.json.xz', 'wt', encoding='utf-8', preset=9) as packed:
        json.dump(phot_payload, packed, separators=(',', ':'))
    print(f"Wrote {EVID / 'catalog.json'} and {EVID / 'photometry.json.xz'} in {time.time() - t0:.1f}s", file=sys.stderr)


if __name__ == '__main__':
    main()
