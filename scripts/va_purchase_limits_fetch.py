"""Fetch Virginia eVA purchase-order files (fiscal years 2022-2025) and the procurement rules that set the limits.

Large files go to data/raw/new/virginia/ (or $SLEUTH_VA_RAW), which is not committed.
Existing files, or .gz copies of them, are kept, so a second run only re-checks hashes.

    python3 scripts/va_purchase_limits_fetch.py
"""
import datetime
import gzip
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_VA_RAW', ROOT / 'data/raw/new/virginia'))
D = 'https://data.virginia.gov/dataset/'
FILES = {
    'eva2022.csv': D + '43416865-c358-4a19-8306-071a638cc5a2/resource/aeff9951-9359-41a2-a787-7ff53b79691c/download/rows.csv',
    'eva2023.csv': D + '31a27bb8-5074-4cda-aeee-1db301194891/resource/3c7f1bde-35b0-4fbf-b89c-978a19124d53/download/eva_procurement_data_2023.csv',
    'eva2024.csv': D + '570f4ddb-7dca-4e2f-a329-ffad0e295e7a/resource/25a59527-f14a-475d-b8da-af0155015887/download/eva_procurement_data_2024.csv',
    'eva2025.csv': D + '8edfcb13-f18f-4bdf-be87-2484838348e2/resource/b8dc22a8-e96e-460f-9d5c-8dede67fddda/download/eva_procurement_data_2025.csv',
    'dictionary-2025.csv': D + '8edfcb13-f18f-4bdf-be87-2484838348e2/resource/5adf5d36-03da-4732-a2a4-e376dcb5a6fd/download/25a59527-f14a-475d-b8da-af0155015887-data-dictionary.csv',
    'code-2.2-4303.html': 'https://law.lis.virginia.gov/vacode/title2.2/chapter43/section2.2-4303/',
    'dgs-memo-2020-vppa-changes.pdf': 'https://www.co.rockbridge.va.us/DocumentCenter/View/2263/changesmemo-vppa-july-2020-final',
    'apspm-2020-pim37.pdf': 'https://dgs.virginia.gov/globalassets/business-units/dps/documents/apspm/pim37-7-1-2020.pdf',
    'apspm-2022-11.pdf': 'https://dgs.virginia.gov/globalassets/business-units/dps/documents/apspm/apspm-2022.pdf',
    'apspm-2025-07.pdf': 'https://dgs.virginia.gov/globalassets/business-units/dps/documents/apspm/apspm_2025_pim45_final.pdf',
}


def download(name, url):
    p = RAW / name
    packed = p.with_name(name + '.gz')
    for kept in (p, packed):
        if kept.exists() and kept.stat().st_size > 0:
            return kept
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=120) as r, open(p.with_suffix(p.suffix + '.part'), 'wb') as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
            p.with_suffix(p.suffix + '.part').rename(p)
            return p
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


def size_and_sha256(p):
    """Size and hash of the file as published, so a .gz copy gives the same values as the original."""
    h = hashlib.sha256()
    size = 0
    with (gzip.open if p.suffix == '.gz' else open)(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
            size += len(b)
    return size, h.hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, url in FILES.items():
        p = download(name, url)
        size, digest = size_and_sha256(p)
        rows.append(dict(file=name, url=url, bytes=size, sha256=digest))
        print(name, size)
    (RAW / 'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), files=rows), indent=1))


if __name__ == '__main__':
    main()
