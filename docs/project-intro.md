# Project intro: a wafer robot that reads what people type

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices · solo entry

## One sentence

People on shift type notes to a chip-making machine in their own words and language; an AI reads each note once and turns it into orders, code
drives the robot by them, and seven safety rules check every move.

## The idea and the problem

Computer chips start as thin, round slices of silicon called wafers. Inside the machine that processes them, one robot carries every wafer between two
entrance chambers (load locks) and three process chambers, in vacuum.

I first built a drone that lifts things with a Bernoulli gripper and was meant for wafers. I saw that moving a wafer with a drone could slightly damage it, so I
went over to a robot arm and built a simulator of the whole machine. Then came the next gap. A control program knows its sensors and its timers. It does not know what
the people around the machine know: *"PM1 gets opened for cleaning in 3 minutes"*, *"wrong chamber in my last note, sorry"*. Today somebody has to stop the machine or
change its program for that.

## How to use it

Open **https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/** (no login, laptop or phone).

- **Half a minute:** the start page plays the same lot twice, without and with the AI.
- **Three minutes:** the demo has four examples: a corrected note, a note in Mandarin, an unsafe request, a broken sensor. Each shows what happened, what the AI understood and what the robot does.
- **Try it:** the page for judges lists every other tool. You decide lets you pick the robot's moves; Break it yourself lets you break a sensor or a wafer and watch the robot deal with it.

## The AI's job, with one piece of evidence

The AI (Claude Opus 5.5) reads each note, says in one line what it understood, writes it as orders such as "no new wafer into PM2", and answers in the writer's
language. When no order fits, it picks the robot's moves one by one, each with a reason and a confidence.

**Take the AI out and the job fails.** On 40 scenarios with notes in English, Mandarin, Malay and Tamil:

| Same robot, same planner | Every order kept |
|---|---|
| Nobody reads the notes | 9 of 40 |
| A keyword reader without AI, with every note translated to English for it | 28 of 40 |
| **The AI agent** | **40 of 40, in each of three runs** |

## Boss Check

**The loop works.** Sense: wafer sensors, two light beams and a height sensor at every chamber door, timers, and the notes. Decide: the AI reads, the planner in code
plans. Check: seven rules in code refuse unsafe moves and call a person when the state is unclear or the AI is unsure. Act: the robot moves. The demo shows all
four at every step.

**Why AI beats a simple rule here.** Only for reading. A rule I had built without AI handled machine faults *better* than my first AI agents (23 of 24 against 15 to 17), so I gave
the faults back to code. The AI kept the part that rules cannot do: understanding what people mean, corrections included.

## What I tested

All in simulation. Each plan was written before its runs.

- **Notes:** 40 scenarios in four languages, 12 kinds of request that another AI session invented (12 of 12), and 104 older ones (104 of 104).
- **Machine faults:** 100 harder scenarios with unreliable sensors and breaking wafers. Version 7 got 98 right, my best simple rule 74. It called no person without need, the rule 9 times.
- **A bad AI:** 3,000 runs with the AI replaced by controllers that behave badly. The safety rules refused 24,155 moves. There was no collision; in 5 runs a wafer was
  put onto a broken piece that the sensors had missed.
- **Speed:** 2.5 s for one answer of the AI. The robot waits about 3 s per lot.

## Limits

There is no real robot. The notes are written by AI, none by a real operator, and no native speaker has read the Mandarin, Malay and Tamil ones. A request that fits no
order is slow: the robot waits 95 s per lot. A chip smaller than 4.3 % of the wafer can pass unseen. Full list: `docs/known-limits.md`.

## Help and credits

No person helped. The agent runs on Claude Opus 5.5 through the Anthropic API. Claude Code wrote the code, the pages and the documents after I had approved each plan; I have not
read all of the code line by line and rely on 556 automated tests and on using the result. Every tool, model and source is in `docs/ai-tools-used.md` and in Part A of the
process log.

## Who did what

I work alone. Mine: the problem, the requirements, the choice of the quest, the choice between proposed fixes, the budgets, dropping what would have needed other
people, and using the result until it was right. The tools: code, tests, wording and first drafts. The process log shows who proposed each step.

More: `docs/design-note.md` (one page), `docs/project-details.md` (method and all results), `docs/process-log.md`.
