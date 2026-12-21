# Source access notes — 18 December 2026

Working inputs and commands: [new investigation methods](docs/NEW-METHODS.md). Frozen analysis results include hashes; raw downloads stay local.

- PASS: public ArcGIS purchase-order data works. Complete contracts, itemized invoices and approvals remain missing for the new examples.
- SBA: the 2024-09-30 $150,000-and-up CSV works; no EIN or recovery ledger fields.
- DASCH DR7: querycat, lightcurve, cutout and plate metadata work. System Python handles TLS; the isolated environment failed certificate validation on some hosts. The V630 8 December 1982 jacket is available; the 14 December jacket is absent.
- UnShredder: original p01.png and two physical-strip scans work. These are a benchmark with a known original.
- DARPA: original full-resolution puzzle input was not recovered; the Columbia project page alone is insufficient.
- D1/D2: both author-linked Google Drive dataset IDs listed in the method notes returned 404. Do not spend another run retrying those same links without evidence of restoration.
- Stasi: no open fragment corpus located. Source-side access gap, not an attempted reconstruction failure.

## School purchasing follow-up — 21 December 2026

- Original PDFs, native text and OCR page images/text are preserved separately in a timestamped archive. See [manifest](docs/data/dc-school-source-manifest.json) for hashes, source URLs, failed attempts and archive link. The Actions archive has a 90-day retention setting; download it for permanent retention.
- Laser Art: exact public contract-portal queries for C1652 and C1652-V5 returned zero results. Supplier-name searches returned CW107849 (2023 base and 2024 option), not the agreement effective for the August 2022 orders. This is a missing public document, not proof that no agreement existed. Do not use the later agreement to establish the earlier ordering rules.
- The 2023 Laser Art agreement is scanned. Poppler rasterization followed by Tesseract produced 33 pages; pages 2–3 were checked against saved images for ordering and ceiling-price provisions.
- The 2025 DCPS bulk and Dunbar contracts have usable native text and itemized schedules. Invoices and signed receiving reports were not obtained.
- A Dell quote for Williamson County supplies one independent P2425H comparison, with a different date and agreement. No contemporaneous independent quote for the exact bulk Lenovo configuration was recovered.
- West Chester quote: HTTP 403 (blocked); CSU Channel Islands candidate: HTTP 404 (dead); procurement-procedures manual mirror: HTTP 406 (unavailable to this fetcher). None supplies a verified price or historical ordering rule here.
- Four saved vendor histories produced two linked-order groups. One PO with contradictory nonempty agency names is excluded and reported. Coverage is bounded; same-day exact-title matching misses multi-day or differently titled requirements.
