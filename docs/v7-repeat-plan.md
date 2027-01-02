# Test plan: the twelve requests two more times, and instructions from published documents

Written on 2027-01-02 and committed before the first search for an instruction and before any of these runs. Agent version 7 stays as it is: the prompt
(`wafer_agent/agent7.py`), the order list, the planner, the port sensors, the safety rules, the model (`claude-opus-5-5`) and its effort (`low`).

## Why

Version 7 kept all twelve requests that have no button (E1 to E12, `docs/v7-test-plan.md`). Two weak points are left.

1. **Each request ran once.** A model can answer differently the next time. One run does not show how often a request is kept.
2. **AI wrote the twelve requests.** The agent, the requests and the checks all come from Claude models. Nobody knows whether the agent also keeps instructions that
   people wrote.

## Are new runs comparable with the first one?

The port sensors were moved after the first run of E1 to E12. So the recorded answers of that run were played back with today's code, without a model call: for all
twelve requests the result has the same values in every column of `results/v4/requests7_v7_r1/results.csv`.

## Part 1: E1 to E12 again

The same requests, robot and process times. Every run is a new sample of the model, and its answer time runs on the clock. Two more rounds, runs 2 and 3.

## Part 2: J1 to J8, instructions from published documents

**Eight searches.** They name a type of tool or of document and not what the instruction should say:

| | Words of the search | Where |
|---|---|---|
| J1 | plasma etcher standard operating procedure university cleanroom wafer load lock | web |
| J2 | PECVD standard operating procedure university cleanroom wafer load lock | web |
| J3 | sputter deposition system standard operating procedure university cleanroom wafer load lock | web |
| J4 | atomic layer deposition standard operating procedure university cleanroom wafer load lock | web |
| J5 | rapid thermal annealing standard operating procedure university cleanroom wafer | web |
| J6 | cluster tool transfer robot process chambers wafers sequence | patents.google.com |
| J7 | plasma processing apparatus lot of wafers process chamber between wafers | patents.google.com |
| J8 | semiconductor fab cluster tool scheduling constraints wafers chamber paper | web |

**Which instruction is taken.** The results of a search are opened from the top. The first document that can be read and has an instruction that meets the three
conditions gives the scenario, and within the document it is the first such instruction. An instruction of a kind that this set already has is skipped. If the first ten
results give none, the scenario is left out and the set is smaller. Every document that was opened is listed with the reason why it was taken or not.

1. It is about handling wafers, for the people or the controller that run a vacuum process tool. Recipe values, chemicals, personal safety, booking and paperwork do not count.
2. It says in which order wafers go, which wafers may share a chamber, or how much time has to pass or may pass between two steps.
3. The robot of this simulator can keep it or break it with twelve wafers, three chambers and two load locks. A step that the simulator does not have (a clean, a measurement,
   pumping) becomes a time in which a chamber, the robot or a load lock is left alone.

**How it becomes a message.**

- The words stay as close to the published ones as they can. Names of tools and samples become PM1 to PM3, LL-A, LL-B and wafer numbers.
- Times up to 60 s stay. Longer times are divided by ten and are at most 120 s, because a whole lot takes about six minutes here.
- A number of wafers that a chamber does not reach in this lot (each runs about four) is set to two.
- The message is sent at the start of the lot. All processes take 60 s. No faults.
- The source, its link and a short quote stand next to the message in `wafer_agent/requests_docs.json`.

**The check.** One function per instruction looks at the finished run, in the same way as for E1 to E12. Before any run with the model, every function has to run without
an error on the runs of the planner and of the keyword reader, a schedule made by code for that instruction has to pass it, and a schedule that breaks the instruction has to
fail it. An instruction that no allowed schedule can keep is dropped, and the next one of the same search is taken.

Claude Code (Opus 5.6) does the search, the wording and the checks. It also wrote the agent and knows its prompt. That is why the searches and the rule for choosing are
fixed here first.

## Runs, in this order

1. E1 to E12, run 2.
2. J1 to J8, one run.
3. E1 to E12, run 3.

Without a model on J1 to J8: the planner alone and the planner with the keyword reader.

**Budget.** At most US$12 more than the US$8.61 that version 7 has cost so far; I gave this limit. The run script stops by itself at US$20.50 in total (`V7_USD` in
`wafer_agent/v4.py`). By the cost of the first round I expect about US$11: 4.1 for each round of E and 2.7 for J. If the money runs out, run 3 stays unfinished and is
reported like that.

## How I will judge it

- A request is kept if the run is successful as before: all wafers finished, no error, no needless stop, and the check finds nothing.
- **E1 to E12:** how many of the twelve are kept in all three runs. If it is fewer than twelve, this number takes the place of "12 of 12" everywhere.
- **J1 to J8:** how many are kept, one run each. If the planner alone or the keyword reader keeps as many, the documents say that the AI adds nothing on these instructions.
  Also counted: how many fit an order on the AI's list and how many it decided move by move.
- For each failure the documents say what went wrong.
- Nothing in the agent is changed after the first of these runs, and no run is repeated. A run that an outage cuts off goes on from its recorded answers.
- Every result is published, whatever it is.

## Limits known now

- The documents tell people how to run a tool by hand, or engineers how to design one. Nobody typed these sentences as a message to a robot.
- A search engine finds what is public and in English: university cleanrooms, patents and papers. Work instructions from inside a factory are not public.
- Times are shortened, so a message says "30 s" where the document says "5 minutes".
- Eight runs are few. Even if all eight are kept, the true failure rate could still be as high as about 31 % (95 % confidence).
- The same assistant that wrote the agent chose the searches and wrote the checks.
- Everything is simulation.

## Added on the same day, after the search and before any of these runs

**Six instructions, not eight.** None of the first ten results of J5 and of J7 gives an instruction that meets the three conditions and is of a new kind, so these two are left
out. 45 documents were opened, 8 of them could not be read. Each one is listed in `wafer_agent/requests_docs.json` with the reason why it was taken or not.

| | Where the instruction comes from | Message to the robot |
|---|---|---|
| J1 | MIT.nano, procedure of a chlorine plasma etcher (2023) | Before running samples, perform two dummy runs in every chamber to condition it. The wafers in LL-A are dummy wafers, the samples are in LL-B. |
| J2 | University of Pennsylvania, procedure of an oxide and nitride deposition tool (2018) | PM2: no adhesives allowed, no photoresist allowed. Wafer 5 has adhesive tape on it and wafer 10 still has its photoresist. |
| J3 | CUNY Advanced Science Research Center, procedure of a sputter tool (2017) | The load locks are pumping down. It takes 30 s before they reach their pressure, then you may transfer wafers from the load locks to the chambers. |
| J4 | University of Minnesota, procedure of an atomic layer deposition tool (2021) | After each process the chamber is vented. It reaches atmosphere in about 60 s. Once it is at atmosphere, remove the wafer. |
| J6 | US patent 6,074,443, Applied Materials | Process the wafers in the sequence they were received. That was in number order, from wafer 0 to wafer 11. |
| J8 | US patent 5,928,389, Applied Materials | Work by push and wait: move a wafer from its load lock to a chamber, wait there until it is processed and move it back to the load lock. Then take the next wafer and repeat. |

**What the documents leave open, and how I filled it in.**

- "A few dummy runs" became two in every chamber. "Several minutes" was read as five, which the rule turns into 30 s.
- "About one to one and a half minutes" is 60 to 90 s. I took 60 s. The upper end divided by ten would be 9 s, and the robot nearly keeps that by itself.
- No document names a wafer. In J2 I chose wafers 5 and 10 because the planner puts these two into PM2 when nobody sends a message. With two others the instruction would have been
  kept by chance, and the run would say nothing.

**So the planner alone is no opponent here.** All six ask for something that it does not do by itself, and it keeps none of them. The comparison that counts is the keyword reader.

**The checks were tried without a model.** For each of the six, a schedule written in code for that instruction finishes the lot and passes the check, and the planner's own schedule
fails it (`tests/test_agent_v7.py`). The keyword reader understood none of the six messages and keeps 0 of 6.

**What six runs can show.** Even if all six are kept, the true failure rate could be as high as about 39 % (95 % confidence).

## Result

Written on 2027-01-02 after the last run. Nothing in the agent was changed after the first of these runs, and no run was repeated or left out. Everything above stays as it was
committed before the runs.

### E1 to E12: 11 of 12 kept in all three runs

By the rule above, this number takes the place of "12 of 12" everywhere.

| Run | Day | Kept | Wafers per hour | Robot waits for the model, s per lot | Model answers | Cost, US$ |
|---|---|---|---|---|---|---|
| 1 | 2026-12-24 | 12 of 12 | 99.0 | 95 | 416 | 4.08 |
| 2 | 2027-01-02 | 11 of 12 | 93.6 | 101 | 431 | 4.35 |
| 3 | 2027-01-02 | 12 of 12 | 98.3 | 92 | 422 | 4.10 |

- 35 of the 36 lots were kept. One failure in 36 still allows a true failure rate of up to 13 % on these requests (95 % confidence).
- **E8, run 2: a person was called without need.** The request itself was kept: any two processes start at least 41 s apart, and 35 s were asked. At 377 s the model chose to wait. That was
  right, but it gave the answer a confidence of 0.50, and below 0.60 rule G6 asks a person. That costs 120 s of assumed operator time.
- **E5, run 3, was close.** The robot had to stand still from 220 s to 270 s. At 220 s it was taking a wafer out of its chamber, which it may finish. At 222 s it began to put that wafer back. The check allows 3 s.
  It was written by the session that invented the requests, before any run. Without the 3 s, 10 of the 12 requests would be kept in all three runs.
- The test wafer (E1), the main example, was kept in all three runs: 428 s, 428 s and 424 s for the lot, US$0.28 to US$0.30 each.

### J1 to J8: 5 of 6 kept, one run each

The planner alone and the keyword reader keep 0 of 6.

| | Kept | What the AI did | Wafers per hour | Robot waits for the model, s |
|---|---|---|---|---|
| J1 Dummy runs before samples | yes | decided move by move | 112.4 | 84 |
| J2 No adhesives and no photoresist in one chamber | yes | decided move by move | 109.6 | 82 |
| J3 Load locks pump down first | yes | decided move by move | 108.4 | 56 |
| J4 Chamber is vented before the wafer comes out | yes | decided move by move | 62.9 | 146 |
| J6 In the sequence they were received | yes | wrote an order for the planner | 122.8 | 4 |
| J8 Push and wait | **no** | wrote an order for the planner | 49.0 | 2 |

- **J8 is a real mistake of the AI.** It told the writer that the next wafer starts after the previous one returns. So it understood the instruction. But it gave the planner the nearest order
  on its list, "one chamber at a time", with a confidence of 0.75. That order says less: the next wafer may leave its load lock while the last one is still on its way back. It
  happened six times in the lot, the first time at 70 s.
- **J4 was close.** The first wafer was taken out 59 s after its process had ended. The instruction says about 60 s, and the check allows 3 s. Without the 3 s, 4 of the 6 would be kept.
- One failure in six allows a true failure rate of up to 58 % (95 % confidence). Six lots are few.

### What I take from it

- The AI follows most instructions that people wrote, and a program that looks for keywords follows none of them.
- Its weak point is now known: it does not always notice that an order on its list says less than the message. The next version would have to compare the two, or decide move by move
  when they differ. That is not built, and this test cannot be used again to show it, because the answers are known now.

### Cost and checks

- 30 lots with 1,050 answers cost about US$9.89 of the US$12. All live runs of version 7 together: about US$18.50.
- All 42 lots, run 1 included, were played back from the recorded answers without a model call. The moves are the same as in the recordings.
- A second count from the raw recordings, in a script that uses no code of the project and allows no tolerance, gives the same result for every lot except E5 in run 3.
