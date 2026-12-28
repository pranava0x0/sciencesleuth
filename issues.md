# Open limitations
- Astra 6.3 execution interface is not identified. These pilots run deterministic Python with assistant synthesis, not a claimed Astra run.

- Source liveness: NASA and both Gutenberg pages returned 200; Met direct request returned 429 (page verified via web fetch); sampled DOI returned 403. These are access blocks, not dead-link findings.

## Second pass
- Fixed the first version’s excessive introductory text and weak starting-point framing. Homepage now shows source pictures and five investigated results.
- The Holmes check verifies the mismatch between an explainer and its cited investigator; direct newspaper scan access was blocked.
- Kepler results are diagnostic re-vetting, not a new planet or a confirmed false-positive classification.

## K07833.01 light curves and pixels, 2026-12-18
- Seven locally usable events retain a shallow dip after detrending. Q5 has a post-event gap. Near-target localization does not distinguish the star from an unresolved eclipsing companion; PRF calibration and stellar-variability systematics remain outside the bootstrap errors.
- A straight local line confused the star's broader variability with transit depth. The published analysis uses simultaneous polynomial and box-depth fits and shows baseline sensitivity explicitly.
- Astropy 8.0.3 `verify_checksum()` assumes zero data checksum when DATASUM is absent. MAST's light-curve/TPF extensions omit DATASUM, producing false failures in that method. The test instead computes the complete raw-HDU one's-complement sum. All original HDUs with CHECKSUM pass; a fresh Q3 pixel download also matches its SHA-256. No input bytes were changed.

Binary follow-up: no AO/speckle image or contrast curve recovered from migrated ExoFOP. Phase 0.59408 has a 143±30 ppm local feature but 2,001 trials and excess phase-scan scatter prevent a detection claim. No global false-alarm calibration yet. Do not describe the target as a confirmed planet or exclude all binaries.

## Four investigations, 2026-12-18
- DC: the threshold concerns competition, not reporting. Ten same-requisition orders cite an existing supply contract; invoices and applicable V5 terms are missing. No personal connections established for the new vendors.
- PPP: matching names/addresses plus forgiveness do not establish the same EIN or fraud. Recovery and repayment ledgers are not public in this file.
- V630 Cas: repeated 1982 plate detections remain an outburst candidate; second epoch is near the detection limit, same telescope, unresolved neighbors possible, and first jacket records later water damage.
- Shreds: reference-assisted placement recovered 28 strips, but the edge-only neighbor baseline failed 0/27. No unknown historical evidence recovered. Do not relabel this as a successful blind reconstruction.

## Purchase cards near $5,000, 2026-12-19
- Charges from $4,900 to $4,999.99 are 5.0 times the $4,000–$4,799.99 average. Heaping at a limit is expected when buyers spend up to approved amounts; it does not establish splitting.
- ABC Technical Solution: 639 DCPS card rows (629 charges, $1,729,433, and 10 refunds, −$20,515; $1.71m net) in 2022–2025; 123 same-day groups above $5,000 with each charge at or below it. The public layer has no cardholder or school, so these may be separate schools. No invoice, approval or audit finding has been located.
- Bayne and MDM Office Systems have no card rows under those names. Their PASS order groups remain unresolved.
- maps2.dcgis.dc.gov was unreachable from the sandbox shell; statistics were captured in a browser and transcribed. Rerun `--fetch` on a machine with direct access to confirm.

## Purchase orders just under $1 million, 2026-12-19
- 215 orders from $990,000 to $999,999.99; 42 at exactly $1 million; 9 in the $10,000 above. 32 titles say "letter contract", which the law lets the Council approve later with the final contract. The pile-up alone does not show that review was avoided.
- SAMU First Response: four monthly migrant-services contracts at $992,874.51 each (January–April 2024), all paid in full; 19 fiscal-2024 orders, $13.5m, under 17 contract entries; 12 orders, $6.3m, citing CW119312. The only Council record found is the September 2023 emergency act for CW103879. Contracts and procurement determinations not read. Unresolved.
- LIMS document search found 101 of 188 contract numbers; 87 not found. The search cannot read every filed scan, and the purchase-order contract field is typed by hand. A missing match is not a finding.
- LIMS PDF downloads returned 406; the 2023 act text is the excerpt returned by the search API.

## Purchase orders at or just under $100,000, 2026-12-19
- 633 orders at exactly $100,000 (inside the small-purchase limit), 315 from $99,000 to $99,999.99, 61 in the $1,000 above. 506 of the 633 cite a contract number; a round cap under an existing contract is the ordinary explanation.
- The contract field is typed by hand. A cited number was not checked against contract records.
- Open leads, not findings: the state education office and CitySchools Collaborative (two $99,900 training orders on consecutive days, no contract named, both paid). The 911 office and APCO pair fits 13 seats at $7,690 each; that is our reading of the payments.
- Not checked: quotations, sole-source findings, requisitions, and the other four repeat groups beyond payments.

## Year-end order timing, 2026-12-19
- Revised orders carry their revision date, and 77.6% of final-14-day dollars are revisions (77.5% before the order-date correction of 2026-12-20). Any "placed at year end" count must use first orders. The citywide September dollar shares (13.9%, 15.8%, 14.9%) mix both.
- Fire and EMS, General Services and the Chief Technology Officer tie within 0.2 points and none is steady across years. Do not describe any agency as a consistent year-end buyer.
- 31 of 323 General Services year-end orders have no payment under their own number, against 6 of 323 other orders (326 and 326 before the order-date correction). A lead that needs receiving records, not a finding.
- Fire and EMS PO713764 ("URGENT FY24 YEAR END", $84,408) has no payment; the same amount was paid under PO721366 on 20 February 2025. Whether one replaced the other is unknown. Delivery dates are not public.

## Independent review, 2026-12-20
Every investigation was rechecked; card and purchase-order figures were rerun by code against the live city layers for the first time. Open items:
- Order dates: FIXED 2026-12-20. The layer's timestamps carry the Eastern offset twice (four or five hours late). scripts/dc_dates.py corrects them; the $100,000, $1 million, year-end, card-limit and case-study pages and the order detectors use it, and order queries now start and end at 05:00 on the published clock (local midnight). No orders fall in the early hours of 1 January 2022 to 2026, so detector inputs and population counts are unchanged. Year-end inputs were corrected from 125 boundary orders and 461 early-hour focus orders read again from the layer (data/evidence/dc-year-end/date-fix.json). Not regenerated, because their raw downloads are not in the repository: the four-year screen, the exclusion screen, the same-day history clusters and the purchases page. Their scripts now use the helper; rerun them from the raw downloads before relying on their dates.
- SAMU First Response: the city's contract list has 38 contracts. CW119312 is a one-month $677,000 contract, not a $6.3m one. CW113915 ($5,956,700.52, February 2024 to January 2025) is cited by no order and has no Council record found; whether it was used is unknown.
- $1 million check: DONE 2026-12-21 for the contract list (249 periods from $990,000 to $999,999.99, 7.8 times baseline; 8.4 times with round amounts removed), shown in a disclosure on the page. Vendor-per-12-month sums are the `contract_series` detector. Council lookup covers only 23 of the 154 near-line contracts.
- ABC Technical Solution: the 25 October 2023 same-day group (nine charges, $28,783) was followed by three refunds totalling $11,236.56 within 14 days. Netting DONE 2026-12-21: same-day refunds remove none of the 123 groups; taking all refunds within 14 days out of each group leaves at least 113.
- Card charges at $4,900 to $4,999.99 were already 2.8 times the baseline in 2009–2013, when the limit was $2,500. 450 charges are exactly $5,000.00 and are outside the pile-up count.
- Card outliers page: the identical-charges table shows a chosen five of 125 groups, not the top five.
- Detector queries must tolerate doubled spaces in the layer's agency and merchant text (this hid Youth Rehabilitation's 18 near-limit charges and half the gift-card total) and the 1,000-row cap on grouped results.
- dc.html names Formost Advanced Creations as a possible match to an Inspector General finding that names no supplier. The amounts match ($9,110 + $9,828 = $18,938); the finding gives no order numbers. Owner to decide whether the name stays.
- Federal page: ten orders to two Thermo Fisher affiliates are counted under other suppliers.
- Loan page: only five of eight cross-lender groups have amounts within 3%; one non-profit group is 41% of the dollar total. Consider a title that does not name one borrower.
- V630 Cas: single near-limit entries in 1902, 1919 and 1929 pass the same filter and were not examined; a Gaia neighbour 25 arcseconds away was not the injected contaminant.
- River oxygen: summer 2024 supplies 45 of 87 low days and is the year both field checks disagreed with the sensor.
- Kepler K07833.01: the phase 0.594 feature is noise (280 of 400 other periods give a dip at least as strong). The headline figure and the homepage card still show white-noise errors (±27 ppm; about ±40 is realistic) and the 0.15/0.17 arcsecond centroid errors (0.26/0.18 by leaving out one quarter). The image needs regenerating from the FITS files. The 173-day signal itself has no empirical false-alarm rate yet. The Pan-STARRS imaging test was not rerun.
- Shredded page: our own solver's held-out score is 10/93; 27/38, 23/26 and 19/22 are the published Liang and Li solver with its authors' per-page settings. Papyrus join tests have no usable false-match rate.
- analyze.py rewrites docs/manifest.json from local files only, dropping Kepler entries on a fresh clone.
- Not rechecked for lack of raw data in the cloud checkout: dc.html's 34,742-order screen, plate-image and long-term oxygen pipelines, papyrus measurements, the Liang and Li scores, school archive OCR, and about a dozen DC follow-up files (housing trust fund, homeless services, child welfare letter contracts, teacher cards and others).
- Pre-merge review, not fixed: revision bands used '%-V1_', which missed V20 and later (FIXED 2026-12-21; rerun in a browser gave identical counts and lists, since V20+ orders fall outside 2022–2025); "under $5,000" and "at or under" are used for the same test in places; card_outliers figures and dc-review cards are typed but match their data; browser captures lack exact search URLs; dc_vendors year groups use the server's year, not the corrected order date (four-year totals are unaffected); four http:// links in dc-history-library.json; dc.html names a person from a Justice Department plea (on main before this PR); the dc-oah title is not a question.
## Maryland Board line check (20 Dec 2026)

- Maryland publishes no award-level contract or purchase-order file. The payments file is annual agency-vendor totals, so the page tests a weaker question than the one asked.
- The Board delegation rule as now posted shows $500,000 for some General Services and Transportation contract types until 2030. The effective date is not confirmed; FY2026 may be affected.
- The agenda scan reads only the 2026 agendas posted on the Board home page. One gave no text. Agendas for 2019-2025 and eMMA award pages are unchecked (eMMA sits behind a captcha).
- Payee names that do not look like organizations are withheld at freeze time with a keyword rule (1,520 of 6,530 names). It is not a guarantee.

## Virginia purchase limits check (20 Dec 2026)

- eVA files are line-level with versioned orders, replacement rows for cancelled lines and a fiscal-year layout; the order-total rule is in the script.
- Universities follow their own purchasing manuals; the check reads only the state agency manual.
- The 2022 and 2024 amendments to Va. Code 2.2-4303 were not retrieved. Manual page numbers were read with a PDF library outside the standard-library pipeline.
- Round-number controls at $5,000 (1.7 times) and $25,000 (1.4 times) are unexplained; the pile-up could partly be vendors pricing just under $10,000. The Veterans Services and Norfolk State examples have no documents explaining the amounts.

## Washington contracts check (20 Dec 2026)

- Procurement-type text has dozens of spellings across the four files. FY2022 does not separate sole-source-exempt from sole source and has no amendment column, so agency shares are not strictly comparable across years.
- Contract amounts are agency-typed, sometimes a total and sometimes the added amount, so amendment increases are questions only.
- The Sole Source Contracts Database needs a login and the public posting list is not published as a file, so no filing or justification was checked. A records request to the department is the next step.
- The start date of the wording that sole-source contracts at or below the direct-buy limit need not be filed is not established. The statute has no dollar exemption.

## Washington tide-gauge check (20 Dec 2026)

- NOAA's flood-level file gives no unit or datum. Feet above station datum was inferred because it reproduces NOAA's annual counts (245 against 246 days). Confirm with NOAA.
- Our counts use hourly values in local standard time and differ from NOAA's by 2 or more days in 6 years; NOAA's day boundary and data source are unverified.
- The river rule is a flow percentile on one gauge, not a storm model. Storms can raise tide and river together.
- The sea-level counterfactual uses one straight-line trend, which includes land sinking. Gauge benchmark history and the 1927-30 gap are unchecked. Baltimore and Annapolis are regional, not independent, controls.

## Cherry blossom check (20 Dec 2026)

- The February-March window includes days after bloom in 16 of 27 test years, so the 3.2-day miss is partly a hindsight fit. The 1 February to 14 March version misses by 4.6 days, still better than both baselines.
- The temperature record is joined across two stations. Neither station's move or instrument history was checked, and the data cannot separate city warming from regional warming.
- The bloom sources are not independent: the EPA file draws on Park Service and festival records. The 70%-open call is a staff judgment whose consistency over a century was not checked. No Park Service page with the full series was found.
- The degree-day model is weaker (5.4 days) and badly misdates warm-winter years (2017, 2023). There is one fixed split at 2000 and one site.

## Anacostia tunnels check (20 Dec 2026)

- No continuous tidal Anacostia oxygen record exists before 2023; the one tidal sensor covers April-October 2023 only. The check uses the city's mid-morning grab readings, which miss overnight lows.
- Sampling visits per summer roughly doubled from 2017, and 2013 and 2020 are missing or thin, so the before and after periods are not sampled alike.
- Only 2 summers follow the Northeast Boundary Tunnel. The weather model is weak (R-squared 0.06), so ranges are wide and no fall is not the same as no effect.
- The Potomac control sits near 0%, so it says little about weather. Reading depth is taken from the sample ID suffix because the depth column is empty.
## Vendor profiles, 2026-12-20
New page `dc-vendor-profiles.html` (13 vendors): order titles and purchase categories, the city contract list (title, period, amount, type, posted documents), notes from reading 56 contracts' documents, and sourced company background.
- SAMU First Response: the posted documents do not say why migrant services were awarded as one-month emergency contracts. No written justification is posted for October 2023 to September 2024, including the three $992,874.51 contracts; CW116146 and CW113915 have no documents. A records request for those justifications is the next step.
- Bayne: the three Kramer "classroom supplies" orders cite no contract, and none of its five schedule contracts covers school or office supplies.
- Fort Myer: no Council filing found for DCKA-2018-C-0006 (PO584810, $101.5m after 12 revisions).
- No public evaluation of delivered work was found for any vendor. The city's contractor performance evaluations are cited in responsibility findings but not posted.
- Not checked for any vendor: the DC corporate registry (login), the certified-business directory (host unreachable), federal SAM registration (key needed), court dockets.
- The contract list mostly omits contracts let by General Services (DCAM numbers) and DC Public Schools, so Blue Skye and Winmar have no list records; their Council filings are the source instead.
- Four background sources were seen only as search results and are listed on the page as not relied on.
- Add a vendor by adding an entry to `data/evidence/dc-vendor-profiles/vendors.json` and running `python3 scripts/dc_vendor_profiles.py --fetch --only <key>`; background and document notes are separate hand-gathered files.

## Fraud methods and contract checks, 2026-12-20

Added `docs/dc-fraud-methods.html` (built by `scripts/dc_methods_page.py`) and six detectors: `contract_ceilings`, `contract_series`, `contract_spend`, `order_digits`, `order_duplicates`, `order_outsize`. Inputs are in `data/evidence/dc-contract-list/`; refresh with `dc_contract_list_fetch.py`, `dc_orders_by_contract_fetch.py`, `dc_order_amounts_fetch.py`, then `run_detectors.py`, then `dc_contract_council_fetch.py`, then `run_detectors.py` again.

Open items:
- The 14 contract-years with orders over $1 million, a listed amount under it and no Council filing found by number or vendor name have not been checked against contract files. A listed amount may be one period or one agency's ceiling.
- 11 flagged contract-years were not searched at the Council because the lookup covers the first 60 rows.
- Why 1,302 orders are between $9,900 and $9,999 is not checked. A search summary says 27 DCMR chapter 18 requires three written quotations over $10,000; the regulation text would not open, so it is recorded in `data/rules/thresholds.json` as unverified and no check uses it.
- Thresholds are per jurisdiction in `data/rules/thresholds.json` (owner note, 2026-12-20: thresholds differ by jurisdiction). The six new checks read it; the older card and order checks keep their own numbers, and a test checks those match the file. Virginia, Maryland and Washington have no entries yet.
- The Council vendor-name search matches the name in titles only; filings under another spelling are missed.
- Privacy scan of the full git history, 2026-12-21: no secrets, private emails, Social Security numbers or home addresses found. Found and fixed in the current files: 97 order rows with a phone number typed in the contract field, one supplier entered as a bare street address, and 27 contract-list vendors with person-like names (83 records). Still in earlier commits: the unmasked first version of `orders-by-contract.json` (about 1,980 supplier names that may be people) and the three items above; removing them needs a history rewrite and force-push, which the owner has not approved. Left as is: four nonprofits’ employer identification numbers quoted from IRS listings on the vendor page, and a local folder path in `docs/RUNLOG.md`.
- Owner’s rule, 2026-12-21: public-source details may stay in repository files with the source noted; names on public contracts are fine; phone numbers and street addresses are hidden on the site (`scripts/site_privacy.py`); the run log is private and was removed from `docs/`. The name placeholders added earlier the same day go further than this rule requires and can be undone by refetching.
- `person_like` (contract list) hides names with a common first name, a middle initial, a ‘Last, First’ form or a personal title. It misses people with uncommon first names.
- `public_name` hides supplier names with no company word. It also hides some organisations (for example names made only of ordinary words). That errs toward not printing a person's name.
- Sources seen only as search summaries are listed on the page as not relied on. Justice Department pages block automated reading; cases that rest on them are left out of the case table.
- Not possible from public files: supplier-to-employee matching, shared addresses or bank accounts, bid screens, invoice-level duplicates. A records request for bid tabulations and the vendor master file would be needed.

## Two more Kepler candidates (20 Dec 2026)

- The phase scan is coarse (49 phases against 2,001 on the K07833.01 page), so the secondary-eclipse limit is only indicative.
- The verdict thresholds were fixed after the first pixel-fit run, not before. The page says so.
- K02770.01's offset is 2.6 standard errors by bootstrap or 2.9 by the chi-squared rise:: now reported as “cannot tell” (anything from 2.5 to 3 is treated as too close to call, since the 3 line was set after the first run). A second baseline in the script gives about 4.0; NASA's own centroid flags for this candidate are not yet printed on the page.
- K03508.01 is unresolved. NASA's out-of-transit offset is 4.7 standard errors with 1 of 3 difference images usable; ours is 1.7 with 7 quarters. A 16th-magnitude neighbor at 4.9 arcseconds is in the aperture in 3 of 7 quarters. The meaning assumed for two archive centroid columns was inferred from report labels, not confirmed.

## Vanished-stars check (20 Dec 2026)

- Three of the nine 12 April 1950 transients have no published coordinates in the paper tables, so only six are tested.
- Only 4 of 19 candidates have a Harvard plate within 3 years deep enough, and that test recovered 0 of 3 similar-brightness comparison stars, so the Harvard non-detections are weak. Most Harvard plates are blue-sensitive.
- Plate dates for the 2020 list come from the survey plate covering each position, which may not be the plate the authors used. The gap between red and blue exposures was not confirmed from the scan headers.
- The source test is a simple 5-sigma smoothed-peak rule, not validated by inserting artificial stars. One chart label overlaps a point on the phone chart.

## Review of 21 December 2026 (open items)
- Vanished stars: the Harvard test recovered none of its comparison stars, so the page now calls it inconclusive. The chance rate of a red-plate match in the 1952 field (34–40% at random positions) is in the results file but not on the page.
- River tunnels: the median sampling hour is frozen for all years together, not per period, so a shift in time of day is unchecked. The Potomac column is labelled from 2000 though its data start in 2001.
- Tests for the Kepler, river and vanished-star pages rebuild their outputs before comparing and do not check page figures against the results files.
- Phone layout: long case pages fold their sections; `dc-review.html` (7.8 screens) and the pages without the shared case layout (`kepler.html`, `kepler-two-more.html`, `ideas.html`) do not fold.

## Gaia DR4 check (21 Dec 2026)

- New page `gaia-dr4.html`: no companion signal (RUWE, multi-peak, blending, binary and planet tables) for K07833.01, K02770.01 and K03508.01; V630 Cas stayed within about half a magnitude of its median in 1,284 Gaia measurements.
- The DR4 flags are a non-detection, not a brightness exclusion: no contrast or orbital sensitivity limit was computed, and near-equal close pairs can pass. The K07833.01 culprit can be 8.15 mag fainter. Not a planet confirmation.
- Epoch time series were not downloaded (DataLink); the V630 Cas range uses DR4 summary columns. The RUWE 1.4 line is from EDR3 work.
- Archive queries run in the owner's browser and transcribed; the cloud workspace cannot reach gea.esac.esa.int.
- abctsi.com links stay http: its https certificate is for another name (checked 21 Dec 2026).

## Code review of PRs 1–6, 21 December 2026

Regression tests: `scripts/test_review_regressions.py`. The baseline CI run reproduced these failures before the fixes.

- PR 1, Council matching: a search for CW1234 also accepted CW12345 or XCW1234. Match the complete identifier, while allowing highlight tags and whitespace within it. Existing frozen Council matches have not been re-fetched.
- PR 2, detector publication: a later failed detector could leave the latest folder partially overwritten with its old index. Complete analysis and serialization before writing selected results. This protects against acquisition/analysis failures; it is not a filesystem transaction.
- PR 3, acquisitions: ArcGIS HTTP-200 error envelopes and malformed payloads were treated as empty results. Reject them before saving, honor continuing short pages, and reject pagination that makes no progress. Fetch both vendor orders and contracts before replacing either snapshot.
- PR 3, Council refresh: cached negative results were never searched again despite a new retrieval date. Re-query current and retained targets, retain vendor mappings, and reject malformed search responses.
- PR 5, missing measurements: empty off-transit scans and negative fitted depths crashed analysis or page rendering. Report unavailable measurements, omit impossible radius estimates, and do not treat an unmeasured secondary eclipse as a passing check.
- PR 6, privacy: SVG figures were omitted from the scrub/check, and numbered or uppercase street names were missed. Include SVG and those address forms, retaining citation and year controls. Pattern checks remain bounded detection, not proof that arbitrary prose has no addresses.
- PR 4: no additional high-confidence bug found in the reviewed analysis paths. The known temperature-window limitation remains documented.

Coverage was a bounded source review of all six PRs, with failure-path tests. Raw astronomical inputs and external scientific conclusions were not independently revalidated.

## Navigation and school-order review — 21 December 2026

- Duplicate home navigation: replace the separate category strip and directory with one subject menu. All investigation links remain in submenus. Responsive Chrome checks cover filtering, keyboard dismissal, focus and menu bounds.
- Menu generation: check both the homepage and shared runtime menu for stale output. Do not rewrite generator-owned case headers; the shared navigation script normalizes them. A regression proves check mode detects stale JavaScript without writing and rebuilds are idempotent.
- Modified clicks: home category filtering must not intercept Ctrl/Cmd/Shift/Alt-clicks or non-primary clicks.
- Source extraction: a failed extraction could otherwise leave stale text paired with a new original. Each acquisition now gets a distinct timestamped directory; output is associated only after successful extraction. Required PDF acquisition/extraction failures make the workflow fail while preserving available evidence.
- Linked-order deduplication: lower-version conflicts previously raised or disappeared depending on row order. Select maximum versions first, then validate only those versions. Current financial conflicts raise; contradictory nonempty agency labels are reported and excluded. Tests cover reordered obsolete conflicts, duplicate commodity rows and revisions.
- Privacy regression: a public source URL containing /home/ was mistaken for a local filesystem path. Remove URL tokens before scanning for local paths; other privacy checks still run.
- Evidence limit: order groups and contract-price schedules do not prove evasion, actual delivery or competitive procurement. The 2022 agreement, itemized invoices and receiving reports remain missing.

- Signed laptop schedule: the repair-service line prints $362,924.40, but its quantity and unit price multiply to $362,942.40. Preserve both figures; the signed grand total matches the calculated extension. The price-audit test checks the exact $18 discrepancy rather than hiding it.

## Quantity and supplier follow-up review

- Source failure handling: a failed alternate-payment query wrote an error into the success path and let acquisition finish successfully. Error captures now have separate filenames and the required acquisition fails after preserving diagnostics. Tests cover timeout and out-of-scope responses.
- Funding-group identity: one mixed Capital/Local title could satisfy both sides of a pair. The check now requires distinct latest order roots with separate, unambiguous funding labels. Tests cover mixed labels, revisions and valid pairs.
- Reconciliation display: initial prose asserted a match regardless of computed differences. Rendering now follows dollar and quantity comparisons; counterexamples cover extra payment dollars and changed deliverable quantities.
- Repeated-amount detection: different decimal scales and date padding could split equivalent values into different groups. Group on Decimal amounts and parsed ISO dates. A regression checks $1,848.80 versus 1848.8.
- Calculated bundle quantities now use the audited price field throughout, including the voucher table; no inferred quantity is described as a receipt.

## Reading layout follow-up
- Text-only investigation links inherited the thumbnail grid, squeezing headings into the first column. Use a full-width row when no image is present.
- Narrative tables inherited a nonwrapping first column and forced widths. Use stacked case descriptions and allow quantitative-table labels to wrap.
- Automatic phone accordions hid the evidence and created inconsistent reading across devices. Keep substantive sections visible and use section links; retain optional methods and downloads.

- Independent review caught an asynchronous rendering regression: converting a disclosure inside a DC review tab removed its live summary identifier. Exclude application tab panels and preserve summary IDs elsewhere; browser checks now wait for populated groups and report rows.
- Required delivery-source extraction now fails when text is unavailable, even if the original download succeeded. A regression covers preserved PDF bytes with failed extraction.


## Original-search review fixes
- Confirmed-planet TIC identifiers were compared in different formats; canonical numeric IDs now match TOI and confirmed-only entries. A regression covers both.
- Procurement search selected arbitrary duplicate agencies and relied only on row counts. It now excludes substantive conflicts, selects the latest PO version, compares object-ID inventories before/after paging, and uses the shared date correction. Fixtures cover each failure.
- Cached response filenames did not bind bytes to their request. Stored request metadata now prevents a changed query from relabeling earlier data.
- Hardware follow-up omitted a version suffix and treated missing response fields as empty searches. Both full and base agreement references are queried; matching variants are retained and invalid response shapes fail.
- Unread contract attachments could leave a green run. Download/extraction errors now stop it; successful exports retain original PDFs, native text and separate OCR. A corrupt long text layer triggers OCR without overwriting the native extraction.
- Verification: scripts/test_novel_search.py, complete standard-library test sweep, compile checks and responsive Chrome checks.

## PR 8 follow-up review, 2026-12-22
- Order-date fix impact (checked against the live PASS layer in a browser): 13 of 264 published orders move back one day. In the four-year screen, 5 groups shift date whole; g-bda8dde37d (2 of 3 orders move to 2022-06-08) and g-41a2f939e0 (PO712039 moves to 08-14, PO712107 stays 08-15, so the group dissolves) change membership. Purchases, exclusion and history outputs are unaffected. `dc_four_years_fetch.py` now fetches corrected local years; the full rebuild and `scripts/site_links.py` need a machine with open internet.
- Gaia DR4 transits: Gaia-TROI-00951 (KIC 3850464) shows no dip in 18 Kepler quarters; the data cannot separate a Gaia false alarm from eclipses that began after 2013. Gaia-TROI-00967 is Kepler FP K06930.01; the 1.25 period ratio is unexplained. Gaia and Kepler never overlap in time.
- Domain review: hardware page now explains the $100,000 small-purchase limit and has a question title; school laptops page now states the seven-day window and the one reported bid (both were in the data, not the text).
- UI review: no page scrolls sideways at 375 px; every wide table sits in a scrolling container.
- PR 8 workflows still filter pushes on the codex branch; they now also allow manual runs.
- Link check, 22 Dec (saved in data/evidence/link-check/latest.json): first run 1,052 links, 17 broken. Six were fixed before the rerun (three stray commas from search-record text, EPA cherry-blossom indicator, NCEI search, OIG reports page). Rerun: 1,051 links, 11 broken. Three of those now redirect via scripts/link_redirects.py (OCP supply-schedule page, CAB site search, ProPublica API search), plus two non-404 problems (CAB node search, a dead DCMR mirror). Eight remain: six links to files on this branch (clear on merge), the Actions artifact link on dc-fraud-methods (expires 21 Mar 2027), and the removed July 2022 DCSS award PDF on dc-card-limits (no archived copy found).
