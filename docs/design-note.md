# Design note: an AI agent that acts on what people write

YAI Singapore 2026/27 · University · AI Robotics & Smart Devices · solo entry · simulation only, no hardware.

**User and task.** The operators and engineers of a 300 mm vacuum cluster tool. One single-arm robot moves 12 wafers
between two load locks and three process chambers. The task: keep the chambers busy, and do what people on shift
ask for in their own words, also when the tool has no button for it.

## Data flow: sense, decide, check, act

| Step | In and out | Code |
|---|---|---|
| Sense | Wafer sensors (they can misread), two light beams and a height sensor at each chamber port, tracking (where the controller believes each wafer is), chamber timers, the operator notes | `wafer_agent/env.py`, `beams.py`, `beams7.py` |
| Decide | Claude Opus 5.5 (effort low) reads each note once: orders from a fixed list and one line back to the writer. A planner in plain code plans the whole lot by them and handles faults. If no order fits, or the confidence is below 0.6, the model decides step by step | `wafer_agent/agent7.py`, `planner7.py` |
| Check | Seven rules in plain Python allow the action, refuse it and ask again (up to 3 times), or pause the tool. No note can switch them off | `wafer_agent/guardrail.py` |
| Act | The simulator moves the robot (with its own interlock), or the tool pauses for the operator (120 s, assumed) | `wafer_sim/cluster.py` |

## Why AI, and where not

"Run wafer 0 on its own, and don't pull any other wafer until it is back" asks for a test wafer. The tool has no function for it. A keyword program sends wafers
1 and 2 after it; the AI makes them wait. "It's PM1 that gets no new wafers" has a function but no fixed wording. Both are the AI's job. Plain code was better at routine moves and
machine faults, so the AI decides moves only when no order fits. Where a button exists, a button is better.

| Scenarios passed | 12 requests with no button | 6 instructions from real documents | 40 everyday notes | 104 older notes |
|---|---|---|---|---|
| Planner alone, no reader | 1 of 12 | 0 of 6 | 9 of 40 | 23 of 104 |
| Planner + keyword reader | 2 of 12 | 0 of 6 | 28 of 40 on translations, 15 as written | 84 of 104 |
| **AI agent, version 7** | **11 of 12** in all three runs | **5 of 6** | **40 of 40** in each of three runs | **104 of 104** |

The six instructions come from procedures of university cleanrooms and from patents. In the one that failed, the AI understood it but chose an order that says less. The everyday notes are ten each in English, Mandarin, Malay and Tamil. The robot waits for the model 2 to 7 s per lot when a note
fits an order, and 96 s (US$0.35) when the model decides move by move. Unsafe requests are left out (14 of 14).
**Faults need no AI.** On 100 harder fault scenarios no model is called: the earlier rule passes 74, the planner of version 6 passes 75, version 7
passes 98, because its port sensors check the shape of every wafer that leaves a chamber. With the sensors changed after that run: 100 of 100, not a blind test. With bad controllers in place of the AI, 3,000 runs had no collision.
AI wrote all other notes, and no native speaker has read them.
More: `docs/known-limits.md`, `docs/v7-test-plan.md`, `docs/v7-repeat-plan.md`.
