# Fresh-star search results

The search added **500 distinct stars** in TESS sectors 104 and 105, bringing the combined frozen searches to **989 distinct TIC identifiers**. There is no overlap between the fresh and earlier expanded samples; the original 29 stars are already included. This is a bounded sample, not a complete sky search. [Sector 104](planet-search-104-fresh.json) · [Sector 105](planet-search-105-fresh.json) · [Earlier sector 106](planet-search-106-expanded.json) · [Earlier sector 107](planet-search-107-expanded.json)

## TIC 17632938: the dips come from a different star

The light curve has a repeating dip every **0.7274 days** (about 17.5 hours), roughly **one hour** long and **4,343 ppm** deep in corrected flux. It appears in both corrected (PDC) and uncorrected (SAP) flux, and no single event creates it. [Discovery fit](planet-search-104-fresh.json) · [Flux and event checks](fresh-vet-17632938.json)

**It is not a planet around this star.** Images taken during the dips show the missing light about **24 arcseconds away**, just over one TESS pixel, near RA 264.609, Dec −43.651. The pixel there dims by 1.35%; the pixel on TIC 17632938 dims by 0.11%. Thirty events were used, and the position shifts by only about 0.05 pixels when events are redrawn. TIC 17632938 itself appears where the file says it should. [Position check](dip-positions.json) · [Code](../../scripts/dip_position.py) · [Earlier pixel result](fresh-survivor-pixels.json) · [Original target-pixel file](https://stpubdata.s3.amazonaws.com/tess/public/tid/s0104/0000/0000/1763/2938/tess2026137223500-s0104-0000000017632938-0306-s_tp.fits)

A fainter eclipsing pair of stars whose light spills into the aperture is the usual cause of this pattern. Which star it is has not been settled: no star in the AAVSO variable index within 3 arcminutes of the target is listed at that period. The pipeline already estimated that only 48% of the light in the aperture belongs to TIC 17632938.

The public SPOC inventory through sector 107 has only sector 104 for this star, and ExoFOP lists no TESS planet candidate for it. [Inventory](fresh-vet-17632938.json) · [Catalog response](fresh-survivor-catalog.json) · [ExoFOP](https://exofop.ipac.caltech.edu/tess/target.php?id=17632938)

**No planet candidate remains from this search.**

## Other outcomes

- TIC **123269198** failed the stronger evidence checks: the apparent corrected-flux dips do not have consistent support in uncorrected flux or the recovered comparison sectors. It is deprioritized. [Follow-up](fresh-vet-123269198.json)
- Sector **105** produced five initial shortlist signals; all failed the broad-dip/inverted-flux screen. Sector **104** produced twelve initial signals, three passed that screen, and the two strongest received repeat-observation follow-up. TIC **160991022**, the third survivor, was held back by the declared follow-up cap and checked later: its dips come from about 40 arcseconds away, within 3 arcseconds of [Gaia DR3 6703318122171985024](https://vsx.aavso.org/index.php?view=api.list&ra=276.19517&dec=-49.26188&radius=0.03&format=json), already listed by AAVSO as an active binary star (RS CVn type). It is rejected. [Position check](dip-positions.json) · [104 triage](planet-triage-104-fresh.json) · [105 triage](planet-triage-105-fresh.json)
- The triage thresholds are heuristic and can discard real planets. The search does not estimate completeness or an astrophysical false-alarm rate. [Selection and method](fresh-star-search-method.md)

## DC invoice search

The procurement and vendor-evaluation documents inspected did not supply an invoice/receiving-report pair establishing delivery or double payment. Some scanned pages remain unresolved; the appeals archive failed broad positive-control searches. No new suspicious-payment finding is claimed from this batch. This repository holds no copy of those documents; the council site has them, and the job that read them is paused until copies can be kept. Source URLs, hashes, selected attachments and unreadable-page counts are recorded in the [coverage record](dc-invoice-search-2026-12-22.json). Cardozo and OSSE requests remain drafts.
