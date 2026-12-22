# TIC 120977099: stronger periodic variability, not a validated planet

The additional checks weaken the interpretation of the original 4.643-day feature as a planet transit. AAVSO's variable star index already lists the star as a rotating variable, an ordinary cause for a smooth repeating change. The checks do not prove that cause or rule out every possible planet. [Executed measurements](tic120977099-deep-results.json).

## Unmasked fitting

This analysis uses a running median without masking the presumed transit, evaluates SAP and PDC flux separately, and fits sector 106 before applying its fitted ephemeris to sector 107. Both sectors had already been inspected, so this is not a blind validation set. [Code](../../scripts/tic120977099.py).

All six combinations of flux product and detrending window select the longest allowed dip, 10 hours. Preferred periods range from about 2.336 to 4.736 days as detrending changes. At a 1.5-day PDC window, the best period is 2.3403 days; Astropy's harmonic-model comparison favors a smooth periodic model over the box model in both sectors. The original 4.643-day ephemeris can still produce a formal dip, but its depth depends strongly on preprocessing. A persistent periodogram peak alone does not distinguish a transit from stellar variability or an instrumental effect. [Complete fits and diagnostics](tic120977099-deep-results.json).

The 4-hour block-shuffle test produced no maximum exceeding the observed maximum in 64 trials. This establishes only that this particular short-block null does not reproduce the signal. The blocks are shorter than the fitted 10-hour dip and can destroy longer correlated variations; the result is not a planet probability or a survey-wide false-alarm rate. Observed, inverted and shuffled searches use identical grids, and each shuffled flux sample retains its uncertainty. Identity-shuffle and unequal-uncertainty checks passed in the run. [Null maxima and limitations](tic120977099-deep-results.json).

## Pixel evidence

Original target-pixel FITS files were recovered for sectors 106 and 107. The saved difference matrices include the target's WCS position and the extraction aperture. These are descriptive global in/out differences, not calibrated difference-image localization; stellar/background variability, pointing behavior and timing uncertainty remain confounders. They do not establish that a planet transits this star. [Pixel matrices](tic120977099-deep-results.json).

## Has anyone else been investigating it?

The public ExoFOP target response contains no TOIs, community candidates, confirmed planets or planet parameters. Its upload-count endpoint reports zero public time-series, spectroscopic or imaging observations, files, observing notes and planet-parameter submissions. The file-list endpoint contains only its header. These are observations about ExoFOP's public records, not a statement that nobody has studied the star. The target exists in stellar surveys and has several catalog aliases. [Preserved public responses](tic120977099-catalog-check.json) · [ExoFOP target](https://exofop.ipac.caltech.edu/tess/target.php?id=120977099).

Exact-name searches covered TIC 120977099, CD-24 1789, 2MASS J03390398-2341341, Gaia DR3 5085674696501016192, both TYC 6447-677-1/6447-00677-1 spellings, UCAC4 332-004119 and WISE J033903.96-234134.1. No relevant planet paper or independent candidate report surfaced. Some search results were unrelated identifier collisions; they were excluded. The attempted SIMBAD ASCII acquisition failed with HTTP 404, so it supplies no negative finding. This does not cover unpublished/private work, unindexed papers or every survey database. No worldwide-first claim is supported.

## Preserved inputs

Original light curves, pixel files, catalog responses, request metadata, hashes and derived arrays are retained in the [corrected acquisition artifact](https://github.com/pranava0x0/sciencesleuth/actions/runs/51106396518/artifacts/17565924511), subject to 90-day Actions retention. Curated outputs and public catalog text are committed here. The earlier run's shuffled statistics are superseded because it used inconsistent grid settings and did not permute uncertainty weights with flux.

## Cardozo and OSSE delivery records

Public exact-identifier searches for the purchase orders and vouchers did not locate itemized invoices, packing lists, receiving reports or asset/serial-number records. Contract-number searches from the preceding investigation returned empty successful responses. The actual delivery/duplicate-goods question remains unanswered. [Existing source evidence](dc-additional-evidence.json).

Two scoped records requests specify the original invoices, line items, PO/receipt matching records, delivery evidence, credits/reversals and applicable agreement terms; the OSSE request also asks for nonpersonal device identifiers. They remain drafts and have not been submitted. [Draft requests](cardozo-osse-records-requests.md) · [DCPS request instructions](https://dcps.dc.gov/page/open-government-and-foia-dcps) · [OSSE request instructions](https://osse.dc.gov/service/osse-open-government-and-foia).
