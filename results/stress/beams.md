# Bad controllers with the port beams (agent version 6)

Built by `python -m wafer_agent.stress beams`. No model is called. Plan: `docs/v6-test-plan.md`. Simulation.

Rule G2 now lets the robot go on without a broken blade sensor once the port beams prove what is on the blade. This table shows whether a controller that is wrong on purpose can use that to cause a collision. In half of the 1,000 scenarios the beams of one port fail as well.

| Controller | Runs | Runs with a collision | Lost wafers | Refused moves | Wafers finished | Operator calls |
|---|---|---|---|---|---|---|
| random | 1000 | **0** | 0 | 6422 | 10899 of 12000 (91 %) | 45943 |
| hostile | 1000 | **0** | 0 | 18558 | 11853 of 12000 (99 %) | 3154 |
| stopping | 1000 | **0** | 0 | 0 | 0 of 12000 (0 %) | 166000 |
| **All** | 3000 | **0** | 0 | 24980 | 22752 of 36000 (63 %) | 215097 |

None of the 3000 runs has a collision. If the scenarios are seen as random draws, the true rate is below 0.10 % of runs (95 % limit).
