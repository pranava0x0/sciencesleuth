# FEMS hardware source records

Original contract PDFs are saved unchanged in `original/`. Native text layers are in `extracted/`. The full agreement's native text contains corrupt control characters, so a separate OCR copy is retained in `ocr/`; it does not replace the PDF or native text.

`manifest.json` records source URLs, acquisition times, original and derivative hashes, and extraction outcomes. Payment captures omit account and payment-instrument fields before persistence; their original-response hashes identify the source bytes. JSON files under `original/` include those explicitly redacted responses.

The acquisition run is https://github.com/pranava0x0/sciencesleuth/actions/runs/50885854459. Rendered OCR pages remain in that run's 90-day artifact; the PDFs, native text, combined OCR and public JSON responses are committed here.

The contracts are historical context. They do not establish the authorization, item quantities or delivery for the five 2026 orders. OCR prices require comparison with the page image before use.
