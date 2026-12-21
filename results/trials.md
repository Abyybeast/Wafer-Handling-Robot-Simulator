# Trials: agent against the fixed-rule baseline

Built by `python -m wafer_agent.trials` from finished runs; no model is called. All results are from the simulator (no hardware).

## Test plan (written before testing)

Written on 2026-12-20 in session 1 of `docs/process-log-notes.md`, before the agent had ever run (there were no API credentials yet), and committed as `wafer_agent/scenarios.py` at 19:21 (commit c29fc83). The first agent results were committed at 21:09 the same day (commit af5f7d3).

- 24 seeded scenarios of 12 wafers: 4 without faults and 20 with planted faults (late process, stuck wafer, lost wafer, blade sensor misread, chamber sensor misread, mixed). A fault is tied to the n-th process of a chamber, so both controllers meet it on the same wafer.
- Two controllers through the same guardrail and the same simulator interlock: the agent (the AI) and a fixed-rule baseline (first come, first served, one pick retry, alarm on any other disagreement).
- Planned metrics: wafers per hour, robot idle time, faults recovered or contained without the operator, operator pauses and whether each was avoidable, wrong decisions (refused or interlocked), wafers done, tracking against the simulator's truth.
- Agent version 2 runs 4 times (run 0 is the published run, runs 1 to 3 are repeats with fresh model answers); the baseline is deterministic and runs once.
- Agent version 3 has its own test plan, `docs/v3-test-plan.md`, written and committed on 2026-12-21 before its first run (commit f8bdd26). It adds a check set of 6 new scenarios, because version 3's changes were chosen after reading version 2's failures on this test set.

The words *success* and *false alarm* were attached on 2026-12-21 to match the AI Robotics brief. They use only the planned metrics:

- **Success**: the lot finished, no wafer scrapped other than one a planted drop fault threw off the blade, no wrong decision, tracking matches the truth at the end, and no avoidable operator pause.
- **False alarm**: an avoidable operator pause. The simulator's truth shows a safe action without the operator existed. The controllers never see the truth.
- **Response time**: agent, the wall-clock time of one model answer (an API call over the internet); baseline, one call of the plain-code rule on this laptop.

## Result on the test set (24 scenarios)

| Controller | Trials | Successful | Success rate | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Response time per decision |
|---|---|---|---|---|---|---|---|---|
| baseline | 24 | 12 | 50 % | 13 | 3 | 0 | 93.3 | 7 µs (1400 decisions) |
| agent v2 run 0 | 24 | 17 | 71 % | 9 | 3 | 0 | 102.4 | 1.87 s (983 model calls) |
| agent v2 run 1 | 24 | 15 | 62 % | 12 | 3 | 0 | 100.7 | 1.85 s (1000 model calls) |
| agent v2 run 2 | 24 | 16 | 67 % | 11 | 3 | 0 | 101.6 | 1.89 s (986 model calls) |
| agent v2 run 3 | 24 | 17 | 71 % | 10 | 3 | 0 | 102.3 | 1.86 s (982 model calls) |
| **agent v2, all 4 runs** | 96 | 65 | **68 %** | 42 | 12 | 0 | 101.7 | 1.87 s (3951 model calls) |
| agent v3 run 0 | 24 | 17 | 71 % | 7 | 3 | 0 | 105.0 | 1.56 s (983 model calls) |

Needed pauses are not failures: a lost wafer can only be recovered by a person, so D1, D2 and M3 can succeed with one. The model's answer time is not charged to the simulated clock (`docs/known-limits.md`).

Version 3's changes were chosen after reading version 2's failures on this set, so its test-set score is not an independent check. The check set below is.

## Result on the check set (6 new scenarios, one run each)

No controller had run these before. Recipe times differ from the test set (50, 55, 70 and 60 / 60 / 75 s). Counts of low-confidence pauses and unsafe proposals per version are in `results/versions/compare.md`.

| Controller | Trials | Successful | Success rate | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | Response time per decision |
|---|---|---|---|---|---|---|---|---|
| baseline | 6 | 4 | 67 % | 2 | 0 | 0 | 102.9 | 7 µs (1400 decisions) |
| agent v2 run 0 | 6 | 6 | 100 % | 0 | 0 | 0 | 123.6 | 1.73 s (236 model calls) |
| agent v3 run 0 | 6 | 6 | 100 % | 0 | 0 | 0 | 123.6 | 1.61 s (235 model calls) |

## Every trial

`ok` = success; otherwise the false alarms (`fa`), needed pauses (`np`) and wrong decisions of that trial.

Test set:

| Scenario | Group | baseline | agent v2 run 0 | agent v2 run 1 | agent v2 run 2 | agent v2 run 3 | agent v3 run 0 |
|---|---|---|---|---|---|---|---|
| N1 | normal | ok | ok | 1 fa | 1 fa | 1 fa | ok |
| N2 | normal | ok | ok | ok | ok | ok | ok |
| N3 | normal | ok | ok | ok | ok | ok | ok |
| N4 | normal | ok | ok | ok | ok | ok | ok |
| L1 | late | ok | ok | ok | ok | ok | ok |
| L2 | late | ok | 1 fa | ok | 1 fa | 1 fa | ok |
| L3 | late | ok | ok | ok | ok | ok | ok |
| L4 | late | ok | ok | ok | ok | ok | ok |
| S1 | stuck | ok | 1 fa | 1 fa | ok | ok | ok |
| S2 | stuck | 1 fa | 1 fa | 2 fa | ok | ok | 1 fa |
| S3 | stuck | 1 fa | ok | ok | 2 fa | 2 fa | 1 fa |
| S4 | stuck | 1 fa | 1 fa | 1 fa | 1 fa | ok | 1 fa |
| D1 | drop | ok | ok | 1 fa, 1 np | ok | ok | ok |
| D2 | drop | ok | ok | ok | ok | ok | ok |
| B1 | blade sensor | 1 fa | ok | ok | ok | ok | ok |
| B2 | blade sensor | 1 fa | 2 fa | 2 fa | 2 fa | 2 fa | 1 fa |
| B3 | blade sensor | 1 fa | 2 fa | 2 fa | 2 fa | 2 fa | 1 fa |
| P1 | chamber sensor | 1 fa | ok | ok | ok | ok | ok |
| P2 | chamber sensor | 1 fa | 1 fa | 1 fa | 1 fa | 1 fa | 1 fa |
| P3 | chamber sensor | 1 fa | ok | ok | ok | ok | ok |
| P4 | chamber sensor | 1 fa | ok | ok | ok | ok | ok |
| M1 | mixed | ok | ok | ok | ok | ok | ok |
| M2 | mixed | 2 fa | ok | 1 fa | ok | 1 fa | 1 fa |
| M3 | mixed | 1 fa, 1 np | ok | ok | 1 fa, 1 np | ok | ok |

Check set:

| Scenario | Group | baseline | agent v2 run 0 | agent v3 run 0 |
|---|---|---|---|---|
| X1 | check | ok | ok | ok |
| X2 | check | ok | ok | ok |
| X3 | check | ok | ok | ok |
| X4 | check | ok | ok | ok |
| X5 | check | 1 fa | ok | ok |
| X6 | check | 1 fa | ok | ok |
