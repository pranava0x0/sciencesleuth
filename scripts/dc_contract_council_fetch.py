"""Search the Council's legislation system (LIMS) for the contract numbers the contract detectors flag.

  python3 scripts/dc_contract_council_fetch.py        # run after scripts/run_detectors.py

A record counts only when its title or summary contains the exact contract number: the search returns near
matches (a search for CW115321 returns CW110321). Document text is searched too. Saves
data/evidence/dc-contract-list/council.json, which the detectors read on the next run.
Standard library only."""
import copy
import json
import re
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data/evidence/dc-contract-list/council.json'
BASE = 'https://lims.dccouncil.gov/api/'
H = {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json'}


def call(path, payload=None):
    req = urllib.request.Request(BASE + path, None if payload is None else json.dumps(payload).encode(), H)
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def wanted():
    """{contract number: vendor name} for the rows the contract detectors list."""
    run = json.loads((ROOT / 'docs/data/detectors/latest.json').read_text())['run_date']
    folder = ROOT / 'docs/data/detectors' / run
    out = {}
    for r in json.loads((folder / 'contract_spend.json').read_text())['result']['rows']:
        out[r['contract']] = r['listed_vendor']
    for g in json.loads((folder / 'contract_series.json').read_text())['result']['groups'][:15]:
        for r in g['rows']:
            out[r['contract']] = g['vendor']
    return {c: v for c, v in sorted(out.items()) if re.fullmatch(r'CW\d+', c)}


def name_phrase(vendor):
    """The vendor name without its legal suffix, for a quoted search: 'POWERSCHOOL GROUP LLC' -> 'POWERSCHOOL GROUP'."""
    s = re.split(r'\b(?:d/?b/?a|dba)\b', vendor, flags=re.I)[0]
    s = re.sub(r'[,.]', ' ', s)
    s = re.sub(r'\b(inc|incorporated|llc|l l c|corp|corporation|ltd|llp|pllc)\b.*$', ' ', s, flags=re.I)
    return ' '.join(s.split())


def search(model, text, docs=False):
    p = copy.deepcopy(model)
    p['searchString'] = f'"{text}"'
    p['documentSearch'] = docs
    p['pagination']['pageSize'] = 100
    time.sleep(0.3)
    data = call('Search/SearchResult', p)
    result = data.get('searchResults') if isinstance(data, dict) and 'error' not in data else None
    if not isinstance(result, dict) or 'results' not in result or (
            result['results'] is not None and not isinstance(result['results'], list)):
        raise RuntimeError('LIMS returned no valid search results')
    return result['results'] or []


def record(x):
    return {'number': x.get('legislationNumber') or '', 'title': ' '.join((x.get('title') or '').split()),
            'introduced': (x.get('introductionDate') or '')[:10], 'category': x.get('legislationCategory') or ''}


def main():
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    by, by_vendor = dict(saved.get('by_contract', {})), dict(saved.get('by_vendor', {}))
    model = call('search/GetSearch/')
    model.pop('masterData', None)
    # Recheck saved targets as well as new ones: the retrieval date must not
    # imply that an old negative search has just been repeated when it has not.
    want = {c: saved.get('vendor_of', {}).get(c, '') for c in by}
    want.update(wanted())
    for c in want:
        hits = {}
        for docs in (False, True):
            for x in search(model, c, docs):
                if re.search(rf'\b{c}\b', (x.get('title') or '') + ' ' + (x.get('additionalInformation') or ''), re.I):
                    hits[x.get('legislationNumber')] = record(x)
        by[c] = sorted(hits.values(), key=lambda h: h['introduced'])
        print(c, len(by[c]))
    # Older filings name the vendor and not the number ("Proposed contract with PowerSchool Group, LLC").
    phrases = set(by_vendor)
    phrases.update(name_phrase(v).upper() for c, v in want.items()
                   if not by[c] and len(name_phrase(v)) >= 5)
    for phrase in sorted(phrases):
        hits = [record(x) for x in search(model, phrase) if phrase.upper() in ' '.join((x.get('title') or '').upper().replace(',', ' ').replace('.', ' ').split())]
        by_vendor[phrase.upper()] = sorted(hits, key=lambda h: h['introduced'])
        print(phrase, len(hits))
    OUT.write_text(json.dumps({'source': 'https://lims.dccouncil.gov', 'api': BASE + 'Search/SearchResult', 'retrieved': date.today().isoformat(),
                               'rule': 'Quoted contract number searched in titles and in document text; a record counts only when its title or summary contains the exact number. '
                                       'Where no record names the number, the vendor name without its legal suffix is searched in titles.',
                               'vendor_of': {c: name_phrase(v).upper() for c, v in want.items()}, 'by_contract': by, 'by_vendor': by_vendor}, indent=1) + '\n')
    print(len(by), 'contract numbers searched;', sum(1 for v in by.values() if v), 'with a record;', sum(1 for v in by_vendor.values() if v), 'of', len(by_vendor), 'vendor names with a record')


if __name__ == '__main__':
    main()
