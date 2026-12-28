"""Fetch federal contract transactions around the simplified acquisition threshold, and the rule that changed it.

Saves dated raw responses under data/raw/new/federal-sat/ (or $SLEUTH_SAT_RAW), which is not committed:

- the Federal Register rule (90 FR 41872) as XML and its metadata;
- one USAspending transaction download per calendar month, October 2023 to August 2026,
  for contract award types A-D (BPA calls, purchase orders, delivery orders, definitive
  contracts) on awards whose current total obligation is $50,000 to $20,000,000;
- two months (March 2024 and March 2026) with no amount filter, in half-month parts,
  to measure how many base awards the amount filter drops.

Every request URL, body, HTTP status and time is appended to requests.jsonl. The API needs
no key. One download job runs at a time (two if a second copy runs with SLEUTH_SAT_REVERSE=1,
which works from the end of the list); status is polled every 15 seconds; empty bodies,
5xx responses and failed jobs are retried with a growing pause. Existing zips are kept,
so a second run only fetches what is missing.

    python3 scripts/federal_sat_fetch.py
"""
import datetime
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_SAT_RAW', ROOT / 'data/raw/new/federal-sat'))
API = 'https://api.usaspending.gov/api/v2/download/transactions/'
UA = 'Mozilla/5.0 (compatible; public-records research script)'
FR_XML = 'https://www.federalregister.gov/documents/full_text/xml/2025/08/27/2025-16412.xml'
FR_JSON = 'https://www.federalregister.gov/api/v1/documents/2025-16412.json'
COLUMNS = ['contract_transaction_unique_key', 'contract_award_unique_key', 'award_id_piid', 'modification_number', 'transaction_number',
           'federal_action_obligation', 'base_and_exercised_options_value', 'base_and_all_options_value', 'action_date',
           'awarding_agency_name', 'awarding_sub_agency_name', 'award_type_code', 'action_type_code', 'solicitation_procedures_code',
           'extent_competed_code', 'type_of_set_aside_code', 'simplified_procedures_for_certain_commercial_items_code',
           'commercial_item_acquisition_procedures_code']
AWARD_TOTAL = [{'lower_bound': 50000, 'upper_bound': 20000000}]
FIRST_MONTH, LAST_MONTH = (2023, 10), (2026, 8)
CHECK_MONTHS = [(2024, 3), (2026, 3)]


def months():
    y, m = FIRST_MONTH
    while (y, m) <= LAST_MONTH:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def month_end(y, m):
    nxt = datetime.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - datetime.timedelta(days=1)).day


def jobs():
    for y, m in months():
        yield f'{y}-{m:02d}', f'{y}-{m:02d}-01', f'{y}-{m:02d}-{month_end(y, m)}', AWARD_TOTAL
    for y, m in CHECK_MONTHS:
        yield f'check-{y}-{m:02d}-a', f'{y}-{m:02d}-01', f'{y}-{m:02d}-15', None
        yield f'check-{y}-{m:02d}-b', f'{y}-{m:02d}-16', f'{y}-{m:02d}-{month_end(y, m)}', None


def log(entry):
    entry['utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    with open(RAW / 'requests.jsonl', 'a') as f:
        f.write(json.dumps(entry) + '\n')


def http(url, body=None, tries=6):
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(tries):
        status, payload = None, b''
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=300) as r:
                status, payload = r.status, r.read()
        except urllib.error.HTTPError as err:
            status, payload = err.code, err.read()
        except Exception as err:  # network error
            status, payload = f'error: {err}', b''
        log(dict(url=url, method='POST' if body is not None else 'GET', body=body, status=status, bytes=len(payload)))
        if status == 200 and payload:
            return payload
        if isinstance(status, int) and 400 <= status < 500 and status not in (403, 429):
            raise RuntimeError(f'{url} returned {status}: {payload[:300]!r}')
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f'{url} failed after {tries} tries')


def fetch_rule():
    for name, url in (('fr-2025-16412.xml', FR_XML), ('fr-2025-16412.json', FR_JSON)):
        p = RAW / name
        if not p.exists():
            p.write_bytes(http(url))
            time.sleep(2)


def fetch_job(slug, start, end, amounts):
    out = RAW / f'{slug}.zip'
    if out.exists() and out.stat().st_size > 0:
        return out
    try:   # a second worker (SLEUTH_SAT_REVERSE=1) may hold this job
        os.close(os.open(RAW / f'{slug}.lock', os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return None
    lock = RAW / f'{slug}.lock'
    try:   # release the lock on failure too, so a later run retries this job
        filters = {'award_type_codes': ['A', 'B', 'C', 'D'], 'time_period': [{'start_date': start, 'end_date': end, 'date_type': 'action_date'}]}
        if amounts:
            filters['award_amounts'] = amounts
        body = {'filters': filters, 'columns': COLUMNS, 'file_format': 'csv', 'limit': 500000}
        for attempt in range(3):
            resp = json.loads(http(API, body))
            (RAW / f'{slug}.request.json').write_text(json.dumps(dict(request=body, response=resp), indent=1))
            while True:
                time.sleep(15)
                st = json.loads(http(resp['status_url']))
                if st.get('status') == 'finished':
                    break
                if st.get('status') == 'failed':
                    break
            (RAW / f'{slug}.status.json').write_text(json.dumps(st, indent=1))
            if st.get('status') != 'finished':
                time.sleep(60 * (attempt + 1))
                continue
            if st.get('total_rows') and st['total_rows'] >= 500000:
                raise RuntimeError(f'{slug}: {st["total_rows"]} rows reached the download limit; split the period')
            tmp = out.with_suffix('.part')
            tmp.write_bytes(http(resp['file_url']))
            tmp.rename(out)
            return out
        raise RuntimeError(f'{slug}: download job failed three times')
    finally:
        lock.unlink(missing_ok=True)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_rule()
    todo = list(jobs())
    if os.environ.get('SLEUTH_SAT_REVERSE'):
        todo.reverse()
    for slug, start, end, amounts in todo:
        if fetch_job(slug, start, end, amounts):
            print(slug, flush=True)
            time.sleep(5)
    files = []
    for slug, start, end, amounts in jobs():
        p = RAW / f'{slug}.zip'
        if not p.exists():
            print('missing', slug, '(held by the other worker; run again when it finishes)')
            return
        st = json.loads((RAW / f'{slug}.status.json').read_text())
        files.append(dict(file=p.name, start=start, end=end, award_total_filter=amounts, rows=st.get('total_rows'), bytes=p.stat().st_size, sha256=sha256(p)))
    rule = [dict(file=n, bytes=(RAW / n).stat().st_size, sha256=sha256(RAW / n)) for n in ('fr-2025-16412.xml', 'fr-2025-16412.json')]
    (RAW / 'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                                                       api=API, columns=COLUMNS, files=files, rule=rule), indent=1))


if __name__ == '__main__':
    main()
