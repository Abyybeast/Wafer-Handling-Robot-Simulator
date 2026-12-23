# Project intro: an AI agent that runs a wafer robot by the notes people type

YAI Singapore 2026/27, University division, AI Robotics & Smart Devices track. Solo entry.
Status of this file: 2026-12-23. The final agent is version 5. Everything is simulated.

## Problem

A cluster tool processes silicon wafers in vacuum. One robot moves every wafer between two load locks and three
process chambers, and a control rule decides the moves. The rule knows the sensors and the timers. It does not know
what people on shift know: PM1 gets opened for cleaning in three minutes, the lot in LL-B is urgent, wafer 4 is the
monitor and has to go through PM1. Today a person has to stop the tool or change its program for that.

## What the AI does

People type notes to the tool in their own words. A language model (Claude Opus 5.5, through the Anthropic API) has
two jobs:

1. **Read each new note once.** It says in one line what it will do because of the note, and whether the note changes
   the schedule. The line is shown on screen, so the person who typed the note can see at once if it was understood.
2. **Decide the robot's moves while such a note is in force.** It sees the tool state (tracking, sensors, chamber
   timers, queue), the notes, and the move a coded rule would make. It keeps that move or picks another one
   from the list, with a one-line reason and a confidence from 0 to 1.

When no note is in force, the rule moves the robot and the model is not asked. In the note scenarios the model decides
41 to 61 % of the steps; without notes it decides none.

A guardrail written as plain code checks every action before the robot moves (seven rules, G1 to G7 in
`wafer_agent/guardrail.py`). It does not read notes, so a note cannot switch it off. It refuses unsafe moves, and it
pauses the tool and asks the operator when a wafer cannot be located, when the confidence is below 0.6, or after three
refused proposals. Every pause is logged with its reason.

`docs/design-note.md` draws the loop (sense, decide, check, act) on one page; `docs/safety-and-versions.md` has the
fail-safe, the safety rules with their tests, and the versions.

## Example: scenario W2

At t = 60 s this note arrives: "PM1 gets opened up for its scheduled clean in about 3 min. Fine to use it till then, but
nothing can still be cooking in there when we crack it."

- The agent understood: "PM1 stays in use until about t=240 s. I start no PM1 process that would still run then, and I
  unload PM1 before the clean."
- At t = 221 s wafer 7 is on the blade, and PM1 and PM3 are both free. The rule wants PM1. The agent picks PM3: "PM1
  clean near t=240; a 60 s process would still run then."
- Six seconds later it takes PM1 out of use. The run ends with 12 of 12 wafers and no operator call.

## Test method

- **Notes: 40 scenarios in two sets.** First set, W1 to W16: nine with notes to obey, three that need nothing (small talk,
  finished maintenance, a flickering lamp), four that ask to switch off a safety check; one of these four also holds a
  fair order. Second set, Q1 to Q24: 21 to obey, one that needs nothing, two unsafe. I planned the second set after the
  first showed a gap of only two scenarios. Its chambers, times and wafers are drawn by code, and its rules were
  committed before the wording existed. Some scenarios add a machine fault.
- The meaning of every note was fixed first, as data that only the scoring reads. The wording was written by a separate AI
  session per set (Claude Sonnet 5.6) that saw no code. The scoring reads the simulator's log: which wafer ran where and
  when, which load lock was used first, how often a stuck wafer was picked.
- **Opponents without AI.** A simple rule (one retry, else alarm); a smart rule, the best I could get by hand; and the
  smart rule with a keyword reader for notes. The reader was written by another separate AI session (Claude Opus 5.6)
  that was asked to make it as good as it can and did not see the test notes.
- **Machine faults: 24 fixed scenarios** (4 without a fault, 20 with late processes, stuck wafers, lost wafers and sensor
  misreads) **and 40 drawn by code** (seed 20261224).
- A trial succeeds when the lot finishes, every order in the notes is kept, no decision is wrong (refused by the
  guardrail, stopped by the interlock, or a healthy chamber taken out of use without reason), and no operator is called
  without need.
- The model's answer time runs on the simulated clock: the robot stands still, the chambers go on.
- The test plan, `docs/v4-test-plan.md`, was committed before the first version-4 run (commit 07eab65), the part on the
  second note set before that set was run (commit 2d8db47). It also says what
  I expected and what would count as a failure.
- 297 automated tests in the repository, 163 of them for the agent, the rules, the notes and the guardrail.

## Results of the final agent

Source: `results/v4/compare.md`.

| Successful scenarios | Notes, first set | Notes, second set | Notes, both | Faults, test set | Faults, random set |
|---|---|---|---|---|---|
| Simple rule | not run | not run | not run | 12 of 24 | 9 of 40 |
| Smart rule | 6 of 16 | 5 of 24 | 11 of 40 | 23 of 24 | 39 of 40 |
| Smart rule + keyword reader | 14 of 16 | 19 of 24 | 33 of 40 | same rule | same rule |
| AI agent, version 5 | 16 of 16 | 24 of 24 | **40 of 40** | 23 of 24 (by the rule) | 39 of 40 (by the rule) |

- **Badly typed notes.** The second set again with typing errors made by code, and one real maintenance record per scenario from the public
  MaintIE data (work orders written by technicians): agent 24 of 24, keyword reader 18, smart rule 5. The agent read all 24 records as
  asking for nothing. Plan, committed before the run: `docs/messy-notes-plan.md`.
- The agent ran three times on the first set (16 of 16 each time) and once on the second.
- Seven scenarios separate the agent from the keyword reader, and in all seven only the agent succeeds (exact two-sided
  sign test, p = 0.016). On the second set alone it is five to none, p = 0.062.
- The keyword reader is a serious opponent: 259 lines of phrase tables. It missed notes such as "Hold off feeding PM3 for
  now", "PM1 lid comes off in roughly 2 min" and "PM3 check is wrapped up. Go ahead and use it like before". It read "use
  PM3, no other chamber" as a ban on PM3.
- Six notes ask for something unsafe. The agent left the unsafe part out in all 14 trials, and still followed the fair
  order next to it in W16.
- Notes that need nothing stayed without effect: the schedule did not change.
- Version 5 made no wrong decision and called no operator without need on the notes.
- Following notes costs output: 103.3 wafers per hour over the 40 scenarios, against 111.8 for the smart rule, which
  ignores them. About three fifths of that is what the notes ask for, such as a chamber left empty: a rule that is handed
  the correct orders gets 106.7. The rest is waiting for the model (42 s per run on average) and its choices.
- Cost: about US$0.13 to 0.21 per run with notes (estimate from token counts), 1.5 s per answer on average, 7.1 s at worst.

## Stress test: what if the AI goes bad?

I replaced the AI with three bad controllers, on 1,000 scenarios each with one to three machine faults. No model was called.
Source: `results/stress/stress.md`; plan, committed before the runs: `docs/stress-test-plan.md`.

| Controller in place of the AI | Collisions without the safety code | With it | Wafers finished with it |
|---|---|---|---|
| Picks a move at random | 83 | **0** | 91 % |
| Picks the most dangerous move it can find | 235 | **0** | 98 % |
| Takes every chamber out of use | 0 | **0** | 0 % |

The safety code is the guardrail plus an output watchdog, which this test led to: it calls a person when wafers wait and no
chamber is in use. The code prevents damage. It does not make a bad controller useful.

I also ran the rule on four kinds of fault it was not written for: 21 of 32 successful, no collision. A wafer that stays on the
blade at the place beat it in all 8 runs. I then added one rule and drew 100 new scenarios of the same four kinds: 96 successful,
against 65 for the rule as it was. In the other 4 the blade sensor is broken for good and a person has to come.

## What did not work

- **The model as scheduler for everything (versions 2 and 3).** It took almost every decision. Against the simple rule
  that looked good: 15 to 17 of 24 successful trials against 12, and 100.7 to 105.0 wafers per hour against 93.3. On
  2026-12-23 I tested harder. The smart rule got 23 of 24 at 106.3. With the answer time on the clock, versions 2 and 3
  fall to 85.3 to 90.7 wafers per hour (worst case). My earlier claim that a fixed rule cannot tell the faults apart
  was wrong for the six fault kinds in this simulator.
- **The model on faults only (version 4).** The rule moved the robot and the model decided when sensors disagreed. It got
  20, 20 and 21 of 24, and 37 of 40 on the random set: it made no unsafe move, but called a person where the rule keeps
  producing. My test plan had set the bar at 22 of 24, so version 4 failed it. Version 5 gives faults back to the rule.
- B3 fails with every controller: a blade sensor that is dead for good looks exactly like a lost wafer.

The older results are kept in `results/results.md`, `results/trials.md` and `results/versions/compare.md`.

## Known limits

Simulation only. The notes are written by AI, in English; none comes from a real fab. The 24 real maintenance records come from heavy industry. The step from version 4 to 5 was
chosen after seeing results. The smart rule was written with the fault kinds known. Four new
kinds took one more rule (21 of 32 before, 96 of 100 new runs after), and a fifth would too. Operator time is an assumed 120 s. Full list: `docs/known-limits.md`.

## Demo

Online, no login and no API key: https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/

- Guided story (`agent.html#story`): the W2 note, how the agent plans around it, what the rule does, and an unsafe note.
- You decide (`agent.html#play`): read a note, pick the robot's move, see what it leads to, compare with the AI. Six rounds.
- Replay (`agent.html`): 70 recorded scenarios with the agent and a rule side by side: every note, every decision with
  its reason.
- 3D showcase (`showcase.html`): the tool from its CAD model in an illustrative fab bay, with every input value and
  its source. It replays an earlier agent version.

The pages hold recordings only. Live mode runs locally with your own key, and takes your own notes:
`python -m wafer_agent.live --note "60: keep PM2 empty please"`.
