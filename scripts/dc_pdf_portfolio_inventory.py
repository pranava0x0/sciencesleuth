"""Inventory embedded files which ordinary PDF page extraction can miss.

This reads the public research cache only. It does not execute attachments,
publish their contents, or classify any transaction as improper.
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw/new/history/pdf-portfolios'


def inspect(path):
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    p = Path(path)
    row = {'file': str(p.relative_to(ROOT)), 'bytes': p.stat().st_size}
    try:
        reader = PdfReader(p, strict=False)
        row.update(status='checked', portfolio='/Collection' in reader.root_object,
                   attachment_names=list(reader.attachments.keys()))
    except Exception as exc:
        row.update(status='error', error=f'{type(exc).__name__}: {exc}')
    return row


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = sorted((ROOT / 'data/raw/new').rglob('*.pdf'))
    paths = [p for p in paths if OUT not in p.parents]
    done = {}
    cache = OUT / 'checks.jsonl'
    if cache.exists():
        for line in cache.read_text().splitlines():
            row = json.loads(line)
            done[row['file']] = row
    pending = [p for p in paths if str(p.relative_to(ROOT)) not in done]
    with ProcessPoolExecutor(max_workers=2) as pool, cache.open('a') as log:
        futures = [pool.submit(inspect, str(p)) for p in pending]
        for future in as_completed(futures):
            row = future.result()
            done[row['file']] = row
            log.write(json.dumps(row) + '\n'); log.flush()
            if row.get('attachment_names') or row.get('portfolio'):
                print(json.dumps(row), flush=True)
    result = {
        'checked_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Downloaded public PDFs under data/raw/new; duplicate files retained.',
        'files_checked': len(done),
        'files_with_embedded_material': [r for r in done.values()
                                       if r.get('attachment_names') or r.get('portfolio')],
        'errors': [r for r in done.values() if r['status'] == 'error'],
        'limitation': 'An outer PDF page count excludes embedded attachments. '
                      'This inventory does not imply attachment text was reviewed.'
    }
    (OUT / 'inventory.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'checked': len(done),
                      'with_embedded_material': len(result['files_with_embedded_material']),
                      'errors': len(result['errors'])}), flush=True)


if __name__ == '__main__':
    main()
