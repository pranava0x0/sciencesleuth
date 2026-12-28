# How much of Galileo’s calendar survives in the dots?

Science Sleuth · 27 December 2026 · [Interactive reconstruction](../../docs/jupiter-strips.html)

Two simulated fragments of Galileo’s 1610 observations recovered their published starting dates when night spacing survived. The most revealing failure involved an uncertainty Galileo recorded himself. Including a possible fourth point east of Jupiter on February 8 makes the February sequence tie with a different date, read backwards with east and west swapped.

## What was known

We used the dated narrative in Galileo’s *Sidereus Nuncius*, translated by Edward Stafford Carlos as [The Sidereal Messenger](https://www.gutenberg.org/files/46036/46036-h/46036-h.htm#Page_45). The evidence is a published account accessed through an English translation. We did not examine an autograph, authenticate a fragment or rediscover the satellites. [Prior quantitative work](https://doi.org/10.1140/epjh/s13129-026-00130-4) compares drawings and angles with modern predictions. Here we discard sizes, distances, satellite identities and actual observation times and ask how much of the calendar survives.

We knew the dates and had seen some early configurations. The [first plan](jupiter-strips-plan.md) preceded extraction of the count series and prediction. We froze the [hand-coded ledger](jupiter-strips-counts.json) before generating model counts. After checking availability of a JPL Io series, we added the [weekly comparison and second model plan](jupiter-alias-plan.md) before scoring. The [missing-gap follow-up](jupiter-gaps-plan.md) came after the first results and before searching gap placements. All freezes are local, with no independent timestamp. The one-point changes are exploratory.

## Which readings count?

For January 7–23 (the opening 17 days, text alongside figures 1–21) and February 1–17 (the start of a new month, figures 31–51), take the first reported configuration per night. The two digits in the ledger give east then west. We used 14 and 15 of 17 evenings. January 9 and 14 and February 5 and 14 were cloudy. For January 20 the account describes three points but explicitly questions whether two or three were west. We left that night blank. Trying one east with two or three west afterward left January uniquely correct at errors 8 and 7 respectively.

For January 19 and February 8, count the explicitly described points and omit an additional doubtful point to the east. For January 22 use the explicit counts over the opening comparison to the prior night. Later appearances on a night do not revise the first count. The late observations on February 3 and 16 are particularly poorly represented by a common evening hour. A second transcription of [the same translation](https://en.wikisource.org/wiki/The_Sidereal_Messenger_of_Galileo_Galilei/The_Sidereal_Messenger) helps locate the ambiguous wording but is no independent observation.

## Fixed-spacing search

For each fragment compare every 17-day interval starting December 1, 1609 through March 1, 1610 inclusive in Gregorian dates. Keep each gap in place relative to its neighbors. Test both night orders, each with and without swapping east and west. Each of the 364 choices gets the same number of observations. Sum absolute east and west count errors. A point on the wrong side costs two. All ties stand. The published dates are used for grading only.

| At 18:00 Universal Time | January | February |
|---|---:|---:|
| Right start and order | Jan 7 · 7 errors | Feb 1 · 10 errors |
| Exact nights | 8/14 | 7/15 |
| Best different start, unchanged order and sides | Jan 28 · 15 | Dec 13 · 16 |
| Best with sides swapped only | 18 | 17 |
| Best with nights reversed only | 15 | 17 |
| Best with both changes | Feb 21 · 12 | Jan 27 · 12 |
| Unique wins after single-night omissions | 14/14 | 15/15 |
| One-radius cutoff without merging, right start | 12 | 15 |

Under the one-radius cutoff without blending, the correct February start falls to second place.

Both primary predictions passed at the fixed hour. At 17:00 the correct scores were 5 and 10 against nearest wrong scores of 11 and 11. The February result lost unique first place when individually omitting February 2, 7, 8 or 10. At 19:00 scores were 6 and 10 against 11 and 12 and all omissions passed. We did not optimize the hour.

**Ignoring sides** and searching only the 91 forward dates tied January 6, 7 and 29 at 7. February 1 ranked joint sixth at 8 with four dates sharing that score. January 9 and 25 won at 6.

**A seven-day shift** nearly repeats the phases of the three inner moons, given their [orbital periods](https://ssd.jpl.nasa.gov/sats/elem/). We predicted four strict local minima, not a particular winning false date. For 6, 7 and 8 days earlier the errors were 36, 28, 36 in January and 33, 28, 32 in February. For the same shifts later they were 31, 25, 36 and 34, 30, 35. All four minima occurred, yet no seven-day shift approached the best false reconstruction across orientations.

## Two failure tests

**Lost spacing.** Preserve only the 17-day span and order of surviving readings. Allow gaps at either end. Each date and orientation now has 680 possible January masks or 136 February masks. Independent dynamic programming checked the exhaustive minima and multiplicities.

- January had 247,520 placements. Two beat the original and eight equaled its score, including the original. Both winners started January 7 in forward order with 6 errors. Their gaps were January 12, 14 and either 19 or 20. Both assigned an observation to cloudy January 9.
- February had 49,504 placements. Two tied for first at 10, both starting February 1 in forward order. The gaps were February 5 and either 12 or 14. The latter pair is correct.

The first observed night remained uniquely dated in each strip, yet neither gap pattern was uniquely recovered. This is a particularly optimistic problem because even the damaged records retain their span and approximate season.

**A single point.** After scoring, add or remove one point on one side of one observed night, keeping both counts nonnegative and the total between one and four. All 44 January edits preserved a unique win. Seven of 50 February edits produced a tie for first. All other edits retained the right answer alone. These alternatives have no assigned probabilities.

One of the seven is the [doubtful point on February 8](https://www.gutenberg.org/files/46036/46036-h/46036-h.htm#Page_59). The baseline east count of three agrees with the modeled three. The reversed and mirrored January 27 alternative predicts four east for that entry. Accepting the doubtful point moves 10 versus 12 to 11 versus 11. This sensitivity cannot establish whether a fourth point was visible.

## Calculation and source rights

[Python Astronomy Engine 2.1.19](https://pypi.org/project/astronomy-engine/2.1.19/) supplies the primary model. At 17, 18 and 19 UT on 107 dates we used Jupiter's light-time-corrected geocentric direction without aberration. At emission time we projected each jovicentric vector on the east tangent in J2000 equatorial coordinates. We expressed the result in units of [71,492 km](https://ssd.jpl.nasa.gov/planets/phys_par.html), rounded to six decimals. On each side discard absolute offsets below two radii, then count runs separated by at least one radius. This approximates glare and blending. It ignores vertical separation, eclipses, atmospheric conditions and instrument differences.

For a second implementation we requested [NASA/JPL Horizons](https://ssd.jpl.nasa.gov/horizons/manual.html) geocentric astrometric directions for Jupiter and all four moons at 18 UT. We projected each unit direction onto Jupiter’s east tangent and scaled by Jupiter’s distance. The [derived grids and receipts](jupiter-strips-model.json) give all five URLs, model names, full response hashes and exact numeric-block hashes. The responses totaled 78,228 bytes. All 428 east projections agreed within 0.044 radius and the two counts agreed on all 107 dates. These calculations can share astronomical inputs. They cannot independently confirm the historical report or calibrate the visibility rule.

[Project Gutenberg lists the Carlos edition as public domain in the US](https://www.gutenberg.org/ebooks/46036). Only factual counts, locators and our annotations are retained. The [Astronomy Engine license](https://github.com/cosinekitty/astronomy/blob/master/LICENSE) is MIT. No package code, book pages, original drawings, modern paper figures or raw Horizons responses are distributed. The display is our schematic.

## Replay

From the project root use Python 3.9 or newer. The [script](../../scripts/jupiter_strips.py) pins local inputs and reconstructs ranks, omissions, controls and alternate alignments from the derived positions. The [tests](../../scripts/test_jupiter_strips.py) include an independent alignment algorithm.

```sh
python3 -B scripts/jupiter_strips.py
python3 -B scripts/test_jupiter_strips.py
python3 -B scripts/jupiter_strips.py --live --contact YOUR_EMAIL
python3 -B scripts/jupiter_strips.py --engine
```

The first two commands run offline. The third requires your own contact email for the application-specific User-Agent, per JPL fair-use policy, and checks all five Horizons data blocks, versions and recalculated projections. Request timestamps can vary in the headers. The fourth requires the specified Astronomy Engine version, whose wheel hash is recorded in the model receipt. The optional `--book PATH` checks the hash of a locally held HTML file. Review counts by hand against the cited figures and surrounding text. A matching file hash cannot validate a reading. Follow [Project Gutenberg’s access policy](https://www.gutenberg.org/policy/robot_access.html) for the book. The replay makes no automated book requests.
