"""Download the raw inputs for the Washington heat-record check.

    python3 scripts/dc_heat_record_fetch.py            # download what is missing for today's run
    python3 scripts/dc_heat_record_fetch.py --refresh  # download everything again

Raw files go to data/raw/new/dc-heat-record/<retrieval date>/ (or $SLEUTH_RAW/dc-heat-record/...),
which git ignores. A manifest.json beside them records each request URL, the retrieval date, the
byte count and a SHA-256 checksum. `python3 scripts/dc_heat_record.py --freeze` then writes the
compact inputs kept in data/evidence/dc-heat-record/.

What is downloaded:
  * NOAA NCEI Access Data Service, dataset daily-summaries (GHCN-Daily), TMAX and TMIN for five
    stations, 1960-2025, in 20-year pieces, with units=standard requested explicitly and the
    quality-flag attributes included (includeAttributes=true).
  * The same service for 2020-2025 with units=metric, so the freeze step can check that the
    "standard" values are degrees Fahrenheit (F = C x 9/5 + 32) instead of assuming it.
  * NOAA's Historical Observing Metadata Repository (HOMR) full station histories (date=all).
  * The Access Data Service documentation page, for the units parameter.
Python standard library only.
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'dc-heat-record'
NCEI = 'https://www.ncei.noaa.gov/access/services/data/v1'
HOMR = 'https://www.ncei.noaa.gov/access/homr/services/station'
DOC = 'https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation'
# GHCN-Daily id -> (HOMR station id, name)
STATIONS = {
    'USW00013743': ('20027254', 'Washington Reagan National Airport, VA'),
    'USW00093738': ('20027277', 'Washington Dulles International Airport, VA'),
    'USW00093721': ('20009551', 'Baltimore-Washington International Airport, MD'),
    'USW00013734': ('10013117', 'Martinsburg Eastern West Virginia Regional Airport, WV'),
    'USC00180700': ('20009538', 'Beltsville, MD'),
}
CHUNKS = [(1960, 1979), (1980, 1999), (2000, 2019), (2020, 2025)]
UA = {'User-Agent': 'science-sleuth-reproduction/1.0'}


def ncei(station, y0, y1, units):
    q = urllib.parse.urlencode({'dataset': 'daily-summaries', 'stations': station, 'dataTypes': 'TMAX,TMIN',
                                'startDate': f'{y0}-01-01', 'endDate': f'{y1}-12-31', 'format': 'csv',
                                'units': units, 'includeAttributes': 'true', 'includeStationName': 'true'})
    return f'{NCEI}?{q}'


def sources():
    out = []
    for sid, (homr, name) in STATIONS.items():
        for y0, y1 in CHUNKS:
            out.append((f'{sid}_{y0}-{y1}_standard.csv', ncei(sid, y0, y1, 'standard'), f'NCEI daily summaries, {name}, {y0}-{y1}, units=standard'))
        out.append((f'{sid}_2020-2025_metric.csv', ncei(sid, 2020, 2025, 'metric'), f'NCEI daily summaries, {name}, 2020-2025, units=metric (unit check)'))
        out.append((f'homr_{sid}.json', f'{HOMR}/{homr}?date=all&definitions=false&phrData=true', f'NOAA HOMR station history, {name}, all dates'))
    out.append(('ncei_access_data_service_documentation.html', DOC, 'NCEI Access Data Service API documentation (units parameter)'))
    return out


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                body = r.read()
            if not body:
                raise ValueError('empty response')
            return body
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as ex:
            print('retry', k + 1, url[:90], ex, file=sys.stderr)
            time.sleep(5 + 10 * k)
    raise RuntimeError('failed: ' + url)


def check(name, body):
    """Reject error envelopes saved as data."""
    if name.endswith('.csv'):
        head = body[:200].decode('utf-8', 'replace')
        if not head.startswith('"STATION"') or 'TMAX' not in head:
            raise RuntimeError(f'{name}: not a daily-summaries CSV: {head[:120]!r}')
    elif name.endswith('.json'):
        d = json.loads(body)
        if not d.get('stationCollection', {}).get('stations'):
            raise RuntimeError(f'{name}: no HOMR station record')


def main():
    run = BASE / date.today().isoformat()
    run.mkdir(parents=True, exist_ok=True)
    refresh = '--refresh' in sys.argv
    mpath = run / 'manifest.json'
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    for name, url, what in sources():
        p = run / name
        if refresh or not p.exists():
            body = get(url)
            check(name, body)
            p.write_bytes(body)
            manifest[name] = {'url': url, 'what': what, 'retrieved': date.today().isoformat()}
        manifest[name]['sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
        manifest[name]['bytes'] = p.stat().st_size
        print(name, manifest[name]['bytes'], manifest[name]['sha256'][:12])
        mpath.write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')
    print('saved in', run)


if __name__ == '__main__':
    main()
