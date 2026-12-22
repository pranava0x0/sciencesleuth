# Fresh-star search results

The search added **500 distinct stars** in TESS sectors 104 and 105, bringing the combined frozen searches to **989 distinct TIC identifiers**. There is no overlap between the fresh and earlier expanded samples; the original 29 stars are already included. This is a bounded sample, not a complete sky search. [Sector 104](planet-search-104-fresh.json) · [Sector 105](planet-search-105-fresh.json) · [Earlier sector 106](planet-search-106-expanded.json) · [Earlier sector 107](planet-search-107-expanded.json)

## TIC 17632938: a repeating signal whose source remains unresolved

The discovery light curve has a **0.72742-day period**, roughly **one-hour dips**, and **4,343 ppm fitted depth**. The signal persists in both corrected PDC and uncorrected SAP flux across the three tested detrending windows, and removing any one event does not eliminate it. The secondary and odd/even checks did not reject it. These are screening diagnostics, not a false-positive probability. [Discovery fit](planet-search-104-fresh.json) · [Flux and event checks](fresh-vet-17632938.json)

The corrected target-pixel check uses **30 locally bracketed events**, with each pixel's uncertainty based on its own finite event count. The strongest pixel is about **1.15 pixels** from the catalog position. The aperture's CROWDSAP value is **0.484**: the pipeline estimates substantial contaminating light. The SAP and PDC depths differ substantially. This pixel calculation is neither a fitted point-spread-function localization nor evidence that the dip belongs to this star. A blended eclipsing binary or instrumental signal remains possible. [Pixel result and input hash](fresh-survivor-pixels.json) · [Original target-pixel file](https://stpubdata.s3.amazonaws.com/tess/public/tid/s0104/0000/0000/1763/2938/tess2026137223500-s0104-0000000017632938-0306-s_tp.fits)

The public SPOC inventory checked through sector **107** supplied only the discovery sector for this TIC. That does not rule out observations in full-frame images or other surveys. ExoFOP returned no TOI, community-candidate entry, planet-parameter record or uploaded follow-up file on this check. Catalog absence does not establish worldwide novelty or exclude unpublished work. [Inventory](fresh-vet-17632938.json) · [Curated catalog response and hash](fresh-survivor-catalog.json) · [ExoFOP](https://exofop.ipac.caltech.edu/tess/target.php?id=17632938)

**No planet is established.** The next useful evidence is independent photometry and a calibrated source-localization check, rather than additional fits of the same crowded light curve.

## Other outcomes

- TIC **123269198** failed the stronger evidence checks: the apparent corrected-flux dips do not have consistent support in uncorrected flux or the recovered comparison sectors. It is deprioritized. [Follow-up](fresh-vet-123269198.json)
- Sector **105** produced five initial shortlist signals; all failed the broad-dip/inverted-flux screen. Sector **104** produced twelve initial signals, three passed that screen, and the two strongest received repeat-observation follow-up. TIC **160991022**, the third survivor, remains unvetted because of the declared follow-up cap. It is not a rejected planet or a promoted candidate. [104 triage](planet-triage-104-fresh.json) · [105 triage](planet-triage-105-fresh.json)
- The triage thresholds are heuristic and can discard real planets. The search does not estimate completeness or an astrophysical false-alarm rate. [Selection and method](fresh-star-search-method.md)

## DC invoice search

The procurement and vendor-evaluation documents inspected did not supply an invoice/receiving-report pair establishing delivery or double payment. Some scanned pages remain unresolved; the appeals archive failed broad positive-control searches. No new suspicious-payment finding is claimed from this batch. Source URLs, hashes, selected attachments and unreadable-page counts are recorded in the [coverage record](dc-invoice-search-2026-12-22.json). Cardozo and OSSE requests remain drafts.
