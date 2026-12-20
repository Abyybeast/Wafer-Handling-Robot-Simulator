# Known limits

Status: 2026-12-20.

## What was not tested

- **No real hardware.** Robot, chambers and sensors are simulated (`wafer_sim/cluster.py` plus the fault layer in
  `wafer_agent/env.py`).
- **The agent has not been run against the model yet.** Until `python -m wafer_agent.harness` has run with API
  credentials, every statement about the agent's behaviour is a design intent, not a result.
- **One run per scenario.** A language model can answer differently on another run. The published run is cached
  (`results/llm_cache.json`) so it can be replayed exactly, but the spread between runs is not measured.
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
  operator after the run.

## Limits of the guardrail

- The guardrail checks tracking against sensors. When both are wrong in the same way it cannot see the problem;
  the simulated interlock, which uses the truth, is the last line and its hits are logged as wrong decisions.
- The confidence threshold (0.6) relies on the model reporting its own confidence honestly. This is not
  calibrated.
- The model sees chamber and wafer numbers only. Nothing in the prompt comes from outside the simulator, so
  prompt injection through tool data was not tested.

## Cost and dependence

- Live agent runs need Anthropic API credentials and network access. The replay page does not.
- Cost and answer time per decision depend on the model chosen (`WAFER_AGENT_MODEL`). They will be reported after
  the first full run.
