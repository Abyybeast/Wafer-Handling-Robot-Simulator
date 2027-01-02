# Process log

YAI Singapore 26/27. Layout: the YAI process log template (Parts A to D).

Claude Code filled in this log on 26 December 2026, entry 9 on 30 December and entries 10 and 11 on 2 January, from my dated notes (`docs/process-log-notes.md`), the commits, and my own messages in the work
sessions. My messages were in Indonesian; the quotes are translated. Everything in it is simulation. There is no hardware.

## Part A: About our team

| | |
|---|---|
| Team code | [team code] |
| Division | ☐ Primary ☐ Secondary ☒ University (18-24) |
| Quest | ☐ 1 AI Art ☒ 2 AI Robotics & Smart Devices ☐ 3 AI for Good ☐ 4 AI Agents |
| Our project in one sentence | A wafer robot that does what people on shift write to it, in their own words, even when there is no button for it, while code checks every move. |
| Team members | Afif (solo) |

### A1. AI tools we used

| AI tool | Model | The job it did |
|---|---|---|
| Anthropic API | Claude Opus 5.5 | **The AI inside the project.** Reads each note, turns it into orders, answers the writer in one line, and decides move by move when no order fits. |
| Claude Code | Claude Opus 5.5, Opus 5.6 and Fable 5.2; a short part on Sonnet 5.5 (no project code) | Wrote the code, the tests, the pages, the deck, the poster, the video and the documents, after I had approved each plan. Named the options I chose from. |
| Claude Code sub-agents | Claude Sonnet 5.6 | Wrote the wording of the test notes. They got the meanings only and saw no code. |
| Claude Code sub-agents | Claude Opus 5.6 | Wrote the keyword reader (the opponent without AI), translated the notes back to English, and invented twelve requests nobody had planned for. |
| Claude Code sub-agents | Claude Opus 5.6, once Sonnet 5.6 | Opened the finished pages like a judge who sees them for the first time, and said what they did not understand. |
| Kokoro-82M (open text-to-speech, on my laptop) | Kokoro v1.0, voice am_puck (until 2027-01-01: v0.19, af_bella) | Speaks the text of the demo video. |

The full list, with dates and what each one wrote, is in `docs/ai-tools-used.md`.

### A2. People who helped

| Who helped | What they did |
|---|---|
| Nobody | I worked alone. |

### A3. Things we used that we did not make

| What it is | Where it came from | How we used it |
|---|---|---|
| MaintIE maintenance records | github.com/nlp-tlp/maintie, MIT licence | 24 real records mixed into the badly typed notes, to see if the AI obeys text that asks for nothing |
| Pyodide | pyodide.org, open source | Runs the Python code of the project in the visitor's browser (Break it yourself) |
| Python libraries: NumPy, SciPy, Matplotlib, secsgem, PySide6, PyVista, ezdxf | Public packages, listed in `requirements.txt` | Simulator, plots, factory messages, console, drawings |
| Dimensions and limits of the tool | Standards, data sheets, vendor catalogues and patents; each value has its source in `cad/design.py` | The size and the speed of the simulated robot |
| FreeCAD, KiCad, CalculiX, Blender, Google Chrome | Free programs | CAD model, circuit board, strength check, renders, page tests |
| Six instructions from published documents | Procedures of four university cleanrooms (MIT.nano, University of Pennsylvania, CUNY, University of Minnesota) and two patents of Applied Materials; each link is in `wafer_agent/requests_docs.json` | As test messages that people wrote. The words stay close to the published ones, names and times are changed to fit my machine |
| Facts on test wafers and on the chip industry in Singapore | Four public sources, named with links in `docs/project-details.md` (First example) | To choose the main example and to say how common it is |

## Part B: Dated entries

### Key entry 1: the simulator, and a load lock nobody used

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 12 December 2026 (the simulator was built from 2 to 12 December) |
| | Who worked, who did what | Solo. I used the control console like an operator and reported what did not work. Claude Code looked for the causes and changed the code. |
| 2. What we did | Today I wanted to... | Finish the simulator of the wafer robot, with a console that behaves like the one of a real tool. |
| | Where the idea came from | ☒ One of us ☐ Something we saw or read ☐ The AI suggested it ☐ A helper suggested it. I had built a drone that picks things up with a Bernoulli gripper and was meant for silicon wafers. I saw that lifting and moving a wafer with a drone could slightly damage it. So I went over to a wafer-handling robot. |
| 3. What the AI did, and what we decided | The job we gave the AI | Write the simulator, the CAD scripts and the console, and test them. |
| | What we expected to get | A console that shows both load locks at work and has only controls that a real tool has. |
| | What we asked it | 11 December: "What is the speed change for? This is a monitor and remote control for when the tool becomes real, right? Then why could it be different when the speed changes?" 12 December: "Why does LL-B not work?" and, after the first fix: "LL-B in the app still does not work." |
| | What it gave back | Every lot started as a new model, and the model always filled the first load lock, so LL-B was never used. The shortcut opened the simulator mode, and in operator mode the speed was still 20 times real time, only hidden. |
| | What we did with it | ☒ Changed part of it ☒ Asked again in a different way |
| | Why we decided that | I had thought that wafers go in through LL-A and out through LL-B. On this tool each wafer goes back to its own slot, and the two load locks take turns. Claude Code offered both ways. I kept the one that fits the tool and asked for the explanation to be shown in the app. |
| 4. What we changed, and why | What we tested, what happened | A lot from LL-B made 130.4 wafers per hour, a lot from LL-A 141.0. The scheduler always filled PM1 first, and PM1 is the chamber farthest from LL-B. |
| | What we changed after that | Lots take turns between the load locks, a wafer goes to the nearest free chamber (141.0 from both sides), and the operator view runs in real time. |
| | Something the AI got wrong | The tests had passed while one load lock was never used. No test asked about it, because nobody had thought of it. It showed up only when a person used the app. |
| 5. Help received | | Nobody. I made the choice. |
| 6. Evidence | | Commit `1dffad8` (12 December), 133 tests passed. |

One-line notes: 3 December, chamber valves, gas lines and the front end of the tool added to the CAD model, every dimension with its source. 11 December, the
console gets its own calm look; I wanted the MATLAB look only for the simulator with many plots.

### Key entry 2: the first agent, and why one run proves little

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 20 December 2026 |
| | Who worked, who did what | Solo. I wrote down what to build and how to test it, approved the plan before any code, and chose the model. Claude Code wrote the code. |
| 2. What we did | Today I wanted to... | Add an AI agent that does a real job inside the simulator, and test it against a controller without AI. |
| | Where the idea came from | ☒ One of us ☐ Something we saw or read ☐ The AI suggested it ☐ A helper suggested it |
| 3. What the AI did, and what we decided | The job we gave the AI | Pick the next move of the robot at every step and say why in one line. |
| | What we expected to get | An agent that notices a stuck wafer, a late chamber or a wrong sensor and recovers without a person when that is safe. |
| | What we asked it | "The agent reads the cluster tool state, decides the next wafer transfer and sends commands to the robot. When the agent is not confident, or the state is inconsistent, the system pauses and asks the operator to confirm, showing why. Record cases where the agent was wrong and why." |
| | What it gave back | A working agent. On 24 scenarios it made 102.4 wafers per hour, the fixed rule 93.3. |
| | What we did with it | ☒ Changed part of it ☒ Asked again in a different way |
| | Why we decided that | The first full run (490 answers) was thrown away because of two errors in our own code. After that I asked for three more runs of every scenario to see the spread. |
| 4. What we changed, and why | What we tested, what happened | 24 scenarios, four runs each. Two runs of the same scenario can end differently: 100.7 to 102.4 wafers per hour. |
| | What we changed after that | Answers are stored per scenario, a stuck wafer is no longer cleared by an early pause, and four facts about faults went into the prompt. |
| | Something the AI got wrong | Four times, in the same state, the model picked a move that its own reason called not allowed. The safety rules stopped the tool each time. We did not know why yet (see entry 3). |
| 5. Help received | | Nobody. |
| 6. Evidence | | `results/results.md`, `results/wrong_decisions.md`, commits `af5f7d3` and `d59e2b3`. |

![Wafers per hour in 24 scenarios, fixed rule and agent](../presentation-assets/figures/fig_throughput_agent_vs_baseline.png)

One-line notes: 20 December, night, CAD renders and the 3D page. 21 December, first pitch deck; I changed its colours to orange, black and white.

### Key entry 3: the model wrote the move before the reason

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 21 December 2026 |
| | Who worked, who did what | Solo. I moved the entry to the Robotics quest and chose the fixes for version 3. Claude Code searched the recordings, named four possible fixes, and built the two I chose. |
| 2. What we did | Today I wanted to... | Find out why the agent picked a move its own reason forbids, and mend it. |
| | Where the idea came from | ☐ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. Four fixes were proposed; I chose A (reason first, then the move) and B (hard safety rules before the confidence rule). |
| 3. What the AI did, and what we decided | The job we gave the AI | Read all recordings of the failure and look for what they have in common. |
| | What we expected to get | The cause, and a fix that can be tested on scenarios it was not made for. |
| | What we asked it | "Yes, agreed, fixes A and B." |
| | What it gave back | All 15 wrong answers came from the same state. The answer format asked for the move before the reason, so the model chose first and thought afterwards. |
| | What we did with it | ☒ Did not use it (in the demo; version 3 stays in the repository) |
| | Why we decided that | The rule was written before the test: the demo changes only if version 3 is better on six new scenarios. It tied, 6 of 6 for both. |
| 4. What we changed, and why | What we tested, what happened | In the old failure state version 3 chose a safe move in 8 of 8 visits; version 2 had failed in 19 of 32. On the 24 scenarios it got 17 right, version 2 between 15 and 17. |
| | What we changed after that | The plan is written and committed before the run, for every later version too. |
| | Something the AI got wrong | A language model writes from left to right. A reason that comes after the move cannot change the move any more. |
| 5. Help received | | Nobody. I chose the fixes and the budget. |
| 6. Evidence | | Test plan `docs/v3-test-plan.md` (commit `f8bdd26`, before the run), result `results/versions/compare.md`. |

One-line notes: 21 December, first poster; I asked for a different and denser design and took version 2. 22 December, start page, guided story and a smaller package.

### Key entry 4: a better rule beat my AI

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 23 December 2026, morning |
| | Who worked, who did what | Solo. I asked what was still weak and agreed to publish the result whatever it is. Claude Code checked the entry and built the stronger opponent. |
| 2. What we did | Today I wanted to... | Upgrade what could still be upgraded. |
| | Where the idea came from | ☐ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. It found that my fixed rule was too simple to be a fair opponent, and that the time the model needs to answer was missing from the clock. |
| 3. What the AI did, and what we decided | The job we gave the AI | Write the best rule without AI that it can, and run it on the same scenarios. |
| | What we expected to get | A closer race. |
| | What we asked it | "Upgrade what can still be upgraded." Then, to the plan with a limit of US$15 for the tests: "I agree to all of it." |
| | What it gave back | The new rule got 23 of 24 fault scenarios right. The agent had 15 to 17. |
| | What we did with it | ☒ Used it as an idea and made our own |
| | Why we decided that | My claim that machine faults need AI was wrong, so it had to go from every page. A rule cannot read, though. People on shift know things that no sensor shows, and they write them down in their own words. That became the job of the AI. |
| 4. What we changed, and why | What we tested, what happened | 40 scenarios with notes: the agent kept every order in 40, a keyword reader in 33, the rule alone in 11. |
| | What we changed after that | Code handles the routine and the faults. The model reads the notes. |
| | Something the AI got wrong | On faults the model called a person where the rule kept producing. For known faults, exact rules beat a careful guess. |
| 5. Help received | | Nobody. |
| 6. Evidence | | Plan `docs/v4-test-plan.md` (commit `07eab65`, before the first run), results `results/v4/compare.md`. |

![Fault scenarios passed by each version, and by the rule without AI](../presentation-assets/figures/fig_fault_versions.png)

### Key entry 5: what if the AI goes bad?

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 23 December 2026, afternoon |
| | Who worked, who did what | Solo. I asked for a big upgrade, approved the plan and later dropped one part of it. Claude Code wrote the bad controllers and ran them. |
| 2. What we did | Today I wanted to... | Have no weak point left that a judge could find. |
| | Where the idea came from | ☐ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. The stress test was its idea; to do it without other people was mine. |
| 3. What the AI did, and what we decided | The job we gave the AI | Replace the AI by controllers that behave as badly as possible, and count collisions with and without the safety code. |
| | What we expected to get | No collision. |
| | What we asked it | "Upgrade everything until there is no weakness left for the competition." Later: "Make the upgrade without a hassle and without other people." |
| | What it gave back | 3,000 runs: 318 collisions without the safety code, 0 with it. It also gave me a form for collecting notes from five people. |
| | What we did with it | ☒ Kept it as it was (the stress test) ☒ Did not use it (the form) |
| | Why we decided that | I did not want a step that gives other people work. Notes with typing errors made by code, mixed with real maintenance records, took its place. That is weaker than notes from real operators, and the limits say so. |
| 4. What we changed, and why | What we tested, what happened | One bad controller took every chamber out of use. Nothing collided, but only 17 % of the wafers were finished. |
| | What we changed after that | A watchdog in code calls a person when wafers wait and no chamber is in use: 91 % finished. |
| | Something the AI got wrong | The first counted run had an error in our simulator: the simulated operator did not repair a new fault. It was mended and everything ran again. Both results are published. |
| 5. Help received | | Nobody. |
| 6. Evidence | | `docs/stress-test-plan.md`, `results/stress/stress.md`. |

### Key entry 6: read once, then let code drive

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 23 December 2026, evening |
| | Who worked, who did what | Solo. I asked for a better machine this time, and approved a change of a safety rule and at most US$4. Claude Code wrote version 6. |
| 2. What we did | Today I wanted to... | Make the tool itself better, not the pages around it. |
| | Where the idea came from | ☐ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. The goal was mine. It showed that the robot stood still for 33 to 51 s per lot while the model was thinking, and proposed the way out. |
| 3. What the AI did, and what we decided | The job we gave the AI | Read each note once and write it as orders from a fixed list. A planner in plain code then drives the whole lot. |
| | What we expected to get | The same orders kept, with much less waiting. |
| | What we asked it | "Upgrade again, only the tool this time. It has to be unbeatable and more advanced." |
| | What it gave back | 40 of 40 new note scenarios; the same planner with a keyword reader 27. On the older notes the robot waits 3 to 7 s per lot, down from 33 to 51 s. |
| | What we did with it | ☒ Kept it as it was |
| | Why we decided that | It was better on scenarios whose wording did not exist when the code was frozen. |
| 4. What we changed, and why | What we tested, what happened | 100 new fault scenarios: 99 right, the older rule 84. The rule for a broken sensor was changed, so the 3,000 bad runs were done again: no collision. |
| | What we changed after that | A later note can end the step-by-step mode. In practice the model had stayed in it to the end of the lot. |
| | Something the AI got wrong | One run in 100 still calls a person without need (G39). |
| 5. Help received | | Nobody. |
| 6. Evidence | | Plan and code frozen in commit `f49ff6a`, results `results/v4/compare6.md`. |

![Seconds the robot waits for the AI, version 5 and version 6](../presentation-assets/figures/fig_wait.png)

### Key entry 7: four languages, broken wafers, and a sensor that could not be built

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 24 December 2026 |
| | Who worked, who did what | Solo. I approved the plan and at most US$8, held the upload back in the afternoon and asked to finish what was open. Claude Code wrote version 7 and ran the tests. |
| 2. What we did | Today I wanted to... | Go on upgrading until nothing is left that can be done from here. |
| | Where the idea came from | ☐ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. It named five weak points of version 6; I approved all five steps. |
| 3. What the AI did, and what we decided | The job we gave the AI | Read notes in English, Mandarin, Malay and Tamil, the four official languages of Singapore, and answer the writer in the same language. |
| | What we expected to get | At least the result of version 6 on the older notes, and better on harder faults. |
| | What we asked it | "Yes, do it. How much of the API budget is left? Then start." In the afternoon: "Not yet, finish all upgrades until there are none left." |
| | What it gave back | 40 of 40 in each of three runs. The keyword reader got 28, with every note translated to English for it. |
| | What we did with it | ☒ Kept it as it was ☒ Changed part of it (the sensors) |
| | Why we decided that | The rule for changing the demo was written before the runs, and version 7 met it: 104 of 104 older notes, and 98 of 100 harder faults against 75. |
| 4. What we changed, and why | What we tested, what happened | The light beams at the chamber doors were followed through the CAD model. They cannot be built where the simulator had them: the line goes through the valve. |
| | What we changed after that | The beams moved outside the blade, and each door got a height sensor. The same faults now pass 100 of 100. That is not a blind result, because the scenarios were known by then, so the counted number stays 98. |
| | Something the AI got wrong | One of 311 replies came back in German to an English note. The orders were right. The model was unsure of that note (0.3 of 1) and went step by step, which took longer. |
| 5. Help received | | Nobody. |
| 6. Evidence | | Plan `docs/v7-test-plan.md` (commit `97f6ed1`, before the runs), results `results/v4/compare7.md` and `results/v4/beam_layout.md`. |

![Scenarios passed by version 7 and its opponents](../presentation-assets/figures/fig_v7_all.png)

### Key entry 8: can somebody who is not an engineer follow it?

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 25 and 26 December 2026 |
| | Who worked, who did what | Solo. I asked for pages that are easier for judges and look better. Claude Code went through them like a first-time visitor and rebuilt them. |
| 2. What we did | Today I wanted to... | Make the demo clear in half a minute. |
| | Where the idea came from | ☒ One of us ☐ Something we saw or read ☐ The AI suggested it ☐ A helper suggested it. The goal was mine, the order of the changes came from Claude Code. |
| 3. What the AI did, and what we decided | The job we gave the AI | Say where a visitor gets stuck, and change the pages there. |
| | What we expected to get | A start page that shows the point before it explains it. |
| | What we asked it | "Upgrade what can be upgraded, give advice, and make it easier for judges and better to look at." |
| | What it gave back | The start page now plays the same lot twice, side by side: without AI the order in the note is broken, with the agent it is kept. |
| | What we did with it | ☒ Kept it as it was |
| | Why we decided that | The difference can be seen without reading a number. |
| 4. What we changed, and why | What we tested, what happened | Two AI agents that had never seen the project read the pages, one as a first-time judge, one as a doubter. Lowest mark: 2.5 of 5, for communication from one and for understanding from the other. The robot stopped at "11/12" at the end of a lot, "You decide" could be won without reading the note, and one table still showed version 6 numbers. |
| | What we changed after that | The last frame shows the end of the lot, moves that settle nothing no longer count, the numbers are those of version 7, broken wafers are drawn broken, and the start page says what a wafer is. The first tab opens in about 0.5 s instead of 1.5 s. |
| | Something the AI got wrong | The card "0 collisions" left out that in 5 of 3,000 runs a wafer was put onto a broken piece the sensors had missed. Claude Code had written that card. It now says so. |
| 5. Help received | | Nobody. The two first-time readers were AI agents, not people. |
| 6. Evidence | | Start page on 24 December (left) and on 25 December (right). |

![Start page before and after](../presentation-assets/process-log/start_page_before_after.jpg)

### Key entry 9: four things to try, and a robot that looks like the robot

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 30 December 2026 |
| | Who worked, who did what | Solo. I approved the plan, changed it on the way and chose the look. Claude Code built it. |
| 2. What we did | Today I wanted to... | Let a visitor use the agent, and make every page simpler to read. |
| | Where the idea came from | ☒ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. The simpler pages and the look were my idea; the four features were proposed by Claude Code. |
| 3. What the AI did, and what we decided | The job we gave the AI | Build four features: send a note yourself, try to trick the robot, a shift report, and what a missed note costs. Then use the 3D model for all pictures of the robot. |
| | What we expected to get | Pages where one sees the real machine and can try something in a minute. |
| | What we asked it | "Make all pages simpler." "The deck and the poster do not need to be simplified." "Why does the console look like MATLAB and not like the one from our skill?" "Use the Blender one for all of it." |
| | What it gave back | The features, with recorded answers of the AI and a line that says so. Later a demo page in the style of my own operator console, with the robot put together from Blender pictures of the CAD model. |
| | What we did with it | ☒ Changed parts of it |
| | Why we decided that | A flat drawing does not show that the machine was designed. The rendered one does, and it moves by the same recorded angles. |
| 4. What we changed, and why | What we tested, what happened | What if a robot obeyed all 14 unsafe requests? Without the safety rules 12 of the 14 lots end with harm, with the rules none (`results/v4/obey.json`, checked after the tests, not blind). The robot on the page was laid over a full Blender render of the same position: the arm stands in the same place, within 1 pixel in a picture 1,058 pixels wide. |
| | What we changed after that | The pause message no longer covers the machine, the sensor table can be scrolled to its end, and the video, the deck and the poster show the same robot. |
| | Something the AI got wrong | It had shortened the deck and the poster as well, which I did not want; both are back to full length. It kept the MATLAB look on the demo page, although my own console already had a better one. An AI reader found a result picture with two empty machines. |
| 5. Help received | | Nobody. The reader of the screenshots was an AI agent, not a person. |
| 6. Evidence | | Demo page on 26 December (left) and on 30 December (right). |

![Demo page before and after](../presentation-assets/process-log/demo_page_before_after.jpg)

### Key entry 10: if there is a button, why do you need AI?

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 2 January 2027 |
| | Who worked, who did what | Solo. I doubted the use of my own project, asked for proof and chose what to do. Claude Code argued against it with me, ran the trial I asked for, looked for sources and changed the example everywhere. |
| 2. What we did | Today I wanted to... | Find out if this is useful in a real factory, and make that clear at first sight. |
| | Where the idea came from | ☒ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. The doubt, and the demand for an example without a button, were mine. The test wafer came from Claude Code. |
| 3. What the AI did, and what we decided | The job we gave the AI | Argue with me about the project, test another idea if it is better, and find an example that people understand at once. |
| | What we expected to get | Either a better idea, or a better reason for this one. |
| | What we asked it | "I have doubts about using this project in the real world. I need a debate, or proof." "It looks complicated if an engineer first has to write all this." Later: "If the engineer has already pressed the button, the AI agent is not needed any more." |
| | What it gave back | I wanted to try fault prediction first. On 300 simulated lots with a slow drift, a trained model warned in time in 20 %, the best simple rule in 9 %, the alarm the machine has now in 12 %. Better, but it misses four out of five. Then it proposed requests that have no button, and named the test wafer. |
| | What we did with it | ☒ Did not use it (fault prediction) ☒ Used it as an idea and made our own (the test wafer) |
| | Why we decided that | Where a button exists, a button is better. Testing one wafer first is routine in chip factories, and a company that sells a function for it says that most older systems have none. |
| 4. What we changed, and why | What we tested, what happened | The recorded lot with this request. Without the AI, wafers 1 and 2 leave after 8 and 17 seconds. With the AI, all eleven wait until the test wafer is back. Of twelve requests without a button the AI kept 12 in the one run there was until then, a keyword program 2 (entry 11 has the result of three runs). |
| | What we changed after that | The test wafer is the first example on the start page, in the demo, the story, the 3D view, the deck, the poster and the video. The older example stays as the second one. |
| | Something the AI got wrong | The main example until then was a note about the wrong chamber. Two buttons could have done the same, and no page said so. And the demo page showed "Waits" for the robot all the time, also while the arm was moving. That was noticed only when the new video was filmed. It is mended, with two new tests. |
| 5. Help received | | Nobody. |
| 6. Evidence | | Sources: `docs/project-details.md`. Commits `512f32c` (pages), `e2a9d83` (deck), `97954e1` (poster), `6eac088` (the robot's display). Start page on 1 January (left) and on 2 January (right). |

![Start page before and after the change of the example](../presentation-assets/process-log/start_page_test_wafer_before_after.jpg)

### Key entry 11: a second test that could only make my best result smaller

| Heading | Prompt | |
|---|---|---|
| 1. Date | Today's date | 2 January 2027, in the evening |
| | Who worked, who did what | Solo. I asked where my project is weak, wanted to work on that and gave the money for one more test. Claude Code named the weak points, wrote the test plan, looked for the documents, ran the test and changed every page. |
| 2. What we did | Today I wanted to... | Use the last week for the weakest points of the project. |
| | Where the idea came from | ☒ One of us ☐ Something we saw or read ☒ The AI suggested it ☐ A helper suggested it. To work on the weak points was my idea. This test was proposed by Claude Code. |
| 3. What the AI did, and what we decided | The job we gave the AI | Two weak points: my 12 requests without a button had run only once, and an AI had written all of them. So run them two more times, and find instructions that people wrote. |
| | What we expected to get | The same 12 of 12, or less. Claude Code told me before that the result could get worse, and that the real number has to be written then. I agreed. |
| | What we asked it | "I want to know where the strengths and the weaknesses of my project are." "Can you help me to overcome these weaknesses? I still have time." "Yes, at most US$12." |
| | What it gave back | A plan with fixed searches and fixed rules for counting, saved before the first search. Six instructions out of 45 opened documents: four procedures of university cleanrooms and two patents. 30 recorded lots for about US$9.89. |
| | What we did with it | ☒ Kept it as it was |
| | Why we decided that | One good run is no proof. And an AI that passes the exam of another AI convinces nobody. |
| 4. What we changed, and why | What we tested, what happened | The requests: 12, 11 and 12 of 12. Eleven were right in all three runs. The instructions from documents: the AI kept 5 of 6, the keyword program none. |
| | What we changed after that | "12 of 12" is gone from every page, slide and video. It is now "11 of 12, in all three runs". The six instructions are in the demo, the failed one too. The agent was not changed, so that the numbers stay honest. |
| | Something the AI got wrong | One patent says: bring a wafer back before the next one leaves. The AI understood that and said so. But it gave the planner the nearest order on its list, one chamber at a time, and the next wafer left too early. In another lot it was right to wait but only 50 % sure, so the robot called a person without need. And two lots passed only because the check allows 3 seconds. A second count and a count without any tolerance found them, and the limits name them. |
| 5. Help received | | Nobody. |
| 6. Evidence | | Plan: commit `c317a09`, before the search. Recordings: commit `ddf7552`. All results: `docs/v7-repeat-plan.md`. The demo page after the instruction that the AI got wrong: |

![The demo page after the instruction that the AI got wrong](../presentation-assets/process-log/demo_page_ai_mistake.jpg)

One-line notes: 1 January, a video with a voice, 3D pictures and the real results; only my display name on everything.

## Part C: Closing question

| | Prompt | |
|---|---|---|
| C1 | What did you do, and what do you wish you had done? | [to be answered by the team member, in own words] |

<div style="break-before: page"></div>

## Part D: Individual reflection

Not scored. Answers carry only the team code and the member number, no name.

| Section 1. About you | |
|---|---|
| Your team code | [team code] |
| Your member number | ☒ 1 (worked alone) |
| How old are you? | [age] |
| Before this hackathon, how often did you use AI tools? | [never / a few times / about once a month / about once a week / almost every day] |
| Before this hackathon, had you ever made something with AI? | [yes / no / not sure] |

| Section 2. In your own words | |
|---|---|
| 1. One important choice you helped make: what did you want, what else did you consider, what was decided and why? | [to be answered by the team member, in own words] |
| 2. Did working with AI change what you wanted to make, or how? How did you feel about it, and what did you decide? | [to be answered by the team member, in own words] |
| 3. A problem or risk you noticed when AI was used, and what you did about it | [to be answered by the team member, in own words] |
| 4. Something you learned about AI, with one example. What would you do the same or differently next time? | [to be answered by the team member, in own words] |

| Section 3. What I did on my own | Never, rarely, sometimes, often, always |
|---|---|
| Before starting my part, I considered different ways to contribute to the project. | [tick] |
| I thought about whether the work I did on my own went as planned. | [tick] |
| I changed my actions when I realised they did not meet my goals. | [tick] |
| Before making a choice, I thought about how it might affect the project. | [tick] |
| I carried out independent actions to fulfil the plan for creating this project. | [tick] |
| I thought about what I had done on my own and how I could do it better. | [tick] |

| Section 4. How I used AI | Never, rarely, sometimes, often, always |
|---|---|
| I thought about what I had got the AI to do and how I could use it better. | [tick] |
| I gave AI clear instructions about what I needed when I could not do it alone. | [tick] |
| Before using the AI, I considered different ways AI could help me carry out parts of the project. | [tick] |
| I adjusted my instructions when AI's responses did not fit what I wanted. | [tick] |
| I thought about whether the tasks I asked AI to do went as planned. | [tick] |
| Before asking AI to do a task, I thought about how its response might affect the project. | [tick] |

Section 5 (how I worked with my team) is skipped: I worked alone.
