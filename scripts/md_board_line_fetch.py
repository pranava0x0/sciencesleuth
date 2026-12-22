"""Fetch Maryland state payment records (annual totals by agency and vendor) near $200,000, $100,000 and $50,000.

Saves raw responses outside the repository (SLEUTH_RAW, default data/raw/new) under maryland/.
Dataset: State of Maryland Payments Data, https://opendata.maryland.gov/d/7syw-q4cy (Socrata).
Python standard library only. Run:  python3 scripts/md_board_line_fetch.py
"""
import datetime
import hashlib
import json
import os
import re
import time
import zlib
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new'))
OUT = RAW / 'maryland'
BASE = 'https://opendata.maryland.gov'
DATA = BASE + '/resource/7syw-q4cy.json'
VIEW = BASE + '/api/views/7syw-q4cy.json'
HEAD = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}
FY = range(2019, 2027)
BPW = 'https://bpw.maryland.gov'
TERMS = ['OLD SOLOMONS ISLAND', 'PARKER FORESTRY']  # the two examples on the page, searched in Board agendas
manifest = []


def pdf_text(data):
    """Plain-text strings from the text-drawing operators of a simple PDF (enough to search agendas)."""
    out = []
    for m in re.finditer(rb'stream\r?\n(.*?)endstream', data, re.S):
        try:
            s = zlib.decompress(m.group(1))
        except Exception:
            continue
        for a, b in re.findall(rb'\[(.*?)\]\s*TJ|\((.*?)\)\s*Tj', s, re.S):
            out.append(b''.join(re.findall(rb'\((.*?)(?<!\\)\)', a)).decode('latin1') if a else b.decode('latin1'))
    return re.sub(r'\s+', ' ', ' '.join(out))


def agenda_scan():
    """Download the Board of Public Works agendas linked from its home page and count name matches."""
    home = get(BPW + '/Pages/default.aspx').decode('utf-8', 'replace')
    links = sorted(set(re.findall(r'/MeetingDocs/(\d{4}-[A-Za-z]+-\d+-Agenda)\.pdf', home)))
    d = OUT / 'agendas'
    d.mkdir(exist_ok=True)
    result = []
    for name in links:
        p = d / (name + '.txt')
        if not p.exists() or p.stat().st_size == 0:
            p.write_text(pdf_text(get(f'{BPW}/MeetingDocs/{name}.pdf')))
            time.sleep(.3)
        t = p.read_text().upper()
        result.append(dict(meeting=name[:-7], characters=len(t), matches={x: t.count(x) for x in TERMS}))
    (OUT / 'agenda-scan.json').write_text(json.dumps(dict(source=BPW + '/Pages/default.aspx', terms=TERMS, meetings=result), indent=1))
    print('agendas', len(result))


def get(url):
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=180).read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def save(name, url):
    p = OUT / name
    if not p.exists():
        p.write_bytes(get(url))
        time.sleep(.3)
    manifest.append(dict(file=name, url=url, sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    return p


def soql(**k):
    return DATA + '?' + urllib.parse.urlencode({'$' + a: b for a, b in k.items()})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    save('view.json', VIEW)
    save('totals.json', soql(select='fiscal_year,count(*) as n,sum(amount) as total,max(date) as last_date', where='fiscal_year between 2019 and 2027', group='fiscal_year', order='fiscal_year'))
    for y in FY:
        # $1,000 ranges from $0 to $400,000 for each fiscal year
        save(f'bins-{y}.json', soql(select='floor(amount/1000)*1000 as b,count(*) as n', where=f'fiscal_year={y} and amount>0 and amount<400000', group='b', order='b', limit='1000'))
        # every record from $150,000 to $250,000
        save(f'band-{y}.json', soql(select='fiscal_year,agency_name,vendor_name,amount,category', where=f'fiscal_year={y} and amount>=150000 and amount<=250000', order='amount,agency_name,vendor_name', limit='10000'))
    for y in (2019, 2025):
        # agency-vendor pairs with more than one row in the year
        save(f'repeated-pairs-{y}.json', soql(select='agency_name,vendor_name,count(*) as n', where=f'fiscal_year={y}', group='agency_name,vendor_name', having='count(*)>1', limit='5000'))
    for y in (2025, 2026):
        save(f'placeholders-{y}.json', soql(select='fiscal_period,date,count(*) as n', where=f'fiscal_year={y}', group='fiscal_period,date', limit='1000'))
    agenda_scan()
    (OUT / 'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), records=manifest), indent=1))
    print('files', len(manifest))


if __name__ == '__main__':
    main()
