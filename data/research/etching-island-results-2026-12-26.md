# What survived the two holdouts?

26 December 2026 · Science Sleuth · base f96cd01

**Both tests fell short.** On uneven simulated fragments the method kept only 4/56 genuine seams. In Antarctica the mapped points had zero repeat Sentinel coverage in the new window. Even an expanded Landsat check lost 449 of 510 repeat locations when one day was removed.

## Order of decisions

The [first plan](etching-island-plan-2026-12-26.md) fixed the images, transformation, matching rule, calendar window and tests before retrieving the eight scans or the 2026 classification blocks. Catalog availability and previous experiments were known. The local SHA-256 was `a0aa1895ef22ae0d7f798cb7f9083ed4dc838b8df9a91cd982ba128782bea25e`. The scorer digest before the image run was `e5d0b2f3c00acfeeb23d82e726b1c263570af58256d04dfab2033583b09e1ed4`. These are local records without an independent timestamp or public registration.

After the Sentinel failure and a catalog and header check, the [Landsat plan](island-quality-plan-2026-12-26.md) fixed the same-zone sample and rules before reading its quality values. Its digest was `eda74fc38b0ad6b66a2f204b28b5686bfa44bb7cb7ff7a71be9635c14f77443a`. Adding zone 20 came after scoring zone 21. We retained both results.

## Piranesi’s Imaginary Prisons

The [Met Open Access](https://www.metmuseum.org/hubs/open-access) records mark all eight objects public domain. The [receipt](etching-edges.json) links to the exact catalog and JPEG sources. None shares an object ID, accession, image address or image digest with the preceding 30 prints. One recheck changed the raw catalog response hash for object 337060. The stored fields, selected image bytes and scores matched. We did not retain the entire metadata response and cannot identify the changed bytes.

We tested 80 surviving pieces from the same eight originals twice. Removing strips 3 and 5 left seven true seams per print and one isolated strip. Both conditions compared 56 real and 12,584 wrong possibilities, including pairs of outside borders from different sheets. Of 160 edges, 48 lacked a mate. Mutual choices require unique minima at both ends. The smaller advantage over either runner-up must exceed 20% for acceptance. The plan also excluded low contrast edges and cycles. No accepted edge appears twice.

| Condition | Mutual right / wrong | Kept right / wrong | Missed |
| --- | ---: | ---: | ---: |
| Even, centered | 35 / 6 | 10 / 0 | 46 |
| Even, sliding | 30 / 5 | 5 / 0 | 51 |
| Trimmed and half-turned, centered | 19 / 11 | 1 / 0 | 55 |
| Trimmed and half-turned, sliding | 31 / 7 | 4 / 0 | 52 |

Searching offsets helped the uneven condition by three true joins with no new accepted errors, meeting that narrow comparison. It lost five on the control. Both sliding results missed the required 28. On uneven pieces the margin alone removed 27 genuine proposals and seven mistakes. Four mistakes joined two outside borders, two other mistakes crossed sheets, and one bridged a missing strip. Only *The Grand Piazza* and *The Smoking Fire* contributed accepted joins, two each. Zero errors among four selections gives little assurance about the next print. Pairs share edges and are dependent. Trimming and half-turns changed together, so this comparison cannot isolate their effects. These synthetic cuts cannot establish recovery on real torn documents. Any revised rule needs fresh originals.

For an independent read, decode each scores array from Base64 then zlib. In key order, piece p has displayed left and right edge numbers 2p and 2p+1. Enumerate i then j in increasing order for i < j, skipping edges on the same piece. Fixed and search arrays contain little-endian unsigned 32-bit sums over 600 intensity differences per pair. Offset is signed 8-bit. Read the grading key as object, strip index, top trim, bottom trim and half-turn. Exclusive OR of the displayed side bit with the half-turn gives the original side. Its sum with the strip index identifies the boundary within that object. Grade only after selection. The key never enters pixel scoring.

## Robert Island

The denominator is 2,735 fully contained 20 m cells in one fixed block with at least one sample above 0.2 on the 6 February 2023 normalized difference vegetation index layer. [Gray et al. (2025), University of Edinburgh](https://doi.org/10.7488/ds/7945), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We reused the [derived counts and masks](robert-reference-masks.json) based on raster spacing 1.6 m. We did not download the reference again. A spectral threshold does not identify plants.

**Sentinel.** Contains modified Copernicus Sentinel data (2023, 2025–2026). Earth Search returned 67 items in the broad window, 17 on 21EUL. Copernicus and Planetary Computer inventories agreed on those tile dates. [Scene classes](https://sentiwiki.copernicus.eu/web/s2-processing) 4 and 5 qualified. Across 18 January–February 2025 dates, 713 cells repeated. Across 17 corresponding 2026 dates none passed even once, retaining 0/713. Of 46,495 cell-scene checks, 45,478 were medium or high cloud or cirrus, 392 shadow and 625 no data. The three-by-three count was 266 versus zero. All four cardinal shifts also had zero common repeats. No day deletion or third-date requirement can rescue the comparison.

Of 2,107 cells with at least ten high-index samples and 628 with one to nine, 2,050 and 607 remained in 52 mixed 200 m squares. Both crude and matched differences were zero with no outcome variation. The directional criterion failed. This cannot estimate the effects of rock, terrain, reference density or changing processing baselines. See the [new masks and scene counts](island-holdout.json) and [previous masks](robert-summer.json).

**Stop tuning the 2023 mask.** We matched the [PR #30 class counts](https://github.com/pranava0x0/sciencesleuth/blob/f96cd01a7c4456b0bac0dac4bc02a7278dce4505/data/research/robert-classes.json) to [scene timestamps](robert-summer.json) by scene ID. The earlier January–March 2023 window covers 27 scenes on 27 distinct UTC dates on tile 21EUL. Even allowing classes 2, 4, 5 and 7 across the same 2,735 cells, only January 16 (one class 5 and two class 7) and February 19 (one class 5) contributed. Any repeat must include the single February 19 cell. At most one cell can repeat, and deleting either day reduces the bound to zero. The histograms do not establish that the two dates share a cell. This ceiling rules out reaching 100 by tuning within those classes for this tile, window and reference mask. It says nothing about other coverage or actual vegetation.

**Landsat.** Earth Search and Microsoft Planetary Computer agreed on 31 Landsat 8/9 Collection 2 Tier 2 items. Data courtesy of the US Geological Survey. We used [QA_PIXEL](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands) with the low byte equal to 64. We required the clear flag (bit 6) and rejected fill, dilated cloud and water (bits 0, 1 and 7) plus high-confidence cirrus, cloud, cloud shadow and snow (bits 2–5). We did not screen the upper confidence bits (8–15). For each location and scene we tested its containing 30 m pixel, then separately all nine neighboring and central pixels together. We combined scenes by day after each test. No spectral values entered the analysis.

| Inventory | Rule | At least once | At least twice | Fewest still twice after deleting one date |
| --- | --- | ---: | ---: | ---: |
| [Zone 21](island-quality.json), 16 scenes on 16 days | Center | 1,633 | 275 | 9 |
| Zone 21 | All nine | 747 | 60 | 0 |
| [Both zones](island-adjacent.json), 31 scenes on 23 days | Center | 2,443 | 1,491 | 310 |
| Both zones | All nine | 1,594 | 510 | 61 |

All 2,735 centers had non-fill footprints on at least two dates in both inventories. Only January 9, January 18, February 2 and February 27 supplied any points under the expanded nine-pixel rule. Deleting each in turn left 497, 218, 61 and 344 repeat locations. The weakest result retains 12.0% of the 510 repeats and 2.2% of the original 2,735. Both inventories fail the 100-location minimum under the planned neighborhood rule. In the expanded inventory, omitting February 2 gave the minimum for both rules. The center-only count fell from 1,491 to 310, which would clear 100, while the planned nine-pixel count fell from 510 to 61. This sensitivity matters more than any ranking of the sensors. Distinct centers share pixels, Tier 2 alignment is uncertain, and day deletion is a stress test without a statistical uncertainty interval. Stop before any vegetation trend comparison.

The original block uses EPSG 32721. Landsat grids use signed northings. We adjusted the false northing, converted the adjacent zone by the [transverse Mercator equations](https://epsg.io/9807-method), and checked the 15 m pixel-center offset against the catalog corner. Date masks are row-major 512 × 512 bits packed high bit first, zlib compressed and Base64 encoded. The second inventory references the first by file digest. Raw images and temporary request parameters are excluded.

## Replay

Use Python 3 with NumPy, SciPy and Pillow. The run used Python 3.12.16, NumPy 2.3.5, SciPy 1.18.1 and Pillow 13.0.0. From the project root run these offline commands.

```sh
python3 -B scripts/etching_edges.py
python3 -B scripts/island_holdout.py
python3 -B scripts/island_quality.py
python3 -B scripts/test_piranesi_and_island.py
python3 -B scripts/holdout_pages.py --check
python3 -B scripts/site_index.py --check
```

With network access, add `--live` to the test command for all 33 offsets on each print pair, original Sentinel blocks, and all 31 Landsat headers and 70 compressed blocks. A second coordinate calculation uses a Snyder series and reconstructs all three Landsat mask layers by direct pixel addressing. Running `python3 -B scripts/etching_edges.py --live` also compares current metadata fields and image hashes. To repeat acquisition, each analysis script accepts `--acquire` and emits JSON to standard output. The Landsat script also accepts `--extend` against the saved first inventory. Keep fresh responses separate from these receipts.

Chrome checks followed the home menu to both pages at widths 320, 375, 768 and 1280 pixels. They checked section jumps, expanded tables and methods, four seam marks, all 38 uneven mutual choices, five omission counts and page overflow. Mobile and desktop charts were also inspected visually. These checks used local pages and emulated widths. They do not cover physical phones, assistive technology or deployed links.
