"""Dollar thresholds by jurisdiction, read from data/rules/thresholds.json. Thresholds differ between
governments and change over time, so a detector asks for (jurisdiction, key, date) and never carries
one government's line to another."""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / 'data/rules/thresholds.json'


def load(path=FILE):
    return json.loads(Path(path).read_text())['jurisdictions']


def entries(jurisdiction, key, rules=None):
    j = (rules or load()).get(jurisdiction)
    if j is None:
        raise KeyError(f'No thresholds recorded for {jurisdiction}. Add its rules with citations before running a check there.')
    found = [t for t in j['thresholds'] if t['key'] == key]
    if not found:
        raise KeyError(f'{jurisdiction} has no threshold named {key}.')
    return found


def threshold(jurisdiction, key, on=None, rules=None, verified_only=True):
    """The entry in force on an ISO date (latest when no date is given)."""
    found = entries(jurisdiction, key, rules)
    if on:
        found = [t for t in found if (t['from'] or '0000') <= on <= (t['to'] or '9999')]
        if not found:
            raise KeyError(f'{jurisdiction} {key}: no entry covers {on}.')
    t = max(found, key=lambda t: t['from'] or '0000')
    if verified_only and not t['verified']:
        raise ValueError(f'{jurisdiction} {key} is recorded but its source was not opened; it cannot drive a check.')
    return t


def amount(jurisdiction, key, on=None, rules=None):
    return threshold(jurisdiction, key, on, rules)['amount']


def band_under(line, share=0.1):
    """The range just under a line: the last tenth by default ($900,000 to $1 million; $90,000 to $100,000)."""
    return [round(line * (1 - share)), line]
