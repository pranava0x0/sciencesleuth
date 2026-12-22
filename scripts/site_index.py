"""Rebuild the home page's directory of every page, so each one is one click away (standard library only).

Usage: python3 scripts/site_index.py [--check]
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
START, END = '<!-- directory:start -->', '<!-- directory:end -->'
# (heading, filter category, test on (file stem, category label))
GROUPS = [
    ('DC spending', 'spending', lambda stem, cat: stem.startswith('dc') and 'spending' in cat.lower() or stem in ('dc-review', 'dc-archive')),
    ('State and federal spending', 'spending', lambda stem, cat: 'spending' in cat.lower()),
    ('Space', 'science', lambda stem, cat: cat.startswith('Space')),
    ('Environment', 'science', lambda stem, cat: cat.startswith('Environment')),
    ('Medicine', 'science', lambda stem, cat: cat.startswith('Medicine')),
    ('Documents', 'documents', lambda stem, cat: cat.startswith('Documents')),
    ('About this site', 'all', lambda stem, cat: True),
]
FIRST = {'dc-review': 0, 'dc-archive': 1}


def describe(path):
    text = path.read_text()
    title = re.search(r'<title>(.*?)</title>', text, re.S).group(1)
    title = html.unescape(re.sub(r'\s+', ' ', title)).replace(' — Science Sleuth', '').strip()
    cat = re.search(r'<p class="category">(.*?)</p>', text, re.S)
    cat = html.unescape(re.sub(r'<[^>]+>', '', cat.group(1))).strip() if cat else ''
    return title, cat


def pages():
    return sorted(p for p in DOCS.glob('*.html') if p.name != 'index.html')


def block():
    groups = [[] for _ in GROUPS]
    for path in pages():
        title, cat = describe(path)
        i = next(i for i, g in enumerate(GROUPS) if g[2](path.stem, cat))
        groups[i].append((FIRST.get(path.stem, 9), title.lower(), path.name, title))
    out = [f'<details class="directory" id="directory"><summary>All {len(pages())} pages</summary>']
    for (heading, category, _), rows in zip(GROUPS, groups):
        if not rows:
            continue
        links = ''.join(f'<li><a href="{html.escape(name)}">{html.escape(title)}</a></li>' for _, _, name, title in sorted(rows))
        out.append(f'<section data-category="{category}"><h3>{heading}</h3><ul>{links}</ul></section>')
    out.append('</details>')
    return ''.join(out)


def apply(text):
    a, b = text.index(START) + len(START), text.index(END)
    return text[:a] + block() + text[b:]


def main(check=False):
    index = DOCS / 'index.html'
    old = index.read_text()
    new = apply(old)
    if check:
        print('directory is current' if new == old else 'directory is out of date')
        return new == old
    index.write_text(new)
    print(f'{len(pages())} pages listed')
    return True


if __name__ == '__main__':
    sys.exit(0 if main('--check' in sys.argv) else 1)
