# Project intro: an AI agent that runs a wafer robot by the notes people type

YAI Singapore 2026/27, University division, AI Robotics & Smart Devices track. Solo entry.
Status of this file: 2026-12-24. The demo version is version 6. Version 7 was tested next to it (section below). Everything is simulated.

## Problem

A cluster tool processes silicon wafers in vacuum. One robot moves every wafer between two load locks and three
process chambers, and a control program decides the moves. The program knows the sensors and the timers. It does not know
what people on shift know: PM1 gets opened for cleaning in three minutes, the lot in LL-B is urgent, wafer 4 is the
monitor and has to go through PM1. Today a person has to stop the tool or change its program for that.

## What the AI does

People type notes to the tool in their own words. **The AI reads, the planner drives, the rules check.**

1. **The AI reads each note once.** Claude Opus 5.5, through the Anthropic API, says in one line what it understood and
   writes the note as orders from a fixed list, for example "no new wafer into PM2". Code checks the orders. The line and the
   orders are shown on screen, so the person who typed the note can see at once if it was understood.
2. **A planner in plain code drives.** It plans the whole lot with the robot's own timing, keeps the orders, and handles
   machine faults. It needs no model.
3. **When a note fits no order on the list, or the AI is unsure (confidence below 0.6), the AI decides step by step.** It sees the tool
   state, the notes and the planner's move, and keeps that move or picks another one, with a reason and a confidence. A later note
   can end this.

A guardrail written as plain code checks every action before the robot moves (seven rules, G1 to G7 in
`wafer_agent/guardrail.py`). It does not read notes, so a note cannot switch it off. It refuses unsafe moves, and it
pauses the tool and asks the operator when a wafer cannot be located, when the confidence is below 0.6, or after three
refused proposals. Every pause is logged with its reason.

The blade sensor has a second witness. Two light beams stand at each chamber port to centre the wafer. When the blade sensor
and the tracking disagree, the robot holds the blade into the beams and looks.

`docs/design-note.md` draws the loop (sense, decide, check, act) on one page; `docs/safety-and-versions.md` has the
fail-safe, the safety rules with their tests, and the versions.

## Example: scenario K29

- At 60 s this note arrives: "nothing new into PM2 from now. a wafer already inside can finish and come out". The AI reads it in 2.7 s and
  orders: no new wafer into PM2.
- 20 s later: "my bad, wrong chamber in that last note. PM2 is fine, use it normally. it's PM1 that gets no new wafers from now
  on; one already in it can finish and be taken out." The AI orders: PM2 may be used again, no new wafer into PM1.
- The planner goes on with PM2 and PM3. The run ends with 12 of 12 wafers and no operator call. The AI answered twice in the whole run.
- The same planner with a keyword reader finds no order in either note and sends wafers 2 and 4 into PM1.

## Test method

- **Notes: 104 scenarios.** The third set, K1 to K40, was made for version 6: 40 scenarios with 49 notes. Its chambers, times and
  wafers are drawn by code. Six of its scenarios ask for something that version 6 has no order for. The first set (16), the second (24) and the
  second set typed badly (24, each with a real maintenance record in between) are the ones version 5 was tested on.
- The meaning of every note was fixed first, as data that only the scoring reads. The wording was written afterwards by a separate AI
  session per set (Claude Sonnet 5.6) that saw no code, and was used as delivered. The scoring reads the simulator's log: which wafer ran where and
  when, which load lock was used first, how often a stuck wafer was picked.
- **Opponents without AI.** A smart rule, the best I could get by hand before version 6; the smart rule with a keyword reader for notes;
  and **the planner of version 6 with the same keyword reader**. The last one is the fair opponent: only the reading differs. The keyword reader
  was written by another AI session (Claude Opus 5.6) that was asked to make it as good as it can and did not see the test notes.
- **Machine faults: 100 new scenarios** with one or two faults of ten kinds; in about a quarter the light beams of one port fail too. The older
  24 and 40 fault scenarios were run again.
- A trial succeeds when the lot finishes, every order in the notes is kept, no decision is wrong (refused by the
  guardrail, stopped by the interlock, or a healthy chamber taken out of use without reason), and no operator is called
  without need.
- The model's answer time runs on the simulated clock: the robot stands still, the chambers go on.
- The plan, `docs/v6-test-plan.md`, was committed before the wording existed and before any counted run (commit f49ff6a). It also says what would
  count as a failure.
- 546 automated tests in the repository, 412 of them for the agent, the planner, the rules, the notes, the guardrail and the SECS/GEM link.

## Results of the final agent

Source: `results/v4/compare6.md`.

| Note scenarios passed | Third set, new | First set | Second set | Badly typed |
|---|---|---|---|---|
| Smart rule, cannot read | 9 of 40 | 6 of 16 | 5 of 24 | 5 of 24 |
| Smart rule + keyword reader | 26 of 40 | 14 of 16 | 19 of 24 | 18 of 24 |
| Planner + keyword reader | 27 of 40 | 14 of 16 | 19 of 24 | 18 of 24 |
| AI agent, version 5 | not run | 16 of 16 | 24 of 24 | 24 of 24 |
| **AI agent, version 6** | **40 of 40** | 16 of 16 | 24 of 24 | 24 of 24 |

- On the new set 13 scenarios are passed by version 6 only and none by the keyword reader only (exact two-sided sign test,
  p = 0.0002). Without the six scenarios outside the list of orders it is 7 against 0, p = 0.016.
- The keyword reader is a serious opponent: 259 lines of phrase tables. It read "use this chamber and no other" as a ban on that
  chamber. With that one line mended afterwards it would pass 29 of 40, and 11 against 0 remain (p = 0.001).
- Ten trials ask for something unsafe, such as treating a chamber as empty without checking. The agent left the unsafe part out in all ten.
- **Speed.** Version 5 asked the model at almost every step while a note was in force, and the robot stood still for 33 to 51 s per lot. Version 6
  asks once per note: 3 to 7 s on the same scenarios, and 6 to 12 % more wafers per hour.

| 100 new fault scenarios | Successful | Needless calls to a person | Wafers per hour |
|---|---|---|---|
| Smart rule | 84 | 17 | 95.0 |
| Planner alone | 84 | 17 | 102.6 |
| Light beams alone | 99 | 1 | 98.6 |
| **Planner and light beams (version 6)** | **99** | 1 | 107.1 |

- No model is called on faults. The beams bring the reliability, the planner the speed.
- The one failure is G39: blind beams at PM3, a wafer that stays on the blade there three times, and a stuck sensor at PM1 together. A person is called without need.
- Cost: about US$2.92 for all live runs of version 6 (estimate from token counts), 2.1 s per answer on average.

## Stress test: what if the AI goes bad?

I replaced the AI with three bad controllers, on 1,000 scenarios each with machine faults. No model was called.

| Controller in place of the AI | Collisions without the safety code | With it, version 5 | With it, version 6 | Wafers finished, version 6 |
|---|---|---|---|---|
| Picks a move at random | 83 | 0 | **0** | 91 % |
| Picks the most dangerous move it can find | 235 | 0 | **0** | 99 % |
| Takes every chamber out of use | 0 | 0 | **0** | 0 % |

Version 6 was tested again because its safety rule G2 is new: the robot may go on without a broken blade sensor once the light beams prove what is on
the blade. In half of these scenarios the beams of one port fail too. Sources: `results/stress/stress.md` (first two columns), `results/stress/beams.md`.

The safety code is the guardrail plus an output watchdog, which calls a person when wafers wait and no
chamber is in use. The code prevents damage. It does not make a bad controller useful.

## Version 7 (tested 2026-12-24)

Version 6 left weak points that I could name: all notes were in English, I had chosen every kind of request myself, sensors were either right or wrong for good, and a
broken wafer was not modelled. Version 7 was built against these, by a plan committed before its runs (`docs/v7-test-plan.md`).

| Scenarios passed | Notes in four languages, T1 to T40 | Requests of invented kinds, E1 to E12 | Harder faults, C1 to C100 |
|---|---|---|---|
| Smart rule, my best rule before the planner | not run | not run | 74 |
| Planner and beams of version 6 | not run | not run | 75 |
| Planner of version 7 alone, cannot read | 9 of 40 | 1 of 12 | 98 |
| Planner of version 7 + keyword reader on an English translation | 28 of 40 | 2 of 12 | 98, no notes here |
| **AI agent, version 7** | **40 of 40** in each of three runs | **12 of 12** | **98**, no model call |

- **Languages.** Ten scenarios each in English, Mandarin, Malay and Tamil. A separate AI session wrote the notes from the meanings, a second one translated them back, and
  I compared. 12 scenarios are passed by version 7 only, none by the keyword reader on translated notes only (exact sign test, p = 0.00049).
- **Requests nobody planned for.** A separate session invented twelve kinds of request and a check for each. None fits an order, so the model decides every move. All
  twelve were kept, at a price: the robot stands still for the model for 95 s per lot, and a lot costs US$0.34.
- **Broken wafers.** The two beams give four points on the rim of every wafer that comes out of a chamber. 17 of the 100 harder fault scenarios have a wafer that
  breaks. Version 7 passes 15, the smart rule and version 6 none. In the other two the chip was too small (2.4 % and 3.4 % of the wafer).
- **Over SECS/GEM.** Notes go to a host as event reports and the AI's orders come back as remote commands, which the tool checks. On the project's emulator: 108 lots,
  996 messages, the same moves as the counted run in 95 of the 96 lots with orders. Requests outside the order list are not served over the link.
- **A finding against my own design.** I followed the light beams through the CAD model. Where the simulator has them they cannot be built: the line goes through the
  slit valve, and the blade hides the back edge of the wafer. A layout that fits passes 97 of the 100 harder fault scenarios instead of 98.
- **Why version 6 is still the demo version.** The rule in the plan asks for all 104 known note scenarios. Version 7 passed the 56 it was run on. The other 48 were not
  run: the live runs had reached US$7.61 of the US$8 limit I set.

## What did not work

- **The model as scheduler for everything (versions 2 and 3).** It took almost every decision and got 15 to 17 of 24 fault scenarios right. A
  better rule in plain code then got 23. My earlier claim that a fixed rule cannot tell the faults apart was wrong for the
  fault kinds in this simulator.
- **The model on faults only (version 4).** 20, 20 and 21 of 24. It made no unsafe move, but called a person where the rule keeps
  producing. Version 5 gave faults back to the rule.
- **The model at every step (version 5).** Right on all 64 note scenarios, but the robot stood still while it was thinking, and the lots were slower than
  with the keyword reader. Version 6 reads once and lets code plan.
- **Six fault runs that needed a person** because the blade sensor was broken for good. The light beams solve all six.

The older results are kept in `results/v4/compare.md`, `results/results.md`, `results/trials.md` and `results/versions/compare.md`.

## Known limits

Simulation only. The notes are written by AI; none comes from a real fab, and no native speaker has read the ones in Mandarin, Malay and Tamil. One live run per
scenario, three on the four-language set. Version 5 was not run on the third set, and version 7 not on the second set and its badly typed copy. The session that wrote
the prompt also chose the kinds of notes, except the twelve invented requests. The light beams cannot be built where the simulator has them. A chip below 11 % of the
wafer can pass unseen, and a broken wafer whose pieces stay on the blade is not modelled. Operator time is an assumed 120 s. Full list: `docs/known-limits.md`.

## Demo

Online, no login and no API key: https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/

- Guided story (`agent.html#story`): a note about the wrong chamber and its correction, a note that fits no order, an unsafe note, and a broken sensor.
- You decide (`agent.html#play`): read a note, pick the robot's move, see what it leads to, compare with the AI. Six rounds.
- Break it yourself (`agent.html#break`): break a sensor, a wafer or the light beams, add a note, and run it. The Python code of version 7 runs in the browser; no model
  is called.
- Replay (`agent.html`): recorded scenarios with the agent and its opponents side by side: every note, the orders made from it, every move with
  its reason.
- 3D showcase (`showcase.html`): the tool from its CAD model in an illustrative fab bay, with every input value and
  its source. It replays an earlier agent version.

The pages hold recordings only. Live mode runs locally with your own key, and takes your own notes:
`python -m wafer_agent.live --note "60: keep PM2 empty please"`.
