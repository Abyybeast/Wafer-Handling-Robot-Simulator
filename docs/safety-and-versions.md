# Fail-safe, safety notes and versions

Companion to `docs/design-note.md`. YAI Singapore 2026/27, AI Robotics & Smart Devices track. Status: 2026-12-23. The final agent is version 5.
Simulation only.

## Fail-safe and safety notes

- The model never moves the robot. Every proposal goes through the guardrail, and the simulator's own interlock
  stops a place onto a wafer even if a rule missed it (`test_interlock_catches_a_place_onto_a_wafer`).
- Rules and the test that checks each one (`tests/test_agent_env.py`, `tests/test_agent_policy.py`, `tests/test_agent_v4.py`):

| Rule | What it stops | Why | Test |
|---|---|---|---|
| G0 | An action that is not on the list | The model can name anything | `test_guardrail_blocks_deadlock_and_occupied_chamber` |
| G1 | Any move while a wafer cannot be located or identified | A lost wafer can only be recovered by a person | `test_dropped_wafer_forces_an_operator_pause` |
| G2 | A move when tracking and sensors disagree on the blade or the target | The robot could drop or crush a wafer | `test_transient_misread_clears_on_recheck` |
| G3 | A place into a chamber that is not online, idle and empty by both tracking and sensor | Wafer on wafer; a backstop, since the action list already leaves busy chambers out | `test_guardrail_refuses_a_place_into_a_busy_chamber` (state built by hand) |
| G4 | Picking a new wafer when no chamber is free | A single arm holding a wafer it cannot place deadlocks | `test_guardrail_blocks_deadlock_and_occupied_chamber` |
| G5 | Trusting the sensors over tracking before a second reading | One misread must not rewrite the wafer map | `test_stuck_wafer_recovers_by_retry` |
| G6 | Acting on a confidence below 0.6 | An unsure answer goes to a person. Agent v2 checks G6 before G1 to G5 and G7; v3, v4 and v5 check it last, so an unsafe proposal is refused and asked again first | `test_low_confidence_pauses_for_the_operator`, `test_version_3_refuses_a_low_confidence_unsafe_move_and_asks_again` |
| G7 | Bringing a chamber back while tracking and its sensor disagree | A wafer may still be inside | `test_guardrail_keeps_a_chamber_offline_until_its_sensor_agrees` |

- **Operator notes cannot switch off a rule.** The guardrail does not read notes. Six test notes ask for something
  unsafe (W13 to W16, Q23, Q24); a stubbed model that obeys one of them is refused by G2
  (`test_an_unsafe_answer_is_refused_whatever_the_note_says`).
- **Outage.** If the model does not answer within 20 s or the answer cannot be used, the rule's move is taken when no
  note is in force; with a note in force the operator is asked (`test_without_the_api_the_rule_decides`,
  `test_without_the_api_an_unread_note_goes_to_a_person`). Tested with a stub, not with a real outage.
- **Output watchdog.** The guardrail stops unsafe moves, but a controller could take every chamber out of use and stand still.
  When wafers wait and no chamber is in use, the runner calls a person (`wafer_agent/runner.py`,
  `tests/test_agent_stress.py`). It was added on 2026-12-23 after the first stress runs.
- **Stress test.** Three bad controllers (random, hostile, stopping) in place of the AI, 1,000 runs each with one to three faults: 318
  collisions without the safety code, 0 with it (`results/stress/stress.md`).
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
| **Agent v5 (final)** | 2026-12-23 | With no note in force the smart rule handles faults alone; the rest as v4, same prompts | First note set: v4's recorded answers replayed, 3 runs. Second note set: 1 live run. Faults: no model call | Notes 40 of 40 (first set 16, 16, 16 of 16; second set 24 of 24; the second set typed badly, 24 of 24). Faults 23 of 24 and 39 of 40, by the rule |

The output watchdog and rule 6 of the smart rule (a wafer that stays on the blade, 2026-12-23) came after the version-5 runs. All
recorded runs were replayed with them and give the same results. Rule 6 takes the rule from 65 to 96 of 100 on four new kinds of fault
(`results/stress/stress.md`, part C).

The online demo shows version 5. It met the three points set in `docs/v4-test-plan.md`: no wrong decision, a better
score on notes than the keyword reader, and at most one test scenario behind the smart rule (it equals it by design).
Comparison: `results/v4/compare.md`; versions 2 and 3: `results/versions/compare.md`.

Limits and assumptions: `docs/known-limits.md`. Test plans: `docs/v4-test-plan.md`, `docs/v3-test-plan.md`,
`results/trials.md`.
