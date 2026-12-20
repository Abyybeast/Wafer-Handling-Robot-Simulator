# Project intro: a scheduling agent for a wafer handling robot

YAI Singapore 2026/27, University division, AI Agents track. Solo entry.
Status of this file: 2026-12-20. Numbers come from one full harness run on that date (agent model Claude Opus 5.5,
effort low, 983 model calls).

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
- 40 automated tests cover the environment, the guardrail, the baseline and the agent's plumbing (174 tests in the
  repository in total).

## Results

24 scenarios, 12 wafers each, run on 2026-12-20 (source: `results/summary.csv`):

| | Baseline | Agent |
|---|---|---|
| Wafers done | 285 of 288 | 282 of 288 |
| Mean wafers per hour, all scenarios | 93.3 | 102.4 |
| Mean wafers per hour, no fault (N1 to N4) | 114.2 | 125.0 |
| Mean wafers per hour, 20 fault scenarios | 89.1 | 97.8 |
| Robot idle time, mean | 62.7 % | 60.0 % |
| Faults met | 25 | 24 |
| Recovered without operator | 9 | 11 |
| Contained (chamber taken out of use, production went on) | 0 | 4 |
| Tool stopped for operator | 16 | 9 |
| Operator pauses (avoidable) | 16 (13) | 12 (9) |
| Wrong decisions (refused by guardrail or interlock) | 0 | 0 |

What the numbers say:

- The agent was faster in 16 scenarios, slower in 5 and equal in 3. Without faults it gains about 9 % because it
  moves the robot to a chamber before the process ends; the baseline waits where it is.
- It handled sensor misreads the baseline cannot: a single blade or chamber misread was cleared with a second
  reading (B1, P1, P3), where the baseline always raises an alarm.
- It finished fewer wafers: 3 wafers were lost from the blade in both cases, and the agent left 3 more inside
  chambers it took out of use (S2, S3, M2). Those wafers wait for an operator after the run. In S2 the wafer would
  have come free on a third pick, so taking the chamber out of use cost one wafer there.
- It met 24 faults, not 25, because in M2 the chamber of the second fault was already out of use.

Run-to-run spread (4 agent runs: the published run above and 3 repeats on 2026-12-20, 3,951 model calls in total;
source: `results/repeats/spread.md`):

| | Baseline | Agent, 4 runs (min to max) |
|---|---|---|
| Mean wafers per hour, all scenarios | 93.3 | 100.7 to 102.4 |
| Mean wafers per hour, no fault | 114.2 | 118.2 to 125.0 |
| Wafers done of 288 | 285 | 282 to 285 |
| Faults that stopped the tool | 16 | 9 to 10 |
| Operator pauses (avoidable) | 16 (13) | 12 to 15 (9 to 12) |
| Wrong decisions | 0 | 0 in every run |

- The overall gain holds in every run: 8 to 10 % more wafers per hour and 6 to 7 fewer faults that stop the tool.
- The published run is the best of the four on throughput and pauses. Its no-fault figure of 125.0 was lucky: in
  the other three runs the agent paused a healthy tool in N1 and the no-fault mean was 118.2 to 118.3.
- Stable in all 4 runs: faster in 12 scenarios (N2, N3, N4, L2, S4, B1, P1, P2, P3, P4, M1, M2), slower in 3
  (L1, B2, B3).
- Not stable: the stuck-wafer scenarios S1, S2, S3 (2 runs faster, 2 slower each; standard deviation 13 to 18
  wafers per hour) and N1 (1 faster, 3 slower). No claim can be made for these.
- The repeated model failure is the main cause of the spread. In the state "all three chambers busy, t = 201 s"
  the model failed in 19 of 32 visits over the 4 runs (15 low-confidence answers, 4 with no usable answer). Those
  19 pauses are 35 % of the agent's 54 pauses.

Where the agent was wrong in the published run (all cases are kept in `results/wrong_decisions.md`):

- Four times, in the same state (t = 201 s, all three chambers busy), the model answered with an action it called
  not allowed in its own reason, with confidence 0.0 to 0.3, or gave no usable answer. The guardrail stopped the
  tool each time (L2, S2, B2, B3). No fault was active. These are 4 of its 9 avoidable pauses.
- S1: one stuck wafer. The baseline's single retry freed it; the agent asked the operator. Throughput 91.1 against
  109.0 wafers per hour.
- B2, B3, P2: a sensor that kept reading empty was taken for a lost wafer. Asking the operator is the safe answer
  there, and it cost one pause each.
- No proposal was refused for breaking a safety rule and the interlock never fired.

The three wafers neither controller finished were lost from the blade (scenarios D1, D2, M3); no controller can
finish those. A pause counts as avoidable when no wafer was lost and no interlock fired.

Model use: 983 calls, mean answer time 1.9 s (wall clock, not on the simulated clock), about 6 US dollars at list
price (estimate from the recorded token counts).

For reference, the scheduler already in the simulator (backward rule with pre-positioning) reaches 126 wafers per
hour on the 12-wafer, 60 s case where the baseline reaches 110. The agent reaches 124 on that case (N1).

## Known limits

Simulation only; operator time is an assumed 120 s; the model's answer time is not on the simulated clock; one
4 runs per scenario, and the published run is the best of the four; single-arm robot and parallel flow only; the baseline is simple on purpose. Full list in
`docs/known-limits.md`.

## Demo

`docs/agent.html` is one file that opens without login and holds recordings only (no API key, no network
request). Live mode runs locally: `python -m wafer_agent.live S2`.

`docs/showcase.html` shows the tool in an illustrative fab bay: the CAD model in 3D, the KPIs over 4 runs, a
step-by-step replay of S3, the wafer flow diagram, the wafer balance per unit, equipment sheets and every input value
with its source. It also opens without login and makes no network request. Rebuild it with
`python tools/showcase/build_showcase.py`.
