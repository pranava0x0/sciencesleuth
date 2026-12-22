"""Download the original records behind the spending pages, so their numbers can be recomputed from scratch.

    python3 scripts/validation/spending_fetch.py OUTDIR [part ...]

Parts: pass cards contracts payments md va wa ppp epa federal lims. Default is all. Existing files are kept,
so an interrupted run can be repeated. Nothing is read from this repository's saved outputs except order
numbers printed on the pages. OUTDIR must be outside the repository: the raw files contain names and are
never committed. Requester, buyer and cardholder fields are not requested. Standard library only.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HEAD = {'User-Agent': 'Mozilla/5.0', 'Accept': '*/*'}
GIS = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/'
OCP = 'https://contracts.ocp.dc.gov/api/'


def http(url, body=None, tries=6, timeout=300):
    data = json.dumps(body).encode() if body is not None else None
    head = dict(HEAD, **({'Content-Type': 'application/json'} if data else {}))
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=head), timeout=timeout).read()
        except Exception as e:
            if i == tries - 1:
                raise
            print('  retry', type(e).__name__, url[:90], flush=True)
            time.sleep(5 * 2 ** i)


def save(path, url, body=None):
    if path.exists() and path.stat().st_size:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.part')
    tmp.write_bytes(http(url, body))
    tmp.rename(path)
    print(path.name, path.stat().st_size, flush=True)
    return path


def layer(out, name, path, oid, fields):
    """Every row of a map-server layer, paged by object id (no filter on dates, amounts or names)."""
    done = out / f'{name}.jsonl'
    if done.exists():
        return
    base = GIS + path + '/query?'
    total = json.loads(http(base + urllib.parse.urlencode(dict(where='1=1', returnCountOnly='true', f='json'))))['count']
    part, last, n = out / f'{name}.part', -1, 0
    if part.exists():
        lines = [x for x in part.read_text().splitlines() if x.endswith('}')]
        part.write_text(''.join(x + '\n' for x in lines))
        if lines:
            last, n = json.loads(lines[-1])[oid], len(lines)
    with part.open('a') as f:
        while True:
            q = dict(where=f'{oid} > {last}', outFields=','.join(fields), orderByFields=oid, returnGeometry='false', f='json')
            d = json.loads(http(base + urllib.parse.urlencode(q)))
            if 'error' in d:
                raise RuntimeError(d['error'])
            rows = [x['attributes'] for x in d['features']]
            if not rows:
                break
            end = rows[-1][oid]
            if d.get('exceededTransferLimit') and rows[0][oid] < end:
                # An id can repeat across rows, so one cut by the page end is left for the next page.
                rows = [r for r in rows if r[oid] < end]
            f.writelines(json.dumps(r) + '\n' for r in rows)
            last, n = rows[-1][oid], n + len(rows)
            if n % 50000 < 1000:
                print(name, n, 'of', total, flush=True)
    (out / f'{name}.count').write_text(json.dumps(dict(server_count=total, rows_read=n)))
    part.rename(done)
    print(name, 'done', n, 'server count', total, flush=True)


PAY_POS = ('PO668159 PO668160 PO668161 PO668162 PO668163 PO668164 PO668165 PO668166 PO668167 PO668168 PO688517 PO688518 PO684680 '
           'PO665063 PO726151 PO632067 PO650904 PO742898 PO742901 PO743068 PO743070 PO743072 PO712808 PO712860 PO725378 PO725379 '
           'PO691693 PO692880 PO693162 PO687937 PO685599 PO692195 PO676032 PO690528 PO702480 PO705182 PO713764 PO721366 PO712365 '
           'PO695469 PO695489 PO695492 PO695373 PO695512 PO695514 PO694632').split()
PAY_SUPPLIERS = {'samu': 'SAMU Foundation (dba SAMU First Response', 'vision': 'VISION SECURITY SOLUTIONS, LLC', 'mvs': 'MVS INC'}


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    parts = sys.argv[2:] or 'contracts payments md wa pass cards va ppp epa federal'.split()
    for part in parts:
        print('==', part, flush=True)
        try:
            if part == 'pass':
                layer(out, 'pass', 'Government_Operations/MapServer/16', 'OBJECT_ID',
                      'OBJECT_ID PONUMBER AGENCYCODE STATUS REQUISTIONNUMBER COMMODITYNAME CONTRACTNUMBER SUPPLIER ORDEREDDATE CREATEDATE POTOTAL FISCALYEAR POTITLE AGENCY_ACRONYM AGENCY_NAME'.split())
            elif part == 'cards':
                layer(out, 'cards', 'Public_Service_WebMercator/MapServer/50', 'OBJECTID', ['*'])
            elif part == 'contracts':
                save(out / 'contracts.json', OCP + 'contracts/search', dict(FilterBy=[], OrderBy=[]))
            elif part == 'payments':
                for po in PAY_POS:
                    save(out / 'pay' / f'{po}.json', OCP + 'payments/search', dict(FilterBy=[dict(name='PONumber', value=po)], OrderBy=[]))
                    time.sleep(0.2)
                for k, s in PAY_SUPPLIERS.items():
                    save(out / 'pay' / f'supplier-{k}.json', OCP + 'payments/search', dict(FilterBy=[dict(name='Supplier', value=s)], OrderBy=[]))
            elif part == 'md':
                save(out / 'md.csv', 'https://opendata.maryland.gov/api/views/7syw-q4cy/rows.csv?accessType=DOWNLOAD')
            elif part == 'wa':
                for y, i in {2022: 'pwse-3zea', 2023: 'mz6y-pfem', 2024: 's8d5-pj78', 2025: '6fx9-ncas'}.items():
                    save(out / f'wa{y}.csv', f'https://data.wa.gov/api/views/{i}/rows.csv?accessType=DOWNLOAD')
            elif part == 'va':
                d = 'https://data.virginia.gov/dataset/'
                for y, p in {2022: '43416865-c358-4a19-8306-071a638cc5a2/resource/aeff9951-9359-41a2-a787-7ff53b79691c/download/rows.csv',
                             2023: '31a27bb8-5074-4cda-aeee-1db301194891/resource/3c7f1bde-35b0-4fbf-b89c-978a19124d53/download/eva_procurement_data_2023.csv',
                             2024: '570f4ddb-7dca-4e2f-a329-ffad0e295e7a/resource/25a59527-f14a-475d-b8da-af0155015887/download/eva_procurement_data_2024.csv',
                             2025: '8edfcb13-f18f-4bdf-be87-2484838348e2/resource/b8dc22a8-e96e-460f-9d5c-8dede67fddda/download/eva_procurement_data_2025.csv'}.items():
                    save(out / f'va{y}.csv', d + p)
            elif part == 'ppp':
                save(out / 'ppp.csv', 'https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001/public_150k_plus_240930.csv')
            elif part in ('epa', 'federal'):
                usaspending(out, part)
        except Exception as e:
            print('!! part failed', part, repr(e)[:300], flush=True)


COLS = ('contract_transaction_unique_key contract_award_unique_key modification_number award_type_code award_type federal_action_obligation '
        'action_date awarding_sub_agency_code awarding_office_code awarding_office_name product_or_service_code recipient_uei recipient_name '
        'extent_competed extent_competed_code solicitation_procedures_code base_and_all_options_value total_dollars_obligated').split()


def usaspending(out, part):
    """Prime contract transactions. EPA: whole fiscal years. Federal: four sample months, no amount filter."""
    api = 'https://api.usaspending.gov/api/v2/download/transactions/'
    if part == 'epa':
        jobs = {f'epa{y}': (f'{y-1}-10-01', f'{y}-09-30', [dict(type='awarding', tier='toptier', name='Environmental Protection Agency')]) for y in range(2022, 2026)}
    else:
        jobs = {f'fed{a[:7]}': (a, b, None) for a, b in (('2025-03-01', '2025-03-15'), ('2025-07-01', '2025-07-15'), ('2026-03-01', '2026-03-15'), ('2026-07-01', '2026-07-15'))}
    for name, (a, b, ag) in jobs.items():
        p = out / f'{name}.zip'
        if p.exists():
            continue
        filters = dict(award_type_codes=['A', 'B', 'C', 'D'], time_period=[dict(start_date=a, end_date=b)])
        if ag:
            filters['agencies'] = ag
        r = json.loads(http(api, dict(filters=filters, columns=COLS, limit=500000)))
        while True:
            time.sleep(15)
            s = json.loads(http(r['status_url']))
            if s['status'] == 'finished':
                break
            if s['status'] == 'failed':
                raise RuntimeError(s.get('message'))
        p.write_bytes(http(r['file_url']))
        print(name, p.stat().st_size, 'rows', s.get('total_rows'), flush=True)


if __name__ == '__main__':
    main()
