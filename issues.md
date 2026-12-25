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
- SAMU First Response: the city's contract list has 38 contracts. CW119312 is a one-month $677,000 contract, not a $6.3m one. CW113915 ("All Migrant Service", $5,956,700.52, 1 February 2024 to 31 January 2025, awarded 4 January 2024, set-aside, no documents posted; [portal record](https://contracts.ocp.dc.gov/api/contracts/details?id=Q1cxMTM5MTXCpkJhc2UgUGVyaW9k)) is cited by no order. No Council record naming it was found, which is not a finding; whether it was used is unknown.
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
- The Board delegation rule as now posted shows $500,000 for some General Services and Transportation contract types, reverting to $200,000 on 31 December 2030 ([COMAR 21.02.01.04](https://regs.maryland.gov/us/md/exec/comar/21.02.01.04)). It took effect on 31 August 2026 ([Maryland Register 53:17](https://dsd.maryland.gov/MDRIssues/5317/Assembled.aspx), notice 26-029-F), after FY2026 ended, so no payment year tested is affected. Whether the line was $200,000 throughout 2019-2023 is still unverified (the 2020 and 2023 amendments to the chapter were not opened).
- The payments file is not strictly one row per agency-vendor pair per year: 84 pairs have two or more rows in FY2019 (169 of 20,067 rows) and 72 in FY2025 (147 of 23,221). FY2025 and FY2026 Fiscal Period and Date columns are placeholders. The page says so.
- The agenda scan reads only the 2026 agendas posted on the Board home page. One gave no text. Agendas for 2019-2025 and eMMA award pages are unchecked (eMMA sits behind a captcha).
- Payee names that do not look like organizations are withheld at freeze time with a keyword rule (1,520 of 6,530 names). It is not a guarantee.

## Virginia purchase limits check (20 Dec 2026)

- eVA files are line-level with versioned orders, replacement rows for cancelled lines and a fiscal-year layout; the order-total rule is in the script.
- Universities follow their own purchasing manuals; the check reads only the state agency manual.
- The 2022 and 2024 amendments to Va. Code 2.2-4303 are now read: [2022 c. 360](https://legacylis.virginia.gov/cgi-bin/legp604.exe?221+sum+HB964) (HB 964, eVA electronic bids, effective 1 July 2023), [2024 c. 438](https://legacylis.virginia.gov/cgi-bin/legp604.exe?241+sum+HB311) (HB 311, local electronic bids, effective 1 January 2025) and [2024 c. 544](https://legacylis.virginia.gov/cgi-bin/legp604.exe?241+ful+CHAP0544) (HB 1116, non-transportation construction $200,000 to $300,000). None changes the $200,000 goods and services ceiling or any $10,000 figure; the $10,000 single quotation is in the state manual, not the statute. Manual page numbers were read with a PDF library outside the standard-library pipeline.
- Round-number controls at $5,000 (1.7 times) and $25,000 (1.4 times) are unexplained; the pile-up could partly be vendors pricing just under $10,000. The Veterans Services and Norfolk State examples have no documents explaining the amounts.

## Washington contracts check (20 Dec 2026)

- Procurement-type text has dozens of spellings across the four files. FY2022 does not separate sole-source-exempt from sole source and has no amendment column, so agency shares are not strictly comparable across years.
- Contract amounts are agency-typed, sometimes a total and sometimes the added amount, so amendment increases are questions only.
- The Sole Source Contracts Database needs a login and the public posting list is not published as a file, so no filing or justification was checked. A records request to the department is the next step.
- The start date of the wording that sole-source contracts at or below the direct-buy limit need not be filed is not established. The statute has no dollar exemption.

## Washington tide-gauge check (20 Dec 2026)

- NOAA's flood-level file gives no unit or datum. Feet above station datum was inferred because it reproduces NOAA's annual counts (245 against 246 days). A second check now supports it: the file's Weather Service levels (9.85, 11.05, 11.55) minus mean lower low water (4.55 ft, [datum list](https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/8594900/datums.json?units=english)) equal the [Weather Service stages](https://api.water.noaa.gov/nwps/v1/gauges/WASD2) of 5.3, 6.5 and 7.0 ft above mean lower low water. The 9.85 ft level is the stage set on [7 April 2025](https://www.weather.gov/marfc/NewFloodStages2025); the page calls its use for 1931-2025 a sensitivity check. The pre-2025 Weather Service minor stage is not confirmed.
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
- Why 1,302 orders are between $9,900 and $9,999 is not checked. The rule text is now read: [27 DCMR 1800.3](https://dcregs.dc.gov/Common/DCMR/SectionList.aspx?SectionNumber=27-1800) allows purchases of $10,000 or less without competitive quotations, and 1800.4 requires at least three written quotations from over $10,000 to $100,000 (current text effective 28 June 2013, 60 DCR 9716). The pile sits at the no-quotation line; why orders pile there is still not checked. Whether the tiers existed before 2013 is not established. `data/rules/thresholds.json` records the rule as verified; no check uses it yet.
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
- K02770.01 has two imaging entries on [ExoFOP](https://exofop.ipac.caltech.edu/tess/target.php?id=KIC%2010917043) (Robo-AO, 3.0 mag at 3.0"; Lick IRCal, 5.4 mag at 1"); the page now lists them. K03508.01's ExoFOP holdings were not checked.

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

## Washington heat record check (22 Dec 2026)

- New page `dc-heat-record.html`. The 2014-2015 Reagan National sensor fault is reported second-hand only (a 2015 weather blog quoting the Sterling office head); the Washington Post articles and any NWS statement were not opened. The data show a shift of 1.3-2.2°F in daily highs against Dulles, BWI and Beltsville in that window, but only 0.4°F against Martinsburg; why is unexplained.
- Station-history breaks come from a rule applied to HOMR records by hand and are hard-coded in the script. HOMR coordinates for Beltsville change several times and its 1995 relocation and 2001 coordinate change may be the same move; both are treated as breaks. The within-break trends have very wide ranges.
- Beltsville reads its thermometers at 8 am, so its days are offset from the airports' midnight days. Time-of-observation effects were not modelled.
- Theil-Sen slopes of integer count differences land on round values (0.0, +2.0 per decade). Martinsburg's 75°F-night range has a lower end of exactly 0.0 and is reported as not excluding zero.
- The 75°F-night reading depends on the interval method. The planned range just includes zero; 3-year blocks, a residual block bootstrap and least squares with a Newey-West error all exclude it. Those three were added after the result was seen and are labelled so on the page.
- The rebuild takes about 45 seconds (2,000 bootstrap resamples for 60 series in pure Python).

## T Coronae Borealis plate reproduction (22 Dec 2026)

- New page `tcrb-dip.html`: DASCH automated magnitudes show T CrB 0.81 ± 0.08 mag fainter on 11 plates from 12 March to 5 August 1945 than on 27 plates from 8 March 1943 to 16 July 1944 (the windows are wider, but sparse bins are not averaged); four comparison stars on the same plates change by at most 0.03. A reproduction of Schaefer (2023), who gives about 1.0 mag (10.7 to 11.7) from hand measurements of the same plates; the automated levels run 0.17–0.3 mag brighter than his and the reason was not examined.
- The comparison-star rule was amended before any lightcurve was downloaded: DASCH's `v_flag` is set on almost every catalogue star, so requiring it clear left none. Only four stars meet the amended rule within 40 arcmin, and they are bluer (B−V 0.81–0.97) than T CrB (1.32).
- The six-month dip reading (Pei and others 2026) has only 4 usable plates, 3 in one bin, so the pre-set rule gives no test; its 3-plate fade is 0.79 mag. The last bin before the eruption has one plate.
- Most 1940s plates of this field are meteor-camera plates and are rejected; including them gives 0.77 mag. Plate images were not inspected.
- The star's current status is stated only from Pei and others (no eruption as of 11 July 2026). AAVSO data were not used because whether the download needs an account is unresolved.
- `scripts/stellar_outburst.py` builds its "severe" AFLAGS mask from shifts 7, 10, 25, 27 and 28, which in daschlab's 1-based numbering are bits 8 (bad plate quality), 11 (multiple-exposure blend), 26 (suspected defect), 28 (rejected blend) and 29 (large smoothing correction). Not changed here; confirm these were the intended flags.

## Federal simplified acquisition threshold (federal-sat, 22 December 2026)

- New page `federal-sat.html`: new federal contract awards (base transactions, types A–D) just under $250,000 fell from 2.69× to 2.09× the baseline after the threshold rose to $350,000 on 1 October 2025; just under $350,000 rose from 1.44× to 2.25×. Round amounts without a rule ($200,000, $300,000, $400,000) changed by −0.12 to 0.00. The pre-registered rule for "moved" held; the old pile has not gone.
- Narrowed design: monthly downloads use the API's award-total filter ($50,000 to $20 million), because a full month is about half a million transactions. Two unfiltered months show the filter keeps about 98% of base awards in range; awards whose total later left that span are missing.
- The after period is 11 months and stops at August 2026 because Defense Department data are published after 90 days. Re-run `scripts/federal_sat_fetch.py` with a later `LAST_MONTH` to extend it; the before/after test is fixed in `scripts/federal_sat.py`.
- Confounds not tested: the funding lapse (1 October–11 November 2025; a sensitivity drops those months), the micro-purchase and commercial-procedure changes in the same rule, and the FAR rewrite deviations adopted by agencies on different dates (the Defense Department's Part 13 deviation from 1 February 2026).
- Contingency-operation thresholds are not separated. 41 U.S.C. 134 was not re-read; the change, date and citation were read from the Federal Register XML (90 FR 41872).
- Local checks: `python3 -m compileall` fails on `scripts/dc_card_limits.py` under the Xcode Python 3.9 (backslash in an f-string); it passes under Python 3.12, as in CI. `scripts/check_home.mjs` fails its keyboard-focus outline check with the local Chrome for Testing build on `origin/main` as well; all other home-page checks pass with 16 cards.

## Expanded planet-search review
- Automatic follow-up reimported the CLI module, splitting manifests between timestamped directories. The CLI now registers its active module before importing follow-up code. Existing artifacts retained both directories.
- Arbitrary targets inherited a fixed comparison-sector list. Follow-up now inventories every sector from 1 to 107 and processes up to four newest available comparison sectors, recording the complete bounded inventory. Target-specific progress filenames prevent overwrites.
- Verification: the expanded search and broader follow-up both executed successfully; standard-library and browser regression checks passed at the code commit.

## TIC 120977099 deeper-check review
- Shuffled samples initially retained destination errors instead of their original uncertainties, and surrogate searches used a different BLS oversampling default. Both are fixed: paired flux/error permutation and explicit oversample=5 throughout. Identity-shuffle and unequal-uncertainty fixtures run before the corrected null. The earlier run's null statistics are superseded.

## Contact details in evidence exports — fixed in draft PR20
- The text privacy check omitted emails, and raw source mirrors, images and CI exports bypassed it. Covered the contact details inside the EPA and DC contract documents and the contract image, and kept every document as supporting evidence. Raw source jobs are paused; astronomy artifact paths now select scientific inputs and curated results.
- Privacy checks now fail on detected contacts, unreviewed downloadable documents or unreadable images. Committed pages are checked before generators run. Tests cover encoded emails, mailto links, unchanged clean inputs, contact-bearing inputs and OCR failures. The current audit found no contacts in text or 55 site images. The Git history was rewritten on 22 December 2026 to use the covered copies throughout. Checked documents are listed by hash in data/evidence/reviewed-documents.json.

## Fresh-survivor position never read — fixed
- The pixel check reported its strongest pixel 1.15 pixels from TIC 17632938 but left the source "unresolved" and called it the strongest lead. Fitting the position puts the dips on another star. `scripts/dip_position.py` now places every dip with five or more complete events, with a synthetic two-star test. Any future survivor needs this check before it is called a lead.
- The one-off workflow that deleted public Actions outputs, and its script, are removed so they cannot run again.

## Fresh-survivor pixel uncertainty — fixed
- Missing events differed by pixel, but the original SEM used the global event count. This could overstate a sparsely observed pixel's significance. The correction uses per-pixel finite counts, excludes fewer than three events from peak selection and preserves missing values as null.
- The unequal-coverage fixture and live pixel rerun passed. The result remains a descriptive difference-image diagnostic, not a calibrated source localization or planet validation.

## Airport thermometers and the 2020 flight collapse (22 Dec 2026)

- Negative result. 56 hub airports against 495 nearby stations, hourly, 2015–2024: April–December 2020 ran −0.01°C against the usual difference (ordinary years −0.10 to +0.05). None of the ten planned comparisons passes two standard deviations.
- One comparison chosen after looking does stand out: April–December against January–February of the same year, −0.17°C in 2020 (2.8 SDs). Most of it appears at 1–4 am too, when hubs have almost no passenger flights, and it comes from an unexplained high in December 2019 to February 2020. Treated as a lead only.
- Flight counts are national totals, not per airport. A per-airport count (FAA operations data) would allow a dose test; the FAA site was not reachable from the build machine.
- Seven ordinary years is a small sample for the spread. Station moves and sensor changes were not looked up.
- Hourly monthly means cannot see a brief spike from one aircraft, so the page says nothing about single record highs.
- The first pass used daily highs and lows (2008–2025) and gave the same answer with more noise; it is described on the page but its code is not in the repository.
- Literature search found no published test of this question, but searches from the build machine could not reach Crossref or OpenAlex.

## Wind farms and night temperatures at weather stations (22 Dec 2026)

- Negative result. 48 stations that gained five or more turbines within 5 km: night lows +0.00°C against neighbours (−0.10 to +0.10). 15 with a turbine within 2 km: +0.07°C (−0.14 to +0.28). Placebo scatter per station is 0.36°C.
- Only seven stations have three or more turbines within 2 km (+0.20°C at night, but +0.25°C by day too), and none stands inside a large wind farm, so the in-farm effect reported by field campaigns is not tested.
- Fixed after review (22 Dec): distance groups first counted only turbines built by the year after arrival, which put New Raymer, Colorado (eight turbines within 2 km added in 2011, inside its comparison years) in the 2 to 5 km group. Groups now count turbines built through the end of the six later years.
- Summer lows rose 0.08°C at all stations, but summer highs rose 0.07°C too, which is not the night-only pattern; neither is distinguishable from zero.
- Turbine matching ran in a browser because the build machine cannot reach the USGS site; `scripts/wind_farm_stations_match.js` reproduces it, and the output was saved by hand. Rerunning later will pick up newer turbines.
- Arrival is known by year only; wind direction was not used; neighbours were not screened for turbines beyond the 5 km list; station moves were not looked up.
- 18 of 80 matched stations dropped for thin data and 4 for a change in reading time.
- Literature: a 2026 review preprint (wes-2026-118) cites no before-and-after study from routine stations; only the first 100,000 characters of it were read.
- Earlier work added 22 Dec: Liu and others 2021 (doi 10.1007/s00376-021-0290-0) used routine station records at one Chinese wind farm (affected against unaffected station, 1981-2018; night warming up to 0.95°C). Only the abstract and press release were read, so its station distances and before-and-after periods are not confirmed. The page no longer says no routine-station study exists.

## Gaia DR4 wobble check of long-period Kepler giant candidates (22 Dec 2026)

- New page `gaia-koi-wobble.html`: 126 candidates fitted at the known transit period. One lead: K00422.01. Corrected 22 Dec after the project's validation check, which we confirmed with our own calculation: the star is about 1.54 solar radii (not the Kepler table's 1.05), Kepler saw two transits (the table says 4), the transit is too short for a circular orbit (eccentricity at least 0.74), and the companion is then about 0.2 solar masses (0.17 to 0.28) and 0.19 solar radii, with a velocity swing near 6 km/s. First version said 0.12 solar masses, circular. Unconfirmed; needs spectra around the next transit (about 30 May 2027). It was already listed among likely false positives in 2015 (Planet Hunters VIII, pixel offset); the mass estimate is what is new.
- K05805.01 does not pass (score 19.0, chance 1 in about 5,000 against a line of 1 in 25,200). An earlier version counted it as a weak pass.
- K03811.01 passes the free-timing fit strongly. It is a known double-lined eclipsing binary (Santerne et al. 2016), so it is a check of the method, not a finding. NASA's table still calls it a candidate.
- K01375.01 (Kepler-1746 b, a confirmed planet) passes the free-timing fit at its own period, but Gaia resolves a second star within 2 arcseconds and such stars give false passes. Not followed up; could be worth a separate look.
- The detection rule was changed three times after the first run. The third change came from an automated review of the pull request: the chance value now uses an F-test (the noise level is fitted from the same data) and the 0.01 allowance is shared across the two fits. Nine stars pass, not ten. With the corrected rule the scrambled-period control gives no pass in 200 runs; its strongest transit-timed score is 20.4 against 34.7 for K00422.01.
- The saved evidence from the 22 Dec download does not record whether any request to Gaia's orbit tables failed (the download code dropped that list; fixed for later runs). The three passing stars Gaia does not list were re-queried by hand on 22 Dec in the four tables: no rows, with a positive control (`data/evidence/gaia-koi-wobble/table_recheck.json`). The other 123 were not re-queried.
- Circular orbits and dark companions are assumed for masses and limits. A stretched orbit can hide from the transit-timed fit (K03811.01 did).
- Star masses for all 126 candidates now come from Gaia DR4 (ap_xp, FLAME), not the Kepler table. The table mass was off by more than 30% for 23 stars and the radius for 39. Mass limits moved by at most 43%; the typical limit went from 90 to 87 Jupiter masses. Gaia's values are single-star model estimates and were not checked against spectra. Candidate sizes were not refitted; three no-wobble candidates would exceed 22 Earth radii with Gaia's star radius (listed on the page).
- Literature check for K00422.01 covered the sources listed on the page; it was not a full review. Added 22 Dec: K00422.01's star is absent from the OpenOrbit catalogue (El-Badry et al., arXiv:2612.30798, 4.1 million Gaia DR4 orbits) and from the gaia-companion-hunt candidate lists; record in `data/evidence/gaia-koi-wobble/prior_catalogue_check.json`. The other non-detected stars were not looked up in OpenOrbit.
- The four mass limits below 13 Jupiter masses were not individually checked for a correct star match.
- `scripts/test_gaia_koi_wobble.py` needs NumPy and SciPy and is skipped in the workflow; the page test runs there.

## Post-merge fixes to the ClinicalTrials.gov check (22 Dec 2026)

- Fixed (Codex review of PR 15): outcomes labelled standard error are no longer tested when the two averages may be correlated, as adjusted averages from one model can be. All 41 flags of that kind (19 trials) are withdrawn; the page now makes no claim about standard deviations posted as standard errors. Only 105 outcomes in 25 trials remain testable.
- Fixed: NCT05511935 mixes a 1 to 10 scale with a ten times larger one. Records where one factor of 10, 100 or 1,000 explains both the difference and the interval are set aside. Standard errors posted as standard deviations: 217 outcomes in 72 trials (was 220 in 73).
- The contributions page now lists every page, and `test_site_index.py` fails if one is missing.

## Follow-up branch left out of PR 8 (22 Dec 2026)

- Order dates: the four-year order screen was rebuilt with corrected local dates (98 groups, was 97). Three group ids are gone and four are new.
- Gaia DR4 transits: Gaia-TROI-00951 (KIC 3850464) shows no dip in 18 Kepler quarters; the data cannot separate a Gaia false alarm from eclipses that began after 2013. Gaia-TROI-00967 is Kepler false positive K06930.01; the 1.25 period ratio is unexplained. Gaia and Kepler never overlap in time.
- Link check of 21 Dec (`data/evidence/link-check/latest.json`) predates the merges of 22 Dec: 1,051 links, 11 broken. `scripts/link_redirects.py` now sends five dead addresses to checked replacements. Not fixed: the removed July 2022 DCSS award PDF on dc-card-limits (no archived copy found). Rerun `scripts/site_links.py` on a machine with open internet.

## Contribution search coverage — review fix
- Code/content bug: contributions.html still described only 29 stars, although four checked-in sector-search records contain 989 distinct TIC identifiers and fresh-star-results.md rejects the previous leading signals.
- Fixed the canonical contribution section to report the deduplicated coverage, no remaining planet candidate, TIC 17632938's off-target dip position, and the bounded-sample limits. Linked the existing results and evidence; no new experiment or discovery is claimed.
- Regression: test_site_index.py recomputes the count from all four frozen records and checks coverage, outcome and evidence link. It failed before the edit. All 42 tests in site-index, privacy, novel-search and review-regression suites passed, along with the privacy checker and a local HTTP entry-point check.

## Contract identity and provenance integrity — local review fix
- Independent numbered supplier masks cannot be joined across the contract and order derivatives. Reproduced 83 masked contract rows of 6,762, and 6,869 masked grouped order rows representing 10,255 orders of 83,842. Exact ID matching finds 5,977 groups; all 669 masked comparisons have different strings, which does not establish different suppliers.
- Fixed `contract_key` silently choosing the first of multiple CW identifiers. Six groups formerly normalised to one contract are now excluded as ambiguous. Synthetic tests cover repeated IDs, conflicting IDs, independent masks (equal and unequal), multiple option-period rows and public aliases.
- `dc_linkage_audit.py` records source-derivative SHA-256 values, all candidate row indexes, matching basis and unverified supplier status in `data/research/dc-linkage-integrity.json`. Inputs, fields, IDs and masked names are unchanged. No original private bytes or mapping are available here; no masks were reversed.
- Gaia table_recheck.json now explicitly identifies its evidence type as manual transcription and absence of preserved source response. Reported counts are retained as reported, not promoted to verified capture.
- The 17 files deleted in 9591264/af64297 are all present and byte-identical both to their pre-deletion bytes and to restoration commit 4cb50d1. This is a restoration-integrity check, not a new privacy review or permission to uncover details. ClinicalTrials withdrawals remain unchanged.
- Verification: 45 standard-library test scripts and compileall pass with Python 3.12; targeted linkage tests, ledger idempotency, site privacy and contact-audit tests pass. Chrome entry-point checks pass at 800, 375, 320 and 1280 pixels. Five scientific suites were skipped because their dependencies are absent. The default Python 3.9 cannot parse several existing Python 3.12 f-strings; no source changes were made for that environment mismatch.

## Release validation of the integrity fixes (25 Dec 2026)

- Fixed: the linkage audit could exact-match two identical fields containing multiple distinct CW identifiers despite calling them ambiguous. Ambiguity now excludes both exact and normalized matching; the synthetic identical-field regression passes. The frozen linkage ledger is unchanged.
- Fixed: the pilot builder recursively listed unrelated private cache files in the public manifest. It now updates only the pilot inputs actually consumed and preserves existing historical entries. Its test checks both generated outputs and restores them on failure. A synthetic private-cache fixture verifies exclusion; the published manifest is unchanged.
- Corrected the contribution summary: the four saved searches cover 989 distinct stars, but their outcome records do not establish rejection of every expanded-search signal. No new planet is established; several leading signals were rejected and others remain unvalidated. Both outcome records are linked.
- Corrected the Gaia page's treatment of the handwritten recheck. The 25 December official-query metadata records two validated CSV responses and two unavailable tables (HTTP 503 on both attempts). The successful orbit query recovered a known-orbit control. This does not establish complete catalogue absence. Original response bytes remain private; query parameters, response hashes and parsed star IDs are recorded in table_recheck_capture.json.
- Release blocker: none of the four local DC annual files matches the SHA-256 recorded in dc-four-years.json. The local 2023 and 2025 files each contain one additional order; aggregate local rows are 78,059 versus the published 78,057. No matching earlier snapshots were found locally. The population regression now checks hashes before counts and deliberately continues to fail on these inputs. Raw files and published results were not rewritten. This mismatch does not establish an upstream error or misconduct.
- All five previously skipped scientific suites now execute in the declared scientific environment. Two Roman download-dependent checks remain skipped because the original Roman files are unavailable; synthetic checks pass. No new scientific experiment or discovery claim was added.

## DC snapshot discrepancy resolved by independent reproduction (25 Dec 2026)

- The four retained annual files exactly match the 18 December publication (34e8098), and their 80 retained API pages reproduce their bytes. They were older snapshots, not unexplained corruption. The 22 December publication changed the date handling and source hashes; those exact later originals were not found. The service reports that historical queries are unsupported.
- A separate current capture returned 78,057 rows. Against the older inputs, one order is absent in each of 2023 and 2025; all retained older rows fall within the corrected date bounds, so bounds alone do not explain those absences. Source row IDs, refresh timestamps, requester fields and a few agency/status fields also changed. No identity values are published or inferred, and absent rows do not establish cancellations or misconduct.
- Rebuilding from the current capture and applying the existing privacy transform reproduces every published value and all 98 groups exactly, except the four input hashes. Updated only those hashes. `data/research/dc-snapshot-recheck.json` preserves the before/after hashes, query metadata and field-change counts. This is a new dated reproduction, not recovery of the unavailable 22 December bytes.
- `DC_ORDER_RAW` selects an explicit private annual-input directory without overwriting the retained older cache. All ten DC review tests pass against the current verified inputs; an older cache still fails the hash guard. Original source files remain unchanged.
- Roman: seven official source files match their published hashes, including both WCS files; the target-on-detector test now passes with the optional pinned readers. The Gaia input request failed, six large image/calibration files were not fetched in this bounded check, and the generated footprint catalogue original remains absent. Eight input-hash subtests remain explicitly skipped. Fixed the prior test's silent omission of absent or large files, with regressions. No image analysis or discovery claim was added.
