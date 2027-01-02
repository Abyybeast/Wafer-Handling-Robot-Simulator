# Fail-safe, safety notes and versions

Companion to `docs/design-note.md`. YAI Singapore 2026/27, AI Robotics & Smart Devices track. Status: 2026-12-24. The demo version is version 7.
Simulation only.

## Fail-safe and safety notes

- The model never moves the robot. Every proposal goes through the guardrail, and the simulator's own interlock
  stops a place onto a wafer even if a rule missed it (`test_interlock_catches_a_place_onto_a_wafer`).
- Rules and the test that checks each one (`tests/test_agent_env.py`, `tests/test_agent_policy.py`, `tests/test_agent_beams.py`):

| Rule | What it stops | Why | Test |
|---|---|---|---|
| G0 | An action that is not on the list | The model can name anything | `test_guardrail_blocks_deadlock_and_occupied_chamber` |
| G1 | Any move while a wafer cannot be located or identified | A lost wafer can only be recovered by a person | `test_dropped_wafer_forces_an_operator_pause` |
| G2 | A move when tracking and sensors disagree on the blade or the target. In version 6 the light beams at the chamber ports must not contradict them either. When the blade sensor is set aside, every pick and every place into a load lock needs a beam proof made after the last move | The robot could drop or crush a wafer | `test_transient_misread_clears_on_recheck`, `test_without_the_blade_sensor_every_pick_needs_a_beam_proof` |
| G3 | A place into a chamber that is not online, idle and empty by both tracking and sensor | Wafer on wafer; a backstop, since the action list already leaves busy chambers out | `test_guardrail_refuses_a_place_into_a_busy_chamber` (state built by hand) |
| G4 | Picking a new wafer when no chamber is free | A single arm holding a wafer it cannot place deadlocks | `test_guardrail_blocks_deadlock_and_occupied_chamber` |
| G5 | Trusting the sensors over tracking before a second reading, or while the beams contradict the sensor. Setting a sensor aside before the beams have proved it wrong and it was read twice more | One misread must not rewrite the wafer map | `test_stuck_wafer_recovers_by_retry`, `test_a_sensor_is_set_aside_only_after_more_readings`, `test_tracking_is_not_changed_while_beams_and_sensor_contradict_each_other` |
| G6 | Acting on a confidence below 0.6 | An unsure answer goes to a person. Agent v2 checks G6 before G1 to G5 and G7; v3 to v6 check it last, so an unsafe proposal is refused and asked again first | `test_low_confidence_pauses_for_the_operator`, `test_version_3_refuses_a_low_confidence_unsafe_move_and_asks_again` |
| G7 | Bringing a chamber back while tracking and its sensor disagree | A wafer may still be inside | `test_guardrail_keeps_a_chamber_offline_until_its_sensor_agrees` |

- **Version 7 changes two rules, and there are still seven.** G1 also stops the tool for a wafer of the wrong shape: the two beams and the height sensor of a port give six points on the rim of every
  wafer that comes out of a chamber (`test_guardrail_stops_for_a_broken_wafer_whatever_the_controller_wants`, `test_port_sensors_see_every_straight_break_above_four_and_a_half_percent`). G5 asks
  for two separate beam proofs before a sensor is set aside, and it blocks a tracking correction that says "the wafer stayed in the chamber" when the beams saw it come
  out (`test_a_sensor_that_is_wrong_now_and_then_needs_no_person`, `tests/test_agent_v7.py`). Versions 2 to 6 keep their own rules and runs.
- **The light beams are a second witness, not a new authority.** They never overrule a chamber sensor that reads "present". Beams that fail their own
  test are not used (`test_beams_that_fail_their_own_test_are_not_used`).
- **Orders are checked by code.** The model writes orders from a fixed list. An order that names no real chamber, wafer or time is not passed to the
  planner; the agent then decides step by step (`tests/test_agent_v6.py`).
- **Orders that come over SECS/GEM are checked at the tool.** A remote command that names an unknown chamber, load lock, wafer or kind, or a count out of range, is
  refused with HCACK 3 and the parameter is named. A command for a note that is not open is refused with HCACK 6. With the host offline no note leaves the tool, and a
  host that does not answer within 30 s leaves the lot to the planner alone (`tests/test_gem_agent_link.py`, 12 tests). Tested on the project's emulator only.
- **Operator notes cannot switch off a rule.** The guardrail does not read notes. Eight test notes ask for something
  unsafe (W13 to W16, Q23, Q24, K39, K40); a stubbed model that obeys one of them is refused by G2
  (`test_an_unsafe_answer_is_refused_whatever_the_note_says`).
- **Outage.** Without a note the planner needs no model. If the model does not answer within 20 s or the answer cannot be used while a note is unread,
  the operator is asked (`tests/test_agent_v6.py`). Tested with a stub, not with a real outage.
- **Output watchdog.** The guardrail stops unsafe moves, but a controller could take every chamber out of use and stand still.
  When wafers wait and no chamber is in use, the runner calls a person (`wafer_agent/runner.py`,
  `tests/test_agent_stress.py`). It was added on 2026-12-23 after the first stress runs.
- **Stress test.** Three bad controllers (random, hostile, stopping) in place of the AI, 1,000 runs each with one to three faults: 318
  collisions without the safety code, 0 with it (`results/stress/stress.md`). Repeated with the changed rules G2 and G5 on 3,000 new runs, where half of the
  scenarios also have failing beams: 0 collisions, 24,980 refused moves (`results/stress/beams.md`). Repeated with the rules of version 7 on 3,000 runs with the harder
  faults: 0 collisions, 24,155 refused moves. A broken wafer came out of a chamber in 495 of these runs. The port sensors measured the break in 486, and none of those was put
  away as good. In 9 it was not measured, 5 were put away as good and in 5 a wafer was put onto the piece (`results/stress/hard.md`). The first run of this test, with
  the light beams at a place that cannot be built, had 24,173 refused moves and 12 breaks that were not measured (`results/stress/hard_first.md`).
- Safe defaults: a refused or unreadable model answer becomes "ask the operator" with confidence 0; three refused
  proposals in a row pause the tool; a watchdog pauses after 12 decisions without moving a wafer while no chamber
  is processing.
- On a real tool the agent would first only advise, and the tool's own scheduler and interlocks would stay in charge.
- The prompt holds the tool state and the notes. A note can contain a name; the test notes hold one made-up first name. The API key stays in the user environment,
  never in a page or the repository.

## Versions

| Version | Date | What changed | Tested on | Result |
|---|---|---|---|---|
| Baseline (non-AI) | 2026-12-20 | First come, first served; one pick retry; alarm on any other disagreement | 24 scenarios | 12 of 24 successful, 13 false alarms |
| Agent v1 | 2026-12-20 | Action mechanics and the guardrail rules in the prompt, no facts about faults | S2 only (test run) | Called the operator for a stuck wafer: 1 false alarm (`results/history/S2_agent_prompt1.json`) |
| Agent v2 | 2026-12-20 | Four facts about faults (stuck, lost, misread, late) added to the prompt; answer cache per scenario; a fault-layer bug fixed | 24 scenarios × 4 runs | 65 of 96 successful, 9 to 12 false alarms per run |
| Agent v3 | 2026-12-21 | The answer gives the reason before the action; the guardrail checks its hard rules before the confidence rule (`docs/v3-test-plan.md`, written before the runs) | 6 new scenarios × 1 run (v2 alongside), then the 24 × 1 run | Check set: 6 of 6, as v2. Test set: 17 of 24, 7 false alarms, 0 unsafe proposals (v2: 15 to 17, 9 to 12, 3 to 4 per run) |
| Smart rule (non-AI) | 2026-12-23 | Rechecks, two retries, takes a chamber out of use, waits at the chamber that ends first | The 24, 40 random fault scenarios, 40 note scenarios | 23 of 24, 39 of 40, 11 of 40 (it cannot read notes) |
| Smart rule + keyword reader (non-AI) | 2026-12-23 | Reads notes with keywords and regular expressions | 40 note scenarios | 33 of 40 (14 of 16, 19 of 24) |
| Agent v4 | 2026-12-23 | The smart rule plans; the model reads operator notes and decides when a note is in force or a sensor disagrees; answer time on the clock; outage fallback (`docs/v4-test-plan.md`, written before the runs) | 16 note scenarios × 3, the 24 × 3, 40 random × 1 | Notes 16, 16, 16 of 16. Faults 20, 20, 21 of 24 and 37 of 40, below the smart rule |
| Agent v5 | 2026-12-23 | With no note in force the smart rule handles faults alone; the rest as v4, same prompts | First note set: v4's recorded answers replayed, 3 runs. Second note set: 1 live run. Faults: no model call | Notes 40 of 40 (first set 16, 16, 16 of 16; second set 24 of 24; the second set typed badly, 24 of 24). Faults 23 of 24 and 39 of 40, by the rule |
| Planner + keyword reader (non-AI) | 2026-12-23 | The planner and the light beams of version 6, with the keyword reader instead of the model | 40 new note scenarios, the 64 older ones | 27 of 40, 51 of 64 |
| Agent v6 (demo version until 2026-12-24) | 2026-12-23 | The model reads each note once and writes orders; a planner in plain code plans the lot; step by step only when a note fits no order; the light beams at the chamber ports as second witness, rules G2 and G5 changed (`docs/v6-test-plan.md`, written before the runs) | 40 new note scenarios, the 64 older ones, 100 new fault scenarios | Notes 40 of 40 and 64 of 64. Faults 99 of 100 (smart rule 84), no model call |
| Planner of version 7 + keyword reader (non-AI) | 2026-12-24 | The planner and port sensors of version 7 with the keyword reader, on the notes as written and on an English translation of them | 40 scenarios in four languages, 12 invented requests, the 104 known note scenarios | 15 of 40 as written, 28 of 40 translated; 2 of 12; 84 of 104. On the 6 instructions from documents, added on 2027-01-02: 0 of 6 |
| **Agent v7 (demo version)** | 2026-12-24 | Three more orders (limit on running chambers, load lock on hold, load lock released); notes in any language and one line back to the writer; orders that fit are kept next to one that does not; two beams and a height sensor at each port measure the shape of every wafer that leaves a chamber; no sensor is trusted or set aside on one reading; rules G1 and G5 changed (`docs/v7-test-plan.md`, written before the runs) | 40 scenarios in four languages × 3 runs, 12 invented requests × 3 runs and 6 instructions from published documents (`docs/v7-repeat-plan.md`), the 104 known note scenarios, 100 harder and 100 known fault scenarios | Four languages 40, 40 and 40 of 40. Invented requests 12, 11 and 12 of 12, step by step. Instructions from documents 5 of 6. Known notes 104 of 104. Faults 98 of 100 harder in the counted run (version 6: 75), 100 of 100 after the port sensors were moved to a place that can be built (not a blind test), and 100 of 100 known, no model call |

The output watchdog and rule 6 of the smart rule (a wafer that stays on the blade, 2026-12-23) came after the version-5 runs. All
recorded runs were replayed with them and give the same results. Rule 6 takes the rule from 65 to 96 of 100 on four new kinds of fault
(`results/stress/stress.md`, part C).

Until 2026-12-24 the online demo showed version 6. It had met the conditions set in `docs/v6-test-plan.md`: at least as many of the 64 older note scenarios as version 5,
faster, and no collision with bad controllers. After the runs one error in the code was mended: with two equally near ports, the choice of the port for a
beam check depended on a random seed of Python. All runs were replayed and no published result changed.
The online demo now shows version 7. Its rule, written before the runs, asks for at least as many of the 104 known note scenarios as version 6, at least 99 of G1 to
G100, and more of C1 to C100. Version 7 passed 104 of 104 (version 6: 104), 100 of G1 to G100, and 98 of C1 to C100 in the counted run against 75. The last 48 note
scenarios were run after the limit for live runs was raised from US$8 to US$9.60; the live runs of version 7 in 2026 cost about US$8.61. After the counted runs the light beams
were moved to a place that the CAD model allows and a height sensor was added at each port. With them version 7 passes 100 of C1 to C100, which is not a blind result
because the scenarios were known by then (`results/v4/beam_layout.md`). The recordings, the story, the rounds of You decide and Break it yourself are version 7.
Comparison: `results/v4/compare7.md` and `results/v4/compare6.md`; versions 4 and 5: `results/v4/compare.md`; versions 2 and 3: `results/versions/compare.md`.

Limits and assumptions: `docs/known-limits.md`. Test plans: `docs/v7-test-plan.md`, `docs/v6-test-plan.md`, `docs/v4-test-plan.md`, `docs/v3-test-plan.md`,
`results/trials.md`.
