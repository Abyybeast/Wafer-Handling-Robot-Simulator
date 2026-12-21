# Test plan for agent version 3

Written on 2026-12-21, before any version-3 run, and committed before the first one. The results go to
`results/versions/` and are summed up in `results/versions/compare.md`.

## What version 3 changes, and why

Version 2 failed 19 of its 32 visits to one state, all in scenarios with equal 60 s recipes (B2, B3, D1, L2, N1, S2,
S3), at t = 201 s with 6 wafers done and all three chambers busy. In 15 of the 19, the model proposed
`pick_ll:LL-B` with a confidence of 0.0 to 0.3. Its own reason said that move would deadlock the robot and named the
right move: wait, or go to PM1. The other 4 were answers the code could not use, which also stop the tool.

Two causes, two changes. Claude Code found the pattern in the 96 recordings and proposed four options; I chose
these two:

- **A. Reason before action.** The answer's JSON asked for the action first and the reason second, so the action
  was written before the model had put its reasoning into words. Version 3 asks for the reason first, then the
  action, then the confidence (the system prompt's answer list and the JSON schema).
- **B. Hard rules before the confidence rule.** The guardrail checked confidence (G6) before the deadlock rule (G4).
  An unsafe proposal with low confidence therefore stopped the tool for the operator instead of being refused and
  asked again. Version 3 checks G1 to G5 and G7 first; G6 comes last. The one guardrail line in the system prompt
  that describes G6 says so.

Nothing else changes: same model (`claude-opus-5-5`), effort low, same observation, action list, history and
fault facts. Version 2 stays selectable and replays from its cache unchanged.

## The test set is no longer independent for version 3

I chose these changes after reading version 2's failures on the 24-scenario test set. A better score there would
partly reflect that. The fair check is a set of scenarios no controller has run before.

## Check set (new, `CHECK` in `wafer_agent/scenarios.py`)

12 wafers each, as in the test set. No scenario uses equal 60 s recipes, so the states where all chambers are busy
are new states.

| Id | Recipes (s) | Planted fault | Seed |
|---|---|---|---|
| X1 | 50 / 50 / 50 | none | 811 |
| X2 | 70 / 70 / 70 | none | 812 |
| X3 | 60 / 60 / 75 | none | 813 |
| X4 | 50 / 50 / 50 | wafer sticks once | 814 |
| X5 | 70 / 70 / 70 | blade sensor misreads twice | 815 |
| X6 | 55 / 55 / 55 | chamber sensor reads empty once during a process | 816 |

## Runs

| Set | Controller | Runs | Model calls (estimate) |
|---|---|---|---|
| Check set | baseline | 1 (deterministic) | 0 |
| Check set | agent version 2 | 1 | about 250 |
| Check set | agent version 3 | 1 | about 250 |
| Test set (24) | agent version 3 | 1 | about 1,000 |

Budget: about 1,500 calls. Run 0 of version 2 used 860 k input, 88 k output and 1.4 M cache-read tokens for 983
calls, about US$5.5 at US$4 / US$20 / US$0.20 per million tokens, so 1,500 calls cost about US$8.5 (estimate).
I stop and ask before the test-set run if the check-set runs project a total above US$11.

## Metrics

The same definitions as `results/trials.md`, unchanged:

- **Success**: the lot finished, no wafer scrapped except one a planted drop fault threw off the blade, no wrong
  decision, tracking matches the simulator's truth at the end, no avoidable operator pause.
- **False alarm**: an avoidable operator pause.
- **Wrong decision**: a proposal the guardrail refused, or a command the simulator's interlock stopped.
- Wafers per hour, response time (wall-clock time of one model answer).

Added for this test, to see which change did what:

- low-confidence pauses (G6);
- proposals refused by the guardrail, per rule;
- refused proposals whose confidence was below 0.6, which version 2's rule order would have paused instead.

## What I expect, written before the runs

- A cuts the low-confidence pauses and the G4 refusals together, because the model's action follows its reason.
- B turns any low-confidence unsafe proposal that remains into a refusal and a second ask. That removes a false
  alarm but adds a wrong decision, so B alone does not raise the success count. It does avoid a 120 s stop.
- If version 3 still often proposes `pick_ll` when no chamber is free, A did not work.

## How I will judge it

- All results are reported, better or worse, in `results/versions/compare.md`, `results/trials.md` and the versions
  table in `docs/safety-and-versions.md`.
- One run per version on 6 scenarios is a small sample. Version 2's success count on the test set varied from 15
  to 17 of 24 between runs, so a difference of one or two trials can be chance.
- The online demo keeps replaying version 2 unless version 3 does at least as well on both sets: more successful
  check-set trials than version 2 (or as many, with fewer false alarms plus wrong decisions), and at least 17 of 24
  on the test set. Switching the demo is a separate step that I decide.
