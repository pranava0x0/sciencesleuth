"""Reproduce bounded USAspending award search probes for EPA and NASA."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parents[1] / "data/raw/new/federal"
URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
FIELDS = ["Award ID", "Recipient Name", "Awarding Agency", "Awarding Sub Agency", "Description", "Award Amount", "Award Date", "Start Date", "End Date", "Contract Award Type", "NAICS", "PSC"]
for agency in ("Environmental Protection Agency", "National Aeronautics and Space Administration"):
    body = {"filters": {"award_type_codes": ["A", "B", "C", "D"], "agencies": [{"type": "awarding", "tier": "toptier", "name": agency}], "time_period": [{"start_date": "2024-10-01", "end_date": "2025-09-30"}]}, "fields": FIELDS, "page": 1, "limit": 3, "sort": "Award Amount", "order": "desc"}
    req = Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urlopen(req) as response:
        payload = response.read()
    slug = "epa" if agency.startswith("Environmental") else "nasa"
    (OUT / f"{slug}_search.json").write_bytes(payload)
    (OUT / f"{slug}_request.json").write_text(json.dumps(body, indent=2) + "\n")
