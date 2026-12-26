# Two local holdouts, 26 December 2026

Starting commit f96cd01. Record and hash this plan before fetching the test images or 2026 scene classification blocks. Local precommitment only. The investigator saw Met object metadata, catalog availability (17 matching tile items in January–February 2026), older results and the existing map counts. No public registration. Do not replace failed objects or dates.

## Piranesi etchings

Met objects 337060, 337725, 362463, 362794, 362795, 362796, 362798 and 362799. Eight same-series architectural prints with similar motifs, excluding the title leaf. Check public-domain flags and disjoint object IDs, accessions, image URLs and file hashes against all 30 earlier prints and each other. Stop if incomplete. No reconstructed pages or image redistribution.

Cut web-large grayscale scans at rounded native twelfths before resizing. Withhold strips 3 and 5, indexed from zero, leaving strip 4 isolated. Resize each retained piece independently to 48 × 384 (Lanczos), remove two columns from each side. Two paired conditions:

* Even, full height and upright. The matcher still has no orientation labels.
* Uneven, trim 0 to 16 rows independently at top and bottom in even increments. Half-turn some pieces. SHA-256 of ASCII "pier/OBJECT/INDEX" supplies byte 0 and 1 modulo 9 times two for trims, then byte 2 modulo two for the 180° rotation. No deskew or arbitrary-angle claim.

Only anonymous pixel arrays reach the scorer. Compare both long sides of every pair of distinct pieces, without self-pairs. Read the right edge downward and left upward. Reverse the opposing trace. There are 160 sides, 12,640 unordered candidate joins and 56 possible true joins per condition. Count each physical seam once irrespective of global orientation. Benchmark all 12,584 incorrect candidates, including same-print decoys. Preserve every cost and the grading key separately.

Primary cost is mean absolute difference of facing edge-column intensities over the central 300 rows of each trace against the other displaced by −16 through +16 rows. Average both anchored costs at each offset (same signed displacement on the two native traces before reversing the comparison). Minimize, first offset in ascending order on ties. Control uses offset zero. Accept only a unique reciprocal best below 0.8 times the next-best cost at both ends. Veto if either facing side has 95th minus 5th grayscale percentile ≤20 over its outer four columns. Reject all joins in cycles, including double links. No second choices. Report ordinary reciprocal results before margin and veto too. Success requires at least 28 of 56 and zero false joins in BOTH conditions. Require strictly more correct uneven joins than zero offset with no extra errors for a search benefit. Count missed seams and errors by sheet. Stop regardless of outcome.

## Can repeat coverage persist into an unseen summer?

Use every Earth Search Sentinel-2 L2A item on tile 21EUL from 1 January through 28 February 2026 UTC intersecting the broad box 59.8–59.3° W, 62.5–62.2° S. Compare with those calendar dates from the saved 2025 inventory (wider audit found no additional 2025 scene). Require complete catalogs and all target blocks. Same native 512 × 512 grid and same five previous reference placements. Preserve scene IDs, dates, baselines, block hashes and packed eligibility. Collapse multiple scenes per UTC day by union of classes 4 and 5. Missing dates are not clear or negative observations.

Primary denominator is the fixed 2,735 cells with ≥1 mapped center above 0.2 on 6 February 2023 in the published WorldView-2 index layer. Count cells with two qualifying dates in each summer and the worst result after deleting any single day in either summer. Require at least 100 remaining in the worst case. Also report individual years, retention among 2025 repeats, ≥3 dates, 3 × 3 all-eligible neighborhoods on each day, and four one-cell cardinal reference shifts. A failed gate stops any proposed paired spectral comparison. Passing would not validate vegetation inference.

Secondary test: do cells with ≥10 mapped centers differ from those with 1–9 in 2026 repeat eligibility? Compare the crude percentage-point difference and equal-weight mean within 200 m squares anchored to the block northwest, requiring at least two cells of each type per square. Report unmatched exclusions and range dropping one matched square. Require ≥10 such squares and a consistent sign under deletion for a directional observation. No independence assumption or causal conclusion. The squares control location approximately, not rock, terrain, coast, snow or changes in processing. No absence inference or trend.
