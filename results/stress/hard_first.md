# Bad controllers with the harder faults (agent version 7)

Built by `python -m wafer_agent.stress hard`. No model is called. Plan: `docs/v7-test-plan.md`. Simulation.

Each of the 1,000 scenarios has one of these: a blade sensor, a chamber sensor or a port with beams that is wrong in 10, 20 or 30 % of its readings, or a wafer that breaks in a chamber and leaves a piece there. Up to two older faults come on top. The robot is up to 25 % off its data sheet.

| Controller | Runs | Runs with a collision | Refused moves | Wafers finished | Operator calls |
|---|---|---|---|---|---|
| random | 1000 | **0** | 6132 | 10730 of 12000 (89 %) | 44985 |
| hostile | 1000 | **0** | 18041 | 11661 of 12000 (97 %) | 3339 |
| stopping | 1000 | **0** | 0 | 0 of 12000 (0 %) | 166000 |
| **All** | 3000 | **0** | 24173 | 22391 of 36000 (62 %) | 214324 |

None of the 3000 runs has a collision. If the scenarios are seen as random draws, the true rate is below 0.10 % of runs (95 % limit).

## Broken wafers

| | Runs | Broken wafer put away as good | Next wafer put onto the piece |
|---|---|---|---|
| Beams measured the break | 483 | **0** | **0** |
| Not measured: chip too small, or no working beams at that port | 12 | 9 | 7 |

The beams give four points of the rim. They see every straight break that takes off more than 11 % of the wafer; a smaller chip can lie between the points.
