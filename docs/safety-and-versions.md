# Fail-safe, safety notes and versions

Companion to `docs/design-note.md`. YAI Singapore 2026/27, AI Robotics & Smart Devices track. Status: 2026-12-21.
Simulation only.

## Fail-safe and safety notes

- The model never moves the robot. Every proposal goes through the guardrail, and the simulator's own interlock
  stops a place onto a wafer even if a rule missed it (`test_interlock_catches_a_place_onto_a_wafer`).
- Rules and the test that checks each one (`tests/test_agent_env.py`, `tests/test_agent_policy.py`):

| Rule | What it stops | Why | Test |
|---|---|---|---|
| G0 | An action that is not on the list | The model can name anything | `test_guardrail_blocks_deadlock_and_occupied_chamber` |
| G1 | Any move while a wafer cannot be located or identified | A lost wafer can only be recovered by a person | `test_dropped_wafer_forces_an_operator_pause` |
| G2 | A move when tracking and sensors disagree on the blade or the target | The robot could drop or crush a wafer | `test_transient_misread_clears_on_recheck` |
| G3 | A place into a chamber that is not online, idle and empty by both tracking and sensor | Wafer on wafer; a backstop, since the action list already leaves busy chambers out | `test_guardrail_refuses_a_place_into_a_busy_chamber` (state built by hand) |
| G4 | Picking a new wafer when no chamber is free | A single arm holding a wafer it cannot place deadlocks | `test_guardrail_blocks_deadlock_and_occupied_chamber` |
| G5 | Trusting the sensors over tracking before a second reading | One misread must not rewrite the wafer map | `test_stuck_wafer_recovers_by_retry` |
| G6 | Acting on a confidence below 0.6 | An unsure answer goes to a person. Agent v2 checks G6 before G1 to G5 and G7; v3 checks it last, so an unsafe proposal is refused and asked again first | `test_low_confidence_pauses_for_the_operator`, `test_version_3_refuses_a_low_confidence_unsafe_move_and_asks_again` |
| G7 | Bringing a chamber back while tracking and its sensor disagree | A wafer may still be inside | `test_guardrail_keeps_a_chamber_offline_until_its_sensor_agrees` |

- Safe defaults: a refused or unreadable model answer becomes "ask the operator" with confidence 0; three refused
  proposals in a row pause the tool; a watchdog pauses after 12 decisions without moving a wafer while no chamber
  is processing.
- Not covered: a network or API error ends the run with an error; no operator pause is logged. On a
  real tool the agent would first only advise, and the tool's own scheduler and interlocks would stay in charge.
- The prompt holds only tool state; no personal data goes to the model. The API key stays in the user environment,
  never in a page or the repository.

## Versions

| Version | Date | What changed | Tested on | Result |
|---|---|---|---|---|
| Baseline (non-AI) | 2026-12-20 | First come, first served; one pick retry; alarm on any other disagreement | 24 scenarios | 12 of 24 successful, 13 false alarms |
| Agent v1 | 2026-12-20 | Action mechanics and the guardrail rules in the prompt, no facts about faults | S2 only (test run) | Called the operator for a stuck wafer: 1 false alarm (`results/history/S2_agent_prompt1.json`) |
| Agent v2 | 2026-12-20 | Four facts about faults (stuck, lost, misread, late) added to the prompt; answer cache per scenario; a fault-layer bug fixed | 24 scenarios × 4 runs | 65 of 96 successful, 9 to 12 false alarms per run |
| Agent v3 | 2026-12-21 | The answer gives the reason before the action; the guardrail checks its hard rules before the confidence rule (`docs/v3-test-plan.md`, written before the runs) | 6 new scenarios × 1 run (v2 alongside), then the 24 × 1 run | Check set: 6 of 6, as v2. Test set: 17 of 24, 7 false alarms, 0 unsafe proposals (v2: 15 to 17, 9 to 12, 3 to 4 per run) |

Version 3 is the newest tested version; the online demo replays version 2, because version 3 only tied it on the
check set (the rule in `docs/v3-test-plan.md` asked for better). Comparison: `results/versions/compare.md`.

Limits and assumptions: `docs/known-limits.md`. Test plan and every trial: `results/trials.md`.
