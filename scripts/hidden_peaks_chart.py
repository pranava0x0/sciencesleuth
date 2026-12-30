"""Count yearly peaks that fell behind the Sun and draw the chart for hidden-peaks.html (standard library only).

Usage: python3 scripts/hidden_peaks_chart.py [--check]

Reads docs/data/hidden-peaks.json. For every fit that the STEREO-A check did not rule out, it lists
the dates of maximum, measures how many days each fell from the star's yearly closest approach to
the Sun, and counts the unbroken run of peaks inside the hidden window. --check only compares the
counts with those stored in the data file. The chart headings use the lower counts of the stricter
check, read from docs/data/hidden-peaks-survey.json.
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/data/hidden-peaks.json'
SURVEY = ROOT / 'docs/data/hidden-peaks-survey.json'
ASSETS = ROOT / 'docs/assets'
J2000 = dt.datetime(2000, 1, 1, 12)
YEARS = (1997, 2027)
WIDTH = 25
NAMES = {'V745 Sgr': 'V745 Sagittarii', 'AG Sgr': 'AG Sagittarii'}


def date_of(jd):
    return (J2000 + dt.timedelta(days=jd - 2451545)).date()


def maxima(version):
    """Dates of maximum from 1997 to 2027 for one fit."""
    if 'maxima' in version:
        return [dt.date.fromisoformat(d) for d in version['maxima']]
    out, k = [], int((2450450 - version['epoch']) // version['period'])
    while True:
        day = date_of(version['epoch'] + k * version['period'])
        if day.year > YEARS[1]:
            return out
        if day.year >= YEARS[0]:
            out.append(day)
        k += 1


def offset(day, conjunction):
    """Days from the nearest yearly conjunction; negative is before it."""
    month, dom = map(int, conjunction.split('-'))
    return min(((day - dt.date(y, month, dom)).days for y in (day.year - 1, day.year, day.year + 1)), key=abs)


def hidden_run(days, conjunction, width):
    """Longest unbroken run of peaks within `width` days of conjunction."""
    best, run = [], []
    for day in days:
        run = run + [day] if abs(offset(day, conjunction)) <= width else []
        best = max(best, run, key=len)
    return best


def summary(data, width=WIDTH):
    out = {}
    for star, fit in data['fits'].items():
        conj = data['stars'][star]['conjunction']
        surviving = [v for v in fit['versions'] if not v['ruled_out']]
        runs = [hidden_run(maxima(v), conj, width) for v in surviving]
        seasons = [{d.year + (d.month > 6) for d in run} for run in runs]   # one peak per season
        common = set.intersection(*seasons)
        best = next(v for v in surviving if v['label'] == 'all data')
        best_days = maxima(best)
        spread = []
        for day in best_days:
            near = [min(maxima(v), key=lambda d: abs((d - day).days)) for v in surviving]
            offs = [offset(d, conj) for d in near]
            spread.append((day, offset(day, conj), min(offs), max(offs)))
        out[star] = dict(firm=len(common), firm_seasons=sorted(common), best=len(hidden_run(best_days, conj, width)),
                         per_fit={v['label']: len(r) for v, r in zip(surviving, runs)}, points=spread)
    return out


def check(data, result):
    problems = []
    for star, fit in data['fits'].items():
        stored = len(fit['hidden_in_all_surviving'])
        if stored != result[star]['firm']:
            problems.append(f"{star}: data file says {stored} firm hidden peaks, recount gives {result[star]['firm']}")
        for v in fit['versions']:
            # A listed set of maxima starts in 1997, so a hidden peak in January 1996 is in the stored count only.
            allowed = (0, 1) if 'maxima' in v else (0,)
            if not v['ruled_out'] and v['hidden'] - result[star]['per_fit'][v['label']] not in allowed:
                problems.append(f"{star}, {v['label']}: stored {v['hidden']}, recount {result[star]['per_fit'][v['label']]}")
    return problems


def strict_counts():
    """Hidden peaks in a row in every allowed fit, whichever way bad days are dropped."""
    two = json.loads(SURVEY.read_text())['two_stars']
    return {s: min(len(v['hidden_in_every_allowed_fit']), v['count_new_bad_day']) for s, v in two.items()}


def svg(result, strict, width, height, stacked):
    stars = list(NAMES)
    pad_l, pad_r, pad_t, pad_b = 84, 18, 50, 44
    cols, rows = (1, 2) if stacked else (2, 1)
    pw, ph = width / cols, height / rows
    lo, hi = -130, 130
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
           f'font-family="system-ui,sans-serif" font-size="{17 if stacked else 20}">',
           f'<rect width="{width}" height="{height}" fill="#fff"/>']
    for i, star in enumerate(stars):
        ox, oy = (0, i * ph) if stacked else (i * pw, 0)
        x = lambda year: ox + pad_l + (year - YEARS[0]) / (YEARS[1] - YEARS[0] + 1) * (pw - pad_l - pad_r)
        y = lambda off: oy + pad_t + (hi - off) / (hi - lo) * (ph - pad_t - pad_b)
        r = result[star]
        out.append(f'<text x="{ox + pad_l}" y="{oy + 26}" font-weight="600" fill="#1a1a1a">{NAMES[star]}: '
                   f'{strict[star]} hidden in every fit</text>')
        out.append(f'<rect x="{x(YEARS[0])}" y="{y(25):.1f}" width="{x(YEARS[1] + 1) - x(YEARS[0]):.1f}" '
                   f'height="{y(-25) - y(25):.1f}" fill="#f3d9a4"/>')
        for off in (-100, -50, 0, 50, 100):
            out.append(f'<line x1="{x(YEARS[0])}" x2="{x(YEARS[1] + 1):.1f}" y1="{y(off):.1f}" y2="{y(off):.1f}" '
                       f'stroke="{"#8a6d1f" if off == 0 else "#ddd"}" stroke-width="1"/>')
            out.append(f'<text x="{ox + pad_l - 8}" y="{y(off) + 5:.1f}" text-anchor="end" fill="#444">{off:+d}</text>'
                       if off else f'<text x="{ox + pad_l - 8}" y="{y(0) + 5:.1f}" text-anchor="end" fill="#444">0</text>')
        for year in range(2000, YEARS[1] + 1, 5):
            out.append(f'<text x="{x(year + .5):.1f}" y="{oy + ph - 14}" text-anchor="middle" fill="#444">{year}</text>')
        for day, off, low, high in r['points']:
            if not lo <= off <= hi:
                continue
            cx = x(day.year + (day.timetuple().tm_yday - 1) / 366)
            inside = abs(off) <= 25
            out.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(max(low, lo)):.1f}" y2="{y(min(high, hi)):.1f}" '
                       f'stroke="#777" stroke-width="2"/>')
            out.append(f'<circle cx="{cx:.1f}" cy="{y(off):.1f}" r="5.5" fill="{"#a23b1e" if inside else "#2f5d8a"}"/>')
        out.append(f'<text transform="translate({ox + 20},{oy + ph / 2}) rotate(-90)" text-anchor="middle" fill="#444">'
                   f'days after Sun passes</text>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def main():
    data = json.loads(DATA.read_text())
    result = summary(data)
    problems = check(data, result)
    for star, r in result.items():
        print(f"{star}: {r['firm']} hidden in every surviving fit, {r['best']} in the best fit; per fit {r['per_fit']}")
    if problems:
        sys.exit('\n'.join(problems))
    if '--check' not in sys.argv:
        (ASSETS / 'hidden-peaks.svg').write_text(svg(result, strict_counts(), 1380, 620, False))
        (ASSETS / 'hidden-peaks-mobile.svg').write_text(svg(result, strict_counts(), 624, 900, True))


if __name__ == '__main__':
    main()
