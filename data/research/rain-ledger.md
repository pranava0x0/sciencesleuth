# Could another town’s rain date an Oxford ledger?

Science Sleuth · 26 December 2026 · simulation on known dates

Met Office · [Contains public sector information licensed under the Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)

## Outcome

We simulated hiding a calendar year while keeping the station and month labels. With twelve months, **five of seven Oxford years earned a correct date**. The other two were first in the ranking but failed the acceptance rule. Shortening the strip to January–June produced two correct dates, a wrong date and a false date for an absent year. No actual undated manuscript was recovered.

| Test | Unique first, present | Accepted correct | Accepted wrong | Withheld, present | False dates, absent | Correct by sum | False dates by sum, absent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| January–December | 7/7 | 5/7 | 0/7 | 2/7 | 0/7 | 1/7 | 7/7 |
| January–June | 3/7 | 2/7 | 1/7 | 4/7 | 1/7 | 2/7 | 6/7 |

Full years met the local success rule, including beating the annual total. The six-month sensitivity failed it. Totals have no rejection threshold and abstain only on a tie. The short total comparison tied for the 1931 control. A first-place tie in the pattern method gives rank one but never counts as a unique first. This matters for 1942 in the short test.

The [28 decisions](rain-ledger.json) retain both leading years and scores, the lead, true rank and score where present, accepted choice, outcome and nearest total. The short test dated Oxford 1940 as 1937 and Oxford 1931 as 1935. We selected 1940 after scoring to illustrate the change. Its true rank moved from sixth to first when the whole year was used. The diagram shows relative ranks within each strip. It cannot establish that any individual month caused the change.

## Evidence and limits

- [Met Office historic station directory](https://www.metoffice.gov.uk/research/climate/maps-and-data/historic-station-data), [Oxford station text](https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/oxforddata.txt) and [Ross-on-Wye station text](https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/rossonwyedata.txt). The inputs came from displayed station rows, column six, monthly rainfall in mm. The directory lists Ross from 1931. The text includes December 1930. The fixed pool starts in 1932.
- The local protocol record precedes the extract record by 23 seconds. This is local ordering only. The authors could see dates when preparing the strips. Only the scoring function lacked the Oxford year. The replication already knew the expected outcomes.
- All 168 Oxford and 240 Ross values were present, numeric and unstarred. No imputation. Published monthly figures can still omit up to two days. A separate reading of the official displayed rows agreed for all 408 selected numbers. This replay used the same local transcription and independently recomputed its fingerprint, totals and results. Neither check verifies gauge readings, source processing or original file bytes. The station files can change.
- No station files were downloaded for this replay. The [site terms](https://www.metoffice.gov.uk/policies/tandc) have exclusions. We distribute our derived scores, a limited rank illustration and analysis code. The source rows remain local. No automated retrieval is part of the code.
- The small samples share stations, seasons and a search pool. The absent years all precede the pool. These are descriptive checks on a known January start, without transcription errors or arbitrary missing months. They do not measure general reliability, establish priority or authenticate a document.

## Reproduction

The first commands check the pinned derived ledger, page and synthetic cases without source observations. The last two require a separately held local extract. Use Python 3.9 or newer, standard library only.

```sh
python3 -B scripts/rain_ledger.py
python3 -B scripts/test_rain_ledger.py
python3 -B scripts/rain_ledger.py --csv "$RAIN_CSV"
RAIN_CSV="$RAIN_CSV" python3 -B scripts/test_rain_ledger.py
```

The CSV header is `station,year,month,rain_mm`. Station keys are `Oxford` and `Ross`. Each required calendar month occurs exactly once. The original extract SHA-256 in the ledger covers only the local CSV. For comparison across serializations, sort by station and numeric year and month. Serialize each row as `station|year|month|tenths` with unpadded integers and a final LF per row. The FNV-1a 64-bit fingerprint is `8272344837834350149`. The integer sum is 231133 tenths of a millimetre. This is a transcription check, not a cryptographic proof of provenance.

The independent scorer assigns midranks to sorted runs of equal values. Its leading scores, margins, true-year scores, ranks, decisions and nearest totals agreed across both lengths with the original local results (SHA-256 `3d2cc333d090b6f8aff56342bea90d14a09e3ad1c288317fa6df4bce4c2358b1`, score tolerance 1e-13). The optional test independently compares all 560 candidate correlations using pairwise order counts. The replay stops on incomplete or changed coverage rather than issuing a new verdict on a reduced sample.

## Original local protocol

To reproduce the local plan bytes, encode the block as UTF-8 with LF line endings and a terminal newline. Restore one trailing space on each of its last two lines. Its timing claim comes from the original investigator. The checksum in the ledger identifies the text only.

```text
Science Sleuth | Can an undated Oxford rainfall strip be dated from another town?
Locked before opening either measurement file. Only the Met Office station index consulted for locations, start years and field definitions.
One source: Met Office historic station data, Oxford (query) and Ross-on-Wye (reference). Both open by 1931 and roughly 90 km apart at similar latitude. No station replacement. Simulation, no claim of a real lost page.
12 rainfall values (mm) in Jan-Dec order. No year, neighboring strips, temperature, annual date hints or one-to-one matching. Query each of 1939..1945, all seven calendar years spanning WWII. Reference fixed to 1932..1951, first 20 full calendar years after listed opening year. Decoys Oxford 1925..1931 (seven immediately before reference) are known absent. Require all 12 months numeric unstarred rainfall per strip, no imputation. Report any losses. If reference incomplete, report reduced exercise and withhold pass. Missing targets count as failures. Missing controls preclude pass.
Primary: rank all reference years by descending Spearman correlation of corresponding 12 monthly totals (midranks), unique winner only. Accept if r >= 0.75 AND r - second >= 0.10. Ties, constant, below cutoffs abstain. Comparator nearest annual rainfall total in absolute mm, ties fail. Report every true rank, top two and comparator winner. Negative control: same acceptance on 7 out-of-range Oxford strips.
Claim passes only if >=5 of 7 targets correctly accepted, zero wrong acceptances, zero accepted decoys, and more correct acceptances than comparator correct top ones. Report raw top ones regardless. Also report sensitivity to a shorter tear (Jan-Jun only, same r, margin and cutoffs on same eligible rows, no rescue). No fitting.
```
