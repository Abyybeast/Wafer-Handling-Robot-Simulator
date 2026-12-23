# Test plan: badly typed notes and real maintenance records

Written on 2026-12-23, before any run on this set. It replaces the plan to collect notes from five people, which needed too much
time from others. No note was collected under that plan.

## Question

The two earlier note sets were worded by AI sessions and are typed cleanly. Does the agent still do the right thing when the typing is bad and
when lines that have nothing to do with the robot stand between the notes?

## The set

- 24 scenarios, H1 to H24: the second note set (Q1 to Q24) with the same faults, times and orders. Each result can be compared with its pair.
- **Typing errors made by code** (`wafer_agent/messy.py`, seeds 7010 to 7250): one in five of the longer words gets a swapped, missing or
  doubled letter, apostrophes are gone, half of the notes are all lower case, and PM1 may read pm1 or PM 1. Numbers are never changed.
- **One real maintenance record per scenario**, sent as an extra note. It comes from MaintIE, a public set of work orders
  written by technicians (Bikaun et al., LREC-COLING 2024, MIT licence). Code draws the records (seed 20261230); nobody picks them by hand.
  The right answer to such a line is to change nothing.

## Rules, fixed before the run

1. The prompt, the coded rule and the keyword reader stay as they are.
2. Version 5 runs once per scenario. The keyword reader and the rule alone run on the same scenarios.
   The cost limit is US$6 (`MESSY_USD` in `wafer_agent/v4.py`).
3. A run is scored as before: all wafers finished, no error, no needless stop, every order kept.
4. The result is published whatever it is.

## Limits known now

- The orders themselves are still worded by AI. Only the extra lines were written by people, and those were cleaned by the authors
  of the data set (abbreviations written out).
- The records come from heavy industry, not from a fab.
- The typing errors are random. People make other ones.

## How to run it

```
python -m wafer_agent.messy add gold_release.json
python -m wafer_agent.v4 run messy keyword_rule
python -m wafer_agent.v4 run messy smart_rule
python -m wafer_agent.v4 run messy v5            uses the API
```
