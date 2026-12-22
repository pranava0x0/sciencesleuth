# Source access notes — 18 December 2026

Working inputs and commands: [new investigation methods](docs/NEW-METHODS.md). Frozen analysis results include hashes; raw downloads stay local.

- PASS: public ArcGIS purchase-order data works. Complete contracts, itemized invoices and approvals remain missing for the new examples.
- SBA: the 2024-09-30 $150,000-and-up CSV works; no EIN or recovery ledger fields.
- DASCH DR7: querycat, lightcurve, cutout and plate metadata work. System Python handles TLS; the isolated environment failed certificate validation on some hosts. The V630 8 December 1982 jacket is available; the 14 December jacket is absent.
- UnShredder: original p01.png and two physical-strip scans work. These are a benchmark with a known original.
- DARPA: original full-resolution puzzle input was not recovered; the Columbia project page alone is insufficient.
- D1/D2: both author-linked Google Drive dataset IDs listed in the method notes returned 404. Do not spend another run retrying those same links without evidence of restoration.
- Stasi: no open fragment corpus located. Source-side access gap, not an attempted reconstruction failure.
- Washington heat record (22 Dec 2026): NCEI Access Data Service daily-summaries works without a key, one station per request in 20-year pieces. The documentation names "standard" and "metric" units without stating the degree scale; a metric copy of 2020-2025 confirmed standard is °F for all five stations. HOMR station histories work at `https://www.ncei.noaa.gov/access/homr/services/station/<HOMR id>?date=all` (the old `/homr/services` path redirects). The Washington Post Capital Weather Gang 2015 articles and mrcc.purdue.edu station histories could not be opened; no NWS statement on the 2014-2015 National Airport sensor fault was found.
