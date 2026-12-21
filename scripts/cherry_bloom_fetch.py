"""Download the raw inputs for the cherry-bloom check.

    python3 scripts/cherry_bloom_fetch.py            # download what is missing
    python3 scripts/cherry_bloom_fetch.py --refresh  # download everything again

Raw files go to data/raw/new/cherry-bloom/ (or $SLEUTH_RAW/cherry-bloom/) and are not
committed. A manifest.json beside them records each URL, the retrieval date and a SHA-256
checksum. `python3 scripts/cherry_bloom.py --freeze` then writes the compact inputs.
Python standard library only.
"""
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'cherry-bloom'
NCEI = 'https://www.ncei.noaa.gov/access/services/data/v1'
GMU_REPO = 'GMU-CherryBlossomCompetition/peak-bloom-prediction'
# (file, url, what it is)
SOURCES = [
    ('gmu_washingtondc.csv', f'https://raw.githubusercontent.com/{GMU_REPO}/main/data/washingtondc.csv',
     'George Mason University cherry-blossom prediction competition: Washington, DC peak-bloom dates'),
    ('epa.csv', 'https://www.epa.gov/system/files/other-files/2022-07/cherry-blossoms_fig-1.csv',
     'EPA climate indicator "Cherry Blossom Bloom Dates in Washington, D.C." (Figure 1 data)'),
    ('nps_bloomwatch.html', 'https://www.nps.gov/subjects/cherryblossom/bloom-watch.htm',
     'National Park Service Bloom Watch page (stage dates, 2004 onward)'),
]


def ncei(station, start, end):
    q = urllib.parse.urlencode({'dataset': 'daily-summaries', 'stations': station, 'dataTypes': 'TMAX,TMIN,PRCP',
                                'format': 'csv', 'units': 'standard', 'includeStationName': 'true',
                                'startDate': start, 'endDate': end})
    return f'{NCEI}?{q}'


SOURCES += [
    ('USW00013743.csv', ncei('USW00013743', '1941-01-01', '2026-12-19'), 'NOAA daily summaries, Washington Reagan National Airport (from 1941)'),
    ('USW00093725.csv', ncei('USW00093725', '1915-01-01', '1966-12-31'), 'NOAA daily summaries, Washington DC Weather Bureau City office (to 1965)'),
    ('USW00093738.csv', ncei('USW00093738', '1962-01-01', '2026-12-19'), 'NOAA daily summaries, Washington Dulles International Airport (from 1962)'),
]


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'science-sleuth-reproduction/1.0'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    refresh = '--refresh' in sys.argv
    mpath = RAW / 'manifest.json'
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    for name, url, what in SOURCES:
        p = RAW / name
        if refresh or not p.exists():
            p.write_bytes(get(url))
            manifest[name] = {'url': url, 'what': what, 'retrieved': date.today().isoformat()}
        elif name not in manifest:
            manifest[name] = {'url': url, 'what': what, 'retrieved': date.fromtimestamp(p.stat().st_mtime).isoformat()}
        manifest[name]['sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
        manifest[name]['bytes'] = p.stat().st_size
        print(name, manifest[name]['bytes'], manifest[name]['sha256'][:12])
    try:
        c = json.loads(get(f'https://api.github.com/repos/{GMU_REPO}/commits?path=data/washingtondc.csv&per_page=1'))[0]
        manifest['gmu_washingtondc.csv']['last_commit'] = {'sha': c['sha'], 'date': c['commit']['committer']['date']}
    except Exception as ex:  # the commit note is informational only
        print('commit lookup skipped:', ex)
    mpath.write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
