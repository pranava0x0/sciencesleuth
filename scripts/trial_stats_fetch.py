"""Download posted results from ClinicalTrials.gov and keep only the fields the checks need.

    python3 scripts/trial_stats_fetch.py            # start, or resume where the last run stopped
    python3 scripts/trial_stats_fetch.py --refresh  # start again from the first page
    python3 scripts/trial_stats_fetch.py --limit 3  # stop after three pages (for a trial run)

Source: ClinicalTrials.gov API version 2, https://clinicaltrials.gov/api/v2/studies, every
interventional study that has posted results. The registry holds summary data only; no
participant-level records are downloaded.

Output goes to data/raw/new/trial-stats/ (or $SLEUTH_RAW/trial-stats/) and is not committed:
  analyses.jsonl.gz  one line per posted statistical analysis that has a p-value or an interval
  baseline.jsonl.gz  one line per study: age and sex by arm
  studies.jsonl.gz   one line per study: design and sponsor fields
  manifest.json      query, retrieval time, page and study counts, API data timestamp
Python standard library only.
"""
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get('SLEUTH_RAW', ROOT / 'data/raw/new')) / 'trial-stats'
API = 'https://clinicaltrials.gov/api/v2'
QUERY = {
    'aggFilters': 'results:with,studyType:int',
    'pageSize': '100',
    'fields': ','.join([
        'protocolSection.identificationModule',
        'protocolSection.statusModule',
        'protocolSection.sponsorCollaboratorsModule.leadSponsor',
        'protocolSection.designModule',
        'resultsSection.baselineCharacteristicsModule',
        'resultsSection.outcomeMeasuresModule',
    ]),
}
UA = {'User-Agent': 'trial-stats-check/1.0 (python-urllib)', 'Accept': 'application/json'}


def get(url, tries=6):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return json.load(r)
        except Exception as e:  # network errors and rate limits: wait and retry
            if attempt == tries - 1:
                raise
            wait = 5 * 2 ** attempt
            print(f'  retry in {wait}s: {e}', file=sys.stderr)
            time.sleep(wait)


def date_of(struct):
    return (struct or {}).get('date')


def study_row(s):
    p = s.get('protocolSection', {})
    st, d = p.get('statusModule', {}), p.get('designModule', {})
    di = d.get('designInfo', {})
    lead = p.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {})
    return {
        'nct': p.get('identificationModule', {}).get('nctId'),
        'title': ' / '.join(t for t in (p.get('identificationModule', {}).get('briefTitle'), p.get('identificationModule', {}).get('officialTitle')) if t)[:400],
        'sponsor_class': lead.get('class'),
        'phases': d.get('phases'),
        'allocation': di.get('allocation'),
        'model': di.get('interventionModel'),
        'masking': (di.get('maskingInfo') or {}).get('masking'),
        'enrollment': (d.get('enrollmentInfo') or {}).get('count'),
        'start': date_of(st.get('startDateStruct')),
        'primary_completion': date_of(st.get('primaryCompletionDateStruct')),
        'results_first_posted': date_of(st.get('resultsFirstPostDateStruct')),
        'last_update_posted': date_of(st.get('lastUpdatePostDateStruct')),
    }


def participant_counts(*sources):
    """Group sizes from the first denominator counted in participants; other units (lesions, eyes, clinics) are not sizes."""
    for src in sources:
        for den in src or []:
            if 'participant' in (den.get('units') or '').lower():
                return {c.get('groupId'): c.get('value') for c in den.get('counts') or []}
    return {}


def measurements(om, group_ids):
    """Group values for an outcome, only when it has one class and one category."""
    classes = om.get('classes') or []
    if len(classes) != 1:
        return None
    cats = classes[0].get('categories') or []
    if len(cats) != 1:
        return None
    denoms = participant_counts(classes[0].get('denoms'), om.get('denoms'))
    out = []
    for m in cats[0].get('measurements') or []:
        if group_ids and m.get('groupId') not in group_ids:
            continue
        out.append({'g': m.get('groupId'), 'v': m.get('value'), 'sd': m.get('spread'),
                    'lo': m.get('lowerLimit'), 'hi': m.get('upperLimit'), 'n': denoms.get(m.get('groupId'))})
    return out


A_KEYS = ['groupIds', 'nonInferiorityType', 'pValue', 'statisticalMethod', 'paramType', 'paramValue',
          'ciPctValue', 'ciNumSides', 'ciLowerLimit', 'ciUpperLimit', 'dispersionType', 'dispersionValue',
          'testedNonInferiority']
A_TEXT = ['pValueComment', 'statisticalComment', 'estimateComment', 'nonInferiorityComment', 'otherAnalysisDescription']


def analysis_rows(s, nct):
    oms = s.get('resultsSection', {}).get('outcomeMeasuresModule', {}).get('outcomeMeasures') or []
    for oi, om in enumerate(oms):
        for ai, a in enumerate(om.get('analyses') or []):
            if a.get('pValue') is None and a.get('ciLowerLimit') is None and a.get('ciUpperLimit') is None:
                continue
            row = {'nct': nct, 'oi': oi, 'ai': ai, 'otype': om.get('type'), 'otitle': (om.get('title') or '')[:160],
                   'oparam': om.get('paramType'), 'odisp': om.get('dispersionType'), 'unit': (om.get('unitOfMeasure') or '')[:60],
                   'n_analyses': len(om.get('analyses') or [])}
            for k in A_KEYS:
                if a.get(k) is not None:
                    row[k] = a[k]
            for k in A_TEXT:
                if a.get(k):
                    row[k] = a[k][:400]
            ms = measurements(om, a.get('groupIds') or [])
            if ms:
                row['meas'] = ms
            yield row


def baseline_row(s, nct):
    b = s.get('resultsSection', {}).get('baselineCharacteristicsModule', {})
    if not b:
        return None
    groups = {g.get('id'): (g.get('title') or '')[:80] for g in b.get('groups') or []}
    denoms = participant_counts(b.get('denoms'))
    age, sex = None, None
    for m in b.get('measures') or []:
        title = (m.get('title') or '').lower()
        classes = m.get('classes') or []
        if age is None and title.startswith('age') and m.get('paramType') in ('MEAN', 'MEDIAN') and len(classes) == 1:
            cats = classes[0].get('categories') or []
            if len(cats) == 1:
                age = {'param': m.get('paramType'), 'disp': m.get('dispersionType'), 'unit': m.get('unitOfMeasure'),
                       'title': m.get('title'),
                       'vals': [{'g': x.get('groupId'), 'v': x.get('value'), 'sd': x.get('spread'),
                                 'lo': x.get('lowerLimit'), 'hi': x.get('upperLimit')}
                                for x in cats[0].get('measurements') or []]}
                cd = participant_counts(classes[0].get('denoms'))
                if cd:
                    age['n'] = cd
        if sex is None and title.startswith('sex') and m.get('paramType') == 'COUNT_OF_PARTICIPANTS' and len(classes) == 1:
            sex = {(c.get('title') or '').lower(): {x.get('groupId'): x.get('value') for x in c.get('measurements') or []}
                   for c in classes[0].get('categories') or []}
    return {'nct': nct, 'groups': groups, 'n': denoms, 'age': age, 'sex': sex}


def main():
    refresh = '--refresh' in sys.argv
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
    RAW.mkdir(parents=True, exist_ok=True)
    state_path = RAW / 'state.json'
    state = {'token': None, 'pages': 0, 'studies': 0, 'analyses': 0, 'done': False}
    if state_path.exists() and not refresh:
        state = json.loads(state_path.read_text())
    if state.get('done'):
        print('already complete; use --refresh to download again')
        return
    mode = 'at' if state['pages'] else 'wt'
    if not state['pages'] and state_path.exists():
        state_path.unlink()   # a fresh or refreshed run must not leave the previous run's checkpoint beside emptied files
    # A run killed between checkpoints leaves rows, or half a gzip member, past the last
    # checkpoint. Cut each file back to the size recorded with that checkpoint.
    for n, size in (state.get('offsets') or {}).items():
        f = RAW / f'{n}.jsonl.gz'
        if state['pages'] and f.exists() and f.stat().st_size > size:
            with open(f, 'r+b') as h:
                h.truncate(size)
    version = get(f'{API}/version')
    files = {n: gzip.open(RAW / f'{n}.jsonl.gz', mode, encoding='utf-8') for n in ('analyses', 'baseline', 'studies')}
    started = datetime.now(timezone.utc).isoformat(timespec='seconds')
    try:
        while True:
            q = dict(QUERY)
            if state['token']:
                q['pageToken'] = state['token']
            elif state['pages'] == 0:
                q['countTotal'] = 'true'
            page = get(f'{API}/studies?{urllib.parse.urlencode(q)}')
            if 'totalCount' in page:
                state['total'] = page['totalCount']
            for s in page.get('studies') or []:
                if 'resultsSection' not in s:
                    continue
                row = study_row(s)
                nct = row['nct']
                files['studies'].write(json.dumps(row, separators=(',', ':')) + '\n')
                b = baseline_row(s, nct)
                if b:
                    files['baseline'].write(json.dumps(b, separators=(',', ':')) + '\n')
                for a in analysis_rows(s, nct):
                    files['analyses'].write(json.dumps(a, separators=(',', ':')) + '\n')
                    state['analyses'] += 1
                state['studies'] += 1
            state['pages'] += 1
            state['token'] = page.get('nextPageToken')
            if state['pages'] % 10 == 0 or not state['token']:
                for f in files.values():
                    f.flush()
                print(f"page {state['pages']}: {state['studies']} of {state.get('total', '?')} studies, {state['analyses']} analyses", flush=True)
            if not state['token']:
                state['done'] = True
            # Each gzip append is a complete member, so a resumed run continues the same files.
            if state['pages'] % 10 == 0 or state['done'] or (limit and state['pages'] >= limit):
                for n, f in files.items():
                    f.close()
                    files[n] = gzip.open(RAW / f'{n}.jsonl.gz', 'at', encoding='utf-8')
                state['offsets'] = {n: (RAW / f'{n}.jsonl.gz').stat().st_size for n in files}
                tmp = state_path.with_suffix('.tmp')
                tmp.write_text(json.dumps(state))
                tmp.replace(state_path)
            if state['done'] or (limit and state['pages'] >= limit):
                break
            time.sleep(0.3)
    finally:
        for f in files.values():
            f.close()
    manifest = {'source': f'{API}/studies', 'query': QUERY, 'api_version': version,
                'run_started_utc': started, 'run_finished_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'complete': state['done'], 'pages': state['pages'], 'studies_with_results': state['studies'],
                'total_reported_by_api': state.get('total'), 'analysis_rows': state['analyses']}
    (RAW / 'manifest.json').write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))


if __name__ == '__main__':
    main()
