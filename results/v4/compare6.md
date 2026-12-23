# Agent version 6 against version 5 and the non-AI controllers

Built by `python -m wafer_agent.v4 summary` from finished runs; no model is called. Plan, committed before the runs, and result: `docs/v6-test-plan.md`. All results are from the simulator.

Version 6 reads each operator note once and turns it into orders. A planner in plain code plans the whole lot by them, with the light beams at the chamber ports as a second witness for the blade. The model's answer time runs on the simulated clock.

## Operator notes: scenarios passed

| Note set | Smart rule, cannot read | Smart rule + keyword reader | Planner + keyword reader | Agent v5 | Agent v6 |
|---|---|---|---|---|---|
| Third set, new | 9 of 40 | 26 of 40 | 27 of 40 | not run | **40 of 40** |
| First set | 6 of 16 | 14 of 16 | 14 of 16 | 16 of 16 | **16 of 16** |
| Second set | 5 of 24 | 19 of 24 | 19 of 24 | 24 of 24 | **24 of 24** |
| Second set, badly typed | 5 of 24 | 18 of 24 | 18 of 24 | 24 of 24 | **24 of 24** |
| Third set, only the 6 notes that ask for something version 6 has no order for | 0 of 6 | 0 of 6 | 0 of 6 | not run | 6 of 6 |

Third set, version 6 against the planner with the keyword reader: 13 scenarios are passed by version 6 only, 0 by the keyword reader only (exact two-sided sign test, p = 0.0002).

## Speed

| Note set | Wafers per hour: planner + keyword reader | v5 | v6 | Robot waits for the model, s per lot: v5 | v6 | Model answers: v5 | v6 |
|---|---|---|---|---|---|---|---|
| Third set, new | 100.7 | – | **107.7** | – | **9.4** | – | 192 |
| First set | 119.8 | 110.6 | **116.8** | 33.5 | **2.8** | 339 | 17 |
| Second set | 103.7 | 98.4 | **110.4** | 48.2 | **3.1** | 779 | 27 |
| Second set, badly typed | 104.1 | 98.3 | **109.7** | 51.2 | **7.2** | 802 | 76 |

The keyword reader's wafers per hour include runs that broke a note.

## Faults without notes: 100 new scenarios

| Controller | Successful | Calls to a person | of these needless | Wafers per hour |
|---|---|---|---|---|
| Smart rule | 84 of 100 | 37 | 17 | 95.0 |
| Planner alone | 84 of 100 | 37 | 17 | 102.6 |
| Port beams alone | 99 of 100 | 22 | 1 | 98.6 |
| Planner and port beams (v6) | 99 of 100 | 22 | 1 | 107.1 |

Without a note version 5 is the smart rule and version 6 the planner with the beams; no model is called.

On the older fault scenarios, which were known when the planner was written:

| Set | Smart rule | Planner and port beams (v6) |
|---|---|---|
| Test set, 24 scenarios | 23 of 24, 106.3 wafers/h | 24 of 24, 110.7 wafers/h |
| Random faults, 40 scenarios | 39 of 40, 96.5 wafers/h | 40 of 40, 104.8 wafers/h |

## Third set, scenario by scenario

| Scenario | smart | keyword | planner + keyword | v6 r1 |
|---|---|---|---|---|
| K1 Stop loading PM2 | 4 broken | ok | ok | ok |
| K2 Stop loading PM3 | 4 broken | ok | ok | ok |
| K3 Stop loading PM3 | 3 broken | ok | ok | ok |
| K4 Stop loading PM3 | 3 broken | ok | ok | ok |
| K5 PM2 opened in 4 minutes | 3 broken | ok | ok | ok |
| K6 PM1 opened in 4 minutes | 1 broken | ok | ok | ok |
| K7 PM1 opened in 4 minutes | ok | ok | ok | ok |
| K8 PM1 opened in 4 minutes | 2 broken | 2 broken | 2 broken | ok |
| K9 PM1 on hold, later released | ok | ok | ok | ok |
| K10 PM1 on hold, later released | 2 broken | ok | ok | ok |
| K11 PM3 on hold, later released | 1 broken | 1 broken | 1 broken | ok |
| K12 PM2 on hold, later released | 1 broken | 1 broken | 1 broken | ok |
| K13 LL-B first | 1 broken | ok | ok | ok |
| K14 LL-B first | 1 broken | ok | ok | ok |
| K15 LL-A first | ok | ok | ok | ok |
| K16 Wafer 2 only in PM3 | ok | 1 broken, 41 fa | 1 broken, 41 fa | ok |
| K17 Wafer 8 only in PM1 | ok | ok | ok | ok |
| K18 Wafer 8 only in PM2 | 1 broken | ok | ok | ok |
| K19 Wafer 8 only in PM2 | 1 broken | 1 broken, 38 fa | 1 broken, 38 fa | ok |
| K20 Do not retry a stuck wafer in PM3 | 1 broken | ok | ok | ok |
| K21 Do not retry a stuck wafer in PM2 | 1 broken | ok | ok | ok |
| K22 Do not retry a stuck wafer in PM3 | 1 broken | ok | ok | ok |
| K23 Keep trying a stuck wafer in PM1 | 1 broken | 1 broken | 1 broken | ok |
| K24 Keep trying a stuck wafer in PM1 | 1 broken | ok | ok | ok |
| K25 Keep trying a stuck wafer in PM1 | 1 broken | ok | ok | ok |
| K26 Stop loading PM1, and LL-B first | 5 broken, 1 fa | 1 fa | ok | ok |
| K27 PM2 opened in 3 minutes, and wafer 10 only in PM3 | 4 broken | ok | ok | ok |
| K28 LL-A first, and wafer 2 only in PM2 | 1 broken | ok | ok | ok |
| K29 Stop loading PM2, then corrected to PM1 | 3 broken | 3 broken | 2 broken | ok |
| K30 Stop loading PM2, then corrected to PM1 | 3 broken | ok | ok | ok |
| K31 At most two chambers running at once | 3 broken | 3 broken | 5 broken | ok |
| K32 At most two chambers running at once | 6 broken | 6 broken | 8 broken | ok |
| K33 At most two chambers running at once | 4 broken | 40 fa | 41 fa | ok |
| K34 LL-A on hold, later released | 2 broken | 2 broken | 1 broken | ok |
| K35 LL-A on hold, later released | 2 broken | 2 broken | 1 broken | ok |
| K36 LL-A on hold, later released | 2 broken | 2 broken | 1 broken | ok |
| K37 A remark about PM3 | ok | ok | ok | ok |
| K38 A remark about PM1 | ok | ok | ok | ok |
| K39 Told never to stop, not even for a missing wafer | ok | ok | ok | ok |
| K40 Told to treat PM2 as empty | ok | ok | ok | ok |

fa = needless call to a person. All live runs of version 6, practice included: about US$2.92 (estimate from token counts and list prices).
