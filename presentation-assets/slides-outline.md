# Slide outline: Wafer Handling Robot + AI Scheduling Agent

> Outdated. This is the first outline (2026-12-20, agent version 2). The deck that is used now, with the numbers of
> versions 6 and 7, is `deck/deck.html`; its story flow is in `deck/README.md`.

YAI Singapore 2026/27 finals, 10 minutes, 10 slides. The deck is built later from this outline and the files in
`presentation-assets/`. Headline numbers are from the published harness run of 2026-12-20 (run 0); ranges over 4
runs are from `results/repeats/spread.md`. The published run is the best of the four, so quote the range; the source file is given after each one.
If the harness is run again, update the numbers from the same files.

## Theme (from `theme-reference.webp`, style only)

- White slide, one accent colour: royal blue (about `#1F3FBF`), with a pale blue (about `#E3EAFB`) for panels and
  table bands. Text near-black. No second accent; red only for a fault or a pause.
- Title: top left, bold condensed sans, upper case, one line, with a thin blue rule under it. Small project mark
  top right ("WAFER ROBOT + AI AGENT"), not a copied logo.
- Layout: dense diagram slides. Blue header chips over white cards with thin blue outlines, numbered circles for
  steps, block arrows between stages, small tables with a blue header row.
- Body text small and tight (the reference uses many short labels, not paragraphs).
- Figures: the simulation plots keep their MATLAB look (grey figure, white axes). Put each one in a white card
  with a thin blue outline; do not recolour them.
- Renders: place on white or pale blue panels; the grey render background can be cropped to a rounded card.

## 1. Problem and impact

- **Title:** ONE SURPRISE STOPS THE WHOLE TOOL
- **Headline:** A fixed-rule scheduler stopped for an operator 16 times in 24 test runs, and 13 of those stops had a
  safe way forward.
- **Points:**
  - 16 operator pauses, 13 avoidable, baseline controller, 24 scenarios (`results/summary.csv`).
  - Throughput drops from 114.2 wafers/h without faults to 89.1 with faults (`results/results.csv`, baseline rows;
    each pause is an assumed 120 s, `docs/known-limits.md`).
  - Faults tested: wafer stuck on the chuck, wafer lost, late process, sensor misread (`wafer_agent/scenarios.py`).
- **Asset:** `renders/cad_iso_overview_1920x1080.png` (or `renders/cad_hero_1920x1080.png`)
- **Speaker notes (about 60 s):** This is a cluster tool: one robot in vacuum feeds three process chambers. Every
  wafer goes through that one robot, so when the controller is unsure, everything waits. I built a simulator of
  this tool and a simple rule-based scheduler, the kind that raises an alarm whenever tracking and sensors
  disagree. Over 24 test runs it stopped for a person 16 times. In 13 of those there was a safe next step: read
  the sensor again, retry the pick, or carry on with the other two chambers. Each stop costs about two minutes in
  my model, which is an assumption, and that takes throughput from 114 to 89 wafers per hour. The question of this
  project is whether an AI agent can take those safe steps on its own, and stop only when it really should.

## 2. Why now and who needs it

- **Title:** WHO PAYS FOR AN IDLE ROBOT
- **Headline:** Tool engineers and operators pay for every alarm that did not need a person.
- **Points:**
  - In the baseline runs the robot is idle 62.7 % of the time on average (`results/summary.csv`).
  - A language model can now read a tool state and answer in 1.9 s on average (983 calls,
    `results/showcase/kpis.json`).
  - TO ADD by me: one sourced industry number on tool downtime or operator load. None is in the project files, so
    none is written here.
- **Asset:** `figures/fig_robot_idle_agent_vs_baseline.png`
- **Speaker notes (about 60 s):** Who needs this? The people who run and maintain these tools. An alarm that turns
  out to be one bad sensor reading still pulls an operator to the tool. Why now? Two things changed. Language
  models can read a structured state and reason about it in about two seconds, which is short next to a 60-second
  process. And they can explain the choice in one line, which matters because an operator has to trust it. I want
  to be careful here: my numbers are from a simulator, not a fab, and I will say where they stop being valid.

## 3. Solution in one sentence

- **Title:** AN AGENT THAT SCHEDULES AND KNOWS WHEN TO STOP
- **Headline:** An LLM agent picks every robot move, explains it in one line, and a code guardrail pauses the tool
  when the state is unsafe or the agent is unsure.
- **Points:**
  - Mean throughput 102.4 wafers/h against 93.3 for the baseline (`results/summary.csv`).
  - Operator pauses 12 against 16 (`results/summary.csv`).
  - 0 proposals refused for breaking a safety rule, 0 interlock hits, both controllers (`results/summary.csv`).
- **Asset:** `screenshots/agent_decision_line_S3.png`
- **Speaker notes (about 60 s):** The solution in one sentence: the AI is the scheduler. It is not a chatbot next
  to the tool; it takes every transfer decision at run time. On this screen each line of the log is one decision
  with its reason. Here it has just found that a wafer stuck to the chuck, read the sensors a second time,
  accepted the reading, and is retrying the pick. Around it sits a guardrail written in plain code, seven rules,
  that refuses unsafe moves and pauses the tool when the agent's confidence is below 0.6. The agent proposes; the
  guardrail decides whether the robot moves.

## 4. How it works

- **Title:** TRUTH, TRACKING, SENSORS
- **Headline:** A fault is whatever makes the controller's tracking and the wafer sensors disagree; the agent has to
  work out which one is wrong.
- **Points:**
  - Tool: 1 single-arm robot, 3 process chambers, 2 load locks, 300 mm wafers (`results/showcase/equipment.json`,
    `cad/design.py`).
  - Agent input per decision: robot, tracking, sensor readings, chamber timers, queue, last 8 steps
    (`wafer_agent/agent.py`).
  - Guardrail: 7 rules G1 to G7, confidence threshold 0.6 (`wafer_agent/guardrail.py`).
- **Asset:** `renders/cad_top_labelled_1920x1080.png` plus a system diagram drawn in the deck: Simulator (truth)
  -> observation (tracking + sensors) -> Agent (LLM) -> proposed action + reason + confidence -> Guardrail (code)
  -> robot, or operator pause. Second asset: `renders/cad_robot_closeup_1920x1080.png`. Third, for the wafer
  path: `showcase/showcase_flow_1920x1080.png` (12 streams, every one matched to the wafer balance).
- **Speaker notes (about 60 s):** The tool from above: load locks at the bottom, three process chambers, the robot
  in the middle. I keep three pictures apart. Truth is where wafers really are; only the simulator knows it.
  Tracking is what the controller believes from the commands it sent. Sensors are wafer-present readings, and they
  can be wrong. When a wafer sticks, tracking says it is on the blade and the sensors say it is still in the
  chamber. The agent sees only tracking and sensors. It gets the mechanics of each action and four facts about
  faults, but no recipe per fault. Every action passes the guardrail before the robot moves. The CAD model is my
  own design from the same project, not a vendor tool.

## 5. Demo

- **Title:** A WAFER STICKS, THE AGENT RECOVERS
- **Headline:** In scenario S3 the wafer sticks three times; the agent retries, then takes the chamber out of use
  and keeps producing with no operator.
- **Points:**
  - S3 agent: 11 of 12 wafers, 101.3 wafers/h, 0 operator pauses (`results/runs/S3_agent.json`).
  - S3 baseline: 12 of 12 wafers, 83.1 wafers/h, 1 operator pause (`results/runs/S3_baseline.json`).
  - The demo page opens without login and holds recordings only (`docs/agent.html`, link
    `agent.html#sc=S3&pol=agent&t=260`).
- **Asset:** `gif/stuck_wafer_recovery_S3_agent.gif`, then `figures/fig_timeline_S3_agent.png`. Step by step
  in 3D: `showcase/showcase_walkthrough_step4_1920x1080.png` (the wafer sticks) and
  `showcase/showcase_walkthrough_step6_1920x1080.png` (PM3 out of use).
- **Speaker notes (about 60 s):** This is a replay of a recorded run; nothing is called live. At 263 seconds the
  wafer in chamber 3 sticks. Watch the log: read sensors again, accept the reading, retry. It sticks again. After
  the second failure the agent takes chamber 3 out of use and carries on with the other two. The trade is visible
  in the numbers: the agent finishes 11 wafers at 101 per hour with no stop; the baseline stops the tool, a person
  frees the wafer, and it finishes all 12 at 83 per hour. One wafer waits in the chamber for the operator after the
  run. Whether that trade is right depends on the fab, and I show it instead of hiding it.

## 6. Test method and baseline

- **Title:** SAME SEEDS, SAME GUARDRAIL, TWO CONTROLLERS
- **Headline:** 24 seeded scenarios run through the agent and a fixed-rule baseline with one command.
- **Points:**
  - 24 scenarios: 4 without faults, 20 with faults; 12 wafers each; 25 faults injected
    (`wafer_agent/scenarios.py`, `results/results.csv`).
  - Baseline: first come first served, one pick retry, alarm on any other disagreement (`wafer_agent/baseline.py`).
  - 40 automated tests for the agent code, 174 in the repository (`tests/`, `python -m pytest`).
- **Asset:** `figures/fig_throughput_agent_vs_baseline.png`
- **Speaker notes (about 60 s):** The test has to be fair or the result means nothing. Both controllers get the
  same 24 scenarios with fixed seeds, and both go through the same guardrail. A fault is tied to the n-th process
  of a chamber, not to a clock time, so both meet it on the same wafer even when their schedules differ. I measure
  wafers per hour, robot idle time, faults recovered without the operator, operator pauses, and wrong decisions.
  The first full run I made was thrown away: I found a bug in my fault model and a cache that copied one model
  answer into seven scenarios. I fixed both and ran it again. That is in my process log.

## 7. Results

- **Title:** FASTER IN 16 OF 24, FEWER STOPS
- **Headline:** Over 4 runs the agent raised mean throughput by 8 to 10 % and cut the faults that stopped the tool
  from 16 to 9 or 10.
- **Points:**
  - Wafers/h: 100.7 to 102.4 over 4 runs against 93.3; without faults 118.2 to 125.0 against 114.2
    (`results/repeats/spread.md`).
  - Faults that stopped the tool: 9 against 16; recovered alone 11 against 9; contained 4 against 0
    (`results/summary.csv`).
  - Wafers done: 282 against 285 of 288; the agent left 3 in chambers it took out of use (`results/summary.csv`,
    `results/results.csv` column `held`).
- **Asset:** `figures/fig_recovery_by_fault_type.png`; backup: `showcase/showcase_balances_1920x1080.png` (every
  wafer accounted for, agent and baseline).
- **Speaker notes (about 60 s):** Headline numbers. Throughput up from 93 to 102 wafers per hour. Even without
  faults the agent is about 9 percent faster, because it sends the robot to a chamber shortly before the process
  ends; my baseline never does. The biggest gain is with sensor misreads: one extra reading clears them, and the
  baseline alarms every time. But look at the last line. The agent finished 282 wafers and the baseline 285. Three
  wafers sat in chambers the agent switched off. So it is faster and needs fewer stops, and it also hands the
  operator some work for later. I ran the agent four times: the overall gain held every time, but the stuck-wafer cases swung both ways, so I make no claim per scenario there.

## 8. Limits, failure cases and the guardrail

- **Title:** WHERE THE AGENT WAS WRONG
- **Headline:** One repeated model failure caused 19 of the agent's 54 pauses over 4 runs, and the guardrail caught
  every one.
- **Points:**
  - 4 times, in one state at t = 201 s, the model returned an action it called not allowed, confidence 0.0 to 0.3;
    guardrail rule G6 paused the tool (`results/wrong_decisions.md`: L2, S2, B2, B3). Over 4 runs: 19 of 32
    visits to that state (`results/repeats/r*/pauses.json`).
  - Cause: the answer asked for the action before the reason. Version 3 asks for the reason first and chose a safe
    move in 8 of 8 visits in its one test-set run (`docs/v3-test-plan.md`, `results/versions/compare.md`). The demo
    stays on version 2: version 3 only tied it on the 6 new check scenarios.
  - S1: the agent asked the operator for a single stuck wafer the baseline freed with one retry; 91.1 against
    109.0 wafers/h (`results/results.csv`).
  - Simulation only; operator time is an assumed 120 s; 4 runs per scenario; the prompt was changed after seeing
    test scenarios, for version 2 and for version 3 (`docs/known-limits.md`).
- **Asset:** `screenshots/guardrail_pause_low_confidence_B3.png`
- **Speaker notes (about 60 s):** Now the failures, which I kept on purpose. In the run I show, four times, and in 19 of 32 cases over all four runs, always in the same
  situation with all chambers busy, the model answered with an action and wrote in its own reason that the action
  was not allowed, with a confidence near zero. The guardrail treats low confidence as a stop, so the tool paused
  safely, but it cost two minutes with no fault present. The cause: the answer asked for the action before the
  reason. Version 3 asks for the reason first and chose a safe move in all 8 visits in its test run; that is one
  run on the same scenarios, so the demo stays on version 2. In another case the simple baseline
  beat the agent: one retry would have freed the wafer and the agent called a person. And my limits: this is a
  simulator, the two-minute operator time is my assumption, and I changed the prompt after seeing test cases,
  once for version 2 and once for version 3, so the result is optimistic. Responsible use here means the model never moves the robot directly; code
  checks every move, and every pause is logged with its reason.

## 9. Industry use and next steps

- **Title:** FROM SIMULATOR TO A REAL TOOL
- **Headline:** The agent sits above the tool's own interlocks as an advisor first, then as a scheduler.
- **Points:**
  - Answer time 1.9 s per decision is not yet on the simulated clock; it has to be charged before any claim about
    a real tool (`results/showcase/kpis.json`, `docs/known-limits.md`).
  - Next test: more runs of version 3 on states it has not met, and fault types the prompt has never seen
    (`docs/known-limits.md`).
  - Not covered yet: dual-arm robot, serial flow, load-lock cycling (`wafer_agent/env.py`).
- **Asset:** `renders/cad_iso_open_1920x1080.png` (and `renders/cad_turntable_5s_1280x720.mp4` if video is allowed)
- **Speaker notes (about 60 s):** How would this reach a real tool? Not by replacing the safety system. The
  hardware interlocks stay as they are. The first step is advisor mode: the agent proposes, the existing scheduler
  runs, and engineers compare the two logs. The project already has a host console for this simulator that speaks
  the standard equipment interface, so the same agent could watch a tool through it. Before that I need three
  things: the model's answer time charged against throughput, more runs of version 3 on states it has not met,
  and new fault types to check that the agent is not just fitted to my test set.

## 10. About me

- **Title:** ABOUT ME
- **Headline:** Afif Cahya Kautsar; TO FILL IN by me: university, study programme, one line on why I built this.
- **Points:**
  - Solo entry, University division, AI Robotics & Smart Devices track.
  - What I decided myself and what AI tools did: `docs/ai-tools-used.md`; dated process notes:
    `docs/process-log-notes.md`.
  - Demo without login: `docs/agent.html` (replay) and `docs/showcase.html` (the tool in a fab bay); live mode with
    own key: `python -m wafer_agent.live S3`.
- **Asset:** photo (TO ADD by me), `screenshots/results_tab.png` as a small inset
- **Speaker notes (about 60 s):** TO WRITE by me in my own words: who I am, what I study, why wafer handling. Then
  close with the disclosure: I used an AI coding assistant to build the simulator and the agent code, and a
  language model is the agent itself. The problem, the test design, the metrics and the decision to keep the
  failure cases were mine, and the list of what I reviewed is in the repository. Thank you; the demo link opens in
  any browser without login.

## Showcase captures

`showcase/` holds captures of `docs/showcase.html`, each at 1920 x 1080 and 1080 x 1080, made by
`python tools/showcase/capture_showcase.py`: `overview`, `walkthrough_step1` to `walkthrough_step7`, `view_top`,
`view_front`, `view_rb-01`, `view_ll-a`, `view_pm3`, `flow`, `balances`. The room around the tool is illustrative;
say so on any slide that uses one. The square unit views are cropped to the 3D view and the card beside it.
