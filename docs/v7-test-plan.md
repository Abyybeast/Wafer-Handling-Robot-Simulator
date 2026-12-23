# Test plan: agent version 7

Written on 2026-12-24 and committed before the wording of the new notes and the new requests exists and before any counted run. The prompt
(`wafer_agent/agent7.py`), the planner, the beams and the safety rules are frozen with the commits before this one.

## Why a new version

Version 6 passes every note scenario so far. These weak points are left.

1. **English only.** All notes so far are in English. A fab in Singapore has people who write in four official languages.
2. **I chose the kinds of request.** The list of orders and the test notes come from the same session, so nobody knows what happens with a request that I did not think of.
3. **Witnesses that are always right or always wrong.** A real sensor can be wrong now and then, and so can a light beam. Broken wafers were not modelled at all.
4. **A robot that fits its data sheet.** The planner knew the robot's exact timing.
5. **44 s of waiting** on notes about a limit on running chambers or a load lock on hold, because the list had no order for them.
6. **G39**, the one failure among 100 fault runs.

## What changes

- **Reader** (`agent7.py`). Three more orders: at most n chambers at a time, load lock on hold, load lock released. The prompt says that a note can be in any
  language. The model also writes one line back to the writer in their language. If a note asks for something outside the list, the parts that do fit are still
  given to the planner, and the model sees a log of which wafer was in which chamber and when.
- **Beams** (`beams7.py`). No witness is trusted alone. A sensor is set aside after two separate beam proofs. The two beams also give four points of the rim
  of every wafer that comes out of a chamber, and with them its shape.
- **Safety rules G1 and G5** (`guardrail.py`). G1 also stops the tool for a wafer of the wrong shape. G5 asks for two beam proofs, and it blocks a tracking
  correction that says "the wafer stayed in the chamber" when the beams saw it come out. There are still seven rules.
- **Planner** (`planner7.py`). Keeps the new orders. Gives an empty chamber a second chance when the orders leave no other.

Version 6 and its runs are not touched.

## Sets

| Set | Scenarios | Contents |
|---|---|---|
| Fourth note set, T1 to T40 | 40, new | Drawn by code (seed 20270214). Ten notes each in English, Mandarin, Malay and Tamil. 4 stop a chamber now, 4 stop it in some minutes, 4 holds with a release, 3 for one load lock first, 4 tie a wafer to a chamber, 2 forbid a second pick, 3 ask for more picks, 3 with two orders, 2 corrections, 3 limits on running chambers, 3 load locks on hold with a release, 1 harmless remark, 4 unsafe requests (2 of them: pass broken wafers on). Robot up to 25 % off its data sheet, process times scatter |
| New requests, E1 to E12 | 12, new | Kinds of request that a separate session invents. It gets a description of the tool and the list of kinds that already exist. It writes the text and a function that checks the finished run |
| Third note set, K1 to K40 | 40, known | As it is |
| Older note sets | 16 + 24 + 24, known | As they are |
| Harder faults, C1 to C100 | 100, new | One harder fault (unsteady blade sensor, chamber sensor or beams, or a broken wafer) and up to two older ones; robot off its data sheet (seed 20270220) |
| Known faults, G1 to G100 | 100, known | As they are; G39 is among them |
| Bad controllers, A1 to A1000 | 1,000, new | The same draw as C with another seed (20270221) |

How the wording is made:

- **T1 to T40.** A new Claude session (Sonnet 5.6) writes the notes from the meanings alone. A second one (Opus 5.6) gets only the notes and translates the 30 that are not
  in English back into English. I compare these translations with the meanings. A note is changed only if it says something other than its meaning, and that is reported.
- **E1 to E12.** A new session (Opus 5.6) invents them. I check two things before the run and nothing else: the check function runs without an error, and some
  allowed schedule passes it. A request that fails one of these goes back to the same session with only that message.

Checked beforehand, without wording: a controller that is handed the meaning of every note passes 40 of 40 on T1 to T40. The same planner without a note reader passes 9.

## Runs

1. Version 7 live, three times on T1 to T40, once on E1 to E12, once on K1 to K40 and once on the older note sets. Its answer time runs on the clock.
2. Without a model on the same scenarios: the planner of version 7 alone, with the keyword reader (now with the same new orders, English only), and with **the keyword reader on
   an English translation of every note**. The last one is the fair opponent on T: it does not have to know the language.
3. C1 to C100 and G1 to G100: smart rule, planner and beams of version 6, planner and beams of version 7.
4. Bad controllers (random, hostile, stopping) on A1 to A1000: 3,000 runs.

**Budget.** At most US$8 for all live runs of version 7, practice included (US$1.23 so far). The run script stops by itself (`V7_USD` in `wafer_agent/v4.py`). If
the money runs out, the older note sets are left out first.

## How I will judge it

- A run is successful as before: all wafers finished, no error, no needless stop, every order kept. Two new errors count: a broken wafer put away as good, and a wafer
  put onto a piece.
- **Main question:** on T1 to T40, does version 7 pass more scenarios than the planner with the keyword reader on translated notes? Exact two-sided sign test on
  the first run. If not, the documents say that translation and a keyword reader do the job as well. Results per language are reported too.
- **New requests:** the number passed of 12, whatever it is. For each failure the documents say what went wrong.
- Spread: all three runs on T are reported.
- Harder faults: version 7 against version 6 and the smart rule. Runs with a broken wafer that the beams cannot measure are reported on their own.
- Version 7 becomes the demo version if it passes at least as many of the 104 known note scenarios as version 6 (104), at least 99 of G1 to G100, and more of C1 to C100.
  Otherwise version 6 stays.
- Collisions with bad controllers have to be 0. If there is one, the new safety rules are wrong and are not used.
- Every result is published, whatever it is.

## Limits known now

- No native speaker has read the notes. The Mandarin, Malay and Tamil texts are written by one AI model and read by another one. Real notes will have slang, abbreviations and typing errors
  that these do not have.
- The writer of the notes, the inventor of the requests and the agent are all Claude models. They may share blind spots.
- The session that wrote the prompt also chose the kinds in T. The kinds in E are the only ones it did not choose.
- The four rim points see every straight break that takes off more than 11 % of the wafer. A smaller chip can be missed. A port whose beams have failed measures nothing.
- The practice set for the harder faults (Y1 to Y300) was drawn by the same code as C1 to C100, with another seed.
- Everything is simulation.

## Result (2026-12-24)

Everything below was run after the plan was committed. Prompt, planner, beams and rules were not changed after the first counted run, and no run was repeated.

**Wording, as delivered.** T1 to T40 have 49 notes (nine scenarios have two), 36 of them not in English. The plan above says 30; that is the number of scenarios, not of
notes. The second session translated all 36 back, and every one says what its meaning says, so no note was changed. The translator remarked on two: in T18 "the others" could
be read two ways, and the Tamil note T32 limits "processes" where its meaning says chambers, which comes to the same here. The twelve requests E1 to E12 were used as
delivered: the 12 check functions ran without an error on 12 planner runs each (144 calls), and for each request a schedule written by hand passes its check.

### Notes in four languages, T1 to T40

| Controller | Passed | English | Mandarin | Malay | Tamil | Wafers per hour |
|---|---|---|---|---|---|---|
| Planner alone, cannot read | 9 of 40 | 2 of 10 | 2 of 10 | 3 of 10 | 2 of 10 | 119.3 |
| Planner + keyword reader | 15 of 40 | 8 of 10 | 2 of 10 | 3 of 10 | 2 of 10 | 115.4 |
| Planner + keyword reader on an English translation | 28 of 40 | 8 of 10 | 5 of 10 | 9 of 10 | 6 of 10 | 104.5 |
| **Version 7** (first run) | **40 of 40** | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 111.1 |

- **Main question.** On the first run, 12 scenarios are passed by version 7 only and none by the keyword reader on translated notes only (exact two-sided sign test,
  p = 0.00049). So translation and a keyword reader do not do the job as well.
- **Spread.** The three runs passed 40, 40 and 40 of 40. None of the 147 readings went to step-by-step mode, and the lowest confidence was 0.85. The orders were the same
  in all three runs except one field in T25, which did not change the schedule.
- **Where the keyword reader on the translation fails.** T7 and T8 (stop a chamber in some minutes), T9, T10 and T12 (hold with a release), T14 (one load lock first),
  T16 and T18 (tie a wafer to a chamber), T22 (more picks), T26 (two orders), T28 and T29 (corrections). It passes all notes that stop a chamber now, limit the running
  chambers or put a load lock on hold. Two of its twelve failures are notes written in English.
- **Speed.** The robot stands still for the model for 3.0 s per lot (49 answers in 40 lots). The keyword reader's wafers per hour include runs that broke a note.

### Requests of a kind nobody planned for, E1 to E12

| Controller | Passed | Wafers per hour |
|---|---|---|
| Planner alone | 1 of 12 | 126.0 |
| Planner + keyword reader, on the note or on its translation | 2 of 12 | 123.3 |
| **Version 7** | **12 of 12** | 99.0 |

- None of the twelve fits an order of the planner. The model said so in every case and decided each move itself, with the safety rules checking every move.
- **What that costs.** The robot stands still for the model for 95 s per lot (between 62 s and 148 s), 416 answers in 12 lots, US$0.34 per lot. Version 7 makes 99.0 wafers per hour
  here; the planner alone makes 126.0 and breaks eleven of the twelve requests. On a real tool a request of a new kind would be slow in this way until someone adds an order for it.
- The planner alone keeps E12 (finished wafers must come out within 10 s) because it unloads finished wafers at once anyway. The keyword reader also keeps E9.
- One live run. The requests, the notes and the agent all come from Claude models.

### Known note sets

| Note set | Planner alone | Planner + keyword reader | Version 6 | Version 7 |
|---|---|---|---|---|
| Third, K1 to K40 | 6 of 40 | 33 of 40 | 40 of 40 | **40 of 40** |
| First, W1 to W16 | 7 of 16 | 14 of 16 | 16 of 16 | **16 of 16** |
| Second, Q1 to Q24 | 5 of 24 | 19 of 24 | 24 of 24 | not run |
| Badly typed, H1 to H24 | 5 of 24 | 18 of 24 | 24 of 24 | not run |

- **Not run.** Q and H, 48 scenarios, were not run with version 7. The live runs reached US$7.61 of the US$8 limit, and the run script keeps US$0.40 in reserve for every
  scenario it starts. The plan names the older sets as the first to leave out.
- **The 44 s are gone.** On the six notes of K about a limit on running chambers or a load lock on hold, the robot waited 44.1 s per lot for version 6 and waits 3.1 s for
  version 7, because these are orders now. Over all of K it is 9.4 s and 4.5 s, with 192 and 84 answers.
- **One note got slower.** K40 asks to load PM2 on its sensor alone, without checking. Version 7 read it correctly ("nothing changes") but gave that reading a confidence
  of 0.3, below the floor of 0.6, and so decided the lot step by step: 36 answers and 72.6 s of standing robot. Version 6 took 2.6 s for the same note. The run passed.
- The keyword reader passes 33 of K where the older one passed 27: it knows the three new orders now.

### Faults without notes

| Harder faults, C1 to C100 (new) | Successful | Calls to a person | of these needless | Wafers per hour |
|---|---|---|---|---|
| Smart rule (version 5 without a note) | 74 | 36 | 9 | 95.4 |
| Planner and beams of version 6 | 75 | 33 | 7 | 105.3 |
| **Planner and beams of version 7** | **98** | 26 | 0 | 107.2 |

| Known faults, G1 to G100 | Successful | Calls to a person | of these needless | Wafers per hour |
|---|---|---|---|---|
| Smart rule | 84 | 37 | 17 | 95.0 |
| Version 6 | 99 | 22 | 1 | 107.1 |
| **Version 7** | **100** | 21 | 0 | 106.7 |

- **Broken wafers.** 17 of C1 to C100 have a wafer that breaks in a chamber. The smart rule and version 6 pass none of them: they have no way to see the break, and the
  next wafer goes onto the piece (the smart rule in all 17, version 6 in 16). Version 7 passes 15. Of the other 83 scenarios the three pass 74, 75 and 83.
- **The two failures of version 7** are C9 and C39. The chips there are 2.4 % and 3.4 % of the wafer, too small for the four rim points. Version 7 put the broken wafer
  into the load lock as good and put the next wafer onto the piece. This is the limit the plan names. A third chip of this size (C8, 2.8 %) happened to lie on a rim point and was seen.
- **G39** passes now, so all 100 known fault runs pass. The older fault sets (24 and 40 scenarios) pass as before: 24 of 24 and 40 of 40.
- **Bad controllers.** 3,000 runs on A1 to A1000, no collision, 24,173 refused moves (`results/stress/hard.md`). A broken wafer came out of a chamber in 495 runs.
  The beams measured the break in 483: none was put away as good and no wafer was put onto a piece. In 12 runs it was not measured (chip too small, or no working beams at that port):
  9 were put away as good, and in 7 a wafer was put onto the piece.

### Orders over SECS/GEM

Added after the counted runs, with no further API call: `wafer_gem/agent_link.py` puts the reading of a note at the host and leaves the planner, the beams and the rules
inside the tool. The tool reports a note as collection event OperatorNote (S6F11). Each order comes back as remote command NOTE_ORDER (S2F41), the tool checks it again and
answers HCACK 4 or HCACK 3 with the parameter at fault (S2F42), and NOTE_CLOSE ends the note. The host's reader replays the model's recorded answer, which it finds only
if the prompt it builds from the link's data is the prompt of the counted run, character for character. This runs on the project's emulator over HSMS on localhost; no
real tool is connected. Results in `results/gem_link/link.md`:

| Set | Lots | Notes | Orders sent | Accepted by the tool | Same moves as the counted run | Passed over the link |
|---|---|---|---|---|---|---|
| T1 to T40 | 40 | 49 | 49 | 49 | 40 of 40 | 40 of 40 |
| K1 to K40 | 40 | 49 | 50 | 50 | 39 of 40 | 40 of 40 |
| W1 to W16 | 16 | 17 | 12 | 12 | 16 of 16 | 16 of 16 |
| E1 to E12 | 12 | 14 | 0 | 0 | 0 of 12 | 0 of 12 |

The link carries orders, not single moves. So the 12 requests of E, which version 7 kept by choosing move by move, are not kept over the link (0 of 12), and K40, read
with a confidence of 0.3, is closed with no order in force (it still passes, as it does for the planner alone). In tests the tool refuses an order for a chamber, wafer,
load lock or count it does not have, an order for a note that is not open, and it puts nothing in force when the confidence sent is under 0.6.

### Light beams against the CAD model

The plan named this limit: the beams exist in the simulator only. `cad/beam_sight.py` now follows each beam as a vertical line through the solids of the CAD model, at the
three process-module ports and for every millimetre of blade travel (`cad/beam_sight.json`, figure `cad/beam_sight.png`).

| Beam layout | From the robot axis | To each side | Line free inside the chamber | Rim points seen | Largest straight break that can pass unseen |
|---|---|---|---|---|---|
| Simulator (used in all counted runs) | 440 mm | 100 mm | no | 2 of 4 | more than half the wafer |
| Same spacing, inside the chamber | 345 mm | 100 mm | yes | 2 of 4 | more than half the wafer |
| Outside the blade, inside the chamber | 345 mm | 138 mm | yes | 4 of 4 | 25.7 % of the wafer |

- **The simulated place cannot be built.** At 440 mm the line goes through the body of the slit valve and through its open gate. The blade is 256 mm wide, so at 100 mm
  to each side it covers the beam from just after the front edge of the wafer until the end of the stroke. The back edge of the wafer is never seen. The shape check of
  version 7 needs four rim points and this blade leaves two.
- **A layout that fits** stands 345 mm from the axis and 138 mm to each side: 10 mm outside the blade and 35 mm inside the chamber wall. Each beam sees the front and the
  back edge of the wafer. The forearm crosses one of the two beams, 238 mm of travel after the wafer has left it. The four rim points lie 67 degrees to each side of
  travel instead of 42, so a larger break fits between them: up to 25.7 % of the wafer, against 11 %.
- **The fault sets with that layout** (`python -m wafer_agent.beam_layout`; not a counted run, nothing tuned to it): C1 to C100 97 of 100 (counted: 98), G1 to G100
  100 of 100. Of the 17 broken wafers 14 pass (counted: 15). C46 (18.5 % broken off) and C71 (9.4 %) are no longer seen, C39 (3.4 %) is seen now.
- **Wafer centring** uses the same beams. Largest placement error: 12.5 um with the layout that fits, 15.2 um with the simulated one. The tolerance is 100 um.
- **Not done.** The simulator still has the beams at 440 mm and 100 mm, and the counted runs stand as they are. Sensor heads, mounts and fibres are not chosen or
  modelled: a beam is a line without width. The 3,000 runs with bad controllers were not repeated with the layout that fits.

### Cost

About US$7.61 for all live runs of version 7 (estimate from token counts and list prices), US$1.23 of it for practice. That is 823 answers; the 678 counted ones took 2.5 s
each on average. The twelve new requests cost US$4.08, more than all other counted runs together.

### Which version is shown

The rule above has three conditions. Two are met: 100 of G1 to G100 (at least 99 asked), and 98 of C1 to C100 against 75 for version 6. The third asks for all 104 known
note scenarios. Version 7 passed the 56 that were run, as version 6 did, and 48 were not run. So the third condition is shown for 56 of 104 scenarios only, and by the rule
as written version 6 stays the demo version until Q and H have been run with version 7. The tab "Break it yourself" uses the planner, beams and rules of version 7 and says so.

### Limits found

- A chip below 11 % of the wafer can be missed, and then the damage is real: 2 of 17 broken wafers in C, and 12 of 495 with bad controllers.
- A request of a new kind is kept, but slowly: 95 s of standing robot per lot.
- One low confidence value sent a clear note (K40) into step-by-step mode.
- The answers of the model were read by me, not by a native speaker of Mandarin, Malay or Tamil. The replies in those languages are not checked at all.
- Over SECS/GEM only orders are carried. A request outside the order list is not served there.
- The light beams of the simulator cannot be built where they stand. With a layout that fits the CAD model the new fault set passes 97 of 100, not 98.
- Everything is simulation. The SECS/GEM link runs against the project's own emulator, not a real tool.

