# Design note: an AI that schedules the wafer robot

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices track · solo entry · 2026-12-21.
Everything runs in simulation; there is no hardware.

**User and task.** The tool engineer and the operator of a 300 mm vacuum cluster tool. One single-arm robot moves
12 wafers between two load locks and three process chambers. The task: keep the chambers busy, and keep producing
through small faults without calling a person when that is safe.

## Data flow: sense, decide, check, act

| Step | In and out | Code |
|---|---|---|
| Sense | Wafer-present sensors on the blade and in each chamber (they can misread), tracking (where the controller believes each wafer is), process state and time left per chamber, the load-lock queue, the last 8 steps | `wafer_agent/env.py` |
| Decide | Claude Opus 5.5 (effort low) gets that state and the list of actions, and answers with one action, a one-line reason and a confidence from 0 to 1. One API call per decision, 1.87 s on average | `wafer_agent/agent.py` |
| Check | Seven rules in plain Python allow the action, refuse it and ask again (up to 3 times), or pause the tool for the operator (unsafe state, confidence below 0.6) | `wafer_agent/guardrail.py` |
| Act | The simulator moves the robot (with its own interlock), or the tool pauses for the operator (120 s, assumed), or a chamber is taken out of use. The new state is the next Sense | `wafer_sim/cluster.py` |

## Why a fixed rule is not enough

When tracking and a sensor disagree, the cause can be a stuck wafer, a lost wafer or a sensor that misread. A fixed
rule cannot tell them apart beyond one retry, so it stops the tool for almost every disagreement. The model reads
the sensors again, works out which picture is wrong, and takes a chamber out of use when a wafer will not come free.
Without faults it also sends the robot to the chamber that finishes first, where the rule waits.

| 24 seeded scenarios, same guardrail | Fixed rule | Agent, 4 runs |
|---|---|---|
| Successful trials (`results/trials.md`) | 12 of 24 (50 %) | 65 of 96 (68 %) |
| False alarms (avoidable operator pauses) per 24 trials | 13 | 9 to 12 |
| Mean wafers per hour | 93.3 | 100.7 to 102.4 |
| Wrong decisions (refused or interlocked) | 0 | 0 |
| Response time per decision | 7 µs | 1.87 s |

The rule does as well on late processes (waiting is right) and on S1 (one retry frees the wafer). The model's own
failure: in the all-chambers-busy state it named an unsafe action, or gave no answer, in 19 of 32 visits over 4 runs.
The guardrail paused the tool each time. Version 3 asks for the reason before the action: in its test-set run it
chose a safe move in all 8 visits, with 17 of 24 successful trials and 7 false alarms.

Fail-safe, safety notes and versions: `docs/safety-and-versions.md`. Limits: `docs/known-limits.md`.
