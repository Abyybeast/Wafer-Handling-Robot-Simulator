# Design note: an AI agent that runs the wafer robot by the notes people type

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices track · solo entry · 2026-12-24.
Everything runs in simulation; there is no hardware.

**User and task.** The operators and engineers of a 300 mm vacuum cluster tool. One single-arm robot moves 12 wafers
between two load locks and three process chambers. The task: keep the chambers busy, and follow what people on shift
ask for in their own words, without a person having to stop or reprogram the tool.

## Data flow: sense, decide, check, act

| Step | In and out | Code |
|---|---|---|
| Sense | Wafer sensors (they can misread), two light beams at each chamber port, tracking (where the controller believes each wafer is), chamber timers, the queue, the operator notes | `wafer_agent/env.py`, `beams.py` |
| Decide | Claude Opus 5.5 (effort low) reads each note once and writes it as orders from a fixed list. A planner in plain code plans the whole lot, keeps the orders and handles faults. Only when a note fits no order, or the confidence is below 0.6, does the model decide step by step | `wafer_agent/agent6.py`, `planner.py` |
| Check | Seven rules in plain Python allow the action, refuse it and ask again (up to 3 times), or pause the tool for the operator. They do not read notes, so no note can switch them off | `wafer_agent/guardrail.py` |
| Act | The simulator moves the robot (with its own interlock), or the tool pauses for the operator (120 s, assumed). The new state is the next Sense | `wafer_sim/cluster.py` |

## Why AI, and where not

"PM2 is fine, it's PM1 that gets no new wafers" has no fixed form, and it changes which move is right for the rest of the lot. That is the AI's
job. I first let it take almost every decision; plain code was better at machine faults and faster at routine moves, so the AI now only reads.

| Scenarios passed | New note set | Older note sets | 100 new fault scenarios |
|---|---|---|---|
| Smart rule, cannot read notes | 9 of 40 | 16 of 64 | 84 |
| Same planner + keyword reader, no AI | 27 of 40 | 51 of 64 | 99, no model needed |
| **AI agent, version 6** | **40 of 40** | **64 of 64** | 99, no model needed |

13 of the new scenarios are passed by the agent only, none by the keyword reader only (exact sign test, p = 0.0002). Unsafe requests were left
out in all ten trials that had one. The robot stands still for the model for 3 to 9 s per lot; version 5 needed 33 to 51 s. With a bad controller in place of the AI,
3,000 runs had no collision. The notes are written by AI, not by a fab, and each scenario ran once.
**Version 7 (2026-12-24):** notes in English, Mandarin, Malay and Tamil, 40 of 40 in three runs (keyword reader on a translation: 28);
12 of 12 invented requests; 98 of 100 harder faults (version 6: 75). Version 6 stays the demo: 48 older scenarios not run with version 7.
More: `docs/safety-and-versions.md`, `docs/known-limits.md`, `docs/v7-test-plan.md`.
