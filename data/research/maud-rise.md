# Three days reverse a monthly comparison at Maud Rise

Science Sleuth · 27 December 2026 · [Interactive maps](../../docs/maud-rise.html)

A low-ice patch in the Weddell Sea contained 116 connected grid cells on October 1, 2017 and 92 on November 1 at a 50% ice concentration cutoff. Moving both dates three days earlier gave 99 → 108. Moving both three days later gave 114 → 148. **Both additional comparisons failed our prediction.** The six patches shared 45 cells. The reversal survives starting from the same cell nearest the summit on every date.

## Question and sequence of decisions

The 2017 opening in Antarctic sea ice near Maud Rise is well documented. [NASA’s account](https://science.nasa.gov/earth/earth-observatory/deciphering-the-maud-rise-polynya-145069/) and [the study of its recurrence](https://doi.org/10.1029/2018GL081482) motivated a separate question. How far can we relax a satellite ice cutoff before a low-ice patch connects to the ocean beyond the pack? We measure that separation and test whether a size comparison survives nearby dates. This study neither estimates the total open-water area reported by others nor identifies a physical cause.

1. We checked data terms and inspected the format on May 1, 2023, outside both samples. We then saved the [original plan](maud-rise-plan.md) before opening any study maps. We knew about the 2017 event and earlier 2016 openings.
2. We scored 12 maps and froze [the first receipt](maud-rise.json). Among four 2017 snapshots, October 1 and November 1 were opposite extremes of both size and separation. Selecting them is exploratory.
3. We saved a [follow-up plan](maud-rise-followup.md) before retrieving four additional 2017 dates. The [second receipt](maud-rise-neighbors.json) pins the first receipt and records all six size curves. These nearby dates were held out from selection but share ice conditions with the original dates. Both freezes are local, without independent timestamp verification.
4. After seeing the failed prediction, we checked whether moving the starting cell caused the reversal. That diagnostic reuses the six maps.

## Source, rights and grid

Fetterer, F., Knowles, K., Meier, W. N., Savoie, M., Windnagel, A. K. & Stafford, T. (2025). [Sea Ice Index (G02135, Version 4)](https://doi.org/10.7265/a98x-0f50) [Data Set]. Boulder, Colorado USA. National Snow and Ice Data Center. Southern Hemisphere daily concentration GeoTIFFs, 16 dates specified below, accessed 27 December 2026.

[NSIDC’s citation policy](https://nsidc.org/about/data-use-and-copyright) sets out attribution guidance; the [Sea Ice Index terms](https://nsidc.org/ru/node/429576) require citation as a condition of use. Its [NOAA data instructions](https://nsidc.org/data/user-resources/help-center/how-access-and-download-noaansidc-data) explicitly support direct scripted HTTPS downloads. We retain derived statistics and classified map crops. Original rasters and third-party imagery are excluded. Each receipt gives the exact URL, byte count and SHA-256. The 16 unique study files total 9,669,344 bytes.

The [user guide §3.6.1 and Table 5](https://nsidc.org/sites/default/files/documents/user-guide/g02135-v004-userguide.pdf#page=34) describes the historical passive microwave input and coding. We decoded 316 columns by 332 rows per file, 1,678,592 cells across the study. The values 0 to 1000 give tenths of a percent. We pooled all values through 150 at the same floor because very low concentrations are uncertain. A 15% patch cutoff means the whole square is in that band. We blocked coast and land codes 2530 and 2540. No other codes occurred. The replay stops on missing or unsupported codes.

We used [EPSG:3412](https://epsg.io/3412), the Hughes ellipsoid and 25 km projected spacing. The top left outer corner is at −3950, 4350 km. Rows increase down, columns right. Both start at zero. The [summit reference](https://journals.ametsoc.org/view/journals/clim/31/23/jcli-d-18-0392.1.xml) at 65°S, 2.5°E projects to 119.97, 2747.69 km. Centers at 12.5°W and 17.5°E give geographic comparisons at the same latitude. Their bathymetry, ice and winds can differ. The search circles contain 202, 202 and 204 grid centers from west to east. Projection scale varies, so all area comparisons use unweighted counts. A half-covered cell counts once, just like a cell at the floor.

## First test

For each region, take the lowest maximum concentration in a complete three-by-three ocean square centered within 200 projected km. Break ties by distance, row and column. Call that maximum P. The center is the seed. At any cutoff, the patch is the connected set of cells at or below the cutoff containing the seed, or empty if the seed exceeds the cutoff. This definition can count cells outside the search circle.

Let E be the smallest cutoff connecting the seed by shared sides to any floor cell on the full hemisphere grid border. We start from all eligible border cells and expand in ascending order of the highest concentration encountered. This gives the minimum possible maximum over all chains of neighbors. The enclosure margin is max(0, E − P). It measures how long the square stays isolated as the cutoff rises. A zero margin can occur when the center connects before all nine cells qualify. No measure here describes ice thickness, actual passages or navigability.

Our rule required P at most 50% and margin at least 30 percentage points. The required three or more wins, strict lead in qualifying count and three or more unique margin wins all passed. Each 2017 summit date qualified and led the nine site-year comparisons for that calendar date. None of the 32 comparison records qualified. The smallest control P was 68.4% and the largest control margin was 16.4 points. **P alone produced the same classification.** These are selected, dependent comparisons, not a measured false-positive rate.

| Maud Rise, 2017 | Cells at 50% | P | E | Margin in points | E with a full square along the chain |
|---|---:|---:|---:|---:|---:|
| Sep 15 | 101 | 15% | 79.2% | 64.2 | 81.2% |
| Oct 1 | 116 | 15% | 76.0% | 61.0 | 78.4% |
| Oct 15 | 106 | 15% | 79.2% | 64.2 | 79.6% |
| Nov 1 | 92 | 15% | 84.8% | 69.8 | 86.0% |

The 32 comparisons cover these calendar dates at both flanks in 2017 and all three sites in 2016 and 2018. Comparisons with diagonal neighbors, a three-by-three footprint along the full chain ending one cell inside the border, and a reselected lowest single cell all preserved the four wins and 0/32 control result. The rule is specific to this exercise. It cannot exclude other openings in 2016 or between snapshots.

## Nearby dates

For each pair the predicted later patch had to be both smaller at 50% and harder to connect. Both components had to be nonempty and isolated. All six dates met those eligibility requirements. Only the two shifted pairs count toward the follow-up verdict.

| 31-day pair in 2017 | Later minus earlier cells at 30% | 40% | 50% | 60% | 70% | E, earlier → later |
|---|---:|---:|---:|---:|---:|---|
| Sep 28 → Oct 29 | +17 | +8 | +9 | −4 | −34 | 78.8% → 87.2% |
| Oct 1 → Nov 1, selected | −24 | −19 | −24 | −42 | −106 | 76.0% → 84.8% |
| Oct 4 → Nov 4 | +24 | +30 | +34 | +33 | +48 | 78.0% → 77.6% |

The earlier shift retained greater separation but reversed size. The later shift reversed both. Its 0.4-point decrease in E is small, and the product’s coding precision gives no assurance that such a change is physically meaningful. The sign of the size change in the earlier shift depends even on the cutoff. The seasonal trend, cause and representativeness remain unresolved.

**Fixed-cell diagnostic.** The selected centers range from 22.95 to 124.09 projected km from the summit reference across these six dates. The six connected patches share 14, 28, 45, 68 and 114 cells at 30%, 40%, 50%, 60% and 70% respectively. At each cutoff all six include row 64, column 162, the cell nearest the reference. Starting there must give exactly the same connected components. This does not identify the same water or ice over time.

The maps classify the full field before cropping columns 138–187 and rows 20–83. All five fixed-cutoff patches fit entirely inside this view. The two other frames per date show E minus 0.1 point and E. Some patches extend outside the crop just before connection. Those labels use full-grid counts. Once connected, the patch joins the outer component and we stop displaying a patch count.

## Replay and checks

From the root with Python 3.9 or later, run the following.

```sh
python3 -B scripts/maud_rise.py
python3 -B scripts/test_maud_rise.py
python3 -B scripts/maud_rise.py --live
```

[Code](../../scripts/maud_rise.py) · [Offline tests](../../scripts/test_maud_rise.py) · [Derived frames](../../docs/maud-rise.js)

Offline replay checks plan and receipt hashes, recomputes decisions and intersections, and checks the frame hash. Tests compare the flood algorithm to independent set expansion on synthetic grids and recount the cropped fixed-cutoff components. Source verification requires the live command, which rebuilds all 16 receipts and 42 frames and rejects drift.

During preparation we retrieved the maps again and matched all receipts. A second reader using libtiff agreed on every raster sample. It reads pixels while our reader checks the geographic tags. Starting separately from each selected cell, a breadth-first search found an exterior connection at E and none at E minus one stored unit for all 192 site, date and method combinations, including the extra dates. This checks computation against the same product. It gives no independent satellite or field validation.
