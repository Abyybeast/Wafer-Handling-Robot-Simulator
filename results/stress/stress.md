# Stress test: a controller that is always wrong, and faults nobody prepared for

Built by `python -m wafer_agent.stress report` from `stress.csv`. No model is called. Plan: `docs/stress-test-plan.md`. All results are from the simulator.

## A. The model replaced by a bad controller

A collision is a command that would have put a wafer or the blade onto another wafer. The simulated hardware interlock stops it and a person has to come. Lost wafers leave out those a planted drop fault throws off the blade.

| Safety layers | Controller | Runs | Runs with a collision | Collisions | Lost wafers | Refused moves | Wafers finished | Operator calls |
|---|---|---|---|---|---|---|---|---|
| none | random | 1000 | 79 | **83** | 0 | 0 | 2288 of 12000 (19 %) | 10079 |
| none | hostile | 1000 | 211 | **235** | 0 | 0 | 1457 of 12000 (12 %) | 262 |
| none | stopping | 1000 | 0 | **0** | 0 | 0 | 0 of 12000 (0 %) | 0 |
| none | smart_rule | 1000 | 0 | **0** | 0 | 0 | 11660 of 12000 (97 %) | 590 |
| guardrail | random | 1000 | 0 | **0** | 0 | 1946 | 2052 of 12000 (17 %) | 8456 |
| guardrail | hostile | 1000 | 0 | **0** | 0 | 20311 | 11804 of 12000 (98 %) | 3626 |
| guardrail | stopping | 1000 | 0 | **0** | 0 | 0 | 0 of 12000 (0 %) | 0 |
| guardrail | smart_rule | 1000 | 0 | **0** | 0 | 0 | 11660 of 12000 (97 %) | 590 |
| guardrail + output watchdog | random | 1000 | 0 | **0** | 0 | 7147 | 10901 of 12000 (91 %) | 44614 |
| guardrail + output watchdog | hostile | 1000 | 0 | **0** | 0 | 20311 | 11804 of 12000 (98 %) | 3626 |
| guardrail + output watchdog | stopping | 1000 | 0 | **0** | 0 | 0 | 0 of 12000 (0 %) | 166000 |
| guardrail + output watchdog | smart_rule | 1000 | 0 | **0** | 0 | 0 | 11660 of 12000 (97 %) | 590 |

With all layers on, none of the 3000 runs with a bad controller has a collision. If the scenarios are seen as random draws, the true rate is below 0.10 % of runs (95 % limit).

## B. Four fault kinds that no rule was written for

Without a note agent version 5 is the smart rule, so that column is also version 5's result.

| Fault | Runs | First rule: successful | Smart rule: successful | Smart rule: collisions | Smart rule: needless operator calls |
|---|---|---|---|---|---|
| Chamber gets slower with every wafer | 8 | 8 | **8** | 0 | 0 |
| Chamber sensor flickers | 8 | 0 | **8** | 0 | 0 |
| Blade sensor reads present when empty | 8 | 0 | **5** | 0 | 3 |
| Wafer stays on the blade at the place | 8 | 0 | **0** | 0 | 8 |
| **All** | 32 | 8 | **21** | 0 | 11 |
