"""Replay only recorded Gaia ADQL. Save validated scientific CSV bytes, never error pages."""
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / 'data/evidence'
ARCHIVE = 'https://gea.esac.esa.int/tap-server/tap/sync'


CREDIT = 'ESA/Gaia/DPAC'
TERMS = 'https://gea.esac.esa.int/archive/documentation/GDR4/Miscellaneous/sec_credit_and_citation_instructions/'
ACKNOWLEDGEMENT = f'''<p>Data credit <a href="{TERMS}">{CREDIT}</a>. The <a href="https://www.cosmos.esa.int/gaia">European Space Agency’s Gaia mission</a> collected these data. The <a href="https://www.cosmos.esa.int/web/gaia/dpac/consortium">Data Processing and Analysis Consortium</a> processed them with national funding, especially from institutions in the Gaia Multilateral Agreement. See Gaia Collaboration, <a href="https://doi.org/10.1051/0004-6361/201629272">The Gaia mission</a> (2016) and <a href="https://www.cosmos.esa.int/web/gaia/dr4-papers">Gaia Data Release 4, content and properties</a> (2026).</p>'''


def read(name):
    return json.loads((EVID / name).read_text())


def queries():
    src = read('gaia-dr4/query.json')
    q = src['queries']
    ids = []
    for name, t in src['targets'].items():
        ids.append(min(t['cone'], key=lambda r:r[1])[0])
        yield name, q['cone'].replace('<ra>',str(t['ra'])).replace('<dec>',str(t['dec'])), src['cone_fields']
    key = ','.join(ids)
    yield 'photometry', q['photometry'].replace('<four target ids>',key), ['source_id',*src['photometry_fields'][1:]]
    for table in src['nss_and_exoplanet_rows']:
        yield 'four/'+table, f'SELECT source_id FROM gaiadr4.{table} WHERE source_id IN ({key})', ['source_id']
    seen = set()
    for r in read('gaia-koi-wobble/table_recheck_capture.json')['requests']:
        adql = r['query']
        if adql not in seen:
            seen.add(adql)
            yield 'five/'+adql.split('gaiadr4.')[1].split()[0], adql, ['source_id']
    transit = read('gaia-dr4-transits/inputs.json')['gaia']
    yield 'box', transit['query'], 'source_id gaia_candidate_id known_system origin solution_type ra dec phot_g_mean_mag'.split()
    yield 'periods', transit['transit_query'].split(';')[0], 'source_id transit_reference_time transit_period transit_depth transit_duration num_in_transit'.split()


def radius_controls():
    # Separate from a replay of the literal browser recipe.
    for name, query, fields in queries():
        if 'CIRCLE(' in query:
            yield 'decimal/'+name, query.replace('6/3600','0.001666666666666667'), fields
    yield 'division', ('SELECT source_id, 6/3600 AS quotient, 6.0/3600.0 AS decimal_radius '
                       'FROM gaiadr4.gaia_source WHERE source_id=2129425891801700608'), [
                           'source_id', 'quotient', 'decimal_radius']


def parse(raw, fields):
    rows = list(csv.reader(io.StringIO(raw.decode('utf-8')), strict=True))
    if not rows or rows[0] != fields or any(len(r)!=len(fields) or not r[0].isdigit() for r in rows[1:]):
        raise ValueError('unexpected archive response')
    return rows[1:]


def fetch(task):
    name, query, fields = task
    response = subprocess.run(['curl','-qsS','-G','--max-time','20','--max-filesize','100000',
                               '-d','REQUEST=doQuery&LANG=ADQL&FORMAT=csv','--data-urlencode','QUERY='+query,
                               '-w','%{http_code}', ARCHIVE], capture_output=True)
    data = response.stdout[:-3]
    item = dict(name=name, query=query, retrieved=datetime.now(timezone.utc).isoformat(),
                http=response.stdout[-3:].decode(errors='replace'), exit=response.returncode,
                bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if response.returncode or item['http'] != '200':
        return item
    try:
        item['rows'] = len(parse(data, fields))
    except (ValueError, csv.Error):
        return item
    item['csv'] = data.decode()
    return item


def verify():
    """Reconcile successful captures by exact ID and value. Other queries stay open."""
    ledger = read('gaia-dr4/response-check.json')
    if ledger.get('credit') != CREDIT or ledger.get('credit_terms') != TERMS:
        raise ValueError('missing Gaia attribution')
    tasks = {name:(q,fields) for name,q,fields in [*queries(),*radius_controls()]}
    if ledger['endpoint'] != ARCHIVE or set(tasks) != {r['name'] for r in ledger['responses']}:
        raise ValueError('incomplete replay ledger')
    rows = {}
    for r in ledger['responses']:
        q, fields = tasks[r['name']]
        if r['query'] != q:
            raise ValueError('ADQL changed')
        if 'csv' not in r:
            continue
        raw = r['csv'].encode()
        if (r['exit'] or r['http']!='200' or hashlib.sha256(raw).hexdigest()!=r['sha256']
                or len(raw)!=r['bytes']):
            raise ValueError('bad receipt')
        result = parse(raw,fields)
        if len(result)!=r['rows'] or r['name'] in rows:
            raise ValueError('ambiguous receipt')
        rows[r['name']] = result
    src = read('gaia-dr4/query.json')
    transit = read('gaia-dr4-transits/inputs.json')['gaia']
    def numbers(data):
        return sorted((r[0], *map(float,r[1:])) for r in data)
    checks = {}
    for name,expected in [('photometry',src['photometry']), ('periods',transit['transits'])]:
        if numbers(rows[name])!=numbers(expected):
            raise ValueError('different measurements '+name)
        checks[name] = len(expected)
    checks['four_stars_empty_tables'] = sorted(k.split('/')[1] for k,v in rows.items()
                                               if k.startswith('four/') and not v)
    checks['five_star_rows'] = {k.split('/')[1]:v for k,v in rows.items() if k.startswith('five/')}
    checks['unavailable'] = sorted(set(tasks)-set(rows))
    checks['cone_id_conflicts'] = [k for k,t in src['targets'].items()
                                  if k in rows and sorted(r[0] for r in rows[k]) !=
                                  sorted(r[0] for r in t['cone'])]
    return checks


if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as workers:
        tasks = list(queries())
        results = list(workers.map(fetch, tasks))
        for _ in range(2):
            done = {r['name'] for r in results if 'csv' in r}
            results.extend(workers.map(fetch, [task for task in tasks if task[0] not in done]))
        results.extend(workers.map(fetch,radius_controls()))
    for task in radius_controls():
        if task[0] in {'division','decimal/K02770.01'} and not any(
                r['name']==task[0] and 'csv' in r for r in results):
            results.append(fetch(task))
    print(json.dumps(dict(endpoint=ARCHIVE, credit=CREDIT, credit_terms=TERMS, responses=results),indent=2))
