# Can the two outer edges put eight undated ozone maps back in order?

Science Sleuth · 27 December 2026 · Follow-up after the boundary scan

The October 1987 and 1992 results were known. NASA documents the date boundary. For two further spring windows, 10–17 October 1984 and 1990, I checked only that the files were listed. I chose the same dates and satellite in two other years spanning six years. This plan precedes retrieval of their values. No independent timestamp.

For each year mix the eight maps in day order 15, 11, 17, 13, 10, 16, 12, 14 (A through H). Keep the answer key outside the solver. Provide only the two numeric columns on either side of a candidate boundary in the same 20-latitude band as the first test. For a proposed link i to j compare E(i) with W(j), where at the 180° wrap E is the first and W the last file column. Use mean absolute difference in Dobson units on positive paired values. Require at least 12 rows for each of the 56 ordered pairs or omit the entire boundary. No filling.

Score every one of the 40,320 orders by the sum of its seven link costs, using every map once. No link from the last map back to the first. No start, end, date, sorted directory position or other hint in the optimizer. Ties for the minimum fail. Report the best and second costs, winning order, correct directed adjacencies out of seven, and rank and tie count of the real order. Repeat at every other boundary as controls. Also check whether reversing the link direction reverses a unique winner (a symmetry check only).

Require each year's 180° result to recover the entire true order uniquely, at least 260 eligible controls, and fewer than 5% of eligible control boundaries to recover the entire true order uniquely. Both years must pass. Control cuts share map data. These fractions are descriptive, not p-values. Preserve all misses. This is a simulated loss of labels on contiguous maps with known orientation, not a general dating method.
