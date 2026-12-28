# Can a leading zero change an Antarctic iceberg match?

Science Sleuth · 26 December 2026

**Keep B016 and B16 separate when joining these files.** In September 2011 the archive places the two tracks 416.39 km apart on 18 shared dates. The [October test](iceberg-b16-plan.md) reproduced the same separation on all 31 days. Each track repeats a single point across both months. The result establishes persistence in this archive. The identity and physical position of the iceberg or icebergs remain unresolved.

## Selection and chronology

The [U.S. National Ice Center naming scheme](https://usicecenter.gov/Resources/AntarcticIcebergs) uses a sector letter and sequence number. This motivates comparing names with an extra zero. It supplies no crosswalk for these files.

The scout recorded the September rule at 22:13:10 UTC on December 26 according to the supplied note. The [2015 Brigham Young University listing](https://www.scp.byu.edu/data/iceberg/oscat/default.html) contains 28 file stems matching `^[a-d][0-9]+$`. Six pairs differ only by leading zeros. September followed the August 2011 start in [BYU's narrative](https://www.scp.byu.edu/data/iceberg/database1_last.html). The [project overview](https://www.scp.byu.edu/data/iceberg/database1.html) also gives 2012 as the start in a summary. We used actual dated rows.

We knew the scout's September results and the presence of data on day 274. At 22:25:57 UTC we saved and hashed the October plan before this replay's first retrieval. Both timing records are local. Neither test has an independent registration timestamp. The scout relied on indexed text. We read the original summary page and individual tracks directly. The bare directory returned HTTP 403.

## Measurements

Pair each of six longer names with all six shorter ones. In each file require unique dates within the windows. Join only on shared dates, without interpolation. September covers days 244–273 and October covers 274–304. Compute the great-circle angle on a sphere of radius 6,371 km. The original rule separately flags at least seven daily gaps strictly over 100 km or at least seven identical sets of latitude, longitude, image name and backscatter fields. For October we required seven or more shared dates for **every** name pair and only the B pair to meet the distance rule.

| Original tracks | September days | Min / median / max km | October days | Min / median / max km |
|---|---:|---:|---:|---:|
| [B016](https://www.scp.byu.edu/data/iceberg/oscat/b016.oscat) / [B16](https://www.scp.byu.edu/data/iceberg/oscat/b16.oscat) | 18 | 416.39 / 416.39 / 416.39 | 31 | 416.39 / 416.39 / 416.39 |
| [C015](https://www.scp.byu.edu/data/iceberg/oscat/c015.oscat) / [C15](https://www.scp.byu.edu/data/iceberg/oscat/c15.oscat) | 19 | 0.90 / 5.52 / 9.25 | 29 | 0.90 / 5.17 / 9.90 |
| [C016](https://www.scp.byu.edu/data/iceberg/oscat/c016.oscat) / [C16](https://www.scp.byu.edu/data/iceberg/oscat/c16.oscat) | 19 | 0.53 / 5.16 / 10.53 | 31 | 0.56 / 2.97 / 9.52 |
| [C024](https://www.scp.byu.edu/data/iceberg/oscat/c024.oscat) / [C24](https://www.scp.byu.edu/data/iceberg/oscat/c24.oscat) | 18 | 3.07 / 5.14 / 9.37 | 30 | 2.02 / 4.33 / 8.86 |
| [D014](https://www.scp.byu.edu/data/iceberg/oscat/d014.oscat) / [D14](https://www.scp.byu.edu/data/iceberg/oscat/d14.oscat) | 19 | 0.61 / 3.70 / 5.36 | 30 | 2.99 / 5.23 / 9.80 |
| [D015](https://www.scp.byu.edu/data/iceberg/oscat/d015.oscat) / [D15](https://www.scp.byu.edu/data/iceberg/oscat/d15.oscat) | 19 | 3.85 / 7.61 / 13.33 | 30 | 3.88 / 8.92 / 13.77 |

* Six target pairs yielded 112/180 possible pair-days in September and 181/186 in October. Only B016/B16 met the distance flag in both windows. Zero exact matches occurred anywhere in either six-by-six comparison.
* All 30 deliberately mismatched pairings exceeded 100 km on every common date. In September that was 560/900 possible pair-days, minimum 408.06 km. In October it was 905/930, minimum 407.82 km. These deliberately different names check the matching procedure. The same observations recur in multiple comparisons. There is no estimate of error probability.
* B016 stayed at 65.4419° S, 125.4211° E and B16 at 65.3693° S, 116.4176° E. See September 7, lines 513 and 3 respectively. The two files share September 7–12, 14–21, 26–27 and 29–30. In October see lines 531–561 and 27–57. Radar return values vary within each month at each fixed position. Forty-nine repeated separations give only one distinct coordinate comparison.

## What the filenames establish

In these windows every longer name in the OSCAT directory references `msfa` images and every shorter name references `oush`. [BYU's file guide](https://www.scp.byu.edu/docs/SIRfilename.html) identifies the Advanced Scatterometer and Oceansat-2 scatterometer respectively. The HTTP Last-Modified headers observed for the two sets were February 14, 2012 and April 1, 2015. These are server metadata, not acquisition dates. They vary with the naming and sensor codes, so we cannot isolate an instrument effect.

The [ASCAT-directory B16](https://www.scp.byu.edu/data/iceberg/ascat/b16.ascat) had a May 1, 2016 modification header. It has the same dates and complete line text as the shorter OSCAT-directory B16 on 24/24 September and 31/31 October dates, including the OSCAT references. The full files have different sizes and hashes. This comparison is separate from the 36 pairings. No direction of copying or independent confirmation follows.

BYU describes interpolation where possible. We cannot infer how either point was assigned. We chose a single additional month within the source budget. We did not inspect the consolidated ZIP, contemporary bulletins or satellite imagery. No conclusion follows about a physical displacement, which track to trust, or any effect on later data products. Preserve the original names, paths and image references when linking records.

## Reproduction and rights

Source data © Brigham Young University, Scatterometer Climate Record Pathfinder. See [BYU's database description](https://www.scp.byu.edu/data/iceberg/database1.html) and [Budge and Long on the consolidated database](https://doi.org/10.1109/JSTARS.2017.2784186). BYU reserves rights. We link to the original files and report derived comparisons and limited coordinate facts. We distribute no original tracks or imagery.

From the repository root with Python 3.9 or later, run the offline check and tests. Use the last command for a fresh source replay.

```sh
python3 -B scripts/iceberg_b16.py
python3 -B scripts/test_iceberg_b16.py
python3 -B scripts/iceberg_b16.py --live
```

The [receipt](iceberg-b16.json) pins the plan, scout note, source bytes, selection and both results. The offline check verifies the receipt and its internal consistency, including the fixed-point distance. Recomputing all distances requires the live sources. A live run reads 1,012,118 bytes at the recorded sizes across the listing, twelve tracks and comparison file. It retains no raw files. Changed bytes or results fail verification.

For the September fingerprint sort the 292 rows by lowercase stem and date, preserving original numeric strings. Join stem, ISO date, latitude, longitude, image filename and backscatter with single ASCII spaces, ending each row with LF. The SHA-256 matches the scout's value in the receipt. October uses the same encoding on 367 rows. Neither fingerprint includes the ASCAT path. For this review a second parser using a line expression and the haversine formula agreed with the vector calculation on counts and all 72 distance triples at six decimals. This checks computation on the same inputs.
