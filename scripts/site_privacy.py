"""Hide phone numbers and street addresses in everything the site serves (docs/).

  python3 scripts/site_privacy.py          # rewrite files in place; run after any page or data build
  python3 scripts/site_privacy.py --check  # list what would change and exit 1 if anything would

Owner's rule, 21 December 2026: details from public documents may stay in the repository's evidence
files with their source noted, but phone numbers and street addresses are not shown on the site.
Names on public contracts are shown. Files under data/ are not touched.
It also redirects dead links listed in link_redirects.py. Standard library only."""
import re
import sys
from pathlib import Path

from link_redirects import redirect

DOCS = Path(__file__).resolve().parent.parent / 'docs'
TYPES = ('.html', '.json', '.csv', '.md', '.js', '.txt', '.svg')
PHONE = re.compile(r'(?<![\d.\-/#=])(?:\(\d{3}\) ?|\b[2-9]\d{2}[-.])\d{3}[-.]\d{4}\b(?![\d\-])')
STREET = r'(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Place|Pl|Lane|Ln|Boulevard|Blvd|Way|Terrace|Court|Ct)'
# Linking words show that a number belongs to a clause ("OPTION YEAR 2 WITH COATES AND LANE"), not a street.
LINK = r'(?!(?i:with|and|for|to|from|between|by)\b)'
ADDRESS = re.compile(r"(?<![\w.,-])(\d{1,5}) ((?:" + LINK + r"(?:[A-Z][A-Za-z'’-]*[.,]?|\d+(?i:st|nd|rd|th)) ){1,4}(?i:" + STREET + r'))\b(?:\.?,? (?:N\.W\.|N\.E\.|S\.W\.|S\.E\.|(?:NW|NE|SW|SE)\b))?')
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
    return ADDRESS.sub(address, PHONE.sub(PHONE_OUT, text))


def main(check=False):
    changed = []
    for f in sorted(DOCS.rglob('*')):
        if f.suffix not in TYPES or not f.is_file():
            continue
        text = f.read_text(errors='ignore')
        new = scrub(text)
        if f.suffix == '.html':
            new = redirect(new)
        if new != text:
            changed.append(str(f.relative_to(DOCS)))
            if not check:
                f.write_text(new)
    print(('would change' if check else 'changed'), len(changed), 'files', *changed, sep='\n  ' if changed else ' ')
    return 1 if check and changed else 0


if __name__ == '__main__':
    sys.exit(main('--check' in sys.argv))
