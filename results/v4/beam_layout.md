# The light beams and the height sensor at the ports: three steps

Simulation. Written by `python -m wafer_agent.beam_layout`; no model is called. Planner, rules and seeds are the same in all three columns.

The counted runs of 2026-12-24 had the two light beams 440 mm from the robot axis and 100 mm to each side. `cad/beam_sight.json` showed that this
place cannot be built: the line goes through the slit valve and its gate, and the blade hides the back edge of the wafer. The beams were moved to
345 mm and 138 mm, outside the blade, where the CAD model lets them see both edges. From there they cannot see a break at the front or
at the back of the wafer. So every port got a height sensor in the lid, 365 mm from the axis on the centre line. It tells the wafer from the blade by
its height. The nearest other part under it is `pad1`, 0.775 mm below the wafer top.

| | First beam place (counted on 2026-12-24) | Beams outside the blade | Beams and height sensor (simulator now) |
|---|---|---|---|
| Beams from the robot axis / to each side (mm) | 440 / 100 | 345 / 138 | 345 / 138 |
| Height sensor on the centre line | no | no | yes |
| Can be built in the CAD model | no | yes | yes |
| Rim points the simulator used | 4 | 4 | 6 |
| Rim points the CAD model lets the sensors see | 2 | 4 | 6 |
| Largest straight break that passes unseen (% of the wafer) | 10.9 | 27.7 | 4.3 |
| C1 to C100 passed (of 100) | 98 | 97 | 100 |
| Of the 17 with a broken wafer | 15 | 14 | 17 |
| G1 to G100 passed (of 100) | 100 | 100 | 100 |
| Largest placement error, 30 wafers 0.5 mm off centre (um) | 15.2 | 12.5 | 12.5 |
| Largest placement error in a lot of 30 wafers while the theta encoder drifts 20 mdeg/min (um) | 1018 | 1425 | 1425 |

C1 to C100: the run with the first beam place gives the same result and the same wafers per hour in every scenario as the counted run of 2026-12-24 (`results/v4/faults7_plan_rule7_first`).
C1 to C100, from the first place to the beams outside the blade: no longer passed: C46 (18.5 % broken off), C71 (9.4 % broken off); newly passed: C39 (3.4 % broken off).
C1 to C100, with the height sensor added: newly passed: C9 (2.4 % broken off), C46 (18.5 % broken off), C71 (9.4 % broken off).

C1 to C100 were known when the beams were moved and the height sensor was added, so the two later columns are not a blind test. The limit in
per cent is a scan over every direction and depth of a straight break with the 1 mm tolerance of the check.

The stroke of a beam check was kept as it was tested (2.28 s, 40 mm between the wafer on the blade and a wafer in the chamber), so every
recorded run keeps its timing. At the turning point the beams now lie 54 mm inside the rim of the wafer (first place: 12 mm). A shorter
stroke would do. The placement tolerance is 100 um.

The move has a price. The beams see a drift of the theta encoder at their own radius, and the robot corrects that part. Nearer to the robot they see
less of it: 49 % of the drift is left at the chamber instead of 35 %. In a lot of 30 wafers with 20 mdeg/min of drift and no
re-homing, the largest placement error is 1.43 mm instead of 1.02 mm. Both are far over the tolerance, and the alarm for a
drift comes at the same wafer in the tool emulator (`tests/test_console.py`), but the wafers placed before it lie further off.

Not modelled: sensor heads, mounts, windows and cables; a height sensor that is wrong; the notch of the wafer (1 mm), which the aligner has to keep
away from the six rim points. The 3,000 runs with bad controllers were repeated with the sensors of the third column (`results/stress/hard.md`);
the run of 2026-12-24 is kept in `results/stress/hard_first.md`.
