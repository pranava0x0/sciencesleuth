# Do five Antarctic weather station files agree with their shared catalog point?

Science Sleuth · 27 December 2026

**The five January 2022 file headers give distinct coordinates 683 to 982 km from the shared catalog point.** At retrieval, all 15 target catalog entries spanning three observation years listed 84.429° S, 171.477° W. For each station, its January 2022 header coordinates were within 13.5 km of both its January 2021 and January 2023 header coordinates. These gaps compare records. They cannot establish instrument positions or movement. Pressure changes failed to distinguish the predicted regions reliably.

## Catalog versus January files

While looking for Antarctic pressure observations we noticed the repeated point in the Antarctic Meteorological Research and Data Center (AMRDC) catalog. We had seen its spatial metadata, the [2024–25 network map](https://amrdc.ssec.wisc.edu/wp-content/uploads/2025/12/2024-2025_AWS_Sites_UW_light_300dpi.pdf#page=1) and Ferrell's identification line before recording the [first plan](ice-barometers-plan.md) at 06:34:31 UTC. We had not inspected the five January headers or pressures. Neither plan has an independent registration timestamp.

The [2022 receipt](ice-barometers.json) records the exact search, package URLs, DOIs and source file URLs. Of 49 quality-controlled automatic weather station packages, [Dismal Island](https://amrdcdata.ssec.wisc.edu/dataset/dismal-island-automatic-weather-station-2022-quality-controlled-observational-data) lacked the requested January ten-minute file. The other 48 had one each. We matched file names, month, year, station code and header label. We converted GeoJSON longitude-first points to latitude first and read south and west as negative. Distances use a sphere of radius 6,371 km.

| Target and January 2022 source | Header latitude | Header longitude | Catalog gap | Distance to own Jan 2021 header | Distance to own Jan 2023 header |
|---|---:|---:|---:|---:|---:|
| [Whitlock](https://doi.org/10.48567/b2nh-xv08) | −76.14° | 168.40° | 982.44 km | 1.11 km | 1.11 km |
| [Windless Bight](https://doi.org/10.48567/a3rn-9917) | −77.72° | 167.70° | 816.26 km | 1.21 km | 0.00 km |
| [Willie Field](https://doi.org/10.48567/z379-vh96) | −77.87° | 166.95° | 805.11 km | 0.47 km | 0.00 km |
| [White Island](https://doi.org/10.48567/gcd0-ab75) | −78.08° | 167.46° | 779.36 km | 0.00 km | 0.00 km |
| [Vito](https://doi.org/10.48567/6my7-ax86) | −78.47° | 177.79° | 683.13 km | 5.67 km | 13.49 km |

These five exceed the 50 km screen and the other 43 do not. Thurston Island was next at 44.26 km. A repeated coordinate alone need not be a problem. Marble Point and Marble Point II share both their catalog coordinates and their rounded January header coordinates.

As an exploratory consequence, a 50 km proximity filter on the five targets would keep 10/10 pairs with catalog coordinates versus 3/10 with headers. The latter are the three pairs among White Island, Willie Field and Windless Bight (24.27–40.42 km). This says nothing about what any other study actually did.

## Pressure did not recover the predicted groups

Before sampling, we grouped [Manuela](https://doi.org/10.48567/p914-jm14) and [Possession Island](https://doi.org/10.48567/krfy-hy22) as North, [Ferrell](https://doi.org/10.48567/d9ry-4431) and [Linda](https://doi.org/10.48567/fggc-c481) as McMurdo, and [Gill](https://doi.org/10.48567/msbx-q537) and [Emma](https://doi.org/10.48567/nc99-6n46) as Shelf. These are operational comparison groups. Of the six January 2022 reference header coordinates, Emma’s were closest to the common catalog point (61.98 km). The nearest reference headers agreed with the map-based predictions for all targets except Vito.

We used January 1–14 and 18–31 to leave out the Tonga eruption and neighboring days. Samples at 00, 06, 12 and 18 UTC give 56 slots per window. We took the 55 successive six-hour pressure differences and used the shared valid differences for each Pearson correlation. Missing code 444.0, absent or duplicate timestamps invalidate affected differences. At least 40 shared differences and positive variance on each side were required. We averaged eligible reference correlations equally by group. A target needed all three groups and a unique maximum. No target trace matched another entire target or reference trace in either window.

| Window | Target | Prediction | Shared changes per reference, min–max | North | McMurdo | Shelf |
|---|---|---|---:|---:|---:|---:|
| Jan 1–14 | Whitlock | North | 51–55 | .877 | .902 | .748 |
| | Windless Bight | McMurdo | 49–53 | .760 | .962 | .816 |
| | Willie Field | McMurdo | 11–12 | — | — | — |
| | White Island | McMurdo | 23–25 | — | — | — |
| | Vito | Shelf | 51–55 | .808 | .927 | .851 |
| Jan 18–31 | Whitlock | North | 47–55 | .777 | .835 | .463 |
| | Windless Bight | McMurdo | 25–28 | — | — | — |
| | Willie Field | McMurdo | 41–47 | .689 | .964 | .735 |
| | White Island | McMurdo | 18–20 | — | — | — |
| | Vito | Shelf | 47–55 | .598 | .880 | .734 |

Only 1/5 matched in each window, below the planned 4/5. The catalog prediction matched 0/5 both times. Always predicting McMurdo would match every scorable pressure winner. Simultaneous correlations in the predicted groups averaged .896 versus .126 with next-day references in the first window and .755 versus −.181 in the second. Only 3 and 2 targets respectively met both time checks, below the required four. We cannot use this as a successful lag control.

Subtracting the six-reference mean at times when all six had valid changes left 47 and 40 common reference times. This diagnostic recovered 3/5 then 2/5 predictions, including Whitlock and Vito twice. Vito's winning correlations were only .069 and .167. The subtraction itself couples the series. Regional weather, reference selection and missing observations can all affect the rankings. We did not replace the primary result.

The January 2022 Vito header coordinates are 173.992 km from Ferrell’s header coordinates and 174.075 km from Gill’s. Testing −78.474° instead of −78.470° at the same longitude reverses those distances in rank. This exploratory perturbation is inside the displayed rounding interval. It cannot identify a true position.

## Surrounding years and cross-checks

The follow-up plan used the phrase “shared station move” for an alternative explanation. Its distance checks can test only whether header coordinates shifted together toward the common catalog point. They cannot test physical movement.

After the pressure result, we saved the [follow-up plan](ice-barometers-years-plan.md) at 06:36:34 UTC before opening the adjacent years. We checked the same 11 stations only. The [neighboring-year receipt](ice-barometers-years.json) identifies all 22 records. Targets passed 5/5 and references passed 6/6, above the respective four-station requirements. Every target header in the neighboring years gave coordinates more than 680 km from the common catalog point. Each 2022 target was uniquely closest to its own station among the five available candidates in both other years. There were no ties or missing files. The control stations had no catalog gaps over 50 km in either neighboring year.

The evidence describes current entries for different observation years, not archived snapshots of the catalog at those times. The repeated point could reflect metadata handling, a broader location convention or another process. Repeated headers can also be carried forward. We cannot date any metadata change, verify an exact physical site or attribute intent.

Two additional records provide geographic context. The [Wisconsin 2021–22 field report, page 1](https://amrdc.ssec.wisc.edu/web_products/meetings/wamc2022/wamc22-extendabs-awsfield2021-22.pdf#page=1) lists Windless Bight, White Island and Willie Field in the McMurdo service area. In a post hoc name check, [NOAA station history](https://noaa-isd-pds.s3.amazonaws.com/isd-history.csv) lists Whitlock 898650-99999 at −76.133°, 168.383° for May 1, 1990 through November 9, 2021. Those coordinates are 0.90 km from the January 2022 header coordinates and 983.30 km from the catalog point. Its record ends before the test and may share upstream information. We did not assume that stations with similar names in other catalogs are interchangeable.

## Replay and attribution

From the project root with Node 20+ and Python 3.9+. Only the final command needs network access.

```sh
node scripts/ice_barometers.mjs --full
python3 -B scripts/test_ice_barometers.py
node scripts/ice_barometers.mjs --live
```

The live replay compares selected catalog fields and verifies SHA-256 for eleven January files and the first 160 bytes of 59 other files. The latter hashes cover only those prefixes. NOAA bytes 2400000–2499999 inclusive are separately pinned in the script. A second direct retrieval with Python matched each pinned SHA-256 digest for 11 complete files (3,045,680 bytes), 59 prefixes (160 bytes each) and the 100,000-byte NOAA range. We independently parsed all 70 headers and checked the 1,364 sampled pressure slots, including missing codes, against every 36th ten-minute row. The tests use an alternative spherical distance formula and raw-sum correlation arithmetic. The interactive diagram uses a south polar azimuthal equidistant projection with 174° E upward. The lines indicate coordinate discrepancies only.

The Antarctic Meteorological Research and Data Center provided the 2021, 2022 and 2023 quality-controlled automatic weather station observational data. Each receipt links the individual station and year. AMRDC Data Repository, accessed 27 December 2026. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Science Sleuth extracted and reordered metadata fields, subsampled pressure, calculated comparisons and drew an original diagram. No edits were made to the archive. The Wisconsin map and report are linked only.
