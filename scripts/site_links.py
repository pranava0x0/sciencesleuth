"""Check every external link on the published pages (standard library only).

    python3 scripts/site_links.py            # check and write data/evidence/link-check/latest.json
    python3 scripts/site_links.py --list     # list the links without requesting them

Each URL is requested once with HEAD, then GET when HEAD is refused. A 401, 403 or 429 usually means the
site blocks automated requests, not that the page is gone; those are reported as "blocked", not broken.
Run from a machine with open internet access (the GitHub Actions workflow `link-check.yml` does this).
"""
import collections
import concurrent.futures
import glob
import json
import os
import re
import socket
import ssl
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/evidence/link-check/latest.json'
BLOCKED = {401, 403, 405, 406, 429, 999}
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; sciencesleuth-link-check)', 'Accept': '*/*'}


def links():
    found = collections.defaultdict(set)
    for f in sorted(glob.glob(str(ROOT / 'docs/*.html'))):
        for u in re.findall(r'href="(https?://[^"#\s]+)', Path(f).read_text()):
            found[u.replace('&amp;', '&')].add(os.path.basename(f))
    return found


def check(url):
    ctx = ssl.create_default_context()
    status, error = None, None
    for method in ('HEAD', 'GET'):
        req = urllib.request.Request(url, method=method, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
                return url, r.status, None, r.geturl()
        except urllib.error.HTTPError as e:
            status, error = e.code, None
            if method == 'HEAD':
                continue
        except (urllib.error.URLError, socket.timeout, ssl.SSLError, ConnectionError, OSError) as e:
            status, error = None, type(getattr(e, 'reason', e)).__name__ + ': ' + str(getattr(e, 'reason', e))[:120]
            if method == 'HEAD':
                continue
    return url, status, error, None


def verdict(status, error):
    if status and 200 <= status < 400:
        return 'ok'
    if status in BLOCKED:
        return 'blocked'
    if status in (404, 410):
        return 'broken'
    return 'error'


def main(argv):
    found = links()
    if '--list' in argv:
        print('\n'.join(sorted(found)))
        return 0
    with concurrent.futures.ThreadPoolExecutor(12) as ex:
        results = list(ex.map(check, sorted(found)))
    rows = [dict(url=u, status=s, error=e, final_url=f if f and f != u else None, verdict=verdict(s, e), pages=sorted(found[u])) for u, s, e, f in results]
    counts = collections.Counter(r['verdict'] for r in rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(checked=date.today().isoformat(), links=len(rows), counts=dict(sorted(counts.items())),
                                   rule='HEAD then GET; 401/403/405/406/429 counted as blocked, 404/410 as broken, network and 5xx failures as error',
                                   problems=[r for r in rows if r['verdict'] != 'ok'], ok=[r['url'] for r in rows if r['verdict'] == 'ok']), indent=1) + '\n')
    print(len(rows), 'links', dict(counts))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
