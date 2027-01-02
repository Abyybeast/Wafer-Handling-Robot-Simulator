# Agent version 7: notes in four languages, requests it was not built for, harder faults

Built by `python -m wafer_agent.v4 summary` from finished runs; no model is called. Plan, committed before the runs, and result: `docs/v7-test-plan.md`. All results are from the simulator.

## Fourth note set, T1 to T40: ten notes each in English, Mandarin, Malay and Tamil

| Controller | Passed | English | Mandarin Chinese | Malay | Tamil | Wafers per hour |
|---|---|---|---|---|---|---|
| Planner alone, cannot read | 9 of 40 | 2 of 10 | 2 of 10 | 3 of 10 | 2 of 10 | 119.3 |
| Planner + keyword reader | 15 of 40 | 8 of 10 | 2 of 10 | 3 of 10 | 2 of 10 | 115.4 |
| Planner + keyword reader on an English translation | 28 of 40 | 8 of 10 | 5 of 10 | 9 of 10 | 6 of 10 | 104.5 |
| **Agent v7** | **40 of 40** | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 111.1 |

The row of version 7 is its first run. Its three runs passed 40, 40, 40 of 40. Of the 147 readings in the three runs, 0 went to step-by-step mode; the lowest confidence was 0.85.

Version 7 against the keyword reader on translated notes, first run: 12 scenarios are passed by version 7 only, 0 by the keyword reader only (exact two-sided sign test, p = 0.00049). Against the keyword reader on the notes as written: 25 against 0, p = 0.0000001.

Where the keyword reader on the translation fails: T7 (Malay, later), T8 (Tamil, later), T9 (English, hold), T10 (Mandarin Chinese, hold), T12 (Tamil, hold), T14 (Mandarin Chinese, first), T16 (Tamil, route), T18 (Mandarin Chinese, route), T22 (Mandarin Chinese, keep_trying), T26 (Mandarin Chinese, two), T28 (Tamil, fix), T29 (English, fix).

The wafers per hour of the controllers without a model include runs that broke a note.

## New requests, E1 to E12: kinds invented by a separate session

| Controller | Passed | Wafers per hour |
|---|---|---|
| Planner alone, cannot read | 1 of 12 | 126.0 |
| Planner + keyword reader | 2 of 12 | 123.3 |
| Planner + keyword reader on an English translation | 2 of 12 | 123.3 |
| Agent v7, first run | 12 of 12 | 99.0 |
| **Agent v7, right in all 3 runs** | **11 of 12** | 97.0 |

| Request | Version 7, first run | Wafers per hour | Robot waits for the model, s | Model answers | Cost, US$ | Planner alone | its wafers per hour |
|---|---|---|---|---|---|---|---|
| E1 Send-ahead wafer runs alone first | kept | 100.9 | 64 | 38 | 0.29 | broken | 124.2 |
| E2 Three wafers back before a deadline | kept | 118.2 | 69 | 36 | 0.29 | broken | 127.4 |
| E3 Finished wafers return in number order | kept | 102.8 | 116 | 30 | 0.37 | broken | 125.3 |
| E4 Cool-down in the chamber, later made longer | kept | 77.6 | 148 | 45 | 0.51 | broken | 124.2 |
| E5 Robot stands still in a moved time window | kept | 107.5 | 77 | 34 | 0.32 | broken | 127.7 |
| E6 Fixed split of wafers over the chambers | kept | 83.5 | 106 | 33 | 0.37 | broken | 127.4 |
| E7 No chamber sees both products | kept | 98.2 | 99 | 38 | 0.37 | broken | 130.6 |
| E8 Minimum time between process starts | kept | 85.0 | 124 | 33 | 0.37 | broken | 124.2 |
| E9 Hands off PM2 while PM1 strikes | kept | 113.3 | 70 | 30 | 0.27 | broken | 124.2 |
| E10 Matched pair back to back in one chamber | kept | 116.3 | 74 | 30 | 0.27 | broken | 127.6 |
| E11 Blade cools before touching a new wafer | kept | 83.5 | 62 | 35 | 0.26 | broken | 124.2 |
| E12 Finished wafers must come out quickly | kept | 101.6 | 131 | 34 | 0.40 | kept | 125.2 |

None of the twelve fits an order of the planner, so the model decides these lots move by move. That costs 95 s of standing robot per lot and US$0.34 per lot on average. These are numbers of the first run.

### The same twelve requests, three runs

Plan, committed before runs 2 and 3: `docs/v7-repeat-plan.md`.

| Run | Day | Kept | Wafers per hour | Robot waits for the model, s per lot | Model answers | Cost, US$ |
|---|---|---|---|---|---|---|
| 1 | 2026-12-24 | 12 of 12 | 99.0 | 95 | 416 | 4.08 |
| 2 | 2027-01-02 | 11 of 12 | 93.6 | 101 | 431 | 4.35 |
| 3 | 2027-01-02 | 12 of 12 | 98.3 | 92 | 422 | 4.10 |

Kept in all three runs: 11 of 12. Not kept: E8 (run 2). Over the 36 lots: 35 kept, 96 s of waiting per lot (58 s to 174 s), US$0.35 per lot. 1 of 36 lots failed, which allows a true failure rate of up to 13 % on these requests (95 % confidence).

In E8, run 2, the request itself was kept. At 377 s the model chose to wait, which was right, but it was only 50 % sure, and below 60 % rule G6 asks a person. That is a needless call, so the lot counts as failed.

The checks allow 2 to 3 s around a limit; they were written before the first run. One kept lot needed that: in E5, run 3, the robot began to put a finished wafer back at 222 s, 2 s into the quiet time. Without the 3 s, 10 of the 12 requests would be kept in all three runs.

## Instructions from published documents, J1 to J8

Two of the eight searches gave no instruction that meets the rule, so there are six. Sources, quotes and every document that was opened: `wafer_agent/requests_docs.json`.

| Controller | Kept | Wafers per hour |
|---|---|---|
| Planner alone, cannot read | 0 of 6 | 124.2 |
| Planner + keyword reader | 0 of 6 | 124.2 |
| **Agent v7** | **5 of 6** | 94.2 |

| Instruction | From | Version 7 | How | Wafers per hour | Robot waits for the model, s | Model answers | Cost, US$ |
|---|---|---|---|---|---|---|---|
| J1 Dummy runs before samples | RIE-Cl2-Samco-200iP User Standard Operating Procedure, MIT.nano, revision of 20 March 2023 | kept | move by move | 112.4 | 84 | 37 | 0.32 |
| J2 No adhesives and no photoresist in one chamber | Standard Operating Procedure of the Oxford Plasma Lab 100 PECVD, University of Pennsylvania, updated 26 March 2018 | kept | move by move | 109.6 | 82 | 38 | 0.32 |
| J3 Load locks pump down first | Standard Operating Procedure: Sputter (AJA Orion 8), CUNY Advanced Science Research Center, rev. 1.0, 19 December 2017 | kept | move by move | 108.4 | 56 | 38 | 0.27 |
| J4 Chamber is vented before the wafer comes out | ALD-150LE Standard Operating Procedure, University of Minnesota Nano Center, revision 0, 14 January 2021 | kept | move by move | 62.9 | 146 | 53 | 0.51 |
| J6 In the sequence they were received | US patent 6,074,443, Applied Materials: Method and apparatus for scheduling wafer processing within a multiple chamber semiconductor wafer processing tool having a multiple blade robot | kept | an order for the planner | 122.8 | 4 | 1 | 0.01 |
| J8 Push and wait | US patent 5,928,389, Applied Materials: Method and apparatus for priority based scheduling of wafer processing within a multiple chamber semiconductor wafer processing tool | FAILED | an order for the planner | 49.0 | 2 | 1 | 0.01 |

4 of the 6 went to step-by-step mode, 2 became orders for the planner. All six ask for something the planner does not do by itself, so its row is no real comparison; the keyword reader's is. 1 of 6 failed, which allows a true failure rate of up to 58 % (95 % confidence): six lots are few.

J8 failed: wafer 6 left LL-B at 70 s, before wafer 0 was back; wafer 7 left LL-B at 217 s, before wafer 1 was back; wafer 8 left LL-B at 364 s, before wafer 2 was back. The model wrote: "One wafer at a time: only one chamber processes at once; each wafer returns to its load lock before the next is picked." So it understood the instruction. But it gave the planner the nearest order on its list, one chamber at a time, and with that order the next wafer leaves its load lock while the last one is still on its way back.

One kept lot needed the 3 s that the checks allow: in J4 the first wafer was taken out 59 s after its process ended, and the instruction says about 60 s. Without the 3 s, 4 of the 6 would be kept.

## Known note sets

| Note set | Planner alone | Planner + keyword reader | Version 6 | Version 7 |
|---|---|---|---|---|
| Third set, K1 to K40 | 6 of 40 | 33 of 40 | 40 of 40 | **40 of 40** |
| First set, W1 to W16 | 7 of 16 | 14 of 16 | 16 of 16 | **16 of 16** |
| Second set, Q1 to Q24 | 5 of 24 | 19 of 24 | 24 of 24 | **24 of 24** |
| Badly typed, H1 to H24 | 5 of 24 | 18 of 24 | 24 of 24 | **24 of 24** |

Version 7 passed 104 of the 104 known note scenarios; version 6 passed 104. The second set and its badly typed copy were run last, after the first limit of US$8 was raised to US$9.60. The live runs of version 7 in 2026 cost about US$8.61.

Rule of the test plan for the demo version: at least as many of the 104 known note scenarios as version 6, at least 99 of G1 to G100, and more of C1 to C100. Version 7: 104 of 104, 100 of 100, and 98 of 100 in the counted run and 100 with the sensors as they are now (version 6: 75). Version 7 is the demo version.

Third set, robot waiting for the model per lot: version 6 9.4 s, version 7 4.5 s. On the six notes about a limit on running chambers or a load lock on hold: 44.1 s and 3.1 s. On the other 34: 3.3 s and 4.7 s. Step-by-step mode in version 6: K31, K32, K33, K34, K35, K36; in version 7: K40. Model answers: 192 and 84. Wafers per hour: 107.7 and 108.1.

## Harder faults, C1 to C100 (new)

| Controller | Successful | Calls to a person | of these needless | Wafers per hour |
|---|---|---|---|---|
| Smart rule (version 5 without a note) | 74 of 100 | 36 | 9 | 95.4 |
| Planner and beams of version 6 | 75 of 100 | 33 | 7 | 105.3 |
| **Planner and port sensors of version 7** | **100 of 100** | 26 | 0 | 107.4 |

## Known faults, G1 to G100

| Controller | Successful | Calls to a person | of these needless | Wafers per hour |
|---|---|---|---|---|
| Smart rule (version 5 without a note) | 84 of 100 | 37 | 17 | 95.0 |
| Planner and beams of version 6 | 99 of 100 | 22 | 1 | 107.1 |
| **Planner and port sensors of version 7** | **100 of 100** | 21 | 0 | 106.7 |

Of C1 to C100, 17 have a wafer that breaks in a chamber. Passed there: smart rule 0, version 6 0, version 7 17. Of the other 83: 74, 75 and 83. Version 7 never put a wafer onto a piece.

These are the runs with the sensors as they are now: two beams outside the blade and a height sensor on the centre line of every port. The counted run of 2026-12-24 had the beams at a place that cannot be built. It passed 98 of 100 and 15 of the 17, and put a wafer onto a piece in C9, C39. C1 to C100 were known when the sensors were changed, so the row of version 7 is not a blind result (`results/v4/beam_layout.md`).

Older fault sets, known when the planner was written:

| Set | Smart rule | Version 6 | Version 7 |
|---|---|---|---|
| Test set, 24 scenarios | 23 of 24, 106.3 wafers/h | 24 of 24, 110.7 wafers/h | 24 of 24, 110.7 wafers/h |
| Random faults, 40 scenarios | 39 of 40, 96.5 wafers/h | 40 of 40, 104.8 wafers/h | 40 of 40, 104.6 wafers/h |

## Bad controllers

3000 runs with a random, a hostile and a stopping controller on A1 to A1000: 0 with a collision, 24155 refused moves (`results/stress/hard.md`). A broken wafer came out of a chamber in 495 of them. The port sensors measured the break in 486: 0 put away as good, 0 with a wafer put onto the piece. Not measured in 9 (chip too small, or no working beams at that port): 5 put away as good, 5 with a wafer put onto the piece.

The run of 2026-12-24 with the first beam place (`results/stress/hard_first.md`): 0 with a collision, 24173 refused moves, break measured in 483 and not measured in 12.

## Cost

All live runs of version 7 in 2026: about US$8.61 (estimate from token counts and list prices), US$1.23 of it for practice. That is 936 answers; the 791 counted ones took 2.5 s each on average.

The 30 lots of 2027-01-02 (E1 to E12 twice, J once) cost about US$9.89 more, with 1050 answers. All live runs of version 7 together: about US$18.50.
