"""Selected original agency context for newly screened purchase-card groups.

Source retrieval is cached and hashed. No result is treated as a finding merely
because an agency/merchant/day group crossed a reference amount.
"""
import hashlib
from pypdf import PdfReader
from dc_history_acquire import ROOT, RAW, get, write, now

ITEMS = [
    ('oag-2023-oversight', 'https://dccouncil.gov/wp-content/uploads/2023/03/FY22-23-OAG-Performance-Oversight-Pre-hearing.pdf'),
    ('oag-2024-oversight', 'https://dccouncil.gov/wp-content/uploads/2024/08/OAG-FY23-24-Oversight-Pre-Hearing-Questions-RESPONSES.pdf'),
    ('cah-2025-oversight', 'https://dccouncil.gov/wp-content/uploads/2025/03/CAH-2025-Prehearing-Responses.pdf'),
]

def main():
    records = []
    for sid, url in ITEMS:
        row = {'id': sid, 'url': url}
        try:
            path = get('pcard-context/' + sid + '.pdf', url)
            pages = [page.extract_text() or '' for page in PdfReader(path).pages]
            text_path = path.with_suffix('.pages.json')
            write(text_path, pages)
            row.update(raw_file=str(path.relative_to(ROOT)),
                       text_file=str(text_path.relative_to(ROOT)),
                       physical_pages=len(pages),
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            print(sid, len(pages), flush=True)
        except Exception as exc:
            row['error'] = str(exc)
        records.append(row)
        write(RAW / 'pcard-context/new-context-source-inventory.json',
              {'updated_at': now(), 'timezone': 'America/New_York',
               'scope': 'Selected agency context; not a misconduct finding.',
               'records': records})

if __name__ == '__main__':
    main()
