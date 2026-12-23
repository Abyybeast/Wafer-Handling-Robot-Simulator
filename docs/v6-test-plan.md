# Test plan: agent version 6

Written on 2026-12-23 and committed before the wording of the new notes exists and before any counted run. The prompt was tried on eight
practice notes (V1 to V8, `DEV6` in `wafer_agent/scenarios.py`) and is frozen with this commit.

## Why a new version

Version 5 is right on all 64 note scenarios so far, but it has two weak points.

1. **The robot waits for the model.** While a note is in force the model decides almost every step. Per lot the robot stands still for 34 s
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
