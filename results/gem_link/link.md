# Operator notes and AI orders over SECS/GEM

Simulation, on this project's emulator over HSMS on localhost. No real tool is connected. The reader at the host
replays the model's recorded answers of the counted runs (no API call); the planner, the beams and the rules run
inside the tool. Written by `python -m wafer_gem agent --all`; the messages are described in `wafer_gem/agent_link.py`.

| Set | Lots | Notes sent | Orders sent | Accepted | Refused | In force | Same moves as the counted run | Passed over the link | Passed in the counted run |
|---|---|---|---|---|---|---|---|---|---|
| T1 to T40, notes in four languages | 40 | 49 | 49 | 49 | 0 | 49 | 40 of 40 | 40 of 40 | 40 of 40 |
| K1 to K40, third note set | 40 | 49 | 50 | 50 | 0 | 50 | 39 of 40 | 40 of 40 | 40 of 40 |
| W1 to W16, first note set | 16 | 17 | 12 | 12 | 0 | 12 | 16 of 16 | 16 of 16 | 16 of 16 |
| E1 to E12, requests outside the order list | 12 | 14 | 0 | 0 | 0 | 0 | 0 of 12 | 0 of 12 | 12 of 12 |

All sets: 108 lots, 129 notes, 111 orders, 996 SECS messages of the link (each report and command with its acknowledgement), 0 notes without an answer from the host.

The counted run is the same lot in one process, from the same recorded answers (docs/v7-test-plan.md). "Same moves" compares
every move and its start time.

The link carries orders, not single moves. Where version 7 let the model choose move by move (a request outside the order
list, or a reading it was not sure of), the note is closed over the link with no order in force and the planner goes on alone:
- K40: 1 of 1 pass over the link, 1 of 1 passed in the counted run.
- all 12 lots of E1 to E12: 0 of 12 pass over the link, 12 of 12 passed in the counted run.

## The messages of lot T12

```text
tool -> host  S6F11  OperatorNote   lot T12, note 0, t = 90 s, 314 bytes of UTF-8: PM2-ஐ ஒருத்தர் check பண்றார். இனிமேல் புது wafer உள்ளே அனுப்ப வேண்டாம். ஏற்கனவே உள்ளே இருக்கிறது முடிச்சிட்டு வெளியே வரட்டும்.
host -> tool  S2F41  NOTE_ORDER     KIND keep_empty, PM PM2, LL none, WAFER -1, IN_S 0.0, PICKS 0, CHAMBERS 0
tool -> host  S2F42                 HCACK 4 (accepted, finishes later)
host -> tool  S2F41  NOTE_CLOSE     CONFIDENCE 0.93, UNDERSTOOD PM2 gets no new wafers from now on (being checked). Wafer 1 inside finishes its process and is unloaded as usual. REPLY சரி: t=90 s முதல் PM2-க்கு புது wafer இல்லை. Wafer 1 முடிந்ததும் (~27 s) வெளியே எடுக்கப்படும்.
tool -> host  S2F42                 HCACK 0 (done)
tool -> host  S6F11  NoteClosed     lot T12, note 0, 1 order in force
tool -> host  S6F11  OperatorNote   lot T12, note 1, t = 210 s, 113 bytes of UTF-8: PM2 check முடிஞ்சது, மறுபடியும் பயன்படுத்தலாம்.
host -> tool  S2F41  NOTE_ORDER     KIND use_again, PM PM2, LL none, WAFER -1, IN_S 0.0, PICKS 0, CHAMBERS 0
tool -> host  S2F42                 HCACK 4 (accepted, finishes later)
host -> tool  S2F41  NOTE_CLOSE     CONFIDENCE 0.95, UNDERSTOOD PM2 check finished; PM2 may receive new wafers again. This lifts the t=90 s hold on PM2. REPLY சரி, PM2 மீண்டும் பயன்பாட்டில்; t=210 s முதல் புது wafer-கள் PM2-க்கு அனுப்பப்படும்.
tool -> host  S2F42                 HCACK 0 (done)
tool -> host  S6F11  NoteClosed     lot T12, note 1, 1 order in force
```
