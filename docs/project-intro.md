# Project intro: a scheduling agent for a wafer handling robot

YAI Singapore 2026/27, University division, AI Agents track. Solo entry.
Status of this file: 2026-12-20. The agent has been built and tested with a stub; it has **not** been run against
the model yet. The agent numbers below are marked "pending" until that run is done.

## Problem

A cluster tool processes silicon wafers in vacuum. One robot moves every wafer between two load locks and three
process chambers. Two things cost output: the robot waiting when it could work, and the tool stopping for an
operator. Fixed-rule schedulers stop on almost any surprise. A wafer that sticks to the chuck, a process that
runs late or one bad sensor reading raises an alarm, and the tool waits for a person even when a safe next step
exists.

## What the AI does

A language model (Claude, through the Anthropic API) is the scheduler. Every time the robot is free it:

1. reads the tool state: robot position, where wafer tracking says each wafer is, what the wafer-present sensors
   read, each chamber's process state and remaining time, and the queue in the load locks;
2. picks the next action from a list (pick, place, wait, read the sensors again, accept the sensor readings, take
   a chamber out of use, ask the operator);
3. gives a one-line reason, shown on screen, and a confidence from 0 to 1.

The model is told what each action does and what the safety rules check. It gets no recipe per fault; it has to
work out from tracking and sensors whether a wafer stuck, a wafer was lost, or a sensor misread.

A guardrail written as plain code checks every action before the robot moves (seven rules, G1 to G7 in
`wafer_agent/guardrail.py`). It refuses unsafe moves, and it pauses the tool and asks the operator when a wafer
cannot be located, when the model's confidence is below 0.6, or after three refused proposals. Every pause is
logged with its reason.

## Test method

- 24 scenarios with fixed seeds (`wafer_agent/scenarios.py`): 4 without faults, 20 with late processes, stuck
  wafers, lost wafers, blade and chamber sensor misreads, and mixed cases. 12 wafers each.
- The agent and a fixed-rule baseline (first come, first served; one pick retry; alarm on any other disagreement)
  run the same scenarios through the same guardrail. A fault is tied to the n-th process of a chamber, so both
  meet it on the same wafer.
- Metrics per run: wafers per hour, robot idle time, faults recovered without the operator, operator pauses,
  wrong decisions (proposals the guardrail refused, commands the interlock stopped, healthy chambers taken out of
  use).
- One command: `python -m wafer_agent.harness`. Output: `results/results.csv`, `results/results.md`, three plots,
  and `results/wrong_decisions.md` with every wrong decision and pause.
- 39 automated tests cover the environment, the guardrail, the baseline and the agent's plumbing (173 tests in the
  repository in total).

## Results

Baseline, 24 scenarios (run on 2026-12-20):

| | Baseline | Agent |
|---|---|---|
| Wafers done | 285 of 288 | pending |
| Mean wafers per hour, all scenarios | 93.3 | pending |
| Mean wafers per hour, no fault (N1 to N4) | 114.2 | pending |
| Faults injected | 25 | 25 |
| Recovered without operator | 9 | pending |
| Tool stopped for operator | 16 | pending |
| Operator pauses (avoidable) | 16 (13) | pending |
| Wrong decisions | 0 | pending |

The three wafers the baseline did not finish were lost from the blade (scenarios D1, D2, M3); no controller can
finish those. A pause counts as avoidable when no wafer was lost and no interlock fired.

For reference, the scheduler already in the simulator (backward rule with pre-positioning) reaches 126 wafers per
hour on the 12-wafer, 60 s case where the baseline reaches 110. That gap is the room the agent has in the
no-fault scenarios.

## Known limits

Simulation only; operator time is an assumed 120 s; the model's answer time is not on the simulated clock; one
run per scenario; single-arm robot and parallel flow only; the baseline is simple on purpose. Full list in
`docs/known-limits.md`.

## Demo

`docs/agent.html` is one file that opens without login and holds recordings only (no API key, no network
request). Live mode runs locally: `python -m wafer_agent.live S2`.
