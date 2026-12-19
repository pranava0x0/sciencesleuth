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
# The $10,000 single-purchase limit took effect around 29 Oct 2025; $5,000 applied before.
LIMIT_CHANGE = '2025-10-29'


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
    request order; expression groups come back under server-made names, so use position."""
    rows = []
    for feat in features:
        vals = list(feat['attributes'].values())
        rows.append(vals[:len(q.fields)])
    return rows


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
        got = rows_from_features(q, data.get('features', []))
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
    """Card transaction dates are stored as midnight UTC of the posting day."""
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
        if len(group) >= min_copies and val[-1]:
            keep = dict(group[0])
            names = sorted(str(g[k]) for g in group for k in key_fields)
            keep[key_fields[0]] = names[0]
            keep['listed_under'] = names
            out.append(keep)
            collapsed.append(names)
        else:
            out.extend(group)
    return out, collapsed
