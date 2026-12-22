# Source access notes — 18 December 2026

Working inputs and commands: [new investigation methods](docs/NEW-METHODS.md). Frozen analysis results include hashes; raw downloads stay local.

- PASS: public ArcGIS purchase-order data works. Complete contracts, itemized invoices and approvals remain missing for the new examples.
- SBA: the 2024-09-30 $150,000-and-up CSV works; no EIN or recovery ledger fields.
- DASCH DR7: querycat, lightcurve, cutout and plate metadata work. System Python handles TLS; the isolated environment failed certificate validation on some hosts. The V630 8 December 1982 jacket is available; the 14 December jacket is absent.
- DASCH DR7 for T Coronae Borealis (22 Dec 2026, public API, no key): `querycat` at 239.87567, +25.92017 and `lightcurve` for APASS_J155930.2+255513 (2,882 rows, 2,605 with a calibrated magnitude) and four comparison stars. The public API refuses a 3600-arcsec catalogue radius; 2400 works. The catalogue's `v_flag` ("uncertain magnitude") is set on 669 of 688 stars within 1200 arcsec, so it cannot be used to pick comparison stars. Acknowledgement text from dasch.cfa.harvard.edu/citing/. AAVSO data were not used (whether download needs an account is unresolved).
- UnShredder: original p01.png and two physical-strip scans work. These are a benchmark with a known original.
- DARPA: original full-resolution puzzle input was not recovered; the Columbia project page alone is insufficient.
- D1/D2: both author-linked Google Drive dataset IDs listed in the method notes returned 404. Do not spend another run retrying those same links without evidence of restoration.
- Stasi: no open fragment corpus located. Source-side access gap, not an attempted reconstruction failure.
- Washington heat record (22 Dec 2026): NCEI Access Data Service daily-summaries works without a key, one station per request in 20-year pieces. The documentation names "standard" and "metric" units without stating the degree scale; a metric copy of 2020-2025 confirmed standard is °F for all five stations. HOMR station histories work at `https://www.ncei.noaa.gov/access/homr/services/station/<HOMR id>?date=all` (the old `/homr/services` path redirects). The Washington Post Capital Weather Gang 2015 articles and mrcc.purdue.edu station histories could not be opened; no NWS statement on the 2014-2015 National Airport sensor fault was found.
- USAspending transaction downloads (`/api/v2/download/transactions/`, no key, 22 December 2026): jobs of 40,000–300,000 rows took 2–6 minutes each to build; a `columns` list keeps files small. The `award_amounts` filter applies to the award total, not the transaction amount. Requests without a browser-like User-Agent were refused once by the content network. Defense Department contract actions appear after 90 days. Used by `federal-sat`.
- Federal Register API and full-text XML (federalregister.gov) for 90 FR 41872 work without a key.

## School purchasing follow-up — 21 December 2026

- Masked copies, public links, directions and original checksums are in [data/evidence/source-documents](data/evidence/source-documents/README.md). See the [manifest](docs/data/dc-school-source-manifest.json) for retrieval times and failed attempts. The extracted text and page images were deleted with the original download; remake them from the PDFs.
- Laser Art: exact public contract-portal queries for C1652 and C1652-V5 returned zero results. Supplier-name searches returned CW107849 (2023 base and 2024 option), not the agreement effective for the August 2022 orders. This is a missing public document, not proof that no agreement existed. Do not use the later agreement to establish the earlier ordering rules.
- The 2023 Laser Art agreement is scanned. Poppler rasterization followed by Tesseract produced 33 pages; pages 2–3 were checked against saved images for ordering and ceiling-price provisions.
- The 2025 DCPS bulk and Dunbar contracts have usable native text and itemized schedules. Invoices and signed receiving reports were not obtained.
- A Dell quote for Williamson County supplies one independent P2425H comparison, with a different date and agreement. No contemporaneous independent quote for the exact bulk Lenovo configuration was recovered.
- West Chester quote: HTTP 403 (blocked); CSU Channel Islands candidate: HTTP 404 (dead); procurement-procedures manual mirror: HTTP 406 (unavailable to this fetcher). None supplies a verified price or historical ordering rule here.
- Four saved vendor histories produced two linked-order groups. One PO with contradictory nonempty agency names is excluded and reported. Coverage is bounded; same-day exact-title matching misses multi-day or differently titled requirements.

## Quantity and yearly-supplier follow-up — 21 December 2026

- All 20 registered spending detectors were rerun on committed saved inputs. The new supplier-year screen uses 83,842 order rows across represented fiscal years 2022–2026 and retains other suppliers and masked payees in denominators. Source coverage is not a complete expenditure ledger.
- The alternate official payment endpoint returned 11 in-scope PO726151 voucher rows; every InvoiceNumber and InvoiceDate was null. Retain that as an unavailable invoice check, not an absence of duplicates. Account/payment-instrument fields were omitted before saving; the original response hash is retained.
- Live order queries matched PO726151 to GAGA-2025-C-0142 and status “Receiving”. Exact contract-field queries did not recover a purchase order for Dunbar task order GAGA-2025-T-0233; a missing match is not proof no PO exists.
- CW105702 base documents are available through the contract-detail document IDs. The published agreement's page 3 states a $10m annual ceiling, while the portal's base/first-option metadata lists $950,000. The original and extraction are archived separately. Do not treat a metadata ceiling as an independently verified contract limit.
- Targeted OST, IdeaCrew and Taoti order histories were fetched across FY2022–2026. Seven OST groups share role code, year, contract and amount across separate Capital/Local labels after current-version selection. Role codes do not establish employee identity.
- OCFO's published contract inventory labels the staffing arrangement competitive and records Local and Capital funding. Council records show a $40m staffing option and a $13.5m IdeaCrew option. These are reasons to inspect task allocations and staffing records, not infer missing approval or steering from supplier concentration.
- Source captures: [data/evidence/source-documents](data/evidence/source-documents/README.md). The rerun outputs were deleted with the original download; `scripts/run_detectors.py --date 2026-12-21` gives the same 20 summaries. Curated inputs and worksheets retain hashes, query URLs and record identifiers.

## School delivery follow-up
- The award page links the executed contract only. Exact voucher/PO searches and the DCPS oversight response did not supply itemized invoices or receipts. This is a bounded unsuccessful search, not proof the records do not exist.
- Contract pages 8 and 14 specify shipment tracking, intake inspection and the administrator's records. Oversight page 108 identifies the annual device inventory as another cross-check. These records are now named in the draft request.
- Copies and directions: [data/evidence/source-documents](data/evidence/source-documents/README.md). The curated scope and hashes are in docs/data/dc-delivery-search.json. No supplier login or private portal data accessed.


## New hardware and planet searches
- Hardware source provenance is under data/evidence/dc-hardware-orders/. Copies of the contract PDFs, native text and OCR are published with staff contact details covered; the portal holds the originals. The order screen and curated voucher records are in docs/data/dc-hardware-orders.json. Null invoice fields do not establish that invoices do not exist.
- Both the full C14711-V2 reference and base C14711 are searched. The historical CW110259 competitive award is counterevidence against inferring the procurement route from the amount alone.
- TESS: two MAST inventory approaches timed out. The official public AWS mirror works. Normal science sector 107 is identified by DRN 145; the numerically larger sector 1751 is a short comet observation and is unsuitable for the chosen baseline criterion.
- The bounded Sector 107 search inspected 120 uncatalogued target files from the first 1,000 object keys and searched 29 eligible light curves. This selection is not a complete sky or sector sample. Frozen output: data/research/planet-search-107.json; source URLs and input hashes identify the original FITS; superseded broad artifacts were removed because they bundled unreviewed catalog contact data.
- A TOI/confirmed-table exclusion does not cover community candidates, eclipsing binaries, papers or unpublished work. No worldwide novelty assertion is supported by those exclusions.

- Follow-up of TIC 11637334 used PDC and SAP flux, three detrending windows, local event baselines and original sectors 3, 30, 97 and 107. The fixed ephemeris did not repeat consistently; an inverted full search was stronger. Results are in docs/data/planet-vetting-11637334.json. Period uncertainty limits interpretation of old-sector non-detections; this is not a planet candidate or a definitive astrophysical classification.


## Fresh targets and invoice exhibits
- Completed 500 additional distinct stars in sectors 104/105; combined frozen samples contain 989 distinct TICs. Results: data/research/fresh-star-results.md. The TIC 17632938 dips come from a different star about 24 arcseconds away, so no planet candidate remains. Dip positions: data/research/dip-positions.json, from scripts/dip_position.py.
- The DGS 2026 attachment bundle contains 83 embedded files. Inspection covered procurement/protest attachments 26–27 and vendor evaluations 53–73. No invoice/receiving-report pair was identified in those selected files; seven pages in attachment 26 remain unresolved. Do not treat the rest of the bundle as searched.
- EOM and BOE 2026 bundles had no invoice-screen hits in readable text, but two EOM and eleven BOE pages remain unresolved after OCR. Original URLs, hashes and coverage: data/research/dc-invoice-search-2026-12-22.json.
- The Contract Appeals Board interface returned zero for both targeted searches and broad controls (invoice, contract). This interface is not a verified negative source; retry only after establishing a working control.
- Public source exports must contain curated claims or scientific measurements, not raw staff or observer contacts. Source-capture CI jobs remain paused until a private archive/export path exists. Raw text must not be emitted to public logs.
