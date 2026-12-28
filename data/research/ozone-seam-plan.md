# Can Antarctic ozone values reveal the date boundary on a satellite map?

Science Sleuth · 27 December 2026 · Local plan, no independent timestamp

Before seeing any grid values I read NASA Ozone Watch's data description, the Nimbus-7 grid documentation and the two directory listings. The description explicitly predicts a discontinuity at 180°. This is a known target. The test is whether its location and time direction are recoverable from ozone alone, with 287 competing boundaries.

Take Nimbus-7 Total Ozone Mapping Spectrometer daily Level 3 files for October 10–17 inclusive in 1987 and 1992. These are two Antarctic spring weeks of transitions five years apart within one instrument record. Use all 20 latitude centers 60.5° to 79.5° S, avoiding the innermost polar cap. Retain the same dates and band even if the check fails. No other outcomes or windows for selection.

Each boundary has an immediately west column W and immediately east column E, wrapping around the 288-column grid. At 180°, W is 179.375° E and E is 179.375° W. Near local noon, E should be late in universal day d, W early on d+1. Test the following three absolute differences in Dobson units on the same cells. For each of seven consecutive day pairs use a latitude only if all four values are positive. Zero means missing. No filling.

* Same date S is the average of |W(d) − E(d)| and |W(d+1) − E(d+1)|.
* Forward F is |E(d) − W(d+1)|.
* Reverse R is |W(d) − E(d+1)|.

Average each quantity over retained latitudes within transition, then average equally over eligible transitions. Require at least 12 common latitudes per transition and at least five eligible transitions per boundary. Report missing support. Score a boundary by S minus F. Rank all eligible boundaries by that score, largest first. Preserve negative scores. The scan uses cyclic column order alone. Compare its winner with the known wrap only after scoring. A tie for first does not pass.

For a year to pass require at least 260 eligible boundaries, the exact wrap uniquely first, F lower than both S and R at that wrap in the year average and on a strict majority of its eligible transitions. Require both years separately. Record margins and all daily scores. As a sensitivity only, drop one eligible transition at a time at the wrap and report how often its mean improvement stays positive. Adjacent transitions, latitudes and columns share information. No significance or sample independence claim. Gridded maps alone cannot determine overpass times or separate atmospheric changes from processing.
