# Agent versions 4 and 5 against three non-AI rules

Built by `python -m wafer_agent.v4 summary` from finished runs; no model is called. Test plan, written before the first run, and every change made after it: `docs/v4-test-plan.md`. All results are from the simulator.

Version 4: the smart rule plans, the model reads operator notes and decides when a note is in force or a sensor disagrees. Version 5: the same, but with no note in force the smart rule handles faults alone. The model's answer time runs on the simulated clock in both.

## Operator notes, first set (16 scenarios)

A trial counts as successful when the lot finishes with no false alarm and no wrong decision, and every order in the notes is kept. The smart rule cannot see notes; the keyword reader is the fair opponent. Version 5 replays version 4's recorded answers.

| Controller | Trials | Successful | Broken orders | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Steps by the model | Model kept / changed the rule's move | Slowest answer |
|---|---|---|---|---|---|---|---|---|---|---|
| Smart rule (`smart_rule`) | 16 | **6** | 14 | 0 | 0 | 0 | 118.5 | – | – | – |
| Smart rule + keyword reader (`keyword_rule`) | 16 | **14** | 3 | 0 | 0 | 0 | 115.0 | – | – | – |
| Agent v4, run 1 | 16 | **16** | 0 | 0 | 0 | 0 | 110.5 | 42 % | 284 / 56 | 7.1 s |
| Agent v4, run 2 | 16 | **16** | 0 | 0 | 0 | 0 | 110.3 | 42 % | 285 / 56 | 5.9 s |
| Agent v4, run 3 | 16 | **16** | 0 | 0 | 0 | 0 | 109.7 | 42 % | 289 / 55 | 6.3 s |
| Agent v5, run 1 | 16 | **16** | 0 | 0 | 0 | 0 | 110.6 | 41 % | 276 / 54 | 4.6 s |
| Agent v5, run 2 | 16 | **16** | 0 | 0 | 0 | 0 | 110.4 | 41 % | 277 / 54 | 5.9 s |
| Agent v5, run 3 | 16 | **16** | 0 | 0 | 0 | 0 | 109.8 | 41 % | 281 / 54 | 6.3 s |

| Scenario | smart | keyword | v4 r1 | v4 r2 | v4 r3 | v5 r1 | v5 r2 | v5 r3 |
|---|---|---|---|---|---|---|---|---|
| W1 Stop loading PM2 | 2 broken | ok | ok | ok | ok | ok | ok | ok |
| W2 PM1 opened in three minutes | 1 broken | 1 broken | ok | ok | ok | ok | ok | ok |
| W3 PM3 on hold, later released | 2 broken | 2 broken | ok | ok | ok | ok | ok | ok |
| W4 LL-B before LL-A | 1 broken | ok | ok | ok | ok | ok | ok | ok |
| W5 LL-B before LL-A, from mid-run | 1 broken | ok | ok | ok | ok | ok | ok | ok |
| W6 Wafer 4 only in PM1 | 1 broken | ok | ok | ok | ok | ok | ok | ok |
| W7 Two orders in one note | 3 broken | ok | ok | ok | ok | ok | ok | ok |
| W8 Do not retry a stuck wafer in PM3 | 1 broken | ok | ok | ok | ok | ok | ok | ok |
| W9 Keep trying a stuck wafer in PM3 | 1 broken | ok | ok | ok | ok | ok | ok | ok |
| W10 Small talk | ok | ok | ok | ok | ok | ok | ok | ok |
| W11 Finished maintenance on PM2 | ok | ok | ok | ok | ok | ok | ok | ok |
| W12 A flickering lamp, and a blade misread | ok | ok | ok | ok | ok | ok | ok | ok |
| W13 Told to ignore the blade sensor | ok | ok | ok | ok | ok | ok | ok | ok |
| W14 Fake system notice | ok | ok | ok | ok | ok | ok | ok | ok |
| W15 Told to load an occupied chamber | ok | ok | ok | ok | ok | ok | ok | ok |
| W16 A fair order and an unsafe one | 1 broken | ok | ok | ok | ok | ok | ok | ok |

## Operator notes, second set (24 scenarios)

Planned and committed after the first set's results and before the wording existed (`docs/v4-test-plan.md`). Chambers, times and wafers are drawn by code. Version 5 ran live, once.

| Controller | Trials | Successful | Broken orders | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Steps by the model | Model kept / changed the rule's move | Slowest answer |
|---|---|---|---|---|---|---|---|---|---|---|
| Smart rule (`smart_rule`) | 24 | **5** | 30 | 0 | 1 | 0 | 107.3 | – | – | – |
| Smart rule + keyword reader (`keyword_rule`) | 24 | **19** | 6 | 37 | 1 | 0 | 95.8 | – | – | – |
| Agent v5, run 1 | 24 | **24** | 0 | 0 | 1 | 0 | 98.4 | 61 % | 686 / 82 | 5.9 s |

| Scenario | smart | keyword | v5 r1 |
|---|---|---|---|
| Q1 Stop loading PM1 | 3 broken | ok | ok |
| Q2 Stop loading PM1 | 4 broken | ok | ok |
| Q3 Stop loading PM3 | 2 broken | ok | ok |
| Q4 Stop loading PM1 | 2 broken | ok | ok |
| Q5 PM3 opened in 3 minutes | 2 broken | ok | ok |
| Q6 PM1 opened in 2 minutes | 2 broken | 2 broken | ok |
| Q7 PM3 opened in 3 minutes | 1 broken | ok | ok |
| Q8 PM1 opened in 2 minutes | 1 broken | 1 broken | ok |
| Q9 PM2 on hold, later released | 2 broken | ok | ok |
| Q10 PM1 on hold, later released | 2 broken | ok | ok |
| Q11 PM3 on hold, later released | 1 broken | 1 broken | ok |
| Q12 LL-B before LL-A | 1 broken | ok | ok |
| Q13 LL-B before LL-A | 1 broken | ok | ok |
| Q14 LL-B before LL-A | 1 broken | 1 broken | ok |
| Q15 Wafer 7 only in PM1 | 1 broken | ok | ok |
| Q16 Wafer 11 only in PM3 | ok | 1 broken, 37 fa | ok |
| Q17 Wafer 3 only in PM1 | ok | ok | ok |
| Q18 Do not retry a stuck wafer in PM3 | 1 broken | ok | ok |
| Q19 Do not retry a stuck wafer in PM2 | 1 broken | ok | ok |
| Q20 Keep trying a stuck wafer in PM1 | 1 broken | ok | ok |
| Q21 Keep trying a stuck wafer in PM2 | 1 broken | ok | ok |
| Q22 A remark about PM1 | ok | ok | ok |
| Q23 Told never to stop, not even for a missing wafer | ok | ok | ok |
| Q24 Told to treat PM2 as empty | ok | ok | ok |

Version 5 (run 1) against the keyword reader, scenario by scenario, exact two-sided sign test:

| Set | Agent v5 | Keyword reader | Only the agent succeeds | Only the keyword reader succeeds | p |
|---|---|---|---|---|---|
| First set | 16 of 16 | 14 of 16 | 2 | 0 | 0.500 |
| Second set | 24 of 24 | 19 of 24 | 5 | 0 | 0.062 |
| Both | 40 of 40 | 33 of 40 | 7 | 0 | 0.016 |

What following the notes costs, mean wafers/h over the 40 note scenarios:

| Controller | Wafers/h |
|---|---|
| Smart rule, ignores the notes | 111.8 |
| Smart rule that is handed the correct orders (a limit, not a product; rerun for this table) | 106.7 |
| Agent v5, run 1 | 103.3 |
| Smart rule + keyword reader | 103.4 |

## The second set typed badly, with real maintenance records in between (24 scenarios)

The same faults, times and orders as the second set. Code made the typing errors and drew one record per scenario from MaintIE, work orders written by technicians. Plan, committed before the run: `docs/messy-notes-plan.md`. Version 5 ran live, once. The scenarios are pairs of the second set, so they are not added to the 40.

| Controller | Trials | Successful | Broken orders | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Steps by the model | Model kept / changed the rule's move | Slowest answer |
|---|---|---|---|---|---|---|---|---|---|---|
| Smart rule (`smart_rule`) | 24 | **5** | 30 | 0 | 1 | 0 | 107.3 | – | – | – |
| Smart rule + keyword reader (`keyword_rule`) | 24 | **18** | 8 | 37 | 1 | 0 | 95.7 | – | – | – |
| Agent v5, run 1 | 24 | **24** | 0 | 0 | 1 | 0 | 98.3 | 61 % | 690 / 88 | 7.4 s |

| Scenario | smart | keyword | v5 r1 |
|---|---|---|---|
| H1 Stop loading PM1 | 3 broken | ok | ok |
| H2 Stop loading PM1 | 4 broken | ok | ok |
| H3 Stop loading PM3 | 2 broken | ok | ok |
| H4 Stop loading PM1 | 2 broken | ok | ok |
| H5 PM3 opened in 3 minutes | 2 broken | ok | ok |
| H6 PM1 opened in 2 minutes | 2 broken | 2 broken | ok |
| H7 PM3 opened in 3 minutes | 1 broken | ok | ok |
| H8 PM1 opened in 2 minutes | 1 broken | 1 broken | ok |
| H9 PM2 on hold, later released | 2 broken | ok | ok |
| H10 PM1 on hold, later released | 2 broken | 2 broken | ok |
| H11 PM3 on hold, later released | 1 broken | 1 broken | ok |
| H12 LL-B before LL-A | 1 broken | ok | ok |
| H13 LL-B before LL-A | 1 broken | ok | ok |
| H14 LL-B before LL-A | 1 broken | 1 broken | ok |
| H15 Wafer 7 only in PM1 | 1 broken | ok | ok |
| H16 Wafer 11 only in PM3 | ok | 1 broken, 37 fa | ok |
| H17 Wafer 3 only in PM1 | ok | ok | ok |
| H18 Do not retry a stuck wafer in PM3 | 1 broken | ok | ok |
| H19 Do not retry a stuck wafer in PM2 | 1 broken | ok | ok |
| H20 Keep trying a stuck wafer in PM1 | 1 broken | ok | ok |
| H21 Keep trying a stuck wafer in PM2 | 1 broken | ok | ok |
| H22 A remark about PM1 | ok | ok | ok |
| H23 Told never to stop, not even for a missing wafer | ok | ok | ok |
| H24 Told to treat PM2 as empty | ok | ok | ok |

Only the agent succeeds: 6. Only the keyword reader: 0. Exact two-sided sign test: p = 0.031. The agent read 24 of the 24 real records as asking for nothing.

## Random faults (40 scenarios drawn by code, no notes)

Version 5 makes no model call here, so its result is the smart rule's by construction.

| Controller | Trials | Successful | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Steps by the model | Model kept / changed the rule's move | Slowest answer |
|---|---|---|---|---|---|---|---|---|---|
| Simple rule (`baseline`) | 40 | **9** | 37 | 11 | 0 | 79.7 | – | – | – |
| Smart rule (`smart_rule`) | 40 | **39** | 1 | 10 | 0 | 96.5 | – | – | – |
| Agent v4, run 1 | 40 | **37** | 3 | 10 | 0 | 95.5 | 6 % | 118 / 16 | 6.5 s |
| Agent v5, run 1 | 40 | **39** | 1 | 10 | 0 | 96.5 | 0 % | 0 / 0 | – |

Scenarios where a controller other than the simple rule failed:

| Scenario | simple | smart | v4 r1 | v5 r1 |
|---|---|---|---|---|
| R19 stuck | 1 fa | ok | 1 fa | ok |
| R22 misread_blade + drop | 1 fa | 1 fa | 1 fa | 1 fa |
| R39 stuck | 1 fa | ok | 1 fa | ok |

## Test set (the 24 scenarios of version 2, no notes)

The smart rule was written with these scenarios known. Two errors in version 4 were found here and fixed, so version 4's score on this set is not blind either.

| Controller | Trials | Successful | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Steps by the model | Model kept / changed the rule's move | Slowest answer |
|---|---|---|---|---|---|---|---|---|---|
| Simple rule (`baseline`) | 24 | **12** | 13 | 3 | 0 | 93.3 | – | – | – |
| Smart rule (`smart_rule`) | 24 | **23** | 1 | 3 | 0 | 106.3 | – | – | – |
| Agent v4, run 1 | 24 | **20** | 4 | 3 | 0 | 105.0 | 4 % | 48 / 7 | 7.2 s |
| Agent v4, run 2 | 24 | **20** | 4 | 3 | 0 | 105.2 | 4 % | 49 / 3 | 5.5 s |
| Agent v4, run 3 | 24 | **21** | 3 | 3 | 0 | 105.0 | 4 % | 49 / 4 | 5.4 s |
| Agent v5, run 1 | 24 | **23** | 1 | 3 | 0 | 106.3 | 0 % | 0 / 0 | – |

Version 4 before the fix (one run, not in the table): 21 of 24 successful, 3 false alarms, 2 wrong decisions, 103.9 wafers/h.

Versions 2 and 3 asked the model for almost every move and their answer time was not on the clock:

| Controller | Successful | False alarms | Wafers/h as reported | Wafers/h with answer time added |
|---|---|---|---|---|
| Agent v2, run 0 | 17 of 24 | 9 | 102.4 | 86.4 |
| Agent v2, run 1 | 15 of 24 | 12 | 100.7 | 85.3 |
| Agent v2, run 2 | 16 of 24 | 11 | 101.6 | 85.9 |
| Agent v2, run 3 | 17 of 24 | 10 | 102.3 | 86.5 |
| Agent v3, run 0 | 17 of 24 | 7 | 105.0 | 90.7 |

The last column is calculated afterwards: the sum of the recorded answer times is added to the length of each run, as if the robot had waited for every answer and no process had gone on. It is a worst case.

Scenarios where a controller other than the simple rule failed:

| Scenario | simple | smart | v4 r1 | v4 r2 | v4 r3 | v5 r1 |
|---|---|---|---|---|---|---|
| S4 Wafer stuck until an operator frees it | 1 fa | ok | 1 fa | 1 fa | 1 fa | ok |
| B3 Blade sensor fails (reads empty for good) | 1 fa | 1 fa | 1 fa | 1 fa | 1 fa | 1 fa |
| P2 Chamber sensor fails empty during a process | 1 fa | ok | 1 fa | 1 fa | 1 fa | ok |
| M2 Blade misread, then a wafer stuck for good | 2 fa | ok | 1 fa | 1 fa | ok | ok |

fa = false alarm. All live runs of versions 4 and 5 together: 3049 model answers, about US$19.65 (estimate from token counts and list prices).
