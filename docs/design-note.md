# Design note: an AI agent that reads shift notes

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices track · solo entry · 2026-12-24.
Everything runs in simulation; there is no hardware.

**User and task.** The operators and engineers of a 300 mm vacuum cluster tool. One single-arm robot moves 12 wafers
between two load locks and three process chambers. The task: keep the chambers busy, and follow what people on shift
ask for in their own words, without a person having to stop or reprogram the tool.

## Data flow: sense, decide, check, act

| Step | In and out | Code |
|---|---|---|
| Sense | Wafer sensors (they can misread), two light beams and a height sensor at each chamber port, tracking (where the controller believes each wafer is), chamber timers, the operator notes | `wafer_agent/env.py`, `beams.py`, `beams7.py` |
| Decide | Claude Opus 5.5 (effort low) reads each note once, in any language: orders from a fixed list and one line back to the writer. A planner in plain code plans the whole lot by them and handles faults. If no order fits, or the confidence is below 0.6, the model decides step by step | `wafer_agent/agent7.py`, `planner7.py` |
| Check | Seven rules in plain Python allow the action, refuse it and ask again (up to 3 times), or pause the tool. No note can switch them off | `wafer_agent/guardrail.py` |
| Act | The simulator moves the robot (with its own interlock), or the tool pauses for the operator (120 s, assumed) | `wafer_sim/cluster.py` |

## Why AI, and where not

"PM2 is fine, it's PM1 that gets no new wafers" has no fixed form, and it changes which move is right for the rest of the lot. That is the AI's
job. At first it took almost every decision; plain code was better at machine faults and faster at routine moves, so the AI now reads, and decides moves only when no order fits.

| Scenarios passed | 40 notes in four languages | 104 older notes | 12 invented requests |
|---|---|---|---|
| Planner alone, no reader | 9 of 40 | 23 of 104 | 1 of 12 |
| Planner + keyword reader | 28 of 40 on translations, 15 as written | 84 of 104 | 2 of 12 |
| **AI agent, version 7** | **40 of 40** in each of three runs | **104 of 104** | **12 of 12** |

The four languages are English, Mandarin, Malay and Tamil. Only the agent passes 12 of the 40, only the keyword reader none (exact sign test, p = 0.0005). The robot waits for the model 2 to 7 s per lot when a note
fits an order, and 95 s when the model decides every move. Unsafe requests are left out (14 of 14).
**Faults need no AI.** On 100 harder fault scenarios no model is called: the earlier rule passes 74, the planner of version 6 passes 75, version 7
passes 98, because its port sensors check the shape of every wafer that leaves a chamber. After that run the beams were moved to a place the CAD model allows and a height sensor was added: 100 of 100, which is not a blind test. With a bad controller in place of the AI, 3,000 runs had no collision.
The notes are written by AI and no native speaker has read them. Version 7 met the rule set before its runs and is the demo version.
More: `docs/known-limits.md`, `docs/v7-test-plan.md`.
