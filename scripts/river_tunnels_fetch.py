"""Download the public inputs for the river-tunnels check (docs/river-tunnels.html).

    SLEUTH_RAW=/path/to/data/raw/new python3 scripts/river_tunnels_fetch.py

Files go to $SLEUTH_RAW/river-tunnels/ (default data/raw/new/river-tunnels/), outside git.
Existing files are kept, so a re-run only fills gaps. A manifest with sha256 hashes is written.
Then run: python3 scripts/river_tunnels.py --freeze

Sources
  USGS Water Services (waterservices.usgs.gov): instantaneous (iv) dissolved oxygen, parameter 00300,
    at Northeast Branch Anacostia River at Riverdale 01649500 (June-September 2008-2025) and at the only
    tidal Anacostia continuous oxygen monitor, 01651812 Anacostia Park boat ramp (2023-2025 request);
    daily (dv) mean water temperature 00010 and discharge 00060 at 01649500.
  Water Quality Portal (waterqualitydata.us): DOEE dissolved-oxygen results in the tidal Anacostia and Potomac.
  NOAA NCEI daily summaries, Reagan National Airport (USW00013743): temperature and rainfall.
  DC Water pages on the two tunnel openings.
Python standard library only.
"""
import datetime as dt
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'river-tunnels'
UA = {'User-Agent': 'Mozilla/5.0 (science-sleuth reproducible check)'}
NWIS = 'https://waterservices.usgs.gov/nwis/'


def get(url, check_json=False):
    for attempt in range(4):
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
            if check_json:
                json.loads(body)  # a truncated response must not be saved
            return body
        except Exception:
            if attempt == 3:
                raise
            time.sleep(4 * (attempt + 1))


def sources():
    out = []
    for y in range(2008, 2026):
        out.append((f'iv-01649500-00300-{y}.json', NWIS + 'iv/?' + urllib.parse.urlencode(
            dict(format='json', sites='01649500', parameterCd='00300', startDT=f'{y}-06-01', endDT=f'{y}-09-30', siteStatus='all'))))
    out.append(('iv-01651812-00300.json', NWIS + 'iv/?' + urllib.parse.urlencode(
        dict(format='json', sites='01651812', parameterCd='00300', startDT='2023-04-01', endDT='2025-12-31', siteStatus='all'))))
    for p in ('00060', '00010'):
        out.append((f'dv-01649500-{p}.json', NWIS + 'dv/?' + urllib.parse.urlencode(
            dict(format='json', sites='01649500', parameterCd=p, statCd='00003', startDT='2000-01-01', endDT='2025-12-31', siteStatus='all'))))
    for s in ('01651827', '01651812', '01649500'):
        out.append((f'site-catalog-{s}.rdb', NWIS + 'site/?' + urllib.parse.urlencode(
            dict(format='rdb', sites=s, seriesCatalogOutput='true', siteStatus='all'))))
    out.append(('wqp-tidal-do.csv', 'https://www.waterqualitydata.us/data/Result/search?' + urllib.parse.urlencode(
        dict(bBox='-77.06,38.84,-76.90,38.96', characteristicName='Dissolved oxygen (DO)', startDateLo='01-01-2000',
             mimeType='csv', dataProfile='narrowResult', zip='no'))))
    out.append(('noaa-dca-daily-2000-2025.json', 'https://www.ncei.noaa.gov/access/services/data/v1?' + urllib.parse.urlencode(
        dict(dataset='daily-summaries', stations='USW00013743', startDate='2000-01-01', endDate='2025-12-31',
             dataTypes='PRCP,TMAX,TMIN', units='metric', includeAttributes='false', format='json'))))
    out.append(('dcwater-art-opening-2018.html', 'https://www.dcwater.com/whats-going-on/news/dc-water-delivers-cleaner-anacostia-river-opening-first-leg-massive-tunnel'))
    out.append(('dcwater-nebt-project.html', 'https://www.dcwater.com/projects/northeast-boundary-tunnel-project-0'))
    out.append(('dcwater-potomac-tunnel-project.html', 'https://www.dcwater.com/projects/potomac-river-tunnel-project'))
    return out


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    records = []
    for name, url in sources():
        p = RAW / name
        if not p.exists():
            p.write_bytes(get(url, name.endswith('.json')))
            time.sleep(.5)
        records.append(dict(file=name, url=url, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    (RAW / 'manifest.json').write_text(json.dumps(dict(
        recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat(), sources=records,
        caveat='Files already on disk are kept as they were; the manifest time is when it was written, not when each file was fetched.'), indent=1) + '\n')
    print('files', len(records), 'in', RAW)


if __name__ == '__main__':
    main()
