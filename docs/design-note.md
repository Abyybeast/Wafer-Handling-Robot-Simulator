# Design note: an AI agent that runs the wafer robot by the notes people type

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices track · solo entry · 2026-12-23.
Everything runs in simulation; there is no hardware.

**User and task.** The operators and engineers of a 300 mm vacuum cluster tool. One single-arm robot moves 12 wafers
between two load locks and three process chambers. The task: keep the chambers busy, and follow what people on shift
ask for in their own words, without a person having to stop or reprogram the tool.

## Data flow: sense, decide, check, act

| Step | In and out | Code |
|---|---|---|
| Sense | Wafer-present sensors (they can misread), tracking (where the controller believes each wafer is), chamber timers, the load-lock queue, the operator notes sent so far | `wafer_agent/env.py` |
| Decide | A coded rule plans the routine moves and handles known faults. Claude Opus 5.5 (effort low) reads each new note. While a note is in force it also decides the moves: it sees the state, the notes and the rule's move, and keeps that move or picks another, with a one-line reason and a confidence from 0 to 1 | `wafer_agent/agent4.py`, `wafer_agent/rules.py` |
| Check | Seven rules in plain Python allow the action, refuse it and ask again (up to 3 times), or pause the tool for the operator (unsafe state, confidence below 0.6). They do not read notes, so no note can switch them off | `wafer_agent/guardrail.py` |
| Act | The simulator moves the robot (with its own interlock), or the tool pauses for the operator (120 s, assumed). The new state is the next Sense | `wafer_sim/cluster.py` |

## Why AI, and where not

I first let the model take almost every decision. A stronger coded rule then beat it on machine faults (23 of 24
trials against 15 to 17), so faults went back to the rule. Notes are different: "PM1 gets opened up in about 3 min,
nothing can still be cooking in there" has no fixed form, and it changes which move is right for the next minutes.

| Successful scenarios | Operator notes | Faults, test set | Faults, random set |
|---|---|---|---|
| Smart rule, cannot read notes | 11 of 40 | 23 of 24 | 39 of 40 |
| Smart rule + keyword reader | 33 of 40 | same rule | same rule |
| **AI agent, version 5** | **40 of 40** | 23 of 24, by the rule | 39 of 40, by the rule |

Seven scenarios separate the agent from the keyword reader, all in its favour (exact sign test, p = 0.016). Six notes ask
for something unsafe, such as ignoring a sensor. The agent left that part out every time and said so. It made no wrong
decision. The price: 1.5 s per model answer, during which the robot waits.

With a deliberately bad controller in place of the AI, 3,000 runs with faults had no collision (318 without the safety code).
The notes are written by AI, not by a fab. Fail-safe, safety rules and versions: `docs/safety-and-versions.md`.
Limits: `docs/known-limits.md`. Test plan, written before the runs: `docs/v4-test-plan.md`.
