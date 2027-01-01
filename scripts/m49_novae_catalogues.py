"""Search six published lists around the galaxy M49 at the two nova candidates (standard library only).

Usage: run in a folder for raw responses: python3 m49_novae_catalogues.py
Asks a VizieR mirror for entries within 3 arcsec of each candidate. It also asks each list for one entry known to be
in it (the control), so that an empty answer can be trusted. Validated replies are cached by full query, table, time and file digest.
If a request fails, the newest saved response to the same question is used and the result says so.
Writes docs/data/m49-novae-catalogues.json. Exits with an error if any answer is missing or any control is not found.
"""
import glob
import os
import tempfile
import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs/data/m49-novae-catalogues.json"
SERVER = "https://vizier.idia.ac.za/viz-bin/asu-tsv"
RADIUS = 3
POSITIONS = {"candidate1": "187.53498+7.92738", "candidate2": "187.40338+7.98005"}
# table with the objects, what the list holds, control name, control position, values that identify the control
LISTS = {
    "J/ApJ/591/850": ("table2", "star clusters with measured speeds (Cote 2003)", "[GLK96] 85",
                      "187.4077917+7.8816389", {"[GLK96]": "85"}),
    "J/ApJS/250/17": ("ucds", "ultra-compact dwarf galaxies (Liu 2020)", "NGVS J122911.27+075749.5",
                      "187.2969534+7.9637561", {"NGVS": "J122911.27+075749.5"}),
    "J/ApJ/812/34": ("table4", "ultra-compact dwarf galaxies near M49 (Liu 2015)", "NGVS J122922.85+074901.2",
                     "187.3452098+7.8169941", {"NGVS": "J122922.85+074901.2"}),
    "J/ApJS/180/54": ("table4", "star cluster candidates in Hubble images (Jordan 2009)",
                      "entry in galaxy VCC 1226 (M49), green magnitude 21.288; the list gives no name",
                      "187.4468670+7.9982008", {"VCC": "1226", "gmag": "21.288"}),
    "J/ApJ/586/814": ("table2", "objects in Hubble images of M49 (Maccarone 2003)",
                      "entry at 12 29 47.3 +07 59 54.3, visual magnitude 21.03; the list gives no name",
                      "187.4470833+7.9984167", {"RAJ2000": "12 29 47.3", "DEJ2000": "+07 59 54.3"}),
    "J/ApJ/690/512": ("table5", "star cluster candidates in Hubble images (Humphrey 2009)", "[H2009] NGC 4472 5",
                      "187.4469583+7.9981389", {"Name": "NGC 4472", "Seq": "5"}),
}
FAILED = [
    {"date": "2026-12-30", "server": "vizier.cds.unistra.fr", "result": "404, page unavailable, for every request"},
    {"date": "2026-12-30", "server": "vizier.cds.unistra.fr", "result": "still 404 on a later try"},
    {"date": "2026-12-30", "time_utc": "20:49", "server": "vizier.cfa.harvard.edu",
     "result": "every address tried redirected to itself; the main site still gave 404"},
    {"date": "2026-12-31", "time_utc": "14:50", "server": "vizier.cds.unistra.fr", "result": "404 for every query"},
    {"date": "2026-12-31", "time_utc": "14:50", "server": "vizier.cfa.harvard.edu", "result": "still redirected to itself"},
    {"date": "2026-12-31", "server": "vizier.idia.ac.za",
     "result": "searches of all catalogues at once timed out and were not used; searches of single lists worked"},
]


class BadAnswer(Exception):
    """The reply is not a completed search of the list."""


def parse(text, catalogue, table):
    """Rows of every table in a VizieR reply. An empty list means the search ran and found nothing."""
    lines = text.splitlines()
    if not any("VizieR Astronomical Server" in x for x in lines[:5]):
        raise BadAnswer("not a VizieR table reply")
    for x in lines:
        if x.startswith("#INFO") and "error=" in x.lower():
            raise BadAnswer(x.split("\t")[-1].strip() or x)
    if f"#Name: {catalogue}/{table}" not in [x.strip() for x in lines]:
        raise BadAnswer(f"reply does not describe {catalogue}/{table}")
    rows, name, head, skip = [], None, None, 0
    for x in lines:
        if x.startswith("#Name:"):
            name, head = x[6:].strip(), None
        elif not x.strip() or x.startswith("#"):
            continue
        elif head is None:
            head, skip = [c.strip() for c in x.split("\t")], 2      # then a line of units and a line of dashes
        elif skip:
            skip -= 1
            if not skip and set(x) - set("-\t "):
                raise BadAnswer("unexpected table layout")
        else:
            rows.append({"table": name, **{k: v.strip() for k, v in zip(head, x.split("\t"))}})
    if head is not None and skip:
        raise BadAnswer("reply stops inside a table heading")
    return rows


def checked(raw, catalogue, table):
    text = raw.decode("utf-8", "replace")
    rows = parse(text, catalogue, table)
    date = next((line.partition("request_date=")[2][:19] for line in text.splitlines()
                 if line.startswith("#INFO") and "request_date=" in line), "")
    try:
        time.strptime(date, "%Y-%m-%dT%H:%M:%S")
    except ValueError as exc:
        raise BadAnswer("missing or invalid server timestamp") from exc
    return rows, date


def ask(catalogue, place, position):
    table = LISTS[catalogue][0]
    url = f"{SERVER}?-source={catalogue}&-c={position}&-c.rs={RADIUS}&-out.add=_r&-out.max=50"
    key = hashlib.sha256((url + "#" + table).encode()).hexdigest()
    stem = f"{catalogue.replace('/', '_')}_{place}_{key}"
    answer = {"url": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})
        with urllib.request.urlopen(req, timeout=45) as r:
            raw = r.read()
        rows, date = checked(raw, catalogue, table)
        digest = hashlib.sha256(raw).hexdigest()
        Path(f"{stem}_{time.time_ns()}_{digest}.tsv").write_bytes(raw)
        answer["source"] = "live query"
    except (OSError, BadAnswer):
        answer["live_query_error"] = "Query unavailable or invalid"
        for path in sorted(glob.glob(f"{stem}_*.tsv"), reverse=True):
            try:
                raw = Path(path).read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
                if not Path(path).stem.endswith("_" + digest):
                    continue
                rows, date = checked(raw, catalogue, table)
            except (OSError, BadAnswer):
                continue
            answer["source"] = "saved response; the live query failed"
            break
        else:
            return {**answer, "success": False, "rows": None}
    return {**answer, "success": True, "server_time": date, "sha256": digest, "rows": rows}


def main():
    jobs = {(c, p): pos for c, v in LISTS.items() for p, pos in {**POSITIONS, "control": v[3]}.items()}
    with ThreadPoolExecutor(3) as pool:
        answers = dict(zip(jobs, pool.map(lambda j: ask(*j, jobs[j]), jobs)))
    lists, problems = {}, []
    for c, (table, holds, name, position, want) in LISTS.items():
        control = answers[c, "control"]
        found = any(r["table"] == f"{c}/{table}" and all(r.get(k) == v for k, v in want.items()) for r in control["rows"] or [])
        lists[c] = {"holds": holds, "table": f"{c}/{table}",
                    "positions": {p: {"row_count": None if answers[c, p]["rows"] is None else len(answers[c, p]["rows"]),
                                      **answers[c, p]} for p in POSITIONS},
                    "control": {"name": name, "position": position, "returned": found, **control}}
        problems += [f"{c} {p}: no usable answer" for p in POSITIONS if not answers[c, p]["success"]]
        problems += [] if found else [f"{c}: control not returned"]
        print(c, {p: lists[c]["positions"][p]["row_count"] for p in POSITIONS}, "control", name, found)
    result = {"radius_arcsec": RADIUS, "positions": POSITIONS, "server": SERVER, "lists": lists,
              "earlier_failed_attempts": FAILED}
    if problems:
        sys.exit("\n".join(problems))
    payload = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    temp = tempfile.NamedTemporaryFile("w", dir=OUT.parent, encoding="utf-8", delete=False)
    try:
        with temp:
            temp.write(payload)
        os.replace(temp.name, OUT)
    finally:
        Path(temp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
