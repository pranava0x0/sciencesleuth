"""Build docs/method-tests.html, one page for tests of methods on records with known answers.

  python3 scripts/method_tests_page.py          # write the page
  python3 scripts/method_tests_page.py --check  # exit 1 if the saved page is out of date

Edit docs/data/method-tests.json, then run this and site_index.py. Each test keeps its own page,
charts and data at its original address. Standard library only."""
import json
import sys
from html import escape
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / 'docs'
GROUPS = [('met', 'Met the pass mark'), ('partly', 'Met it in part'), ('missed', 'Did not meet it')]
WORDS = ('no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten')


def tests():
    return json.loads((DOCS / 'data/method-tests.json').read_text())['tests']


def word(n):
    return WORDS[n] if n < len(WORDS) else str(n)


def card(t):
    # Summaries are trusted site HTML, because some carry source links and credits.
    text = ''.join(f'<p>{p}</p>' for p in t['summary'])
    return (f'<article class="contribution" id="{escape(t["page"][:-5])}"><p class="card-category">{escape(t["subject"])}</p>'
            f'<h4><a href="{escape(t["page"])}">{escape(t["title"], quote=False)}</a></h4>'
            f'<p><strong>{escape(t["outcome"], quote=False)}</strong></p>{text}'
            f'<p><a href="{escape(t["page"])}">Charts, data and method</a></p></article>\n')


def build():
    rows = tests()
    count = {key: sum(t['result'] == key for t in rows) for key, _ in GROUPS}
    sections = ''.join(
        f'<section aria-labelledby="{key}"><h3 id="{key}">{label} ({count[key]})</h3>\n'
        + ''.join(card(t) for t in rows if t['result'] == key) + '</section>\n' for key, label in GROUPS)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Can these methods recover an answer we already know? — Science Sleuth</title><meta name="description" content="{len(rows)} tests of simple methods on historical, weather and space records, mostly where the answer was already known."><link rel="stylesheet" href="style.css?v=8"><link rel="stylesheet" href="navigation.css?v=3"><link rel="stylesheet" href="contributions.css"><link rel="stylesheet" href="method-tests.css"></head><body><a class="skip" href="#contributions">Skip to tests</a><header class="site-header"><h1><a href="./">Science Sleuth</a></h1><details class="site-menu"><summary>Menu</summary><nav aria-label="Main menu"><a href="./">All investigations</a></nav></details></header>
<main id="contributions"><p class="category">Method tests</p><h2>Can these methods recover an answer we already know?</h2>
<p>Sometimes. Of {len(rows)} tests, {word(count['met'])} met the pass mark we set in advance, {word(count['partly'])} met it in part and {word(count['missed'])} did not.</p>
<p>Before trusting a method on an open question, it helps to try it where the answer is known. In most of these tests we hid a date, an order or a position and checked whether a simple rule could find it again. They show where a method works or breaks. They are not discoveries.</p>
{sections}</main><footer><a href="./">Science Sleuth</a><a href="data/method-tests.json">Download this list</a></footer><script src="navigation.js?v=3"></script></body></html>
'''


def main(check=False):
    path = DOCS / 'method-tests.html'
    page = build()
    if check:
        current = path.exists() and path.read_text() == page
        print('method tests page is ' + ('current' if current else 'out of date'))
        return current
    path.write_text(page)
    print(f'{len(tests())} method tests')
    return True


if __name__ == '__main__':
    sys.exit(0 if main('--check' in sys.argv) else 1)
