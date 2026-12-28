# Reproduce the four new investigations

Use the existing scientific Python environment described in [KEPLER-METHOD.md](KEPLER-METHOD.md). These scripts require NumPy, SciPy, Astropy, Matplotlib and Pillow; there are no browser dependencies. Downloads use system Python because the local scientific environment's certificate store failed on some archive endpoints.

```sh
python3 scripts/fetch_cases.py dc
.venv-kepler/bin/python scripts/dc_purchases.py
python3 scripts/fetch_cases.py ppp
.venv-kepler/bin/python scripts/ppp_loans.py
python3 scripts/fetch_cases.py v630
.venv-kepler/bin/python scripts/stellar_outburst.py
python3 scripts/fetch_cases.py shreds
.venv-kepler/bin/python scripts/shredded.py
.venv-kepler/bin/python scripts/test_cases.py
```

The SBA input is approximately 452 MB and uses cp1252 encoding. It covers the published $150,000-and-up release, not every PPP loan. Downloaded snapshots are cached under `data/raw/new/` and excluded from git. Curated JSON includes input hashes. The source services can change; a later live download need not reproduce this snapshot byte for byte. Do not infer fraud from a match.

DC amount filtering is only a discovery screen. The displayed orders are independently queried by requisition/PO IDs without an amount filter. The overall histogram may omit revisions that moved outside the screened amount band; it is not a complete procurement population. See the actual [rule text](https://dcregs.dc.gov/Common/DCMR/RuleList.aspx?DownloadFile=E0B7545F-0000-C18D-8D69-C19C593D7E29), [OIG report, printed p30](https://oig.dc.gov/sites/default/files/DCOIG_Report_2026-ES-02.pdf#page=34), and [separate friendship-case guilty pleas](https://www.justice.gov/usao-dc/pr/former-dc-schools-employee-and-business-owner-plead-guilty-federal-charge-bid-rigging).

V630 Cas uses DASCH APASS source 11012032332196 and five cutouts centered on RA 357.2163264°, Dec 51.4608792°. Four control sources are fixed in the downloader. Pixel density is used for morphology and registration, never converted into CCD flux. Magnitudes/errors come from the archive calibration. DR7 flags are checked selectively; an uncertain catalog reference magnitude is retained and the near-limit second detection is disclosed. The first plate jacket records both its observation date and later water damage. [Shears & Poyner (2009)](https://arxiv.org/abs/0911.1326) supplies the published event history, not confirmation of the proposed 1982 event.

Shreds are actual photographs from [Razvan Ranca's sample archive](https://github.com/RazvanRanca/UnShredder/tree/master/code/SampleDocs). Registration uses the known original: rotation, scale, vertical alignment and horizontal placement. The separate edge baseline receives aligned strip pixels but no horizontal reference positions. Its 0/27 result is a failed local baseline, not an assessment of the author's published solver. The published reconstructed image contains only photographed strip pixels; missing areas are gray. No language-model completion was used. The three-strip removal experiment is one fixed example, not a general recovery rate.

## Access gaps retained for future work

- DARPA puzzle: original full-resolution download not recovered. Do not relabel this sample as DARPA.
- D1/D2: author-linked Drive IDs `1kKxC_otX00lUs1obLHGMnJda8GvEmlJM` and `1elnSscPCRBxl5PESs5YvBbdyWobi1j8m` returned 404 on 18 December 2026.
- Stasi: no open fragment corpus located. No Stasi reconstruction attempted.
- DC: V5 supply-contract terms, requisition approvals, competing quotes and invoices not recovered. Friendship links were not established for new examples.
- PPP: EINs, loan applications and recovery ledgers are absent from the public release. No eligibility/fraud determination.
- V630: no independent telescope confirmation of December 1982; unresolved neighbors and plate systematics remain possible. A first-discovery claim would need a wider literature and observation-log check.

## DC vendor-history follow-up

Run `python3 scripts/fetch_cases.py dc_deep`, then `.venv-kepler/bin/python scripts/dc_followup.py`. This removes the earlier amount restriction for the two vendor names only. The portal search and attachment routes were identified from its public application code. Contract CW107849 is from 2023; its terms cannot be applied retroactively to C1652-V5. The original contract cover was rendered with PDFium at 1.5× from page 1 of `dc-laser-2023-0.pdf`. Phelps costs were independently read from PDF page 413 of the January 2019 report and sum to $9,999. The records-request draft is unsubmitted.

## DC citywide follow-up

Run `python3 scripts/fetch_cases.py dc_citywide`, then `.venv-kepler/bin/python scripts/dc_citywide.py`; the earlier `dc` download supplies the citywide screen. This adds all-amount histories for Vision Security, Rozeta Jones and Kaari Hughs. Counts retain full PO version IDs and exclude duplicate commodity rows. The screen is not a complete procurement population.

Eleven small Vision orders were matched individually to payment vouchers. The July 2019 contracting report independently describes PO603595 and PO603596 on PDF pages 132 and 408. The larger PO614749-V4 and PO656346-V4 were joined to base-number payment searches: twelve distinct vouchers each, $2,837,713 combined, all dated before 2 June 2023. Assertions verify supplier, PO, uniqueness, PASS totals and dates. Summing voucher amounts avoids repeating combined payment totals.

The OAG memorandum was read on pages 12–13 of the B25-0315 introduction packet via the web reader; direct PDF download was blocked. The enrolled text was also checked: its operative section 2 covers option years two and four, not the introduced approval provision naming the two POs. The later July 2025 OIG DCPS report lists all four Vision option years as retroactively approved through A25-0141 on 27 June 2023 (PDF p43). The operative enrolled text and the later audit describe the approval scope differently. The June 2023 memo establishes the earlier approval problem, not that it continued indefinitely. The PASS contract field for PO656346 differs from the memo; matching is by explicit PO number. These larger orders are distinct from the C15185 small-order groups.

BEGA's redacted disposition in case 23-0007P was downloaded, hashed, rendered with PDFium, and visually checked on pages 1–2. The relationship diagram summarizes that adjudicated conflict. The settlement contains inconsistent subcontract dates, so no date-specific match to a public prime-vendor payment is claimed. It is a 2023 ethics settlement, not a newly proven criminal fraud. No personal tie was established for the three expanded vendors.

## DC full review, 2022–2025

The [report manifest](data/dc-report-inventory.json) records every recovered 2022–2025 publication from the listed OIG report catalogs and the DC Auditor report archive, across all subjects. It also includes BEGA quarterly and annual reports, attachments, and the two cited ethics settlements. The OIG archive was checked through older years; 35 FY2025 reports published in 2026 are included with their actual dates. Publication dates are distinct from spending dates. Year-only dates are retained when no exact day was established. Identical PDFs count once in the site; amended versions remain separate.

Use Python with `pypdf`, `pypdfium2`, `numpy`, `Pillow`, `rapidocr_onnxruntime` and `matplotlib` installed. The manifest is the canonical input for reproducing this snapshot; the catalog-discovery scripts are retained for auditability and may return a different inventory on a later run.

```sh
python3 scripts/dc_four_years_fetch.py
python3 scripts/dc_four_years.py
python3 scripts/dc_report_reproduce.py
python3 scripts/dc_reports_extract.py
python3 scripts/dc_ocr_jobs.py /tmp/dc-ocr-jobs.json
python3 scripts/dc_ocr.py /tmp/dc-ocr-jobs.json
python3 scripts/dc_reports_extract.py
python3 scripts/fetch_cases.py dc_review
python3 scripts/dc_review_evidence.py
python3 scripts/dc_review_figures.py
python3 scripts/test_dc_review.py
```

`dc_report_reproduce.py` verifies every PDF against its published SHA-256, failing if a source has changed. PDF text is extracted locally; PDFium handles a file that exceeded pypdf's stream limit. RapidOCR's local ONNX models process pages with fewer than 60 non-whitespace characters. OCR is used for search, not as proof of a finding. The manifest identifies OCR pages with no returned text, pages not yet processed, and keyword-hit page numbers. Text screening is not a manual reading or audit of every page. Ranked findings were checked in their primary documents, including agency responses where relevant. The final corpus has 293 distinct PDFs and 10,348 pages. OCR processed 705 pages; the 16 pages with no returned text were rendered and visually checked as blank separators or decorative covers. No pages remain unprocessed.

The complete PASS query returns about 78,000 rows; exact row and order counts for each snapshot are in `docs/data/dc-four-years.json`. The layer's timestamps carry the Eastern offset twice, so order days are computed with `scripts/dc_dates.py`, which shifts each timestamp back once more before taking the local date. Twenty-six rows without a PO identifier are excluded. Repeated commodity and agency-name joins do not represent extra purchases. For each year, the output records the raw count, retained count, date bounds and input hash. There is one current returned version per base PO; modification dates can replace original award dates. The source's description does not assure coverage below $2,500. OCP's separate contracting-activity publication archive stopped at January 2020 in the checked listing.

The screen groups positive, noncancelled POs of $10,000 or less by vendor, agency and date, then checks shared requisitions, identical descriptions or repeated $9,500–$10,000 amounts. Combined related-work totals must exceed $10,000. Revised POs are marked separately. Individual tuition/support records under agency FK0 are excluded from the vendor-splitting list. This produces 98 groups: 18 related-work groups, 65 amount-only groups and 15 revision-date checks. It cannot establish whether competition rules applied. Publicly cited supply contracts may explain multiple orders.

Seven new groups were matched to 15 PO payment searches. The Yonnet pair is on consecutive local dates and is therefore outside the same-day screen. Each voucher is unique within its PO, and voucher amounts—not repeated aggregate payment amounts—are summed. The AdBox orders total $13,620.95; recorded vouchers total $12,900.95. The $720 difference is not described as a loss. Search results may change with later payments or corrections.

MVS: the 2025 OIG DCPS report's appendix lists contracts GAGA-2022-C-0132 and GAGA-2022-C-0217 among those lacking Council approval **as of June 2024** (PDF p52). PASS POs 666063 and 666822 cite those exact contract IDs. Ten vouchers total $11,412,382.10. Those orders cover part of the contracts; this is not an allegation of nondelivery or a current approval-status finding. Robert Bobb Group: two voucher IDs named in the OIG letter independently match $69,940. Other vouchers on the same PO are excluded from that figure.

Superintendent–Relay: the signed BEGA disposition, PDF pp1–4, establishes the outside financial relationship, influence over a subordinate principal's $30,000 commitment and the $15,000 fine. Thirty Relay POs appear in the four-year snapshot; none has an exact $30,000 total. The source does not name the school, so no specific order is attributed to the conflict. The relationship figure depicts the settlement's facts, not a newly discovered criminal scheme.

Report priorities rank the usefulness of further investigation: a specific documented issue, identifiable transaction or decision, and records that could resolve the remaining question. The order screen is not a ranking of people by likelihood of misconduct. No records requests or outside messages were sent.

### Posted Bobb task order: scope correction

The recovered OCP-posted CW106438 document is signed March 9, 2023. Section 1 (PDF p2) names branding/uniforms, but Attachment A (p12) already specifies temporary personnel and operational reviews. Section 15 (p11) gives Attachment A precedence. Pages 13–14 prescribe written recommendations and progress reports; the formal deliverable table on p15 lists weekly timesheets. The document therefore does not support a simple interpretation that staffing was absent from the original posted order. This narrows that interpretation without resolving the OIG's pricing, performance and potential-waste concerns.

The official attachment URL is linked from the report-priority entry. SHA-256: `b2c6891426053fb1fbf6f2256af5db0b52b62d1c98b051fc6288f5a392c4a49a`. PDF creation/modification metadata is consistent with March 2023 but is not an immutable version history. The executed July 25 modification, master rate card, approved timesheets and work products remain unrecovered. Both named vouchers still total $69,940; no larger total is attributed to the finding. Parent independently inspected the source pages before updating the site.

## Third V630 plate, 18 December follow-up

A 19,708-exposure DASCH positional query recovered DNB3344 (8 December 1982) and a November control omitted from the target light curve. `environment_stellar_depth.py` masks the target and four reference stars before field alignment; `stellar_independent_registration.py` uses a different reference plate and 19 other point sources for a robust affine fit. The latter places the source 1.42 arcseconds from the target prediction with 3.12 arcseconds fit RMS. This is an image-registration check, not an independent instrument. `environment_stellar_deblend.py` tests Gaussian components at Gaia positions with target-present/omitted models and broader/fainter-source sensitivity. Pixel contrasts are not calibrated magnitudes or significance estimates. `stellar_depth_publish.py` renders the original pixels without generative enhancement. Full result tables and input hashes: [stellar-depth.json](data/stellar-depth.json).


## Riverdale oxygen monitoring

`environment_anacostia_longterm_fetch.py`, `environment_anacostia_longterm.py`, `environment_anacostia_longterm_validate.py`, `environment_anacostia_longterm_plot.py` and `environment_anacostia_longterm_package.py` preserve the raw source, fixed endpoint and checks. `environment_oxygen_parent_verify.py` independently rebuilds all three parameter aggregations from raw Parquet and checks every event date. `environment_oxygen_site_figure.py` renders the illustrative day. These scripts use the existing scientific Python environment. The public JSON records source URLs/hashes; the exact plan is in `data/riverdale-analysis-plan.md`. Public source files may be revised; compare their hashes with the frozen snapshot before claiming an exact reproduction. It also records selection rules, known daily-cycle research and source coverage limits. The result quantifies a monitoring consequence; it does not establish a trend or sewer-tunnel effect.

## DC purchase cards near the $5,000 goods limit (2026-12-19)

`python3 scripts/dc_card_limits.py` rebuilds `docs/data/dc-card-limits.json`, both chart SVGs and `docs/dc-card-limits.html` from compact server-side statistics in `data/evidence/dc-card-limits/`. `--fetch` refreshes those statistics from the live purchase card layer first. Every number is a count, sum or maximum computed by the ArcGIS server; no individual card rows are exported. The 2026-12-19 inputs were read from the server's JSON responses in a browser and transcribed, because the sandbox shell could not reach maps2.dcgis.dc.gov; the script asserts that year totals equal their amount bands and that every same-day group meets the screen rule. The $5,000 goods limit comes from the DCPS purchase card page (https://dcps.dc.gov/node/1320606). The card layer has no cardholder or school field, so same-day groups are a selection screen. ABC TECHNICAL SOLUTION (card descriptor) and ABC TECHNICAL SOLUTIONS INC (PASS supplier) are joined by name only.

Follow-up checks on the same page: (1) Same-day groups were counted for every comparison seller with the same HAVING rule; days per seller were tallied from the grouped response, and the ABC tally is asserted to equal the separate ABC same-day query. (2) A before/after split at 2025-10-29 compares $100-range counts at $4,900–$4,999.99 and $9,900–$9,999.99 with eight-range baselines below each, for DCPS and all other agencies. The split date comes from a reported OCP limit change ($5,000 to $10,000) that we have not confirmed from the signed policy; the page says so. (3) ABC's 2026 DCPS charges (January–November) are shown as context outside the 2022–2025 window.
## DC purchase orders just under $1 million (2026-12-19)

`python3 scripts/dc_million_line.py` rebuilds `docs/data/dc-million-line.json`, both chart SVGs and `docs/dc-million-line.html` from the frozen inputs in `data/evidence/dc-million-line/`. To refresh those inputs, run `python3 scripts/dc_four_years_fetch.py`, then `python3 scripts/dc_million_fetch.py`, then `python3 scripts/dc_million_line.py --freeze`. The frozen order file holds every 2022–2025 order from $800,000 to $1,199,999.99 plus all SAMU Foundation and Washington Humane Society orders. Council records come from the LIMS search API: one document search per quoted contract number, counted only when the title or returned excerpt contains the exact number, because the search also returns near matches (CW115321 returns CW110321). The $1 million rule is D.C. Code § 1-204.51(b); § 2-352.02(e) covers letter contracts. SAMU paid totals use the payment search by supplier name; per-order paid totals for the other orders are not published because eight orders return the same voucher number on more than one payment date.

## DC purchase orders at or just under $100,000 (2026-12-19)

`python3 scripts/dc_100k_line.py` rebuilds `docs/data/dc-100k-line.json`, both chart SVGs and `docs/dc-100k-line.html` from the frozen inputs in `data/evidence/dc-100k-line/`; `scripts/dc_100k_fetch.py` then `--freeze` refresh them. The limit is read from D.C. Code § 2-354.07(a) and 27 DCMR § 1800.1 (quoted in `rules.json`): exactly $100,000 is inside the small-purchase limit, so it is charted as its own bar. Near-limit orders are split by contract field (a number, none, or text only) because an order under an earlier competed contract is not a new small purchase. Repeat groups are same vendor, agency and fiscal year, two or more orders from $99,000 to $99,999.99, no contract named, combined over $100,000. The two examples were checked against the city's payment and contract searches by order number. The DCMR text came from an earlier downloaded copy because the dcregs text link is a form postback.

## DC year-end order timing (2026-12-19)

`python3 scripts/dc_year_end.py` rebuilds `docs/data/dc-year-end.json`, both chart SVGs and `docs/dc-year-end.html` from the frozen inputs in `data/evidence/dc-year-end/`; `scripts/dc_year_end_fetch.py` then `--freeze` refresh them. Orders are deduplicated by order number; the fiscal year comes from the order date (1 October–30 September), not the FISCALYEAR field, which disagrees on 170 rows; only fiscal years 2023–2025 are complete. Shares are computed for the final 14 days (17–30 September) and for September, separately for first orders and for revisions (order numbers ending -Vn), because a revised order shows its revision date. The payment search was queried by order number for final-14-day first orders of the three top agencies and for an equal number of their other first orders, and compared by days from order date to first voucher. A payment made under another order number is not found by that search.

## Maryland Board of Public Works line (md-board-line)

Placebo-boundary heaping test: instead of judging a pile-up at one line, compute the same ratio (records just under the line divided by the mean of the two neighboring ranges) at every $10,000 boundary across a wide span, and report how many boundaries show a larger ratio. Round-number spikes such as exactly $200,000 are counted separately from the just-under range. The source has only annual agency-vendor payment totals, so repeated awards within 12 months cannot be tested. A small standard-library PDF text extractor searches Board agendas for named vendors; unreadable agendas are counted and disclosed.

## Virginia purchase limits (va-purchase-limits)

`scripts/va_purchase_limits_fetch.py` downloads the four eVA fiscal-year files (about 4 GB) and the rule documents. `scripts/va_purchase_limits.py --freeze` loads all lines into a scratch SQLite file, keeps the latest row per order line, groups amended versions (-V2, -V3) into one order, and sorts orders into three kinds: imported, against a contract, and no contract number. It writes counts in ranges of 1% of each limit, 23 round-number controls, per-agency counts, vendor pairs, same-day order groups and two examples as about 165 KB of JSON. The default run rebuilds the chart, results file and page from those inputs alone. Buyer and requester fields are never read.

## Washington direct-buy limit and sole source (wa-sole-source)

Washington agencies report contracts to the Department of Enterprise Services each fiscal year, published on data.wa.gov (four fiscal years, 313,176 rows). The script collapses rows to contracts by agency number plus contract number and keeps the first-reported amount for contracts that started in FY2022-25. It counts contracts at or just under, and just above, a purchasing limit in $1,000 ranges that include their upper edge, and repeats the same ratio at ten other multiples of $5,000 as a placebo. For sole-source and emergency contracts it uses each contract's largest reported amount, never summed. It flags payees with sole-source starts in three or more fiscal years, and sole-source contracts whose later amount is at least twice the first and at least $100,000 higher. Payee names that do not look like organizations are withheld at freeze time.

## Washington tide-gauge flood days (dc-tide-floods)

Counts days with any hourly NOAA water level above the station's minor-flood level, then separates three explanations. (1) Gaps: only years with at least 90% of days observed (at least 20 of 24 hours) enter averages and tests. (2) River floods: Potomac flow at Little Falls (USGS 01646500) at or above its 95th percentile, same day or day before, marks a flood day as river-driven, with 90th and 99th percentile sensitivity. (3) Sea level: a deseasonalized linear trend from monthly means is subtracted from each daily maximum and flood days are recounted. Trends are checked with Mann-Kendall and fixed-seed permutation tests, and counts are compared with NOAA's published annual counts. Baltimore and Annapolis run the same pipeline with their own levels.

## Cherry blossom peak and temperature (cherry-bloom)

Peak-bloom dates (George Mason contest file, checked against the EPA indicator file and the Park Service table) are set against NOAA daily temperatures. The downtown Weather Bureau record (1921-1941) is joined to Reagan National (1942 onward) with mean daily-high and daily-low offsets from the 1942-1965 overlap. Two models are fitted on 1921-1999 only and frozen: a least-squares line of bloom day on the February-March mean temperature, and a first-day-over-threshold rule on degree-days accumulated from 1 January. Both are scored on 2000-2026 against the pre-2000 mean date and a pre-2000 year-trend line. A second version of the line uses only 1 February to 14 March, before any peak on record, because the full window runs past the bloom in some years.

## Washington heat record (dc-heat-record)

`scripts/dc_heat_record_fetch.py` saves NOAA daily-summaries responses (TMAX, TMIN, `units=standard`, quality-flag attributes) for Reagan National (USW00013743), Dulles (USW00093738), BWI (USW00093721), Martinsburg (USW00013734) and Beltsville (USC00180700), 1960-2025 in 20-year pieces, plus a `units=metric` copy of 2020-2025 for a unit check and the HOMR station histories, under a dated folder in `data/raw/new/dc-heat-record/` with URLs and SHA-256 hashes. `scripts/dc_heat_record.py --freeze` verifies the hashes, blanks flagged values and writes gzipped daily files, the HOMR extract and the unit check to `data/evidence/dc-heat-record/`. The default run reads only those files. Design, fixed before counting: 1961-2025; a day counts only if every station in the comparison has an unflagged high and low; a year needs at least 330 such days and 138 of the 153 May-September days; 90°F days and 75°F nights are the main measures, 95°F and 70°F secondary. The statistic is the Theil-Sen slope of National's count minus the reference count (or the average of the four), with a 5-year moving-block bootstrap (2,000 resamples, fixed seed). Sensitivity checks: each reference alone, 2014-2015 removed, and pairs of years restricted to periods between HOMR breaks. Three further intervals for the main comparison (3-year blocks, residual block bootstrap, least squares with a Newey-West error) were added after the results were seen. A step check compares monthly National-minus-reference anomalies in January 2014-July 2015 with the rest of 2010-2019.

## Anacostia tunnels and oxygen (river-tunnels)

An interrupted time series from public data only. The outcome is the share of June-September surface oxygen readings below 5 mg/L at 10 tidal Anacostia stations, with the tidal Potomac as the control without a tunnel and an upstream USGS gauge as a second control scored with the earlier river-oxygen low-day test. A straight-line model on summer water temperature and log flow is fitted to years before 2018 and used to predict each later summer, with 95% prediction ranges. The before-and-after gap against the Potomac gets a seeded year-resampling interval. Each opening is a separate break (28 March 2018, 15 September 2023).

## Two more Kepler candidates (kepler-two-more)

`scripts/kepler_two_more.py --freeze` (NumPy, SciPy, Astropy) reads cached MAST files and runs the unchanged `kepler_pixels.py` and `kepler_results.py` code with only the period, epoch, duration and folder replaced for each target. It stores per-quarter pixel images, light-curve windows around the transits and at half an orbit, and the position, bootstrap and Gaia-neighbor fit results as compact JSON. The default mode (standard library only) refits the light curves, checks them against the original NumPy results frozen alongside, applies fixed verdict rules and rebuilds the JSON, two charts and the page.

## Vanished-star candidates on independent plates (vanished-stars)

For each published position the script re-measures the Palomar red and blue Digitized Sky Survey cutouts, using a median and median-absolute-deviation background and a 3x3 smoothed peak of at least 5 sigma within 6 arcseconds. It matches Gaia DR3 at the plate position and with proper motion moved back to the plate date, and Pan-STARRS DR2 within 5 arcseconds. It lists Harvard DASCH exposures within three years of the Palomar plate and calls a plate deep enough when its limit is at least 0.5 magnitude fainter than the candidate, measures up to three such plates the same way, and checks whether similar-brightness Gaia stars are recovered in each stamp. Freezing needs NumPy and Astropy; the rebuild is standard library only.

## T Coronae Borealis before its 1946 eruption (tcrb-dip)

A reproduction of Schaefer (2023). `scripts/tcrb_dip_fetch.py` saves dated DASCH DR7 API responses (reference catalogue, lightcurves of T CrB and four comparison stars) with request bodies and SHA-256 checksums under the git-ignored raw folder; `scripts/tcrb_dip.py --freeze` keeps the 1940–1946 rows as compact JSON, and the default run rebuilds results, two SVG charts and the page with the standard library. Detections pass the daschlab standard AFLAGS rejections plus the suspected-defect flag, a clean local calibration bin, calibration uncertainty at most 0.5 mag and a fitted position within 15 arcsec; meteor-camera and red or yellow series are rejected. Magnitudes are averaged in 113.78-day bins (half the orbit) counted back from JD 2431860.0, needing three plates a bin. Fade = mean of dip bins (three bins before the eruption) minus mean of baseline bins (December 1942 to November 1944); it counts if its one-sided 95% lower bound, both raw and after subtracting the comparison stars' median change on T CrB's own plates, is at least 0.30 mag. Sensitivity checks: a six-month dip window, an earlier baseline, keeping close-to-limit detections, and including meteor plates.

## Federal simplified acquisition threshold (federal-sat)

`scripts/federal_sat_fetch.py` saves the Federal Register rule (90 FR 41872) and one USAspending transaction download per month, October 2023 to August 2026 (contract types A–D, award totals $50,000 to $20 million, 18 columns, no recipient fields), plus March 2024 and March 2026 without the amount filter, under `data/raw/new/federal-sat/`. Every request URL and body is logged. `scripts/federal_sat.py --freeze` keeps base transactions (modification number 0), counts their obligated amounts in $2,500 ranges from $150,000.01 to $450,000 per awarding sub-agency-month, and writes about 800 KB of JSON to `data/evidence/federal-sat/`. The default run computes times-the-baseline (the $2,500 just under or at an amount divided by the mean of the eight ranges from $25,000 to $5,000 below) at $250,000, $350,000 and the round controls, bootstrap intervals over sub-agency-months, a scan of every multiple of $10,000, and the share of awards coded as simplified acquisitions.

## Landslide waves in fjords (fjord-waves)

`scripts/fjord_waves.py` rebuilds the results file, two charts and the page from the tables in `data/evidence/fjord-waves/` with the standard library. In the second archived run, an alarm at any scored checkpoint through 30 minutes counts once per distinct strong earthquake across qualifying sites. This gives 5/48 (10.42%), above the 10% limit. Counting pairs gives 5/50. The saved scores used later data and cannot establish live warning performance. See the [evidence notes](https://github.com/pranava0x0/sciencesleuth/tree/main/data/evidence/fjord-waves) for the separate checkpoint scorer, matched January comparison and archive limitations. The wave formula was fixed on 49 cases before the 25 test cases were scored. The slope check pairs the clearest July to September Sentinel-2 photo of 2021 and 2026 (or a neighbouring year) for each of 239 mapped slopes, marked by an AI model that was not told how many known slides were hidden among them, or which. The collapse rate divides by the years between photos for readable slopes only, ends at the collapse date for the slope that failed, and has a 95% Jeffreys range. The archived rule counts 1/10 dry slides when either Assapaat clock can trigger. Using the paper’s 07:04 UTC clock gives 0/10. In the evidence folder, `code/sensor-rerun.js` scores new records at fixed checkpoints. `code/tracy-pilot.js` runs the separate matched comparison. The archived batch code is at `4670f2a`. Original time series are unavailable here.

## Fireballs in flight (fireballs-in-flight)

`scripts/fireballs_in_flight_fetch.py` (NumPy, h5py) reads NOAA's public GOES-16, 17 and 18 full-disk files with range requests and saves raw pixel counts for a square about 50 km wide around each of three listed fireballs, in all 16 bands, for the picture during the fireball and those ten minutes before and after. It also saves the matching Himawari-8 band 12 crop (2021) and GOES-16 lightning-mapper events (2020), about 1 MB in all under `data/evidence/fireballs-in-flight/`. `scripts/fireballs_in_flight.py` (standard library) subtracts the brighter neighbouring frame and a 15-by-15-pixel median, groups pixels at least 4 noise units bright with a peak of at least 5, and fits a straight line to the brightness-weighted positions against the band times. It tries every order of the band times, finds the 2021 height from the closest approach of two lines of sight, and rebuilds the JSON, two SVG charts and the page. `--check` compares the saved files with a fresh build. `scripts/fireballs_in_flight_search.py` (standard library, network) repeats the list search: 247 GOES and 124 Himawari pairings, with the gap between the camera's look and the listed time for each, in `search.csv`. The closest rejected match (Himawari-9, 18 June 2024) is saved in `near-miss-2024.json`.
