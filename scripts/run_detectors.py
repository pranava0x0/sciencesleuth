"""Run the DC spending detectors and write dated results.

  python3 scripts/run_detectors.py                 # analyze the frozen inputs
  python3 scripts/run_detectors.py --fetch         # refresh the inputs from the city's layers first
  python3 scripts/run_detectors.py --only card_splits weekend_holiday
  python3 scripts/run_detectors.py --list          # print each detector, its question and its thresholds

Results go to docs/data/detectors/<run date>/<detector>.json with an index.json beside them, and
docs/data/detectors/latest.json points at the newest run. Standard library only.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import ALL  # noqa: E402
from detectors.common import EVIDENCE, OUT, ROOT, fetch, save  # noqa: E402


def inputs(mod):
    """Frozen files for a detector: its own folder, plus any files it borrows from other detectors."""
    data = {f.stem: json.loads(f.read_text()) for f in sorted((EVIDENCE / mod.NAME).glob('*.json'))}
    for key, (other, qname) in getattr(mod, 'INPUTS', {}).items():
        data[key] = json.loads((EVIDENCE / other / f'{qname}.json').read_text())
    for key, rel in getattr(mod, 'STATIC', {}).items():
        data[key] = json.loads((ROOT / rel).read_text())
    return data


def run(mod, do_fetch=False, run_date=None):
    p = mod.PARAMS
    if do_fetch:
        for qname, q in mod.queries(p).items():
            save(mod.NAME, qname, q, fetch(q), 'Fetched by scripts/run_detectors.py --fetch.')
    data = inputs(mod)
    result = mod.analyze(data, p)
    used = {k: {'retrieved': v.get('retrieved'), 'capture': v.get('capture'), 'query': v.get('query')}
            for k, v in data.items() if isinstance(v, dict)}
    return {'name': mod.NAME, 'category': mod.CATEGORY, 'question': mod.QUESTION, 'run_date': run_date or date.today().isoformat(),
            'params': p, 'inputs': used, 'queries': {k: q.url() for k, q in mod.queries(p).items()}, 'result': result}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fetch', action='store_true', help='refresh inputs from the live layers before analyzing')
    ap.add_argument('--only', nargs='*', help='detector names to run')
    ap.add_argument('--date', help='run date for the output folder (default today)')
    ap.add_argument('--list', action='store_true', help='list detectors and thresholds, then stop')
    a = ap.parse_args(argv)
    mods = [m for m in ALL if not a.only or m.NAME in a.only]
    if a.list:
        for m in mods:
            print(f'{m.NAME}: {m.QUESTION}\n  {json.dumps(m.PARAMS)}')
        return 0
    run_date = a.date or date.today().isoformat()
    folder = OUT / run_date
    folder.mkdir(parents=True, exist_ok=True)
    index = []
    for m in mods:
        out = run(m, a.fetch, run_date)
        (folder / f'{m.NAME}.json').write_text(json.dumps(out, indent=1) + '\n')
        flags = out['result'].get('flags', [])
        index.append({'name': m.NAME, 'category': m.CATEGORY, 'question': m.QUESTION, 'summary': out['result']['summary'], 'flags': len(flags)})
        print(f"{m.NAME}: {out['result']['summary']}")
    old = folder / 'index.json'
    if old.exists() and a.only:   # keep detectors that this partial run skipped
        kept = [d for d in json.loads(old.read_text())['detectors'] if d['name'] not in {i['name'] for i in index}]
        index = sorted(kept + index, key=lambda d: [m.NAME for m in ALL].index(d['name']))
    (folder / 'index.json').write_text(json.dumps({'run_date': run_date, 'detectors': index}, indent=1) + '\n')
    (OUT / 'latest.json').write_text(json.dumps({'run_date': run_date, 'folder': f'detectors/{run_date}/'}, indent=1) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
