"""Rebuild the shared directory of active pages, so each one is one click away (standard library only).

Usage: python3 scripts/site_index.py [--check]
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
START, END = '<!-- directory:start -->', '<!-- directory:end -->'
# (heading, filter category, test on (file stem, category label))
GROUPS = [
    ('DC spending', 'spending', lambda stem, cat: stem.startswith('dc') and 'spending' in cat.lower() or stem in ('dc-review', 'dc-archive')),
    ('Local, state and federal spending', 'spending', lambda stem, cat: 'spending' in cat.lower()),
    ('Space', 'science', lambda stem, cat: cat.startswith('Space')),
    ('Environment', 'science', lambda stem, cat: cat.startswith('Environment')),
    ('Method tests', 'science', lambda stem, cat: stem == 'method-tests'),
    ('Medicine', 'science', lambda stem, cat: cat.startswith('Medicine')),
    ('Documents', 'documents', lambda stem, cat: cat.startswith('Documents')),
    ('About this site', 'all', lambda stem, cat: True),
]
BACKLOG_PAGES = {"ppp.html"}
METHOD_TESTS = {t['page'] for t in json.loads((DOCS / 'data/method-tests.json').read_text())['tests']}  # listed on method-tests.html
FIRST = {'dc-review': 0, 'dc-archive': 1}


def describe(path):
    text = path.read_text()
    title = re.search(r'<title>(.*?)</title>', text, re.S).group(1)
    title = html.unescape(re.sub(r'\s+', ' ', title)).replace(' — Science Sleuth', '').strip()
    cat = re.search(r'<p class="category">(.*?)</p>', text, re.S)
    cat = html.unescape(re.sub(r'<[^>]+>', '', cat.group(1))).strip() if cat else ''
    return title, cat


def pages():
    return sorted(p for p in DOCS.glob('*.html') if p.name != 'index.html' and p.name not in BACKLOG_PAGES | METHOD_TESTS)


def block():
    groups = [[] for _ in GROUPS]
    for path in pages():
        title, cat = describe(path)
        i = next(i for i, g in enumerate(GROUPS) if g[2](path.stem, cat))
        groups[i].append((FIRST.get(path.stem, 9), title.lower(), path.name, title))
    out = ['<nav aria-label="Main menu"><a href="./" data-category="all">All investigations</a>']
    for category, label in [('spending', 'Spending'), ('science', 'Science'), ('documents', 'Documents')]:
        out.append(f'<details class="subject-menu" data-subject="{category}"><summary>{label}</summary><div class="submenu"><a href="./?category={category}" data-category="{category}">{label} highlights</a>')
        for (heading, cat, _), rows in zip(GROUPS, groups):
            if cat != category or not rows:
                continue
            links = ''.join(f'<li><a href="{html.escape(name)}">{html.escape(title)}</a></li>' for _, _, name, title in sorted(rows))
            out.append(f'<section><h3>{heading}</h3><ul>{links}</ul></section>')
        out.append('</div></details>')
    for (heading, category, _), rows in zip(GROUPS, groups):
        if category == 'all':
            out.extend(f'<a href="{html.escape(name)}">{html.escape(title)}</a>' for _, _, name, title in sorted(rows))
    out.append('</nav>')
    return ''.join(out)


def apply(text):
    a, b = text.index(START) + len(START), text.index(END)
    return text[:a] + block() + text[b:]


def main(check=False):
    index = DOCS / 'index.html'
    js = DOCS / 'navigation.js'
    old = index.read_text()
    script = js.read_text()
    a, b = script.index('// menu:start'), script.index('// menu:end')
    expected_js = script[:a] + '// menu:start\nconst subjectNavigation = ' + json.dumps(block(), ensure_ascii=False, separators=(',', ':')) + ';\n' + script[b:]
    outputs = [(index, old, apply(old)), (js, script, expected_js)]
    if check:
        stale = [path.name for path, before, after in outputs if before != after]
        print('menu is current' if not stale else 'menu is out of date: ' + ', '.join(stale))
        return not stale
    for path, _, content in outputs:
        path.write_text(content)
    print(f'{len(pages())} pages listed')
    return True


if __name__ == '__main__':
    sys.exit(0 if main('--check' in sys.argv) else 1)
