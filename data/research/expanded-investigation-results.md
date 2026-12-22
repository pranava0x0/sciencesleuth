# Expanded planet and DC spending investigations

## Planet search

The expanded run searched 500 eligible light curves from 489 distinct stars in TESS sectors 106 and 107, after inspecting 1,821 files. Known TOI, confirmed-planet and community-candidate identifiers were excluded. The archive selection remains bounded and is not a whole-sector or whole-sky census. [Sector 106 output](planet-search-106-expanded.json) · [Sector 107 output](planet-search-107-expanded.json) · [Executed search](https://github.com/pranava0x0/sciencesleuth/actions/runs/51095600823).

Six signals received follow-up using both SAP and PDC flux, multiple detrending windows, individual-event removal and available comparison observations. These tests do not constitute statistical planet validation. [Selected signals](expanded-shortlist.json).

Two leading signals, TIC 24623618 and TIC 24623623, are 14.9 arcseconds apart. Their initial fitted periods are 3.088 and 3.077 days; allowing wider dips yields approximately 3.066 days for both. Pixel images show both dips coming from the same place, the brighter star TIC 24623618: 1.5 arcseconds from it in its own images, and 12.9 arcseconds from TIC 24623623, on the side toward the brighter star, in the other's. They are one signal, not two. Their depths also change strongly with detrending. [Position check](dip-positions.json). [First light curve](initial-vet-24623618.json) · [Nearby light curve](initial-vet-24623623.json).

The broader follow-up inventoried sectors 1–107 and processed up to four newest available comparison sectors per target. No signal is established as a planet. Older-sector timing failures are not decisive without propagating period uncertainty. [Executed follow-up and original FITS](https://github.com/pranava0x0/sciencesleuth/actions/runs/51097844845).

| Target | What the additional observations show |
|---|---|
| [TIC 24623618](repeat-vet-24623618.json) | No comparable dip at the fixed predicted times in sectors 98, 6 or 5. The sector 107 dip comes from this star. |
| [TIC 24623623](repeat-vet-24623623.json) | Rejected: the dip is light from the brighter star above. In sector 98 the corrected flux shows no dip at the fixed times, while the uncorrected flux does (about 3,350 ppm). |
| [TIC 121711742](repeat-vet-121711742.json) | The strong sector-106 signal does not repeat at its predicted times in adjacent sector 107. |
| [TIC 2761733](repeat-vet-2761733.json) | A dip appears at predicted times in sector 29, but the broad shape and sparse usable coverage in sector 42 prevent a planet interpretation. |
| [TIC 102031398](repeat-vet-102031398.json) | A dip repeats in sector 105, weakens in 104 and is absent at fixed times in 103/96. Stellar variability and period uncertainty remain unresolved. |
| [TIC 120977099](repeat-vet-120977099.json) | A dip repeats in adjacent sector 107: approximately 749 ppm in sector 106 and 428 ppm in 107 under the 1.5-day PDC detrending test. A wider-duration search favors a broad feature near half the initial period. Later checks point to ordinary variation of the star, which AAVSO lists as a rotating variable. [Assessment](tic120977099-assessment.md). |

These are deliberately unvalidated signals. Catalog exclusion is incomplete novelty evidence, formal signal-to-noise is not a global false-alarm probability, and the pixel position check covers only signals with at least five complete events. The repeat in TIC 120977099 is additional evidence to investigate, not a planet discovery.

## Cardozo: equal amounts under different agreement references

Four Metropolitan Office Products orders share the Cardozo educational-supplies title and total $24,841.74. Two are each $2,423.81: PO710458 cites C12770-V3 and has voucher VOO02809; PO710468 cites C13260-V5 and has voucher VOO04921. Both distinct vouchers appear in the payment portal. The two larger orders are $9,999.82 and $9,994.30. [Original order fields and voucher captures](dc-additional-evidence.json).

The exact-title screen caught only part of the buying. Live city records list ten FY2024 orders placed July 9–18, 2024 whose titles name Cardozo and Metropolitan Office Products, totaling $87,468.34. Their titles differ: teacher supplies, classroom supplies, office supplies, giveaways. One of them, $26,238.81, cites its own contract number. The four above are the ones with matching titles. The city's records show agreement C12770-V3 on 909 orders from seven suppliers and C13260-V5 on 98 orders, so both look like standing agreements that many orders draw on. Two different agreement numbers for one supplier are therefore not unusual by themselves. [City purchase-order records](https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Government_Operations/MapServer/16), checked 22 December 2026.

The unresolved question is whether the two equal orders bought different items. Different vouchers establish separate recorded payments, not duplicate invoices. The portal has null invoice fields; no itemized receiving evidence was obtained. The order amount alone cannot establish the required competition route. An earlier note here cited a 2018 oversight report as calling C12770-V3 a DC Supply Schedule arrangement; a later check could not confirm that wording, so it is no longer relied on.

## OSSE: two equal equipment orders, two vouchers

Advanced Network Consulting orders PO685218 and PO685423 share a Dell-equipment title and agreement reference C16679-V4. Each is $99,090. The portal lists separate vouchers VOM11312 and VOM27272, totaling $198,180, dated June 13 and June 17, 2023. Item quantities, invoice identifiers and separate delivery scopes are not established. The order title itself refers to a blanket purchase agreement. The city's records show C16679-V4 on 63 Advanced Network Consulting orders for several agencies, including three smaller OSSE Dell orders under the same agreement, so repeated orders are how it is normally used. The terms are still needed before drawing a conclusion about splitting. [Order and payment records](dc-additional-evidence.json).

## Dunbar: the small vouchers explain the arithmetic

7 Pointe Planning orders PO688518-V2 and PO688517-V2 total $19,986.65. Each base PO has a large voucher plus a separate $4 voucher: $9,985.20 + $4 = $9,989.20, and $9,993.45 + $4 = $9,997.45. Thus the public vouchers reconcile to the latest order amounts. The shared title and close amounts still leave the purchase scopes unresolved, but there is no unexplained payment-total difference in these records. [Order and payment records](dc-additional-evidence.json).

## Coverage and records

The FY2022–2026 scan read 93,215 rows, excluded inconsistent duplicate order roots, kept latest versions, and retained 83,262 positive noncancelled orders. It found 11 groups under the exact-title/seven-day/near-amount screen. No group met the stronger shared-requisition screen. The saved order rows behind this scan were in an Actions artifact that has since been deleted, so repeating it means querying the city's live records again; on 22 December 2026 they still returned 93,215 rows. Later runs keep the rows with contact details covered. Displayed titles can be truncated; matching them does not prove identical full scopes. [Full screen](dc-expanded-search.json).

Full and base contract-number searches for the Cardozo and OSSE references returned empty successful responses. These searches did not locate the authorizing agreements; they do not show the agreements do not exist. Payment account and payment-instrument fields were omitted before saving. [Preserved responses](../evidence/dc-additional-orders/original/) · [Acquisition run](https://github.com/pranava0x0/sciencesleuth/actions/runs/51096276488).

The two equal-payment groups are worth checking against invoices, packing lists, receiving reports and agreement terms. No improper purchase or previously unreported misconduct has been established.
