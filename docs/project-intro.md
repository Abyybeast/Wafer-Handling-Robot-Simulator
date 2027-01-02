# Project intro: a robot that acts on what people write

YAI Singapore 2026/27 · University division · AI Robotics & Smart Devices · solo entry.
Try it without login, on a laptop or a phone: **https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/**

**A factory robot knows its sensors. It does not know what a colleague just wrote. In my project an AI reads the message, and the robot does what was asked, even when
there is no button for it.**

## The problem

In a chip-making machine, one robot carries every wafer (a thin slice of silicon) from chamber to chamber. The people around it ask for things its program has no function
for. One of them is routine: test a single wafer first. At one chip factory a new test wafer was due every shift to every two days for each product. Most older factory systems
have no function for it, says a company that sells one. So people arrange it by hand.

## One example

Someone types: *"Wafer 0 is our send-ahead today, so please run it on its own […] don't pull any other wafer from either load lock until wafer 0 is processed and back"*.
Send-ahead means test wafer. Without the AI, the robot also takes wafers 1 and 2. If the test fails, three wafers can be lost instead of one. With the AI, the other eleven
wait until it is back. Then all 12 are finished.

## How it works

1. **The AI reads.** Claude Opus 5.5 says in one sentence what it understood.
2. **The robot moves.** Plain code plans the moves. When a request fits no function, the AI decides move by move and can overrule the plan.
3. **Rules check.** Seven safety rules can refuse any move. No message can switch them off.

## Does it need AI?

| Who reads the messages | 12 requests with no button | 6 instructions from real documents | 40 lots with everyday messages |
|---|---|---|---|
| Nobody | 1 right | 0 right | 9 right |
| A keyword program, all messages in English | 2 right | 0 right | 28 right |
| **The AI** | **11 right, in all three runs** | **5 right, one run** | **40 right, in each of three runs** |

Machine faults do not: a simple rule beat three versions of my AI (23 of 24 against 15 to 21).

## Limits and help

The robot is a simulation. It waits until the test wafer is back; a real factory also measures it. With the AI this lot takes 428 s instead of 348 s, because the others wait
and the AI thinks between the moves. AI wrote all test messages except the six from documents (cleanroom procedures, patents). No real operator has checked them. I chose the problem, the scope and the fixes. Claude Code
wrote the code and the documents after I had approved each plan. I have not read all of the code. No person helped.
