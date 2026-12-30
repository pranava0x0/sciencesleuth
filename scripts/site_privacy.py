"""Hide contact details in text served by the site (docs/).

  python3 scripts/site_privacy.py          # rewrite files in place; run after any page or data build
  python3 scripts/site_privacy.py --check  # list what would change and exit 1 if anything would

Owner's rule: do not publish staff contact details, including emails, phone numbers
or street addresses. Documents are published as copies with those details covered;
names on public contracts are shown. Catalog titles lose the names of people in ethics and
misconduct cases (case_titles.py). Files under data/ are not touched here.
It also redirects dead links listed in link_redirects.py and adds the noindex tag from noindex.py.
This text gate does not inspect raster images. Standard library only."""
import hashlib
import json
import re
import sys
from pathlib import Path

from case_titles import mask
from link_redirects import redirect
from noindex import hide

DOCS = Path(__file__).resolve().parent.parent / 'docs'
TYPES = ('.html', '.json', '.csv', '.md', '.js', '.txt', '.svg')
PHONE = re.compile(r'(?<![\d.\-/#=])(?:\(\d{3}\) ?|\b[2-9]\d{2}[-.])\d{3}[-.]\d{4}\b(?![\d\-])')
STREET = r'(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Place|Pl|Lane|Ln|Boulevard|Blvd|Way|Terrace|Court|Ct)'
# Linking words show that a number belongs to a clause ("OPTION YEAR 2 WITH COATES AND LANE"), not a street.
LINK = r'(?!(?i:with|and|for|to|from|between|by)\b)'
ADDRESS = re.compile(r"(?<![\w.,-])(\d{1,5}) ((?:" + LINK + r"(?:[A-Z][A-Za-z'’-]*[.,]?|\d+(?i:st|nd|rd|th)) ){1,4}(?i:" + STREET + r'))\b(?:\.?,? (?:N\.W\.|N\.E\.|S\.W\.|S\.E\.|(?:NW|NE|SW|SE)\b))?')
EMAIL = re.compile(r"[A-Z0-9._%+\-]+(?:@|&#64;|&#x40;|&commat;|%40)[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
MAILTO = re.compile(r'''href\s*=\s*(["'])mailto:[^"']*\1''', re.I)
PHONE_OUT, ADDRESS_OUT = '[phone not shown]', '[address not shown]'


def address(m):
    # A project phase or contract option year is not a street number.
    if re.search(r'\b(?:phase|option year)\s*$', m.string[max(0, m.start() - 20):m.start()], re.I):
        return m[0]
    # "in 2017 Superior Court ruled" is a year and a court, not an address
    if 1900 <= int(m[1]) <= 2100 and re.search(r'Court$|Ct$', m[2], re.I):
        return m[0]
    return ADDRESS_OUT


def scrub(text):
    text = MAILTO.sub('data-contact-redacted="true"', text)
    text = EMAIL.sub('[email not shown]', text)
    return ADDRESS.sub(address, PHONE.sub(PHONE_OUT, text))


def reviewed(root):
    """Documents a person has checked, by exact SHA-256, so a changed file is flagged again."""
    p = root / 'data/evidence/reviewed-documents.json'
    listed = json.loads(p.read_text())['files'] if p.exists() else {}
    return {f for f, h in listed.items()
            if (root / f).is_file() and hashlib.sha256((root / f).read_bytes()).hexdigest() == h}


def main(check=False):
    changed = []
    for f in sorted(DOCS.rglob('*')):
        if f.suffix not in TYPES or not f.is_file():
            continue
        text = f.read_text(errors='ignore')
        new = mask(DOCS, str(f.relative_to(DOCS)), scrub(text))
        if f.suffix == '.html':
            new = hide(redirect(new))
        if new != text:
            changed.append(str(f.relative_to(DOCS)))
            if not check:
                f.write_text(new)
    print(('would change' if check else 'changed'), len(changed), 'files', *changed, sep='\n  ' if changed else ' ')
    checked = reviewed(DOCS.parent)
    binaries = [str(f.relative_to(DOCS)) for f in DOCS.rglob('*') if f.suffix.lower() in ('.pdf', '.docx')
                and str(f.relative_to(DOCS.parent)) not in checked]
    if binaries:
        print('Unaudited downloadable documents:', *binaries, sep='\n  ')
    return 1 if binaries or (check and changed) else 0


if __name__ == '__main__':
    sys.exit(main('--check' in sys.argv))
