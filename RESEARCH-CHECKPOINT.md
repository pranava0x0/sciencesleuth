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
6. Review the completed shredded-paper benchmark scores. The sanitized replica
   recovered 27/38 adjacent joins; the full development page recovered 23/26;
   the missing-piece sensitivity recovered 19/22 testable original joins.
   These are benchmark results, not a newly reconstructed historical document.
   Preserve terminal-stage scoring rather than selecting a better earlier stage.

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
