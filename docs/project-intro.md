# Project intro: a factory robot that reads its colleagues' messages

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices · solo entry

**A factory robot can read its sensors. It cannot read a message from a colleague. I built one that can.**

## The problem

In a chip-making machine, one robot carries every wafer (a thin slice of silicon) from chamber to chamber. The people around it know things no sensor shows: a
chamber needs cleaning, somebody made a mistake. Today they have to stop the machine or change its program.

## One example

Someone types: *"nothing new into PM2 from now"*. 20 seconds later: *"my bad, wrong chamber in that last note. […] it's PM1"* (PM is a chamber). A program that looks for
keywords still puts the next wafer into chamber 1. My robot opens chamber 2 again, keeps chamber 1 empty and finishes all 12 wafers.

## How it works

1. **The AI reads.** Claude Opus 5.5 turns each note into orders and answers in the writer's language.
2. **Plain code drives.** It plans every move and handles machine faults.
3. **Rules check.** Seven rules stop unsafe moves and call a person when something is unclear. No note can switch them off.

## Does it need AI?

40 simulated test lots, with notes in English, Mandarin, Malay and Tamil:

| Who reads the notes | Lots with every order kept |
|---|---|
| Nobody | 9 of 40 |
| A keyword program, with the notes translated into English | 28 of 40 |
| **The AI** | **40 of 40, in each of three runs** |

Only the reading needs it. On machine faults a simple rule beat my first AI agents (23 of 24 against 15 to 17), so I gave that job back to code.

## Try it

**https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/** works without login, on a laptop or a phone. The start page shows the idea in half a minute. In the demo
tools you can break a sensor yourself.

## Limits and help

The robot is a simulation. AI wrote the test notes; no real operator or native speaker has checked them. I chose the problem, the scope and the fixes, and used
the result until it was right. Claude Code wrote the code and the documents after I had approved each plan. I have not read all of the code line by line. No person helped.
