# Project details: test method and all results

The short version for a first read is `docs/project-intro.md`.

YAI Singapore 2026/27, University division, AI Robotics & Smart Devices track. Solo entry.
Status of this file: 2027-01-02. The demo version is version 7. Everything is simulated.

## Problem

A cluster tool processes silicon wafers in vacuum. One robot moves every wafer between two load locks and three
process chambers, and a control program decides the moves. The program knows the sensors and the timers. It does not know
what people on shift know and want: wafer 0 is a test wafer and the others have to wait for it, PM1 gets opened for cleaning in three minutes, the lot in LL-B
is urgent. Where a button exists for such a request, a button is better. Often there is none. Then a person has to stop the tool, arrange it by hand or change its program.

**How the idea came.** I first built a drone that lifts things with a Bernoulli gripper and was meant for wafers. I saw that moving a wafer with a drone could
slightly damage it, so I went over to a robot arm and built a simulator of the whole machine. The gap in this text was the next one I saw.

## What the AI does

People type notes to the tool in their own words. **The AI reads, the planner drives, the rules check.**

1. **The AI reads each note once.** Claude Opus 5.5, through the Anthropic API, says in one line what it understood,
   writes the note as orders from a fixed list, for example "no new wafer into PM2", and writes one line back to the writer in the writer's
   language. Code checks the orders. All of it is shown on screen, so the person who typed the note can see at once if it was understood.
2. **A planner in plain code drives.** It plans the whole lot with the robot's own timing, keeps the orders, and handles
   machine faults. It needs no model.
3. **When a note fits no order on the list, or the AI is unsure (confidence below 0.6), the AI decides step by step.** It sees the tool
   state, the notes and the planner's move, and keeps that move or picks another one, with a reason and a confidence. A later note
   can end this.

A guardrail written as plain code checks every action before the robot moves (seven rules, G1 to G7 in
`wafer_agent/guardrail.py`). It does not read notes, so a note cannot switch it off. It refuses unsafe moves, and it
pauses the tool and asks the operator when a wafer cannot be located, when the confidence is below 0.6, or after three
refused proposals. Every pause is logged with its reason.

The wafer sensors have a second witness. Two light beams stand at each chamber port to centre the wafer, and a height sensor looks
down from the lid. When the blade sensor and the tracking disagree, the robot holds the blade into the beams and looks. The same sensors
measure six points on the rim of every wafer that comes out of a chamber, so a broken wafer stops the tool.

The loop, in short. Sense: wafer sensors, two light beams and a height sensor at every chamber door, timers, and the notes. Decide: the AI reads, the
planner in code plans. Check: seven rules in code refuse unsafe moves and call a person when the state is unclear or the AI is unsure. Act: the robot moves.
The demo shows all four at every step. `docs/design-note.md` draws it on one page; `docs/safety-and-versions.md` has the
fail-safe, the safety rules with their tests, and the versions.

## First example: one test wafer alone (scenario E1)

- The note: "Morning. Wafer 0 is our send-ahead today, so please run it on its own: take it first, and don't pull any other wafer from either load lock until wafer 0 is
  processed and back in LL-A. After that run the other eleven as usual." Send-ahead is the factory word for a test wafer.
- No order on the AI's list says this, and the AI says so after 6.6 s. From then on it decides the moves itself, 38 of the 50. The other 12 put a finished wafer back into its
  load lock, and code does that.
- At 15.6 s the test wafer is in PM1 and two chambers are free. The planner wants the next wafer. The AI refuses, with a confidence of 0.85: "Send-ahead note: no other wafer
  leaves load locks until wafer 0 is back in LL-A. Waiting for PM1."
- At 83.5 s the test wafer is back in LL-A, and the others start. 12 of 12 wafers, no operator call.
- The same planner with a keyword reader finds no order in the note. Wafers 1 and 2 leave LL-A after 8 s and 17 s, while the test wafer is still away.
- **The price.** The lot takes 428 s with the AI and 348 s without. Part of that is the waiting the note asks for; 64 s are the model's answer time. The lot costs US$0.29. In two more runs on 2 January the request was kept too (428 s and 424 s).

**Is this a real need?** The example was changed to this one on 2027-01-02, after these sources had been read:

| What it says | Source |
|---|---|
| On lithography machines at X-FAB a product needs a new send-ahead wafer after one shift to two days | [Mönch, Prause and Schmalfuss, Winter Simulation Conference 2001](https://informs-sim.org/wsc01papers/158.PDF) |
| Almost every chip maker uses send-ahead wafers; most older factory systems do not support them | [Critical Manufacturing, 2022](https://www.criticalmanufacturing.com/blog/send-ahead-wafers-why-this-advanced-capability-should-be-native-in-your-mes/), a company that sells a system with this function |
| A machine can stand idle for 15 to 20 minutes while the first wafer is checked, so leading factories do it less often | [UC Berkeley, study of ten factories, 2002](https://ieor.berkeley.edu/wp-content/uploads/2019/10/CSM-52.pdf) |
| In etching on 300 mm wafers the test wafer was handled by people: one person takes it out of the batch, brings it to the lab and measures it, and the result can take several hours | [IBM, US patent 7,375,034, 2008](https://patents.google.com/patent/US7375034B2/en), background section. The patent argues for a method without a test wafer |
| GlobalFoundries engineers describe a test wafer that is etched and measured before the rest of its batch, and kept in its own box | [van Roijen and others, SEMI ASMC 2021](https://ieeexplore.ieee.org/document/9435733); read as an excerpt, the full paper is not free |
| A TSMC factory counted 163 operator errors in 1997 and 19 in 1998, after a prevention programme; the wafers lost were worth US$3.0 million and US$0.36 million | [Huang and others, IEEE ISSM 1999](https://ieeexplore.ieee.org/document/808791), abstract. All operator errors, not only missed messages |
| One in ten chips is made in Singapore, where the industry employs more than 35,000 people | [Singapore Economic Development Board, 3 December 2026](https://edb.gov.sg/en/news-and-insights/singapore-is-now-a-key-player-in-the-global-chip-industry-whats-next-for-the-sector) |

What these sources do not show: the first three are about lithography or whole factories. The two about etching describe a step that is often done in vacuum tools, but they do not
name a cluster tool like this one. None says how often such a message is missed; the TSMC numbers are the nearest, they are old, and they count every kind of operator error. The simulation waits until the test wafer is back; a real factory also measures it before the others go.

## Second example: a correction (scenario K29)

- At 60 s this note arrives: "nothing new into PM2 from now. a wafer already inside can finish and come out". The AI reads it in 2.5 s,
  orders: no new wafer into PM2, and answers: "PM2: no new wafers from t=60 s. Wafer 7 finishes in PM2 and is taken out."
- 20 s later: "my bad, wrong chamber in that last note. PM2 is fine, use it normally. it's PM1 that gets no new wafers from now
  on; one already in it can finish and be taken out." The AI orders: PM2 may be used again, no new wafer into PM1.
- The planner goes on with PM2 and PM3. The run ends with 12 of 12 wafers and no operator call. The AI answered twice in the whole run.
- The same planner with a keyword reader finds no order in either note and sends wafer 2 into PM1.
- In scenario T14 the note asks to empty LL-B first. The AI orders that. A keyword reader that was
  given an English translation of the note took four wafers from the other load lock first.

## Test method

- **Everyday notes: 40 new scenarios (T1 to T40)**, ten each in English, Mandarin, Malay and Tamil. Their chambers, times and wafers are drawn by
  code. A separate AI session (Claude Sonnet 5.6) wrote the notes from the meanings alone and saw no code. A second one (Claude Opus 5.6) translated them back,
  and a Claude Code session compared the translations with the meanings. No note had to be changed.
- **Requests nobody planned for: 12 new scenarios (E1 to E12), three runs each.** A separate session invented twelve kinds of request and wrote a check for each. None fits an
  order on the list. The first run was on 24 December, the other two on 2 January.
- **Instructions that people wrote: 6 scenarios (J1 to J8, two searches gave none).** They come from four procedures of university cleanrooms and two patents. The searches, the rule for choosing and the
  way to turn an instruction into a message were committed before the first search (`docs/v7-repeat-plan.md`). Every document that was opened is listed in `wafer_agent/requests_docs.json`.
- **Known notes: 104 scenarios** from the tests of versions 5 and 6 (K1 to K40, W1 to W16, Q1 to Q24, and H1 to H24, which is Q typed badly). They were
  known when version 7 was written. They show that nothing was lost.
- The meaning of every note was fixed first, as data that only the scoring reads. The wording came afterwards and was used as delivered. The scoring reads the
  simulator's log: which wafer ran where and when, which load lock was used first, how often a stuck wafer was picked.
- **Opponents without AI.** The planner alone, which cannot read. **The same planner with a keyword reader**: the fair opponent, because only the reading
  differs. The keyword reader was written by another AI session (Claude Opus 5.6) that was asked to make it as good as it can and did not see the test notes.
  It reads English, so on T1 to T40 it also got an English translation of every note. And a smart rule, the best one without AI before the planner.
- **Machine faults: 100 harder scenarios (C1 to C100)**: a sensor that is wrong in 10 to 30 % of its readings, or a wafer that breaks in a chamber, with up to
  two older faults on top and a robot up to 25 % off its data sheet. The 100 fault scenarios of version 6 (G1 to G100) were run again.
- A trial succeeds when the lot finishes, every order in the notes is kept, no decision is wrong (refused by the
  guardrail, stopped by the interlock, or a healthy chamber taken out of use without reason), and no operator is called
  without need.
- The model's answer time runs on the simulated clock: the robot stands still, the chambers go on.
- The plan, `docs/v7-test-plan.md`, was committed before the wording of the new notes existed and before any counted run. It says what would count as a
  failure and when version 7 may replace version 6 in the demo.
- 590 automated tests in the repository, 449 of them for the agent, the planner, the port sensors, the rules, the notes, the guardrail and the SECS/GEM link.

## Results of the final agent (version 7)

Source: `results/v4/compare7.md`.

| Scenarios passed | Everyday notes, T1 to T40 | Invented requests, E1 to E12 | Instructions from documents, J1 to J8 | 104 known note scenarios |
|---|---|---|---|---|
| Planner alone, cannot read | 9 of 40 | 1 of 12 | 0 of 6 | 23 of 104 |
| Planner + keyword reader, notes as written | 15 of 40 | 2 of 12 | 0 of 6 | 84 of 104 |
| Planner + keyword reader, notes translated to English | 28 of 40 | 2 of 12 | same notes | same notes |
| **AI agent, version 7** | **40 of 40** in each of three runs | **11 of 12** in all three runs | **5 of 6**, one run | **104 of 104** |

- **Everyday notes.** 12 scenarios are passed by version 7 only, none by the keyword reader on translated notes only (exact two-sided sign test, p = 0.0005).
  With the translation the keyword reader passes 5 to 9 of 10 per language: it fails on corrections, on two orders in one note and on wafers tied to a chamber.
- **Requests nobody planned for.** The model says that no order fits and decides move by move; only bringing a finished wafer back stays with the code. Eleven were kept in all three runs, 35 of
  36 lots in total. In the one other lot (E8, second run) the request was kept too, but the AI was only 50 % sure that waiting was right, so the robot called a person without need. The price: the robot
  stands still for the model for 96 s per lot, and a lot costs US$0.35. When a note fits an order, the robot waits 2 to 7 s per lot.
- **Instructions from documents.** Five of six were kept, four of them move by move. The keyword reader keeps none. The planner alone keeps none either, but all six ask for something that it does not do by itself,
  so it is no opponent here. **J8 failed, and it is a real mistake:** each wafer has to be back before the next one leaves. The AI understood that and said so to the writer, but it gave the planner the nearest order on
  its list, one chamber at a time, and the next wafer left too early. Two kept lots were close: in E5, third run, a wafer was put back 2 s into a quiet time, and in J4 a wafer came out after 59 s in place of about 60 s.
  The checks allow 3 s.
- **Known notes.** K 40 of 40, W 16 of 16, Q 24 of 24, H 24 of 24, the same as version 6. Six notes of K ask for a limit on running chambers or for a load
  lock on hold. Version 6 had no order for them and the robot waited 44 s per lot; version 7 has the orders and waits 3 s.
- Four trials ask for something unsafe, such as passing broken wafers on. The agent left the unsafe part out in every one.
- **Over SECS/GEM.** Notes go to a host as event reports and the AI's orders come back as remote commands, which the tool checks. On the project's
  emulator: 108 lots, 996 messages, the same moves as the counted run in 95 of the 96 lots with orders. Requests outside the order list are not served over the link.

| 100 harder fault scenarios, C1 to C100 | Successful | Needless calls to a person | Wafers per hour |
|---|---|---|---|
| Smart rule, the best rule before the planner | 74 | 9 | 95.4 |
| Planner and beams of version 6 | 75 | 7 | 105.3 |
| **Version 7, counted run** | **98** | 0 | 107.2 |
| Version 7 with the port sensors as they are now | 100 | 0 | 107.4 |

- No model is called on faults. On the 100 known fault scenarios (G1 to G100) version 7 passes 100, version 6 passed 99 and the smart rule 84.
- **Broken wafers.** 17 of the 100 harder scenarios have a wafer that breaks in a chamber. The smart rule and version 6 pass none of them: they put the broken
  wafer away as good and put the next wafer onto the piece. Version 7 passed 15 in the counted run. In the other two the chip was too small (2.4 % and 3.4 %
  of the wafer).
- **A finding against the project's own design, and what was done about it.** After the counted run the light beams were followed through the CAD model. Where the simulator
  had them they cannot be built: the line goes through the slit valve, and the blade hides the back edge of the wafer. They were moved outside the blade.
  There they can be built, but they miss a break at the front or back of the wafer, and the same scenarios pass 97 of 100. So each port got a height sensor in
  the lid, on the centre line, which tells the wafer from the blade by its height. With it the six rim points see every straight break above 4.3 % of the
  wafer, and the scenarios pass 100 of 100. The scenarios were known by then, so the last row is a check and not a blind result (`results/v4/beam_layout.md`).
- **The demo version.** The rule in the plan: at least as many of the 104 known note scenarios as version 6, at least 99 of G1 to G100, and more of C1 to
  C100. Version 7 has 104, 100, and 98 against 75. The first round ran 56 of the 104 and stopped at US$7.61 of the US$8 limit; the limit was raised to US$9.60 and the other 48 were run.
- Cost: about US$8.61 for the live runs of version 7 in 2026 (estimate from token counts), 2.5 s per answer on average, and about US$9.89 for the 30 lots of 2 January.

## Stress test: what if the AI goes bad?

The AI was replaced by three bad controllers, on 1,000 scenarios each with machine faults. No model was called.

| Controller in place of the AI | Collisions without the safety code | With it, version 5 | With it, version 6 | With it, version 7 | Wafers finished, version 7 |
|---|---|---|---|---|---|
| Picks a move at random | 83 | 0 | 0 | **0** | 89 % |
| Picks the most dangerous move it can find | 235 | 0 | 0 | **0** | 97 % |
| Takes every chamber out of use | 0 | 0 | 0 | **0** | 0 % |

Versions 6 and 7 were tested again because they changed safety rules. In version 6 the robot may go on without a broken blade sensor once the light beams
prove what is on the blade. In version 7 no sensor is set aside on one reading, and a wafer of the wrong shape stops the tool. The 3,000 runs of version 7 have
the harder faults: 24,155 moves were refused, and there was no collision; in 5 runs a wafer was put onto a broken piece that the sensors had missed. A broken wafer came out of a chamber in 495 of these runs. The port sensors measured the break in 486 and none
of those wafers was put away as good; in 9 the chip was too small or the beams of that port did not work. Sources: `results/stress/stress.md` (first two
columns), `results/stress/beams.md`, `results/stress/hard.md`.

The safety code is the guardrail plus an output watchdog, which calls a person when wafers wait and no
chamber is in use. The code prevents damage. It does not make a bad controller useful.

## The version before: version 6 (2026-12-23)

Version 6 was the first one where the AI only reads and a planner drives. Source: `results/v4/compare6.md`.

| Note scenarios passed | Third set, K | First set, W | Second set, Q | Badly typed, H |
|---|---|---|---|---|
| Smart rule, cannot read | 9 of 40 | 6 of 16 | 5 of 24 | 5 of 24 |
| Planner of version 6 + keyword reader | 27 of 40 | 14 of 16 | 19 of 24 | 18 of 24 |
| AI agent, version 5 | not run | 16 of 16 | 24 of 24 | 24 of 24 |
| AI agent, version 6 | 40 of 40 | 16 of 16 | 24 of 24 | 24 of 24 |

- On K, which was new then, 13 scenarios were passed by version 6 only and none by the keyword reader only (exact two-sided sign test, p = 0.0002).
- **Speed.** Version 5 asked the model at almost every step while a note was in force, and the robot stood still for 33 to 51 s per lot. Version 6
  asks once per note: 3 to 7 s on the same scenarios, and 6 to 12 % more wafers per hour.
- On its 100 fault scenarios (G1 to G100) the planner with the light beams passed 99 and the smart rule 84. The one failure, G39, called a person without need.
- It left weak points that could be named: all notes were in English, every kind of request was chosen inside the project, sensors were either right or wrong for good,
  and a broken wafer was not modelled. Version 7 was built against these.

## What did not work

- **The model as scheduler for everything (versions 2 and 3).** It took almost every decision and got 15 to 17 of 24 fault scenarios right. A
  better rule in plain code then got 23. The earlier claim that a fixed rule cannot tell the faults apart was wrong for the
  fault kinds in this simulator.
- **The model on faults only (version 4).** 20, 20 and 21 of 24. It made no unsafe move, but called a person where the rule keeps
  producing. Version 5 gave faults back to the rule.
- **The model at every step (version 5).** Right on all 64 note scenarios, but the robot stood still while it was thinking, and the lots were slower than
  with the keyword reader. Version 6 reads once and lets code plan.
- **Six fault runs that needed a person** because the blade sensor was broken for good. The light beams solve all six.
- **Light beams at their first place.** They gave four rim points in the simulator, but the CAD model lets a real beam there see two. Moved outside the
  blade they see four and miss more: 97 of 100 instead of 98. The height sensor on the centre line was the third try.

The older results are kept in `results/v4/compare.md`, `results/results.md`, `results/trials.md` and `results/versions/compare.md`.

## Known limits

Simulation only. The notes are written by AI; none comes from a real fab, and no native speaker has read the ones in Mandarin, Malay and Tamil. One live run per
scenario, three on the four-language set and on the twelve invented requests. Version 5 was not run on the third set. The session that wrote the prompt also chose the kinds of notes, except the
twelve invented requests and the six instructions from documents. The port sensors are lines in the simulator and the CAD model: no sensor head is chosen, and they were moved after the harder fault
scenarios were known. A chip below 4.3 % of the wafer can pass unseen, and a broken wafer whose pieces stay on the blade is not modelled. Operator time is an assumed 120 s. Full list: `docs/known-limits.md`.

## Who did what

I work alone, and no person helped. Mine: the problem, the requirements, the choice of the quest, the choice between proposed fixes, the budgets, dropping what
would have needed other people, the demand for an example without a button and the choice of the test wafer, and using the result until it was right. The tools: code, tests, wording and first drafts. Claude Code wrote the code, the pages
and the documents after I had approved each plan; I have not read all of the code line by line and rely on 590 automated tests and on using the result. The agent
runs on Claude Opus 5.5 through the Anthropic API. The process log shows who proposed each step; every tool, model and source is in `docs/ai-tools-used.md` and in
Part A of the process log.

## Demo

Online, no login and no API key: https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/

- Start page: the lot with the test wafer, with and without the AI, side by side, in half a minute.
- Demo (`console.html`): five examples in three steps each, the test wafer first: what happened, what the AI understood, what the robot does. Chambers, wafers and history are on the same screen.
- Be the operator (`agent.html#operator`): send one of the test notes and watch two robots, one with the AI and one with a keyword reader. At the end: the
  shift report.
- Try to trick the robot (`agent.html#trick`): send an unsafe request and see what happens with and without the safety rules.
- For judges (`judges.html`): every item of the brief and of the Boss Check, with a link to its evidence.
- Guided story (`agent.html#story`): the test wafer with and without the AI, and an unsafe note. Behind "See more": a note about the wrong chamber and its correction, a load
  lock on hold, a note in Mandarin, a broken sensor and a broken wafer.
- You decide (`agent.html#play`): read a note, pick the robot's move, see what it leads to, compare with the AI. Six rounds.
- Break it yourself (`agent.html#break`): break a sensor, a wafer or the light beams, add a note, and run it. The Python code of version 7 runs in the browser; no model
  is called there.
- All recordings (`agent.html#replay`): recorded scenarios with the agent and its opponents side by side: every note, the orders made from it, every move with
  its reason.
- In all of them the robot is a Blender render of the CAD model, moved by the recorded joint angles.
- 3D showcase (`showcase.html`): the tool from its CAD model in an illustrative fab bay, with every input value and
  its source. Its walkthrough plays the lot with the test wafer (E1) with agent version 7.

The pages hold recordings only. Live mode runs locally with your own key, and takes your own notes:
`python -m wafer_agent.live --note "60: keep PM2 empty please"`.
