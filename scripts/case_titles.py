"""Catalog titles without the names of people in ethics and misconduct cases.

Applied to the report catalogs under docs/data by site_privacy.py. The case number and the
kind of document stay, and each entry still links to the official record. Standard library only."""
import hashlib
import json
import re

CATALOGS = ('data/dc-bega-history-library.json', 'data/dc-history-library.json',
            'data/dc-history-screen-map.json', 'data/dc-bega-2022-25-text-coverage.json')
FAMILIES = ('bega-dispositions', 'bega-orders')
CASE = re.compile(r'\bAI-\d{3}-\d{2}\b|\b\d{4}-\d{3}\b|\b\d{2}-\d{4,5}(?!\d)(?:\s?[-–]?\s?[A-Z]\b(?!\.))?|\b14-CV-\d+|\b20\d\d[ -]CA[ -]\d+[ -]B\b')
KINDS = [re.compile(k, re.I) for k in (
    r'Orders Granting request of certain members .*?Waivers', r'Superior Court Motion for Administrative Stay', r'Memorandum Opinion(?: and Order)?', r'Amended Notice of Hearing',
    r'Non-?\s?public Informal Admonition(?: \d+)?(?: ?- ?\w+ \d+,? \d{4})?', r'Amended Negotiated Dispos\w*', r'Negotiated Disposition and Order', r'Negotiated Disposition Agreement', r'Negotiated Dispos\w*',
    r'Final Decision (?:&|and) Order', r'Final Decision', r'Final Order', r'Amended Scheduling Order', r'Scheduling Order', r'Amended Notice of Violation|Amended NOV',
    r'Notice of Violation', r'Notice of Hearing(?: - Continued)?', r'Service of Process', r'Show Cause (?:Order )?and Fine Order', r'Ministerial Fine Order', r'Fine Order',
    r'Payment Order', r'Memorandum and Dismissal Order', r'Order (?:of Dismissal|Dismissing Formal Investigation)', r'Dismissal Order', r'Memo(?:randum)? Opinion', r'Stay Request',
    r'Appellate Order', r'Superior Court Order', r'Order', r'Disposition')]
# Titles outside those families that name a person, by a short hash of the official address.
OTHER = {
    '3bc2091b7e2b959c': 'Case 1585-002, 003, 004, and 005 Orders Granting request of certain members of the Washington Convention and Sports Authority (Events DC) Board of Directors Regarding Potential Conflict of Interest Waivers',
    '327483ede12b804b': 'Case 26-0004-F Memorandum Opinion and Order Motion to Compel 9.3.26',
    'c5315cb584b1f245': 'Case 26-0004-F Order (Updated)',
    'b342c9dc036ce24c': 'Case 26-0004-F Notice of Scheduling Order',
    '0808332fe6675baf': 'Payment Order - 9-8-15',
    'c4be8d26e6c692d9': 'Case 1060-001 Disposition (chief judge)',
    '2f7d9f7316fe32c5': 'Case 1060-001 Disposition (general counsel)',
    'fc152a5020ec842a': 'Case 24-0124-P Negotiated Disposition (first employee)',
    '8fd7b8d844742a22': 'Case 24-0124-P Negotiated Disposition (second employee)',
    'ce4bc8723f8627ee': 'Case 22-0058-P Ministerial Fine Order',
    'ed0151f2a6ab51b1': 'Case 22-0102-P Negotiated Disposition',
    '0f32fa7880953b76': 'Case 23-0046-P Negotiated Disposition',
    'a061c8a64a27e901': 'Case 22-0097-P Ministerial Fine Order',
    '7a96aa16a1ca499b': 'Case 23-0029-P Negotiated Disposition',
    '51bbcfaaf6a8f195': 'Case 21-0059P Negotiated Disposition',
    'c65d6244cf1ed811': 'OIG No. SAR-27-001 | Former DCPS Employee Sentenced to Probation and Ordered to Pay $30,000 in Restitution for Accepting Bribes',
    '413be1afb4b73362': 'OIG Project No. 2026-SAR-02: Person Sentenced and Ordered to Repay $228,991',
    '5994be0ac074e005': 'OIG Project No. CRM-20-00456 - SAR: Person Sentenced and Ordered to Pay $35,300 for Bribing District of Columbia Employees',
    '51fa853b8d73422a': 'OIG Project No. CRM-20-00564 – SAR: Person Sentenced and Ordered to Pay $4,450 for Extorting District Residents Seeking Public Benefits',
    'c2c4037b39e33350': 'OIG Project No. 22-00565 SAR - Person Ordered to Pay $22,000 in Restitution for Committing Felony Fraud Against the District of Columbia',
    'dc3f36786bf8dec7': 'OIG Project No. CRM-21-00412 – SAR: Person Ordered to Pay $42,000 in Restitution for Committing Fraud Against the District of Columbia',
    'cc4fb6afaa47f5be': 'OIG Project No. 22-00229 - SAR: Person Ordered to Pay $31,044 in Restitution Related to Fraud',
    '629a17346d91040d': 'OIG Project No. 22-00699 - SAR: Person Ordered to Pay Restitution Related to Fraud',
    '91a5ad9de0844349': 'SIGNIFICANT ACTIVITY REPORT, Control Number 2017-0537 (first of two)',
    '73f3ca1afae0b31e': 'SIGNIFICANT ACTIVITY REPORT, Control Number 2017-0537 (second of two)',
    'f38586cdc209ceca': 'Significant Activity Report Substantiated Administrative Investigation into Allegations of Misconduct by Former Chancellor, DC Public Schools',
    'bae98dc9ffab4bf5': 'Significant Activity Report Substantiated Administrative Investigation into Allegations of Misconduct by Former Chancellor, D.C. Public Schools',
    '50921636c77587bd': 'Designation Letter',
    'c7365f75bfbdb904': '1009-013 Letter',
    '68be997a8b6b6592': '#1009-013 Advisory Opinion Clarification',
    'f8558605a265c206': 'Final Periodic Audit Report on a lobbyist',
    '4d3d0a1ae541f5a0': 'Final Periodic Audit Report on a lobbyist - 2015',
}


def key(url):
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def neutral(title, family, url):
    if key(url) in OTHER:
        return OTHER[key(url)]
    if family not in FAMILIES:
        return title
    case = CASE.search(title)
    kind = next((m[0] for m in (k.search(title) for k in KINDS) if m), 'Disposition' if family == 'bega-dispositions' else 'Order')
    return ' '.join(p for p in ('Case ' + re.sub(r'\s*[-–]\s*', '-', case[0]).replace(' ', '-') if case else '', kind) if p)


def mask(root, name, text):
    """Text of one catalog with neutral titles; other text is returned unchanged."""
    if name not in CATALOGS:
        return text
    d = json.loads(text)
    library = json.loads((root / CATALOGS[0]).read_text())
    family = {r['official_url']: r['family'] for r in library['reports']}
    out, at = [], 0
    for r in d.get('reports') or d.get('records'):  # in file order, so equal titles stay apart
        new = neutral(r['title'], r.get('family') or family.get(r['official_url']), r['official_url'])
        forms = '|'.join(re.escape(json.dumps(r['title'], ensure_ascii=a)) for a in (True, False))
        m = re.compile(r'"title":\s*(' + forms + ')').search(text, at)
        ascii_only = m[1].isascii()
        out += [text[at:m.start(1)], m[1] if new == r['title'] else json.dumps(new, ensure_ascii=ascii_only)]
        at = m.end(1)
    return ''.join(out) + text[at:]
