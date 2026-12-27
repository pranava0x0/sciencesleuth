# Can a river wave locate a streamgage?

Science Sleuth · 27 December 2026. Local plan without independent timestamp. No study discharge values retrieved. I know the mapped river miles and the USGS account of multi-day discharge waves. I checked the API format on an unrelated hour in February 2023 and the availability of gauge records. This is a historical test of a simple physical assumption, with known geography.

## Prediction

If the same variation in flow propagates at roughly uniform speed, its travel time to an intermediate gauge divided by travel time to the last gauge should give the fraction of river distance traveled. Use U.S. Geological Survey discharge (00060) at Lees Ferry (09380000, A), near Grand Canyon (09402500, B), and above Diamond Creek (09404200, C). Use only A at mile 0 and C at mile 225 to scale. Do not constrain lag signs, order, or estimates to plausible locations. Grade against B at mile 87 only after estimation. These rounded references are from the USGS 2026 river survey. No calibration. Measure a discharge pattern, not the velocity of water.

Use January and June 1–28 inclusive UTC in 2019 and 2024. The two seasons offer different operating conditions before the usual late summer storms, and two years five years apart test transfer. No substitute windows. All four are scored. Two 28-day windows per year, twelve station requests. No tuning between years.

## Rules

Use approved, unqualified, numeric readings in ft³/s at exact quarter hours only. Drop duplicate, absent, flagged, nonpositive or unusable samples, preserving slots. Verify series and units. Require at least 95% of slots at each station per window. For each station form the change from three hours earlier. Subtract its average change at that same quarter-hour of the UTC day over all 28 days (at least 20 valid changes for a clock bin). This is an offline alignment measure using the window, not a real-time forecast.

For AB, AC and BC independently, compute Pearson correlation of earlier-listed station samples at t with later-listed station samples at t + lag, for all 577 lags from −72 to +72 hours inclusive in 15-minute steps. Use days 5 through 24 inclusive for t. Keep identical valid t across all lags within a pair and across both the adjusted change and raw flow methods. Require at least 14 days' worth (1,344) of those 1,920 anchors per pair. If any coverage gate fails or a series is constant, report it and withhold the overall verdict. No interpolation. Keep tied maxima as inconclusive, no tie breaks. Repeat using raw discharge as a comparison.

For the primary adjusted change, require in each window all three peaks unique, positive in lag, interior to the search, at least 0.50 correlation, and strictly better by at least 0.05 than the strongest nonpositive lag and than each one-day shift of the peak inside the search. Require |lag AB + lag BC − lag AC| ≤ 2 hours. Estimate mile = 225 × lag AB / lag AC. An AC lag of zero fails and has no estimate. Predict absolute error ≤10 miles. Each window needs all these conditions. The main test requires all four windows to pass. Separately state whether the estimate beats the midpoint guess of 112.5 miles. Do not rescue failures with the raw comparison.

## Checks and limits

Report nearby ambiguity as minimum and maximum lags within 0.01 of peak correlation. As a stability check, omit each of four consecutive 5-day blocks of anchor times separately. Retain the full-window clock means, recompute maxima and location. Report the range and failures. Do not call this a confidence interval. Also report whether the highest-mean-flow window at A has shorter AC delay than the lowest. Only four windows. Tributary inflows, wave reshaping, changing channel geometry and rating curves can all affect these estimates. No operational or navigation use. No claims about dam intent. Preserve hashes and derived results only.
