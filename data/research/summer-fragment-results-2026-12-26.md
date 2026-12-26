# Did we observe the same high-index ground in three Antarctic summers?

**No.** A wider observation window on Robert Island found 111 cells that passed our repeat-coverage rule. Yet **zero of the 2,735 cells** containing a published high-index sample passed it. A coverage threshold for the whole landscape would have let us proceed while missing the ground that motivated the test.

This 26 December 2026 review also covers [shredded prints](#prints), [two Egyptian papyrus labels](#letters) and [DC payment records](#payments). These are exploratory measurements. They do not establish a vegetation trend, historical reconstruction, or improper payment.

The [initial protocol](summer-fragment-protocol-2026-12-26.md) preceded scoring. The [second protocol](alignment-protocol-2026-12-26.md) followed the first results and preceded the new alignment and map comparisons. Their SHA-256 digests were recorded in-session before the corresponding runs. These are local records without external registration. The [previous checkpoint](fragment-and-polar-checks-2026-12-26.md) describes the failures that motivated them.

## Robert Island

[Searches, scenes, byte ranges and masks](robert-summer.json) · [Map comparison](robert-reference.json) · [Wider search and class counts](robert-classes.json)

Contains modified Copernicus Sentinel data (2023–2025). We used [Sentinel-2 Level-2A](https://registry.opendata.aws/sentinel-2-l2a-cogs/) tile 21EUL. A cell qualified on a UTC date if the processor labeled it vegetation or unvegetated land (scene class 4 or 5). Both classes count. See [Copernicus processing](https://sentiwiki.copernicus.eu/web/s2-processing) and the [class key](https://custom-scripts.sentinel-hub.com/custom-scripts/sentinel-2/scene-classification/). This is a selection rule. It can exclude real land under cloud or shadow and include classification errors.

We kept the earlier 512 × 512 grid near Alfatar Peninsula, including sea and ice. Each cell spans 20 m in EPSG:32721. We searched January through March of each year, without choosing dates for their results. The required minimum was 100 identical cells with two qualifying dates in each summer.

| Period | Dates | ≥1 date | ≥2 dates | ≥3 dates |
|---|---:|---:|---:|---:|
| 2023, baseline 05.09 | 27 | 7,488 | 1,394 | 105 |
| 2024, baseline 05.10 | 27 | 5,018 | 596 | 12 |
| 2025, baseline 05.11 | 25 | 21,922 | 7,061 | 3,169 |
| Common across summers | | 2,041 | **111** | 0 |
| Common with full 3 × 3 neighborhoods | | 419 | **6** | 0 |
| Common for February 1–28 only | | 0 | 0 | 0 |

The February hashes match the 25 earlier compressed blocks. Ten of 79 single-date removals took the two-date result below 100. Removing 6 January 2023 left 37 cells. Requiring a qualifying neighborhood on each date left six. The 111-cell result is fragile.

### What did those cells cover?

We compared the Sentinel grid to Gray et al. (2025), [NDVI maps Robert Island, 2013–2023](https://doi.org/10.7488/ds/7945), University of Edinburgh, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We derived counts from the [6 February 2023 WorldView-2 map](https://datashare.ed.ac.uk/items/e5f8f9bb-c66f-414c-9706-87c8553cd11c). Its nominal resolution is 2 m. The GeoTIFF stores samples 1.6 m apart, which we used for the overlay. Grid spacing does not establish effective optical resolution.

The normalized difference vegetation index (NDVI) compares near-infrared and red reflectance. The file has 603,032 finite samples, all above 0.2. Other pixels are missing. They cannot tell us where vegetation was absent. No Sentinel NDVI was calculated.

Of 262,144 Sentinel cells, 80,154 lie fully inside the rectangular map extent. They contain 160,786 above-threshold sample centers. Each center goes to one cell, including west and north edges. Only 47 of the 111 repeat cells lie fully inside that extent, and none of those 47 contains even one mapped center above 0.2.

| Reference centers required per cell | Cells | Feb 5, 2023 | Any February 2023 date | ≥2 dates in summer 2023 | ≥2 each summer |
|---|---:|---:|---:|---:|---:|
| 1 | 2,735 | 0 | 1 | 0 | 0 |
| 10 | 2,107 | 0 | 0 | 0 | 0 |

Shifting the reference one cell north, south, east or west preserved zero repeat overlap in every case. This limited registration sensitivity tests only four translations. It cannot exclude rotation, local distortion, diagonal or larger misregistration. The [derived reference masks](robert-reference-masks.json) retain cell counts and thresholds for all five placements including the original, linked to its unchanged SHA-256. We independently reproduced all five overlays by counting reference pixels inside each rectangle using cumulative sums.

**Why the zero matters.** The nearest Sentinel acquisition, one day earlier, classified all 2,735 cells as high-probability cloud. In a subsequent wider catalog check we expanded the small search box to 59.8–59.3° W, 62.5–62.2° S on the same tile. One additional 5 March 2024 scene contributed zero eligible cells. We checked the grid tags and independently decoded all 80 compressed blocks. Across the 2,735 reference cells the results were as follows.

| Year | No qualifying day | Exactly one | At least two |
|---|---:|---:|---:|
| 2023 | 2,733 | 2 | 0 |
| 2024 | 2,705 | 30 | 0 |
| 2025 | 862 | 867 | 1,006 |

The change is in **observability under a particular filter**. Cloud, shadow, snow, different acquisition dates, mixed surfaces and changing processing baselines remain confounded. The satellite map is a thresholded snapshot from another sensor. It supplies neither field identification nor a paired trend. The same-tile search does not cover every sensor or overlapping tile. These results do not adjudicate a peninsula-wide Landsat trend.

**Stop here for trend inference.** A useful next design would freeze a second map area and independent ground or high-resolution labels, then require at least 100 reference-positive cells to retain two dates per summer after each single-date deletion. Verify processing offsets and co-registration before comparing reflectance. Do not tune cloud classes on these outcomes.

<a id="prints"></a>
## Can shredded prints reject a convincing wrong edge?

[First ten prints](fragment-borders.json) · [Second ten prints](fragment-alignment.json) · [Cut-first sensitivity](fragment-native.json) · [Met Open Access](https://www.metmuseum.org/hubs/open-access)

The Met marks the source prints public domain. We chose consecutive woodblock prints in one series to give the matcher visually similar alternatives. All 20 are disjoint from each other and the prior ten by object ID, accession, image URL and file hash. The ledgers give individual links and hashes. These are digital cuts with known positions. The matcher sees grayscale strips in hash order. The investigator knows the scheme.

Each ten-print pool has 100 queries. There are 70 real right neighbors, 20 withheld neighbors and 10 terminal edges. We removed strips 3 and 8 of twelve, plus four pixels on each retained side. An independent rule flags a side if the middle 90% of intensities in its four outer columns span at most 20 grayscale levels. The veto suppresses a proposed pair if either facing side is flagged. A separate ideal control uses actual outer edges only after ranking. No re-ranking follows rejection.

| First pool, JP67–76 | Ordinary reciprocal | Strict margin | Margin + veto | Margin + perfect terminal labels |
|---|---:|---:|---:|---:|
| Aligned, correct / wrong | 61 / 11 | 45 / 2 | 45 / 0 | 45 / 0 |
| Shifted, correct / wrong | 54 / 10 | 33 / 2 | 33 / 0 | 33 / 0 |

The strict rule requires a cost below 80% of the closest alternative in each direction. Both remaining errors joined strip 11 to strip 0 of the same print, on [Shinagawa](https://www.metmuseum.org/art/collection/search/36546) and [Kawasaki](https://www.metmuseum.org/art/collection/search/36547). The side rule flagged 15 of 20 actual outer borders and none of 180 interior sides. It stopped both errors. Still, 33 fell short of 35. **The first test failed.**

### Does searching vertically help?

On ten more prints, JP77–86, the new rule searched ±6 rows on a 308-row interior. The displacement of each strip was independently set between −3 and +3. The scorer never received those values. The trim-only control uses the same rows without searching. All figures below include the strict margin and veto.

| Second pool | Full height | Trim only | Search |
|---|---:|---:|---:|
| Aligned, correct / wrong | 45 / 0 | 41 / 0 | 38 / 0 |
| Shifted, correct / wrong | 25 / 0 | 24 / 0 | **36 / 0** |

**The search passed the second rule by one shifted join.** It gained 12 and lost one relative to the full-height shifted control. For aligned strips it lost seven net. Only 26 of the 36 correct shifted choices recovered the exact displacement. [Mariko](https://www.metmuseum.org/art/collection/search/36563) had zero accepted correct joins in either search condition. Only 10 of 20 outer sides were flagged in this pool. The strict rule already made zero errors here, so the second pool cannot establish an additional benefit from the veto.

A separate SciPy distance implementation reproduced all 800 rows of choices, flags, alternative costs and recorded offsets. As a post-hoc sensitivity using the same JPEGs we cut the decoded image at rounded twelfths **before** resizing each strip, preventing interpolation across the new cuts. The shifted search recovered 37 with no errors versus 27 and 26 for the two controls. The first pool recovered 31 shifted joins with no errors. This changes resizing geometry too. The source JPEG and acquisition process can still share information across digital boundaries.

No rows or prints across repeated conditions count as independent replications. Stop short of automatic assembly. The next challenge should include irregular loss, tilt and a different collection with independently known adjacency. Keep object-level failures visible and test each claimed join against unrelated pieces.

<a id="letters"></a>
## Which papyrus does the photo filename identify?

[Photo and measurement ledger](papyrus-labels.json) · [Letter II](https://www.metmuseum.org/art/collection/search/545446) · [Letter V](https://www.metmuseum.org/art/collection/search/545449)

The Met links a photograph ending in `22.3.520-crop.jpg` to Letter II, accession **22.3.517**. Letter V, accession **22.3.520**, has a primary photograph ending in `22.3.517-crop.jpg`. Can the image itself resolve the first mismatch?

**Photographic similarity favors the Letter II catalog image.** This exploration followed visual inspection. We compared the additional Letter II photo against all eight primary views from objects 545445–545452. We measured the warm-colored paper extent, resized each crop to 480 × 320 and subtracted a blurred grayscale copy. Twelve left-side image patches fit one affine transformation per candidate. The right side did not set the patch matches. Whole-image cropping and prior visual inspection prevent a blind-test claim.

| Candidate | Right-side correlation | Upper right alone | Lower dark-patch overlap |
|---|---:|---:|---:|
| Letter II | 0.685383 | 0.628926 | 757 / 1,745 |
| Letter V | 0.011692 | 0.003288 | 0 |
| Other six primary views | −0.018201 to 0.008073 | | 0 |

The dark-patch check compares neutral dark areas near the damage. It can include backing or ink. The upper-right match survives without the main lower patches. We did not authenticate the other disputed filename, establish who named these files or infer a missing text. A catalog image link is stronger evidence here than parsing its filename. Treat repeated views as potential leakage when splitting future training and test sets. One metadata response (545445) changed hash on replay. Its recorded fields, image bytes and scores matched. The reason for the byte change is unknown.

**Masked interior diagnostic after review.** We froze a new [comparison](../../scripts/papyrus_interiors.py) before measuring these masks, after seeing the original result. The diagnostic used the initial versions of `papyrus_interiors.py` and the updated `papyrus_labels.py` with SHA-256 digests `795a74a1170ce73bee368d6c66ca53fd3e74be915cdd24862efc5ea2328029ac` and `a92dc8d71bf138414d30e3242cb0e454b31ca2c35754fdabf50764c95126b04e`. The [diagnostic ledger](papyrus-interiors.json) retains all 24 pairs. We chose both additional EG views of [Letter I](https://www.metmuseum.org/art/collection/search/545445) as same-catalog-object controls, and seven other primary images for each query as different-object controls. Neither control view had any jointly eligible pixels with the Letter I primary image. Their orientation and sheet side are unconfirmed. This failed positive control rules out a validated paper identification claim.

We excluded 32 perimeter pixels on the normalized crop. Each view independently required red minus blue above 25, a 5 × 5 grayscale minimum above 130 and range below 40. We required 500 overlapping pixels at x ≥ 260 in both views. Letter II retained 2,674 pixels with correlation 0.481189. Only three different-object comparisons to this query qualified (−0.048225 to 0.026853). These pixels are spatially dependent. Ink, tears, backing, lighting and shared photographic processing can still contribute. The left-side alignment used all image features. We have no validated same-side, same-sheet control for material texture.

<a id="payments"></a>
## Why did two payment records each equal the full order?

[Aggregate receipt](dc-two-rows.json) · [Earlier selection](dc-repeat-reconciliation.json) · [DC payment export](https://contracts.ocp.dc.gov/api/payments/search) · [DC order register](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16)

The earlier 417 groups required multiple known voucher references under a repeated public ID. We regrouped the 889,324 payment rows directly by order without that requirement. Of 167,243 nonempty order keys, 18,748 had exactly two rows. None of those pairs was an identical row repeat or had a negative voucher. Only one negative voucher appears in the entire extract. The export cannot reliably exclude reversals or omitted transactions.

We required separate dates, a consistent agency and vendor within payments, equal positive vouchers, different populated payment references, an unambiguous positive noncancelled 2022–25 order and a payment total equal to each voucher. The [receipt](dc-two-rows.json) records mutually exclusive exclusions, including 391 payment-total mismatches, 47 ambiguous orders and one subcent order excluded without rounding. Another 76 pairs passed these filters at other fractions.

| Voucher amounts relative to order | Orders | Reused voucher | Two distinct known | Missing one or both |
|---|---:|---:|---:|---:|
| Each equals full face | 188 | **175** | 7 | 6 |
| Each equals half face | 799 | **1** | 798 | 0 |

**The response ID changes the interpretation.** Of 175 full pairs with a reused voucher, 171 also reused the export’s row ID. Its meaning is undocumented in our evidence. All pairs here have separate payment references. We separately compared the earlier payment date with the archived order timestamp converted to a Washington calendar day. Eight full and 57 half pairs had a payment dated before that day. Same-day ordering is unresolved. Versions and reporting conventions may matter.

| Review sensitivity | Full, reused / pairs | Half, reused / pairs |
|---|---:|---:|
| Same response ID | 171/173 | 1/7 |
| Different response IDs | 4/15 | 0/792 |
| Neither payment before archived order day | 168/180 | 1/742 |
| Different IDs and neither payment before order day | 4/14 | 0/735 |

Five of the 14 full pairs lack a voucher number on at least one row. Of the nine with both numbers, four reuse one and five have distinct numbers. No missing value counts as a repeat. The contrast is descriptive. Equal installments make a useful comparison but are not exchangeable with replacements. Seven full and 69 half pairs had a payment reference shared elsewhere on a payment date. We never summed payment headers. Removing the two familiar cases leaves 175 reused vouchers among 186 full pairs. Neither focal order has evidence of two cleared payments here.

**Additional checks after seeing the contrast.** Direct full agency labels matched across extracts for only one full and zero half pairs. We separately allowed exact parenthesized agency acronyms matching a unique order acronym, with exact supplier labels after uppercasing and collapsing whitespace. After also excluding same-date shared references, both familiar orders and every order in the previous screen, 134 of 140 full pairs and one of 599 half pairs reused a voucher. With one lexically first order per supplier label within each group the counts were 125/130 and 1/398. Requiring digits in both voucher references and no use on another order left 134/137 and 1/599. Shared contract placeholders would have grouped 76 full pairs together. We counted only matching nonzero contract tokens containing a digit, which can exclude real alphabetic contracts. Agency, date-pair, supplier and contract concentration checks are in the receipt. Supplier labels cannot resolve related entities or beneficial ownership.

Three of the 140 restricted full pairs have distinct known vouchers. Requiring different response IDs and consistent dates reduces the 140 to six, with one reused, two distinct and three incomplete voucher pairs. They merit reconciliation only if a public cancellation, replacement, credit or settlement trail becomes available. The [payment portal](https://vendorportal.dc.gov/dcpayments) distinguishes voucher and payment amounts. The [CFO describes cancellation information](https://app.cfo.dc.gov/services/financial/vendor_info/vendor_services.shtm) as a vendor service. We found no public clearance field in the available extracts. A repeated voucher could reflect reissue or reporting mechanics. Distinct vouchers could also reflect different obligations. No finding of loss, double clearance or misconduct follows. No new people, supplier names or transaction identifiers are released.

## Reproduction and limits

From the checkout root, the pixel environment used Python 3.12.16, NumPy 2.3.5, SciPy 1.18.1 and Pillow 13.0.0. These checks use saved receipts.

```sh
.venv-kepler/bin/python3 -B scripts/test_summer_fragment.py
.venv-kepler/bin/python3 -B scripts/robert_summer.py
```

The reference replay reads only local derived files. It reconstructs every comparison from the masks and checks each against the preserved results.

`.venv-kepler/bin/python3 -B scripts/robert_reference.py --verify`

The following read public sources on demand, without saving images. The summer acquisition prints JSON. Compare parsed results and block hashes to the dated file. Search response bytes may vary.

```sh
.venv-kepler/bin/python3 -B scripts/fragment_borders.py --verify
.venv-kepler/bin/python3 -B scripts/fragment_borders.py --follow --verify
.venv-kepler/bin/python3 -B scripts/fragment_independent.py --verify
.venv-kepler/bin/python3 -B scripts/papyrus_labels.py --verify
.venv-kepler/bin/python3 -B scripts/papyrus_interiors.py --verify
.venv-kepler/bin/python3 -B scripts/robert_summer.py --acquire
.venv-kepler/bin/python3 -B scripts/robert_reference.py --acquire
.venv-kepler/bin/python3 -B scripts/robert_classes.py --verify
```

The summer ledger packs 512 × 512 eligibility bits in row-major order, most significant bit first, then zlib and Base64. The wider check records the additional scene separately. The map file is linked and hashed. No raw imagery accompanies the results.

`python3 -B scripts/dc_two_rows.py --verify` needs the existing private local snapshots. A separate count by sorted purchase order reproduced the payment table and the previous screen membership. Outside reviewers can inspect the aggregate receipt and code, but cannot replay the transaction matches from this package alone.

## Site review scope

The four local evidence pages use aggregate measurements. The print and payment pages expose alternate comparisons with keyboard-selectable controls. The map shows measured cells, and the papyrus diagram shows numerical correlations only. To check the generated pages and shared directory without writing files, run `python3 -B scripts/summer_evidence_pages.py --check` and `python3 -B scripts/site_index.py --check`.

Candidate paths relative to the repository root, including the original experiments and the review corrections, follow.

```text
data/research/alignment-protocol-2026-12-26.md
data/research/dc-two-rows.json
data/research/fragment-alignment.json
data/research/fragment-borders.json
data/research/fragment-native.json
data/research/papyrus-interiors.json
data/research/papyrus-labels.json
data/research/robert-classes.json
data/research/robert-reference-masks.json
data/research/robert-reference.json
data/research/robert-summer.json
data/research/summer-fragment-protocol-2026-12-26.md
data/research/summer-fragment-results-2026-12-26.md
docs/contributions.html
docs/data/contributions.json
docs/dc-voucher-pairs.html
docs/index.html
docs/measurement.css
docs/navigation.js
docs/papyrus-photos.html
docs/print-recovery.html
docs/robert-island.html
scripts/dc_two_rows.py
scripts/fragment_borders.py
scripts/fragment_independent.py
scripts/papyrus_interiors.py
scripts/papyrus_labels.py
scripts/robert_classes.py
scripts/robert_reference.py
scripts/robert_summer.py
scripts/summer_evidence_pages.py
scripts/test_summer_fragment.py
```
