# Surfside register reconciliation

26 December 2026 · Science Sleuth · base 431a9b5

**Matching within each report left 27 apparent repeat groups. Matching across reports left 25.** These are groups of equal amounts for the same payee code on different checks. We cannot identify duplicate obligations, cleared payments, repayment, loss or wrongdoing from this comparison.

## Selection and scope

The [town archive](https://www.townofsurfsidefl.gov/departments-services/finance/check-registers) lists two overlapping August 2024 reports. The discovery handoff described a pre-extraction criterion of more than half of the shorter report recurring in the longer one. We have no independent timestamp for that decision. This replication knew the results in advance. The three-report screen, window comparison and diagnostic controls are exploratory. No other periods or municipalities enter the denominator.

The [aggregate receipt](surfside-registers.json) lists original URLs, file sizes, page counts and SHA-256 digests. Amounts there are signed integer cents. Source reports remain with the town. No payee names, record identifiers, row hashes or transaction-level exports are included here.

| Official report | Rows | Positive regular | Negative regular | Marked zero | Drafts | Net dollars |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [June 1–28](https://www.townofsurfsidefl.gov/docs/default-source/default-document-library/financial-documents/check-registers/2024/06-all-check-register-june-1-28-2024.pdf) | 296 | 288 | 4 | 4 | 0 | 2,284,170.71 |
| [July 1–26](https://www.townofsurfsidefl.gov/docs/default-source/default-document-library/financial-documents/check-registers/2024/07-all-check-register-july-1-26-2024.pdf) | 159 | 155 | 3 | 0 | 1 | 1,081,113.34 |
| [August 1–23](https://www.townofsurfsidefl.gov/docs/default-source/default-document-library/financial-documents/check-registers/2024/08--all-check-register-august-1-23-2024.pdf) | 148 | 143 | 4 | 1 | 0 | 965,035.39 |
| [August 1–30](https://www.townofsurfsidefl.gov/docs/default-source/default-document-library/financial-documents/check-registers/2024/08--all-check-register-august-1-30-2024.pdf) | 170 | 165 | 4 | 1 | 0 | 1,119,895.78 |

## Two readings of the same source

One reader groups MuPDF spans by baseline at the date column. A second reader uses pdfminer through pdfplumber to find character lines in the number column and parse fields from the line. This avoids treating text that runs up against a date as part of the date. The vendor name is excluded from the comparison. Only the explicit void marker is tested there. The two engines agreed in order on all 773 entries, including the overlap. Both use the same underlying PDFs. They provide no independent accounting or bank evidence.

The readers freeze a tuple of immutable records in memory before matching. Identity uses the printed bank and instrument number, date, signed cents, payee code, payment type and zero-void marker. Leading zeros are preserved. A marked void requires zero cents and no payee code. All 11 negatives in the three-report sample had regular payment type. Each final summary reconciles by payment count and amount when negatives and marked zeros are combined as voids. For August that means four negatives totaling −$10,618.54 plus one zero. We used payment counts rather than the separate payable counts.

Comparing the two August reports as multisets of bank, number, date and signed cents yielded 148/148 matches. The complete stored fields also agreed for the shared window. The 22 subsequent rows added $154,860.39 and reused no earlier number. Adding both reports would count the shorter report twice and produce $2,084,931.17, or 86.17% above the longer register. This is a risk when combining reports with clearly stated dates.

## What the matching window changes

We excluded the shorter August report. The remaining three contain 625 rows netting $4,485,179.83. Their ranges span 84 of 92 calendar days, with rows on 20 dates. June 29–30, July 27–31 and August 31 lie outside the windows. An uncovered day or a day with no listed entry cannot establish payment inactivity. The sample may miss both original checks and later reversals.

The screen requires at least two distinct positive regular check numbers under the same payee code and exact amount. A negative offsets only an earlier positive with the same bank, number and payee code and exactly opposite cents. Repeated instrument keys within a sign stop the analysis. The screen recomputes groups after removing paired positives, leaving all other original rows intact.

| Allowed matching | Paired negatives of 11 | Repeat groups |
| --- | ---: | ---: |
| None | 0 | 27 |
| Within each month | 3 | 27 |
| Across all three reports | 8 | 25 |

Three negatives had no eligible earlier positive. All four August negatives matched June positives. Two had a different check for the same code and amount on the reversal date. A replacement is plausible. No reason is given. Without requiring the number we get ten candidate pairs for eight negatives, including two ambiguous cases. Reversing the chronology or increasing the required positive amount by one cent gives zero candidate pairs in each control. Neither diagnostic estimates a population error rate.

The two groups that disappeared (7.4% of 27) accounted for five of the 71 checks in the initial groups. Three reversals left one check in each group. Two of these three matches crossed a month boundary. The remaining 25 groups contain 66 checks, with different dates within each group. Recurring bills, installments and separate invoices remain possible. A code need not identify a unique legal or related party.

An independent in-memory SQLite join and grouped count on the second reader reproduced all four report totals, the overlap, the three window counts and the balance reconciliation. It used no additional sources. We check the exact amounts in memory and publish only counts for the affected groups. Combining small-group balances with counts could disclose individual amounts.

## Reproduce

From the checkout, the first two commands verify aggregate arithmetic, coverage and fixed replay counts and run synthetic and page regressions without network access. The third retrieves only the four pinned PDFs in memory, requires both readings to agree and compares the full aggregate result with the receipt. The live check used Python 3.12, PyMuPDF 1.26.4, pdfplumber 0.11.9 and curl. The code is specific to this report layout. Changed bytes stop the replay.

```sh
python3 -B scripts/surfside_registers.py
python3 -B scripts/test_surfside_registers.py
.venv-kepler/bin/python3 -B scripts/surfside_registers.py --live
```

## Follow-up through October 24, 2024

26 December 2026 · Science Sleuth · base 893d510

**All 25 groups kept the same 66 checks** at the September 30 and October 24 cutoffs. We froze the groups as of August 30 and allowed no new positive checks. We chose the next two reports in the [town archive](https://www.townofsurfsidefl.gov/departments-services/finance/check-registers) to test sensitivity to delayed reversals. An earlier search suggested the outcome before this replay.

The report through September 30 contains 159 rows and the report through October 24 contains 135. The [replay](../../scripts/surfside_followup.py) pins the original summer receipt and source files by SHA-256. It excludes the shorter August report, checks both readers against each other and reconciles counts and signed totals with the printed summaries in memory.

We applied the original reversal rule to the frozen group members alone. At each cutoff we compared the exact set of members in each group with the August baseline. Checking only the number of groups would miss a group that shrank but still repeated. The [public receipt](surfside-followup.json) gives one membership verdict covering both dates.

August 31 remains uncovered. Reversals in reporting gaps or after October 24 could change the result. The registers cannot establish bank clearance, duplicate obligations, repayment, loss or misconduct.

The first command checks the public receipt against its fixed schema and the summer baseline. The second runs offline regressions. Only the live replay reads the original PDFs and verifies membership. It retains no transaction records.

```sh
python3 -B scripts/surfside_followup.py
python3 -B scripts/test_surfside_followup.py
.venv-kepler/bin/python3 -B scripts/surfside_followup.py --live
```
