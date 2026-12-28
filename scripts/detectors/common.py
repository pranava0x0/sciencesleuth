"""Shared helpers for the DC spending detectors.

Each detector module defines NAME, CATEGORY, QUESTION, PARAMS (thresholds, each documented),
queries(params) -> {query_name: Query} and analyze(data, params) -> {summary, flags, notes}.
Frozen inputs live in data/evidence/detectors/<NAME>/<query_name>.json in a compact form:
{"query", "retrieved", "capture", "fields", "rows"}. A --fetch run asks the city's ArcGIS
layers for the same grouped statistics and rewrites those files. Standard library only.
"""
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'data/evidence/detectors'
OUT = ROOT / 'docs/data/detectors'
CARD_LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Public_Service_WebMercator/MapServer/50'
PO_LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16'
PO_ID = 'OBJECT_ID'    # the order layer's id field; the card layer's is OBJECTID
# An OCP oversight attachment gives 29 Oct 2025 as the date the single-purchase limit rose from $5,000 to
# $10,000. In the layer, charges above $5,000 outside DCPS rise from December 2025 (5 in October, 10 in
# November, 41 in December; data/evidence/dc-card-limits/limit-shift-months.json). The OCP FY2027 plan and the
# FY2025 performance report still describe the limit as under $5,000, so the date is not confirmed in a policy text.
# Attachment 18 (LIMS 150FE589-4E5E-4EB6-9B52-6764F4F6742B, PDF p. 252), read 2026-12-21: "went into effect 10/29/2025".
LIMIT_CHANGE = '2025-10-29'
MAX_GROUPS = 1000    # the layers return at most this many rows per request, grouped results included


@dataclass
class Query:
    """One grouped-statistics request. `fields` names the columns of each saved row, in order:
    the group-by outputs first, then the statistics in the order of `stats`."""
    layer: str
    where: str
    fields: list
    group_by: list = field(default_factory=list)
    stats: list = field(default_factory=list)  # (type, field, out_name)
    having: str = ''
    out_fields: list = field(default_factory=list)
    order_by: str = ''
    limit: int = 0

    def params(self):
        p = {'f': 'json', 'where': self.where, 'returnGeometry': 'false'}
        if self.stats:
            p['groupByFieldsForStatistics'] = ','.join(self.group_by)
            p['outStatistics'] = json.dumps([{'statisticType': t, 'onStatisticField': f, 'outStatisticFieldName': o}
                                             for t, f, o in self.stats], separators=(',', ':'))
            if self.having:
                p['havingClause'] = self.having
        else:
            p['outFields'] = ','.join(self.out_fields)
        if self.order_by:
            p['orderByFields'] = self.order_by
        if self.limit:
            p['resultRecordCount'] = str(self.limit)
        return p

    def url(self):
        return self.layer + '/query?' + urllib.parse.urlencode(self.params())


def ts(day):
    """ArcGIS timestamp literal for a date string, read in the layer's time zone."""
    return f"TIMESTAMP '{day} 00:00:00'"


def between(column, start, end):
    """start inclusive, end exclusive."""
    return f'{column} >= {ts(start)} AND {column} < {ts(end)}'


def rows_from_features(q, features):
    """Turn ArcGIS features into rows in q.fields order. Statistic and group outputs come back in
    request order; expression groups come back under server-made names, so use position. Runs of
    spaces in names are collapsed: the layers hold "Department of  Youth Rehabilitation Services" and
    category names with doubled spaces, and the frozen inputs use single spaces."""
    rows = []
    for feat in features:
        a = feat['attributes']
        if q.out_fields and not q.stats and all(f in a for f in q.out_fields):
            vals = [a[f] for f in q.out_fields]   # plain queries: map by name, the layer may reorder fields
        else:
            vals = list(a.values())
        vals = [' '.join(v.split()) if isinstance(v, str) else v for v in vals]
        rows.append(vals[:len(q.fields)])
    return rows


def query_features(data, source):
    """Reject failed, malformed or stalled responses before any snapshot is saved."""
    if not isinstance(data, dict) or 'error' in data:
        raise RuntimeError(f'{source}: invalid query response: {data}')
    features = data.get('features')
    if not isinstance(features, list) or any(
            not isinstance(f, dict) or not isinstance(f.get('attributes'), dict)
            for f in features):
        raise RuntimeError(f'{source}: query response has no valid features list')
    if not features and data.get('exceededTransferLimit'):
        raise RuntimeError(f'{source}: query reports more records but returned an empty page')
    return features


def fetch(q, page=2000):
    """Ask the layer for every row of q, paging plain queries; grouped queries return in one call."""
    rows, offset = [], 0
    while True:
        p = q.params()
        if not q.stats:
            p['resultOffset'], p['resultRecordCount'] = str(offset), str(q.limit or page)
        req = urllib.request.Request(q.layer + '/query?' + urllib.parse.urlencode(p), headers={'User-Agent': 'sciencesleuth-detectors'})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
        if 'error' in data:
            raise RuntimeError(f"{q.layer}: {data['error']}")
        got = rows_from_features(q, query_features(data, q.layer))
        if q.stats and not q.limit and (len(got) >= MAX_GROUPS or data.get('exceededTransferLimit')):
            raise RuntimeError(f'{q.where[:60]}...: grouped result hit the {MAX_GROUPS}-row limit; narrow the query before trusting it')
        rows += got
        if q.stats or q.limit or not data.get('exceededTransferLimit'):
            return rows
        offset += len(got)


def save(name, qname, q, rows, capture):
    path = EVIDENCE / name / f'{qname}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {'query': f'{name}/{qname}', 'url': q.url(), 'retrieved': date.today().isoformat(), 'capture': capture,
            'fields': q.fields, 'rows': rows}
    path.write_text(json.dumps(body, separators=(',', ':')).replace('],[', '],\n[') + '\n')
    return body


def load(name, qname):
    return json.loads((EVIDENCE / name / f'{qname}.json').read_text())


def records(frozen):
    """Frozen rows as dicts keyed by field name."""
    return [dict(zip(frozen['fields'], r)) for r in frozen['rows']]


def day(ms):
    """Card transaction dates from 2022 on come back as midnight UTC of the transaction day (checked
    against the live layer on 2026-12-20), so the UTC date is the day the layer shows."""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date().isoformat()


def weekend_and_holidays(year, holidays):
    """Every Saturday, Sunday and listed holiday (MM-DD) in a year, as ISO dates."""
    d, out = date(year, 1, 1), []
    while d.year == year:
        if d.weekday() >= 5 or d.strftime('%m-%d') in holidays:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def dedupe_identical(rows, key_fields, value_fields, min_copies=3):
    """The purchase-order layer repeats one set of orders under each Mayor's sub-office acronym.
    Collapse rows whose values are identical across `min_copies` or more keys into one row whose
    key lists every acronym. Returns (rows, groups_collapsed)."""
    by_val = {}
    for r in rows:
        by_val.setdefault(tuple(r[f] for f in value_fields), []).append(r)
    out, collapsed = [], []
    for val, group in by_val.items():
        if len(group) >= min_copies and any(val):   # skip groups that are all zero
            keep = dict(group[0])
            names = sorted(str(g[k]) for g in group for k in key_fields)
            keep[key_fields[0]] = names[0]
            keep['listed_under'] = names
            out.append(keep)
            collapsed.append(names)
        else:
            out.extend(group)
    return out, collapsed
