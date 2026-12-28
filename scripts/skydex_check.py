"""Check an idea, object or sky position against SkyDex, the public ledger of amateur astronomy findings.

SkyDex (github.com/macrogrants/skydex, skydex.org) takes hundreds of entries a day, many made with AI
agents from public archives. Search it before starting an astronomy analysis and again before reporting.

Usage (standard library only):
  python3 scripts/skydex_check.py sync                      # download the ledger text into data/raw/skydex/
  python3 scripts/skydex_check.py search "LASCO nova" "behind the Sun"   # ranked text search
  python3 scripts/skydex_check.py search --all coronagraph nova          # every term must appear
  python3 scripts/skydex_check.py object "V6345 Sgr" "Nova WISE"         # exact names, any spelling of spaces
  python3 scripts/skydex_check.py cone 274.6417 -28.8221 --radius 60     # entries within 60 arcsec
  python3 scripts/skydex_check.py stats                     # size, growth, authors, kinds
Add --since 2026-12-20 to limit by date, --limit N for more rows, --json for machine output.
Exit code: 0 = no match, 3 = at least one match, so a script can stop when prior work exists.
"""
import argparse
import collections
import datetime
import gzip
import io
import json
import math
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'data' / 'raw' / 'skydex'
INDEX = CACHE / 'index.json.gz'
TARBALL = 'https://codeload.github.com/macrogrants/skydex/tar.gz/refs/heads/main'
SITE = 'https://skydex.org/'


def front_matter(text):
    """Return (fields, body). Only top-level scalars and simple lists are read; that is all the search needs."""
    if not text.startswith('---'):
        return {}, text
    end = text.find('\n---', 3)
    if end < 0:
        return {}, text
    head, body = text[3:end], text[end + 4:]
    fields, key = {}, None
    for line in head.splitlines():
        top = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
        if top:
            key, value = top.group(1), top.group(2).strip().strip('"\'')
            fields[key] = value if value else []
            continue
        item = re.match(r'^\s+-\s+(.*)$', line)
        if item and key and isinstance(fields.get(key), list):
            fields[key].append(item.group(1).strip().strip('"\''))
            continue
        sub = re.match(r'^\s+([A-Za-z_]+):\s*(.*)$', line)
        if sub and key:
            fields[f'{key}.{sub.group(1)}'] = sub.group(2).strip().strip('"\'')
    return fields, body


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def record(path, text):
    fields, body = front_matter(text)
    parts = path.split('/')
    follow = 'followups' in parts
    entry_id = fields.get('id') or Path(path).stem
    parent = parts[parts.index('followups') + 1] if follow and len(parts) > parts.index('followups') + 2 else ''
    def flat(name):
        value = fields.get(name, '')
        return ' '.join(value) if isinstance(value, list) else value
    return {
        'id': entry_id,
        'path': path,
        'followup_of': parent,
        'url': SITE + (f'{parent}#followup-{Path(path).stem}' if parent else entry_id),
        'name': flat('name'),
        'claim': flat('claim') or flat('short_description'),
        'short': flat('short_description'),
        'kind': flat('kind'),
        'status': flat('status'),
        'who': flat('discoverer') or flat('author'),
        'date': (flat('discovered_date') or flat('date') or '')[:10],
        'identifiers': fields.get('identifiers') if isinstance(fields.get('identifiers'), list) else [],
        'topics': fields.get('uat') if isinstance(fields.get('uat'), list) else [],
        'ra': number(fields.get('coords.ra_deg')),
        'dec': number(fields.get('coords.dec_deg')),
        'reported_to': flat('reported_to'),
        'known': fields.get('known_check.result', ''),
        'text': re.sub(r'\s+', ' ', text),
    }


def sync(_args):
    """Stream the repository archive and keep only the entry text (about 5,000 files out of 450 MB)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = []
    with urllib.request.urlopen(TARBALL, timeout=120) as response:
        with tarfile.open(fileobj=response, mode='r|gz') as archive:
            for member in archive:
                name = member.name.split('/', 1)[-1]
                if not (member.isfile() and name.startswith('findings/') and name.endswith('.md')):
                    continue
                if '/code/' in name or name.endswith('/README.md') or Path(name).name.startswith('_'):
                    continue
                text = archive.extractfile(member).read().decode('utf-8', 'replace')
                rows.append(record(name, text))
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    with gzip.open(INDEX, 'wt', encoding='utf-8') as handle:
        json.dump({'synced': stamp, 'source': TARBALL, 'entries': rows}, handle)
    main_count = sum(1 for row in rows if not row['followup_of'])
    print(f'{len(rows)} texts saved ({main_count} entries, {len(rows) - main_count} follow-ups), synced {stamp}')
    return 0


def load():
    if not INDEX.exists():
        sys.exit('No local copy yet. Run: python3 scripts/skydex_check.py sync')
    with gzip.open(INDEX, 'rt', encoding='utf-8') as handle:
        data = json.load(handle)
    age = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.strptime(
        data['synced'], '%Y-%m-%dT%H:%MZ').replace(tzinfo=datetime.timezone.utc)
    if age > datetime.timedelta(hours=12):
        print(f'WARNING: local copy is {age.days * 24 + age.seconds // 3600} hours old; run sync first.', file=sys.stderr)
    return data


def finder(phrase):
    """Match a word or phrase on word boundaries, so STEREO does not match 'stereoscopic'."""
    return re.compile(r'(?<![a-z0-9])' + re.escape(phrase.lower()) + r'(?![a-z0-9])')


def name_finder(name):
    """Match an object name whatever its spacing or hyphens, but only as a whole identifier:
    'NGC 12' matches 'NGC12' and 'NGC-12', not 'NGC 1234'. A plus or minus between two numbers
    is a coordinate sign and must match: 'J1234+5678' never matches 'J1234-5678'."""
    parts = re.findall(r'[a-z]+|[0-9]+|[+\-\u2212]', name.lower().strip())
    pattern, previous, sign = '', '', ''
    for part in parts:
        if part in '+-\u2212':
            sign = '+' if part == '+' else '-'
            continue
        if pattern:
            if sign and previous.isdigit() and part.isdigit():
                pattern += r'\+' if sign == '+' else r'[\-\u2212]'
            elif previous.isdigit() and part.isdigit():
                pattern += r'[\s_.]*'
            else:
                pattern += r'[\s\-_.]*'
        pattern += re.escape(part)
        previous, sign = part, ''
    if not pattern:
        return None
    return re.compile(r'(?<![a-z0-9])' + pattern + r'(?![a-z0-9])')


def keep(row, args):
    return not args.since or (row['date'] and row['date'] >= args.since)


def show(rows, args, extra=None):
    total = len(rows)  # the exit code reports every match, whatever the display limit
    rows = rows[:max(args.limit, 0)]
    if args.json:
        print(json.dumps([{k: v for k, v in row.items() if k != 'text'} | ({'note': extra[i]} if extra else {})
                          for i, row in enumerate(rows)], indent=1))
    else:
        for i, row in enumerate(rows):
            note = f'  [{extra[i]}]' if extra else ''
            print(f"{row['date'] or '????-??-??'}  {row['who'][:28]:28}  {row['url']}{note}")
            print(f"    {(row['claim'] or row['name'])[:300]}")
        print(f'{len(rows)} of {total} shown.' if total else 'No match in SkyDex. That is not proof nobody has done it.')
    return 3 if total else 0


def search(args):
    data = load()
    rows = [row for row in data['entries'] if keep(row, args)]
    phrases = [p.lower() for p in args.terms]
    find = {p: finder(p) for p in phrases}
    lows = [row['text'].lower() for row in rows]
    counts = collections.Counter(p for low in lows for p in phrases if find[p].search(low))
    scored = []
    for row, low in zip(rows, lows):
        head = ' '.join([row['name'], row['claim'], row['short'], ' '.join(row['identifiers'])]).lower()
        hits = [p for p in phrases if find[p].search(low)]
        if not hits or (args.all and len(hits) < len(phrases)):
            continue
        # Rare phrases count for more; a hit in the title or claim counts double.
        score = sum(math.log(1 + len(rows) / counts[p]) * (2 if find[p].search(head) else 1) for p in hits)
        scored.append((score, len(hits), row))
    scored.sort(key=lambda item: (-item[0], item[2]['date']))
    return show([item[2] for item in scored], args, [f'{item[1]}/{len(phrases)} terms' for item in scored])


def obj(args):
    data = load()
    keys = [name_finder(name) for name in args.names]
    found = []
    for row in data['entries']:
        if not keep(row, args):
            continue
        low = row['text'].lower()
        matched = [name for name, key in zip(args.names, keys) if key and key.search(low)]
        if matched:
            found.append((row, ', '.join(matched)))
    found.sort(key=lambda item: item[0]['date'])
    return show([item[0] for item in found], args, [item[1] for item in found])


def cone(args):
    data = load()
    ra0, dec0 = math.radians(args.ra), math.radians(args.dec)
    found = []
    for row in data['entries']:
        if row['ra'] is None or row['dec'] is None or not keep(row, args):
            continue
        ra, dec = math.radians(row['ra']), math.radians(row['dec'])
        cosine = math.sin(dec0) * math.sin(dec) + math.cos(dec0) * math.cos(dec) * math.cos(ra - ra0)
        sep = math.degrees(math.acos(max(-1.0, min(1.0, cosine)))) * 3600
        if sep <= args.radius:
            found.append((sep, row))
    found.sort(key=lambda item: item[0])
    print('Only entries that give one position are searched; surveys and moving objects have none.', file=sys.stderr)
    return show([item[1] for item in found], args, [f'{item[0]:.1f} arcsec' for item in found])


def stats(args):
    data = load()
    rows = [row for row in data['entries'] if keep(row, args)]
    main = [row for row in rows if not row['followup_of']]
    print(f"Synced {data['synced']}: {len(main)} entries, {len(rows) - len(main)} follow-ups")
    for title, key, top in (('By day (last 14)', 'date', None), ('Kinds', 'kind', 12), ('Status', 'status', 8),
                            ('Authors', 'who', 15)):
        tally = collections.Counter(row[key] or '(none)' for row in main)
        items = sorted(tally.items())[-14:] if top is None else tally.most_common(top)
        print(f'\n{title}')
        for name, count in items:
            print(f'  {count:5d}  {name[:70]}')
    reported = sum(1 for row in main if row['reported_to'] and not row['reported_to'].lower().startswith(('not', 'no', 'none')))
    print(f'\nReported to an outside body (reported_to filled): {reported} of {len(main)}')
    print(f'Have one sky position: {sum(1 for row in main if row["ra"] is not None)} of {len(main)}')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--since', help='only entries dated on or after YYYY-MM-DD')
    common.add_argument('--limit', type=int, default=25)
    common.add_argument('--json', action='store_true')
    sub.add_parser('sync').set_defaults(run=sync)
    p = sub.add_parser('search', parents=[common])
    p.add_argument('terms', nargs='+', help='words or quoted phrases')
    p.add_argument('--all', action='store_true', help='require every term')
    p.set_defaults(run=search)
    p = sub.add_parser('object', parents=[common])
    p.add_argument('names', nargs='+')
    p.set_defaults(run=obj)
    p = sub.add_parser('cone', parents=[common])
    p.add_argument('ra', type=float, help='degrees')
    p.add_argument('dec', type=float, help='degrees')
    p.add_argument('--radius', type=float, default=60, help='arcsec')
    p.set_defaults(run=cone)
    sub.add_parser('stats', parents=[common]).set_defaults(run=stats)
    args = parser.parse_args()
    return args.run(args)


if __name__ == '__main__':
    sys.exit(main())
