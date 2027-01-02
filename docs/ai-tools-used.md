# AI tools used

Status: 2027-01-02. This file is updated whenever a tool or model is added.

## Tools and models

| Tool | Model | Used for | Dates |
|---|---|---|---|
| Claude Code (desktop app) | Claude Fable 5.2 (a short part of the session ran on Claude Sonnet 5.5: answers about login and cost, no code) | Read the existing simulator, proposed the plan, wrote `wafer_agent/` (environment, faults, guardrail, baseline, agent, scenarios, harness, report, demo build, live mode), `web/agent.js`, `web/agent.src.html`, the tests, first drafts of the four files in `docs/`, and the presentation assets (`tools/presentation/`, `presentation-assets/`, `results/showcase/`: renders, figures, screenshots, GIF, slide outline). | 2026-12-20 |
| Claude Code (desktop app) | Claude Opus 5.5 | The showcase page `docs/showcase.html` and its scripts in `tools/showcase/` (scene, build, test record, slide captures, text overlap check), the hero render mode in `tools/presentation/render_cad.py`, and a plain-English pass of the page text. | 2026-12-20 |
| Claude Code (desktop app) | Claude Opus 5.5 | The pitch deck `presentation-assets/deck/deck.html` (20 slides, the slide text, layout and speaker notes), its two image crops, its README, and the PDF and PPTX exports; later the larger text and filled boxes I asked for, and `tools/make_submission.py`, which builds the submission folder and zip. | 2026-12-21 |
| Claude Code (desktop app) | Claude Opus 5.5 | For the move to the AI Robotics & Smart Devices track (2026-12-21): the one-page design note `docs/design-note.md` and `docs/safety-and-versions.md`, the trials table `wafer_agent/trials.py` with `results/trials.md` and `results/trials.csv` (built from the finished runs, no model call), two guardrail tests (G3, G7) in `tests/test_agent_env.py`, the track label in the deck, intro, showcase and package, and a check of the 15 low-confidence answers in the all-chambers-busy state | 2026-12-21 |
| Claude Code (desktop app) | Claude Opus 5.5 | Agent version 3 (2026-12-21): found in the recordings that the 15 low-confidence answers name an unsafe action while their own reason names the right one, proposed four fixes (I chose two), wrote the v3 test plan `docs/v3-test-plan.md`, the check set X1 to X6 in `wafer_agent/scenarios.py`, the version switch in `wafer_agent/agent.py`, the guardrail order option in `wafer_agent/guardrail.py`, `wafer_agent/versions.py` with `results/versions/compare.md`, the `--version` option of live mode, nine tests, the v3 rows in the trials table, and the v3 text in the docs, deck and package | 2026-12-21 |
| Claude Code (desktop app) | Claude Opus 5.5 | The poster (`presentation-assets/poster/`), the start page (`docs/index.html`, `tools/build_start.py`), the shared page navigation, the sense, decide, check and act panel and the guided story in the replay page, and the first video script (replaced on 2026-12-23) | 2026-12-21 to 2026-12-22 |
| Claude Code (desktop app) | Claude Opus 5.6 (a short part ran on Claude Sonnet 5.5: file listing and cleanup, no project code) | New poster pictures (fault drawings, plots at poster size, new page captures: `tools/presentation/poster_figures.py`, `tools/presentation/capture_poster.js`) and the smaller submission package, after my review of both | 2026-12-22 |
| Claude Code (desktop app) | Claude Opus 5.6 | The audit of 2026-12-23 that found the first baseline too weak and the answer time missing from the clock; the plan I approved; the stronger rule and the keyword rule's scheduling (`wafer_agent/rules.py`), operator notes and their scoring (`wafer_agent/notes.py`), agent versions 4 and 5 (`wafer_agent/agent4.py`), the test plan `docs/v4-test-plan.md`, the meanings of the test notes, the four development notes, the runner and report (`wafer_agent/v4.py`, `wafer_agent/v4_report.py`), 25 test functions, and the changes to the pages, deck, poster, video and documents that follow from the result | 2026-12-23 |
| Claude Code (desktop app) | Claude Opus 5.6 | The second upgrade of 2026-12-23, after my approval of the plan: the stress test (`wafer_agent/stress.py`, `docs/stress-test-plan.md`), the four unseen fault kinds and the output watchdog, the You decide tab (`wafer_agent/play.py`), rule 6 of the coded rule with its test on 100 fresh scenarios, the badly typed note set and its plan (`wafer_agent/messy.py`, `docs/messy-notes-plan.md`), 18 test functions, and the updates of pages, deck, poster, video and documents. No model call. | 2026-12-23 |
| Claude Code (desktop app) | Claude Opus 5.6 | Agent version 6 (2026-12-23), after my approval of the plan: the planner (`wafer_agent/planner.py`), the reading of notes into orders (`wafer_agent/agent6.py`), the light beams as second witness (`wafer_agent/beams.py`), the change of safety rules G2 and G5 (`wafer_agent/guardrail.py`), the test plan `docs/v6-test-plan.md`, the meanings of the third note set and the fault draws, the report (`wafer_agent/v6_report.py`), 170 new test cases, and the changes to the pages, deck, poster, video and documents that follow from the result | 2026-12-23 |
| Claude Code sub-agents (three) | Claude Sonnet 5.6 | The wording of the 93 test notes, one session per set. They got the meanings only: no code, no prompt, and the instruction to open no files. | 2026-12-23 |
| Claude Code sub-agent | Claude Opus 5.6 | The keyword reader `wafer_agent/note_keywords.py`, the non-AI opponent on the notes. It got the list of order kinds and was told to make it as good as it can; it did not see the test notes or the project. | 2026-12-23 |
| Claude Code (desktop app) | Claude Opus 5.6 for the first four commits of the day, then Claude Fable 5.2 (the `Co-Authored-By` trailer of each commit names the model) | Agent version 7 (2026-12-24), after my approval of the plan. With Opus 5.6: sensors that are wrong now and then, broken wafers and the shape check with the beams (`wafer_agent/beams7.py`, `faults.py`), the three new orders and the reply to the writer (`agent7.py`, `planner7.py`), the changed rules G1 and G5, the test plan `docs/v7-test-plan.md`, the meanings of the fourth note set and the fault draws, and the fault runs. With Fable 5.2: the check of the delivered notes and requests, the counted runs with the model, the report (`v7_report.py`), the tab Break it yourself (`wafer_agent/browser.py`, `web/break_worker.mjs`), notes and orders over SECS/GEM (`wafer_gem/agent_link.py`), the check of the light beams against the CAD model (`cad/beam_sight.py`, `wafer_agent/beam_layout.py`), and the changes to the pages, deck, poster and documents that follow from the result. Later the same day, also with Fable 5.2: the run of the 48 older note scenarios with version 7, the move of the light beams to a place the CAD model allows, the height sensor at each port with its check against the CAD model and its row in `cad/design.py`, the three-step comparison in `wafer_agent/beam_layout.py`, the switch of the demo page, the story and the rounds of You decide to version 7, and the video, the 20 slides and the poster rewritten for version 7, with a second slide check that measures boxes (`tools/presentation/check_deck_boxes.js`) | 2026-12-24 |
| Firecrawl (web search and page reader, a connector in Claude Code) | none | Read the public data sheet of one laser distance sensor (Keyence IL-100 on keyence.com) for the time per reading of a height sensor. The value, 0.33 ms, is in `cad/design.py` as an estimate, because no sensor head is chosen. Nothing about the project was sent. | 2026-12-24 |
| Claude Code (desktop app) | Claude Opus 5.6 | The pages made easier for judges (2026-12-25), after I asked for it: the new start page with two recorded runs side by side (`web/start.js`, `web/start.src.html`, `tools/build_start.py`), the calmer layout of the guided story and a link for every tab (`web/agent.*`, `wafer_agent/build_demo.py`), the 3D showcase moved from version 2 to version 7 (`tools/presentation/make_showcase.py`, `tools/showcase/`), the page pictures (`tools/presentation/capture_start.js`) and the test record that runs four files at a time. No model of the agent was called. | 2026-12-25 |
| Claude Code (desktop app) | Claude Opus 5.6 | The last round before the submission (2026-12-26), after I asked for it: the process log in the YAI template (`docs/process-log.md`, filled in from my notes, the commits and my messages; my own answers are marked as open until I give them), the one-page project intro, the demo page split into two files so that it opens faster, the repairs from the two reader reports (guided story order, end of a lot, You decide, Break it yourself, results in one table, the section "What failed, and what I decided"), the video rendered again with one sentence changed, the 10-minute talk with likely questions, and the answers for the submission form. | 2026-12-26 |
| Claude Code sub-agents (two) | Claude Opus 5.6 | Read the published pages without knowing the project, one as a first-time judge and one as a skeptical reviewer, scored them against the five judging criteria and listed what they did not understand. They changed nothing. | 2026-12-26 |
| Claude Code (desktop app) | Claude Opus 5.6 | The round of 2026-12-30, after I approved its plan: the tabs Be the operator and Trick the robot, the shift report and the cost of a missed note (`web/operator.js`, `wafer_agent/build_demo.py`), the check with a robot that obeys the unsafe notes (`wafer_agent/obey.py`, `results/v4/obey.json`), the page for judges, shorter texts on all pages, the CAD and electronics links for judges, the Blender pictures of the CAD model and the code that puts the robot together from them (`tools/presentation/render_robot.py`, `pack_robot.py`, `web/robot.js`), the demo page in the style of my console (`web/console.css`), and the video, deck and poster with these pictures. No model of the agent was called. | 2026-12-30 |
| Claude Code sub-agent | Claude Sonnet 5.6 | Looked at screenshots of the new pages as a first-time judge and listed what was unclear. It changed nothing. | 2026-12-30 |
| Claude Code sub-agent | Claude Sonnet 5.6 | The wording of the 49 notes of the fourth set in English, Mandarin, Malay and Tamil. It got the meanings only. The notes were used as delivered. | 2026-12-24 |
| Claude Code sub-agent | Claude Opus 5.6 | Translated the 36 notes that are not in English back into English, from the notes alone. Claude Code compared the translations with the meanings; the keyword reader was also run on them. | 2026-12-24 |
| Claude Code sub-agent | Claude Opus 5.6 | Invented the twelve requests E1 to E12 and wrote the function that checks each finished run. It got a description of the tool and the list of the kinds that already exist. | 2026-12-24 |
| Claude Code (desktop app) | Claude Opus 5.6 | The story video and the 30-second clip of 2027-01-01 (`tools/story/`), after I asked for an explainer with a stronger first sentence, 3D pictures and the real results: words, 3D scene, captions, music and sounds (made with numpy). Also the shorter project intro. | 2027-01-01 |
| Claude Code (desktop app) | Claude Opus 5.6 | The round of 2027-01-02, after I had doubted the main example and approved the plan: the search for sources on test wafers, a trial of fault prediction on simulated data (not used, see the process log), and the change of the main example to the test wafer on the start page, the demo, the story, the 3D walkthrough, the deck, the poster, the video, the clip and the documents. Also a mended display on the demo page: the robot tile said "Waits" all the time. No model of the agent was called. | 2027-01-02 |
| Claude Code (desktop app) | Claude Opus 5.6 | Helped with my five reflection answers in the process log (C1 and Part D, 1 to 4). It drafted four of them in Indonesian from what I had said and decided during the project, and edited the fifth from my own answer; then it translated all five into English. I asked for changes, checked them and approved them. | 2027-01-02 |
| Claude Code (desktop app) | Claude Opus 5.6 | The new clip for social media (`tools/story/clip/`), after I said that a viewer would not understand the first one: the order of the story (hook, background, problem, solution, result), a new 3D scene of a cleanroom with a worker, captions, music and sounds. The robot still moves as in the recorded runs. | 2027-01-02 |
| Claude Code (desktop app) | Claude Opus 5.6 | The second test of 2027-01-02, after I had asked for help with the weak points and approved it: the list of weak points, the test plan `docs/v7-repeat-plan.md` (committed before the first search and before the first run), the eight searches and the choice of six instructions, their messages to the robot and their checks (`wafer_agent/requests_docs.json`, `request_checks_docs.py`), the 30 live runs, a second count with a script that uses no code of the project, and the changes to the pages, deck, poster, talk, video, clip and documents that follow from the result. The agent itself was not changed. | 2027-01-02 |
| Firecrawl and the web search of Claude Code | none | Found and read the public sources named in `docs/project-details.md` (First example), and public pages on earlier hackathon winners and on the YAI criteria. For the second test: opened 45 public documents, procedures of university cleanrooms, patents and papers; 8 could not be read. Nothing about me or the project was sent. | 2027-01-02 |
| Kokoro-82M v1.0 (open text-to-speech model, Apache 2.0), run on my laptop | Kokoro, voice `am_puck` | The voice of the story video and of the first clip, which is no longer used. The words are in `tools/story/script.json`. The voice is synthetic, not a person, and no text was sent to an online service. | 2027-01-01 to 2027-01-02 |
| Kokoro-82M v1.0 and Whisper base.en (open speech models), run on my laptop | Kokoro, voice `af_heart` | The voice of the clip for social media of 2027-01-02. The words are in `tools/story/clip/script.json`, drafted by Claude Code. Whisper listened to the finished voice to find the second of every word, for the captions. The voice is synthetic, not a person. | 2027-01-02 |
| Kokoro-82M v0.19 (open text-to-speech model, Apache 2.0), run through sherpa-onnx 1.12.40 on my laptop | Kokoro, voice `af_bella` | The spoken narration of the first judge video (replaced on 2027-01-01). The narration text is in `tools/video/script.json`, drafted by Claude Code. The voice is synthetic, not a person, and no text was sent to an online service. | 2026-12-23 |
| Claude Code skills | none (instruction files) | `simulate-project` and `sim-lab-house-rules` (my own lab rules) set the showcase's tabs, look and data rules; `no-ai-slop` (github.com/petergyang/no-ai-slop, MIT) set the wording rules; `unslop-anything` (design review: a code detector and a page probe, run from outside the repository) found the accessibility fixes listed in the process log for 2026-12-21; `pitch-deck-builder` (my own deck workflow: a slide checker and the PDF and PPTX export scripts, run from outside the repository) built and checked the deck; `competition-poster-builder` (my own poster workflow: layout rules and a render check) did the same for the poster. No code came from them. | 2026-12-20 to 2026-12-21 |
| Anthropic API (Messages) | Claude Opus 5.5 by default (`WAFER_AGENT_MODEL`), effort `low` | The scheduling agent itself: one request per robot decision. Three test runs of S2, one discarded full run (490 calls) the published full run (983 calls) and 3 repeat runs (2,968 calls, about 18 US dollars, estimate from token counts). Version 3 tests on 2026-12-21: versions 2 and 3 on the 6 check scenarios and version 3 on the 24 (1,454 calls, about 7.9 US dollars, estimate). Versions 4 and 5 on 2026-12-23: 2,247 answers, about 14.4 US dollars (estimate). Version 5 on the badly typed set, same day: 829 calls, about 5.3 US dollars (estimate). Version 6, same day: 412 answers, about 2.9 US dollars (estimate), 93 of them for practice on eight notes. Version 7 on 2026-12-24: 936 answers, about 8.6 US dollars (estimate), 1.2 of it for practice. The run script stops itself before its limit: US$8 for the first 823 answers, raised to US$9.60 the same day for the 48 older note scenarios (113 answers, about 1.0 US dollar). On 2027-01-02: 1,050 answers in 30 lots, about 9.9 US dollars (estimate), for two more runs of the twelve requests and one run of the six instructions from documents. | 2026-12-20 to 2026-12-24, 2027-01-02 |
| Claude Code | Claude Opus 5.5 and Claude Fable 5.2. 26 of the 38 commits of 2026-12-02 to 2026-12-12 name Opus 5.5 in their `Co-Authored-By` trailer (20 of them from one Claude Code web session). The other 12 have no trailer: the first is the empty start of the repository on GitHub, and the session records on my laptop show that Claude Code made the other 11, five with Fable 5.2 (3 December) and six with Opus 5.5 (checked 2026-12-26) | The existing simulator this project builds on (`wafer_sim/`, `web/`, CAD, PCB, SECS/GEM console), commits of 2026-12-02 to 2026-12-12 on branches named `claude/...`. | 2026-12-02 to 2026-12-12 |

No other AI tool has been used so far. No code was copied from another competition entry or project; the new
code lives in `wafer_agent/`, `web/agent.*`, `tests/test_agent_*.py`, `tools/presentation/`, `tools/showcase/`,
`presentation-assets/deck/`, `tools/video/`, `tools/make_submission.py` and `docs/`. The showcase page draws its 3D view with plain WebGL written for this project; it loads no library.

## What the AI did in the final project (not only in development)

In the demo version (version 7) the language model reads every note an operator types, in English, Mandarin, Malay or Tamil. It says in one line what it understood,
writes the note as orders from a fixed list, writes one line back to the writer in their language, and reports a confidence. A planner in plain code then plans the lot
by these orders. When a note asks for something the list cannot say, or the confidence is below 0.6, the model takes the scheduling decisions step by step: it reads the
tool state, the notes and the planner's proposal, picks the robot's next action and writes the one-line reason, until a later note settles it. In the 104 known note
scenarios that was the case for 4 of 144 readings. In the 36 lots with a request that fits no order (twelve requests, three runs), the model decided move by move (1,269 answers), and in four of the six lots with an instruction from a document as well. Without a note no model
is used, and machine faults are handled by code alone. The answers are recorded in `results/v4/*_v7_r*/llm_cache.json`. The SECS/GEM link and the tab Break it yourself
replay these recorded answers and call no model.

Version 6, the demo version until 2026-12-24, gave the model the same job in English only, with three orders fewer and no reply to the writer. In its 104 counted note
scenarios 8 of 144 readings went step by step.

Every answer is recorded: `results/v4/*_v6_r1/llm_cache.json` replay the runs of version 6 without an API call (`python -m wafer_agent.v4 run notes3 v6 --k 1`), and the
files `llm_cache.json` in the version 4 and 5 folders of `results/v4/` do the same for those versions. Versions 2 and 3, where the model took almost every decision, are in
`results/llm_cache.json` and `results/versions/`.

## What I decided myself

Decisions I made and gave to the tool as requirements:

- The problem: add a scheduling agent with fault recovery to my cluster-tool simulator.
- The three fault families to cover (wafer stuck or dropped, late process, sensor misreading) and that the agent
  must recover without the operator only when that is safe.
- A fixed-rule baseline with the same interface, run on identical scenarios.
- A guardrail that pauses and asks the operator, with every pause logged.
- The metrics: wafers per hour, robot idle time, faults recovered without the operator, operator pauses, wrong
  decisions; at least 20 seeded scenarios; cases where the agent is wrong are kept.
- A demo page without login, no API key in the page, replay mode plus a local live mode.
- English text everywhere and the MATLAB look. (On 2026-12-30 I changed this for the demo page: it now looks like my operator console. The physics simulator keeps the MATLAB look.)
- Minimum working version first.
- I approved the plan (file list and order of work) on 2026-12-20 before any code was written.
- The move from the AI Agents track to the AI Robotics & Smart Devices track, and the plan for it (design note,
  trials table, labels, a version 3 whose fix I choose), on 2026-12-21.
- Version 3's two changes, out of the four options Claude Code proposed: the reason before the action in the answer,
  and the guardrail's hard rules before its confidence rule; and the API budget for testing it (about 1,500 calls,
  about US$9), on 2026-12-21.
- On 2026-12-23: the plan to test the agent against a stronger rule, to report the result whatever it is, to add
  operator notes including unsafe ones, and an API budget of at most US$15 for it.
- On 2026-12-23: the second upgrade in five steps (stress test, You decide, notes from people, unseen faults, all
  materials), and at most US$6 for the run on the notes from people. The same day I dropped the notes from people, because I want
  no step that depends on others; no note was collected.
- On 2026-12-23: the download of the MaintIE records and at most US$6 for one run on the badly typed set (it cost about US$5.26, 829 calls).
- On 2026-12-23: the plan for version 6, including the change of safety rule G2 (tried out with 3,000 runs with bad controllers), and at most US$4 for its test (it cost about US$2.92).
- On 2026-12-24: the plan for version 7 in five steps, at most US$8 for its test (it cost about US$7.61), the download of Pyodide into the repository, and the change of the
  safety rules for broken wafers and for sensors that are wrong now and then.
- On 2026-12-24, later: to hold back the push and finish every upgrade that was still open. Claude Code had named two of them before: the 48 older note scenarios with
  version 7, with the limit for live runs raised by at most US$2 (it cost about US$1.00), and the move of the light beams to a place that can be built.
- On 2026-12-30: the plan with four features and simpler pages; that the deck and the poster keep their full length; which files judges should find first (CAD, drawings, board);
  and that every picture of the robot comes from the 3D model in Blender, in the style of my console.
- On 2027-01-02: that the main example has to be clear at first sight and must be a request the robot has no button for, because with a button the AI would not be needed; the test
  wafer, out of what Claude Code proposed; a trial of fault prediction, and to leave it out after the result; no new features.
- On 2027-01-02, later: to use the time that is left for the weak points of the project, and at most US$12 for a second test that could make my best result smaller (it cost about US$9.89). The result, 11 of 12 in place of 12 of 12, is on every page.
- The deck: an orange, black and white theme (I changed it from royal blue on 2026-12-21), the story flow of a
  slide template I chose, at most 20 slides, full content.

Design choices proposed by Claude Code and used as proposed. I approved the plans they belong to; I did not check each one
separately:

- The action list the agent chooses from and the split into truth, tracking and sensors.
- The seven guardrail rules G1 to G7 and the confidence threshold of 0.6.
- The assumed times: operator 120 s, sensor recheck 1 s, longest wait 30 s.
- The baseline's rules (first come first served, one retry, alarm on any other disagreement).
- The 24 scenarios and their fault parameters.
- The default model (Claude Opus 5.5) and effort (`low`).
- The definition of "avoidable pause" and "wrong decision".
- The definition of a successful trial and of a false alarm in `results/trials.md`, and that a wafer thrown off the
  blade by a planted drop fault does not make a trial fail.
- The wording of the system prompt in `wafer_agent/agent.py`, including the four fault facts added after the first test run, and the two lines version 3 changes.
- The v3 check set (six scenarios, recipe times and faults) and the rule for when the demo switches to version 3.
- Version 4 and 5 (2026-12-23): the kinds of notes and their meanings, the two prompts in `wafer_agent/agent4.py`, how
  a kept or broken order is scored, and the step from version 4 to version 5.
- The stress test (2026-12-23): the three bad controllers, the four unseen fault kinds, the output watchdog, and the six rounds
  of the You decide tab, which were picked because the note matters in them.
- Rule 6 and the 100 fresh scenarios it was tried on, and how the badly typed note set is made.
- Version 6 (2026-12-23): the list of order kinds, the planner's method, the use of the light beams as second witness and the wording of the changed rules G2 and G5, the kinds in the
  third note set, and the prompt.
- Version 7 (2026-12-24): the three new orders, the wording of the prompt, the fault kinds of the harder set and the shape check with four rim points, the wording of the
  changed rules G1 and G5, the kinds in the fourth note set, the rule for when version 7 becomes the demo version, the messages of the SECS/GEM link, and the three
  beam layouts checked against the CAD model. After the counted runs: where the two beams stand now, the height sensor on the centre line of each port and its 0.5 mm
  band, keeping the tested stroke of a beam check so that the recorded answers still fit, and the new guided story.
- Using the existing FreeCAD model with 3 process chambers for the renders instead of a new OpenSCAD model with 4.
- Keeping the cache per scenario and discarding the first full run.
- The showcase: the illustrative fab bay around the tool (sizes in `tools/showcase/scene.json`), the camera views,
  the walkthrough steps (first S3 with version 2, from 2026-12-25 K29 with version 7, since 2027-01-02 the test wafer E1), and plain WebGL instead of the three.js library.
- The start page (2026-12-25): which run is played side by side, the order of the sections, and the table for judges.
- The start page and demo page on 2026-12-26: which reports of the two readers to follow, the order of the guided story, which recordings load first, and the five rows of "What failed, and what I decided".
- The pages of 2026-12-30: the wording of the new tabs, how the harm of an obeyed unsafe note is counted, the inputs of the cost estimate, and the camera angle of the renders.
- The pages, deck, poster and video of 2027-01-02: which recorded run shows the test wafer, which three other requests stand beside it, the sources that are quoted, and the wording.
- The second test of 2027-01-02: the eight searches and the rule for choosing, which six instructions came out of it and how names and times were changed, the checks and their tolerance of 3 s, and that a request counts
  only when all three runs keep it.
- The deck: which numbers and claims go on which slide, the slide titles, and the speaker notes (to be rewritten
  in my own words before I present).

## How AI output was checked

- 449 automated tests for the agent, the planner, the port sensors, the rules, the notes, the guardrail and the SECS/GEM link; 590 tests in the repository, all pass (2027-01-02).
- Before version 3 was run, the published version-2 run was replayed from its cache with the new code: the metrics
  of all 24 scenarios are identical.
- Every agent pause in the published version-2 run was read one by one; the findings are in `docs/project-details.md`.
- The harness records every wrong decision and every pause with the truth-based judgement.
- The replay page was opened in a browser and checked for console errors.
- The showcase page checks itself on screen: wafer balance per unit (18 of 18 close), flow totals against the
  balance, and equipment values against `wafer_sim/data/params.json` (8 of 8 match). A text overlap check
  (`tools/showcase/overlap_check.js`) found 0 overlaps on 14 views, each at 1440 x 900, 1024 x 768 and 390 x 844 (2026-12-25).
  Screenshots of every tab were looked at.
- The video draws the robot, the wafers, the notes and the reasons from the recorded runs. A first version showed the
  wrong decision (wafer 4 instead of wafer 7); a check in `tools/video/stage.js` now stops the build when the narration and the runs differ.
- The story video of 2027-01-01 takes its moves and messages from two recorded runs. `tools/story/make.py` compares the numbers the voice says with the result files and stops
  the build when they differ, and `tools/story/frames.cjs` reports text that is cut, outside the picture or on top of other text.
- The 42 lots of the twelve requests and the six instructions were played back from the recorded answers without a model call, with the same moves. A second count from the raw recordings, by a script without the code of the
  project, and a count with every tolerance set to zero found the two lots that passed only because of the tolerance; they are named in `docs/known-limits.md`.
- I have not read the code listed above line by line. I rely on the tests and checks described here.
