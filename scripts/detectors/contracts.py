"""Shared helpers for detectors that read the city's contract list (data/evidence/dc-contract-list/).
Refresh with scripts/dc_contract_list_fetch.py and scripts/dc_orders_by_contract_fetch.py."""
import re
from datetime import date

from . import rules

LIST = 'data/evidence/dc-contract-list/contracts.json'
ORDERS = 'data/evidence/dc-contract-list/orders-by-contract.json'
COUNCIL = 'data/evidence/dc-contract-list/council.json'
AMOUNTS = 'data/evidence/dc-contract-list/order-amounts.json'
JURISDICTION = 'dc'
LINE = rules.amount(JURISDICTION, 'council_approval')
SMALL = rules.amount(JURISDICTION, 'small_purchase')
RULE = ('The Council must approve a contract involving more than $1 million in a 12-month period before it is awarded '
        '(D.C. Code 1-204.51(b)(1)). A ceiling under the line is lawful. The questions are whether spending stayed under it '
        'and whether work was divided to stay under it, which D.C. Code 2-352.02 forbids.')
SOURCES = [{'label': 'D.C. Code 1-204.51', 'url': 'https://code.dccouncil.gov/us/dc/council/code/sections/1-204.51'},
           {'label': 'D.C. Code 2-352.02', 'url': 'https://code.dccouncil.gov/us/dc/council/code/sections/2-352.02'},
           {'label': 'City contract list', 'url': 'https://contracts.ocp.dc.gov/contracts/search'}]


def rows(frozen):
    return [dict(zip(frozen['fields'], r)) for r in frozen['rows']]


def is_schedule(title):
    """DC Supply Schedule and similar standing agreements: a ceiling that agencies order against."""
    return bool(re.search(r'\bDCSS\b|SUPPLY SCHEDULE|\bBPA\b|BLANKET PURCHASE|\bIDIQ\b', title or '', re.I))


def vendor_key(name):
    s = re.sub(r'[^A-Z0-9 ]', ' ', (name or '').upper())
    s = re.sub(r'\b(INC|INCORPORATED|LLC|L L C|CORP|CORPORATION|CO|COMPANY|LTD|LLP|PLLC|THE|DBA|D B A)\b', ' ', s)
    return ' '.join(s.split())


def contract_key(s):
    """The contract number inside a hand-typed order field, e.g. 'CW119312 - Mod 2' -> 'CW119312'."""
    m = re.search(r'\bCW\s?-?(\d{4,6})\b', (s or '').upper())
    return f'CW{m[1]}' if m else ' '.join((s or '').upper().split())


def d(iso):
    return date.fromisoformat(iso) if iso else None


def council_filings(council, contract):
    """Council records for one contract, or None when it was not searched. 'by_number' names the contract.
    'by_vendor_name' names the vendor only (other contracts of the same vendor are among them) and is searched
    only when nothing names the number."""
    council = council or {}
    hits = council.get('by_contract', {}).get(contract)
    if hits is None:
        return None
    named = council.get('by_vendor', {}).get(council.get('vendor_of', {}).get(contract), [])
    short = lambda hs: [{'number': h['number'], 'introduced': h['introduced'], 'category': h.get('category', '')} for h in hs]
    return {'by_number': short(hits), 'by_vendor_name': len(named), 'by_vendor_name_examples': short(named[-3:])}


def council_state(f):
    return 'not searched' if f is None else 'names the contract' if f['by_number'] else 'names the vendor only' if f['by_vendor_name'] else 'none found'


COUNCIL_SOURCE = {'label': 'Council legislation search', 'url': 'https://lims.dccouncil.gov'}
COUNCIL_LIMIT = ('Council filings were searched by contract number, then by vendor name where no filing names the number. '
                 'A filing that names the vendor can be for a different contract. A filing under another spelling is missed, '
                 'so no filing found is not proof that none exists.')


def order_rows(frozen):
    """Order rows with the supplier index replaced by the supplier name."""
    names = frozen['suppliers']
    return [dict(zip(frozen['fields'], r), supplier=names[r[1]]) for r in frozen['rows']]


ORDER_SOURCE = {'label': 'DC purchase orders, Open Data DC', 'url': 'https://opendata.dc.gov/datasets/purchase-orders'}


ORG_WORDS = re.compile(r"\b(INC|LLC|LLP|PLLC|LTD|CORP|CORPORATION|CO|COMPANY|GROUP|ASSOC|ASSOCIATES|ASSOCIATION|FOUNDATION|FUND|UNIVERSITY|COLLEGE|SCHOOL|CENTER|CENTRE|CTR|"
                       r"SERVICES?|SYSTEMS?|TECHNOLOG(Y|IES)|SOLUTIONS|CONSULTING|CONSTRUCTION|ENTERPRISES?|PARTNERS(HIP)?|INSTITUTE|COUNCIL|COMMITTEE|SOCIETY|TRUST|BANK|HOTEL|INN|"
                       r"HOSPITAL|HEALTH|MEDICAL|DC|USA|AMERICA|INTERNATIONAL|GLOBAL|NATIONAL|DISTRICT|WASHINGTON|SUPPLY|SUPPLIES|EQUIPMENT|PRODUCTS|INDUSTRIES|MANAGEMENT|"
                       r"COMMUNICATIONS|MEDIA|THEAT(RE|ER)|MUSEUM|CHURCH|MINISTRIES|ACADEMY|LAB(S|ORATORIES)?|STUDIOS?|PROJECT|NETWORK|ALLIANCE|COALITION|AUTHORITY|AGENCY|"
                       r"DEPARTMENT|OFFICE|BUILD|LANDSCAPE|SECURITY|TRAINING|FURNITURE|SALES|MOTORS|ENERGY|FOODS?|CATERING|PRESS|PUBLISHING|DESIGN|ARTS?|DANCE|MUSIC|"
                       r"UNLIMITED|WORLDWIDE|HOLDINGS|VENTURES|RESOURCES|LOGISTICS|TRANSPORTATION|ENGINEERING|ARCHITECTS?|PC|PA|LP|NA|DBA)\b|[&0-9]")


MASK = 'Payee that may be an individual'


def public_name(supplier, number=None):
    """Supplier names that carry no company word may be a person (grant recipients, sole traders); they are not saved or printed.
    With a number, each such payee keeps a distinct placeholder so grouping still works."""
    if supplier.startswith(MASK) or ORG_WORDS.search(supplier.upper().replace('.', ' ').replace(',', ' ')):
        return supplier
    return f'{MASK} (name not shown)' if number is None else f'{MASK} {number}'
