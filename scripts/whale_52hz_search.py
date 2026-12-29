"""Search the public Monterey Bay hydrophone recordings for calls near 52 Hz.

  python3 scripts/whale_52hz_search.py scan DATES.txt [processes]   # find tones, one JSON per day
  python3 scripts/whale_52hz_search.py summary                      # days.csv and clusters.csv
  python3 scripts/whale_52hz_search.py measure                      # the two series of calls
  python3 scripts/whale_52hz_search.py pictures                     # two pictures for the page
  python3 scripts/whale_52hz_search.py plant                        # practice test with planted calls

Recordings: Monterey Bay Aquarium Research Institute, MARS hydrophone, 2 kHz daily files
(https://registry.opendata.aws/pacific-sound/). A day file is 518 MB; they are downloaded to the
git-ignored data/raw/whale-52hz/ and deleted after use. Needs NumPy, SciPy and Matplotlib
(requirements-kepler.txt). scripts/whale_52hz.py turns the saved results into the page with the
standard library.
"""
import csv
import json
import struct
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.ndimage import label, median_filter
from scipy.signal import butter, resample_poly, sosfilt, stft

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / 'data/evidence/whale-52hz'
RAW = ROOT / 'data/raw/whale-52hz'
ASSETS = ROOT / 'docs/assets'
URL = 'https://pacific-sound-2khz.s3.amazonaws.com/{y}/{m}/MARS-{d}T000000Z-2kHz.wav'
RATE = 2000                       # samples per second in the day files
STEP, WINDOW, HOP = 8, 512, 64    # after resampling to 250 Hz: 2.05 s windows, 0.256 s steps, 0.49 Hz bins
SEARCH_BAND = (44.5, 56.0)        # above the blue whale overtone near 41-44 Hz
SERIES = [dict(date='20191228', start_s=51000, length_s=14400, low_hz=50.0, high_hz=53.5),
          dict(date='20161006', start_s=55800, length_s=14400, low_hz=50.0, high_hz=53.5)]
PICTURES = [('20191228', 58200), ('20190129', 67200)]   # the clearest series, and a day with machine tones
PLANT_DAY = '20261015'


def url(day):
    return URL.format(y=day[:4], m=day[4:6], d=day)


def layout(head):
    """Where the samples start, the sample rate and the byte count, read chunk by chunk.
    The files carry a text chunk that contains the word "data", so searching for that word is wrong."""
    assert head[:4] == b'RIFF' and head[8:12] == b'WAVE'
    i, rate = 12, None
    while i + 8 <= len(head):
        kind, size = head[i:i + 4], struct.unpack('<I', head[i + 4:i + 8])[0]
        if kind == b'fmt ':
            channels, rate, _, _, bits = struct.unpack('<HIIHH', head[i + 10:i + 24])
            assert (channels, bits) == (1, 24)
        if kind == b'data':
            return i + 8, rate, size
        i += 8 + size + (size & 1)
    raise ValueError('no data chunk in the first 4 kB')


def read_wav(path):
    """Whole day file as float32. Samples are 24-bit, one channel."""
    raw = Path(path).read_bytes()
    start, rate, size = layout(raw[:4096])
    n = min(size, len(raw) - start) // 3
    padded = np.zeros((n, 4), dtype=np.uint8)
    padded[:, 1:] = np.frombuffer(raw, dtype=np.uint8, count=n * 3, offset=start).reshape(-1, 3)
    del raw
    return (padded.view('<i4').ravel() >> 8).astype(np.float32), rate


def fetch(day, start_s, length_s):
    """Part of a day file by byte range, without downloading the whole day."""
    head = subprocess.run(['curl', '-s', '-f', '--retry', '3', '-r', '0-4095', url(day)], capture_output=True, check=True).stdout
    first, rate, _ = layout(head)
    assert rate == RATE
    a = first + int(start_s * RATE) * 3
    b = a + int(length_s * RATE) * 3 - 1
    raw = subprocess.run(['curl', '-s', '-f', '--retry', '3', '-r', f'{a}-{b}', url(day)], capture_output=True, check=True).stdout
    r = np.frombuffer(raw[:len(raw) // 3 * 3], dtype=np.uint8).reshape(-1, 3)
    return (r[:, 0].astype(np.int32) | (r[:, 1].astype(np.int32) << 8) | (r[:, 2].astype(np.int8).astype(np.int32) << 16)).astype(np.float32)


def spectrogram(x, rate, low=36.0, high=62.0):
    y = resample_poly(x, 1, STEP).astype(np.float32)
    f, t, z = stft(y, fs=rate / STEP, nperseg=WINDOW, noverlap=WINDOW - HOP, boundary=None, padded=False)
    keep = (f >= low) & (f <= high)
    return f[keep], t, 10 * np.log10(np.abs(z[keep]) ** 2 + 1e-12).astype(np.float32)


def flatten(s):
    """Subtract the median over the surrounding 7.5 minutes at each pitch (removes steady ship tones), then the median
    across pitch at each moment (removes clicks and broadband noise)."""
    n = s.shape[1]
    block = 1170
    out = np.empty_like(s)
    for a in range(0, n, block // 2):
        b = min(n, a + block // 2)
        out[:, a:b] = s[:, a:b] - np.median(s[:, max(0, a - block // 2):min(n, b + block // 2)], axis=1, keepdims=True)
    return out - np.median(out, axis=0, keepdims=True)


def detect(spec, threshold=7.0, shortest=3.0, longest=14.0, band=SEARCH_BAND):
    """Tones lasting 3 to 14 s that stay within 1.5 Hz and stand 7 dB above the flattened background."""
    f, t, s = spec
    keep = (f >= band[0]) & (f <= band[1])
    f, flat = f[keep], median_filter(flatten(s)[keep], size=(1, 5))
    dt = t[1] - t[0]
    peak, level = flat.argmax(0), flat.max(0)
    on = level > threshold
    events, i, n = [], 0, len(on)
    while i < n:
        if not on[i]:
            i += 1
            continue
        j, gap, last = i, 0, i
        while j + 1 < n and (on[j + 1] or gap < 2):
            j += 1
            if on[j]:
                if abs(f[peak[j]] - f[peak[last]]) > 1.5:
                    break
                last, gap = j, 0
            else:
                gap += 1
        idx = np.arange(i, last + 1)
        idx = idx[on[idx]]
        length = (last - i + 1) * dt
        if shortest <= length <= longest and len(idx) >= 0.7 * (last - i + 1):
            pitch, when = f[peak[idx]], t[idx]
            slope = np.polyfit(when - when[0], pitch, 1)[0] if len(idx) > 3 else 0.0
            events.append(dict(t=round(float(t[i]), 1), dur=round(float(length), 1), f=round(float(np.median(pitch)), 2),
                               snr=round(float(level[idx].mean()), 1), slope=round(float(slope), 3)))
        i = last + 1
    return events


def scan_day(day):
    """Download one day, list its tones, delete the audio."""
    out = RAW / 'days' / f'{day}.json'
    if out.exists():
        return day, 'done before'
    wav = RAW / f'{day}.wav'
    got = subprocess.run(['curl', '-s', '-f', '--retry', '3', '-m', '600', '-o', str(wav), url(day)])
    if got.returncode == 22:   # the archive has no file for this day
        out.write_text(json.dumps(dict(date=day, missing=True)))
        return day, 'not in archive'
    if got.returncode:
        wav.unlink(missing_ok=True)
        return day, f'download failed ({got.returncode}), will retry on the next run'
    x, rate = read_wav(wav)
    wav.unlink()
    events = detect(spectrogram(x, rate))
    out.write_text(json.dumps(dict(date=day, hours=round(len(x) / rate / 3600, 2), ev=events)))
    return day, len(events)


def scan(listing, processes=4):
    (RAW / 'days').mkdir(parents=True, exist_ok=True)
    days = Path(listing).read_text().split()
    with Pool(processes) as pool:
        for day, result in pool.imap_unordered(scan_day, days):
            print(day, result, flush=True)


def call_like(e):
    return e['snr'] >= 8 and 3.5 <= e['dur'] <= 11 and abs(e['slope']) < 0.4 and 46.0 <= e['f'] <= 53.6


def clusters(day, events, fewest=8):
    """For each pitch, the busiest half hour of the day, if it has at least eight call-like tones
    within 0.5 Hz of that pitch. One row per half-hour slot: the pitch with the most tones."""
    events = [e for e in events if call_like(e)]
    if not events:
        return []
    t, f = np.array([e['t'] for e in events]), np.array([e['f'] for e in events])
    best = {}
    for pitch in np.arange(46.0, 53.61, 0.25):
        near = np.abs(f - pitch) <= 0.5
        times = np.sort(t[near])
        if len(times) < fewest:
            continue
        count = np.searchsorted(times, times + 1800) - np.arange(len(times))
        i = count.argmax()
        if count[i] < fewest:
            continue
        w = times[i:i + count[i]]
        other = int(((t >= w[0]) & (t <= w[0] + 1800) & (np.abs(f - pitch) > 1.5)).sum())
        row = dict(date=day, pitch_hz=round(float(pitch), 2), tones=int(count[i]), start_s=round(float(w[0])),
                   tones_at_other_pitches=other, median_gap_s=round(float(np.median(np.diff(w))), 1))
        key = row['start_s'] // 1800
        if key not in best or row['tones'] > best[key]['tones']:
            best[key] = row
    return list(best.values())


def summary():
    """days.csv: every day tried. clusters.csv: the half hours the search flagged."""
    days, found = [], []
    for path in sorted((RAW / 'days').glob('*.json')):
        j = json.loads(path.read_text())
        if 'ev' not in j:
            days.append(dict(date=j['date'], hours='', tones_44_to_56_hz='', call_like_tones_46_to_54_hz='', flagged_half_hours='', note='not in archive'))
            continue
        c = clusters(j['date'], j['ev'])
        found += c
        days.append(dict(date=j['date'], hours=j['hours'], tones_44_to_56_hz=len(j['ev']),
                         call_like_tones_46_to_54_hz=sum(call_like(e) for e in j['ev']), flagged_half_hours=len(c), note=''))
    found.sort(key=lambda r: (-r['tones'], r['date'], r['start_s']))
    for name, rows in (('days.csv', days), ('clusters.csv', found)):
        with open(EVIDENCE / name, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    print(len(days), 'days,', len(found), 'flagged half hours')


def measure(s):
    """Measure every call in one series and the average sound while a call is on."""
    name = f"{s['date'][:4]}-{s['date'][4:6]}-{s['date'][6:]}"
    x = np.concatenate([fetch(s['date'], s['start_s'] + k, 1800) for k in range(0, s['length_s'], 1800)])
    f, t, z = stft(resample_poly(x, 1, STEP), fs=RATE / STEP, nperseg=1024, noverlap=960, boundary=None, padded=False)
    p = 10 * np.log10(np.abs(z) ** 2 + 1e-9)
    band = (f >= s['low_hz']) & (f <= s['high_hz'])
    beside = ((f >= s['low_hz'] - 5) & (f < s['low_hz'] - 1.5)) | ((f > s['high_hz'] + 1.5) & (f <= s['high_hz'] + 5))
    over = p[band].max(0) - median_filter(np.median(p[beside], axis=0), 61)   # dB above the noise at nearby pitches
    pitch = f[band][p[band].argmax(0)]
    runs, n = label(median_filter((over > 11).astype(int), 5) > 0)
    dt = t[1] - t[0]
    calls = []
    for k in range(1, n + 1):
        idx = np.nonzero(runs == k)[0]
        if 2.5 <= len(idx) * dt <= 14:
            calls.append(dict(start_s=round(float(t[idx[0]]) + s['start_s'], 2), length_s=round(len(idx) * dt, 2),
                              start_hz=round(float(np.median(pitch[idx[:4]])), 2), peak_hz=round(float(pitch[idx].max()), 2),
                              end_hz=round(float(np.median(pitch[idx[-4:]])), 2), db_over_noise=round(float(over[idx].mean()), 1)))
    (EVIDENCE / f'calls-{name}.json').write_text(json.dumps(dict(series=s, calls=calls), indent=0) + '\n')

    # Average sound from 5 to 500 Hz while a call is on, against the same number of random moments.
    f2, t2, z2 = stft(x, fs=RATE, nperseg=4096, noverlap=3584, boundary=None, padded=False)
    keep = (f2 >= 5) & (f2 <= 500)
    wide = 10 * np.log10(np.abs(z2[keep]) ** 2 + 1e-9)
    wide -= np.median(wide, axis=1, keepdims=True)
    dt2 = t2[1] - t2[0]
    span = int(4 / dt2)

    def average(starts):
        cols = [wide[:, i:i + span].mean(1) for i in starts if i + span < wide.shape[1]]
        return np.mean(cols, 0)

    starts = [int((c['start_s'] - s['start_s'] + 0.5) / dt2) for c in calls]
    during = average(starts)
    rng = np.random.default_rng(0)
    random_sets = np.array([average(rng.integers(0, wide.shape[1] - span, len(starts))) for _ in range(200)])
    spectrum = dict(note='Average level in dB above each pitch\'s own median, over the first 4 s of each call, and for 200 sets of the same number of random moments.',
                    hz=[round(float(v), 3) for v in f2[keep]], during_calls_db=[round(float(v), 3) for v in during],
                    random_mean_db=[round(float(v), 3) for v in random_sets.mean(0)], random_sd_db=[round(float(v), 3) for v in random_sets.std(0)])
    (EVIDENCE / f'sound-during-calls-{name}.json').write_text(json.dumps(spectrum) + '\n')

    print(name, len(calls), 'calls')


def pictures():
    """Ten minutes of sound from each day in PICTURES, for the page."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    for day, start in PICTURES:
        name = f'{day[:4]}-{day[4:6]}-{day[6:]}'
        f, t, z = stft(resample_poly(fetch(day, start, 600), 1, STEP), fs=RATE / STEP, nperseg=512, noverlap=448, boundary=None, padded=False)
        m = (f >= 20) & (f <= 80)
        img = 10 * np.log10(np.abs(z[m]) ** 2 + 1e-9)
        img -= np.median(img, axis=1, keepdims=True)
        for suffix, size in (('', (11, 3.6)), ('-mobile', (6, 3.4))):
            fig, ax = plt.subplots(figsize=size)
            ax.pcolormesh(t / 60, f[m], img, vmin=-3, vmax=15, cmap='magma', shading='auto', rasterized=True)
            if suffix:
                ax.set_xlim(0, 4)
            ax.set_xlabel(f'Minutes after {start // 3600:02d}:{start % 3600 // 60:02d} UTC, {name}')
            ax.set_ylabel('Pitch, Hz')
            fig.tight_layout()
            fig.savefig(ASSETS / f'whale-52hz-{name}{suffix}.png', dpi=110, metadata={'Software': None})
            plt.close(fig)


def plant():
    """Practice test: add made-up calls of known loudness to a real day and count how many the search finds."""
    RAW.mkdir(parents=True, exist_ok=True)
    wav = RAW / f'{PLANT_DAY}.wav'
    if not wav.exists():
        subprocess.run(['curl', '-s', '-f', '--retry', '3', '-o', str(wav), url(PLANT_DAY)], check=True)
    x, rate = read_wav(wav)
    x = x[:rate * 3600 * 6]
    noise = np.sqrt(np.median(sosfilt(butter(4, [45, 55], btype='band', fs=rate, output='sos'), x[:rate * 600]) ** 2)) * 1.4826   # median to standard deviation
    before = detect(spectrogram(x, rate))
    rows = []
    for db in (-6, 0, 6, 12):
        rng = np.random.default_rng(1)
        y, planted = x.copy(), []
        for t0 in np.arange(300, 6 * 3600 - 300, 97.0):
            pitch, length = rng.uniform(46, 52), rng.uniform(4, 8)
            n = int(length * rate)
            tt = np.arange(n) / rate
            tone = np.sin(2 * np.pi * (pitch * tt - 0.5 * 0.15 * tt ** 2))   # falls 0.15 Hz per second
            i = int(t0 * rate)
            y[i:i + n] += (noise * np.sqrt(2) * 10 ** (db / 20) * np.hanning(n) ** 0.3 * tone).astype(np.float32)
            planted.append((t0, pitch))
        events = detect(spectrogram(y, rate))
        found = sum(any(abs(e['t'] - t0) < 4 and abs(e['f'] - pitch) < 1.5 for e in events) for t0, pitch in planted)
        chance = sum(any(abs(e['t'] - t0) < 4 and abs(e['f'] - pitch) < 1.5 for e in before) for t0, pitch in planted)
        rows.append(dict(loudness_db_vs_noise_in_45_to_55_hz=db, planted=len(planted), found=found, matched_by_tones_already_there=chance))
        print(rows[-1], flush=True)
    record = dict(day=PLANT_DAY, hours=6, tones_found_before_planting=len(before),
                  planted_call='4 to 8 s long, 46 to 52 Hz, falling 0.15 Hz per second, one every 97 s', results=rows)
    (EVIDENCE / 'planted-calls.json').write_text(json.dumps(record, indent=1) + '\n')
    wav.unlink()


if __name__ == '__main__':
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    if command == 'scan':
        scan(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
    elif command == 'summary':
        summary()
    elif command == 'measure':
        for one in SERIES:
            measure(one)
    elif command == 'pictures':
        pictures()
    elif command == 'plant':
        plant()
    else:
        sys.exit(__doc__)
