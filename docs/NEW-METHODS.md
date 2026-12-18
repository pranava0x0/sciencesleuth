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
