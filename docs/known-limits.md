# Known limits

Status: 2026-12-21.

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
| Model answer time | not on the simulated clock | A real tool would lose this time on every decision. It is recorded per run (`agent.mean_latency_s` in each recording). |

## Limits of the fault model

- Six fault kinds, each a single event with a clear signature. Real tools show slow drift and several weak
  signals at once.
- A misread sensor inverts its reading for a fixed number of readings. Intermittent or noisy sensors are not
  modelled.
- A lost wafer and a failed blade sensor look the same to the controller (scenarios D1, D2 and B3). No policy can
  tell them apart from the data given, so asking the operator is the only safe answer in both.
- Process lateness is a single multiplier on one process run.

## Limits of the comparison

- The baseline is simple on purpose: first come, first served, one pick retry, alarm on any other disagreement.
  A longer rule list could recover several of these faults without a model. The comparison shows what the agent
  adds over this baseline, not over the best possible rule set.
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
- The model sees chamber and wafer numbers only. Nothing in the prompt comes from outside the simulator, so
  prompt injection through tool data was not tested.

## Cost and dependence

- Live agent runs need Anthropic API credentials and network access. The replay page does not.
- Cost and answer time per decision depend on the model chosen (`WAFER_AGENT_MODEL`). Measured on 2026-12-20: 983 calls for 24 scenarios, mean answer time 1.9 s,
  about 6 US dollars at list price (estimate from token counts).

## Limits of the showcase page

- `docs/showcase.html` shows the tool in a fab bay. The neighbour tools, walls, floor and person are illustrative
  boxes (sizes in `tools/showcase/scene.json`) and copy no real tool or building.
- The walkthrough replays one recorded run (S3, run 0). The KPI ranges cover all 4 runs.
- The robot in the 3D view moves by the arm kinematics of the CAD renders, at the angle and reach recorded in the
  run. The flow dots move at the mean rates of 24 runs, compressed so that 60 s on screen show 1 h of tool time.
- The page draws with WebGL and no outside library, so it needs a browser with WebGL. The CAD meshes are not
  decimated: the page is 1.8 MB.
