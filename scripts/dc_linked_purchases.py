"""Find related order groups in four saved vendor histories.
Spec: keep the latest version of each PO; reject conflicting duplicate rows.
Group by vendor history, agency, date and exact title (case/whitespace normalized).
Retain groups with at least two positive orders, each at or below a comparison
amount, whose combined value exceeds it. No near-threshold filter is used.
A shared title is a lead, not proof of one requirement or a procurement violation.
"""
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDORS = ("bayne", "abc-technical", "mdm-office", "cityschools")
LIMITS = (10000, 100000)

def latest(rows):
    found = {}
    for row in rows:
        match = re.fullmatch(r"(.+?)(?:-V(\d+))?", row["po"])
        base, version = match.group(1), int(match.group(2) or 1)
        previous = found.get(base)
        if previous and previous[0] == version:
            fields = ("total", "date", "agency", "title", "contract", "status")
            if any(previous[1].get(k) != row.get(k) for k in fields):
                raise ValueError("Conflicting duplicate: " + row["po"])
        if not previous or previous[0] < version:
            found[base] = (version, row)
    return [row for _, row in found.values()
            if row.get("status", "").casefold() not in ("canceled", "cancelled", "denied")
            and Decimal(str(row["total"])) > 0]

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
        result["vendors"].append(dict(vendor=vendor, retrieved=source["retrieved"], source_query=source["query"],
                                      input_rows=len(source["rows"]), distinct_orders=len(latest(source["rows"])),
                                      groups=[group for limit in LIMITS for group in groups(source["rows"], limit)]))
    return result

if __name__ == "__main__":
    output = ROOT / "docs/data/dc-linked-purchases.json"
    data = analyze()
    output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({v["vendor"]: len(v["groups"]) for v in data["vendors"]}))
