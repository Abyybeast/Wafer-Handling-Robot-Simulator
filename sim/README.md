# Physics-sim lab (provisional)

One page, `sim/lab.html`, built from the files the project already has. It is the checked simulator of `web/`
(JS port, 1678 / 1678 golden cases against `wafer_sim`) with two additions.

| Tab | What it shows | Source of the data |
|---|---|---|
| Interactive, Motion & slip, Throughput, Faults | unchanged from `docs/index.html` | `wafer_sim/data/params.json` |
| 3D study | the FreeCAD assembly, CalculiX results, and an editable beam cross-check of the FE verification case | `cad/mesh/parts.json`, `cad/fe/results.json`, alumina card in `cad/design.py` |
| Electronics | the routed board drawn layer by layer, with a DC IR-drop study of one net: drop, resistance, loss, current density, IPC-2221 temperature rise | `pcb/wrh-e01/wrh-e01.kicad_pcb` (1568 track segments, 403 vias, 872 pads) |
| Report | the report of the simulator plus the current electronics result | |

Build and check:

```bash
python sim/build.py
node sim/check.mjs
```

`check.mjs` compares the solver with closed forms (straight track, parallel branches through T-junctions, two layers
through a via: all within 1e-9) and solves 119 nets of the board with a power-balance error under 1e-9.

Default case: 0.748 A (peak phase current of the theta-1 motor on the 480 mm extend, `report/results.json`) on net
M1_U gives 5.4 mV drop, 7.25 mohm and a 2.3 K track rise against a 10 K limit.

Not in this build: copper zones and planes (GND, +24V), via barrel resistance (no plating thickness in the project),
board thermal, power integrity, signal integrity, and a field solve on the CAD meshes in the 3D study. `lab.html` is
a build output and is not committed.
