# Can two forests tell us when rings went missing in a third?

Science Sleuth · 27 December 2026 · [Interactive results](../../docs/ring-gaps.html) · [Local plan](ring-gaps-plan.md) · [Frozen picks](ring-gaps-picks.json) · [Counts and hashes](../../docs/data/ring-gaps.json)

The combined rule identified the unique peak in five of ten El Malpais decades, exactly the required minimum. It missed the two years with the most zero-width entries. **A single predictor tied the combined rule on peak years and captured nearly twice as many zero entries.** Neither the one-site comparison nor the weather follow-up replaces the original rule.

## What the test measured

Crossdating already uses shared growth patterns. This is a retrospective comparison of separately collected series with known calendar years. We chose overlapping collections cataloged under the same species code. The two predictor forests supplied no El Malpais measurements. Historical dating practice may itself have used regional information. The experiment cannot establish independent dating, local drought severity or a previously unknown ecological mechanism.

The local plan preceded inspection of widths. We recorded site ranks and selections before retrieving El Malpais widths. The prediction file’s SHA-256 is `c5cbbcbd9bc0126f144f78b071433ab1570077096ca531c2125555a892147dbf`. No independent timestamp. A separate [weather plan](ring-gaps-gauge.md) followed the ring results and preceded inspection of station values.

Within each decade, use complete series only. For each predictor, rank each series’ ten widths, average ties and take the median rank across series in each year. Choose the earliest minimum of the two site medians averaged equally. Use at least five complete series per predictor and 20 at the target. All decades qualified. Zeros count as coded local absences. A hit requires at least two zeros in the selected year and strictly more than in any other year in that decade. The same series can contribute to several decades and more than one series can come from the same tree.

| Decade | Sandia / Catalina series | El Malpais series | Pick | Zeros at pick | Year with most zeros (count) |
|---|---:|---:|---:|---:|---|
| 1800s | 5 / 20 | 110 | 1805 | 0 | 1806 (20) |
| 1810s | 6 / 20 | 110 | 1819 | 2 | 1818 (6) |
| 1820s | 12 / 20 | 107 | 1822 | 5 | 1829 (12) |
| 1830s | 12 / 20 | 108 | 1836 | 0 | None |
| 1840s | 17 / 20 | 107 | 1842 | 0 | 1847 (7) |
| 1850s | 20 / 21 | 105 | 1851 | 0 | None |
| 1860s | 19 / 21 | 104 | 1863 | 0 | None |
| 1870s | 19 / 21 | 101 | 1873 | 0 | None |
| 1880s | 19 / 21 | 96 | 1880 | 12 | 1880 (12) |
| 1890s | 19 / 21 | 89 | 1893 | 0 | 1899 (4) |
| 1900s | 18 / 21 | 90 | 1904 | 21 | 1904 (21) |
| 1910s | 19 / 21 | 91 | 1918 | 2 | 1918 (2) |
| 1920s | 19 / 21 | 90 | 1925 | 2 | 1925 (2) |
| 1930s | 19 / 21 | 88 | 1934 | 0 | 1938 (1, below minimum) |
| 1940s | 19 / 21 | 85 | 1946 | 2 | 1946 (2) |
| 1950s | 18 / 21 | 70 | 1956 | 0 | 1951 (40) |

### Planned test and controls

The 1860–1959 test included 9,040 series-year measurements after complete-decade selection. It cleared the numeric criteria. Ten eligible decades exceeded the minimum eight. The five hits met the half-decade requirement. The mean selected zero fraction was 4.261% compared with 1.433% for the mean of the nine alternatives, a 2.97-fold contrast with equal weight per decade. Shifting the chosen year forward by zero through nine positions, wrapping within the decade, gave **5, 0, 0, 0, 0, 1, 1, 0, 0, 0** hits. These controls share data. They are not independent trials or a significance test.

| Rule | Exact peaks | Zero entries captured | Mean picked / other fractions |
|---|---:|---:|---:|
| Combined | 5/10 | 39/135 | 4.261% / 1.433% |
| Exclude predictor series with any zero | 5/10 | 39/135 | 4.261% / 1.433% |
| Sandia Crest alone | 5/10 | 77/135 | 9.753% / 0.823% |
| Santa Catalina alone | 2/10 | 23/135 | 2.556% / 1.623% |
| Widest combined rank | 0/10 | 0/135 | 0% / 1.906% |
| Combined, earlier 1800–1859 comparison | 0/6 | 7/54 | 1.082% / 0.800% |

The number of zero entries captured is an additional descriptive measure, weighted toward years with many recorded absences. Sandia alone gained 40 in 1951 but lost two in 1925 relative to the combined rule. El Malpais had another 30 in 1959. The 1946 and 1948 combined ranks tied at 3.0. Switching to the later year after the fact would give four hits. At 1904 the winner led 1900 by just one entry. No evidence here establishes which predictor will transfer best to other sites.

## Archive checks and limitations

[NOAA’s guidance](https://www.ncei.noaa.gov/pub/data/paleo/templates/contributing-itrdb.pdf#page=1) distinguishes zero-width rings from unmeasured values. A missing ring can be local to a sampling point. We did not inspect physical cores. We decoded the Tucson files in their stated precision and compared with NOAA’s tabular millimeters as integer micrometers. The table and Tucson file are alternate representations, never independent observations.

- The two target formats agreed on all 15,702 represented entries in 1800–1959, including 192 zeros before the complete-decade requirement. The Arizona files agreed on 3,314 entries.
- At Sandia Crest, 8 of 2,701 positions had −999 in Tucson and 0 in the table. These occurred in 1844, 1847–49, 1861, 1900 and 1955–56. Our nonnegative requirement excluded affected series for those decades. The table version retained them. No interpretation of −999 as a physical absence is needed. Coverage changed in four decades, median ranks changed in three and **no winning year changed** for any planned selection. Thus the decisions reconcile, although a claim that the complete rankings agree would fail. The replay stops on unexpected disagreements or disputed selections.
- The Sandia Tucson header uses the common name bigcone Douglas-fir alongside PSME. The tabular metadata give *Pseudotsuga menziesii*. The [Forest Service](https://research.fs.usda.gov/feis/species-reviews/psemac) identifies bigcone Douglas-fir as *Pseudotsuga macrocarpa*. The archive discrepancy is unresolved. We used collection identity, without inferring botanical identity or correcting records. Both New Mexico tabular headers also point to a Mexico directory. We used the U.S. archive paths linked below and checked collection IDs and widths. The Arizona Tucson header lists 1526–1968, whereas the tabular years run 1538–1965. Our comparison only covers the stated subset.

## Independent precipitation check

The El Morro National Monument gauge is a separate observation source. The follow-up asked whether preceding October–March precipitation was lower in both 1951 and 1959 than in 1956. The 1959 total was 66.9 mm against 119.1 mm in 1956. **No verdict** because January 1–2, 12–13 and 30–31 of 1951 are missing. The summer control runs the other way. All ten 1950s summers are complete, and 1956 had the lowest July–September total, 70.9 mm. Gauge totals cannot establish moisture at a particular tree.

Totals in mm, with rank from driest among complete seasons across 1940–1959 in parentheses. Brackets give counts of missing days and days flagged presumed zero. We rejected either and any quality flag, accepted traces reported as zero and did not substitute multiday amounts. Nine cool seasons and eleven summers qualified.

| Ring year | October–March | July–September |
|---|---:|---:|
| 1940 | — [0, 91] | — [0, 27] |
| 1941 | — [1, 77] | — [1, 9] |
| 1942 | — [31, 105] | — [0, 65] |
| 1943 | — [1, 147] | — [0, 54] |
| 1944 | — [3, 132] | — [0, 65] |
| 1945 | — [0, 118] | — [0, 55] |
| 1946 | — [0, 150] | — [0, 51] |
| 1947 | — [30, 135] | — [0, 19] |
| 1948 | 178.7 (9) | — [7, 0] |
| 1949 | — [16, 0] | 115.2 (3) |
| 1950 | 114.7 (5) | 123.5 (6) |
| 1951 | — [6, 0] | 115.3 (4) |
| 1952 | — [2, 0] | 146.4 (7) |
| 1953 | 111.6 (4) | 102.4 (2) |
| 1954 | 110.8 (3) | 207.3 (11) |
| 1955 | 82.3 (2) | 190.9 (10) |
| 1956 | 119.1 (7) | 70.9 (1) |
| 1957 | 116.8 (6) | 147.3 (8) |
| 1958 | 162.2 (8) | 119.2 (5) |
| 1959 | 66.9 (1) | 148.0 (9) |

## Source credit and replay

Accessed 27 December 2026. We checked the dataset use constraints and citation instructions before retrieving measurements. The [NOAA archive](https://www.ncei.noaa.gov/products/paleoclimatology/contributing-data) supports research reuse with attribution. We make no blanket rights claim for contributed materials. Only derived counts, ranks, hashes and checks are included. The tree-ring files are NOAA/WDS Paleoclimatology, International Tree-Ring Data Bank, NOAA National Centers for Environmental Information. Subset for each is raw total widths, 1800–1959 CE. No separate article was listed in the publication fields of these tabular files.

- Briffa, K. R. and Schweingruber, F. H. (2002-07-31), [Sandia Crest, PSME, NM571](https://www.ncei.noaa.gov/access/paleo-search/study/2849), [dataset DOI](https://doi.org/10.25921/k4q1-gh21).
- Harlan, T. P. (2002-04-26), [Santa Catalina Mountains High, PSME, AZ501](https://www.ncei.noaa.gov/access/paleo-search/study/3479), [dataset DOI](https://doi.org/10.25921/1e1k-xw71).
- Grissino-Mayer, H. D. (2002-04-26), [El Malpais National Monument, PSME, NM572](https://www.ncei.noaa.gov/access/paleo-search/study/3426), [dataset DOI](https://doi.org/10.25921/ct0t-bq88).
- Menne, M. J. et al. (2012), [Global Historical Climatology Network – Daily, version 3](https://doi.org/10.7289/V5D21VHZ), NOAA National Climatic Data Center, [USC00292785](https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/USC00292785.dly), PRCP 1939–1959. [Format and flags](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt) and [Menne et al., 2012, An Overview of the Global Historical Climatology Network-Daily Database](https://doi.org/10.1175/JTECH-D-11-00103.1).

Use `python3 -B scripts/ring_gaps.py` for a recount from the saved ranks and zero totals, and `python3 -B scripts/test_ring_gaps.py` for regressions. The `--live` option on the analysis script retrieves six files from the [U.S. measurement directory](https://www.ncei.noaa.gov/pub/data/paleo/treering/measurements/northamerica/usa/) totaling 2,695,191 bytes plus the 1,842,480-byte station file in memory. See the receipt for filenames and SHA-256 values. A changed full gauge file is reported and accepted only if the pinned 1939–1959 precipitation lines still match. Offline evidence cannot validate original bytes.

A separate CSV and whitespace reader with SciPy average ranks reproduced all 16 decades’ picks, target counts and the ten shifted scores. A separate date-indexed gauge parse reproduced all 40 totals or exclusions. Those checks used the same source files.
