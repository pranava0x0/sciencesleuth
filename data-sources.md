# Source access notes — 18 December 2026

Working inputs and commands: [new investigation methods](docs/NEW-METHODS.md). Frozen analysis results include hashes; raw downloads stay local.

- PASS: public ArcGIS purchase-order data works. Complete contracts, itemized invoices and approvals remain missing for the new examples.
- SBA: the 2024-09-30 $150,000-and-up CSV works; no EIN or recovery ledger fields.
- DASCH DR7: querycat, lightcurve, cutout and plate metadata work. System Python handles TLS; the isolated environment failed certificate validation on some hosts. The V630 8 December 1982 jacket is available; the 14 December jacket is absent.
- UnShredder: original p01.png and two physical-strip scans work. These are a benchmark with a known original.
- DARPA: original full-resolution puzzle input was not recovered; the Columbia project page alone is insufficient.
- D1/D2: both author-linked Google Drive dataset IDs listed in the method notes returned 404. Do not spend another run retrying those same links without evidence of restoration.
- Stasi: no open fragment corpus located. Source-side access gap, not an attempted reconstruction failure.
- USAspending transaction downloads (`/api/v2/download/transactions/`, no key, 22 December 2026): jobs of 40,000–300,000 rows took 2–6 minutes each to build; a `columns` list keeps files small. The `award_amounts` filter applies to the award total, not the transaction amount. Requests without a browser-like User-Agent were refused once by the content network. Defense Department contract actions appear after 90 days. Used by `federal-sat`.
- Federal Register API and full-text XML (federalregister.gov) for 90 FR 41872 work without a key.
