#!/usr/bin/env python3
"""Download the Harvard plate (DASCH DR7) rows for T Coronae Borealis and its comparison stars.

    python3 scripts/tcrb_dip_fetch.py              # download into a folder named for today's date
    python3 scripts/tcrb_dip_fetch.py 2026-12-22   # re-use (or complete) an earlier dated folder
    python3 scripts/tcrb_dip.py --freeze           # then freeze the compact inputs

Raw responses go to $SLEUTH_RAW/tcrb-dip/<date>/ (default data/raw/new/tcrb-dip/<date>/, which
git ignores). manifest.json beside them records, for every file, the request URL, the JSON body
that was posted, the retrieval time and a SHA-256 checksum. Re-runs keep completed files.

Source: the public DASCH DR7 web API (https://dasch.cfa.harvard.edu/dr7/web-apis/), base
https://api.starglass.cfa.harvard.edu/public/, which needs no key. No AAVSO data are used.
Comparison stars are chosen from the reference catalogue alone, by the rule in tcrb_dip.py,
before any of their lightcurves is downloaded. Python standard library only.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tcrb_dip as td  # noqa: E402

API = 'https://api.starglass.cfa.harvard.edu/public/'
UA = {'User-Agent': 'science-sleuth-reproduction/1.0', 'Accept': 'application/json'}


def post(url, payload, tries=4):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers={**UA, 'Content-Type': 'application/json'})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.read()
        except Exception as exc:  # the public API has low rate limits; back off and retry
            if k == tries - 1:
                raise
            print('  retry', url, exc, flush=True)
            time.sleep(5 * (k + 1))


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    folder = td.RAW / day
    folder.mkdir(parents=True, exist_ok=True)
    mpath = folder / 'manifest.json'
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}

    def keep(name, endpoint, payload):
        path = folder / name
        # a response saved without its manifest entry (an interrupted run) is fetched again
        if not path.exists() or path.stat().st_size == 0 or name not in manifest:
            path.write_bytes(post(API + endpoint, payload))
            manifest[name] = {'url': API + endpoint, 'method': 'POST', 'body': payload,
                              'retrieved': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
            fresh = True
        else:
            fresh = False
        manifest[name]['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest[name]['bytes'] = path.stat().st_size
        mpath.write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')
        print(name, manifest[name]['bytes'], manifest[name]['sha256'][:12], flush=True)
        if fresh:   # pause only after the manifest is on disk
            time.sleep(1)
        return path

    pos = dict(ra_deg=td.RA, dec_deg=td.DEC)
    # the first comparison-star rule, which found no star; --freeze reads this file to show why it was dropped
    first = td.FIRST_RULE['radius_arcsec']
    keep('catalog-r%d.json' % first, 'dasch/dr7/querycat', dict(refcat='apass', radius_arcsec=first, **pos))
    cat = keep('catalog-r%d.json' % td.CATALOG_RADIUS, 'dasch/dr7/querycat', dict(refcat='apass', radius_arcsec=td.CATALOG_RADIUS, **pos))
    rows = td.read_csv_json(cat)
    target = td.find_target(rows)
    keep('lc-target.json', 'dasch/dr7/lightcurve',
         dict(refcat='apass', ref_number=int(target['ref_number']), gsc_bin_index=int(target['gsc_bin_index'])))
    for star in td.choose_comparisons(rows):
        keep('lc-%s.json' % star['ref_number'], 'dasch/dr7/lightcurve',
             dict(refcat='apass', ref_number=int(star['ref_number']), gsc_bin_index=int(star['gsc_bin_index'])))
    print('done', folder, flush=True)


if __name__ == '__main__':
    main()
