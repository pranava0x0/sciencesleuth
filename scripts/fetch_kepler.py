"""Restore the exact public Kepler inputs using the published file manifest."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'data/raw/kepler'
DEST.mkdir(parents=True,exist_ok=True)
files=json.loads((ROOT/'docs/data/kepler-analysis.json').read_text())['files']


def fetch(record):
    path=DEST/record['file']
    if not path.exists():
        request=urllib.request.Request(record['url'],headers={'User-Agent':'Mozilla/5.0 ScienceSleuth reproducible research'})
        body=urllib.request.urlopen(request,timeout=90).read()
        if hashlib.sha256(body).hexdigest()!=record['sha256']:
            raise ValueError(f"Archive bytes changed: {record['file']}")
        path.write_bytes(body)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:
        raise ValueError(f"Checksum mismatch: {path}")
    return path.stat().st_size


if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        sizes=list(pool.map(fetch,files))
    (DEST/'gaia.csv').write_bytes((ROOT/'data/evidence/kepler-gaia-dr3.csv').read_bytes())
    print(f'{len(sizes)} FITS files verified; {sum(sizes):,} bytes')
