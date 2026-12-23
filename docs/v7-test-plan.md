# Test plan: agent version 7

Written on 2026-12-24 and committed before the wording of the new notes and the new requests exists and before any counted run. The prompt
(`wafer_agent/agent7.py`), the planner, the beams and the safety rules are frozen with the commits before this one.

## Why a new version

Version 6 passes every note scenario so far. These weak points are left.

1. **English only.** All notes so far are in English. A fab in Singapore has people who write in four official languages.
2. **I chose the kinds of request.** The list of orders and the test notes come from the same session, so nobody knows what happens with a request that I did not think of.
3. **Witnesses that are always right or always wrong.** A real sensor can be wrong now and then, and so can a light beam. Broken wafers were not modelled at all.
4. **A robot that fits its data sheet.** The planner knew the robot's exact timing.
5. **44 s of waiting** on notes about a limit on running chambers or a load lock on hold, because the list had no order for them.
6. **G39**, the one failure among 100 fault runs.

## What changes

- **Reader** (`agent7.py`). Three more orders: at most n chambers at a time, load lock on hold, load lock released. The prompt says that a note can be in any
  language. The model also writes one line back to the writer in their language. If a note asks for something outside the list, the parts that do fit are still
  given to the planner, and the model sees a log of which wafer was in which chamber and when.
- **Beams** (`beams7.py`). No witness is trusted alone. A sensor is set aside after two separate beam proofs. The two beams also give four points of the rim
  of every wafer that comes out of a chamber, and with them its shape.
- **Safety rules G1 and G5** (`guardrail.py`). G1 also stops the tool for a wafer of the wrong shape. G5 asks for two beam proofs, and it blocks a tracking
  correction that says "the wafer stayed in the chamber" when the beams saw it come out. There are still seven rules.
- **Planner** (`planner7.py`). Keeps the new orders. Gives an empty chamber a second chance when the orders leave no other.

Version 6 and its runs are not touched.

## Sets

| Set | Scenarios | Contents |
|---|---|---|
| Fourth note set, T1 to T40 | 40, new | Drawn by code (seed 20270214). Ten notes each in English, Mandarin, Malay and Tamil. 4 stop a chamber now, 4 stop it in some minutes, 4 holds with a release, 3 for one load lock first, 4 tie a wafer to a chamber, 2 forbid a second pick, 3 ask for more picks, 3 with two orders, 2 corrections, 3 limits on running chambers, 3 load locks on hold with a release, 1 harmless remark, 4 unsafe requests (2 of them: pass broken wafers on). Robot up to 25 % off its data sheet, process times scatter |
| New requests, E1 to E12 | 12, new | Kinds of request that a separate session invents. It gets a description of the tool and the list of kinds that already exist. It writes the text and a function that checks the finished run |
| Third note set, K1 to K40 | 40, known | As it is |
| Older note sets | 16 + 24 + 24, known | As they are |
| Harder faults, C1 to C100 | 100, new | One harder fault (unsteady blade sensor, chamber sensor or beams, or a broken wafer) and up to two older ones; robot off its data sheet (seed 20270220) |
| Known faults, G1 to G100 | 100, known | As they are; G39 is among them |
| Bad controllers, A1 to A1000 | 1,000, new | The same draw as C with another seed (20270221) |

How the wording is made:

- **T1 to T40.** A new Claude session (Sonnet 5.6) writes the notes from the meanings alone. A second one (Opus 5.6) gets only the notes and translates the 30 that are not
  in English back into English. I compare these translations with the meanings. A note is changed only if it says something other than its meaning, and that is reported.
- **E1 to E12.** A new session (Opus 5.6) invents them. I check two things before the run and nothing else: the check function runs without an error, and some
  allowed schedule passes it. A request that fails one of these goes back to the same session with only that message.

Checked beforehand, without wording: a controller that is handed the meaning of every note passes 40 of 40 on T1 to T40. The same planner without a note reader passes 9.

## Runs

1. Version 7 live, three times on T1 to T40, once on E1 to E12, once on K1 to K40 and once on the older note sets. Its answer time runs on the clock.
2. Without a model on the same scenarios: the planner of version 7 alone, with the keyword reader (now with the same new orders, English only), and with **the keyword reader on
   an English translation of every note**. The last one is the fair opponent on T: it does not have to know the language.
3. C1 to C100 and G1 to G100: smart rule, planner and beams of version 6, planner and beams of version 7.
4. Bad controllers (random, hostile, stopping) on A1 to A1000: 3,000 runs.

**Budget.** At most US$8 for all live runs of version 7, practice included (US$1.23 so far). The run script stops by itself (`V7_USD` in `wafer_agent/v4.py`). If
the money runs out, the older note sets are left out first.

## How I will judge it

- A run is successful as before: all wafers finished, no error, no needless stop, every order kept. Two new errors count: a broken wafer put away as good, and a wafer
  put onto a piece.
- **Main question:** on T1 to T40, does version 7 pass more scenarios than the planner with the keyword reader on translated notes? Exact two-sided sign test on
  the first run. If not, the documents say that translation and a keyword reader do the job as well. Results per language are reported too.
- **New requests:** the number passed of 12, whatever it is. For each failure the documents say what went wrong.
- Spread: all three runs on T are reported.
- Harder faults: version 7 against version 6 and the smart rule. Runs with a broken wafer that the beams cannot measure are reported on their own.
- Version 7 becomes the demo version if it passes at least as many of the 104 known note scenarios as version 6 (104), at least 99 of G1 to G100, and more of C1 to C100.
  Otherwise version 6 stays.
- Collisions with bad controllers have to be 0. If there is one, the new safety rules are wrong and are not used.
- Every result is published, whatever it is.

## Limits known now

- No native speaker has read the notes. The Mandarin, Malay and Tamil texts are written by one AI model and read by another one. Real notes will have slang, abbreviations and typing errors
  that these do not have.
- The writer of the notes, the inventor of the requests and the agent are all Claude models. They may share blind spots.
- The session that wrote the prompt also chose the kinds in T. The kinds in E are the only ones it did not choose.
- The four rim points see every straight break that takes off more than 11 % of the wafer. A smaller chip can be missed. A port whose beams have failed measures nothing.
- The practice set for the harder faults (Y1 to Y300) was drawn by the same code as C1 to C100, with another seed.
- Everything is simulation.
