# Can a missing page join Hamlet to The Tempest?

Science Sleuth · 27 December 2026

**The same rule that made 56 correct joins and no wrong ones in a complete candidate pool made two false joins when we removed the correct answer.** A torn corner and a transposed pair of letters left the two decoys without competing clues. The printed details were already documented in the edition. Our test measures how they affect matching across six plays. It failed our standard for recovering missing page order.

## Design and answer key

We inspected the markup for *The Comedy of Errors* and excluded it. We saved the [local plan](folio-joins-plan.md) at 08:34 UTC before reading the six test transcriptions. It has no independent timestamp. We chose two comedies, two histories and two tragedies by name. The sample represents one digital edition of one copy, with substantial dependence between trials.

The [page receipt](folio-joins.json) records the download URLs, full-file SHA-256 digests, image identifiers, XML page labels, catchwords and opening excerpts. The six files totaled 2,509,786 bytes. The edition's consecutive page breaks within each play provide the answers. This simulates loose digital pages. A physical leaf has two sides, and we did not model removal of paired sides or use paper texture.

| Bodleian XML source | Image IDs | Positions | Joins tested | Correct with all present |
|---|---|---:|---:|---:|
| [The Tempest](https://firstfolio.bodleian.ox.ac.uk/download/xml/F-tem.xml) | 20–39 | 20 | 19 | 5 |
| [A Midsummer Night’s Dream](https://firstfolio.bodleian.ox.ac.uk/download/xml/F-mnd.xml) | 165–182 | 18 | 17 | 10 |
| [Richard II](https://firstfolio.bodleian.ox.ac.uk/download/xml/F-r2.xml) | 347–369 | 23 | 22 | 8 |
| [Henry V](https://firstfolio.bodleian.ox.ac.uk/download/xml/F-h5.xml) | 425–451 | 27 | 26 | 14 |
| [Macbeth](https://firstfolio.bodleian.ox.ac.uk/download/xml/F-mac.xml) | 741–761 | 21 | 20 | 7 |
| [Hamlet](https://firstfolio.bodleian.ox.ac.uk/download/xml/F-ham.xml) | 762–792 | 31 | 30 | 12 |
| Total | | 140 | 134 | 56 |

The first *Tempest* page break, image 20, represents the catalogue verso. Its transcription has no opening or clue. We kept the position under the all-images rule. Excluding it after scoring leaves 56 correct of 133 and the same two false joins on individual deletion. Restarting the fifth-page count at the title changes that test to 29 correct of 83 retained and one false of 25 stranded. No interpretation depends on this boundary choice.

## Matching without page numbers

We used the original readings in the Text Encoding Initiative markup, skipping running heads, signatures, editorial notes, supplied headings, expansions and corrections. For page 33 we also excluded an editorial heading marked “suppied”. Removing that misspelled tag's content left every candidate set and outcome unchanged. Gaps divide words. We kept speaker names, printed headings and stage directions. A second parser independently checked the first three letter tokens and catchwords in all 140 positions against the full files. The longest clue has three tokens.

The matcher ignores case and punctuation, treating runs of letters as tokens. It compares a complete clue with the same number of opening tokens. File order, labels, image numbers, neighbors and play identities cannot help choose among candidates in the main test. A page cannot follow itself. Terminal pages can receive a join but are never senders. That last condition uses known boundaries. We know which side is an opening and we start from a scholarly transcription, advantages that real fragment recovery may lack.

Across 134 senders and 139 possible other openings per sender there were 18,626 potential pairs. Of 134 transitions, 129 had a readable clue and 111 had their true successor among the exact matches. There were 294 matching pairs. For 22 senders no opening fit, 53 had multiple possibilities and 59 had one. The main rule requires exactly one choice and no other sender claiming that opening, even an ambiguous sender. This removed three more proposals. We checked that randomly relabeling the images and changing input order preserved all primary joins.

## Results against the local plan

The complete collection had to yield at least 67 correct joins. The collection with every fifth image hidden needed at least 42 correct among the 83 remaining true joins. No wrong join was allowed in any primary condition. No rule cleared that standard.

| Rule | Correct of 134 intact | Wrong intact | Wrong of 134 single deletions | Correct of 83 retained | Wrong retained | Wrong of 26 stranded |
|---|---:|---:|---:|---:|---:|---:|
| Unique both ways | 56 | 0 | 2 | 31 | 0 | 1 |
| Unique opening only | 59 | 0 | 12 | 34 | 0 | 2 |
| First word, unique both ways | 55 | 0 | 3 | 32 | 0 | 2 |
| Known play, unique both ways | 90 | 0 | 2 | 53 | 0 | 1 |

In the 134 single-deletion trials we removed the true next image as both sender and receiver, scoring only its stranded predecessor. Any proposal for it is wrong. In the simultaneous test we removed images 5, 10, 15 and so on within each play, counting from one. We lost 26 images including 25 eligible senders. The 109 surviving senders split into 83 with their successor and 26 without. The single false join in this test repeats one of the individual traps. These are overlapping tests, not three distinct errors. No result estimates a population error rate.

## Why the wrong answers looked safe

The first accepted join, image 22 to 23, has “Good” at the foot and at the next opening. We visually checked both. There was no wrong primary proposal with all images present. We checked both deletion traps against the scans. The [visual ledger](folio-joins-scans.json) gives exact image-region links and hashes. Image numbers below correspond to the digits in the edition's axc filenames.

* **Macbeth 144 to 142.** Image 754 ends with “Macb.” and offers two matches, 752 and 755. Removing 755 leaves only 752. The preceding catchword on 751 is “Mcab.” in both the Bodleian and Folger 68 images. The Bodleian XML has that original plus an editorial correction to “Macb.”. Giving 751 the corrected clue creates competition for 752. This blocks the wrong backward join.
* **Hamlet 269 to The Tempest 4.** Image 779 ends with “Which”. Images 780 and 24 both qualify under the punctuation rule. Removing 780 leaves 24. The lower right of its predecessor, 23, is damaged. An editorial note before the break for 24 mentions “Which” in other copies. We read “Which” in the Folger 68 image at the bottom of *The Tempest* page 3. Giving this clue to 23 introduces a second claim on 24. We cannot read or restore what was lost in the Bodleian copy.

**Post hoc comparisons.** Each trial substitution blocks only its own single-deletion error. Both together leave zero such errors and 56 intact successes. With every fifth image hidden, 24 is absent but 23 remains. Its trial clue now competes for 780, suppressing the valid 779 to 780 join. The result drops to 30 of 83 with zero false joins. This demonstrates a cost of the rule on these examples. We did not change the source readings or tune the pass criterion.

## Do jumps in the labels survive visual inspection?

This was an exploratory check after seeing the labels. Of 133 transitions with two numerical labels, eight failed to increment by one. We read all 13 distinct headers at the ends of those transitions. Six breaks were visible in print. Two arose from the same discrepancy between the downloadable XML and the image.

| Image sequence | XML labels | Scan readings | Breaks visible in print |
|---|---|---|---:|
| The Tempest 25–27 | 5, 8, 7 | 5, 6, 7 | 0 of 2 |
| A Midsummer Night’s Dream 180–182 | 160, 163, 162 | 160, 163, 162 | 2 of 2 |
| Hamlet 766–767 | 156, 257 | 156, 257 | 1 of 1 |
| Hamlet 788–790 | 278, 259, 280 | 278, 259, 280 | 2 of 2 |
| Hamlet 791–792 | 281, 280 | 281, 280 | 1 of 1 |

The *Tempest* label is the page-break attribute n at axc0026-0.jpg. Image 28 does show an 8. We have no evidence of the reason for the difference and did not audit every normally incrementing label. [MIT’s Hamlet guide](https://shea.mit.edu/ramparts/commentaryguides/what_is_a_folio/pagenumbers/pagenumbers.htm) already describes the 156 to 257 jump. “What” is visible on both sides of this transition, but it matches five openings. The rule correctly declined to choose. The jump alone cannot establish that leaves went missing.

## Sources and reproduction

Text adapted from [The Bodleian First Folio, digital facsimile of the First Folio of Shakespeare’s plays, Bodleian Arch. G c.7](https://firstfolio.bodleian.ox.ac.uk/), under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). We selected text from the [digital transcriptions](https://firstfolio.bodleian.ox.ac.uk/downloads.html), normalized spacing and calculated matches. See the [edition's attribution guidance](https://firstfolio.bodleian.ox.ac.uk/about.html#citation). [ArchBook on corrections](https://drc.usask.ca/projects/archbook/corrections.php) gives background on catchwords and printing errors.

Photos © Bodleian Libraries, University of Oxford. We used the [image manifest](https://iiif.bodleian.ox.ac.uk/iiif/manifest/390fd0e8-9eae-475d-9564-ed916ab9035c.json) to locate the selected images by one-based sequence and check labels. It lists CC BY-NC 4.0 for images, whereas the project describes CC BY 3.0. We link photographs without embedding or redistributing them. We used [Folger Shakespeare Library STC 22273 Fo.1 no.68](https://www.folger.edu/explore/shakespeare-in-print/first-folio/bookreader-68/) as a second copy for two visible words. The library cautions that the bookreader crops pages for display. We use it for corroboration only. This is not a census of variants across copies.

Run with Python 3.9+ from the repository root. The first three commands are offline. The last two contact the public repositories.

```sh
python3 -B scripts/folio_joins.py --full
python3 -B scripts/test_folio_joins.py
python3 -B scripts/folio_joins.py --exhibit
python3 -B scripts/folio_joins.py --live
python3 -B scripts/folio_joins.py --images
```

The full replay prints candidate sets and accepted pairs keyed by image number. The exhibit command regenerates the interactive JSON. Live mode checks the six XML files, extracted receipt and Bodleian manifest. Image mode adds 27 Bodleian regions and two Folger display JPEGs using curl in memory. The Folger 68 image at reader position 751 returned two different JPEG responses (2,132,472 and 1,997,062 bytes) at the same URL. Both measured 2,078 × 3,525 pixels and showed 141 and “Mcab.” on inspection. We cannot explain the byte difference. The ledger preserves both hashes. The replay reports which response matched and rejects unknown bytes. Other images require the single recorded digest. A hash match does not validate a human reading. No source photographs or full texts are in the candidate.
