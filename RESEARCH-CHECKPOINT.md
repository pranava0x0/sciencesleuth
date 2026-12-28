# Research stopping point

Saved 19 December 2026. Research is paused. Keep this work in a draft pull
request; do not merge or publish it without a subsequent instruction.

The live site already includes commits `e730246`, `c699ff3` and `f85a649` on
`main`: shared mobile navigation, shorter investigation introductions, explicit
prior-investigation status, the electrical-card-charge explanation, and the
V630 source-identification limitations. This checkpoint preserves the later
research scripts and data, not another deployment.

## Resume here

1. Review the draft's research outputs before adding any new claims to the site.
   Read `EDITORIAL.md`. A machine flag is not an official finding; an old audit
   is not a new discovery. Keep agency responses and failed checks visible.
2. Finish the DC school archive's optical character recognition (OCR). The last
   saved run processed 1,292 additional pages and stopped at its time limit.
   Resume with `.venv-ocr/bin/python scripts/dcps_archive_ocr.py`.
   Native extraction retained 300 sole-source attachments from 277 notices;
   one PDF could not be parsed. The separate solicitation archive has 938
   attachments from 185 notice pages. These are linked-archive inventories,
   not proof of comprehensive awards or a manual review of every page.
3. Review `docs/data/dc-fy25-payment-crosscheck.json`. The DC Auditor's cleared
   annual recipient totals provide a benchmark beyond the partial payment
   portal. Resolve repeated voucher/check groups for Bayne and Stockbridge;
   do not add repeated rows or attribute annual totals to one project.
4. Continue the public financial-disclosure check. Local public indexes cover
   DC Public Schools filing years 2022–2025; 13 selected filings were acquired.
   Extract officials' outside employment/business roles, verify identities and
   dates, then compare relevant contractors. No new conflict has been established.
   Do not publish household details or infer a relationship from a shared name.
5. Review the independent K07833.01 imaging test before updating `kepler.html`.
   Pan-STARRS images do not exclude a close, faint eclipsing companion. The
   frozen recovery test failed at separations of one arcsecond and below.
   No Kepler-to-g/r color conversion or planet confirmation is justified.
6. Review the completed shredded-paper benchmark scores (Louisiana State
   University DocDataset, three physically shredded pages). Two different
   solvers were run and must not be mixed.
   - Our own edge solver (`scripts/shred_blind_edges.py`): 19/26 adjacent joins
     on the development page, where the best of eight settings was chosen with
     the answers visible, then 10/93 on the two held-out pages with that
     setting frozen (4/55 and 6/38). The earlier texture solver got 4/93 and
     raw edge matching 3/93. A random order gets about 1 join per page. This
     is the only held-out result. Rerun on 20 December 2026 from a fresh
     download of the dataset: same counts.
   - The published solver by Liang and Li (2019), ported and run here: 27/38
     on the third page (sanitized replica), 23/26 on the development page, and
     19/22 testable joins with two strips removed from that same page. These
     are not our method and not a held-out test: the settings differ per page
     and are the ones the authors report for these same three pages in their
     README. The second page's run was interrupted and has no score. The
     score files stayed under `data/raw` and are not in this checkout, so
     these three numbers were not rechecked.
   These are benchmark results, not a newly reconstructed historical document.
   Preserve terminal-stage scoring rather than selecting a better earlier stage.

## Update after PR 1 merged (19 December 2026)

PR 1 is merged and live: `dc-card-limits.html` (card charges just under
$5,000, ABC Technical Solutions at DCPS and DDOT) and `dc-million-line.html`
(purchase orders just under $1 million). This branch now includes `main`.
Settled overlaps:

- `scripts/dc_million_fetch.py` existed in both pull requests. The copy from
  `main`, which builds the published $1 million page, replaced this branch's
  earlier copy.
- The 2003 DC Auditor DCPS splitting finding starts on printed page 11 (PDF
  page 19), after the page-10 footer; the $2,500 limit footnote is on page 10.
  `dc-dcps-card-splitting-history.json` now matches the published page.
- The card page's audit list now includes the 2005 follow-up from this case
  (cards closed July 2003; recovery not pursued), checked against DCA1405.pdf.
- The citywide card-limit increase to $10,000 is now sourced to OCP's FY2026
  Performance Plan (section 5.6, page 12). The October 29, 2025 effective date
  from the oversight attachment is still unconfirmed.
- The Bayne order group is not repeated on the card page; the Bayne case file
  here stays the place for that work.

Not yet reconciled, and worth doing before publishing more from this branch:

- `dc-council-contract-history.json` (full Council contract catalog) and the
  $1 million page's own Council searches in `data/evidence/dc-million-line/`
  use the same source differently. Prefer one catalog and rerun the $1 million
  match against it.
- `dc-cfsa-letter-contract-history.json` is the historical case behind the
  $1 million page's note on letter contracts; link it there if it is published.
- The FEMS 2004 card-splitting case was not added to the card page because the
  only copy found is an archived PDF that could not be reopened on 19 December.
  Reopened on 21 December: it is Inspector General report OIG No. 02-1-03MA
  (4 May 2004), not an Auditor report ([archived PDF](https://web.archive.org/web/20040908133444id_/http://oig.dc.gov:80/news/PDF/release/FEMS_Procurement_Report_Final.pdf), PDF p. 1). The
  SHA-256 matches `dc-fems-card-splitting-history.json`; the splitting text is on
  PDF pp. 18-20 (p. 20: six transactions of $2,499.70; 15 of 22 sampled
  cardholders split purchases). A past official finding, not a new one.
- The $1 million page's mobile chart cut off its dashed-line note at 500 px; fixed here by wrapping it onto two lines (not yet live).
- The Council catalog confirms the $1 million page's CA25-0055 (28 February 2023) for the Humane Rescue Alliance. CA25-0403 (15 September 2023) is Modification M0002 to CW104540 for part of option period one, not to exceed $4,785,522, 1 October 2023 to 30 June 2024 ([introduction PDF](https://lims.dccouncil.gov/downloads/LIMS/53765/Introduction/CA25-0403-Introduction.pdf?Id=174604), p. 1). The 19 September 2023 $3,112,724 order equals the base period, which the same filing says was approved as CA25-0055 (p. 3). CA25-0403 is not the approval for the $3.1m order; the $1 million page needs no change.
- The card page now cites the OCP contracts portal (26 ABC contracts, none at DCPS, no C16077) and an empty Council catalog search for the company.

### Independent checks added later on 19 December

Each is stored as `independent_checks` in the file named; the rebuild scripts
for Bayne, teacher cards, FY2025 payments, DHS, CFSA and TCP keep them.

- Bayne/Kramer: all three February 2025 orders cite contract N/A in PASS and
  were entered within 24 minutes. CW96185 is background, not the cited contract.
- FY2025 Auditor payments: all eight recipient totals match the CSV. ABC
  Technical Solutions Inc received $6,578,158 (rank 316); the card page now
  carries that figure as a hand capture.
- DHS OIG 21-00708: figures and the PDF page 34 anchor confirmed.
- CFSA: Auditor Table II matches; Table I adds two no-ceiling memoranda
  ($847,857.74 paid), kept separate from the letter contracts.
- Housing trust fund recommendation 10: closed and unresolved. The viewer
  shows the row on PDF page 43, not the recorded 44.
- TCP homeless services: duplicate-payment categories and the LRSP recovery
  confirmed; "not competitively bid" for the ten self-managed services is a
  paraphrase of "without written agreements".
- Card coverage: UDC card rows stop in 2013 (so the 2022 BEGA purchase cannot
  be checked there), and the layer holds 28,554 FY2025 charges against OCP's
  stated 33,000 transactions.
- Card layer gaps: December 2024 has 87 rows and February 2023 has 201,
  against 1,700 to 5,200 in other recent months; several 2019 to 2021 months
  are thin too (`data/evidence/dc-card-limits/monthly-counts.json`). The
  missing December explains much of the FY2025 gap against OCP's 33,000. Any
  page that counts card charges by year should note these months.
  The purchase-order layer shows no such hole: no month from January 2022 to
  November 2026 has fewer than 800 rows (yearly rows 15,861 to 22,111).
- OCP's FY2025 performance report still describes P-card single purchases as
  under $5,000 (section 5.5), which fits a limit change in fiscal 2026.
- Second round: Bayne, housing trust (PDF page 43) and TCP wording corrected
  in their files; DYRS card rows and two Auditor cover dates confirmed; 28 of
  29 key claims in the construction-terms, Eliot-Hine, snow, streetcar and
  OAH settlement files confirmed (the BEGA spreadsheet dates could not be
  reopened). The $10,000 limit's October 29, 2025 date rests only on LIMS
  hearing attachment 150FE589-4E5E-4EB6-9B52-6764F4F6742B, page 252, which
  downloads rather than opens here. Read on 21 December: the row says "went
  into effect 10/29/2025"; its end-date column reads 10/29/26. Still one source.
- Library spot check (`docs/data/dc-history-library-spotcheck.json`): 25 random
  entries all exist with matching titles; 6 dates differ from the document
  (five OIG catalog dates off by one or two days, one Auditor WordPress date
  off by ten months). Cite document dates, not catalog dates.
  Four of the five OIG dates are exactly one day early. The OIG listing
  itself shows the earlier date (Child Care Subsidy Voucher inspection listed
  02/07/2021, letter dated February 8, 2021), so `parse_oig` is not the cause.
  The records search now labels these as listing dates.
  A second sample of 30 OIG entries: 17 same day, 11 one day early (10 of
  them from 2013 to 2021), 2 later; every entry from 2024 on matches.
- Third round (after "keep going"):
  - Carried forward from the PR 1 branch: the $100,000 page (d593452) and
    the fiscal-year-end page (e05a9be), pushed there after PR 1 merged and
    never on main. Their tests pass in this branch.
  - Card page: other agencies pile up under $2,500 about as much as DCPS
    (3.7 vs 3.9 times); their same-day groups are mostly Tenant Advocate
    hotel stays and registrations. Agencies with earlier splitting findings:
    Fire and EMS 7.2 times under $5,000, DCPS 6.9, Human Services 4.0.
  - New page `dc-vendors.html` (ABC Technical, Bayne, MDM, SAMU) from
    `data/evidence/dc-vendors/profiles.json`.
  - Purchase-order layer repeats every DYRS order with a blank agency (660
    rows, $118.2m twice). The published builds keep one row per PO number.
  - Carried-page fixes: the year-end page no longer credits the OIG with the
    delivery-date test (it is our next step); the $100,000 page says "over
    $10,000 and up to $100,000", keeps the status "Canceling" like the other order pages (633 with PO694811, 632 without), and
    notes that several same-vendor groups are plainly separate purchases.
  - Card page: charges from $4,000 to $4,999.99 went from 3-11 a month
    (Jan-Aug 2014) to a 21-32% share from October 2014, which fits a higher
    single-purchase limit around the start of fiscal 2015. The FY2014 OCP
    budget chapter still says "under $2,500"; the FY2015 chapter drops the
    figure; OCP's March 2015 testimony mentions "new limits". No policy found.
    CFSA's 2010 card policy set a $2,500 single purchase limit.
  - Fire and EMS: 4 days before the $10,000 change with two or more Bound
    Tree Medical charges together over $5,000, each at or under it (largest
    $14,909.48 on 2023-10-24). No invoices seen.
- Fifth round (expert red flags, 19 Dec): new `dc-card-outliers.html` from
  `data/evidence/dc-card-outliers/`. 87 card charges over $10,000 in
  2022-2025 ($2.4m). Public Works: ten $88,300 charges and one $35,320 on
  2023-04-26 with "MASTERS" (auto dealer code), $918,320, record numbers
  mostly sequential, no matching purchase order. Police: nine $24,960 US Mint
  coin sales charges 2022-11-28 to 12-01 plus $16,000 in May 2023. Identical
  same-day charges are mostly Tenant Advocate hotels, fees and rebills.
  Watched merchant codes total about $360,000. Taxonomy of 16 categories is
  kept outside the repo.
  - $10,000 start date: OCP testimony (Feb and Apr 2026), the FY2025 PAR and
    the Public Works committee's FY27 budget report do not give it.
- The 2004 FEMS report was reopened on 21 December: OIG No. 02-1-03MA, 4 May 2004 ([archived PDF](https://web.archive.org/web/20040908133444id_/http://oig.dc.gov:80/news/PDF/release/FEMS_Procurement_Report_Final.pdf), PDF pp. 1, 18-20). Only the web.archive.org copy exists; the oig.dc.gov address returns 404.
- $1 million page vs the Council catalog: of the 106 near-$1 million orders the
  page lists with no Council record by contract number, 38 (30 vendors) have a
  Council contract filing naming the same vendor within 400 days of the order
  (`docs/data/dc-million-council-catalog-crosscheck.json`, built by
  `scripts/dc_million_catalog_crosscheck.py`). Reading the 42 filings' contract
  summaries showed only two real matches: Blue Skye (PO720672, CA25-1055) and
  Winmar (PO692314-V2, a $990,000 letter contract folded into CA25-0571). The
  other 26 filings cover different contracts with the same vendor, and 10
  orders have none in the window, so the page's 'no record' result mostly
  stands. Two rows on the page could be marked as found.
  The catalog has no title naming SAMU or migrant services at all, which agrees
  with the page's SAMU finding. CW113915 is on the OCP contracts portal ("All
  Migrant Service", Human Services, $5,956,700.52, 1 February 2024 to 31
  January 2025, awarded 4 January 2024, set-aside, no documents posted;
  [portal record](https://contracts.ocp.dc.gov/api/contracts/details?id=Q1cxMTM5MTXCpkJhc2UgUGVyaW9k)).
  No Council record naming CW113915 or CW119312 was found; that absence is not a finding.

## Local evidence locations

Raw files remain in this workspace and are excluded from Git. Do not delete or
regenerate them in place to make a fresh rerun.

| Work | Location |
| --- | --- |
| DC purchase orders and payment snapshot | `data/raw/new/history/research.sqlite` |
| Government card transactions | `data/raw/new/purchase-cards/` |
| DC school sole-source notices | `data/raw/new/history/dcps-sole-source/` |
| DC school solicitations | `data/raw/new/history/dcps-solicitations/` |
| Agency card explanations and annual payment benchmark | `data/raw/new/history/pcard-context/` |
| Public disclosure indexes and selected filings | `data/raw/new/history/dc-official-interests/` |
| Kepler archival imaging and validation | `rawdata/raw/new/kepler-imaging/` |
| Riverdale field-profile counterevidence | `rawdata/raw/new/environment/riverdale2024/` |
| Shredded-paper runs and independent scoring | `data/raw/new/shred-blind/` |
| Authentic papyrus tests | `data/raw/new/shred-met/` |

Additional DC leads remain unverified: the preferred technology-vendor
qualification rules, the American Express school purchasing program, and the
2022 Stockbridge arts-supply sole-source purchase. Proposed terms, purchase
orders, payments and delivery evidence must stay distinct.

The Tabby's-star follow-up reached acquisition/research only. No new outcome
test or discovery is established. Met/Lisht papyrus work has no confirmed join
or recovered text. Restricted archive photographs, external solver sources,
binaries and trained model files are not included in the PR.

## Review and execution status

The research agents stopped after a usage-limit interruption. Background
computations subsequently saved the benchmark scores above. At checkpoint
inspection, no matching solver/OCR research processes remained. The scheduled
heartbeat was paused. This is not a claim of eight uninterrupted hours of
active model investigation.

Static checks parsed 123 pending Python files and 23 JSON files. The existing
15 data/publication tests passed before this checkpoint and were rerun for it.
The review found that the shredded-input acquisition script deleted existing
inputs on rerun. It now refuses to overwrite them; an isolated temporary-file
check verified that it preserves the input and makes no network request.

These checks do not independently validate every scientific result or make the
raw-data-dependent pipelines runnable from a clean clone. Full research review,
source reconciliation and any new mobile-page review remain prerequisites to
publication. No merge is authorized by this checkpoint.

## Sixth round: automated checks (19 Dec 2026)

- `scripts/detectors/` holds one module per testable category: card_bunching, card_splits, card_over_limit, card_identical, card_merchant_categories, weekend_holiday, repeat_findings, order_revisions, order_labels, vendor_share. Each lists its thresholds in `PARAMS`.
- `python3 scripts/run_detectors.py` reads `data/evidence/detectors/` and writes `docs/data/detectors/<date>/`; `--fetch` refreshes inputs from the ArcGIS layers (not run here: the sandbox cannot reach the host; inputs were read in a browser). `--only`, `--list` also work.
- `python3 scripts/test_detectors.py`: 18 tests (synthetic rules plus frozen figures).
- Page `docs/dc-detectors.html` built by `scripts/dc_detectors_page.py`; linked from `dc-review.html`.
- Order layer facts found here: its id field is OBJECT_ID (OBJECTID errors 400); 1,911 orders in 2022-2025 have a zero total (left out); `AGENCY_ACRONYM <> ''` in a where clause returns nothing, so the universe uses `IS NOT NULL`.
- Year-end and approval-line categories stay with `dc_year_end.py`, `dc_100k_line.py` and `dc_million_line.py`.
- Open: run `--fetch` from a machine that can reach maps2.dcgis.dc.gov to confirm each saved input matches the code's query; first versions of heavily revised orders need a records request.

## Threshold checks and next states (20 Dec 2026)

Notes from the session that built the $1 million, $100,000 and fiscal-year-end pages. Nothing here is a finding of wrongdoing.

**Done and where it is**
- `dc-million-line.html` is on `main` (merged with PR 1). `dc-100k-line.html` and `dc-year-end.html` were pushed to the PR 1 branch after it merged and are carried in this branch only; they are not live.
- Each check has one build script, frozen inputs under `data/evidence/<name>/` and a test file: `scripts/dc_million_line.py`, `scripts/dc_100k_line.py`, `scripts/dc_year_end.py`. A `--freeze` run needs the raw purchase-order download; set `SLEUTH_RAW` to the folder that holds `dc-all-2022.json` to `dc-all-2025.json`.

**Things learned that change later work**
- Revised orders (numbers ending `-Vn`) show their revision date. 77.6% of the dollars dated in the last 14 days of the fiscal year are revisions (after the order-date correction), so timing counts must use first orders.
- The Council search (LIMS) returns near matches: a search for CW115321 returns CW110321. Count a record only when its title or returned text holds the exact number.
- The payment search by order number returns the same voucher number on more than one payment date for eight of the 215 near-$1 million orders. Per-order paid totals were left off that page for this reason; SAMU's vouchers are unique and are shown.
- LIMS PDF downloads return HTTP 406 to scripts. Act text on the $1 million page is the excerpt returned by the search.
- The purchase-order contract field is typed by hand ("TBD", "CW11932", "SMALL PURCHASE"). A cited number is not proof of a competed contract.

**Open leads, each needing records not yet read**
- SAMU First Response: why January to April 2024 were four separate contracts at $992,874.51, and whether any Council filing covers CW119312. CW119312 itself is a one-month $677,000 contract for August 2024 ([portal record](https://contracts.ocp.dc.gov/api/contracts/details?id=Q1cxMTkzMTLCpkJhc2UgUGVyaW9k)); $6.3m is the total of 12 orders that cite the number.
- State education office and CitySchools Collaborative: two $99,900 training orders on consecutive days in September 2024, no contract named. Quotations or a sole-source finding would settle it.
- General Services: 31 of 326 year-end first orders show no payment under their own number, against 6 of 326 other orders. Needs receiving records.
- Fire and EMS PO713764 ("URGENT FY24 YEAR END", $84,408): no payment; the same amount was paid under PO721366 in February 2025. Unknown whether one replaced the other.
- Not looked into: the 142 arts-services orders placed in the final 14 days; four of the six repeat groups on the $100,000 page.

**Not started: the same threshold method in three states**
Planned as one page each, same file pattern, a null result is acceptable and should be published as one.
- Virginia, `va-purchase-limits`: eVA purchase orders from data.virginia.gov, 2022–2025, summed to order level. Thresholds to verify in Va. Code § 2.2-4303 G and the Agency Procurement and Surplus Property Manual before measuring (single-quote and small-purchase limits, with their effective dates). Use the procurement-type and contract fields to separate orders against existing contracts.
- Maryland, `md-board-line`: contracts just under the $200,000 Board of Public Works approval level and the $50,000 small-procurement limit. Candidate sources: opendata.maryland.gov, eMMA public awards, Board agendas. Verify both thresholds and their dates in COMAR 21.05.07 and the Board's advisories.
- Washington, `wa-sole-source`: the agency contract reports that the Department of Enterprise Services publishes on data.wa.gov under RCW 39.26.210. Two measures: amounts just under the direct-buy limit, and each agency's share of sole-source and emergency contracts, including repeat sole-source awards to one vendor. Verify the limits in the department's policies first.

## New science ideas (20 Dec 2026, proposals only)

None of these has been run. Data access is from memory of the public sources and must be confirmed before any work. Each needs a control and a stated null result.

1. **Washington tide gauge: have high-tide flood days multiplied?** NOAA station 8594900 (Washington, DC), hourly water levels since 1931, open API. Count days above the NOAA minor-flood threshold per year; separate sea-level rise from river floods using the Little Falls stream gauge. Control: Baltimore and Annapolis gauges.
2. **Did the Anacostia tunnels reduce low-oxygen days?** Follows `river-oxygen.html`. Interrupted time series around the tunnel openings (March 2018 and September 2023), using continuous dissolved-oxygen records. Control: a tributary site upstream of the sewer outfalls, and summer temperature and flow.
3. **Is T Coronae Borealis repeating its 1945 pre-eruption dip?** The recurrent nova is overdue. Compare the current visual light curve with the years before the 1946 eruption, using Harvard plate photometry (DASCH) and public observer data. Null: the present dip is within ordinary variation.
4. **Cherry blossom peak bloom against March temperature.** National Park Service peak-bloom dates since 1921 and the long Washington temperature record. Fit on years before 2000, predict the years after, and report the misses.
5. **Two more Kepler candidates through the existing pixel test.** Report files for K02770.01 and K03508.01 are already downloaded. Reuse the K07833.01 light-curve and source-location code unchanged; report where it fails.
6. **Does the Washington heat record depend on where the thermometer sits?** Compare Reagan National with Dulles, BWI and a rural cooperative station in the daily climate archive; test for breakpoints at documented station moves.
7. **Chesapeake dead-zone forecasts against outcomes.** Compare each June forecast of summer low-oxygen volume with the measured volume, and with a forecast from Susquehanna spring flow alone.
8. **Stars that vanished between 1950s sky-survey plates and modern surveys.** Take a few published candidates and check them on independent Harvard plates. Null: plate defects.

Suggested order: 1, 2, 5 (data paths are known and work reuses existing code), then 3.

## Seventh round: public context and case studies (20 Dec 2026)

- Based on PR 2 head 7fe6f25 (the review session's live recheck); detector outputs reproduce unchanged.
- `scripts/dc_pattern_context.py` builds `docs/dc-veic.html` and `docs/dc-case-studies.html` from `data/evidence/dc-pattern-context/` (veic-orders.json, veic-po650904-payments.json, veic.json, case-studies.json).
- VEIC: one order per fiscal year under DOEE-2016-C-0002 (contract B.5.1); PO650904 ($57.7m) paid in 82 vouchers totaling $31,644,423.32, matching the Advisory Board's FY2022 spending; cost reimbursement plus 4% fixed fee, incentives deferred to after option year 5.
- Explained or likely: Tenant Advocate hotels (Columbia Road explosion, 20 Sep 2024), catering (Salute to Public Service, 9 Apr 2025; charge 4 Apr), Stockbridge (DCPS classroom equipment supplier), Bound Tree (FEMS buys medical supplies from various vendors). Open: Public Works "Masters", police US Mint, EdConnective $2,500, DDOT Fort Myer DCKA-2018-C-0006, DYRS Children's National.

## Ninth round: spending caps as checks (20 Dec 2026)

- Based on PR 2 head 14d8389. `data/evidence/dc-caps/caps.json` holds, for each cap, why it exists, how an agency can lawfully go past it, who approves, what is public and what past audits found (OCFO 2021 card audit, KPMG FY2012, DC Auditor on Winter Storm Jonas, OIG COVID-19 risk assessment, GAO B-288266, 6B DCMR 1905.2, OIG MIR 23-R-002, OIG 23-E-09 Parts I and II, FY2025 management letter).
- Four new detectors, run with the other ten on 2026-12-20 (`docs/data/detectors/2026-12-20/`):
  - `card_cap`: 548 charges in 2022–2025 past the limit in effect on their date, $5.83m or 4.6% of card dollars; share of charges up each year from 0.29% to 0.53%; 2009–2013 ran 1.2% to 2.1%. 2016's $23.4m is mostly 117 OCP charges ($22.57m) to snow contractors after Winter Storm Jonas.
  - `card_food`: 1,839 food charges, $1,617,985.94; five of $10,000 or more, one with public context. Category names need wildcards between words (doubled spaces): an exact IN list found 1,025 charges.
  - `card_awards`: 531 charges at award sellers, $676,586.43; US Mint coin purchases are $240,640; 15 charges between $4,500 and $4,999.99. The $50 cap cannot be tested from the file.
  - `order_council`: Council records searched for the 15 most-revised orders of $1 million or more. 4 filed at each step, 3 approved after the fact (Chiaramonte PSCC B26-0034, Fort Myer St. Elizabeths B24-0828, Modaxo DMV B26-0378), 1 above the amount filed (Capitol Paving +$152,843.21), 3 that cannot be checked against the filed term because the order file gives only the latest revision date (IdeaCrew Sept. 2024 order, SAIC Nov. 2025 order, MLK Library; reclassified in the 20 December review), 3 none found (Fort Myer DCKA-2018-C-0006, Archer Western DCKA-2017-C-0755, Capitol Bridge CW84178), 1 grant-like number.
- Data gap: the OIG counted about $244m paid with emergency cards from March 2020 to September 2021 (21-1-29MA(b)), but the public card layer holds $13.7m in all charges for 2020 and $21.6m for 2021, so emergency cards are not in it.
- New page `docs/dc-caps.html` (`scripts/dc_caps_page.py`); case studies gain a "The cap behind it" line; detectors page shows all 14 checks.
- Open: the $10,000 limit date (29 Oct 2025) still rests on one OCP attachment, not a policy text: Attachment 18 of OCP's FY25-26 oversight responses ([LIMS attachment](https://lims.dccouncil.gov/Hearings/API/Public/DownloadAttachment/150FE589-4E5E-4EB6-9B52-6764F4F6742B), PDF p. 252) says the policy "went into effect 10/29/2025", while the same row's end-date column reads 10/29/26. Whether the Capitol Paving increase needed approval.
- IdeaCrew filings now found for each step of DCHBX-2025-C-0001: [CA25-0967](https://lims.dccouncil.gov/Legislation/CA25-0967) (base, $8.5m), [CA26-0235](https://lims.dccouncil.gov/Legislation/CA26-0235) (retroactive increase to $12m), [CA26-0357](https://lims.dccouncil.gov/Legislation/CA26-0357) (option year one, $13.5m), [CA26-0997](https://lims.dccouncil.gov/Legislation/CA26-0997) (option year two, $26m). The order-versus-filing comparison is still not done.
- Capitol Paving: CA25-0299 and CA25-0567 were mislabelled as the same contract; they are filings for DCKA-2023-C-0019 and DCKA-2023-C-0042 (relabelled 21 December). Only CA25-0219 is the DCKA-2022-C-0069 filing.

## Order-date correction (20 Dec 2026, before PR 2 merge)

- Purchase-order timestamps carry the Eastern offset twice. `scripts/dc_dates.py` moves each back by the offset once more (busiest hours 8:00 to 17:00 in summer and winter; tests in `scripts/test_dc_dates.py`). Order queries start and end at 05:00 on the published clock, which is local midnight. The layer reads `TIMESTAMP` literals on that clock (checked with PO598927-V2).
- No orders were published between 00:00 and 05:00 on 1 January 2022, 2023, 2024, 2025 or 2026, so detector inputs, population counts and vendor year totals are unchanged.
- $100,000 page: 12 of 315 near-limit orders move back a day. $1 million page: dates move, counts do not. Card-limits and VEIC dates unchanged.
- Year-end page: 125 orders published in the early hours of a month's first day or of 17 September were moved (97 change month, 28 leave the final 14 days). In the payment sample 143 dates move; three DGS orders leave the final 14 days and the sample, and three DGS comparison orders were dropped. DGS's share is now 9.5% (was 9.6%); 27 September 2023 has 78 DGS first orders worth $10.8m (was 68, $9.7m); revision shares 77.6% and 54.7%. Inputs: `data/evidence/dc-year-end/date-fix.json`, applied by `scripts/dc_year_end_datefix.py`.
- Not regenerated (raw downloads absent): four-year screen, exclusion screen, same-day history clusters, purchases page. Their scripts now use the helper.

## Pre-merge review (20 Dec 2026)
Reviewed from four angles: detector correctness, figures and provenance, page claims, and security and site quality.
- Council check: three term notes used an order's latest revision date, which is not its award date. Those orders are now "cannot be checked against the filed term"; one order is still above the amount filed (Capitol Paving, 1.6%). Flags fell from 7 to 4.
- order_council reads the freshly fetched revision lists, like order_revisions. run_detectors keeps the frozen run date unless --fetch.
- Copied agency listings: two-copy pairs (OCA/ORE, OFRA/OSA, SI/SIA) now collapse, and keyword rows for those pairs are counted once: 776 orders and $328.4m (was 777 and $329.4m). The 16-agency no-contract count is unchanged.
- rows_from_features maps plain queries by field name; the zero-value guard in dedupe_identical checks every value.
- Hand-typed figures on the caps, year-end and VEIC pages are now computed from their data. Wording that went beyond sources was narrowed: the Fort Myer cap note, "audit guide", "pervasive", the VEIC modification sentence and the split-purchase lines.
- Section headings on the line, card-limit and vendor pages are now literal questions.
- A private document link was removed from this file (it remains in git history). The streetcar page loads the current stylesheet.
