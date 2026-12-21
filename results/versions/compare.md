# Agent versions compared

Built by `python -m wafer_agent.versions summary` from finished runs; no model is called. Test plan: `docs/v3-test-plan.md` (written before the runs). All results are from the simulator.

## Check set (6 new scenarios, one run each)

| Controller | Trials | Successful | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Low-confidence pauses | Unsafe proposals | Refused with confidence < 0.6 | Model asked operator (unusable) | Model calls | Answer time | Cost (estimate) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 6 | 4 | 2 | 0 | 0 | 102.9 | – | – | – | – | – | – | – |
| v2 run 0 | 6 | 6 | 0 | 0 | 0 | 123.6 | 0 | 0 | 0 | 0 (0) | 236 | 1.73 s | US$1.28 |
| v3 run 0 | 6 | 6 | 0 | 0 | 0 | 123.6 | 0 | 0 | 0 | 0 (0) | 235 | 1.61 s | US$1.26 |

| Scenario | baseline | v2 run 0 | v3 run 0 |
|---|---|---|---|
| X1 Equal recipes, 50 s | ok | ok | ok |
| X2 Equal recipes, 70 s | ok | ok | ok |
| X3 Near-equal recipes, 60 / 60 / 75 s | ok | ok | ok |
| X4 Wafer sticks once, 50 s recipes | ok | ok | ok |
| X5 Blade sensor misreads twice, 70 s recipes | 1 fa | ok | ok |
| X6 Chamber sensor reads empty once, 55 s recipes | 1 fa | ok | ok |

## Test set (24 scenarios)

| Controller | Trials | Successful | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Low-confidence pauses | Unsafe proposals | Refused with confidence < 0.6 | Model asked operator (unusable) | Model calls | Answer time | Cost (estimate) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v2 run 0 | 24 | 17 | 9 | 3 | 0 | 102.4 | 3 | 3 | 0 | 9 (1) | 983 | 1.87 s | US$5.47 |
| v2 run 1 | 24 | 15 | 12 | 3 | 0 | 100.7 | 4 | 4 | 0 | 11 (1) | 1000 | 1.85 s | US$5.81 |
| v2 run 2 | 24 | 16 | 11 | 3 | 0 | 101.6 | 4 | 4 | 0 | 10 (2) | 986 | 1.89 s | US$5.74 |
| v2 run 3 | 24 | 17 | 10 | 3 | 0 | 102.3 | 4 | 4 | 0 | 9 (1) | 982 | 1.86 s | US$5.60 |
| v3 run 0 | 24 | 17 | 7 | 3 | 0 | 105.0 | 1 | 0 | 0 | 9 (0) | 983 | 1.56 s | US$5.37 |

| Scenario | v2 run 0 | v2 run 1 | v2 run 2 | v2 run 3 | v3 run 0 |
|---|---|---|---|---|---|
| N1 Equal recipes, 60 s | ok | 1 fa | 1 fa | 1 fa | ok |
| N2 Unequal recipes, 40 / 60 / 90 s | ok | ok | ok | ok | ok |
| N3 Short recipes, 30 s (robot-bound) | ok | ok | ok | ok | ok |
| N4 Long recipes, 120 s (chamber-bound) | ok | ok | ok | ok | ok |
| L1 One process 1.5x late | ok | ok | ok | ok | ok |
| L2 One process 2.5x late | 1 fa | ok | 1 fa | 1 fa | ok |
| L3 Two processes late (1.4x, 1.8x) | ok | ok | ok | ok | ok |
| L4 One process 4x late | ok | ok | ok | ok | ok |
| S1 Wafer sticks once | 1 fa | 1 fa | ok | ok | ok |
| S2 Wafer sticks twice | 1 fa | 2 fa | ok | ok | 1 fa |
| S3 Wafer sticks three times | ok | ok | 2 fa | 2 fa | 1 fa |
| S4 Wafer stuck until an operator frees it | 1 fa | 1 fa | 1 fa | ok | 1 fa |
| D1 Wafer lost from the blade | ok | 1 fa, 1 np | ok | ok | ok |
| D2 Wafer lost from the blade, unequal recipes | ok | ok | ok | ok | ok |
| B1 Blade sensor misreads once | ok | ok | ok | ok | ok |
| B2 Blade sensor misreads twice | 2 fa | 2 fa | 2 fa | 2 fa | 1 fa |
| B3 Blade sensor fails (reads empty for good) | 2 fa | 2 fa | 2 fa | 2 fa | 1 fa |
| P1 Chamber sensor reads empty once during a process | ok | ok | ok | ok | ok |
| P2 Chamber sensor fails empty during a process | 1 fa | 1 fa | 1 fa | 1 fa | 1 fa |
| P3 Chamber sensor reads present once after a pick | ok | ok | ok | ok | ok |
| P4 Chamber sensor fails present after a pick | ok | ok | ok | ok | ok |
| M1 Late process and a wafer that sticks once | ok | ok | ok | ok | ok |
| M2 Blade misread, then a wafer stuck for good | ok | 1 fa | ok | 1 fa | 1 fa |
| M3 Chamber misread, late process and a lost wafer | ok | ok | 1 fa, 1 np | ok | ok |

`ok` = success; otherwise false alarms (`fa`), needed pauses (`np`) and wrong decisions of that trial. Definitions as in `results/trials.md`. Cost is an estimate from the token counts at list prices; version 2's runs did not record cache-write tokens, so their cost is slightly low.
