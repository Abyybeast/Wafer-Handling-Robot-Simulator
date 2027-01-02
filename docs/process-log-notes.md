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

## 2026-12-20, session 2: first agent runs, a discarded run, presentation assets

Decided
- Agent model: Claude Opus 5.5 at low effort. Credentials are read from the user environment; no key is in the
  repository or the page.
- After the first live run of S2 the agent called the operator for a stuck wafer. Added four facts about faults to
  the system prompt (what a stuck wafer, a lost wafer, a misread and a late process are). Facts only, no recipe per
  fault. The first recording is kept in `results/history/S2_agent_prompt1.json`.
- The answer cache is now per scenario (the scenario id is part of the key).
- Presentation renders use the project's own FreeCAD model with 3 process chambers, rendered with Blender 5.3,
  not a new OpenSCAD model with 4 chambers. The pictures must show the tool the results come from.
- The replay page takes deep links (`agent.html#sc=S3&pol=agent&t=260`), used for screenshots and for judges.

Failed
- The first full run (490 model calls, about 3 US dollars) was discarded for two reasons.
  1. Bug in my fault layer: an operator pause cleared a stuck-wafer fault that had not happened yet, so in S2 and
     S3 the fault never fired after an early pause. Fixed in `wafer_agent/env.py`, with a regression test.
  2. The cache was shared across scenarios, so one low-confidence answer at t = 201 s was copied into seven
     scenarios and counted seven times.
  Its numbers, for the record only: agent 284 of 288 wafers, 101.9 wafers per hour, 15 pauses.
- Two runs of S2 with the same prompt ended differently. One run per scenario cannot show the spread.
- In the published run the model returned, four times in the same state, an action it called not allowed in its
  own reason (confidence 0.0 to 0.3, or no usable answer). The guardrail paused the tool each time. Kept in the
  results, cause unknown.
- S1: the baseline beat the agent. One retry frees the wafer; the agent asked the operator.
- First renders were overexposed and the cut through the chamber lids was jagged; fixed with lower light and a
  flat cut plane. The 16:9 top view cropped PM2; widened.

Changed
- Edited: `wafer_agent/agent.py` (fault facts, cache key), `wafer_agent/harness.py`, `wafer_agent/env.py` (bug
  fix), `tests/test_agent_env.py` (1 test), `web/agent.js` (deep links), the four files in `docs/`, `README.md`.
- New: `tools/presentation/` (5 scripts), `presentation-assets/`, `results/showcase/` (4 JSON files),
  `results/runs/*_agent.json`, `results/llm_cache.json`.
- Numbers, published run, 24 scenarios: agent 102.4 wafers per hour against 93.3; 282 against 285 wafers done;
  faults that stopped the tool 9 against 16; operator pauses 12 against 16; 0 wrong decisions each. 983 model
  calls, mean answer time 1.9 s, about 6 US dollars (estimate from token counts).

Open
- Several runs per scenario to measure the spread.
- Charge the model's answer time to the simulated clock.
- Find out why the model fails in the all-chambers-busy state.
- Slides 2 and 10 need my own input (an industry number with a source, and the About me text).
- Review the design choices listed in `docs/ai-tools-used.md` myself.
- Confirm that this simulator is not part of another competition entry.

## 2026-12-20, session 3: three repeat runs

Decided
- Run the agent 3 more times on all 24 scenarios (`python -m wafer_agent.repeat run <k>`), each with its own
  answer cache, and report the published run as run 0 of 4. No run is dropped and the published run stays as it is.
- Do not change the prompt or the answer format to remove the t = 201 s failure. It stays as a finding.

Failed
- The published run turned out to be the best of four. Its no-fault mean of 125.0 wafers per hour does not hold:
  118.2 to 118.3 in the three repeats, because the agent paused a healthy tool in N1 in each of them.
- The all-chambers-busy failure is common: 19 of 32 visits to that state over 4 runs, 35 % of all agent pauses.
- S1, S2 and S3 are 2 runs faster and 2 runs slower than the baseline. No claim for stuck wafers per scenario.

Changed
- New: `wafer_agent/repeat.py`, `results/repeats/` (spread.md, spread.csv, spread_runs.csv, per-run results and
  pauses; recordings are kept local).
- Numbers over 4 runs: 100.7 to 102.4 wafers per hour against 93.3; 282 to 285 wafers done against 285; pauses 12
  to 15 against 16; faults that stopped the tool 9 to 10 against 16; 0 wrong decisions in every run. 2,968 model
  calls for the repeats, about 18 US dollars (estimate).

Open
- Test the guess that asking for the reason before the action removes the failure, on scenarios that are not in
  the test set.

## 2026-12-20 to 2026-12-21, session 4: showcase page, hero render, slide captures

Decided
- Build one more page, `docs/showcase.html`, that shows the tool in a fab bay: the CAD model in 3D with tags, the
  KPIs over 4 runs, a 7-step walkthrough of the recorded run S3, the wafer flow diagram, a wafer balance per unit,
  equipment sheets, every input value with its source, and a report tab. It reads `results/showcase/*.json` and the
  CAD meshes and adds no model of its own (`tools/showcase/build_showcase.py`).
- Draw the 3D view with plain WebGL. three.js is not in the repository, and the page must open offline without
  loading code from the web.
- The room around the tool (neighbour tools, walls, a person for scale) is illustrative and says so on the page. Its
  sizes are in `tools/showcase/scene.json`.
- Rewrite every on-screen text in plain English (no-ai-slop rules) and check that no text overlaps.
- Add a hero render of the CAD model (`presentation-assets/renders/cad_hero_1920x1080.png`).

Failed
- The first build stayed on "Loading the CAD model": the data block had the id `data`, the same as the Data tab.
  Renamed to `payload`.
- The first flow diagram had a box over a label and two labels over each other. Boxes and labels moved.
- The overlap check first reported 223 overlaps in walkthrough steps 3 to 7. They were log rows hidden inside the
  scroll box. The check now clips text to its scroll box; after that, 25 real overlaps were left on phone width (the
  scenario names under the throughput chart). The chart now scrolls sideways below 700 px.
- Dimension labels in the 3D view could cover each other. Each label now looks for a free spot along its line and
  is left out if there is none.
- A link such as `#about` scrolled the page title out of view, because the sections had the same ids as the
  links. Sections are now `tab-<name>`. Headless Chrome also left the page top blank after such a jump, so the
  capture script passes the view as `?route=`.
- The test run in `tools/showcase/verify.py` stalled for 30 minutes while pytest wrote into a pipe. It now writes
  to a temporary file, with a 15-minute limit.

Changed
- New: `tools/showcase/` (scene.json, build_showcase.py, showcase.src.html, showcase.js, verify.py,
  capture_showcase.py, overlap_check.js), `docs/showcase.html`, `results/showcase/verification.json`,
  `presentation-assets/showcase/` (30 PNGs, 15 views at 1920 x 1080 and 1080 x 1080, 7.3 MB).
- Page: 1,792 kB, 130,256 triangles in 46 meshes, not decimated. Checks shown on the page: 18 of 18 balances close,
  30 of 30 flow totals match the balance, 8 of 8 equipment values match `wafer_sim/data/params.json`, 174 tests
  pass. Values shown: 213 simulation, 149 design, 2 derived, 13 estimate, 8 illustrative.
- Text overlap check over 19 views: 0 overlaps at 1440 x 900, 1024 x 768 and 390 x 844.

Open
- The claude.ai copy of the page is private until I share it, and I have not opened it there yet. For the judges,
  the file in `docs/` (or GitHub Pages) opens without login.
- The 13 estimates are listed on the Data tab with what would confirm each one.

## 2026-12-21, session 5: design review of the showcase and replay pages

Decided
- Review both pages with the `unslop-anything` skill (code detector, page probe in Chrome, screenshots at 1440,
  1024 and 390 px in light and dark), fix what it found at the source, and keep the look: the lab's product style
  for the showcase, the MATLAB look for the replay page.

Failed
- My first contrast pass ran with the browser in dark mode and reported 0 failures. A second read of the
  screenshots found the grey notes too light in light mode: 3.1 to 3.7:1. Re-measured in light mode, orange and green
  used as text also failed (2.9 to 3.4:1). Every pass now runs in both modes.
- The first push of `yai-agent` was refused by GitHub push protection: it read a "Tencent Cloud Secret ID" in
  `docs/showcase.html`. There was no key. The base64 text of the 3D meshes held 13 runs of `AKID` plus 32 letters
  and digits, the shape of that key. The build now puts a space after every 16 base64 characters (`atob()` skips
  them, the page grows from 1,795 to 1,891 kB) and stops if the page holds any key-shaped string. The three local
  commits that contained the page were rewritten the same way before the push, so no commit on GitHub holds the run.
- At 1,305 px the sixth KPI card sat alone on a second row. The KPI row is now 6 cards wide, 3 below 1,240 px and 2
  below 600 px.

Changed
- Showcase: unit tags show their state by shape as well as colour (circle running, ring idle, diamond out of use,
  square operator pause) and in words for screen readers; the red part of the fault and pause bars is hatched; a tap
  on a number or bar shows its source (tooltips need a mouse); grey text #8a847c to #6f6a63 in light mode, and
  darker text shades of orange, green and red; on a phone, two KPI cards per row (the 3D view moved up from 2,213 px
  to 882 px) and the open tab stays in view; tags 25 px tall.
- Replay page: text blue #0072bd to #0062a3 (4.44 to 5.6:1), the title is a heading, controls 24 px tall, a focus
  ring, the file name of an opened recording no longer cut off.
- Checks: 0 contrast failures on all 8 tabs in light and dark; 0 text overlaps over 19 views at 1440, 1024 and 390
  px; 174 tests pass; the 30 slide captures were taken again.

Open
- The 3D tags still sit over the model where it fills the view; moving them to the margins would change the scene
  layout, so I left it for now.
- The interactive simulator page (`docs/index.html`, older than the competition) was not changed.

## 2026-12-21, session 6: pitch deck

Decided
- Build the deck as HTML with the `pitch-deck-builder` skill and export PDF and PPTX, instead of the Claude Slides
  artifact started earlier (that artifact holds only a cover and is not used).
- Follow the story flow of the slide template I picked (cover, contents, hub, cycle, stack, timeline, staircase,
  roadmap, three columns) and the white and royal-blue theme, at most 20 slides. No image or text of the template
  is used.
- Every number comes from `results/` or `docs/`, with the file in the slide footer. Where the strict count gives 17
  faster and 7 slower scenarios, the deck uses the 16 faster, 5 slower and 3 about equal of `docs/project-intro.md`.

Failed
- The slide checker passed all 20 slides on the first run, but the contact sheet showed three problems it cannot
  see: a large "AI" behind the cover title, the cover's event line 0 px below the KPI boxes (the column was 28 px
  taller than its 930 px box), and the WHY NOW numbers on slide 4 wrapping onto two lines. All three fixed.

Changed
- New: `presentation-assets/deck/deck.html` (20 slides with speaker notes), two crops of the showcase 3D view, and
  a README. Exports in `presentation-assets/deck/export/` (git-ignored): PDF 20 pages, PPTX 20 slides with notes.
- Checks: 20 of 20 slides `ok`, smallest text 20 px; PDF pages 1, 10, 16 and 20 rendered and compared with the
  slide images.
- Later the same day I changed the theme to orange, black and white. Red stays for faults and pauses only. In the
  drawn bars on slide 15 the agent is black and the baseline grey, because the MATLAB plots beside them already use
  orange for the baseline. Orange text under 24 px uses #c2410c (5.2:1 on white). Checks again: 20 of 20 slides
  `ok`, 0 contrast failures, PDF 20 pages, PPTX 20 slides with notes. The blue export is kept in
  `export/v01_blue/`.

Open
- Name, university, photo and the slide 20 notes are placeholders; the model of the earlier simulator is still
  "TO FILL IN".
- The speaker notes are drafts to rewrite in my own words.

## 2026-12-21, session 7: deck fill pass and submission folder

Checked
- The earlier simulator: nothing in the repository mentions another competition (its README calls it a portfolio
  piece). Its commits run from 2026-12-02 to 2026-12-12, inside the window of 19 Oct 2026 to 9 Jan 2027. Whether it
  was entered anywhere else is mine to confirm.
- Syncthing on this laptop shares one folder, `D:\handoff`. The project folder is not synced, and nothing was sent
  there.
- VacuumGuard is a separate folder and repository. Of 822 tracked files here and 142 there, the only shared content
  is an empty `__init__.py`; the two share no commit.
- The model behind the earlier simulator: 26 of its 38 non-merge commits (2026-12-02 to 2026-12-11) carry the
  `Co-Authored-By: Claude Opus 5.5` trailer, 20 of them from one Claude Code web session. The other 12 carry no
  trailer; `docs/ai-tools-used.md` says so.

Decided
- Delete the half-finished Claude Slides artifact (a cover only).
- Fill the author name from the credits already in the repository; university, study programme, photo and the
  "why wafer handling" line stay mine to write.
- Text on the slides fills the slide: body 26 to 28 px instead of 22 to 24, every box spread over its height, and
  the three empty columns of the roadmap filled with an existing image and the reason for each step.
- The submission folder is built by a script from files already in the repository, next to the repository and
  outside git: `../submission/Wafer_Robot_AI_Agent_YAI_2026-27/` and its zip.

Failed
- Spreading the three cards of slide 18 over their height left a gap of about 100 px between each label and its
  list; the cards went back to top-aligned text at 25 px. The two flow cards of slide 5 at 250 px cut their last
  line; they are now 292 px.
- The first placeholder scan of the script also matched the plain words "to write the agent code". The capital
  markers (TO FILL IN, TO WRITE, TO ADD) now match in capitals only.
- `docs/demo.mp4` turned out to be the video of the older simulator (worn pads on a dual-arm robot), not of the
  agent, so it is not in the package. There is no narrated video of the agent yet; the package has the S3 clip.

Changed
- `tools/make_submission.py`: copies the deck PDF and PPTX, `docs/agent.html`, `docs/showcase.html`, the S3 clip,
  the results tables and five figures, prints the four documents to PDF with Chrome, writes a README with the
  headline numbers read from `results/summary.csv` and the list of open placeholders, and zips it all (19.2 MB). It
  refuses to write inside the repository or a Syncthing folder.
- Checks: deck 20 of 20 slides `ok`, smallest text 20 px, 0 contrast failures, PDF 20 pages, PPTX 20 slides with
  notes. Both demo pages opened from the package with the network off: 0 requests outside the file, 0 errors.
  `python -m wafer_agent.harness --replay --only S3 --policy agent` reproduced 101.34 wafers/h without an API call.

Open
- University, study programme, photo, the slide 4 industry number, the slide 20 notes and the reflection below;
  confirming the 12 commits without a trailer; the speaker notes in my own words. Then rebuild the folder.
- A narrated demo video of the agent, if the competition asks for one.
- Pushing these commits, merging pull request 7 and turning on GitHub Pages wait for my go-ahead.

## 2026-12-21, session 8: move to the AI Robotics & Smart Devices track

Checked
- The official rules on yai.sg. The project senses (wafer sensors, tracking, chamber timers), decides (the model) and
  acts (the robot), which the FAQ places in AI Robotics. The University minimum there: a one-page design note, a test
  plan written before testing with 20 or more trials against a non-AI version, a fail-safe, safety notes, known
  limits, at least 3 versions, a process log of 5 or more entries, an intro and a demo.
- The test plan date: written in session 1 and committed with `wafer_agent/scenarios.py` at 19:21 on 2026-12-20,
  before any agent run (first agent results at 21:09).
- The 15 low-confidence answers in the all-chambers-busy state over the 4 runs. All of them are the same state
  (t = 201.04 s, 6 wafers done, 24 / 42.9 / 61 s left in PM1 / PM2 / PM3) and the same action, `pick_ll:LL-B`, while
  the reason in the same answer says that move would deadlock and names the right one (wait, or go to PM1). The JSON
  asks for the action before the reason, so the action is written before the reasoning.
- The guardrail checks confidence (G6) before the deadlock rule (G4), so these answers pause the tool instead of being
  refused and asked again.

Decided
- Move to AI Robotics & Smart Devices (my decision). I still have to email the organisers with my team code by
  2 Jan 2027.
- Count each scenario run as one trial: 24 baseline trials and 96 agent trials. A trial succeeds when the lot
  finishes, no wafer is scrapped except one a planted drop fault threw off the blade, there is no wrong decision,
  tracking matches the truth and there is no false alarm (avoidable pause). Response time: the model's answer time
  against the plain-code rule's.
- The versions so far: the baseline (non-AI), agent v1 (the first prompt, S2 only), agent v2 (four fault facts,
  published run and 3 repeats). A v3 aimed at the all-chambers-busy failure comes next; I choose the fix.

Failed
- My first success rule failed D1 and D2 for both controllers, because the wafer the drop fault throws off is
  scrapped. That wafer is the planted fault, not a controller error, so it is allowed now.
- G3 and G7 had no direct test. G3 cannot be reached through the action list (a busy chamber is not offered), so its
  test builds the state by hand; it is a backstop.

Changed
- New: `docs/design-note.md` (one page when printed), `docs/safety-and-versions.md`, `wafer_agent/trials.py`, `results/trials.md`, `results/trials.csv`, two tests in
  `tests/test_agent_env.py` (176 tests).
- Track label in the deck (cover, contents, slide 20), `docs/project-intro.md`, the showcase page and its source,
  `presentation-assets/slides-outline.md`, `tools/make_submission.py` and `wafer_agent/__init__.py`.
- Deck: the loop reads Sense, Decide, Check, Act; slide 13 shows successful trials (12, 17, 15 to 17 of 24) and calls
  avoidable pauses false alarms. Intro: the loop, the test plan date and the trials table. Package: the design note,
  the trials files and the online links.
- Numbers: baseline 12 of 24 successful trials (50 %), 13 false alarms, 7 µs per decision; agent 65 of 96 (68 %),
  9 to 12 false alarms per run, 1.87 s per model answer over 3,951 calls.

Open
- Choose the v3 fix and approve its API cost; test it on new scenarios outside the test set first.
- Send the track-change email.
- Merge `yai-agent` into `main` again so the online showcase shows the new track label.

## 2026-12-21, session 9: agent version 3

Decided
- Version 3 gets two changes, out of the four options Claude Code proposed (my choice): A, the answer gives the
  reason before the action; B, the guardrail checks its hard rules (G1 to G5, G7) before the confidence rule G6.
  Not chosen: effort medium (slower, costlier) and a prompt fact about the all-busy state (a recipe for one state).
- Budget: about 1,500 model calls, about US$9 (my approval).
- The test plan `docs/v3-test-plan.md` was written and committed (f8bdd26) before any version-3 run. It adds a check
  set of 6 new scenarios (X1 to X6, recipe times 50, 55, 70 and 60 / 60 / 75 s), because the fix was chosen from
  version 2's failures on the test set. The demo switches to version 3 only if it beats version 2 on the check set.
- Version 2 stays selectable and replays unchanged: the system prompt is part of the cache key, so version 3 has its
  own answers, and the guardrail order is a switch. A refused proposal still counts as a wrong decision.

Checked
- Replaying the published version-2 run with the new code gives identical metrics in all 24 scenarios.
- Version 2's 4 runs, replayed from their caches: 15 low-confidence pauses, all of them unsafe proposals; no
  proposal was ever refused.

Result (`results/versions/compare.md`)
- Check set, one run each: version 2 and version 3 both 6 of 6 successful, 0 pauses, 0 unsafe proposals, 123.6
  wafers/h (baseline 4 of 6, 2 false alarms). Same moves in 3 of 6 scenarios.
- Test set, one run of version 3: 17 of 24 successful, 7 false alarms, 0 wrong decisions, 0 unsafe proposals, 105.0
  wafers/h, 1.56 s per answer. Version 2 over 4 runs: 15 to 17, 9 to 12, 0, 3 to 4, 100.7 to 102.4, 1.87 s.
- In the old failure state (t = 201.04 s, all chambers busy) version 3 chose a safe move in 8 of 8 visits (go to
  PM1, confidence 0.85 to 0.9); version 2 failed in 19 of 32.
- Cost: 1,454 model calls, about US$7.9 (estimate from token counts).

Failed
- The check set never reached the all-chambers-busy failure, for either version. So it shows version 3 is not
  worse on new states, but not that the fix works on them.
- Change B never fired: with A in place, no proposal broke a rule. Its effect on a real run is untested.
- By my own rule the demo stays on version 2: version 3 tied, and the rule asked for better on the check set.

Changed
- `wafer_agent/agent.py` (versions v2 and v3, cache-write tokens counted), `wafer_agent/guardrail.py` (`rules_first`),
  `wafer_agent/runner.py`, `wafer_agent/scenarios.py` (check set), new `wafer_agent/versions.py`, `wafer_agent/live.py`
  (`--version`), `wafer_agent/trials.py` (v3 rows, the check set), 9 new tests (185 pass).
- `results/versions/` (runs, caches, `compare.md`), `results/trials.md` (162 trials), the versions table, the
  design note, known limits, the intro, `docs/ai-tools-used.md`, deck slides 12, 17, 18 and 19, the slide outline
  and the package README.

Open
- More runs of version 3, and states it has not met, before any claim about it.
- Push, then merge `yai-agent` into `main` again.

## 2026-12-21, session 10: competition poster

Decided
- One A-ratio poster (2100 x 2970 px, prints A2 to A0) built as HTML with the `competition-poster-builder` skill,
  in the deck's orange, black and white with Oswald and Inter. The YAI rules ask for no poster, so it is extra
  material for the presentation, not a required item.
- Eight numbered sections: problem, the simulated tool, how it works (sense, decide, check, act, log, and G1 to G7),
  results, the S3 demo, roadmap, conclusion, where it was wrong. Every number is copied from the deck, which takes
  it from `results/`. Only the project's own CAD renders, plots and page screenshots are used; no outside photos.
- The questions and objectives blocks were cut to fit the sheet and to stay near 500 words.

Failed
- The first render ran 897 px past the sheet with 739 words. The road icons also covered the step labels: the CSS
  rule for the road's background curve matched every `svg` inside the road, the icons included.
- The dashed orbit of the tool diagram crossed two node labels, the "+8-10 %" badge spilled out of its circle, and
  the rule cards touched the wave below them. All fixed after looking at zoomed crops.

Changed
- New: `presentation-assets/poster/poster.html` and its pictures in `assets/`. Exports in
  `presentation-assets/poster/export/` (git-ignored): PNG 4200 x 5940 px and a one-page PDF.
- Checks: render script reports 0 issues, 510 body words, smallest text 14 px (credits); the PDF rendered back to
  an image matches the PNG.

Open
- University and study programme are still a placeholder on the poster.
- The QR code points to the replay page; scan it with a phone before printing. Colours need a test print.
- Later the same session I asked for a different, denser design. Version 2 (`poster_v2.html`, exports `_v02`) keeps
  every number but changes the layout: an orange title band with a round render, a black band of five key numbers,
  three reading columns (problem and tool, how it works and the rules, results and the S3 demo), a row of five page
  screenshots, and a black closing band. It adds the four-run table, a real logged decision and the B3 log line
  where G6 paused the tool. 717 body words, 0 render issues. Version 1 is kept.

## 2026-12-22, session 11: merge to main and the submission folder

Decided
- `yai-agent` merged into `main` through pull request 8, so GitHub Pages shows the AI Robotics track. The
  submission README now points to `main` instead of the branch.
- The poster PDF goes into the package as `05_extra`, marked as not a required item.
- The package README gets a table that maps each "Minimum to qualify" item of the AI Robotics brief to its file.

Failed
- Nothing failed. The pull request merged cleanly; `main` had only the merge commits of pull requests 6 and 7.

Changed
- `tools/make_submission.py`: branch `main`, both pull requests listed, poster added, poster placeholders scanned,
  required-item table. Rebuilt package: 27 files, zip 22.9 MB, 12 open placeholders (university and study programme,
  photo, why wafer handling, one sourced industry number, one disclosure line to confirm, the reflection).

## 2026-12-22, session 12: a clear path for judges

Decided
- I asked for upgrades that make the entry easier to judge. Claude looked at the three online pages first and found
  that the site root opened the physics simulator (first commit 2026-12-02), with no link to the agent pages,
  and that the replay did not show the Boss Check (the loop works, and why AI beats a simple rule) without
  explanation. I approved the plan and chose to make the root a start page.
- The desktop console was left as it is: judges will not install it, and the replay shows the same decisions.
- Start page (`docs/index.html`, built by `tools/build_start.py`): what the project is, five numbers, the loop,
  and two lists side by side, where the agent is better and where it is not. Every number is read from `results/`.
- Replay: a panel with the four parts of the loop for the step on screen (sensor disagreement, the model's proposal
  and confidence, the guardrail verdict, the result), a line with the other controller at the same time, and a
  guided story of S3 in 7 chapters. The chapter times and confidences come from the recordings; I checked the text.
- A video of 116.5 s (limit 120 s), recorded from the pages by `tools/record_story.js`, for the submission folder.

Failed
- The first layout of the loop panel left the decision log one line high at 908 px window height. The file input,
  the comparison text and the timeline were made smaller, and the panel cells shortened, so the log shows about ten
  lines again.
- Three steps of S3 share t = 271.6 s, so seeking to that time showed the step after "take PM3 offline". Each
  chapter now names its step.

Changed
- The simulator page moved to `docs/sim.html`. One navigation bar on every page (`web/sitenav.py`).
- Checks: pytest 185 passed; simulator parity 1678/1678; headless run of all four pages at 1440 x 900 and 390 x 844
  with no console errors and no sideways scrolling; each story chapter lands on its step.

## 2026-12-22, session 13: a smaller package and clearer poster pictures

Decided
- I opened the package on my phone and found too many files: the deck twice (PDF and PPTX), copies of the online
  pages, result tables that are already in the repository, and the poster in a folder of its own. The package now has
  a one-page start sheet, six main files and one folder, `Supporting_Files`, with five documents the brief asks for.
- One poster file, as PNG. The PDF showed dark spots on my phone, most likely the shadows and see-through layers,
  which PDF viewers draw differently.
- The demo is the online site only. The code and raw results stay in the public repository.

Failed
- The poster pictures were cut: close-up renders that did not show the fault, a caption cut by a rounded corner, and
  page screenshots cropped until they could not be read. Two of them were old and still named the AI Agents track.
- The first new layout ran 116 px past the sheet; shorter text and a lower plot fixed it.

Changed
- Poster: a drawing for each fault family, the whole tool in the round picture and in the top view, the B3 stop as
  text instead of a screenshot, both S3 timelines side by side, new captures of the replay and the 3D page.
- `tools/presentation/poster_figures.py` and `tools/presentation/capture_poster.js` make these pictures.
- `tools/make_submission.py`: 12 files instead of 30. The list of gaps I still have to fill is printed on the
  console and no longer goes into the package.
- Checks: poster render script 0 issues, 750 body words; pytest 185 passed.

## 2026-12-23, session 14: a stronger rule beats the agent, so the agent gets a different job

Decided
- I asked what else could be upgraded. Claude audited the entry and found the weak point: the fixed-rule baseline was
  too simple, and the model's answer time was not on the simulated clock. I approved the plan: a stronger rule as
  second opponent, answer time counted, operator notes in plain words (unsafe ones too), results reported whatever
  they are, and an API budget of at most US$15.
- The test plan (`docs/v4-test-plan.md`) was committed before the first run of version 4, and the second set of 24
  notes was planned before its wording existed.
- Version 5 is the final version: the rule in plain code does the routine and the machine faults, and the model reads the
  notes and decides while a note is in force. The older versions stay in the repository with their results.

Failed
- The stronger rule beat agent versions 2 and 3 on the 24 fault scenarios: 23 of 24, against 15 to 17 and 17. The
  earlier claim, that AI is needed for the faults, was wrong and is gone from every page.
- Version 4 let the model handle sensor disagreements: 20 to 21 of 24, still below the rule. That led to version 5.
- The keyword reader, written without AI at run time, does 33 of the 40 note scenarios. On the second set alone the
  difference to the agent (24 against 19) is not significant (sign test p = 0.062); on both sets it is (p = 0.016).
- One of the keyword reader's misses (Q16) needs one line of code. It is reported in the plan, the limits and the deck.
- Two errors were caught when the finished files were looked at: the video first showed the decision about wafer 4 while
  the voice spoke about wafer 7, and the start sheet gave 1.0 s per answer because it counted replayed answers as
  instant (1.5 s is right).
- The cost stop at US$14 counted finished runs only, so it did not trigger. The spend is about US$14.4 (estimate).

Changed
- Results, all simulation: with notes 40 of 40 for the agent, 33 for the keyword reader, 11 for the rule alone;
  broken orders 0, 9 and 44. Following the notes costs output: 103.3 wafers/h against 111.8 when they are ignored.
- New: `wafer_agent/rules.py`, `notes.py`, `note_keywords.py`, `agent4.py`, `v4.py`, `v4_report.py` and `results/v4/`.
- Start page, replay with a new guided story (W2, then W16), design note, intro, limits, safety notes, deck and poster
  tell the new story. The old video was silent and its text was too small for a phone. The new one is drawn from the
  recordings at 1920 x 1080 with large text, captions and a synthetic voice (`tools/video/`), 101 s long.
- Checks: 279 tests passed; deck 20 of 20 slides without overlap; poster render script 0 issues.

## 2026-12-23, session 15: what if the AI goes bad?

Decided
- I asked for a big upgrade and approved a plan in five steps: a stress test with bad controllers, a page where a visitor
  picks the robot's moves, notes typed by real people, faults nobody prepared for, and then all materials.
- The stress test plan and its code were committed before the counted runs, after a trial on 200 scenarios that the plan names.
- The form, the scoring and the US$6 limit for the notes from people were fixed before any note exists.

Failed
- The guardrail alone was not enough. A random controller took every chamber out of use and stood still: 17 % of the
  wafers finished. An output watchdog now calls a person in that case: 91 %.
- The first counted run had an error in my simulator change: the simulated operator did not repair the new fault "wafer
  stays on the blade". It was fixed and everything was run again; both results are in `docs/stress-test-plan.md`.
- The rule gets only 21 of 32 on the unseen faults. A wafer that stays on the blade beats it in all 8 runs. I left the rule as
  it is, because changing it now would turn these faults into known ones.

Changed
- Results, all simulation: 318 collisions in 3,000 runs with bad controllers without the safety code, 0 with it.
- New: `wafer_agent/stress.py`, `play.py`, `people.py`, `results/stress/`, `docs/notes-form.html`, the You decide tab.
- Start page, replay page, intro, design note, limits, safety notes, deck, poster and video carry the new results.
- Not done: the notes from people are not collected yet, so there is no result for them.
- Checks: 295 tests passed.

## 2026-12-23, session 16: no step that depends on other people

Decided
- I dropped the notes from five people. I want an upgrade without extra work for others. No note was collected.
- The rule may learn from the faults that beat it in session 15. The old result (21 of 32) stays published next to the new one.
- The gaps for a photo, a personal line and an industry number are gone from the deck and the poster.

Failed
- 4 of the 100 fresh scenarios still count as failed. The blade sensor is broken for good there, the guardrail lets nothing move, and a
  person has to come. I left the scoring as it is.

Changed
- Rule 6: a wafer that stays on the blade is placed again, then sent to another chamber. A blade sensor that reads wrong is read
  up to five times before a person is called. Plan and code were committed before the counted run.
- Result: 96 of 100 fresh scenarios, 65 with the rule as it was, no collision. The older recordings replay with no change.
- New note set for the AI: the 24 notes of the second set with typing errors made by code, and a place for one real maintenance
  record per scenario (`docs/messy-notes-plan.md`).
- I approved the download of the records (MaintIE, public, MIT licence) and at most US$6. Result of the one run: agent 24 of 24, keyword
  reader 18, smart rule 5. All 24 real records were read as asking for nothing. Cost about US$5.26.
- Checks: 297 tests passed.

## 2026-12-23, session 17: version 6, the AI reads and a planner drives

Decided
- I asked for an upgrade of the tool itself. Claude showed the two weak points of version 5: the robot stands still for 33 to 51 s per lot while the
  model thinks, and a blade sensor that is broken for good needs a person. I approved the plan, the change of safety rule G2 and at most US$4.
- The AI reads each note once and writes orders. A planner in plain code plans the whole lot by them. The model decides step by step only when a note
  asks for something the list of orders cannot say.
- The two light beams at each chamber port become a second witness for the blade. They already stood in the simulator's data to centre the wafer.
- The fair opponent is now the same planner with the keyword reader. Prompt, planner and test plan were frozen in one commit (f49ff6a) before the wording of the
  40 new scenarios existed.
- Version 5 is not run on the new scenarios. It would have cost about US$8.

Failed
- In the first practice round (8 of 8 notes right) a note outside the list kept the model deciding step by step to the end of the lot, also after a later note had
  lifted it. A later note can now end that. The prompt was changed on the eight practice notes only.
- The smart rule and the planner without beams both get only 84 of 100 on the new faults. The planner alone brings speed, no reliability.
- One fault run (G39) still calls a person without need.
- After the runs a replay gave 419.0 s instead of 417.8 s for G8: the choice between two equally near ports depended on Python's hash seed. Mended, tested, everything
  replayed; no published result changed.

Changed
- Results, all simulation: 40 of 40 new note scenarios, 27 for the planner with the keyword reader (13 against 0, p = 0.0002), 9 for the smart rule. 64 of 64 on the
  older notes. Standing still 3 to 7 s per lot on the older sets instead of 33 to 51 s, 6 to 12 % more wafers per hour.
- Faults: 99 of 100 new scenarios, 84 for the smart rule. No collision in 3,000 runs with bad controllers under the changed rules.
- Cost: about US$2.92 for 412 answers.
- New: `wafer_agent/planner.py`, `agent6.py`, `beams.py`, `v6_report.py`, `docs/v6-test-plan.md`, `results/v4/compare6.md`, `results/stress/beams.md`.
- Replay page with a new story and 252 recordings; You decide with six new rounds; all documents, the deck, the poster and the video follow.
- Deck, poster and video tell version 6: the note with its correction (K29) and the unsafe note where the sensor then fails (K40). Unused pictures of
  version 5 are deleted.
- Checks: 467 tests passed. Slide checker 20 of 20 slides ok, poster check 0 issues, video 1 min 46 s with every scene looked at.
- On a phone the main table of the start page lost its last column. Each row is now a block with its own labels.

## 2026-12-24, session 18: version 7

Decided
- I approved the plan for version 7, at most US$8 for the API, the download of Pyodide, and safety rules for broken wafers and unsteady sensors.
- Prompt, planner, beams and rules are frozen. The test plan (`docs/v7-test-plan.md`, commit 97f6ed1) was committed before the wording and the counted runs.
- The plan holds the rule for the demo version: version 7 replaces version 6 only if it passes at least as many of the 104 known note scenarios. The cost limit
  ended the runs after 56 of them (US$7.61 of US$8 used), so version 6 stays the demo version and version 7 is shown next to it. The limit was not raised.
- Over SECS/GEM the link carries orders from the fixed list. Single moves decided step by step stay outside it.
- Claude Code left the light beams of the simulator where they are after the CAD check below, because moving them changes the studies, the report and
  the counted runs. Whether to move them is still for me to decide.
- The video stays as it is. It shows recorded runs of version 6, and version 7 changes none of its sentences.

Failed
- Two sensors that are wrong at the same time told the planner that a wafer had stayed in the chamber, and the robot picked with a wafer on the blade (interlock).
  It now looks with the beams first, and rule G5 blocks the correction.
- Learning the robot's real speed from the clock gave no gain and was removed.
- A check on the first draw of the new note set showed that a chamber taken out of use never came back, even when an order left no other. Mended, and the set was
  drawn again with a new seed before any wording existed.
- The 12 invented requests do not pass over the SECS/GEM link (0 of 12). They need step-by-step decisions, and the link carries orders only.
- The place of the light beams in the simulator cannot be built. Followed through the CAD model, each beam line crosses the slit valve at all three chamber
  ports, and the blade hides the back edge of the wafer: 2 of 4 rim points are seen. A place that fits (345 mm from the axis, 138 mm to each side) sees 4
  points and passes 97 of the 100 harder faults, not 98.
- Two small chips (2.4 % and 3.4 % of the wafer) of the 17 broken wafers in the new fault set pass the beams unseen.
- Version 7 read the unsafe note K40 correctly but with a confidence of 0.3, so it went step by step: right result, 72.6 s of waiting (version 6: 2.6 s).
- 48 older note scenarios (Q and H) were not run with version 7: the cost guard keeps US$0.40 per scenario and stopped the runs.
- After a text change on slide 18 a card reached the footer while the slide checker said ok. Found by looking at the picture, then shortened.

Changed
- Counted runs without AI, simulation. 100 new harder fault runs: version 7 98, version 6 75, smart rule 74. The 100 known ones (G): 100, version 6 had 99.
- Bad controllers: 3,000 runs with the harder faults, no collision. 483 broken wafers measured by the beams, none put away as good. 12 not measured (small chip or
  no working beams), 9 of them put away and 7 followed by a wafer put onto the piece.
- Practice notes in four languages: 12 of 12 passed over two rounds, US$1.23. The 49 notes of the new set are stored as delivered (`wafer_agent/notes7.json`).
- Counted runs with the AI, simulation (`results/v4/compare7.md`). 40 scenarios with notes in English, Mandarin, Malay and Tamil: 40 of 40 in each of three
  runs. Keyword reader on an English translation 28, on the original notes 15, planner alone 9. Sign test against the translation: 12 to 0, p = 0.0005.
- 12 requests of kinds that a separate AI session invented: 12 of 12, decided step by step, 95 s of standing robot and about US$0.34 per lot. Planner alone 1,
  keyword reader 2.
- Known notes: K 40 of 40 and W 16 of 16. 823 model answers in all, 678 of them counted, 2.5 s each.
- A separate Opus 5.6 session translated the 36 notes that are not English back to English; the keyword reader was run on that translation.
- "Break it yourself" (`docs/agent.html#break`): the real Python of version 7 runs in the browser with Pyodide. The visitor breaks a sensor or a wafer and
  watches planner, beams and rules deal with it. No model call, no key.
- Notes and orders over SECS/GEM on my emulator (`results/gem_link/link.md`): 108 lots, 129 notes, 111 orders, 996 messages, none unanswered, none refused.
  Same moves as the counted runs in 95 of the 96 lots with orders.
- `cad/beam_sight.py` follows the beams through the CAD solids; `wafer_agent/beam_layout.py` runs the fault sets with the place that fits
  (`results/v4/beam_layout.md`).
- Agent page, start page, README and the documents show version 7 next to version 6. Deck: slide 16 is now the path up to version 7 with a new chart, and
  slides 17 to 20 are corrected. Poster version 09: a block for version 7 and the corrected lines on beams and languages.
- Checks: 546 tests passed. Slide checker 20 of 20 slides ok and every slide looked at, poster check 0 issues, start sheet and design note one page each.
- Not done: notes from real operators, a native speaker's check of the Mandarin, Malay and Tamil notes, a real tool. The online demo is version 6.

## 2026-12-24, session 19: version 7 becomes the demo version

Decided
- My message was: do not push yet, finish every upgrade until none is left. Claude Code read it as: hold the push, and do the two open upgrades it had named
  before. These were the 48 older note scenarios with version 7, with the limit for live runs raised from US$8 to US$9.60, and the move of the light beams to
  a place that can be built. That reading is Claude Code's; it is still for me to confirm.
- Version 7 is now the demo version, by the rule in `docs/v7-test-plan.md`: at least as many of the 104 known note scenarios as version 6 (104), at least 99 of
  G1 to G100, and more of C1 to C100. Version 7 has 104, 100, and 98 against 75.
- The counted result on the harder faults stays 98. With the changed sensors the same scenarios pass 100 of 100, but I knew them by then, so every page, slide
  and document that shows 100 says it is not a blind result.
- Deck, poster, video, start page and replay page tell version 7. Version 6 appears only where it is the comparison.
- Nothing was pushed in this session.

Failed
- Moving the beams was not enough. At 345 mm from the axis and 138 mm to each side they see four rim points, but they pass 97 of the 100 harder faults, one
  fewer than at the place that cannot be built. A height sensor in the lid of each port (365 mm) adds two rim points: 100 of 100, and the largest straight
  break that can pass unseen falls from 10.9 % of the wafer to 4.3 %.
- The move has a price. With an encoder that drifts 20 mdeg/min the largest placement error in a lot of 30 wafers is 1.43 mm, before 1.02 mm: 49 % of the
  drift is left at the chamber instead of 35 %.
- K40 with version 7: the reply came back in German, 1 wrong language in 311 replies. The reading was unsure (0.3) and went step by step.
- The slide checker passed all 20 slides of the rewritten deck, but five had faults it cannot see: text outside a panel, blocks past the working area, a table
  over the panel below it (slides 4, 8, 12, 15 and 18). A second check, `tools/presentation/check_deck_boxes.js`, measures the boxes; it found them and now
  reports 0.
- The first render of the new poster was 48 px too tall. Three lines were shortened and two gaps tightened.
- The unsafe note of the old poster (K40) is no longer a clean example, because version 7 handles it step by step. The poster now shows T38, the same request
  in Mandarin.
- The design note and the start sheet of the package had grown to two pages with the text of version 7. Both were shortened to one page.
- One end-to-end SECS/GEM test hung once, while four test groups ran at the same time and another program used ten processor cores. Alone and in its own
  group it passes (150 passed in 136 s). The cause was not found. `pyproject.toml` now makes pytest print where every thread waits when a test takes over
  300 s.

Changed
- 48 older note scenarios (Q and H) with version 7: 48 of 48, 113 answers, about US$1.00. All 104 known note scenarios: 104, as version 6. All live runs of
  version 7: about US$8.61 of the US$9.60 limit, 936 answers.
- Sensors: `wafer_sim/data/params.json` and `cad/design.py` hold the beams at 345 mm and 138 mm and the height sensor at 365 mm; `cad/beam_sight.py` follows
  the six sight lines through the CAD model; `wafer_agent/beam_layout.py` compares the three steps (`results/v4/beam_layout.md`). The studies and the
  engineering report were rebuilt with the new place.
- Fault sets, the sensor report and the stress test rerun with the new sensors: 3,000 runs with bad controllers, 0 collisions, 24,155 moves refused.
- Replay page: 204 scenarios and 408 recordings, the guided story and You decide with version 7. Start page, README and the documents rewritten.
- Video rebuilt for version 7: 16 scenes, 118 s, with a note in Mandarin and the broken wafer.
- Deck: all 20 slides rewritten for version 7. New figures `fig_v7_all` and `fig_v7_known`, the K29 timeline and the screenshots `v7_*` from runs of version 7;
  the nine screenshots of version 6 are deleted. PDF 20 pages, PPTX 20 slides.
- Poster version 10: numbers of version 7, a new fault plot (74, 75, 98, and 100 marked as not blind), the Mandarin note T38.
- The start sheet of the submission package (`tools/make_submission.py`) tells version 7.
- Notes and orders replayed over SECS/GEM with the new sensors: `results/gem_link/link.md` came out the same (996 messages, none refused).
- Checks: 551 tests passed (401 in three groups at the same time, 150 in the fourth group alone). Slide checker 20 of 20 slides ok, box check 0 findings,
  every slide looked at. Poster check 0 issues, and the QR code read back
  from the PNG gives the address of the replay page. Start page at phone width: nothing wider than the screen.
- Not done: notes from real operators, a native speaker's check of the Mandarin, Malay and Tamil notes, a real sensor head, a real tool. Not checked: the
  video watched from start to end, a phone scan of the QR code, a test print of the poster.

## 2026-12-25, session 20: easier for a judge

Decided
- My message was: upgrade what can still be upgraded, make it easier for judges and better to look at. Claude Code went through the pages like a judge who sees
  them for the first time and proposed the order: start page, guided story, 3D showcase. The agent itself did not change and no model was called.
- The start page opens with one lot played twice, side by side: without AI the order in the note is broken, with the agent it is kept. The numbers come after it.
- A table for judges names each item of the Boss Check and of the submission list and links to the place that shows it.
- The replay page opens with the guided story. The recordings, the results and the limits each have their own tab and link.
- The 3D showcase now shows version 7. Until today it still showed version 2 and its old numbers.

Failed
- The old start page asked for a lot of reading before anything moved.
- The first count said "76 needless calls" for the keyword reader. They come from two lots only, T16 and T18, with 38 calls each. The page now counts lots: 0 of 40
  with the agent, 2 of 40 with the keyword reader.
- A first text on the showcase said that the reader had taken every chamber out of use in these two lots. The recordings show something else: it misread
  which chamber one wafer had to use, and the lot stood still. The text was corrected.
- The flow table of the showcase did not close at first (956 against 958 wafers): two wafers that an operator took off the robot had no line of their own. They have one now.
- In the guided story notes were cut off on a laptop with a low screen (1366 x 657). Smaller type and a hidden timeline, except where the chapter is about it, fixed it.
- On a phone some station names lay on top of each other or on a box. They now move clear of the boxes.

Changed
- `docs/index.html`, `docs/agent.html`, `docs/showcase.html` and `docs/sim.html` rebuilt; new `docs/preview.jpg` for links in chat and mail programs.
- `tools/presentation/make_showcase.py` reads the recorded runs of version 7; the pictures in `presentation-assets/showcase/` and the page pictures in the deck were taken again.
- `tools/showcase/verify.py` runs the 19 test files four at a time: 551 passed in 90 s, and 551 again after the last change.
- Checks: the 12 screens of the guided story at four sizes, the other tabs at three, the start page at five and the showcase at three sizes. Nothing wider than the
  screen, no cut-off notes, no console errors. Showcase: 0 text overlaps on 42 views. Deck: 20 of 20 slides ok.
- Not done, as before: notes from real operators, a native speaker's check of the Mandarin, Malay and Tamil notes, a real sensor head, a real tool. Not checked: the
  pages on a real phone (the phone sizes are simulated in Chrome), and by a person who sees them for the first time.

## 2026-12-26, session 21: the submission papers and a last look from outside

Decided
- My message was: upgrade what can still be upgraded, then do what is left, except the upload. The agent did not change and no model of the agent was called.
- The process log now follows the YAI template (`docs/process-log.md`, Parts A to D, eight key entries). These notes stay as the source. My own answers
  (team code, age, reflection) are open; they are kept in a file outside the repository and go only into the PDF for the form.
- The project intro is one page and a half. The long text is now `docs/project-details.md`.
- Two AI agents that did not know the project read the pages, one as a first-time judge and one as a doubter. Claude Code checked each point in the code before changing something.
- The demo page is split: the guided story and You decide come first, the other 386 recordings load after them (`docs/agent_runs.js`).

Failed
- The replay ended at "11/12 wafers", because the state of a step is the one before its move. The last frame now shows the end of the lot.
- You decide could be won without reading a note: "wait" and "read the sensors again" counted as harmless. They now lead back to the question.
- One comparison on the You decide page still had the numbers of version 6 (27 of 40); it has those of version 7 now (28 of 40).
- "0 collisions" did not say that in 5 of the 3,000 runs a wafer was put onto a broken piece that the sensors had missed. The pages, the deck, the poster and the
  intro say it now.
- The guided story used a scenario with two faults to explain a broken wafer (C46). It is now C35, where the break is the only fault, and the wafer is drawn broken.
- The deck PDF was 10.7 MB; the form takes 10 MB a file. The package script now makes the large renders lighter and stops when a file is too large.
- The first render of the video stopped at a refused screen capture while six Chrome windows worked at the same time. Each frame is now tried again, with four windows.

Changed
- Start page: what a wafer is, the result above the pictures, "What failed, and what I decided", the video (`docs/story.mp4`, 720p, 4.4 MB).
- Guided story in a new order: notes, faults, a note in Mandarin, a request that fits no order, an unsafe request. Moves in words instead of codes.
- Break it yourself: a note about a chamber that does not exist is refused, and the page says plainly when a keyword reader stands in for the AI.
- Results tab: one table first, the rest opens on a click.
- Video: one sentence changed ("A program only knows the wordings it was given"), 119.5 s.
- Poster version 11: the QR code is a third larger.
- `presentation-assets/talk-10-minutes.md`: a talk for the finals with 12 likely questions. `tools/make_submission.py` also writes the answers for the form.
- Checks: 551 tests passed in 85 s. The guided story opens in about 0.5 s on a laptop (1.5 s before) and 0.9 to 1.5 s with a slow phone simulated (4.5 to 4.9 s before). All 408 recordings
  end with the number of wafers that their result says. Lighthouse, phone view: 100 of 100 for accessibility on the start page, the demo and the showcase (94, 98 and 96
  before). Deck: 20 of 20 slides ok, 0 findings. Poster: 0 issues; the QR code is read from simulated photos of the whole poster from 1000 px width on.
- Not done, as before: notes from real operators, a native speaker's check of the Mandarin, Malay and Tamil notes, a real sensor head, a real tool. Not checked: the
  pages and the QR code with a real phone, the poster on paper, and the pages by a person who sees them for the first time.

## 2026-12-30, session 22: four features, simpler pages, and the real robot in every picture

Decided
- I approved a plan with four features and simpler pages: Be the operator, Try to trick the robot, the shift report, and the cost of a missed note. They play recorded answers of
  the AI and say so. The agent, the safety rules and the counted results did not change, and no model of the agent was called.
- All pages get shorter texts. The deck and the poster keep their full length.
- The repository shows judges first what they score: CAD, drawings and electronics have their own rows in the README and in the page for judges.
- Every picture of the robot comes from the CAD model, rendered in Blender, and the demo page has the style of my operator console. The physics simulator keeps its MATLAB look.

Failed
- Claude Code had shortened the deck and the poster too. I did not want that; both went back to the full text.
- The demo page still had the flat MATLAB drawing, although the console of this project has had the better look since December. I had to ask for it.
- A result picture showed two empty machines. An AI reader of the screenshots found it; the picture now shows the moment when the order is broken.
- The README said four layers for the controller board. It has six.
- The first way to render the arm, 432 separate pictures, needed about 5.5 s for each. Now each moving part has one render with all 72 angles in it, about 5 minutes for everything.
- With the new cards the right column of the recordings was cut off below the sensor table on a laptop, and the pause message lay over the load lock names. The column scrolls now,
  and the message stands above the machine.
- The new video was 10.2 MB, more than the 10 MB of the form. It is 8.8 MB now.

Changed
- `web/operator.js`, `wafer_agent/obey.py` with `results/v4/obey.json`: if a robot obeyed all 14 unsafe requests, 12 lots end with harm without the rules and none with them
  (checked after the tests, not blind). `docs/judges.html` is new.
- `tools/presentation/render_robot.py` and `pack_robot.py` make `docs/robot/` (1.1 MB); `web/robot.js` puts the robot together at the recorded joint angles; `web/console.css` has the style.
- The video has new pictures under the same voice (`tools/video/make_video.py --keep-sound`). The page pictures in the deck and in poster version 11 were taken again.
- Checks: 556 tests passed. Page model against Python model: 1678 of 1678 values. The robot on the page against a full Blender render of the same position: best match at a shift of 1 pixel in
  1,058. All tabs at 1440, 1024 and 390 px: no text overlap, nothing wider than the screen, no errors. Lighthouse: 100 of 100 for accessibility on the start page and the demo.
  Deck: 20 of 20 slides ok, 0 findings. Poster: 0 issues.
- Not done, as before: notes from real operators, a native speaker's check of the Mandarin, Malay and Tamil notes, a real sensor head, a real tool. Not checked: the pages on a real
  phone, the poster on paper, and the pages by a person who sees them for the first time.

### Later the same day: a simpler operator console

- Decided by me: the web console has to look like the desktop console of this project, with less on it, and the demo page stays as it is.
- Added by Claude Code: `docs/console.html` (`web/whr.src.html`, `web/whr.js`, `tools/build_console.py`). Four recorded lots, one Start button, the machine in the middle, tiles for the
  chambers and entrances, a progress gauge, messages, and an alarm that waits for Confirm. No model is called and nothing is computed anew.
- Asked by me: why not the 3D model of the desktop console? Claude Code had used the flat picture of the machine. Now the page shows the same model, all 463 parts and 629,098 triangles
  (2.8 MB, `tools/presentation/pack_console_model.py`, `web/whr3d.js`). It can be turned, and the arm moves as in the recording. The picture stays for browsers without WebGL.
- Changed: the source repository is private; a second, public repository holds only the demo (`tools/publish_demo.py`).
- Failed at first: on a phone the alarm covered the robot, and the Resume button looked active while the alarm was waiting. Both fixed.
- Checks: 560 tests passed (four are new). All four lots clicked through to the end, dragging, zoom and both views, 1536, 1366, 1024 and 390 px wide, and a browser without WebGL: no errors.
  A test file for the SECS/GEM link hung once while 3D pictures were taken at the same time; alone it passed in 41 s.

### Later the same day: the demo in three steps

- Decided by me: the demo has to be easy to understand, with the complicated parts behind it. With so many pages it was no longer clear which features existed and which were too much.
- Counted by Claude Code: five pages and about 16 places to go. The start page, the guided story, Be the operator and the console all showed the same example.
- Changed: the menu has three links (Home, Demo, For judges). The demo is `docs/console.html`: pick one of four examples and follow three steps, what happened, what the AI
  understood, what the robot does. The clock waits while a step is read. At the end one line says what happened in the same lot without the AI, from the recorded runs.
- Moved, not deleted: the full console is one button on the demo (`console.html#full`); the page for judges lists all other tools with one line each. All old links still work.
- Failed at first: the chamber showed "no new wafer" before the AI had read the note; on a phone the labels of the two small robots on the start page lay over each other. Both fixed.
- Checks: 562 tests passed (two are new). All four examples watched to the end in 32 to 45 s and clicked through; every page at 1366, 1024 and 390 px: nothing wider than the screen,
  no errors. All nine old links into `agent.html` open the right tab.

### Later the same day: everything back, each fact once

- Decided by me: nothing should be removed, only the writing made easy. What is already clear needs no extra text, and empty space gets what is missing.
- Failed: the simpler demo of this morning had put half of the content behind buttons and short menus.
- Changed: the menu has its five links again, and the start page and the page for judges are as before. The demo shows everything on one screen: the machine, the three steps,
  the twelve wafers as numbered dots, the chambers and the robot, a history (replies, sensor checks, alarms), and before an example the test scores 40, 28 and 9 of 40.
  Removed only what was said twice: the second wafer counter, the percentage gauge, the counts on the labels, the tagline.
- Checks: 561 tests passed. The four examples watched and clicked to the end; 1366, 1024 and 390 px wide: nothing wider than the screen, no errors.

## 2027-01-01: one story, told from the person

- Decided by me: no new features. The concept stays "the AI reads, a planner drives, rules check", and every text starts with the person who writes the message, not with the
  machine. I asked for a new video in the style of two explainer videos I like: a strong first sentence, 3D pictures, and the real results.
- Made by Claude Code: the story video (72 s) and a 28-second upright clip (`tools/story/`). The robot in the 3D scenes is the CAD model, cut open at the lids, and it moves by the joint
  angles of two recorded runs: K29 with the AI, and the same lot with the keyword reader, which puts a wafer into the wrong chamber. One scene films the real demo page. The messages on the screen are
  the recorded ones. The results 9, 28 and 40 of 40 are read from the result files, and the build stops when the voice says something else.
- Only for the picture: the dark room, the person and the lights on the chambers. The colours of the lights follow the recorded run.
- Changed: the project intro is about 400 words instead of 884. What was only said there went to `docs/project-details.md`.
- Failed at first: two renders at the same time were slower than one after the other (2.2 s against 0.7 s per picture); the words of the captions stood on top of the demo window; a label for chamber 2 stood on
  chamber 3; in the upright clip the closing card covered the person. All fixed.
- Checks: the finished files were looked at picture by picture (71.5 s, 9.7 MB; clip 28.1 s), and a program read the address out of the QR code in both. The old two-minute video on the page for
  judges is replaced by the new one.

### 2027-01-01, later: display name only

- I gave Claude Code the link to my team page; it read the page and the challenge pack: fee paid, place confirmed, quest AI Robotics & Smart Devices. The package has every item of the challenge except my own reflection and my proof of eligibility.
- The guide to the process log asks for display names only. Claude Code pointed it out and I agreed to show "Afif" on the start page, the pages of the demo, the deck, the poster and the CAD files of the package.
- Failed at first: drawing the sheets again changed the lettering, because the font is no longer on this laptop. Now only the letters after the first name are taken out of the title blocks; a comparison of all 21 sheets before and after found no other change.

## 2027-01-02: one test wafer first

- My doubt: is this useful in a real factory? I asked Claude Code to argue with me instead of agreeing. Two weak points stayed. It looked as if an engineer has to write commands, and where a
  button exists, the AI is not needed.
- Tried at my wish: predicting a fault before it happens. The simulator made 1,800 lots of 50 wafers, half of them with a slow drift of an angle sensor of the arm. What counts as a success was written down
  before the result was seen. On 600 lots the models had not seen, 300 of them with drift, the warning came in time in 20 % with a trained model (gradient boosting), 19 % with a small neural network,
  9 % with the best simple rule and 12 % with the alarm the machine has now. False alarms: 4 to 7 % of the healthy lots. By the written rule the trained model won (10 points, 95 % interval 7 to 14), but it misses
  four out of five, so it is not in the project. The trial stayed outside the repository.
- Decided by me: the concept stays, and the example has to be clear at first sight and must be something the robot has no button for. From the requests Claude Code proposed I took the test wafer (scenario E1, one
  of the twelve requests of 24 December). No new features, such as voice, because they would widen the project.
- Read before the change: five public sources on test wafers and on the chip industry in Singapore (four are in `docs/project-details.md` with links; the fifth is a paper from GlobalFoundries that calls
  such test lots expensive, doi 10.1117/12.2046331), and public pages of earlier hackathon winners. Their common point: one problem in one sentence, with the reason why a button is not enough.
- Changed by Claude Code: the test wafer is the first example on the start page, in the demo, in Be the operator, in the guided story, in the 3D walkthrough, in the deck, the 10-minute talk, the poster and the video. The
  older example, the note about the wrong chamber, is still there as the second one. The project details name the sources, and the limits have a part about this example. The words "the robot listens" are gone: they
  sounded as if people had to give it commands.
- Video: 81 s, and an upright clip of 31 s. The 3D pictures were made again from the two recorded runs of E1. Orange is the test wafer, red marks the wafers that left too early.
- Found while filming the demo page: the tile of the robot said "Waits" at every moment since the page was made. It compared the time with the end of a step, and the page has no such times. It now reads the recorded segments of the arm.
- Found while checking the words of the video: pages, deck and poster said that for such a request the AI picks every move. In the recorded lot it picked 38 of the 50; the other 12 bring a finished wafer back, and plain code does that
  without asking the AI. The wording is now "decides move by move", and the limits name the 38 of 50.
- Found while checking the video file: the QR code on the poster, in the deck and in the video opened the page "Demo tools", while the words beside it name the start page. The new code opens the start page. A small script of this
  project makes it (`tools/presentation/make_qr.py`); a separate reader read it from the poster, from the video and from the web copy.
- Failed at first: the first camera of the 3D scene cut off a chamber; eight renders at once needed 14 to 38 s for each picture, one alone 0.6 s; the poster was 251 pixels too tall; on three slides the longer text ran out of its box; labels in the video stood on the
  message. All fixed.
- Found at the very end: the first page of the package still told the older story, and it had the results of the 40 everyday lots only. It now starts with the test wafer and has the 12 requests without a button as well.
- Checks: 563 tests passed. Every page opens without an error, and nothing is wider than the screen, at 1440, 1366, 390 and 360 pixels. Deck: 20 of 20 slides without a finding. Poster: no finding. The text of the video was checked at
  68 moments and the text of the clip at 31: nothing stands on anything else. Video 81.3 s and 9.8 MB, clip 31.1 s. The package has 24 files, all under 10 MB; its first page, the intro and the design note have one page each.

### 2027-01-02, later: the four languages made smaller

- I did not see the point of the AI reading many languages; it looked like a small thing made big. Claude Code agreed: most AI models can translate, so it is no strength of this project. The point is the request that has no button.
- Changed: the cover, the results, the start page, the poster, the video and the intro now say "everyday messages". The chart of the results has three groups (no button, everyday notes, machine faults) in place of four
  groups for languages. That ten notes each are in English, Mandarin, Malay and Tamil, that AI wrote them, and that no native speaker read them is still said where the test and its limits are described. No number changed.
- One line of the video was spoken again. It now says "three times over", because all 40 lots were right in each of three runs.
- Failed at first: the English text of the quoted notes was longer, and on three slides it ran out of its box. Shortened.
- I also asked for a list of other small things that are made too big. Claude Code listed six, and I decided to make all six smaller:
  the dollars lost a day on the start page are gone, because they assumed that each missed message costs a wafer and 10 messages a day (in 3 of the 12 lots the keyword program got wrong, no wafer was harmed);
  "it knows when it does not know" is now what really happened, five test messages to which the AI asked back; the 996 messages of the factory link are one sentence, because the other side is the project's own emulator;
  the zero collisions stand in the text and no longer as a headline, because the bad controllers were made for the test; the p value is only in the detailed results; "in any wording" is now "in ordinary words".
- Counted for this: in the recorded runs of version 7 the AI decided 616 steps. The safety rules refused none of them, and the limit for low confidence stopped none. The pages now say so.
- In Be the operator the notes now come first and the choice of language stands below them.
- Checks: 563 tests passed. Deck: 20 of 20 slides without a finding. Poster: no finding. Pages: no error, and nothing wider than the screen at four widths. Video: 81.3 s, 9.8 MB.

### 2027-01-02, evening: a new clip for social media

- I said that a viewer would not understand the 31-second clip, and asked for a clear order (hook, background, problem, solution, conclusion), pictures that look more real and alive, and a better voice.
  Claude Code looked for the reasons: the clip started in the middle, never said what a wafer is, and used factory words.
- New order, with the chapter named on the screen: hook, background (chips are made on wafers, one arm moves them, a test wafer goes first), problem (no button, two more wafers go in too early), solution (the AI reads the message and says "not yet"), result (2 of 12 against 12 of 12).
  A row of twelve discs shows the batch from the background to the solution.
- New pictures: the CAD model in a bright cleanroom, traced light, wafers with a chip pattern, a worker with a tablet. The room, the worker and the glow in the chambers are drawn for the picture. Arm and wafers move as in the recorded runs of E1.
- Voice: three voices of the same open model were compared. `af_heart` has the widest range of pitch (13.5 semitones; the others 10.8 and 9.5). A second model listened to the finished mix and heard every sentence.
- The link and the QR code are gone from the clip. The rules for posts ask for a recording and not for a public link to a working app.
- Failed at first: the walls were so white that the machine disappeared, the worker looked like a shop-window doll, and two labels stood on the caption. All fixed.
- Checks: 51.5 s, 1080 x 1920, 30 pictures a second, 52 MB, loudness -14.7 LUFS. No text stands on other text at 102 moments. The words of the voice are checked against the results (2 and 12 of 12) each time the clip is built. 563 tests passed.
- The old builder of the upright clip is removed from `tools/story/`; it stays in the history.

### 2027-01-02, night: better evidence for the test wafer

- I asked for the strengths and weaknesses, and then for help with the weak points. Claude Code looked first for what costs nothing: better sources.
- Found and checked: an IBM patent (2008) says that in etching on 300 mm wafers a person takes the test wafer out and measures it, and that this can take several hours; GlobalFoundries engineers (2021) etch and measure
  one wafer before the rest; a TSMC factory counted 163 operator errors in 1997 and 19 in 1998. Only the patent was read in full; the other two are an excerpt and an abstract.
- Changed: `docs/project-details.md`, `docs/known-limits.md`, slides 4 and 17, and two answers in the talk. On slide 4 the IBM source takes the place of the Berkeley study, which stays in the details.
- Still open, and still said: no source names a cluster tool like this one, and none says how often a message is missed. The twelve requests with no button ran once.

### 2027-01-02, late night: a second test, and "12 of 12" becomes 11

- Two weak points were left that a test could answer: the twelve requests had run only once, and an AI had written every message. Claude Code proposed to run the twelve two more times and to look for instructions that people
  wrote. It told me before that the result could be worse than 12 of 12, and that the real number has to be written then. I agreed and allowed at most US$12.
- First the plan, then the test: `docs/v7-repeat-plan.md` has the searches, the rule for choosing, the changes to names and times, the checks and the rule for counting. It was saved (commit `c317a09`) before the first search.
  The instructions and their checks were saved (commit `821f368`) before the first run. Nothing in the agent was changed, and no run was repeated.
- Searched: eight searches, 45 documents opened, 8 of them could not be read. Two searches gave nothing that fits. Six instructions are left: four procedures of university cleanrooms and two patents of Applied Materials.
- Result of the twelve: 12, 11 and 12 of 12. Eleven were right in all three runs, and by the rule written before this is the number that counts. In the other one (E8, second run) the AI was right to wait but only 50 % sure, so
  rule G6 called a person without need.
- Result of the six: the AI kept 5, the keyword program 0, the planner alone 0. The sixth (J8) is a real mistake of the AI. The text says that a wafer has to be back before the next one leaves. The AI told the writer exactly
  that, but gave the planner "one chamber at a time", and six times the next wafer left 14 s too early.
- Found by a second count (a script that uses no code of the project) and by a count with every tolerance set to zero: two lots passed only because the checks allow 3 s. Without that it would be 10 of 12 and 4 of 6. This is written in the limits.
- Changed: "12 of 12" is gone from every page, slide, video and text. The results have a new group "from real documents", and the demo has the six new lots, the failed one too. The tables said "wrong decisions: 0". That would have
  hidden J8, so they now say what was counted: unsafe moves of the AI.
- Corrected on the way: a lot of the main example costs US$0.29 and not US$0.34, which is the mean of all twelve.
- Failed at first: on six slides the new sentences were too long for their boxes. The wide video came out with the layout of the upright clip, because one switch was left open when the clip got its own folder. Both fixed.
- Video and clip: the result line was spoken again, and the video has the six documents as well. Two labels that touched another text for half a second were moved.
- The package is now on A4 paper, and its first page no longer calls the public repository "code": it holds the demo and the results, the source repository is private.
- Cost: 30 lots, 1,050 answers, US$9.89. All test runs of version 7 together: US$18.50.
- Checks: 590 tests passed, 21 of them new: they hold the counts, play the two close lots back, and stop any public text that still says 12 of 12. Every page opens without an error, and nothing is wider than the screen, at 1440,
  1366, 390 and 360 pixels; no text stands on other text in any tab of the 3D page. Deck: 20 of 20 slides without a finding. Poster: no finding. Video 84.8 s and 9.8 MB, clip 53.0 s; a second model listened to both and
  heard every sentence. The package has 24 files, all under 10 MB; its first page, the intro and the design note have one page each.

### 2027-01-03: the plan to a real robot, in four cards

- I asked what could make the project look more mature besides practising questions. Claude Code advised against a new feature and proposed a plan in steps with a number for each step. Slide 19, the poster and the talk
  already had a short version without numbers.
- The first draft was a table with long sentences. I said that it was too dense and asked for something simple that is easy to read. It became four picture cards that climb like stairs.
- Decided: advise, then ask first, then act alone. 300 right in a row before the next step, which means a true error rate below 1 % at the 95 % limit. Claude Code proposed the number and I approved it. It is a plan, not a result.
- Changed: the page for judges, part 5 of the talk and two answers for the questions. Two sentences about the waiting time of versions 5 and 6 left the talk to make room.

## Reflection

In Part D of the YAI template. Claude Code drafted the answers from what I had said and decided, and translated them; the last one is edited from my own answer. I checked and approved all of them.
