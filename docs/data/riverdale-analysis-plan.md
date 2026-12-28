# Frozen long-record oxygen test

Frozen 2026-12-19 before examining oxygen values or threshold outcomes. Coverage only has been inspected.

The requested before/after 2018 tunnel comparison is infeasible with the available USGS tidal gauges. Anacostia Park 01651812 operated April–October 2023; its predecessor Bladensburg 01651007 operated July 2021–November 2022. USGS documents relocation in its June 2023 newsletter. Riverdale 01649500 has a continuous approved oxygen record from October 2007, but is upstream of the tunnel and cannot measure its effect.

Alternative narrow question: at Northeast Branch Anacostia River at Riverdale, how often would a fixed midday hourly observation miss a sustained summer low-oxygen episode on the same day, and does that blind spot replicate across independent multi-year intervals?

This is a monitoring-design calculation, not a discovery of diel oxygen cycles. A prior University of Maryland thesis by Mei specifically studied diel chemistry here and describes oxygen cycles. Its field campaigns span only days in fall/winter. The novel calculation sought is the long summer record, sustained-event detection, and later-period replication, not an asserted first observation or causal environmental change.

## Data and frozen method

- Use the already frozen full USGS Parquet file for site 01649500, SHA256 2fb25791c6eb96fc32b0752c196b0267b2ae118d87196154136f01b1c31ed375. Parameters 00300 oxygen mg/L, 00010 water temperature Celsius, 00060 discharge cubic feet/second. Only approved, unqualified numeric values; omit all estimated/equipment/revision flagged values conservatively. No interpolation.
- June 1–September 30, 2008–2025. Early interval 2008–2016; held-out replication 2017–2025. 2026 incomplete summer excluded.
- Convert UTC to America/New_York before aggregation. Hourly medians with at least 75% of expected samples; expected cadence determined separately by year and parameter because sampling changed from 15 to 5 minutes around 2012. Require all 24 valid hourly oxygen observations per eligible day, and valid temperature/discharge at least 18 hours. Sensitivity permits 22 hours, but cannot fill gaps or classify runs across them.
- Primary low-oxygen day: at least two consecutive hourly oxygen medians strictly below 5 mg/L in the local calendar day. This is a descriptive threshold, not a claim of a regulatory violation. Do not call it hypoxia. Secondary threshold 2 mg/L can be described as a separate stricter threshold, without promotion if primary fails.
- Primary missed event: such a day has its noon-to-12:59 hourly median at least 5 mg/L. Sensitivity fixed observations at 10:00 and 14:00. Hourly median is a simulated monitoring observation, not an actual grab sample.
- Report total eligible days, event days, missed counts/fractions, event hours, and within-day maximum consecutive duration. Provide each year separately. Do not count individual hours as independent replicates.
- Minimum for a replicating blind-spot conclusion: at least 20 event days in at least three years in each interval. Otherwise report descriptive coverage and no replication conclusion. A material blind spot requires missed fraction above 25% with a 95% interval above 25% in each interval. Bootstrap complete calendar years within each interval, 10,000 replicates, seed 20261221. Report no nominal individual-hour p-values.
- Temperature/discharge controls: tabulate missed/event fractions in prespecified 5-degree Celsius daily mean bins and early-period discharge terciles; report common strata represented by at least ten event days per interval. This is stratified replication, not proof that temperature or discharge caused the events. No adaptive bin merging. If insufficient, say so.
- Describe episode duration using contiguous hourly runs, broken at any gap and season boundary. Runs touching a data gap are censored lower bounds, not completed episodes. Do not infer duration through missing observations.
- No long-term causal trend claim. Differences across intervals could reflect hydrology, site/sensor changes, or ecology. Single-station result cannot represent tidal Anacostia.

## Source and validation requirements

Primary sources: USGS data and site catalog, USGS 2023 relocation newsletter, official 2018 tunnel announcement, University of Maryland Mei thesis. Cross-check selected event days against USGS daily minimum/mean/max or legacy instantaneous endpoint, preserving same-data/different-representation distinction. Compare hourly aggregation with raw cadence for representative days and check sampling-rate transition. Identify public sensor/revision metadata; unresolved instrument changes limit temporal comparisons.

The nearby-site catalog request timed out after 45 seconds with a partial response. It must be labeled partial and cannot support an exhaustive absence claim.
