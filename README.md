# Wafer Handling Robot Simulator

Simulator of a vacuum wafer-transfer robot in a 300 mm cluster tool: arm kinematics, jerk-limited S-curve
moves, wafer slip on a passive end effector, throughput (WPH) of single-arm and dual-arm robots, auto wafer
centering, and four fault scenarios with troubleshooting. Interactive page in a MATLAB figure style, a Python
reference package with tests, a technical report and a demo video.

![Demo: worn pads on a dual-arm robot, the wafer slides off the pads on the 180 deg swap and the robot stops](docs/demo.gif)

| | |
|---|---|
| Interactive simulator | [`docs/index.html`](docs/index.html), one file, opens offline in any browser |
| Technical report (8 pages) | [`report/report.pdf`](report/report.pdf), LaTeX source [`report/report.tex`](report/report.tex) |
| Demo video (2 min) | [`docs/demo.mp4`](docs/demo.mp4) |
| Figures and numbers | [`report/figures/`](report/figures), [`report/results.json`](report/results.json) |
| FreeCAD 3D model | [`cad/WaferRobotCell.FCStd`](cad/WaferRobotCell.FCStd), STEP per part in [`cad/step/`](cad/step) |
| 2D CAD drawings, ISO (DXF, PDF) | [WRH-001 layout](cad/drawings/WRH-001/WRH-001_sheet.pdf), [WRH-002 blade](cad/drawings/WRH-002/WRH-002_sheet.pdf), [WRH-003 upper arm](cad/drawings/WRH-003/WRH-003_sheet.pdf), [WRH-004 forearm](cad/drawings/WRH-004/WRH-004_sheet.pdf), [WRH-005 arm assembly](cad/drawings/WRH-005/WRH-005_sheet.pdf) |

## Results at the default recipe

3 process modules × 60 s in parallel, 2 load locks of 25 wafers, μ_s = 0.30, a_max = 2.0 m/s², 180 deg/s.

| Finding | Value | Limit | Verdict |
|---|---|---|---|
| Station position error from 20-bit joint encoders (CAD geometry) | 0.0031 mm | 0.1 mm | OK |
| Peak wafer acceleration, loaded extend | 2.00 m/s² | μ_s g = 2.94 m/s² | OK |
| Peak wafer acceleration, loaded rotation (tangential + centripetal) | 2.44 m/s² (83 % of μ_s g) | μ_s g / 1.25 = 2.35 m/s² | at risk |
| Throughput, single-arm | 139.7 WPH | bound 145.1 WPH | PM-bound |
| Throughput, dual-arm swap | 156.5 WPH (+12.1 %) | bound 157.5 WPH | PM-bound |
| Dual-arm swap with the slip-aware planner | 156.9 WPH (+12.3 % vs single-arm) | every loaded move ≤ 80 % of μ_s g | OK |
| Placement error with AWC, 0.5 mm incoming offsets | 0.015 mm | 0.1 mm | OK |
| Fault cases reproduced, diagnosed and fixed | 4 of 4 | 4 of 4 | OK |

What the model shows:

- **Slip is a rotation problem.** On a loaded rotation the centripetal term r ω² adds to the tangential
  acceleration. At 180 deg/s it alone is 1.97 m/s². With a pad worn to μ = 0.20 the wafer slips 1.7 mm per
  144 deg rotation at a_max = 1.0 m/s² and leaves the pads from a_max = 2.0 m/s². Limit ω_max, or let the
  slip-aware planner time-scale the move.
- **The tool is PM-bound at 60 s recipes.** The dual-arm swap cuts the time a PM waits for its next wafer
  from 14.4 s to 8.6 s, which is where the +12 % comes from. Faster arm motion adds at most 2 %, and only
  by running rotations up to 1.5 μ_s g.
- **AWC readings are a diagnostic signal.** A teaching error never shows in them (the robot centres the wafer
  on its own wrong target), slip shows as jumps after a friction change, and theta encoder drift as a linear
  tangential trend at every PM.

## CAD, structure and drawings

The cell and robot were designed in **FreeCAD 1.0** from a design table in which every dimension has a source
([`cad/design.py`](cad/design.py)), turned into solids by [`cad/geometry.py`](cad/geometry.py): 221 parts, 70 of
them in the robot. SEMI M1 wafer with its notch, SMC XGTP 300 mm slit opening 50 × 336 mm, SEMI 10 mm slot pitch,
ISO 15 bearings 61806 / 61804 at the joints, a belt-slaved wrist (0.2 mm steel bands, pulleys 1:1 and 1:2),
ISO 4762 / 10642 screws, ISO 8734 dowels, ISO-KF / ISO-K ports, CoorsTek AD-995 alumina blade, Al 6061-T6 links
and chambers. The model is the input of the re-simulation:

| From the CAD | Value | Used for |
|---|---|---|
| Link lengths L1 = L2, wrist offset d_w | 300 mm, 190 mm | kinematics; elbow 178.1 deg folded, 70.5 deg stretched |
| Why d_w = 190 mm (was 150) | at 150 mm the forearm end and the wrist flange ran under the wafers below the target slot of a 10 mm pitch cassette; at 190 mm the forearm end stays 8.2 mm outside them | geometry of the simulator |
| Assembly fit (FreeCAD booleans) | 0 interferences among 848 touching part pairs (96 thread engagements excluded) | model check |
| Interference, 212 working poses, with the wafers in the cassettes and on the pins | 0 collisions; 30.9 mm to the TC wall, 3.0 mm forearm to slit, 2.7 mm blade to the wafer below, 2.2 mm carried wafer to the wafer above | layout check |
| Masses and inertias (upper arm, forearm, wrist + blade + wafer) | 1.164, 0.570, 0.705 kg | joint torques: peak 0.46 / 0.57 N m extend, 0.84 N m rotation |
| Blade FE (gmsh + CalculiX C3D10), clamped under its 48 × 56 mm clamp bar | sag 170 um at 1 g with the wafer, peak stress 10.1 MPa (3 % of 379 MPa), first mode 45.4 Hz | slot-pitch and strength checks |
| Arm FE, bearings meshed as rigid steel rings | first vertical mode 25.0 Hz, first in-plane 80.1 Hz (120 Hz in the first model, whose links were fused) | arm-compliance frequency f_n = 80 Hz in the simulator |
| FE verification | cantilever vs Euler-Bernoulli: -0.8 % deflection, +0.5 % frequency | |

The 2D drawings are projections of the 3D model (hidden-line removal in FreeCAD), drawn to ISO 128 (lines,
sections, hatching), ISO 129-1 (dimensions), ISO 5457 / ISO 7200 (A2 / A1 sheet, title block), ISO 5456-2 (first
angle), ISO 1101 / ISO 5459 (GD&T, datums), ISO 21920-1 (surface texture), ISO 6410-1 (threads), ISO 8826-1
(bearings), ISO 7573 / ISO 6433 (parts list, balloons) and ISO 2768-m / ISO 8015. Datums, feature control frames
and texture symbols were placed and every sheet delivered with **AutoCAD MCP**; each requirement was measured on
the delivered DXF:

| Sheet | Content | Scale | Requirements measured | Critique errors / warnings |
|---|---|---|---|---|
| WRH-001 | Cluster tool general arrangement: plan section at the slit, section A-A through PM2, parts list | 1:10 | 5 / 5 pass | 0 / 22 |
| WRH-002 | End-effector blade: front view, plan, sections B-B and C-C | 1:1, 5:1 | 9 / 9 pass | 0 / 4 |
| WRH-003 | Upper arm housing: view from below, section A-A, plan, section B-B, detail D | 1:1, 2:1 | 5 / 5 pass | 0 / 6 |
| WRH-004 | Forearm housing: section A-A, plan, section B-B, detail D | 1:1, 2:1 | 5 / 5 pass | 0 / 9 |
| WRH-005 | Transfer robot arm assembly: section A-A, plan, details C, D, E, parts list with balloons | 1:2, 2:1 | 4 / 4 pass | 0 / 157 |

The critique warnings are line ends closer than 0.5 mm flagged as possible untrimmed corners; a script on the
delivered DXF found each of them to be model geometry (steps, fillets, T-junctions, the 0.2 mm bands on their
pulleys, 0.25 mm running clearances), under 0.3 mm on paper, plus the dimensions of the enlarged details, which the
dimension style scales back to true size. They pull the MCP drafting score down (0-65 of 100); none of them marks missing or wrong
geometry. Not yet checked: company-specific rules (edge distances, drawing-number
format beyond `WRH-nnn`), which need the user's design rules.

Rebuild the CAD and its studies (FreeCAD, gmsh and CalculiX from conda-forge; see `cad/README.md`):

```bash
freecadcmd cad/build_model.py
```

```bash
freecadcmd cad/make_projections.py
```

```bash
python cad/fe/fe.py
```

```bash
python cad/drawings/sheets.py
```

The GD&T / texture stamping and the delivery of the sheets run through AutoCAD MCP (`cad/drawings/mcp_steps.py`
prints the batches); the full pipeline is in [`cad/README.md`](cad/README.md).

## Run it

Open the simulator: double-click `docs/index.html` (no server, no install). Tabs:

- **Interactive**: live run of the tool in top view or a 3D view of the FreeCAD model (WebGL, drag to rotate), plots of wafer acceleration
  against μ g, joint angles, placement error and a Gantt chart. Every parameter is a row with a typed value,
  slider, recommended range (amber outside), physical limit (clamped, red) and its source. Test sequences,
  fault injection with start times, maintenance actions (re-teach, replace pad, re-home), CSV and setup export.
  Keys: `Space` stop, `P` run/pause, `R` reset.
- **Motion & slip**: S-curve vs trapezoid, move time vs peak wafer acceleration, slip vs a_max for four μ,
  residual vibration vs jerk with arm compliance.
- **Throughput**: WPH vs a_max (single/dual, slip-aware planner), WPH vs process time with the
  Perkinson-style bound, time shares, Gantt chart, bottleneck table.
- **Faults**: four case studies with symptom, root cause, fix and verification, computed in the page.
- **CAD & FE**: the FreeCAD assembly, design table with sources, interference checks, FE results, joint torques
  and the five ISO drawings with their measured acceptance.
- **Report**: the technical report generated from the current parameters, with live verification checks;
  export as Markdown.

Python reference models, tests, figures and report:

```bash
pip install -r requirements.txt
```

```bash
python -m pytest
```

```bash
python studies/run_all.py
```

```bash
python studies/make_report.py
```

Rebuild the page after editing `web/` or the parameter table (runs the JS-vs-Python check first):

```bash
python web/build.py
```

Record the demo video and GIF (Playwright with Chromium, and ffmpeg):

```bash
node tools/record_demo.js
```

To publish the page with GitHub Pages, set Pages to deploy from the `docs/` folder of the main branch.

## Models

| Module | Model | Main output |
|---|---|---|
| Kinematics | 2-link arm from the CAD, L1 = L2 = 300 mm, belt-slaved wrist 190 mm behind the wafer keeps the blade radial; FK, IK, Jacobian, encoder quantisation | workspace, poses at 5 stations, station error |
| Dynamics | joint torques by inverse dynamics with the CAD masses and inertias | peak and RMS torque per move |
| Trajectory | rest-to-rest double-S (7 segments, Biagiotti and Melchiorri 2008, sec. 3.4) on extension r and rotation φ; trapezoid for comparison; time scaling | move times, peak wafer acceleration |
| Wafer slip | Coulomb stick-slip of the wafer centre on three pads, full blade-frame kinematics A = b'' + 2φ' J b' + φ'' J c − φ'² c; wafer lost when it leaves the pad triangle; optional one-mode arm compliance | slip per move, wafer loss, residual vibration |
| Throughput | discrete-event model of robot visits (rotate, slit valve, extend, Z, retract), backward dispatching (single-arm), PM swap (dual-arm), load-lock vent/exchange/pump, parallel or serial flow | WPH, utilisation, waits, bottleneck |
| AWC and faults | two through-beam sensors per PM port, edge latching with sensor latency and jitter, chord solution, on-the-fly correction; mis-teach, incoming offset, pad wear, theta encoder drift | placement error per wafer, AWC readings |

The web page runs a line-by-line JavaScript port of the Python package; `web/check.mjs` compares both on
golden cases (1678 checks pass) and `python -m pytest` runs it together with 77 analytic and consistency
tests (closed-form slip lag, S-curve limits and durations, FK/IK round trip, AWC chord geometry, routing and
one-wafer-per-PM invariants, throughput bounds, fault signatures).

## Data sources

Every parameter row in [`wafer_sim/data/params.json`](wafer_sim/data/params.json) carries its source class
and reference: wafer size from SEMI M1, pad friction from US 9,698,035 B2, slip-limited accelerations from
US 9,472,432, load-lock times from US 7,059,817 B2, sensor response from the Keyence FS-N data sheet, robot
reach and move times compared with the Rorze RR493L180 and ULVAC COVOT-6 vacuum robots. Design choices of
this model are marked `design`. Five values are estimates and are flagged in the page and the report
(kinetic/static friction ratio, encoder resolution, arm-blade frequency and damping, sensor jitter). The
literature values were read from search-engine extracts; check them against the original documents before
quoting them.

Measure first on real hardware: the pad friction coefficient on wafers in vacuum (every slip margin scales
with it), the arm-blade natural frequency and damping (tap test), and the AWC sensor latency and jitter.

Left out: wafer spin relative to the blade (reported only as a pad utilisation), Z acceleration on the normal
force, motor and drive dynamics and joint compliance (the arm FE treats the joints as rigid), frog-leg
kinematics, MuJoCo dynamics, EFEM and a second robot, optimal scheduling.

## Repository layout

```
wafer_sim/          Python reference package (params, kinematics, trajectory, motion, slip, cluster, dynamics, rng)
cad/                FreeCAD model (design.py, geometry.py, build_model.py), STEP, meshes, BOM, mass properties, checks, projections
cad/fe/             gmsh + CalculiX studies (fe.py, plot_fe.py, results.json)
cad/drawings/       2D drawings WRH-001..005: sheet scripts, DXF, PDF, PNG, acceptance reports
wafer_sim/data/     params.json, the single parameter table with sources and references
tests/              pytest suite and the golden cases shared with the web page
studies/            run_all.py (figures, results.json), make_report.py (report.tex, report.pdf)
web/                page sources: physics.js, plot.js, view.js, app.js, studies.js, app.css, build.py, check.mjs
docs/               built simulator page (index.html), demo.mp4, demo.gif
report/             technical report, figures, results.json
tools/              record_demo.js (video and GIF)
```
