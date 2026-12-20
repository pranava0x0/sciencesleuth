"""Resume OCR of low-text DCPS archive pages, preserving native extraction separately."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = [ROOT / 'data/raw/new/history/dcps-sole-source',
           ROOT / 'data/raw/new/history/dcps-solicitations']


def save(path, value):
    path.with_suffix('.tmp').write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    path.with_suffix('.tmp').replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-seconds', type=int, default=18000)
    args = parser.parse_args()
    start = time.monotonic()
    engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    seen = {}
    status = dict(started_utc=datetime.now(timezone.utc).isoformat(), documents=[], errors=[],
                  new_pages=0, complete=False)
    status_path = FOLDERS[0] / 'archive-ocr-status.json'
    for folder in FOLDERS:
        for source in sorted(folder.glob('*.pdf')):
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if digest in seen:
                status['documents'].append(dict(file=str(source.relative_to(ROOT)),
                                                duplicate_of=seen[digest]))
                continue
            seen[digest] = str(source.relative_to(ROOT))
            text_file = source.with_suffix('.pages.json')
            if not text_file.exists():
                status['errors'].append(dict(file=str(source.relative_to(ROOT)),
                                             error='Native extraction missing; file may be corrupt'))
                continue
            native = json.loads(text_file.read_text())
            low = [i for i, text in enumerate(native) if len(re.sub(r'\s+', '', text)) < 100]
            output = source.with_suffix('.ocr.json')
            prior = json.loads(output.read_text()) if output.exists() else {}
            record = dict(file=str(source.relative_to(ROOT)), sha256=digest,
                          pages=len(native), low_text_pages=[i + 1 for i in low],
                          ocr_file=str(output.relative_to(ROOT)) if low else None)
            status['documents'].append(record)
            try:
                pdf = pdfium.PdfDocument(source)
                for i in low:
                    if str(i) in prior:
                        continue
                    if time.monotonic() - start >= args.max_seconds:
                        save(output, prior); save(status_path, status)
                        print('Time limit; retained page checkpoints', flush=True)
                        return
                    page = pdf[i]
                    image = np.asarray(page.render(scale=1.6).to_pil().convert('RGB'))
                    page.close()
                    lines, _ = engine(image)
                    prior[str(i)] = '\n'.join(line[1] for line in (lines or []))
                    status['new_pages'] += 1
                    save(output, prior)
                    if status['new_pages'] % 10 == 0:
                        save(status_path, status)
                        print('OCR', status['new_pages'], source.name, 'page', i + 1, flush=True)
                pdf.close()
                record['ocr_pages_complete'] = len([i for i in low if str(i) in prior])
            except Exception as exc:
                status['errors'].append(dict(file=str(source.relative_to(ROOT)), error=str(exc)))
            save(status_path, status)
    status.update(complete=True, finished_utc=datetime.now(timezone.utc).isoformat())
    save(status_path, status)
    print('Finished', status['new_pages'], 'new pages;', len(status['errors']), 'errors', flush=True)


if __name__ == '__main__':
    main()
