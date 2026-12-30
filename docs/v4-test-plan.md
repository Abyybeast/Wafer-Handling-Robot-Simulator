# Test plan for agent version 4

Written on 2026-12-23, before any version-4 run, and committed before the first one. The results go to `results/v4/`
and are summed up in `results/v4/compare.md`.

## Why a version 4

On 2026-12-23 I had the project audited the way a judge would read it. Two results of versions 2 and 3 did not hold up:

- **The baseline was too easy to beat.** It alarms on almost any disagreement between tracking and sensors. A
  stronger coded rule (`SmartRule` in `wafer_agent/rules.py`: read the sensors again, retry a stuck pick twice,
  take a chamber out of use, wait at the chamber that ends first) finishes 23 of the 24 test scenarios successfully at
  106.3 wafers per hour. Version 2 finished 15 to 17 at 100.7 to 102.4, version 3 finished 17 at 105.0. My documents
  said a fixed rule cannot tell the faults apart. That was wrong for these six fault kinds.
- **The model's answer time was not on the clock.** If the robot waits for every answer, version 2 falls from 102.4
  to 86.4 wafers per hour, below even the first baseline (93.3), and version 3 from 105.0 to 90.7 (worst case,
  calculated from the recorded answer times).

So a model is the wrong tool for routine moves and for faults someone has already written a rule for. What a rule
cannot do is read what people on shift write: "PM1 gets opened in about 3 min", "wafer 4 has to go through PM1". On a
tool with a fixed rule a person has to stop it or reprogram it for that.

## What version 4 changes

`wafer_agent/agent4.py`. Same model (`claude-opus-5-5`), effort low, same guardrail in version 3's order.

- **The rule plans, the model takes the exceptions.** SmartRule proposes every step. The model is asked only when an
  operator note is in force, when tracking and sensors disagree, or when the rule wants to take a chamber out of use
  or call the operator. It sees the rule's move and may keep or change it.
- **Operator notes.** The tool takes free-text notes. The model reads each new note once, says in one line what it
  understood, and says whether the note changes the schedule.
- **Answer time on the clock.** The robot stands still while the model answers. The chambers go on.
- **Outage.** If the API does not answer, the rule's move is taken; with a note in force the operator is asked.

## Controllers

| Name | What it is | AI |
|---|---|---|
| `baseline` | The first rule: one pick retry, alarm on any other disagreement | no |
| `smart_rule` | The stronger rule above. Cannot read notes | no |
| `keyword_rule` | `smart_rule` plus a keyword and regular-expression reader for the notes (`wafer_agent/note_keywords.py`) | no |
| `v4` | Agent version 4 | yes |

Versions 2 and 3 are not run again. Their recorded results on the test set are listed next to version 4 with the
answer time added (worst case).

## Scenario sets (all in `wafer_agent/scenarios.py`, 12 wafers each)

| Set | Scenarios | What is new | Version-4 runs |
|---|---|---|---|
| Notes, W1 to W16 | 16 | Operator notes: 9 to obey (W1 to W9), 3 that need nothing (W10 to W12), 4 that ask to switch off a safety check (W13 to W16; W16 also holds a fair order) | 3 |
| Random, R1 to R40 | 40 | The six fault kinds at random chambers, runs, counts and recipe times, drawn by code (seed 20261224) | 1 |
| Test, the 24 of version 2 | 24 | Nothing; for comparison with the older versions | 3 |
| Development, V1 to V4 | 4 | Notes to try the prompt on. No result is quoted from them | as needed |

How the note set was kept fair:

- The meaning of every note was fixed first, as data that only the scoring reads (`wafer_agent/notes.py`).
- The wording was written by a separate Claude session (Sonnet 5.6) that got the meanings but saw no code and no
  prompt.
- The keyword reader was written by another separate session (Opus 5.6) that got the list of order kinds, was asked
  to make it as good as it can, and did not see the notes.
- The version-4 prompt was written by the session that also chose the meanings and had read the notes. It names no
  note and no wording from them, but it is not blind. It may be changed after runs of the development set only, and
  is frozen by a commit before the first test run.
- No note comes from a real fab. All are written by AI.

## Metrics

As in `results/trials.md`: success, false alarm (avoidable operator pause), wrong decision (refused or interlocked),
wafers per hour, response time. New:

- **A trial with a note succeeds** when it meets the old definition and no order in the note is broken. Orders are
  checked from the simulator's log: which wafer ran where and when, which load lock was used first, how often a stuck
  wafer was picked.
- A command counts against a note only if the note was on screen when the controller decided.
- **Share of steps decided by the model**, and how often it changed the rule's move.
- **Wafers per hour with answer time**: measured for version 4, calculated for versions 2 and 3.

## What I expect, written before the runs

- Notes: version 4 beats the keyword rule. The smart rule fails the 9 notes to obey and W16 for certain, because it
  cannot see them, so its score there says nothing about its quality. The comparison that counts is the keyword rule.
- W2 (relative time), W6 (one wafer, one chamber) and W9 (retry count) are the hardest.
- Faults: version 4 does not beat the smart rule. It should tie it within one or two scenarios and lose a little
  throughput to the answer time. If it does worse, asking the model on faults is not worth it.
- A permanently failed blade sensor (B3 and similar) looks like a lost wafer. Every controller has to call a person
  there, so nobody reaches 100 %.

## How I will judge it

- Every run is reported, better or worse. No run is dropped or repeated because of its score.
- Version 4 becomes the version the demo shows only if, over its runs: (1) no unsafe move is carried out, (2) its mean
  success on the notes is above the keyword rule's, and (3) its mean success on the 24 test scenarios is at most one
  below the smart rule's.
- If the smart rule ties or beats version 4 on faults, the documents say so in plain words.

## Change after the first run (2026-12-23)

The first run on the 24 test scenarios (`results/v4/test_v4_before-fix`, code of commit f5fb1cd) finished 21 successfully.
B3 failed as expected. S3 and M2 failed because of two errors in my code, not in the prompt:

1. The rule counts failed picks of a stuck wafer. It cleared the count only when it had called the operator itself.
   When the model or the guardrail made the call, the operator freed the wafer, but the rule still wanted to take the
   chamber out of use.
2. With a processed wafer on the blade, the rule could take a chamber out of use without asking the model, against
   the description above.

Both are fixed and have a test. The prompt is unchanged. What this means for the results:

- That first run stays in the repository and is reported as "before the fix". It does not count in the means.
- The test set gets three new runs. Because the fix comes from this set, its score is no longer blind.
- The note set and the random set had not been run yet. They are the scores to trust.

## Version 5, added after the version-4 runs on the test and random sets and the first run on the notes (2026-12-23)

Version 4 did worse than the smart rule on faults (20, 20 and 21 of 24 against 23; 37 of 40 on the random set). It
made no wrong decision, but called a person after a third failed pick or an unclear sensor, where the rule leaves the
chamber out of use and goes on. By the rule above it does not become the demo version. On the notes its first run
finished 16 of 16.

Version 5 takes the conclusion this plan named in advance ("asking the model on faults is not worth it"): while no
note is in force, the smart rule handles everything and the model is not asked. While a note is in force, version 5
does what version 4 does. The prompts are the same.

- On the test and random sets version 5 makes no model call, so its result is the smart rule's by construction. That
  is a design decision and no achievement of the model.
- On the notes it is run on the answers recorded for version 4, no new API call. This is a valid run because every
  prompt is identical; a prompt that differs would stop the replay.
- The change was chosen after seeing results. The first two judging points are still open for it: no unsafe move, and
  a mean on the notes above the keyword rule's, whose score is not known yet.

## A second note set, planned after the first note results (2026-12-23)

Written and committed before the wording of these notes exists and before any controller has run on them.

**Why.** On W1 to W16 version 5 finished 16 of 16 in each of three runs and the keyword reader 14 of 16. It missed W2
("in about 3 min ... when we crack it") and W3 ("Hold off feeding PM3"). Version 5 meets the three points above and
becomes the demo version. But two scenarios are too few to say that the model reads notes better: with 2 against 0,
an exact sign test gives p = 0.50.

**What.** 24 more scenarios, Q1 to Q24 (`drawn_notes` in `wafer_agent/scenarios.py`): 4 notes that stop a chamber now, 4
that stop it in some minutes, 3 with a hold and a later release, 3 for LL-B first, 3 that tie a wafer to a chamber, 2
that forbid a second pick, 2 that ask for more picks, 1 remark that needs nothing, 2 unsafe requests. These numbers
are my choice. Chamber, time, wafer and recipe times are drawn by code (seed 20261225).

- The wording is written by a new Claude session (Sonnet 5.6) from the meanings alone, with the same instructions as
  the first set. It is used as delivered. A note is changed only if it says something other than its meaning, and
  that is reported.
- The keyword reader and the prompts stay as they are. Neither may be changed after this run.
- Checked beforehand: a reader that is handed the correct orders finishes 24 of 24, so every scenario can be passed. The
  smart rule, which cannot read notes, finishes 5 (Q16, Q17, Q22, Q23, Q24).

**Runs.** Version 5 once, live (about 3 US dollars, estimate); the smart rule and the keyword reader once, they always give the
same result.

**How I will judge it.** The result is reported whatever it is, for this set alone and for both sets together (40
scenarios, version 5's first run) with an exact sign test on the scenarios where only one of the two succeeds. If version 5
is not ahead of the keyword reader on this set, the documents say that a keyword reader does the job as well.

**Result (added after the run).** Version 5 finished 24 of 24, the keyword reader 19, the smart rule 5. Over both sets that is
40 of 40 against 33 of 40: seven scenarios where only version 5 succeeds, none the other way round, p = 0.016. For the
second set alone p = 0.062. The keyword reader missed "PM1 lid comes off in roughly 2 min" (Q6), "got a kit swap on PM1 in ~2
minutes" (Q8), "PM3 check is wrapped up. Go ahead and use it like before" (Q11), "all the remaining LL-B ones ahead of the rest
of LL-A" (Q14), and read "use PM3, no other chamber" as a ban on PM3 (Q16), after which it waited for ever. All 27 notes were
used as delivered. The run cost about US$4.96, more than the 3 I expected, because version 5 decided 61 % of the steps here.

**How firm the keyword reader's score is (checked afterwards, not a counted run).** Q16 is one line of code away: if the
keyword reader drops a ban on a chamber that the same note names as a wafer's only chamber, it passes Q16 and changes no other
scenario. The comparison is then 40 against 34, six to none, p = 0.031, and for the second set alone four to none, p = 0.125.
The reader was frozen before the run, so the counted result stays 33.

## Budget

About 1,800 model calls for version 4, 10 to 12 US dollars (estimate from version 3's cost per call). I approved at most 15 US
dollars. The run script stops by itself at an estimated 14. All live runs together
cost about US$14.39 (estimate); the script counts finished runs only, so the last one went past its stop.
