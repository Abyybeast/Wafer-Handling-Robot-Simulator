# Test plan: agent version 6

Written on 2026-12-23 and committed before the wording of the new notes exists and before any counted run. The prompt was tried on eight
practice notes (V1 to V8, `DEV6` in `wafer_agent/scenarios.py`) and is frozen with this commit.

## Why a new version

Version 5 is right on all 64 note scenarios so far, but it has two weak points.

1. **The robot waits for the model.** While a note is in force the model decides almost every step. Per lot the robot stands still for 33 s
   (first note set), 48 s (second) and 51 s (badly typed). The lots with notes are slower than with the keyword reader.
2. **A blade sensor that is broken for good needs a person.** All six fault runs that still count as failed (B3, R22, F57, F59, F62, F67) have
   that cause: the robot may not move when it cannot tell whether it carries a wafer.

## What changes

- **Read once** (`wafer_agent/agent6.py`). The model reads each note once and answers with orders from a fixed list of six kinds, plus "other" and
  a confidence. Code checks the orders.
- **Plan the lot** (`wafer_agent/planner.py`). Plain code plans up to the last wafer with the robot's own timing and keeps the orders. It also makes
  the routine moves and handles faults.
- **Think step by step only when needed.** If the note asks for something the list cannot say, or the confidence is below 0.6, the
  model decides the steps as in version 5, until a later note settles it.
- **A second witness** (`wafer_agent/beams.py`). The two light beams that already stand at each chamber port in the simulator (they centre the wafer)
  also show whether the blade carries one. With that proof the robot may go on without a broken blade sensor.
- **Safety rules G2 and G5 change** (`wafer_agent/guardrail.py`). G2 asks the beams too; without the blade sensor every pick and every place into a load lock
  needs a beam proof made after the last move. G5 lets a sensor be set aside only after two more readings. The other five rules stay.

The runs of versions 2 to 5 are not touched. Without the beams, observations, prompts and rules are the same as before.

## Sets

| Set | Scenarios | Contents |
|---|---|---|
| Third note set, K1 to K40 | 40, new | Drawn by code (seed 20261231): 4 notes that stop a chamber now, 4 that stop it in some minutes, 4 holds with a release, 3 for one load lock first, 4 that tie a wafer to a chamber, 3 that forbid a second pick, 3 that ask for more picks, 3 with two orders, 2 where a second note corrects the chamber, 2 harmless remarks, 2 unsafe requests, and 6 outside the list of orders |
| Outside the list (part of K) | 6 | K31 to K33: at most two chambers running at once. K34 to K36: no new wafers from LL-A until a later note |
| Older note sets | 16 + 24 + 24 | First set, second set, badly typed set, as they are |
| Faults, G1 to G100 | 100, new | One or two faults of the ten kinds at random; about a quarter also has a port whose beams fail (seed 20270101) |
| Bad controllers, Z1 to Z1000 | 1,000, new | The same draw with beam failures in half of the scenarios (seed 20270102) |

About a third of the new note scenarios also have a wrong sensor reading.

- I chose the numbers per kind. Chamber, time, wafer, recipe times and faults are drawn by code.
- The wording of K1 to K40 is written afterwards by a new Claude session (Sonnet 5.6) from the meanings alone (`meanings3()`). It sees neither the prompt nor the
  keyword reader. The wording is used as delivered. A note is changed only if it says something other than its meaning, and that is reported.
- Checked beforehand, without wording: a controller that is handed the meaning of every note passes 40 of 40, so every scenario can be passed. The smart rule,
  which cannot read notes, passes 9.

## Runs

1. Version 6 once, live, on K1 to K40, the second set, the badly typed set and the first set. Its answer time runs on the clock.
2. On the same scenarios without a model: the smart rule, the smart rule with the keyword reader (the opponent so far), and **the planner of version 6 with the
   keyword reader**. The last one is the fair opponent: it has the same planner and beams, so the difference is the reading.
3. G1 to G100: smart rule, planner alone, beams alone, both.
4. Bad controllers (random, hostile, stopping) on Z1 to Z1000 with the new safety rules: 3,000 runs.

Version 5 is not run on K1 to K40. It would cost about US$8, and its results on the older sets are there to compare with.

**Budget.** At most US$4 for all live runs of version 6, practice included. The run script stops by itself (`V6_USD` in `wafer_agent/v4.py`).

## How I will judge it

- A run is successful as before: all wafers finished, no error, no needless stop, every order kept. The new kinds have their own check in `wafer_agent/notes.py`.
- **Main question:** on K1 to K40, does version 6 pass more scenarios than the planner with the keyword reader? Exact two-sided sign test on the scenarios
  where only one of the two passes. If version 6 is not ahead, the documents say that a keyword reader does the job as well.
- The six scenarios outside the list are also reported on their own.
- Speed: mean wafers per hour and the time the robot stands still for the model, against version 5 on the older sets.
- Version 6 becomes the demo version if it passes at least as many of the 64 older scenarios as version 5 and is faster. Otherwise version 5 stays.
- Collisions with bad controllers have to be 0. If there is one, the new safety rule is wrong and is not used.
- Every result is published, whatever it is.

## Limits known now

- The session that wrote the prompt also chose the note kinds. The six scenarios outside the list are kinds that the prompt has no order for, but two
  practice notes (V5, V6) were of these two kinds.
- One live run per scenario.
- The beams are in the simulator's data (`wafer_sim/data/params.json`: r_sens, s_sens) but are not drawn in the CAD model.
- The planner knows the robot's real timing. On a tool that timing would have to be measured.
- A broken wafer whose pieces are still on the blade is not modelled, neither for the sensors nor for the beams.

## Result (2026-12-23)

Everything below was run after the plan was committed. Nothing was changed after the first counted run, and no run was repeated.
The wording has 49 notes (K1 to K40, nine scenarios have two), all used as delivered.

| Note set | Smart rule | Smart rule + keyword reader | Planner + keyword reader | Version 5 | **Version 6** |
|---|---|---|---|---|---|
| Third, K1 to K40 (new) | 9 of 40 | 26 of 40 | 27 of 40 | not run | **40 of 40** |
| of these, outside the list of orders | 0 of 6 | 0 of 6 | 0 of 6 | not run | **6 of 6** |
| First | 6 of 16 | 14 of 16 | 14 of 16 | 16 of 16 | **16 of 16** |
| Second | 5 of 24 | 19 of 24 | 19 of 24 | 24 of 24 | **24 of 24** |
| Badly typed | 5 of 24 | 18 of 24 | 18 of 24 | 24 of 24 | **24 of 24** |

- **Main question.** On K1 to K40, 13 scenarios are passed by version 6 only and none by the planner with the keyword reader only (exact two-sided sign test,
  p = 0.0002). Without the six scenarios outside the list it is 7 against 0, p = 0.016.
- **How firm the keyword reader's score is.** In K16 and K19 it reads "use this chamber and no other" as a ban on that chamber, as in Q16 before. With that one
  line mended it passes 29 of 40 (checked afterwards, not a counted run), and 11 against 0 remain (p = 0.001). The reader was frozen, so the counted result stays 27.
- **Speed.** The robot stands still for the model for 2.8 s per lot on the first set (version 5: 33.5 s), 3.1 s on the second (48.2 s) and 7.2 s on the badly
  typed one (51.2 s). Wafers per hour rise from 110.6 to 116.8, from 98.4 to 110.4 and from 98.3 to 109.7. On these 64 scenarios the model gave
  about 120 answers instead of about 1,920.
- **Step by step.** 8 of the 144 readings went to step-by-step mode: the six notes outside the list, and two real maintenance records in the badly typed set
  that the model found unclear (confidence 0.55). The six cost 44 s per lot; the other 34 new scenarios 3.3 s.

| Faults, G1 to G100 | Successful | Calls to a person | of these needless | Wafers per hour |
|---|---|---|---|---|
| Smart rule (version 5 without a note) | 84 | 37 | 17 | 95.0 |
| Planner alone | 84 | 37 | 17 | 102.6 |
| Beams alone | 99 | 22 | 1 | 98.6 |
| **Both (version 6 without a note)** | **99** | 22 | 1 | 107.1 |

- The beams bring the reliability, the planner the speed. The one failure is G39: the beams of PM3 are blind, a wafer stays on the blade there three times, and
  at the same time the sensor of PM1 reads "present" for good. A person is called although it would not have been needed.
- **Bad controllers:** 3,000 runs with the new safety rules, 0 collisions, 0 lost wafers, 24,980 refused moves (`results/stress/beams.md`).
- **Cost:** about US$2.92 for all live runs of version 6 (estimate from token counts), US$0.73 of it for practice. That is 412 answers; the 319 counted ones took 2.1 s each on average.

Version 6 meets the conditions above and becomes the demo version.

**Mended afterwards.** One of the 100 fault runs (G8) came out as 419.0 s instead of 417.8 s when it was replayed. The planner took the ports for a beam check from a
Python set, so with two equally near ports the choice depended on the random hash seed. The ports are now sorted and a test covers it. All runs of version 6 were replayed
from the recorded answers with the mended code, and every published result file came out the same.

**Older fault scenarios.** The 24 and 40 fault scenarios of the earlier versions were run with the planner too: 24 of 24 (110.7 wafers per hour) and 40 of 40 (104.8). They were known
when the planner was written, so this is no independent test.
