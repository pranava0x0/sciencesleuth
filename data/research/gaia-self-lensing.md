# Do dark companions found by Gaia magnify their stars?

**We found no flashes in 180 stars, and the search was too weak to say much.** We could rule out a flash of the expected size for only one star, and its orbit is probably tilted too far to make one. Other people searched the same kinds of stars before us and also found none.

## Question

When a white dwarf, neutron star or black hole passes in front of its companion star, its gravity can briefly brighten the star. This is called self-lensing. The Gaia DR4 catalog lists many stars with a dark companion whose orbit we see nearly edge-on. Do any of them brighten when the companion passes in front?

## What we searched

We took 180 stars in three groups:

- 12 from Gaia's table of black-hole candidates
- 105 faint stars (magnitude 13 to 15) with a dark companion
- 63 brighter stars, with either a heavy companion (26) or an orbit from Gaia's supplementary table (37)

We used brightness records from NASA's TESS satellite (154 stars) and the Zwicky Transient Facility, ZTF (83 stars). In all, 159 stars had usable data from at least one. For each star we predicted when the companion passes in front and looked for a brightening then.

## Result

- **No detections.** To count, a star had to brighten at two or more passes, score at least 8.06 and pass checks on the shape of the brightening. None did. The two known self-lensing stars, SLB5 and SLB6, scored 16.7 and 16.9 with the same method.
- **Fifteen stars scored above 8.06 but failed the shape checks.** Most keep rising or drop sharply afterward, as eclipses and ordinary variable stars do, or brighten when stray light floods the camera. Almost all are far brighter than lensing would make them. The exception is Gaia-BHOI-046, where the sky background rose about fivefold at the same moment.
- **Three weak brightenings, none of them convincing.** The same rule gave four when we looked half an orbit away from the expected time, where no flash is expected. The three are also hundreds of times brighter than lensing would make them.
- **One expected flash ruled out.** For Gaia DR4 6475655404885617920, TESS rules out the flash expected if the companion crosses the middle of the star. We expected about 2,320 parts per million and could have seen about 1,580. Gaia's orbit is tilted 2.6 degrees from edge-on, which would miss the star, so no flash was likely anyway.

## Why this says little

- **Most expected flashes are too faint.** The typical expected flash is about 90 parts per million. The typical limit we could set is about 4,100.
- **Most stars have gaps.** Only 75 of the 180 have TESS data for every possible time of the flash. A star with a gap is not counted as ruled out.
- **We did not measure how often the method raises a false alarm.** We set the threshold just above the highest score in two comparison sets, so none of those scores could pass. The comparison sets are the same stars half an orbit away, and 27 stars with tilted orbits. Those 27 were not matched to the targets in brightness or type.
- **The shape checks are strict.** They reject most stars, whether or not a flash is there: 25 of the 180 pass. Both known self-lensing stars pass, but we did not test the checks by adding artificial flashes.
- **ZTF adds almost nothing.** Its comparison scores reach 15.6, so only a very strong signal could stand out.
- **The one exclusion depends on assumptions.** We used the listed masses and star size without their errors. The timing error is also an estimate, because we did not have the full error table for Gaia's orbits. The same estimate decides which 75 stars have full coverage.

ZTF times are corrected to the Sun, not to the center of mass of the solar system. The error is at most about 75 seconds, under 1% of the shortest expected flash among stars with ZTF data. ZTF points flagged as bad were already removed by the service we used.

## Who did this first

- [Kawahara and others](https://arxiv.org/abs/2612.16695) searched 14,344 binaries and found SLB5 and SLB6. By their stated rules, 20 of our 180 stars were probably in their search.
- [Rowan](https://arxiv.org/abs/2612.19298) found SLB5 among 997 binaries with at least ten useful TESS sectors. In our data, 177 of our stars had fewer than ten sectors with a usable pass at the best-fitting time. That is not exactly Rowan's measure.
- [Wolk](https://skydex.org/gaia-dr4-tess-self-lensing-bh-null) searched 578 stars outside the Kawahara rules and found none. That is the gap we set out to fill.
- At least five more searches on SkyDex also found none. One of our stars, TIC 52869343, was [posted there as a candidate](https://skydex.org/tess-gaia-dr4-double-self-lensing-candidates) and [later called an eclipse](https://skydex.org/gaia-dr4-tess-edge-on-self-lensing-null-and-hidden-eclipses). Here it scores 3.3 and fails the shape check.

The searches we made, and those we did not, are in `docs/data/gaia-self-lensing-prior-work.json`.

## What changed on 1 January 2027

An earlier, unpublished version had errors. Fixing them did not change the result of no detections.

| | Before | After |
|---|---|---|
| Expected flash length, typical | 22.3 hours | 11.2 hours |
| Expected flashes ruled out | 3 | 1 |
| Weak brightenings listed | 32 | 3 |
| TESS threshold | 8.06 | 8.06 |
| ZTF threshold | 14.41 | 16.1 |

The flash length had been doubled. Gaps in the data, and the uneven spacing of the measurements, had been ignored when ruling out flashes. Weak brightenings are now listed only if they pass the shape checks, and ZTF scores no longer count toward the list.

## Run it again

```sh
python3 -B scripts/gaia_self_lensing.py
python3 -B scripts/test_gaia_self_lensing.py
```

This uses only the Python standard library and takes about a minute. Inputs are in `data/evidence/gaia-self-lensing/` and results in `docs/data/gaia-self-lensing.json`. To rebuild the inputs from the archives, run `scripts/gaia_self_lensing_fetch.py`, which needs NumPy and Astropy.
