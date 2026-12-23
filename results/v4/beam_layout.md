# Fault results with a beam layout that fits the CAD model

Simulation, and not a counted run. The counted runs of version 7 use the simulator's beams (440 mm from the robot axis, 100 mm to
each side). `cad/beam_sight.json` shows that this place cannot be built with the valve and the blade of the CAD model. Here the two
fault sets are run again with the candidate that can: 345 mm from the axis, 138 mm to each side, outside the blade.
Planner, rules and seeds are unchanged and nothing was tuned to the new place. Written by `python -m wafer_agent.beam_layout`.

With this layout the largest straight break that can pass unseen is 25.7 % of the wafer (simulated layout: 11 %). A beam check
takes 2.11 s and leaves 82 mm between the wafer on the blade and a wafer in the chamber.

| Set | Passed, simulated layout | Passed, layout that fits | Broken wafers | Of these passed, simulated | Of these passed, layout that fits |
|---|---|---|---|---|---|
| C1 to C100 | 98 of 100 | 97 of 100 | 17 | 15 | 14 |
| G1 to G100 | 100 of 100 | 100 of 100 | 0 | 0 | 0 |

C1 to C100: no longer passed: C46 (18.5 % broken off), C71 (9.4 % broken off); newly passed: C39 (3.4 % broken off).

Wafer centring uses the same beams. For 30 wafers that come in 0.5 mm off centre (the case of `studies/run_all.py`), the largest
placement error at the process modules is 15.2 um with the simulated layout and 12.5 um with the layout that fits. The tolerance is 100 um.

The 3,000 runs with bad controllers (results/stress/hard.md) were not repeated with this layout.
