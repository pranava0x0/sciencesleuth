"""Download hourly airport temperature records for the airport-thermometer check.

    SLEUTH_RAW=/path/to/data/raw/new python3 scripts/airport_flights_fetch.py

Saves to $SLEUTH_RAW/airport-flights/ (default data/raw/new/airport-flights/). Files already present are
skipped, so an interrupted run resumes. Then run `python3 scripts/airport_flights.py --freeze` to build the
compact inputs. Python standard library only.

Sources (open, no key), both from NOAA's Integrated Surface Database on Amazon's open-data service:
  station list   https://noaa-isd-pds.s3.amazonaws.com/isd-history.csv
  hourly values  https://noaa-isd-pds.s3.amazonaws.com/isd-lite/data/<year>/<USAF>-<WBAN>-<year>.gz
"""
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import airport_flights as af

BASE = 'https://noaa-isd-pds.s3.amazonaws.com/'
UA = {'User-Agent': 'science-sleuth-research/1.0'}


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            time.sleep(2 + 3 * k)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(2 + 3 * k)
    raise RuntimeError('failed: ' + url)


def save(name, url):
    p = af.RAW / name
    if p.exists() and p.stat().st_size > 0:
        return True
    body = get(url)
    if body is None:
        return False
    p.write_bytes(body)
    return True


def main():
    af.RAW.mkdir(parents=True, exist_ok=True)
    save('isd-history.csv', BASE + 'isd-history.csv')
    stations = af.select_stations(af.RAW / 'isd-history.csv')
    jobs = [(f'{s["id"]}-{y}.gz', f'{BASE}isd-lite/data/{y}/{s["id"]}-{y}.gz') for s in stations for y in af.YEARS]
    with ThreadPoolExecutor(24) as ex:
        got = list(ex.map(lambda j: save(*j), jobs))
    print(f'{len(stations)} stations, {sum(got)} of {len(jobs)} station-years present')


if __name__ == '__main__':
    main()
