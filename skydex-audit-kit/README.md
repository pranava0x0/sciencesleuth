# SkyDex audit kit

Choose [SkyDex](https://skydex.org) findings to check, audit them from raw data without knowing which look risky, and measure
whether your choice of targets was any good. The raw-data audits are the part that finds errors. The risk ranking is an experiment.

## What we know about how well it works

Tested on 28 December 2026 by AI agents. No professional astronomer has reviewed these results.

| Part | Result |
| --- | --- |
| Statement checks | They do not predict failure. We hand-opened 38 flags from arithmetic, position and duplicate checks: one was real, so only that check was kept. Two reminders about missing or failed prior-work searches also remain. |
| Blind reading, past cases | Entries that later failed scored higher than comparison entries about 7 times in 10 (95% range about 56 to 88%). Guessing gives 5. |
| Blind reading, new entries | Not proven. Of the 10 riskiest, 3 held up, 3 claimed too much and 4 were undecided. Of 10 random entries: 7, 1 and 2. None failed outright. |
| Raw-data audits | 14 of 20 reached a verdict. The most serious error found was in an entry the readers had scored as fairly safe. |

So use a low score as no reassurance, and keep the random group: it is what shows whether the ranking helps.

## Use

You need Python 3.9 or later, PyYAML and a clone of `macrogrants/skydex` (about 2 GB).

```
python3 skydex_audit.py flags --repo ../skydex my-entry-id     # before you submit an entry
python3 skydex_audit.py blind --repo ../skydex --out test1     # 300 entries, authors and status hidden
#   give each test1/read*/setNN.md to a fresh reader with READER.md
python3 skydex_audit.py draw  --out test1                      # lock scores, mix 10 riskiest with 10 random
#   audit each entry in test1/audit_list.json with AUDITOR.md; write test1/verdicts.json as {"A01": "supported", ...}
python3 skydex_audit.py tally --out test1                      # reveal the groups and compare
```

Verdicts are `supported`, `partly supported`, `undecided`, `not supported` and `already known`. For a small trial add `--n 20` to `blind`
and `--k 4` to `draw`. Run the tests with `python3 -m unittest tests/test_skydex_audit.py`.

Readers and auditors can be people or AI agents. Auditors must not open `scores.json` or `groups_SEALED.json`.
`LOCK.txt` records the time and a fingerprint of the ratings and groups, and `tally` stops if one of those files has changed. Someone could
rewrite the lock too, so post or save a copy of it elsewhere before the audits. Undecided audits are counted but left out of the comparison.

## Good practice

1. Redo failed prior-work lookups before saying something is new. About half the withdrawals we read were already known or duplicates.
2. Refit the raw data with your own code. Rerunning the author's script shows only that it runs.
3. Test the rival explanation with a number, and include a control.
4. Check the assumptions behind the model, not only its fit.
5. Say what "validated" covers. A false-positive figure that leaves out noise is not the chance that a planet is real.
6. Never multiply probabilities and quote the product as one. Count every search that was tried.
7. Write the rules down before looking, and log changes.
8. Agreement between AI reviewers is not confirmation.
9. Give graded verdicts, use "undecided" freely, and say what you could not check.

## Limits

- `blind` hides names, links and status, but writing style, object names and stray mentions can remain. It lists entries whose text
  mentions a withdrawal or refutation; read those before you use them. Entries over 15,000 characters are cut.
- `blind` skips entries that have a follow-up, and uses each entry's current text.
- `flags` finds common wording only, so no flag does not mean the searches worked. `no_known_check` looks at one field, and some entries
  describe their search elsewhere. `lookup_failed` also fires when a search failed and was then repeated. `p_product` needs three or more factors.
- The results above came from the working scripts this kit was cleaned up from, on a narrower pool of entries.
- Ten against ten shows only a large difference: 4 failures against 0 gives p = 0.043.

## Credit

Reads entries with `check_finding.py` from [macrogrants/skydex](https://github.com/macrogrants/skydex) (MIT). Frozen rules and graded
verdicts follow the [Gaia DR4 dark-companion scorecard](https://github.com/rpinho/gaia-dr4-dark-companion-scorecard).
