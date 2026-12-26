# Which Apollo rocket hit the Moon on December 10, 1972?

Science Sleuth · 26 December 2026

**The scan reads Apollo 17 SIVB.** The 337.82 km discrepancy is between a search extraction and the camera position. In the printed table, the spent Saturn third stage is 1.42 km from that position. The four paths together end 2.31 km away. The scan resolves which entry to use. We cannot identify the step that changed the text.

## What we read

* [NASA’s August 1974 handbook, JSC-09166, NASA TM X-58131](https://ntrs.nasa.gov/citations/19760007062) is a public US government work. We inspected the rotated page images of [Table 4-I, printed 4-19, PDF 100](https://ntrs.nasa.gov/api/citations/19760007062/downloads/19760007062.pdf#page=100) and [Table 4-III, printed 4-22, PDF 103](https://ntrs.nasa.gov/api/citations/19760007062/downloads/19760007062.pdf#page=103). Day 345 of 1972 reads 20:32:42.3, 4.21° S, 12.31° W. The earlier search extract gave Apollo 16 and 2.29° S, 23.33° W. The four station positions, 18 pairs and 18 blanks agree with the extract. The JSON preserves both sets of event names and coordinates. Times under `indexed_time` describe the extract only.
* The [Lunar and Planetary Institute document](https://www.lpi.usra.edu/lunar/documents/NASA%20TM-X-58131.pdf#page=103) and [its second copy](https://www.lpi.usra.edu/lunar/ALSEP/pdf/NASA%20TM-X-58131.pdf#page=103) gave 8.21° S, 22.31° W in supplied index excerpts. The [Apollo Lunar Surface Journal copy](https://apollojournals.org/alsj/ApolloSciDataHndbk.pdf#page=103) gave 1.29° S, 23.33° W. Only the NASA scan was visually checked. The copies describe the same book. This evidence cannot locate a fault in the printed book or in any particular OCR system.
* [Lunar Reconnaissance Orbiter Camera Science Operations Team, Arizona State University, 28 July 2016, page 2](https://lroc.im-ldi.com/data/support/downloads/2016_LROC_Coordinates_of_Human_Features.pdf#page=2). We read the five rocket impact positions from the PDF and subtracted 360° from each east longitude. Apollo 17 is at −4.1681°, 347.6693° east. Only numerical facts and an original diagram are used here.
* [NASA impact list, updated 28 March 2023](https://nssdc.gsfc.nasa.gov/planetary/lunar/apollo_impact.html). We checked all nine entries against the HTML. Its five rocket coordinates reuse the camera measurements. The four lunar module sites may share historical inputs. We scored dates only. Earth-received times differ from the index for 1971 day 210 and 1972 day 110. The latter time is an estimate. NASA reports lost tracking for that Apollo 16 rocket. The printed table gives an extrapolated position with ±0.33° per axis. Station 16 was deployed two days after this impact (1972 day 112); the reason the other three station paths are blank is unresolved.

## Original geometry check

The redundant fields permit an internal check without using the mission name. A preview exposed the early rows and stations 12 and 14. The local protocol reserved stations 15 and 16 for the main test before scoring. Its timestamp has no independent certification. The first run used indexed fields because the scout could not inspect the scan. We preserved that run and separately repeated it with the printed positions.

For each nonblank path, start with a unit vector to the station. Rotate toward the stated initial bearing clockwise from local north by a central angle of range divided by 1,737.4 km. Compare the endpoint to the listed position by great-circle distance. Flag a miss strictly over 5 km plus range times π/180. This allowance has no assigned confidence. Station counts in order 12, 14, 15, 16 were 8, 5, 3, 2. The table has 36 cells, of which 15 predate station deployment. We used 18 of 21 combinations with a station already deployed, without imputation; three eligible combinations have no range or bearing.

| Input | Flags at 15 and 16 | Flags at 12 and 14 | Nearest handbook row agrees | Flags after rotating coordinates |
|---|---:|---:|---:|---:|
| Indexed | 2/5 | 4/13 | 14/18 | 18/18 |
| Printed | 0/5 | 0/13 | 18/18 | 18/18 |

Both main flags concern December 10. All four endpoints on that date were nearest the July 29, 1971 indexed position, 81.18–85.77 km away. Second place went to February 7, 1971 at 224.71–230.95 km. The other two flags concern the February 7 lunar module itself, indexed at 3.14° S and printed at 3.42° S. The main test covers just three events. At radii 1,735 and 1,738 km the flag decisions were unchanged. The rotation assigns the next filled row’s coordinates within each station, wrapping at the end.

## Exploratory record linkage

After seeing the disagreement and approximate Apollo 17 coordinates, the scout recorded a follow-up before opening the full catalog. For each event average the available endpoint unit vectors, normalize and rank all nine catalog positions by distance. No rejection threshold. Dates and event labels play no role in the distances. There are eight estimates, three with a single station, and 72 comparisons. Apollo 16 remains a candidate throughout.

| December 10 station | Range, km | Initial bearing | Miss to index, km | Miss to print, km | Miss to camera, km |
|---|---:|---:|---:|---:|---:|
| 12 | 338 | 96° | 338.43 | 2.10 | 1.11 |
| 14 | 157 | 96° | 338.27 | 1.06 | 0.47 |
| 15 | 1,032 | 209° | 344.59 | 6.40 | 7.64 |
| 16 | 850 | 278° | 338.68 | 0.69 | 0.97 |

Maximum pair separation was 7.62 km. The mean at 4.206226° S, 12.264571° W gives Apollo 17 at 2.31 km and Apollo 15’s rocket at 89.44 km. Using 15 and 16 alone gives 4.30 km to Apollo 17. Using 12 and 14 gives 0.65 km. The diagram projects distance and direction from the camera site at 40 drawing units per km. Selection changes only the mean and the distances.

Nearest sites agreed with 8/8 dates, median 2.56 km. The next usable date in cyclic order agreed 0/8 times, inevitable with perfect original agreement and distinct labels. No significance follows. Restricting to the five rocket sites gives 4/4 testable rockets, 2.31–6.73 km. These are the same sites counted above.

Post hoc, ranking by root mean squared range residual alone gave 8/8. All 15 single-station omissions across five multi-station events retained the nearest site. The first LPI document extraction gave 1,730 km at station 12 on day 350. The scan reads 1,750 km. Substituting 1,730 shifts that event’s miss from 3.07 to 4.73 km and keeps the Apollo 17 module. Changing an indexed target coordinate alone cannot change the catalog ranking.

Distances and bearings can come from one position solution. The station table warns of kilometer-scale differences between tracking and surface coordinates. We made no frame correction and read no waveforms. Decimal places support replay. The exercise associates known records and provides no independent crater discovery, prediction or evidence of mission error.

## Offline replay

Run from the project root with Python 3.9 or later.

```sh
python3 -B scripts/lunar_impacts.py
python3 -B scripts/lunar_impacts.py --full
python3 -B scripts/test_lunar_impacts.py
```

[Receipt](lunar-impacts.json) and [replay](../../scripts/lunar_impacts.py). The full output includes signed range and wrapped bearing differences (given minus calculated), endpoints, first and second choices, thresholds, controls and sensitivities. A single endpoint has no pairwise spread. The vector replay agreed with the supplied calculation tables to their rounding precision. It cannot authenticate the source documents offline.

The receipt pins the camera PDF and NASA HTML bytes. For the 41,808,956-byte handbook, six inclusive HTTP byte ranges totaling 390,204 bytes identify the successful two-page read. These hashes cover neither the entire PDF nor exploratory requests. To check visually, rotate the linked pages 90° clockwise and inspect the second-to-last impact row. Local checksums identify the supplied excerpts, plans and calculation files only. Search indexing can change. No original pages, camera images or full source documents are redistributed.
