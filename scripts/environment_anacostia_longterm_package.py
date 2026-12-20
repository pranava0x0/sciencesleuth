"""Create the compact public evidence bundle; parent integrates the webpage."""
from pathlib import Path
import hashlib
import json
import shutil
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'rawdata/raw/new/environment/anacostia-longterm'
r=json.loads((RAW/'result.json').read_text())
v=json.loads((RAW/'validation-result.json').read_text())
m=json.loads((RAW/'manifest.json').read_text())
years=pd.read_csv(RAW/'yearly-primary.csv').to_dict('records')
events=pd.read_csv(RAW/'native-event-validation.csv').to_dict('records')
bundle=dict(
 title='When a noon observation misses low oxygen at Riverdale',
 site=dict(id='USGS-01649500',name='Northeast Branch Anacostia River at Riverdale, Maryland',
           latitude=38.96025,longitude=-76.9259722222,position='Upstream tributary, not the tidal Anacostia mainstem in Washington, DC'),
 status='Replicated descriptive monitoring test; not a new discovery of daily oxygen cycles',
 primary=r['primary'], yearly=years,
 methods=dict(season='June 1 through September 30, 2008–2025',
   exclusion_2026='The frozen continuous Parquet file ends July 21, 2026 at 06:35 UTC. Summer 2026 is incomplete in this acquired file, despite the December 2026 research date.',
   early='2008–2016',held_out='2017–2025',
   observations='Only USGS Approved, unqualified numeric readings; no interpolation.',
   hourly='Median of at least 75% of the expected samples. Summer modal cadence by year: four/hour in 2008–2011 and twelve/hour from 2012 onward for oxygen.',
   day='All 24 hourly oxygen bins must be available; temperature and discharge each need at least 18 hourly bins.',
   event='At least two consecutive hourly medians strictly below 5 mg/L within one civil calendar day. This does not require every instantaneous reading to stay below 5 for two full hours.',
   simulated_observation='Median of readings from 12:00 through 12:59 local civil time; all study dates use EDT (UTC−4). A miss means this median is at least 5 mg/L on an event day.',
   threshold='5 mg/L is used as a descriptive analysis threshold. It equals Maryland’s general dissolved-oxygen criterion (not less than 5 mg/L at any time, COMAR 26.08.02.03-3A(2)); this analysis is not a compliance assessment or a finding of a violation.',
   uncertainty='Resample whole years within each interval, 10,000 replicates. The 100–100% early empirical bootstrap interval is degenerate because every observed event was missed; it is not certainty about future monitoring.',
   gate='At least 20 event days in at least three years in each interval; both intervals pass. No temperature/flow stratum reaches the separate preset ten-event minimum in both intervals.'),
 validation=dict(independent_grouping='Python standard-library grouping/median independently reproduced all primary counts.',
   official_daily=v['official_daily_fixed_EST_inclusive_comparison'],
   official_event_confirmation=v['primary_events_official_daily_confirmation'],
   API_check=v['continuous_API_cross_representation'],
   equal_cadence=v['equal_15_minute_grid_sensitivity']),
 threshold_sensitivity=v['independent_primary_and_threshold_sensitivity'],
 sensitivity_timing=r['sensitivity'],
 limits=[
  'This compares observations on the same days. It does not estimate the tunnel effect, an adjusted ecological trend, or the prevalence of low oxygen on all days.',
  'No temperature/discharge stratum meets the frozen event-count requirement in both periods. The increase in raw counts must not be described as controlled worsening.',
  'USGS metadata lists suppression below 3.5 mg/L from October 2016 to November 2018, changed to below zero afterward; a suppression threshold above 18 mg/L is also listed. Complete-case selection can omit days with extremes.',
  'USGS station history describes a January 2012 gage-location change. Detailed sensor-replacement history is unresolved.',
  'The simulated hourly observation is not an actual grab sample. Native longest continuous below-threshold runs are shorter than two hours on 15 of the 107 selected days.',
  'The official daily minimum uses an empirically reconciled fixed-EST, inclusive-endpoint window; the primary monitoring calculation intentionally uses civil EDT days and noon.',
  'Thresholds 4 and 6 mg/L and equal 15-minute subsampling were specified after the primary results as descriptive validation checks.',
  'These are multiple representations of the same USGS sensor record, not independent instruments.',
  'Three summers supply 83 of the 87 later-period event days: 2019 (22), 2023 (16) and 2024 (45). Five of the nine later summers had zero or one.',
  'Summer 2024 supplies 45 of the 87 later-period event days. Both summer 2024 field checks differed from the simultaneous sensor reading by 1 mg/L or more (4 June: field median 9.1, sensor 7.7; 31 July: field median 7.7, sensor 8.7), and 4 June 2024 is itself an event day. See riverdale-field-profiles.json.'
 ],
 novelty=dict(prior_work='Kevin Mei, Diurnal variations in urban stream chemistry, University of Maryland GEOL394 thesis, April 26, 2018, already describes diel oxygen behavior at this station.',
   source='https://www.geol.umd.edu/undergraduate/paper/mei.pdf',
   scope='The result here quantifies the monitoring consequence over eighteen summers. The literature check is bounded and does not establish priority.'),
 sources=m['sources'],
 source_pages=[
  'https://waterdata.usgs.gov/monitoring-location/USGS-01649500/',
  'https://waterdata.usgs.gov/nwis/annual/?format=sites_selection_links&referred_module=sw&site_no=01649500',
  'https://www.usgs.gov/centers/md-de-dc-water/news/flow-usgs-md-de-dc-water-science-center-newsletter-summer-2023'],
 evidence_files=dict(raw_directory=str(RAW.relative_to(ROOT)),
   primary='result.json',validation='validation-result.json',events='native-event-validation.csv',
   daily='daily.csv',hourly='hourly.csv',clock_plot='docs/assets/anacostia-oxygen-monitoring.png'),
 scripts=['scripts/environment_oxygen_parent_verify.py','scripts/environment_oxygen_site_figure.py','scripts/environment_anacostia_longterm_fetch.py','scripts/environment_anacostia_longterm.py',
          'scripts/environment_anacostia_longterm_validate.py','scripts/environment_anacostia_longterm_plot.py',
          'scripts/environment_anacostia_longterm_package.py'],
 plan_sha256=r['plan_sha256'],events=events)
parent_check=RAW/'parent-verification.json'
if parent_check.exists():bundle['validation']['parent_raw_recomputation']=json.loads(parent_check.read_text())
(ROOT/'docs/data/anacostia-oxygen-monitoring.json').write_text(json.dumps(bundle,indent=2,allow_nan=False)+'\n')
shutil.copyfile(RAW/'oxygen-monitoring-blind-spot.png',ROOT/'docs/assets/anacostia-oxygen-monitoring.png')
print('Packaged public JSON and plot; no webpage edits.')
