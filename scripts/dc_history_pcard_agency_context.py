"""Acquire bounded original agency context, including public hearing metadata.

Calendar POST schema is taken from the council's public frontend bundle, cached
as pcard-context/hearings-main.js. No testimony is submitted or modified.
"""
import hashlib
import json
import urllib.request
from pypdf import PdfReader
from dc_history_acquire import ROOT, RAW, UA, get, write, now

DEST = RAW / 'pcard-context'
BASE = 'https://lims.dccouncil.gov/Hearings/API/Public/'

def calendar(year, month):
    path = DEST / f'calendar-{year}-{month:02d}.json'
    payload = {'month': month, 'year': year, 'committeeId': 0, 'searchText': ''}
    url = BASE + 'GetHearingsCalendar'
    if not path.exists():
        req = urllib.request.Request(url, json.dumps(payload).encode(),
                                     {'User-Agent': UA, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=90) as response:
            body = response.read()
        path.write_bytes(body)
        write(path.with_suffix('.json.source.json'),
              {'url': url, 'method': 'POST', 'body': payload,
               'retrieved_at': now(), 'timezone': 'America/New_York',
               'sha256': hashlib.sha256(body).hexdigest()})
    data = json.loads(path.read_text())
    assert isinstance(data, list), data
    return data

def pdf(sid, url):
    path = get('pcard-context/' + sid + '.pdf', url)
    pages = [p.extract_text() or '' for p in PdfReader(path).pages]
    write(path.with_suffix('.pages.json'), pages)
    return {'id': sid, 'url': url, 'raw_file': str(path.relative_to(ROOT)),
            'text_file': str(path.with_suffix('.pages.json').relative_to(ROOT)),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'physical_pages': len(pages)}

def main():
    records = []
    for sid, url in [
        ('ota-2023-oversight', 'https://dccouncil.gov/wp-content/uploads/2023/02/Pre-Hearing-Responses-OTA.pdf'),
        ('ota-2025-oversight', 'https://dccouncil.gov/wp-content/uploads/2025/02/OTA-Pre-Hearing-Responses-01.30.2025-1.pdf'),
        ('ota-2025-oversight-attachments', 'https://dccouncil.gov/wp-content/uploads/2025/02/OTA-Pre-Hearing-Attachments.pdf'),
    ]:
        try:
            row = pdf(sid, url)
            records.append(row)
            print(sid, row['physical_pages'], flush=True)
        except Exception as exc:
            records.append({'id': sid, 'url': url, 'error': str(exc)})
        write(DEST / 'agency-context-source-inventory.json',
              {'updated_at': now(), 'timezone': 'America/New_York', 'records': records})
    matches = []
    for year in [2023, 2024, 2025]:
        for month in [1, 2, 3]:
            for row in calendar(year, month):
                text = json.dumps(row).lower()
                if any(term in text for term in ['youth rehabilitation', 'tenant advocate', 'attorney general']):
                    matches.append(row)
                    print(year, month, row.get('hearingId'), row.get('hearingTitle'), flush=True)
    write(DEST / 'selected-agency-hearings.json',
          {'updated_at': now(), 'timezone': 'America/New_York', 'hearings': matches})

if __name__ == '__main__':
    main()
