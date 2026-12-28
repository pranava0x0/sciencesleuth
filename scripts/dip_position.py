"""Find where on the sky a repeating dip comes from, using TESS target-pixel files.

Subtracts each event's image from the images on either side of it, averages the
differences and fits a round spot. A dip in the named star lands on that star.
Needs NumPy, SciPy and Astropy (requirements-kepler.txt).

  python3 scripts/dip_position.py            # rerun data/research/dip-positions.json
"""
import hashlib, json, sys, urllib.request
from pathlib import Path
import numpy as np
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / 'data/research'
OUT = RESEARCH / 'dip-positions.json'
CACHE = ROOT / 'data/raw/new/dip-position'
PIXEL_ARCSEC = 21.0
MIN_EVENTS = 5


def spot(xy, amplitude, x0, y0, width, base):
    return amplitude * np.exp(-((xy[0] - x0) ** 2 + (xy[1] - y0) ** 2) / 2 / width ** 2) + base


def event_differences(time, flux, period, epoch, duration_hours):
    """One image per event: a straight line through both sides, minus the dip."""
    number = np.round((time - epoch) / period)
    hours = (time - epoch - number * period) * 24
    cadence = np.median(np.diff(time)) * 24
    # A pixel that is mostly missing is left out; it must not cost whole frames.
    usable = np.isfinite(flux).mean(axis=0) > .5
    complete = np.isfinite(flux[:, usable]).all(axis=1)
    need_in, need_side = .4 * duration_hours / cadence, .65 * duration_hours / cadence
    differences, events = [], []
    for event in np.unique(number):
        here = (number == event) & complete
        inside = here & (abs(hours) < .4 * duration_hours)
        beside = here & (abs(hours) > .7 * duration_hours) & (abs(hours) < 2 * duration_hours)
        if (not usable.any() or inside.sum() < need_in or (hours[beside] < 0).sum() < need_side
                or (hours[beside] > 0).sum() < need_side):
            continue
        design = np.c_[np.ones(beside.sum()), hours[beside]]
        line = np.linalg.lstsq(design, flux[beside][:, usable], rcond=None)[0]
        image = np.full(flux.shape[1:], np.nan)
        image[usable] = line[0] + line[1] * hours[inside].mean() - flux[inside][:, usable].mean(axis=0)
        differences.append(image)
        events.append(int(event))
    return np.array(differences), events


def locate(differences, resamples=200):
    """Fitted dip position and its scatter when events are redrawn at random."""
    count = len(differences)
    if count < MIN_EVENTS:
        return None
    mean = differences.mean(axis=0)
    error = differences.std(axis=0, ddof=1) / count ** .5
    valid = np.isfinite(mean) & (error > 0)
    y, x = np.indices(mean.shape)
    score = np.where(valid, mean / np.where(valid, error, 1), -np.inf)
    peak = np.unravel_index(np.argmax(score), score.shape)
    limits = ([0, -1, -1, .35, -np.inf], [np.inf, mean.shape[1], mean.shape[0], 1.6, np.inf])

    def fit(image):
        start = [max(image[peak], 1e-6), peak[1], peak[0], .7, 0]
        return curve_fit(spot, (x[valid], y[valid]), image[valid], start,
                         sigma=error[valid], bounds=limits)[0][1:3]
    rng, trials = np.random.default_rng(2), []
    for _ in range(resamples):
        try:
            trials.append(fit(differences[rng.integers(0, count, count)].mean(axis=0)))
        except RuntimeError:
            continue
    if len(trials) < resamples / 2:
        return None
    return dict(xy=fit(mean), error=np.std(trials, axis=0), peak=(int(peak[1]), int(peak[0])),
                peak_score=float(score[peak]), mean=mean)


def verdict(offset, error, peak_score):
    """Plain rule: at least half a pixel and five times the scatter away, or not."""
    if peak_score < 5:
        return 'too weak to place'
    if offset > .5 and offset > 5 * error:
        return 'not from this star'
    return 'consistent with this star' if offset < .5 else 'undecided'


def star_position(image, target):
    """Where the star itself sits in the image, to check the file's sky mapping."""
    y, x = np.indices(image.shape)
    near = np.hypot(x - target[0], y - target[1]) < 1.8
    try:
        return curve_fit(spot, (x[near], y[near]), image[near], [image[near].max(), *target, .7, 0])[0][1:3]
    except RuntimeError:
        return None


def fetch(url):
    path = CACHE / url.rsplit('/', 1)[1]
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as response:
            path.write_bytes(response.read())
    return path


def check(target):
    from astropy.io import fits
    from astropy.wcs import WCS
    url = target['source'].replace('_lc.fits', '_tp.fits')
    path = fetch(url)
    with fits.open(path) as file:
        data, sky = file[1].data, WCS(file[2].header)
        ra, dec = file[0].header['RA_OBJ'], file[0].header['DEC_OBJ']
        good = (data['QUALITY'] == 0) & np.isfinite(data['TIME'])
        time, flux = np.asarray(data['TIME'][good], float), np.asarray(data['FLUX'][good], float)
    differences, events = event_differences(time, flux, target['period_days'], target['epoch_btjd'],
                                            target['duration_hours'])
    row = dict(tic=target['tic'], sector=target['sector'], source=url,
               input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), events_used=len(events))
    found = locate(differences)
    if not found:
        return dict(row, verdict='too few complete events')
    star = sky.all_world2pix([[ra, dec]], 0)[0]
    average = np.nanmean(flux, axis=0)
    seen = star_position(average, star)
    offset = float(np.hypot(*(found['xy'] - star)))
    error = float(np.hypot(*found['error']))
    where = sky.all_pix2world([found['xy']], 0)[0]
    dimming = lambda px: round(100 * float(found['mean'][px[1], px[0]] / average[px[1], px[0]]), 2)
    return dict(row, star_pixel=star.round(2).tolist(),
                star_image_pixel=None if seen is None else seen.round(2).tolist(),
                dip_pixel=found['xy'].round(2).tolist(), dip_pixel_scatter=found['error'].round(2).tolist(),
                offset_pixels=round(offset, 2), offset_arcsec=round(offset * PIXEL_ARCSEC, 1),
                dip_ra_dec=where.round(4).tolist(), peak_score=round(found['peak_score'], 1),
                dimming_percent_at_dip_pixel=dimming(found['peak']),
                dimming_percent_at_star_pixel=dimming(star.round().astype(int)),
                verdict=verdict(offset, error, found['peak_score']))


def targets():
    names = ['fresh-vet-17632938', 'fresh-vet-123269198'] + sorted(p.stem for p in RESEARCH.glob('initial-vet-*.json'))
    rows = [json.loads((RESEARCH / (name + '.json')).read_text())['target'] for name in names]
    ranked = json.loads((RESEARCH / 'planet-search-104-fresh.json').read_text())['ranked']
    return rows + [row for row in ranked if row['tic'] == '160991022']


def main():
    rows = [check(target) for target in targets()]
    OUT.write_text(json.dumps(dict(
        method='Per-event difference images from TESS target-pixel files, fitted with one round spot. '
               'Scatter comes from redrawing events. scripts/dip_position.py',
        caveat='One pixel is about 21 arcseconds. The spot shape is not the exact TESS star shape, and '
               'offsets under about half a pixel are not meaningful. A dip on a star does not make it a planet.',
        results=rows), indent=1) + '\n')
    for row in rows:
        print(row['tic'], row['events_used'], row.get('offset_arcsec'), row['verdict'])


if __name__ == '__main__':
    sys.exit(main())
