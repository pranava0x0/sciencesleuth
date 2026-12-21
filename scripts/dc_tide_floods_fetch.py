"""Download tide-gauge, sea-level-trend, flood-count and river-flow records for the high-tide flood check.

    SLEUTH_RAW=/path/to/data/raw/new python3 scripts/dc_tide_floods_fetch.py

Saves to $SLEUTH_RAW/tides/ (default data/raw/new/tides/). Files already present are skipped, so an
interrupted run resumes. Then run `python3 scripts/dc_tide_floods.py --freeze` to build the compact inputs.
Python standard library only.

Sources (all open, no key):
  NOAA CO-OPS data API   https://api.tidesandcurrents.noaa.gov/api/prod/datagetter  (hourly_height, monthly_mean)
  NOAA CO-OPS metadata   https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/<id>/{floodlevels,datums}.json
  NOAA CO-OPS data API   https://api.tidesandcurrents.noaa.gov/dpapi/prod/webapi/ (sea-level trends, annual flood counts)
  USGS daily values      https://waterservices.usgs.gov/nwis/dv/  (site 01646500, parameter 00060)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'tides'
STATIONS = {'8594900': 1920, '8574680': 1900, '8575512': 1920}   # id -> first year to ask for
LAST_YEAR = 2025
DATA = 'https://api.tidesandcurrents.noaa.gov/api/prod/datagetter'
MD = 'https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations'
DP = 'https://api.tidesandcurrents.noaa.gov/dpapi/prod/webapi'
USGS = 'https://waterservices.usgs.gov/nwis/dv/'
UA = {'User-Agent': 'science-sleuth-research/1.0'}


def get(url, tries=8):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(3 + 5 * k)
    raise RuntimeError('failed: ' + url)


def save(name, url):
    p = RAW / name
    if p.exists() and p.stat().st_size > 0:
        return
    p.write_bytes(get(url))


def datagetter(product, st, begin, end):
    q = dict(product=product, application='science-sleuth', begin_date=begin, end_date=end, datum='STND',
             station=st, time_zone='lst', units='metric', format='json')
    return DATA + '?' + urllib.parse.urlencode(q)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = []
    for st, y0 in STATIONS.items():
        for part in ('floodlevels', 'datums'):
            jobs.append((f'{part}-{st}.json', f'{MD}/{st}/{part}.json?units=metric' if part == 'datums' else f'{MD}/{st}/{part}.json'))
        jobs.append((f'meta-{st}.json', f'{MD}/{st}.json?expand=details'))
        jobs.append((f'monthly-{st}.json', datagetter('monthly_mean', st, f'{y0}0101', f'{LAST_YEAR}1231')))
        for y in range(y0, LAST_YEAR + 1):
            jobs.append((f'hourly-{st}-{y}.json', datagetter('hourly_height', st, f'{y}0101', f'{y}1231')))
    jobs.append(('sealvltrends.json', f'{DP}/product/sealvltrends.json'))
    jobs.append(('htf-annual-8594900.json', f'{DP}/htf/htf_annual.json?station=8594900&units=metric&datum=MHHW'))
    jobs.append(('htf-annual-8574680.json', f'{DP}/htf/htf_annual.json?station=8574680&units=metric&datum=MHHW'))
    jobs.append(('htf-annual-8575512.json', f'{DP}/htf/htf_annual.json?station=8575512&units=metric&datum=MHHW'))
    for a in range(1930, 2026, 10):
        b = min(a + 9, 2025)
        q = urllib.parse.urlencode(dict(format='json', sites='01646500', parameterCd='00060', startDT=f'{a}-01-01', endDT=f'{b}-12-31'))
        jobs.append((f'usgs-01646500-{a}.json', f'{USGS}?{q}'))
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda j: save(*j), jobs))
    print(f'{len(jobs)} files in {RAW}')


if __name__ == '__main__':
    main()
