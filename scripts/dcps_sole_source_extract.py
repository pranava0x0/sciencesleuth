"""Extract the acquired DCPS notice attachments without treating OCR gaps as absence."""
from pathlib import Path
from datetime import datetime, timezone
import json
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw/new/history/dcps-sole-source'


def main():
    manifest = json.loads((OUT / 'documents.json').read_text())
    records = []
    for item in manifest['documents']:
        source = ROOT / item['file']
        record = dict(item)
        target = source.with_suffix('.pages.json')
        try:
            if target.exists():
                pages = json.loads(target.read_text())
            elif source.suffix == '.pdf':
                pages = [page.extract_text() or '' for page in PdfReader(source).pages]
            elif source.suffix == '.docx':
                with zipfile.ZipFile(source) as archive:
                    document = ET.fromstring(archive.read('word/document.xml'))
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                pages = ['\n'.join(''.join(p.itertext()) for p in document.findall('.//w:p', ns))]
            elif source.suffix == '.doc':
                result = subprocess.run(['textutil', '-convert', 'txt', '-stdout', str(source)],
                                        capture_output=True, text=True, check=True, timeout=45)
                pages = [result.stdout]
            else:
                raise ValueError('Unsupported attachment format')
            target.write_text(json.dumps(pages, ensure_ascii=False))
            record.update(text_file=str(target.relative_to(ROOT)), extracted_units=len(pages),
                          units='physical pages' if source.suffix == '.pdf' else 'whole document',
                          low_text_units=sum(len(page.strip()) < 120 for page in pages),
                          text_status='extracted')
        except Exception as exc:
            record.update(text_status='failed', text_error=str(exc))
        records.append(record)
        if len(records) % 25 == 0:
            print('Extracted', len(records), '/', len(manifest['documents']), flush=True)
    result = dict(finished_utc=datetime.now(timezone.utc).isoformat(), documents=records)
    (OUT / 'extraction.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Finished', len(records), 'attachments;',
          sum(r['text_status'] == 'failed' for r in records), 'failures', flush=True)


if __name__ == '__main__':
    main()
