"""What glows over Ohio, and what is left five minutes later (17 March 2026 fireball).

  python3 scripts/fireball_afterglow_dust.py

Needs the same packages and network as fireball_afterglow_measure.py. Writes
data/evidence/fireball-afterglow/dust.json, which scripts/fireball_afterglow.py puts on the page.
"""
import datetime as dt
import json
import pickle
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import maximum_filter, uniform_filter
from scipy.optimize import nnls

import fireball_afterglow_measure as m
import fireballs_in_flight_search as search

MOMENT, LATITUDE, LONGITUDE = dt.datetime(2026, 3, 17, 12, 56, 42), 41.2, -82.0
# Seconds after the fireball for each picture used.
PICTURES = [('goes19', 'C', s) for s in (-589, -289, 11, 311, 611, 911)] + [('goes19', 'F', 269), ('goes18', 'F', 273)]
SATELLITE_LONGITUDE = {'goes18': -137.0, 'goes19': -75.0}
BANDS = (8, 9, 10, 11, 12, 13, 14, 15, 16)
EDGES = {8: (5.77, 6.6), 9: (6.75, 7.15), 10: (7.24, 7.44), 11: (8.3, 8.7), 12: (9.42, 9.80),
         13: (10.1, 10.6), 14: (10.8, 11.6), 15: (11.8, 12.8), 16: (13.0, 13.6)}   # micrometers
HEIGHT, AIR = 48, 264   # km; kelvin at that height in the same forecast as the wind
WIND = {'41.7 km': 36, '47.0 km': 41}   # m/s toward the east: NOAA GFS, 17 March 2026 12 UTC run, 1-hour forecast
OPACITY = 270   # square meters per kilogram, fine silicate dust at its peak; good to a few times at best
TEMPERATURES = (264, 300, 350, 400, 450, 500, 600, 800, 1500, 3000)


def fetch(task):
    satellite, name, xy = task
    return m.goes_crop(satellite, name, xy)


def pictures():
    cache = m.CACHE / 'ohio-dust.pkl'
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    tasks, keys = [], []
    for satellite, product, seconds in PICTURES:
        xy = m.scan_angles(LATITUDE, LONGITUDE, 45, SATELLITE_LONGITUDE[satellite])
        for hour in (12, 13):
            for name in m.names(satellite, product, dt.datetime(2026, 3, 17, hour)):
                band = int(name.split('_')[1][-2:])
                look = search.goes_look(product, satellite, *m.span(name), *xy)
                if band in BANDS and abs((look - MOMENT).total_seconds() + m.CLOCK - seconds) < 3:
                    tasks.append((satellite, name, xy))
                    keys.append(((satellite, product, seconds), band))
    out = {}
    with ProcessPoolExecutor(24) as pool:
        for (picture, band), crop in zip(keys, pool.map(fetch, tasks)):
            out.setdefault(picture, {})[band] = crop
    assert len(out) == len(PICTURES) and all(len(v) == len(BANDS) for v in out.values())
    m.CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(pickle.dumps(out))
    return out


def planck(micrometers, kelvin):
    wavenumber = 1e4 / micrometers
    return 1.191043e-5 * wavenumber ** 3 / (np.exp(1.438777 * wavenumber / kelvin) - 1)


def band_mean(f, band):
    return f(np.linspace(*EDGES[band], 25)).mean()


def dust_shape(center, width):
    return lambda l: np.exp(-.5 * ((l - center) * 2.355 / width) ** 2)


def streak_light(frames):
    """Extra light per band over the streak, its noise covariance from 1,500 shifted copies, and the light behind."""
    event = frames['goes19', 'C', 11]
    left, noise = m.extra(event)
    middle = left.shape[0] // 2
    near = np.zeros(left.shape, bool)
    near[middle - 22:middle + 23, middle - 22:middle + 23] = True
    rows, columns = np.where(near & (left / noise > 7))
    weight = left[rows, columns] / left[rows, columns].sum()
    beside = [frames['goes19', 'C', s] for s in (-589, -289, 611, 911)]
    change = {b: event[b]['value'] - np.mean([f[b]['value'] for f in beside], 0) for b in BANDS}

    def light(dy, dx):
        r, c = rows + dy, columns + dx
        top, side = r.min() - 6, c.min() - 6
        box = np.s_[top:r.max() + 7, side:c.max() + 7]
        around = np.ones(change[8][box].shape, bool)
        for q in (-1, 0, 1):
            around[r - top, c - side + q] = False
        return [(change[b][r, c] * weight).sum() - np.median(change[b][box][around]) for b in BANDS]
    random, shifted, (height, width) = np.random.default_rng(1), [], left.shape
    while len(shifted) < 1500:
        dy, dx = random.integers(7 - rows.min(), height - 8 - rows.max()), random.integers(7 - columns.min(), width - 8 - columns.max())
        if abs(dy) > np.ptp(rows) + 6 or abs(dx) > np.ptp(columns) + 6:
            shifted.append(light(dy, dx))
    shifted = np.array(shifted)
    off = abs(shifted - np.median(shifted, 0))
    shifted = shifted[(off < 5 * 1.48 * np.median(off, 0)).all(1)]
    behind = np.array([np.median(np.mean([f[b]['value'] for f in beside], 0)[rows, columns]) for b in BANDS])
    return np.array(light(0, 0)), np.cov(shifted.T), behind


def compare(signal, covariance, behind):
    """How badly each kind of emitter misses the measured colors (chi-square; smaller is better)."""
    inverse = np.linalg.inv(covariance + np.diag((.05 * signal) ** 2))

    def colors(shape, kelvin):
        return np.array([band_mean(lambda l: shape(l) * planck(l, kelvin), b) - band_mean(shape, b) * back for b, back in zip(BANDS, behind)])

    def misfit(shape, kelvin):
        model = colors(shape, kelvin)
        amount = max(0, model @ inverse @ signal / (model @ inverse @ model))
        miss = signal - amount * model
        return float(miss @ inverse @ miss)
    grey = min(misfit(lambda l: np.ones_like(l), t) for t in TEMPERATURES)
    ozone = min(misfit(lambda l: ((l > 9.35) & (l < 9.95)) * 1., t) for t in TEMPERATURES)
    root, mixed = np.linalg.cholesky(inverse).T, []   # dust plus ozone, each with its own amount and temperature
    for center, width in ((9.4, 1.4), (9.7, 2.2), (10., 2.6)):
        for t in TEMPERATURES:
            for t2 in TEMPERATURES:
                parts = np.array([colors(dust_shape(center, width), t), colors(lambda l: ((l > 9.35) & (l < 9.95)) * 1., t2)]).T
                mixed.append(nnls(root @ parts, root @ signal)[1] ** 2)
    broad = [(misfit(dust_shape(center, width), t), center, width, t)
             for center in np.arange(8.4, 11.5, .2) for width in np.arange(.8, 3.1, .2) for t in TEMPERATURES]
    best = min(broad)
    return dict(grey=round(grey), ozone=round(ozone), broad=round(best[0]), dust_with_ozone=round(min(mixed)), measurements_minus_free_values=len(BANDS) - 4, center=round(float(best[1]), 1), width=round(float(best[2]), 1),
                broad_by_temperature={t: round(min(b[0] for b in broad if b[3] == t)) for t in TEMPERATURES})


def later(frames):
    """The spot left near the wind-carried place of the streak, how often other places match it, and how far it moved."""
    out, start = [], None
    kilometers = m.PIXEL * 1e3 * np.linalg.norm(position_gap())   # one GOES-19 pixel, east to west
    for key in (('goes19', 'C', 11), ('goes19', 'F', 269), ('goes19', 'C', 311), ('goes19', 'C', 611), ('goes18', 'F', 273)):
        satellite, product, seconds = key
        frame = frames[key]
        left, noise = m.extra(frame)
        ratio, middle = left / noise, left.shape[0] // 2
        # Where the bright part of the streak (48 km on NASA's path) should be, still or carried by the wind.
        still, carried = (expected(frame, satellite, s) for s in (0, seconds))
        row, column = (int(round(v)) for v in carried)
        near = np.s_[row - 2:row + 3, column - 4:column + 5]   # allows 10 km of error for either satellite
        spot = np.unravel_index(ratio[near].argmax(), (5, 9))
        row, column = row - 2 + spot[0], column - 4 + spot[1]
        best = maximum_filter(ratio, (5, 9))[10:-10, 10:-10]
        rows, columns = np.mgrid[10:ratio.shape[0] - 10, 10:ratio.shape[1] - 10]
        others = best[(abs(rows - row) > 12) | (abs(columns - column) > 12)]
        glow = uniform_filter(left, (5, 3))[row, column] * 15
        item = dict(satellite=satellite, picture=product, seconds_after=seconds, times_noise=round(float(ratio[row, column]), 1),
                    share_of_other_places_as_bright=round(float((others >= ratio[row, column]).mean()), 4), light=round(float(glow), 2),
                    pixels_east_of_still_streak=round(float(column - still[1]), 1), pixels_east_if_carried=round(float(carried[1] - still[1]), 1),
                    spot=[int(row - middle + 15), int(column - middle + 15)],
                    noise_ratio=np.round(ratio[middle - 15:middle + 16, middle - 15:middle + 16], 1).tolist())
        if start is None:
            start = np.clip(ratio, 7, None) - 7
        elif satellite == 'goes19':
            old = start[row, middle - 15:middle + 16]   # the streak in the same line of the first picture
            moved = (column - middle + 15 - (old * np.arange(31)).sum() / old.sum()) * kilometers
            item.update(moved_east_km=round(float(moved), 1), meters_per_second=round(float(moved) * 1000 / (seconds - 11)),
                        plus_or_minus=round(kilometers * 1000 / (seconds - 11)))
        out.append(item)
    return out


def expected(frame, satellite, seconds):
    """Row and column of the point 48 km up on NASA's path, moved east by the wind."""
    (la, lo, top), (la2, lo2, bottom) = m.OHIO
    f = (top - HEIGHT) / (top - bottom)
    la, lo = la + f * (la2 - la), lo + f * (lo2 - lo)
    lo += WIND['47.0 km'] * seconds / (111320 * np.cos(np.radians(la)))
    x, y = m.scan_angles(la, lo, HEIGHT, SATELLITE_LONGITUDE[satellite])
    xs, ys = frame[12]['x'], frame[12]['y']
    return (y - ys[0]) / (ys[1] - ys[0]), (x - xs[0]) / (xs[1] - xs[0])


def tons_of_dust(frames, light, kelvin, center, width):
    """Fine dust needed for a spot's light at a given temperature, in metric tons."""
    event = frames['goes19', 'C', 311]
    others = [b for b in m.BANDS if b != 12]
    columns = np.array([np.ones(event[12]['value'].size)] + [event[b]['value'].ravel() for b in others]).T
    mix = dict(zip(others, np.linalg.lstsq(columns, event[12]['value'].ravel(), rcond=None)[0][1:]))
    shape = dust_shape(center, width)
    middle = event[12]['value'].shape[0] // 2
    add = {b: band_mean(lambda l: shape(l) * planck(l, kelvin), b) - band_mean(shape, b) * np.median(event[b]['value'][middle - 15:middle + 16, middle - 15:middle + 16]) for b in m.BANDS}
    per_depth = add[12] - sum(mix[b] * add[b] for b in others)   # the 9.6 band minus what the other bands predict
    pixel = (np.linalg.norm(position_gap()) * 1e6 * m.PIXEL) ** 2
    return light / per_depth * pixel / OPACITY / 1000


def position_gap():
    """Kilometers from the satellite to the trail, east component of a pixel being nearly square to the view, over 1,000."""
    a = np.radians(LONGITUDE + 75)
    r = 6378 + 47
    la = np.radians(LATITUDE)
    trail = r * np.array([np.cos(la) * np.cos(a), np.cos(la) * np.sin(a), np.sin(la)])
    return (trail - [42164, 0, 0]) / 1000


def main():
    frames = pictures()
    signal, covariance, behind = streak_light(frames)
    misfit, spots = compare(signal, covariance, behind), later(frames)
    tons = [round(float(tons_of_dust(frames, s['light'], AIR, misfit['center'], misfit['width'])), 1) for s in spots if s['satellite'] == 'goes19' and 11 < s['seconds_after'] < 400]
    result = dict(fireball='2026-03-17T12:56:42', light={b: [round(float(s), 2), round(float(e), 2)] for b, s, e in zip(BANDS, signal, np.sqrt(np.diag(covariance)))},
                  misfit=misfit, later=spots,
                  forecast_wind_east_m_s=WIND, air_kelvin=AIR, tons_of_dust_at_air_temperature=tons)
    (m.EVIDENCE / 'dust.json').write_text(json.dumps(result) + '\n')
    print(json.dumps(dict(result, later=[{k: v for k, v in x.items() if k != 'noise_ratio'} for x in result['later']]), indent=1))


if __name__ == '__main__':
    main()
