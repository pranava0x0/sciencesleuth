# Cape Bird and the failed Franklin Island comparison

Science Sleuth · 26 December 2026 · base 0f85d90

**The 1956 text and its printed positions disagree.** The Mount Bird entry uses the phrase “about 7 mi. S. of Cape Bird”. The [unit convention on printed page 8](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=18) makes these nautical miles. The printed points imply 17.04 nautical miles at an initial bearing of 114.85° from the cape. No survey or editorial cause has been established.

## What was fixed before comparison

The initial question came from a note on [Davey’s 2004 Ross Sea map, sheet 16](https://transfer.data.aad.gov.au/aadc-maps/public/new_zealand/GPM_16_fred_Ross.pdf) describing an approximately eight-kilometer southeast replot of Franklin Island. The note and some New Zealand snippets were already known. The local plan fixed the headland, control, geometry and thresholds before both historical pairs were collected. There is no independently timestamped registration. All six supplied discovery files matched their local hashes, and the original calculation reproduced its saved output. The [public receipt](cape-bird.json) carries the numerical inputs, source locators and relevant hashes.

We took the first point in each pair from the 1956 US edition and the second from the New Zealand component of the SCAR Composite Gazetteer of Antarctica. The original Bernacchi Head input was SCAR New Zealand record 112783 at 76°08′ S, 168°20′ E. The 1956 entry gives about 76°09′ S, 168°20′ E. The records do not specify two matched survey dates. Both tests failed.

| Name point | Fixed prediction | Calculated difference |
| --- | --- | --- |
| [Bernacchi Head](https://data.aad.gov.au/aadc/gaz/display_name.cfm?gaz_id=112783), Franklin Island | 6–10 km inclusive, bearing strictly between 90° and 180° | 1.8533 km north |
| [Cape Bird](https://data.aad.gov.au/aadc/gaz/display_name.cfm?gaz_id=112797), Ross Island | Less than 3 km | 27.4536 km at 98.295° |

The prior map sheet behind the Franklin replot was not identified. Comparing one approximate name point cannot confirm or refute that island-scale revision. The earlier [1956 headland entry](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=68) is on printed page 58. The [1989 entry](https://pubs.usgs.gov/msb/7000091/report.pdf#page=25) is on printed page 11. We checked both pages visually. The 1989 list gives Cape Bernacchi as a historical variant for Franklin Island’s Bernacchi Head, alongside a separate Bernacchi, Cape entry. The 1956 text identifies that second feature on the coast of Victoria Land and explains the choice of “Head” for Franklin Island to avoid duplication.

The original SCAR New Zealand name points were corroborated by indexed extracts, while direct links were unavailable during this pass. The US component values are earlier transcriptions. Agreement with the fourth US edition may reflect shared sources. Credit to the Australian Antarctic Data Centre and national contributors for the [SCAR records](https://data.aad.gov.au/aadc/gaz/), reformatted with calculated comparisons under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Separate check against the national amendment

The [New Zealand Geographic Board’s March 6, 2026 notice](https://www.linz.govt.nz/our-work/new-zealand-geographic-board/recent-place-name-decisions/nzgb-notices-march-2026), “Amendments to official Antarctic geographic names,” lists Bernacchi Head under Schedule 14. This schedule amends the May 11, 2012 notice of valid Antarctic names (No. 53, page 1477). The indexed official row gives signed decimal latitude and longitude of −76.17949 and 168.39024. The direct page did not reopen during this check. March 6 is the gazette date, not a survey date.

Using the same 1956 origin and spherical calculation gives **3.6114 km southeast at 155.26°**. This meets the direction rule and misses the 6 km lower distance bound. It is an exploratory comparison, separate from the original SCAR result. It does not date any change to the SCAR record or identify the baseline map used in the Franklin Island replot.

## Reading the editions

An earlier review could retrieve indexed text but could not inspect the page images. Subsequent inspection of both official scans resolves the digit and the folio. The PDF hashes and byte counts in the receipt come from the earlier full-source verification. The original review checked the two retained page render hashes, read those images and used selective page reads for additional context. The image hashes refer to those particular renderings. No original binary or render is bundled.

- [January 1956 revised Gazetteer 14, PDF page 71, printed page 61](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=71). The left column prints 165°35′ E for Cape Bird and 166°45′ E for Mount Bird immediately below. The digit is on the printed page. No row shift or recognition discrepancy explains it. The [introductory unit convention](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=18) uses nautical miles. The [front corrections on PDF pages 5–7](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=5) do not list either entry.
- **In print by April 1981.** The [title page](https://archive.org/download/GeographicNamesOfTheAntarctic/page/n0.jpg) identifies Fred G. Alberts, *Geographic Names of the Antarctic*, April 1981, NSF 81-5. The [library record](https://catalog.freelibrary.org/Record/387895) corroborates the edition. On [printed page 76](https://archive.org/download/GeographicNamesOfTheAntarctic/page/n154.jpg), right column, Bird, Cape reads 77°10′ S, 166°41′ E and Bird, Mount immediately below reads 77°17′ S, 166°43′ E. These give 7.02 nautical miles. We located the page with searchable text and read both lines visually. The [Internet Archive viewer](https://archive.org/details/GeographicNamesOfTheAntarctic/page/n154/mode/1up) numbers this leaf n154. The title page credits the University of Minnesota Libraries scan to October 2008. The receipt hashes the two JPEG responses, which the archive may regenerate. This establishes neither first appearance nor a survey date.
- [1989 fourth edition, PDF page 26, printed page 12](https://pubs.usgs.gov/msb/7000091/report.pdf#page=26). The two adjacent rows give 166°41′ E and 166°43′ E. Their separation is 7.02 nautical miles. The cape and mountain name points differ between editions by 27.45 and 3.80 km respectively.
- The [1956 publication history](https://pubs.usgs.gov/publication/70039165) identifies Special Publication 86, May 1947, and the 1949 and 1951 supplements. We could not confirm the entry in those earlier texts. No first appearance or correction date is inferred.

## Exploratory checks after the failed prediction

On the original 6,371.0088 km sphere, we used the haversine and initial bearing clockwise from true north, with 1.852 km per nautical mile. A separate three-dimensional chord and tangent-plane calculation checks each result. The diagram places each cape relative to its own mountain, at 6.4 drawing units per kilometer. It uses the reverse initial bearing, from mountain to cape.

If both axes at each end were rounded to the nearest minute, a path along each printed parallel and then its meridian bounds the position error by the half-minute arc length times one plus the cosine of latitude. The triangle inequality then limits the change in separation to 2.265 km, leaving at least 15.8 nautical miles. This addresses rounding alone. It assumes nothing about the quality of the original fixes.

Changing only 165° to 166° reduces the computed distance to 7.35 nautical miles at 162.51°. That invented comparison still misses the original control at 4.46 km. Neither the test nor the following chart check demonstrates a typo.

## Two additional descriptions in the 1956 book

Follow-up on base c7d68a8. Both island entries refer to Cape Bird. We compared their approximate name points with the printed cape and the same hypothetical one-degree change. We used indexed USGS text only for these two entries. A fresh direct request for the 1956 PDF returned HTTP 403. The earlier visual checks of the Bird entries stand separately.

| Island and approximate point | Description from Cape Bird | Printed 165°35′ E | Hypothetical 166°35′ E |
| --- | --- | --- | --- |
| [Beaufort, printed page 56, PDF 66](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=66) · 76°55′ S, 167°05′ E | About 10 nautical miles north-northeast | 24.04 nmi at 57.98° | 14.65 nmi at 27.63° |
| [Franklin, printed page 133, PDF 143](https://pubs.usgs.gov/fedgov/70039165/report.pdf#page=143) · 76°07′ S, 168°20′ E | About 60 nautical miles north | 71.99 nmi at 33.38° | 65.70 nmi at 22.56° |

Both initial bearings move closer to the stated directions (22.5° and 0°). Both distances remain longer. Keeping the listed latitudes, the smallest possible separation is the meridian arc, radius times absolute latitude difference in radians. The 13′ and 61′ gaps alone give 13.01 and 61.04 nautical miles. No longitude change can exactly reproduce either nominal distance at these points.

These descriptions are approximate. Franklin’s entry describes an island about 12 nautical miles long north to south. Its 80-mile reference concerns Victoria Land. We used the island point here and retained Bernacchi Head for the original test. The text does not fix survey endpoints. This is an exploratory check within one book, with possible shared sources. It cannot establish a typo, island movement or a unique replacement position.

## A later shoreline as a separate check

Land Information New Zealand, [Cape Bird, ANTTopo50-MD13](https://data.pgc.umn.edu/maps/antarctica/linz/02/pdf/Cape%20Bird.pdf), 1:50,000, edition 1.00, published 2012. The sheet specifies 1993 imagery with limited updates in 2012. Crown copyright reserved. No chart graphic or traced coastline is reproduced. The label may draw on shared naming sources. We read the grid cell at the northernmost part of the drawn shoreline directly under the label, away from the hut. This provides geographic context only.

On the 7,136 by 9,978 raster, the blue 1 km grid bounds that cell at approximately columns 5861–6097 and rows 6416–6653 from the top left. Read the sheet’s full lower-left grid labels before interpreting the abbreviated local numbers. The southwest corner is 7,091,000 m east, 5,090,000 m north. Two black graticule crosses at 77°10′ S and longitudes 166°40′ E and 166°45′ E provide nearby checks. Interpolating their visually read pixel positions against the cell edges agreed with the projection to about 10 and 5 m respectively. This is an arithmetic and grid-reading check, without independent geodetic accuracy claims.

We applied [McMurdo Sound Lambert Conformal 2000](https://www.linz.govt.nz/guidance/geodetic-system/coordinate-systems-used-new-zealand/projections/ross-sea-region-projections), EPSG 5479, to the numerical latitudes and longitudes as if on the sheet’s Ross Sea Region Geodetic Datum 2000. Historical reference frames remain unresolved. The 1956 cape lies beyond the sheet, so its distance uses the projected grid extended westward.

| Cape position | Minimum–maximum grid km to any point in the square | After padding 1 km on all sides |
| --- | ---: | ---: |
| Printed 1956 | 27.13–28.29 | 26.00–29.47 |
| Hypothetical 166° | 3.59–4.98 | 2.23–6.38 |
| Printed 1981 and 1989 | 0–1.11 | 0–2.53 |

These are geometric ranges, not statistical intervals. A zero minimum means the projected point lies inside the square. The comparison cannot identify the working chart behind the 1956 entry, the feature definition used by an earlier compiler or physical movement.

## Replay

From the checkout run the following with Python 3.9 or newer. Both commands use only the standard library. The script recomputes all numbers from the public receipt. Verifying the source readings separately requires inspecting the cited pages and chart.

```sh
python3 -B scripts/cape_bird.py
python3 -B scripts/test_cape_bird.py
```
