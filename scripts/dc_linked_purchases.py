"""Find related order groups in four saved vendor histories.
Spec: keep the latest version of each PO; reject conflicting duplicate rows.
Group by vendor history, agency, date and exact title (case/whitespace normalized).
Retain groups with at least two positive orders, each at or below a comparison
amount, whose combined value exceeds it. No near-threshold filter is used.
A shared title is a lead, not proof of one requirement or a procurement violation.
"""
import json
import html
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDORS = ("bayne", "abc-technical", "mdm-office", "cityschools")
LIMITS = (10000, 100000)

def latest(rows, excluded=None):
    versions = {}
    for row in rows:
        match = re.fullmatch(r"(.+?)(?:-V(\d+))?", row["po"])
        base, version = match.group(1), int(match.group(2) or 1)
        versions[base] = max(version, versions.get(base, 0))
    found = {}
    for row in rows:
        match = re.fullmatch(r"(.+?)(?:-V(\d+))?", row["po"])
        base, version = match.group(1), int(match.group(2) or 1)
        if version != versions[base]:
            continue  # Superseded versions cannot affect current-order validation.
        previous = found.get(base)
        if previous and previous[0] == version:
            fields = ("total", "date", "title", "contract", "status")
            if any(previous[1].get(k) != row.get(k) for k in fields):
                raise ValueError("Conflicting duplicate: " + row["po"])
            if row.get("agency"):
                previous[2].add(row["agency"])
                if not previous[1].get("agency"):
                    previous[1] = row
        if not previous or previous[0] < version:
            found[base] = [version, row, {row["agency"]} if row.get("agency") else set()]
    result = []
    for _, row, agencies in found.values():
        if len(agencies) > 1:
            if excluded is not None:
                excluded.append(row["po"])
            continue
        if row.get("status", "").casefold() not in ("canceled", "cancelled", "denied") and Decimal(str(row["total"])) > 0:
            result.append(row)
    return result


def groups(rows, limit):
    grouped = defaultdict(list)
    for row in latest(rows):
        title = re.sub(r"\s+", " ", row["title"]).strip().casefold()
        if not title:
            continue
        grouped[(row["agency"], row["date"], title)].append(row)
    result = []
    for key, members in grouped.items():
        total = sum((Decimal(str(row["total"])) for row in members), Decimal(0))
        if len(members) < 2 or total <= limit or any(Decimal(str(row["total"])) > limit for row in members):
            continue
        result.append(dict(agency=key[0], date=key[1], title=members[0]["title"],
                           comparison_amount=limit, combined_amount=str(total.quantize(Decimal(".01"))),
                           orders=sorted(members, key=lambda row: row["po"])))
    return sorted(result, key=lambda group: (group["date"], group["agency"], group["title"]))

def analyze():
    result = dict(
        scope="Four existing vendor histories, 2022–2025; not a citywide screen.",
        rule="Same vendor history, agency, recorded date and exact title; distinct latest positive orders, each at or below the comparison amount, combined above it.",
        limits="Titles can be generic or truncated. Dates on revised orders are revision dates. A missing contract field is not proof that no agreement exists. Categories can identify different purchases. No invoice, receipt, approval or intent is inferred.",
        vendors=[])
    for vendor in VENDORS:
        source = json.loads((ROOT / "data/evidence/dc-vendor-profiles" / vendor / "orders.json").read_text())
        excluded = []
        eligible = latest(source["rows"], excluded)
        result["vendors"].append(dict(vendor=vendor, retrieved=source["retrieved"], source_query=source["query"],
                                      input_rows=len(source["rows"]), distinct_orders=len(eligible), excluded_agency_conflicts=sorted(excluded),
                                      groups=[group for limit in LIMITS for group in groups(source["rows"], limit)]))
    return result

def render():
    data = analyze()
    parts = ['<section id="linked-purchases"><h3>Related school orders that an amount-only screen misses</h3><p>We checked 1,195 eligible distinct orders in four saved vendor histories. Two groups share a supplier, agency, date and exact title, with each order at or below $10,000 and the group above it. A shared title links the records more closely than a histogram does; it still does not establish one requirement or a violation.</p>']
    labels = {"bayne": "Bayne: three classroom-supplies orders for Kramer",
              "mdm-office": "MDM Office Systems: two library-furniture orders"}
    for vendor in data["vendors"]:
        for group in vendor["groups"]:
            rows = ''.join('<tr><td>' + html.escape(row["po"]) + '</td><td>$' + format(Decimal(str(row["total"])), ',.2f') + '</td><td>' + html.escape(row["category"]) + '</td><td>' + html.escape(row["contract"]) + '</td></tr>' for row in group["orders"])
            parts.append('<h4>' + labels.get(vendor["vendor"], html.escape(vendor["vendor"])) + '</h4><p>' + group["date"] + ' · Combined order amount: $' + format(Decimal(group["combined_amount"]), ',.2f') + '. Shared title: ' + html.escape(group["title"]) + '.</p><div class="connection"><table><thead><tr><th>Order</th><th>Amount</th><th>Purchase category entered</th><th>Contract reference entered</th></tr></thead><tbody>' + rows + '</tbody></table></div><p><a href="' + html.escape(vendor["source_query"]) + '">Original order query</a>; snapshot retrieved ' + vendor["retrieved"] + '.</p>')
    parts.append('<p>The Bayne entries name different categories: paper, videos and shirts. Those may be separate purchases, or parts of a planned supply requirement. The MDM pair cites the same agreement, which may permit separate delivery orders. Neither group can be called improper without the applicable contract, requisition, itemized invoices and quotation or exception record. These are order amounts, not verified payments.</p><details><summary>How the linked-order check works</summary><p>Latest order versions are counted once; canceled and nonpositive orders are excluded. Empty agency fields are filled from duplicate rows; one order with conflicting nonempty agency names is excluded. Matching uses supplier history, agency, recorded date and exact title after normalizing case and whitespace. Each full group is compared with $10,000 and $100,000; no individual amount needs to sit just below a limit. Different titles, multi-day purchases and missing project identifiers can hide other groups. Revised-order dates may be revision dates. We did not search the whole city or infer an approval route from an amount.</p><p><a href="data/dc-linked-purchases.json">All groups, original rows and source queries</a> · <a href="https://github.com/pranava0x0/sciencesleuth/blob/main/scripts/dc_linked_purchases.py">Reproduction code</a></p></details></section>')
    return ''.join(parts)

if __name__ == "__main__":
    output = ROOT / "docs/data/dc-linked-purchases.json"
    data = analyze()
    output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({v["vendor"]: len(v["groups"]) for v in data["vendors"]}))
