# Process log notes

Raw dated notes for my process log. One entry per work session: what was decided, what failed, what changed.

## 2026-12-20 (session 1: plan, environment, baseline, guardrail, harness, demo page)

Decided
- Build the agent as a new package `wafer_agent/` that wraps `wafer_sim.cluster.ClusterTool` by composition.
  `cluster.py` was not edited. Reason: the existing scheduler and its 134 tests stay untouched.
- Scope of the first version: single-arm robot, parallel flow, 12 wafers, no load-lock cycling.
- Keep three pictures apart: truth (simulator), tracking (what the controller believes from its commands) and
  sensors (wafer-present readings that can be wrong). A fault is whatever makes them disagree.
- Tie every fault to the n-th process of a chamber instead of to a clock time, so the agent and the baseline meet
  the same fault on the same wafer even when their schedules differ.
- The agent picks from a broad list of commands and a separate code guardrail refuses the unsafe ones. A refused
  proposal counts as a wrong decision. Reason: this makes the agent's mistakes visible instead of hiding them
  behind a list that only contains safe moves.
- The model gets the mechanics of each action and the guardrail rules, and no recovery recipe per fault.
- Make the baseline fair: it passes through the same guardrail, retries a stuck pick once, and raises an alarm on
  any other disagreement instead of crashing a wafer.
- Model output as JSON with a schema (action, reason, confidence). Forced tool choice is not available on the
  default model, so structured output is used.
- One forced move (a processed wafer on the blade goes back to its load lock) is made without a model call and is
  shown as "auto" in the log.
- Replay page is self-contained and draws its own top view. Reason: the existing `web/view.js` needs a full
  JavaScript `ClusterTool`; a recording player is smaller than a shim around it. `web/plot.js` and `web/app.css`
  are reused so the look matches the simulator page.

Failed or went differently than expected
- No API credentials on the machine, so the agent was not run. Everything about the agent is tested with a stub
  only. The results table has baseline numbers and "pending" for the agent.
- First run of the test for a permanently stuck wafer failed: the baseline tried to unload a chamber that had been
  taken offline, got refused three times and called the operator. Fixed by letting the baseline ignore offline
  chambers.
- The baseline reaches 110 wafers per hour on the plain 60 s case; the simulator's own scheduler reaches 126.
  The baseline is weaker than I expected because it never pre-positions the robot. Kept as is and written down in
  the limits.
- Late processes do not separate the two controllers: a first-come-first-served rule simply waits, and that
  works. The late group (L1 to L4) will probably show no gain for the agent. Kept in the scenario set anyway.
- A lost wafer and a dead blade sensor cannot be told apart from the data the controller has. Both end in an
  operator pause for any policy. Written down as a limit instead of being hidden.
- The legend of the throughput plot covered the bars; moved to the top with head room.
- On the page, the pause banner covered a chamber label and the decision log did not scroll to the current line.
  Both fixed after looking at a screenshot.

Changed
- New: `wafer_agent/` (12 files), `web/agent.js`, `web/agent.src.html`, `docs/agent.html`,
  `tests/test_agent_env.py`, `tests/test_agent_policy.py`, `results/`, four files in `docs/`.
- Edited: `requirements.txt` (anthropic), `.gitignore` (live recordings).
- Numbers: 173 tests pass. Baseline over 24 scenarios: 285 of 288 wafers, 25 faults, 9 recovered, 16 operator
  pauses of which 13 avoidable, 0 wrong decisions.

Open
- Run the agent on all 24 scenarios once credentials are set, then fill the "pending" cells.
- Decide the model. Default is Claude Opus 5.5 at low effort.
- Review the design choices listed in `docs/ai-tools-used.md` myself.
- Confirm that this simulator is not part of another competition entry.

## Reflection (to write at the end)

Notes to draw on: where the agent beat the baseline and where it did not; which wrong decisions surprised me;
what I would change in the guardrail; what the assumed operator time does to the result.
