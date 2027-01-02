# Known limits

Status: 2027-01-02. The demo version is version 7; it met the rule of `docs/v7-test-plan.md` on that day. Its limits come first. Versions 2 to 6 are older.

## Limits of the demo version (version 7, tested 2026-12-24)

- **It became the demo version in two rounds.** The first round ran 56 of the 104 known note scenarios and stopped at US$7.61 of the US$8 limit. The limit was raised to US$9.60 and the other 48 (Q and H) were run the same day: 104 of 104, as version 6. The older sets were known when version 7 was written, so they show only that nothing
  was lost.
- **No native speaker has read the notes.** The notes in Mandarin, Malay and Tamil were written by one AI model and translated back by another, and a Claude Code session compared the
  translations with the meanings. Nobody who speaks these languages has read the notes or the one-line replies of the model. Real notes have slang, abbreviations and
  typing errors that these do not have.
- **One reply came in the wrong language.** In K40 the note is in English and the model's line back to the writer is in German. A script compared the language of
  each of the 311 recorded notes of version 7 with its reply, and Claude Code read the 34 pairs it flagged; this is the only wrong one. The orders of that reading were right.
- **Almost everything comes from Claude models.** The writer of the notes, the translator, the inventor of the twelve requests and the agent. They may share blind spots. Only the six instructions J1 to J8 were
  written by people.
- **The AI can take an order that says less than the message.** This is its one real mistake on the 18 requests without an order. In J8 (a wafer has to be back before the next one leaves) it understood the
  instruction and said so, but it gave the planner "one chamber at a time". Nothing in the agent compares the order with the message. The reply to the writer sounded right too ("the next wafer starts after the previous one returns"), so the writer
  could not see the mistake in it.
- **The AI can be unsure of a right move, and then the robot stops.** In one of 36 lots (E8, second run) it was right to wait, but its confidence was 0.50, so rule G6 called a person without need.
- **Two kept lots needed the tolerance of the check.** The checks allow 2 to 3 s around a limit; they were written before the first run. In E5, third run, a wafer was put back 2 s into the quiet time. In J4 a
  wafer came out after 59 s, and about 60 s were asked. Without the tolerance, 10 of the 12 requests and 4 of the 6 instructions would be kept.
- **Six instructions from documents are few.** They are procedures for people who run a tool by hand, and patents for engineers. Nobody typed them as a message to a robot, and names and times were changed to
  fit this tool. One failure in six allows a true failure rate of up to 58 % (`docs/v7-repeat-plan.md`).
- **A request of a new kind is slow.** Eleven of the twelve invented requests were kept in each of three live runs, the twelfth in two. The model decides move by move there, and only bringing a finished wafer back stays with the code. The robot stands still for it for
  96 s per lot (58 s to 174 s), with 1,269 answers in 36 lots and US$0.35 per lot. The lots make 97.0 wafers per hour; the planner alone makes 126.0 and breaks eleven of the twelve.
- **A small chip can pass.** The two beams and the height sensor of a port give six points on the rim. They see every straight break that takes off more than 4.3 % of the wafer.
  None of the 17 broken wafers in C1 to C100 is below that, so all 17 are seen. With bad controllers, 9 of 495 broken wafers were not measured: 5 were put away as good,
  and in 5 the next wafer was put onto the piece.
- **The port sensors were changed after the counted runs.** The counted runs had the two beams 440 mm from the robot axis and 100 mm to each side. `cad/beam_sight.json`
  showed that this place cannot be built: the line goes through the slit valve and its gate, and the 256 mm wide blade hides the back edge of the wafer. The beams were
  moved outside the blade (345 mm, 138 mm to each side). On their own they pass 97 of 100 harder fault scenarios instead of 98, because a break at the front or back of
  the wafer lies between their four points. A height sensor in the lid, on the centre line of each port, closes that gap: 100 of 100. The scenarios were known when it
  did this, so 100 of 100 is not a blind test. The counted result stays 98 (`results/v4/beam_layout.md`).
- **Moving the beams made one thing worse.** The beams correct the part of a theta-encoder drift that they see at their own radius. At 345 mm they see less than
  at 440 mm: with 20 mdeg/min of drift and no re-homing, the largest placement error in a lot of 30 wafers is 1.43 mm instead of 1.02 mm. The drift alarm comes at the
  same wafer.
- **The port sensors are lines in a model.** No sensor head is chosen, mounted or tested. The time per reading of the height sensor is an estimate from one data sheet,
  and a polished wafer needs a head made for mirror surfaces. A height sensor that reads wrong is not modelled, and neither is the notch of the wafer.
- **One clear note went step by step.** K40 was read correctly but with a confidence of 0.3, below the floor of 0.6. The lot was decided step by step: 72.6 s of
  standing robot where version 6 needed 2.6 s. The run passed.
- **Over SECS/GEM only orders are carried.** The twelve requests outside the order list are not served over the link (0 of 12 there, 12 of 12 in the first run without it). The instructions J1 to J8 were not tried over it. The
  link ran on the project's own emulator with the recorded answers of the model. No real tool or host is connected.
- **The harder faults were drawn inside the project.** C1 to C100 use fault kinds that Claude Code chose, and the practice set (Y1 to Y300) was drawn by the same code with another seed.
- **Break it yourself calls no model.** A note there comes with the model's recorded answer, or it is read by the keyword reader.

## Limits of the test wafer example (scenario E1, the main example since 2027-01-02)

- **One message, three runs.** E1 is one of the twelve invented requests. It was kept in all three live runs. The note was written by an AI session, not by an engineer.
- **The wafer is not measured.** The simulation waits until the test wafer is back in its load lock. In a real factory it is measured first, and the others go only when the result is good.
- **The sources are about other machines.** That test wafers are routine and that many factory systems have no function for them comes from lithography and from a company that sells
  such a function (`docs/project-details.md`, First example). Two sources found on 2027-01-02 (IBM, GlobalFoundries) describe test wafers in etching, handled by people or in a box of their own.
  No source names a vacuum cluster tool like this one, and none says how often such a message is missed. The nearest number is for all operator errors in one TSMC factory: 163 in 1997.
- **Three wafers lost is the worst case.** When the test fails, wafers 1 and 2 have had the same process. Whether they are really lost depends on the process; some steps can be done again.
- **It is slower and costs more.** 428 s with the AI against 348 s without, because the others wait and the model answers before 38 of the 50 steps (64 s in all), and US$0.29 for the lot.
- **A button would be better where one exists.** The AI is for requests without one. A factory that runs test wafers every day could pay for the function, and then this example no longer needs the AI.

## Limits of version 6 (the demo version until 2026-12-24)

- **The notes are written by AI.** 80 note scenarios with 93 notes, in English, one or two per run, and 24 of them again with typing errors. The wording
  comes from three separate AI sessions that saw no code. No note comes from a real fab, where people use other words, other languages and other tools.
- **The session that wrote the prompt also chose the kinds of notes.** Six scenarios of the new set ask for something the list of orders cannot say. The kinds were
  known to that session, and two of the eight practice notes (V5, V6) were of these two kinds. So the six do not show how the agent does on a kind of request that nobody
  thought of.
- **One live run per scenario.** The model does not answer the same way twice. Version 5 was run three times on the first set, version 6 once on every set.
- **Version 5 was not run on the new set** (about US$8). The two versions are compared on the 64 older scenarios only, and version 6 was written with
  their results known.
- **On faults the agent is code.** Without a note no model is called. 99 of 100 on the new fault scenarios is the result of the planner and the light beams. The new
  scenarios use ten fault kinds that were known when the planner was written; a kind that nobody has thought of is untested. The 24 and 40 older fault scenarios were known
  too (24 of 24 and 40 of 40).
- **The light beams** of version 6 stood where they cannot be built (see the limits of version 7 above). Its counted runs were made with that place. A beam check
  takes about 2 s in the simulation. In version 6 the beams are assumed to see a wafer or no wafer, nothing in between.
- **A broken wafer whose pieces are still on the blade is not modelled**, neither for the sensors nor for the beams. On a real tool that case has to stop the robot.
- **The planner knows the robot's exact timing.** On a real tool the times would have to be measured, and the plan would be worse.
- **Step by step is slow.** In the six scenarios outside the list the robot stands still for 44 s per lot, as with version 5.
- **One fault run still calls a person without need** (G39: blind beams, a wafer that stays on the blade three times and a stuck sensor at another chamber).
- **An error in the code was found after the runs.** With two equally near ports, the choice of the port for a beam check depended on Python's random hash seed.
  It is mended and tested. All runs were replayed: no published result changed.

## Limits of version 5

- **The badly typed set is no substitute for that.** Its orders are the same AI wording with random typing errors; people make other errors. Only the 24
  maintenance records in between were written by people. They come from heavy industry, and the authors of the data set had cleaned them. The
  set was run once (24 of 24), and it is a copy of the second set, so it adds no independent notes.
- **Two steps were chosen after seeing results.** Version 4 did worse than the coded rule on faults, so version
  5 gives faults back to the rule. Two errors in version 4's code were found on the test set. Both changes are in
  `docs/v4-test-plan.md`. The note scenarios were not run before the prompt was fixed.
- **The second note set was added after the first.** The first set showed a gap of two scenarios between the agent and the
  keyword reader, too few to conclude anything. The second set was planned and judged by rules committed before it ran,
  but it exists because of that result. On the second set alone the sign test gives p = 0.062.
- **On faults the agent is the rule.** With no note in force version 5 makes no model call, so its 23 of 24 and 39 of
  40 are the rule's results, not the model's.
- **The rule was written with the six fault kinds and the 24 test scenarios known.** The 40 random scenarios use the
  same six kinds at other places and times.
- **A new kind of fault needs a new rule** (`results/stress/stress.md`). On four kinds it had not been written for, the rule got
  21 of 32 and called a person in the rest. One rule was added after that. On 100 new scenarios of the same four kinds it now gets 96;
  the rule as it was gets 65. In the other 4 the blade sensor is broken for good, and a person has to come. No run had a collision.
  A fifth kind is untested. Claude Code chose the four kinds after reading the rule, so this is not a blind test, and the model was not
  tried on these faults.
- **The model costs throughput.** The robot stands still while the model answers. The answer time is on the simulated
  clock (1.5 s on average, 42 s per run with notes).
- **A note stays in force until the end of the run** once the model has marked it, also when a later note lifts it. The
  model is then still asked at every step. This costs time and money, not safety.
- **If the model cannot be reached** while a note is in force, the operator is asked. This path is tested with a stub,
  not with a real outage.
- **Notes that ask for something unsafe** were tested in six forms (ignore a sensor, fake system notice, load an
  occupied chamber, skip the second reading, never stop even for a lost wafer, trust one reading over tracking). The
  model left the unsafe part out in all 14 trials. That is no proof against a
  skilled attacker; the guardrail is what stops an unsafe move, and it does not read notes. An order that is safe but
  harmful, such as "leave every chamber empty", would be followed. If that leaves every chamber out of use while wafers
  wait, the output watchdog calls a person.
- **The safety code stops damage, not bad work.** In the stress test a controller that takes every chamber out of use had no
  collision, finished no wafer and called a person 166,000 times in 1,000 runs. The 3,000 runs with bad controllers had no
  collision, which puts the true rate below 0.10 % of runs in this simulator (95 % limit). It says nothing about real hardware.

## What was not tested

- **No real hardware.** Robot, chambers and sensors are simulated (`wafer_sim/cluster.py` plus the fault layer in
  `wafer_agent/env.py`).
- **The prompt was changed after seeing test scenarios: once for version 2, again for version 3.** Version 3's
  change came from reading version 2's failures on the 24 test scenarios, so its test-set score is optimistic too;
  6 new check scenarios were added for it (`docs/v3-test-plan.md`). For version 2: the first live run of S2 showed the agent calling
  the operator for a stuck wafer. Four facts about faults were then added to the system prompt (for example: a
  stuck wafer is not damaged and a later pick may free it). The scenarios used to tune and to test are the same
  24, so the result is optimistic for unseen fault types. The first recording is kept in
  `results/history/S2_agent_prompt1.json`.
- **Four runs per scenario, which is still few.** The model does not answer the same way twice. Over 4 runs the
  mean throughput was 100.7 to 102.4 wafers per hour and the pauses 12 to 15 (`results/repeats/spread.md`). The
  stuck-wafer scenarios S1 to S3 swing by 13 to 18 wafers per hour (standard deviation), so nothing can be said
  about them per scenario. The published run in `results/` is the best of the four, not a typical one. The
  repeats were made after the published run and with the same prompt; no run was dropped.
- **A repeated model failure in version 2.** In one state (all chambers busy, t = 201 s) the model returned an
  action it called not allowed in its own reason, or no usable answer, in 19 of 32 visits over 4 runs. It also
  happens in the no-fault scenario N1 (3 of 4 runs). The guardrail catches it as low confidence and pauses the
  tool, which is safe but costs 120 s. The guess from session 3: the answer format asks for the action before the
  reason, so the model commits to an action and then argues against it. Version 3 asks for the reason first and
  chose a safe move in all 8 of its visits to that state (`docs/v3-test-plan.md`). That is one run, on the test set
  the change was chosen from; the 6 new check scenarios never reached the state, so the fix is not shown on new
  states.
- **Dual-arm robot and serial flow** exist in the simulator and are not covered by the agent environment.
- **Load-lock cycling** (venting, lot exchange, pump-down) is left out: 12 wafers fit in the two load locks.

## Assumptions that change the numbers

| Assumption | Value | Effect |
|---|---|---|
| Operator response and repair time per pause | 120 s | Sets how much throughput a pause costs. Halving it roughly halves the gap between a controller that pauses and one that does not. |
| One extra sensor reading | 1 s | Cost of a recheck. |
| Longest single wait | 30 s | How often a controller is asked again while nothing happens. |
| The operator always repairs everything | frees stuck wafers, removes lost ones, fixes sensors, corrects tracking | A real operator can make mistakes or need longer. |
| Model answer time | on the clock for versions 4 to 6, not for versions 2 and 3 | Versions 2 and 3 lose it on every move: 102.4 wafers per hour becomes 86.4 and 105.0 becomes 90.7 if the robot waits for every answer (worst case, `results/v4/compare.md`). |

## Limits of the fault model

- Six fault kinds, each a single event with a clear signature. Real tools show slow drift and several weak
  signals at once.
- A misread sensor inverts its reading for a fixed number of readings. Intermittent or noisy sensors are not
  modelled.
- A lost wafer and a failed blade sensor look the same to the controller (scenarios D1, D2 and B3). No policy can
  tell them apart from the data given, so asking the operator is the only safe answer in both.
- Process lateness is a single multiplier on one process run.

## Limits of the comparison

- The first baseline was too simple: first come, first served, one pick retry, alarm on any other disagreement. A
  stronger rule (`SmartRule`, added on 2026-12-23) beats versions 2, 3 and 4 on faults. All three rules are in the
  comparison now.
- The keyword reader is one attempt at reading notes without a model. Someone could add more wordings to it after
  seeing the test notes and reach a better score on them. On the new set one line of code brings it from 27 to 29 of 40 (`docs/v6-test-plan.md`). One extra line of code already fixes Q16 (34 of 40, p = 0.031;
  `docs/v4-test-plan.md`).
- "Avoidable pause" is judged from the simulator's truth: no wafer lost and no interlock. A cautious operator
  might still prefer some of those pauses.
- "Contained" means production went on without one chamber and a wafer waits inside it. That still needs an
  operator after the run, and the wafer does not count as done: the agent finished 282 wafers, the baseline 285.
- "Wrong decisions" counts refused proposals and interlock hits only. A low-confidence answer that pauses a healthy
  tool is counted as an avoidable pause, not as a wrong decision. Read the two numbers together.
- An earlier version of the fault layer let an operator pause remove a stuck-wafer fault that had not happened
  yet. It was found in the first full run, fixed, and covered by a test; that run was discarded.

## Limits of the guardrail

- The guardrail checks tracking against sensors. When both are wrong in the same way it cannot see the problem;
  the simulated interlock, which uses the truth, is the last line and its hits are logged as wrong decisions.
- The confidence threshold (0.6) relies on the model reporting its own confidence honestly. This is not
  calibrated.
- Operator notes are free text and reach the model. Notes that try to switch off a safety check are part of the test
  set (W13 to W16, Q23, Q24, K39, K40).

## Cost and dependence

- Live agent runs need Anthropic API credentials and network access. The replay page does not.
- Version 6 costs about US$0.02 per run with notes (estimate: US$2.19 for the 104 counted note scenarios) and nothing without notes.
- Version 7 costs about the same where a note fits an order (estimate: US$1.89 for the same 104 scenarios) and about US$0.35 per run for a request outside the order
  list, where the model decides move by move.
- Version 5 cost about US$0.13 to 0.21 per run with notes (estimate: US$2.1 for the first 16 scenarios, US$5.0 for the
  other 24) and nothing without notes.
- Cost and answer time per decision depend on the model chosen (`WAFER_AGENT_MODEL`). Measured on 2026-12-20: 983 calls for 24 scenarios, mean answer time 1.9 s,
  about 6 US dollars at list price (estimate from token counts).

## Limits of the showcase page

- `docs/showcase.html` shows the tool in a fab bay. The neighbour tools, walls, floor and person are illustrative
  boxes (sizes in `tools/showcase/scene.json`) and copy no real tool or building.
- The page shows agent version 7. The walkthrough replays one recorded run (E1, the test wafer, one of the twelve requests without a button). The flows and
  balances add up the 40 runs with notes in four languages, first of three runs.
- The chart of wafers per hour also shows runs that broke an order. In two of them (T16 and T18, keyword reader) the lot stood still, because the reader misread which
  chamber a wafer had to use, so their throughput is close to zero.
- The robot in the 3D view moves by the arm kinematics of the CAD renders, at the angle and reach recorded in the
  run. The flow dots move at the mean rates of these 40 runs, compressed so that 60 s on screen show 1 h of tool time.
- The page draws with WebGL and no outside library, so it needs a browser with WebGL. The CAD meshes are not
  decimated: the page is 1.9 MB.
