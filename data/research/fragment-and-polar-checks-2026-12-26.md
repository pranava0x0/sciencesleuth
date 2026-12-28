# Can a fragment matcher recognize when a piece is missing?

**Review checkpoint, 26 December 2026.** A stricter rule rejected one convincing false match in a new four-print test. It also lost seven correct joins and still joined the far right edge of one picture to its far left. On real papyrus, outline matching could identify which pieces had visible backs. Neither test recovers missing writing.

Other checks below cover [Antarctic imagery](#antarctica), [two DC orders](#payments), [Gaia](#gaia) and [source copies](#copies). These are measurements for review. No new discovery or finding of misconduct is established.

## Ten historical prints in two separate groups

[Predictions and source receipts](print-neighbors.json) · [Scoring code](../../scripts/print_neighbors.py) · [Met open access policy](https://www.metmuseum.org/policies/image-resources)

The Metropolitan Museum of Art marks all ten objects public domain. Each receipt gives the collection API record, object number, image URL and two hashes. Repeat downloads showed metadata response hash changes for 57067, 36681 and 45025 on different runs. All ten image hashes, selected catalog fields and predictions matched. We retained hashes and selected fields only, so the cause of the metadata changes is unknown. Only measurements are included here. These are digital cuts through historical woodblock prints, not historical tear lines or an attempt to infer the original arrangement of the printed sheets.

We used six images for development, including four similarly titled snow scenes to make confusion between prints possible. The scoring function sees shuffled-by-hash grayscale arrays. It receives no mount coordinates, object IDs, fragment numbers, intact image or answer file. The evaluator retains the ordering. This is algorithmic blinding. The investigator selected the works and knew the cutting scheme.

Each source was resampled to 960 × 400 before cutting, including one portrait-format scan. We dropped the top and bottom 40 rows and made twelve vertical strips. With no gap, resampling can share information across a cut. The harder version removed four pixels from each facing edge, and finally strips 3 and 8 entirely, numbering from zero. The matcher ranks every other piece in the pool by mean absolute grayscale difference between facing columns. A second score compares vertical differences along three-column averages. Each proposed match must win in both directions without a tie.

| Six-print test | True right neighbors available | Correct first choices | Correct / all mutual choices |
|---|---:|---:|---:|
| Touching, grayscale | 66 | 64 | 64 / 68 |
| Touching, differences | 66 | 6 | 5 / 6 |
| Eight pixels lost, grayscale | 66 | 57 | 47 / 54 |
| Eight pixels lost, differences | 66 | 1 | 1 / 2 |
| Also missing two strips per print, grayscale | 42 | 38 | 32 / 40 |
| Also missing two strips per print, differences | 42 | 1 | 1 / 2 |

In the last grayscale run the other 18 queries comprised 12 missing neighbors and six terminal edges. Four missing neighbors and three terminal edges produced false mutual choices. One more error displaced an available answer. For example, strip 2 of [56682](https://www.metmuseum.org/art/collection/search/56682) chose strip 4 of [36545](https://www.metmuseum.org/art/collection/search/36545), a different object.

The first replay checked choices, flags and counts only. A later rerun matched those results and supplied the first numerical receipts. For each row, `distances` gives the chosen edge cost, cheapest other outgoing cost and cheapest competing incoming cost for the chosen target, in that order. The matrix hash covers every directed cost except self-pairs in row-major order by sorted strip token, rounded to billionths as signed little-endian 64-bit integers. Rankings use unrounded costs. The earlier ledger contains no distances for comparison. A second replay matched the numerical receipts. A separate check using integer sums down each edge reproduced all 488 choices and acceptance decisions and matched all three costs per row within 0.000000000501.

### Does a larger margin help?

We compared two rules on four prints that share no object ID, accession, image URL or file hash with the six development prints. No dated record establishes that the 0.8 margin or the success criteria were fixed before scoring. This comparison is exploratory. The ledger key `held_out` denotes separate objects only. The winner must cost less than 80% of the runner-up in **both** directions. We graded both rules against zero accepted false joins and at least 14 of 28 available neighbors. The new pool had 40 queries including eight missing and four terminal neighbors. Its smaller candidate pool prevents a direct accuracy comparison to the six-print pool.

| Second group | Correct mutual joins | Correct with margin | Available |
|---|---:|---:|---:|
| [Sumida River](https://www.metmuseum.org/art/collection/search/45319) | 7 | 7 | 7 |
| [Azuma Bridge](https://www.metmuseum.org/art/collection/search/45257) | 3 | 0 | 7 |
| [Women Near a River](https://www.metmuseum.org/art/collection/search/55050) | 4 | 2 | 7 |
| [Picking Clams](https://www.metmuseum.org/art/collection/search/36681) | 5 | 3 | 7 |

**Both rules failed.** Of 23 correct first choices, ordinary mutual matching kept 19 with two errors. The margin kept 12 with one error. It removed a 7→4 false join on 55050 but retained 11→0 on 45257. A blank outer border is a plausible explanation to test. No inference from four prints to arbitrary manuscripts is warranted. A useful next test would withhold new works and independently label outer borders before scoring. Require zero false terminal joins, zero false joins across missing strips and at least half of real neighbors recovered. Keep all rejections in the denominator.

## Real papyrus, different question

[Met 545452, Heqanakht Papyrus Fragments](https://www.metmuseum.org/art/collection/search/545452) · [All scores and image hashes](heqanakht-faces.json) · [Code](../../scripts/heqanakht_faces.py)

We used the two archived public-domain photographs EG34 and EG35 from the earlier acquisition-only record. Six pieces appear in one view and three in the other. We inspected both photographs. The mirrored mounting positions supply a visual reference, not an independent museum identification. This tests **identity across faces**, not adjacency.

Within the recorded mount windows we thresholded blue below 190, closed small gaps, kept connected regions of at least 5,000 pixels and filled holes. Each silhouette was stretched to 128 × 128. Compare mirror-reflected intersection over union against all three possibilities. Require at least 0.85 overlap and at least 0.05 separation from every rival in both directions.

- The accepted pairs were 1→3, 3→2 and 4→1 with overlaps 0.9361, 0.9449 and 0.9579. The other three fronts abstained. Removing each visible back in turn left exactly the two remaining matches and no wrong calls. The same identities held at blue thresholds 180 and 200. Using unreflected masks or area alone yielded no accepted matches at 190.
- **Grading correction after scoring.** The initial key labeled the large upper-right patch sixth. By leftmost pixel it starts at x=843, before the two smaller patches at x=958 and 1276. It is fourth. We kept the initial key, scores and bounds. Matching mirrored bounding-box centers separately reproduces the corrected key. The code and scores did not use the key to rank pieces. Treat this as calibration with a corrected reference.
- The original JPEGs and fresh museum downloads differ byte for byte. Both pairs give identical dimensions and decoded RGB hashes using Pillow 13.0.0. Both reproduce the score matrices. The file-level difference remains unexplained.

<a id="antarctica"></a>
## Could we compare vegetation on the same ground each February?

**No common ground passed the chosen filter in all three years.** The test concerns one window near the Alfatar Peninsula on Robert Island. It does not measure a vegetation trend. The [greening study](https://doi.org/10.1038/s41561-024-01564-5), [coverage critique](https://doi.org/10.1038/s41561-026-02076-0) and [reply](https://doi.org/10.1038/s41561-026-02080-4) motivate the question. This is a new Sentinel-2 coverage check, separate from the Landsat study and [two-meter maps](https://www.research.ed.ac.uk/en/datasets/ndvi-maps-robert-island/).

[Scene inventory, byte ranges, hashes and counts](robert-support.json) · [Code](../../scripts/robert_support.py) · [Sentinel-2 distribution](https://registry.opendata.aws/sentinel-2-l2a-cogs/) · [Scene classification guidance](https://documentation.dataspace.copernicus.eu/FAQ.html)

Contains modified Copernicus Sentinel data (2023–2025). We used Earth Search scenes intersecting the catalog search box near the peninsula, tile 21EUL, February 1–28 each year, including the same 28 days in leap year 2024. One 10.24 km square spans easting 361440–371680 and northing 3079520–3089760 m in EPSG:32721. The footprint includes sea and ice. We read native raster blocks, about 11.9 MB for one full run excluding catalog metadata. No whole scenes were downloaded.

| Year | Scenes | Lowest scene cloud, date | Eligible 10 m samples | Above 0.2 | Locally best date | Eligible | Above 0.2 |
|---|---:|---|---:|---:|---|---:|---:|
| 2023 | 8 | Feb 12 | 0 | unavailable | Feb 19 | 532 | 0 |
| 2024 | 8 | Feb 14 | 488 | 34 | Feb 27 | 556 | 0 |
| 2025 | 9 | Feb 4 | 16,256 | 7,085 | Feb 4 | 16,256 | 7,085 |

The first rule minimizes whole-scene cloud percentage. The second, explored after the first failed, maximizes local 20 m scene-classification cells labeled vegetation or bare ground (4 or 5). Each cell supplies its eligibility to four 10 m samples. We require positive red and near-infrared values. The normalized difference vegetation index is (near-infrared − red) / (near-infrared + red). Threshold counts are diagnostics only. We used stored values because the Earth Search offset-applied flag was true. Applying the separate −0.1 reflectance metadata offset as a sensitivity check instead reduces the 2025 count above 0.2 to 522. The reflectance convention needs independent calibration before interpreting spectral values.

**The stronger check uses no reflectance values.** Taking the union of eligible classification cells within each year gives 169, 377 and 4,837 of 262,144 cells. The 2023–24 intersection is empty. Each earlier year overlaps 2025 by only three cells. Thus even a different date for every pixel cannot give a three-year comparison within these 25 masks. A zero eligible denominator means no estimate. Clouds, snow, classification errors and selection of the tile and month all limit generalization. No coverage result here settles the larger Antarctic debate.

A defensible extension would lock the footprint, include January and March, verify the scale against original products and require 100 identical 20 m cells with at least two usable dates per summer before estimating any paired change. Stop if that fails. No vegetation expansion claim without independent ground information.

<a id="payments"></a>
## Two DC orders warrant reconciliation

[Aggregate checks](dc-repeat-reconciliation.json) · [Read-only analysis](../../scripts/dc_repeat_reconcile.py) · [Order snapshot history](dc-snapshot-recheck.json) · [Original payment coverage](../../docs/data/dc-historical-payment-coverage.json)

Both orders show two payment records equal to the full order amount, with different dates, different payment references and a switch from electronic to paper. This pattern is consistent with cancellation and reissue. Neither portal extract establishes that both payments cleared. **Do not add them as losses or infer wrongdoing.**

| Public order | Order amount | Gap | Evidence and limit |
|---|---:|---:|---|
| PO665777 | $107,650 | 27 days | Two distinct vouchers, direct deposit followed by first-class mail. Retained by the current screen. |
| PO732267 | $37,520 | 63 days | Electronic followed by check. One voucher missing. Historical lead only, outside the current screen. |

1. The existing [DC procurement export](https://contracts.ocp.dc.gov/api/payments/search) has 889,324 rows. The original contract filter was ignored. We verified the saved response hash. The [screen](../../scripts/dc_payment_repeat_screen.py) groups repeated identifiers with multiple known vouchers, equal positive voucher amounts, different dates and one order and vendor label. It yields 417 groups. An identifier does not necessarily mean an invoice.
2. [Historical follow-up](../../scripts/dc_payment_repeat_verify.py) saved 29 groups on 28 orders. Reapplying the ranking to the current screen gives 25 groups, the largest amounts of at least $10,000 within 45 days. The first 25 saved groups match row for row. Four added recent groups on three orders each have just one known voucher and blank voucher entries. Keep all four visible but outside the current selection. This is a selected sample with no population rate.
3. We compared all 61 selected rows with 489 existing [vendor portal](https://vendorportal.dc.gov/api/payment/searchPublicPayments) rows by order, date, voucher and payment amounts, and available voucher and payment references, consuming each match once. There were 54 voucher matches, five weaker payment-only matches and two unmatched rows. All payment keys, including multiplicity, agree for 27 of 28 complete order slices. Both systems may share an upstream ledger. No portal invoice numbers were available. No negative voucher was observed in those slices. Voided or stopped items could be absent.
4. The [DC order layer](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16) provides a separate order amount and status. We used the hash-checked December 25 capture for 2022–25, collapsed identical order attributes and grouped version suffixes. Only nine orders had a unique usable comparison, six from the current selection and three historical. Nineteen lacked an unambiguous match. Ten rows on the nine orders have different voucher and payment totals. We summed voucher amounts only. Four orders exceeded face value on this basis, including two with missing voucher references and apparent aggregation. Only the two shown above have exactly two full-face records.
5. Both focal orders were marked received. Each had a consistent vendor label in the extract, with one and three other same-label orders respectively at that agency. Similar labels can reflect related or recurring business. They cannot establish ownership, equivalent work, campaign links or a common beneficiary. No personal or campaign records were joined. No outreach was made.

The next decisive evidence would be an existing public cancellation, replacement trail, credit or settlement record. Close a lead if the earlier payment was reversed or legitimately separate. Otherwise retain the uncertainty. The raw caches are excluded from this package. A reader without them can inspect the aggregate checks and methodology but cannot fully reproduce the transaction matches.

<a id="gaia"></a>
## Gaia coverage and a conflicting sky search

[New response ledger](../evidence/gaia-dr4/response-check.json) · [Original transcription](../evidence/gaia-dr4/query.json) · [Archive replay and validation](../../scripts/gaia_response_check.py) · [Earlier orbit checks](../evidence/gaia-koi-wobble/table_recheck_capture.json)

Data credit [ESA/Gaia/DPAC](https://gea.esac.esa.int/archive/documentation/GDR4/Miscellaneous/sec_credit_and_citation_instructions/). We replayed the recorded queries at the [Gaia archive](https://gea.esac.esa.int/archive/). The ledger contains 43 requests including retries and separate decimal-radius controls. Nine validated CSV responses are retained exactly as text with byte counts and SHA-256 hashes. There were 33 HTTP 503 responses and one timeout. Error pages are excluded. These are later checks. Original 21–22 December browser responses are still unavailable.

- Four brightness summaries and both transit parameter rows match the transcriptions by ID and numeric values. The full candidate search failed, leaving the transcribed 214-row denominator unconfirmed. We did not repeat the Kepler photometry analysis.
- For K02770.01, the original transcription reports one star 0.399 arcseconds from the center. Replaying the given expression `6/3600` returned a valid header and zero rows. The source-ID brightness query retrieved the star. Explicit decimal-radius and division checks failed, so arithmetic behavior, service behavior and transcription remain unresolved explanations. The other three position searches also failed. Three of the six four-target companion tables returned empty valid results. No absent row was inferred from a failure.
- In a different five-star query, the new acceleration response returned K01192.01, a control. Nonlinear spectroscopy and the planet table returned no rows. The orbit query failed, but the 25 December receipt records the K05833.01 control. Combining dates, the four tables contain no return for K00422.01, K01375.01 or K03811.01 in the saved checks. The remaining 121 stars were outside the recheck. This does not independently confirm any companion.

<a id="copies"></a>
## Source copies

The [source register](../evidence/source-documents/README.md) now identifies all 34 local copies among 37 entries by hash. Eight previously lacked a copy checksum. They match the [reviewed-file list](../evidence/reviewed-documents.json) and now carry masking notes. Nine copy hashes equal their recorded original hashes and 25 differ. Two changing web pages lack original hashes. This is an integrity check of copies against the register. It does not recover missing publisher bytes, certify redactions anew or validate every claim in the documents.

The earlier masking review missed nine email occurrences across two EPA requests for quotes. We privately preserved the publisher bytes and the earlier masked copies by hash. The register links each replacement to both predecessors. The [redaction check](../../scripts/epa_rfq_redaction.py) rejects email markers in extracted text and checks metadata and PDF objects. A private replay also compares word counts per page and page renders at 144 dpi outside each removed word with a two-pixel tolerance around its box. We inspected all nine areas. Apple PDFKit also extracted text from all 75 pages with no email markers. This local repair cannot recall existing downloads or erase prior revisions in Git.

## Reproduction

Run from the repository root. The pixel tests used Python 3.12, NumPy 2.3.5, SciPy 1.18.1 and Pillow 13.0.0. Network commands use curl and print JSON to standard output. No images, waveforms, private logs or raw payment data need to be added to the repository.

```sh
.venv-kepler/bin/python3 scripts/test_checkpoint_evidence.py
.venv-kepler/bin/python3 scripts/print_neighbors.py --verify
.venv-kepler/bin/python3 scripts/heqanakht_faces.py --remote
.venv-kepler/bin/python3 scripts/robert_support.py
PYTHONPATH=scripts python3 -B -c 'import gaia_response_check as g; print(g.verify())'
python3 -B scripts/source_documents.py --check
python3 -B scripts/epa_rfq_redaction.py
```

The local-only payment check is `python3 -B scripts/dc_repeat_reconcile.py`. It requires the existing order and payment caches. The optional live Gaia replay is `python3 -B scripts/gaia_response_check.py`. Later responses can differ. Preserve the dated ledger for comparison.
