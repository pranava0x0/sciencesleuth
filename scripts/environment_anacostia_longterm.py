"""Frozen within-site monitoring test; no tunnel-effect inference.

Run with .venv-kepler/bin/python. Plan: .private/anacostia-longterm-plan.md.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'rawdata/raw/new/environment/anacostia-longterm'
SOURCE = ROOT / 'rawdata/raw/new/environment/anacostia/01649500.parquet'
ZONE = 'America/New_York'
PARAMS = {'00300': 'oxygen', '00010': 'temperature', '00060': 'discharge'}


def prepare():
    d = pq.read_table(SOURCE, filters=[('parameter_code', 'in', list(PARAMS)),
        ('time', '>=', pd.Timestamp('2008-01-01', tz='UTC')),
        ('time', '<', pd.Timestamp('2026-01-01', tz='UTC'))]).to_pandas()
    assert not d.duplicated(['parameter_code', 'time']).any()
    d['numeric'] = pd.to_numeric(d.value, errors='coerce')
    d['localtime'] = d.time.dt.tz_convert(ZONE)
    d['usable'] = (d.approval_status == 'Approved') & d.qualifier.map(
        lambda x: x is None or len(x) == 0) & d.numeric.notna()
    hours = {}; qc = []
    for p, name in PARAMS.items():
        g = d[d.parameter_code == p]
        assert g.unit_of_measure.nunique() == 1
        series = []
        for year in range(2008, 2026):
            a = g[g.localtime.dt.year == year]
            s = a[a.usable].set_index('localtime').numeric.sort_index()
            # Summer cadence is relevant to this analysis; annual modal cadence can
            # be misleading in a year with an instrument transition.
            summer = s[(s.index.month >= 6) & (s.index.month <= 9)]
            counts = summer.resample('h').count()
            expected = int(counts[counts > 0].mode().iloc[0])
            need = int(np.ceil(expected * .75))
            h = s.resample('h').median().where(s.resample('h').count() >= need)
            series.append(h)
            qc.append(dict(parameter=p, name=name, year=year, total=len(a),
                           approved_unflagged=int(a.usable.sum()),
                           summer_expected_per_hour=expected, required_per_hour=need,
                           unit=g.unit_of_measure.iloc[0],
                           time_series_ids=list(a.time_series_id.unique())))
        hours[name] = pd.concat(series)
    h = pd.DataFrame(hours)
    h = h[(h.index.month >= 6) & (h.index.month <= 9)]
    h.to_csv(RAW / 'hourly.csv', index_label='local_time')
    (RAW / 'coverage-qc.json').write_text(json.dumps(qc, indent=2) + '\n')
    return h


def maxrun(values):
    best = current = 0
    for value in values:
        current = current + 1 if value else 0
        best = max(best, current)
    return best


def days(h):
    rows = []
    for date, a in h.groupby(h.index.normalize()):
        row = dict(date=str(date.date()), year=date.year,
                   interval='early' if date.year <= 2016 else 'late',
                   oxygen_hours=int(a.oxygen.notna().sum()),
                   temperature_hours=int(a.temperature.notna().sum()),
                   discharge_hours=int(a.discharge.notna().sum()),
                   temperature_mean=a.temperature.mean(), discharge_mean=a.discharge.mean(),
                   oxygen_mean=a.oxygen.mean(), oxygen_min=a.oxygen.min(),
                   oxygen_max=a.oxygen.max())
        for hour in [10, 12, 14]:
            b = a[a.index.hour == hour].oxygen
            row[f'oxygen_{hour}'] = b.iloc[0] if len(b) else np.nan
        for threshold in [2, 5]:
            # Reindex all 24 hours so a missing hour never joins two runs.
            b = a.oxygen.reindex(pd.date_range(date, periods=24, freq='h'))
            row[f'low_hours_{threshold}'] = int((b < threshold).sum())
            row[f'max_run_{threshold}'] = maxrun(b < threshold)
        rows.append(row)
    return pd.DataFrame(rows)


def summarize(d, threshold=5, hour=12, coverage=24):
    d = d[(d.oxygen_hours >= coverage) & (d.temperature_hours >= 18) &
          (d.discharge_hours >= 18) & d[f'oxygen_{hour}'].notna()].copy()
    d['event'] = d[f'max_run_{threshold}'] >= 2
    d['missed'] = d.event & (d[f'oxygen_{hour}'] >= threshold)
    yearly = d.groupby(['interval', 'year']).agg(eligible=('event', 'size'),
            events=('event', 'sum'), missed=('missed', 'sum'))
    rng = np.random.default_rng(20261221)
    out = []
    for interval in ['early', 'late']:
        a = yearly.loc[interval]
        event_years = int((a.events > 0).sum())
        boot = a.iloc[rng.integers(0, len(a), (10000, len(a))).ravel()]
        numer = boot.missed.to_numpy().reshape(10000, len(a)).sum(axis=1)
        denom = boot.events.to_numpy().reshape(10000, len(a)).sum(axis=1)
        ratios = numer[denom > 0] / denom[denom > 0]
        ci = list(np.quantile(ratios, [.025, .975])) if len(ratios) else [None, None]
        eligible, events, missed = map(int, [a.eligible.sum(), a.events.sum(), a.missed.sum()])
        minimum = events >= 20 and event_years >= 3
        out.append(dict(interval=interval, eligible_days=eligible, event_days=events,
                        event_years=event_years, missed_days=missed,
                        missed_fraction=missed/events if events else None,
                        year_bootstrap_95=ci, minimum_passed=minimum,
                        material_blind_spot_passed=bool(minimum and ci[0] > .25)))
    return out, yearly.reset_index(), d


def episodes(h, threshold=5):
    rows = []; current = []
    previous_time = None; previous_value = None
    left_censored = True
    for time, value in h.oxygen.items():
        continuous = previous_time is not None and time - previous_time == pd.Timedelta(hours=1)
        if current and (not continuous or not np.isfinite(value) or value >= threshold):
            rows.append(dict(start=str(current[0]), end=str(current[-1]),
                hours=len(current), left_censored=left_censored,
                right_censored=not continuous or not np.isfinite(value)))
            current = []
        if np.isfinite(value) and value < threshold:
            if not current:
                left_censored = not continuous or previous_value is None or not np.isfinite(previous_value)
            current.append(time)
        previous_time, previous_value = time, value
    if current:
        rows.append(dict(start=str(current[0]), end=str(current[-1]), hours=len(current),
                         left_censored=left_censored, right_censored=True))
    return pd.DataFrame(rows)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    h = prepare()
    d = days(h)
    primary, yearly, eligible = summarize(d)
    d.to_csv(RAW / 'daily.csv', index=False)
    yearly.to_csv(RAW / 'yearly-primary.csv', index=False)
    sensitivity = []
    for threshold, hour, coverage in [(5,10,24),(5,14,24),(5,12,22),(2,12,24)]:
        out, _, _ = summarize(d, threshold, hour, coverage)
        sensitivity.append(dict(threshold_mg_l=threshold, hour=hour,
                                required_hours=coverage, results=out))
    cuts = eligible.loc[eligible.interval == 'early', 'discharge_mean'].quantile([1/3, 2/3]).to_numpy()
    eligible['flow_bin'] = pd.cut(eligible.discharge_mean, [-np.inf,*cuts,np.inf], labels=['low','middle','high'])
    eligible['temperature_bin'] = (np.floor(eligible.temperature_mean / 5) * 5).astype(int)
    strata = eligible.groupby(['interval','temperature_bin','flow_bin'], observed=True).agg(
        eligible=('event','size'), events=('event','sum'), missed=('missed','sum')).reset_index()
    strata['missed_fraction'] = strata.missed / strata.events.replace(0,np.nan)
    strata.to_csv(RAW / 'stratified-primary.csv', index=False)
    ep = episodes(h)
    ep.to_csv(RAW / 'episodes-below5.csv', index=False)
    result = dict(question='Simulated midday monitoring blind spot at one upstream station',
        site='USGS-01649500', source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        plan_sha256=hashlib.sha256((ROOT/'docs/data/riverdale-analysis-plan.md').read_bytes()).hexdigest(),
        primary=primary, sensitivity=sensitivity, discharge_tercile_cuts_cfs=list(cuts),
        year_bootstrap_replicates=10000, seed=20261221,
        limits=['Single upstream station; no tunnel-effect or tidal-river inference.',
                'Hourly medians simulate sampling; they are not actual grab samples.',
                'Low oxygen threshold 5 mg/L is descriptive, not a regulatory finding.',
                'Year bootstrap reflects between-year variability, not full sensor uncertainty.'])
    (RAW/'result.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
