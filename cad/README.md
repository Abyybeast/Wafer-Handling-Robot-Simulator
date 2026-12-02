# CAD, finite elements and drawings

Everything here is generated from [`design.py`](design.py), the design table of the cell: one row per dimension
with its source (standard, datasheet, vendor, patent, design choice with the reason, or derived with the formula),
and [`geometry.py`](geometry.py), which turns the table into solids: every hole, seat, thread, seal groove,
fastener, bearing and the belt drive, with the remaining constants named and explained where they are defined.

## Tools

FreeCAD 1.0, gmsh 4.15 and CalculiX 2.24 from conda-forge (Ubuntu 24.04 has no FreeCAD package):

```bash
micromamba create -y -p /opt/freecad -c conda-forge freecad=1.0 calculix gmsh python=3.11
```

The scripts call `/opt/freecad/bin/freecadcmd`, `/opt/freecad/bin/gmsh` and `/opt/freecad/bin/ccx`
(override with the `GMSH` and `CCX` environment variables).

## The model

- **Robot** (70 parts): coaxial drive with two shafts, hub, upper arm and forearm as machined Al 6061-T6 trays with
  bolted covers, ISO 15 deep groove ball bearings 61806 (shoulder and elbow) and 61804 (wrist), a belt-slaved wrist
  (steel bands 0.2 mm over pulleys 1:1 in the upper arm and 1:2 in the forearm, so the blade stays radial), wrist
  shaft with blade flange, CoorsTek AD-995 alumina blade with three contact pads, clamp bar, ISO 4762 / ISO 10642
  screws and ISO 8734 dowels.
- **Cell** (151 parts): pentagonal transfer chamber with lid, ISO-KF / ISO-K ports, five SMC XGTP slit valves
  (body, gate, bonnet, actuator), two load locks with 25-slot cassettes on an elevator, three process modules with
  chuck, edge ring and lift pins.
- **Assembly**: one App::Part per group, placed by a spreadsheet (`th_1`, `th_2`, `z_lift`, `L_1`, `L_2`, `d_w`), so
  the arm can be posed in FreeCAD by editing two cells.

The wrist sits 190 mm behind the wafer centre (`d_w`). With the 150 mm of the first model the forearm end and the
wrist flange ran under the wafers below the target slot in a 10 mm pitch cassette; at 190 mm the forearm end stays
8.2 mm outside them. The elbow runs from 70.5 deg at the stations (well off the stretched singularity) to 178.1 deg
retracted, where the wrist stays 10 mm off the shoulder axis and radial motion is still well conditioned
(dr/dθ2 = -L sin(θ2/2), never below 0.57 L); the links stack at different heights, so the arm can fold that far.

## Pipeline

| Step | Command | Output |
|---|---|---|
| 3D model | `freecadcmd cad/build_model.py` | `WaferRobotCell.FCStd` (+ `_Pose` copy), `step/assembly.step`, `step/<group>.step`, `step/parts/*.step`, `step/fe/*.step`, `bom.json`, `features.json`, `mass_properties.json`, `checks.json` |
| Web meshes | run by `build_model.py` ([`export_web_mesh.py`](export_web_mesh.py)) | `mesh/parts.json` (one sub-mesh per material, 1.8 MB) |
| Projections | `freecadcmd cad/make_projections.py` | `proj/views.json`: every view of the five sheets as HLR visible and hidden edges, section faces and hatch regions (plan section at z = 121, sections, details) |
| FE | `python cad/fe/fe.py` then `python cad/fe/plot_fe.py` | `fe/results.json`, `fe/*.json` fields, report figures 11 and 12 |
| Sheet bases | `python cad/drawings/sheets.py` | `drawings/src/WRH-00x_base.dxf` (views, sections, hatching, dimensions, parts list, balloons, title block), `src/WRH-00x_mcp.json` (GD&T and texture placements), `req/WRH-00x.json` (requirements to measure) |
| GD&T and surface texture | AutoCAD MCP `cad_batch` with the steps printed by `python cad/drawings/mcp_steps.py WRH-00x` | `drawings/src/WRH-00x_mcp.dxf` (`datum_feature`, `gd_frame`, `surface_texture`) |
| Finish | `python cad/drawings/finish.py WRH-001 ... WRH-005` | `drawings/src/WRH-00x_final.dxf` (symbol font for the GD&T glyphs) |
| Delivery | AutoCAD MCP `drawing_deliver` with `mcp_steps.deliver_steps(id)` | `drawings/WRH-00x/` (DXF, PDF, PNG, `acceptance.json`, `manifest.json`, `validation.json`) |
| Sheet plots | `python cad/drawings/plot_sheets.py` | `drawings/WRH-00x/WRH-00x_sheet.pdf/.png` (A2 / A1 sheet at true scale) |

## Drawings

| Sheet | Content | Size, scale |
|---|---|---|
| WRH-001 | Cluster tool general arrangement: plan section at the slit, section A-A through PM2, parts list | A2, 1:10 |
| WRH-002 | End-effector blade: front view, plan, section B-B through a pad pocket, section C-C through a tine | A2, 1:1 / 5:1 |
| WRH-003 | Upper arm housing: view from below, section A-A, plan, section B-B, detail D | A2, 1:1 / 2:1 |
| WRH-004 | Forearm housing: section A-A, plan, section B-B, detail D | A2, 1:1 / 2:1 |
| WRH-005 | Transfer robot arm assembly: section A-A along the extended arm, plan, details C, D, E, parts list with balloons | A1, 1:2 / 2:1 |

Standards applied: ISO 5457 (sheet, frame, centring marks, grid), ISO 7200 (title block), ISO 5456-2 (first angle,
symbol in the title block), ISO 128-20/24 (line types and widths 0.5 / 0.25), ISO 128-44/50 (sections, cutting
planes, hatching), ISO 129-1 (dimensions, decimal point, theoretically exact dimensions framed), ISO 1101 and
ISO 5459 (feature control frames, datums), ISO 21920-1 (surface texture, general requirement next to the title
block), ISO 6410-1 (threads), ISO 8826-1 (bearings, simplified), ISO 7573 and ISO 6433 (parts list, balloons),
ISO 3098 (lettering), ISO 2768-m and ISO 8015 (general tolerances, independency principle).

## Checks

- `checks.json`
  - `validity`: every solid valid and closed.
  - `assembly_fit`: boolean intersection of every pair of touching parts in the assembly (848 pairs); thread
    engagement of screws in tapped holes is excluded and counted (96); no interference.
  - `poses`: 212 working poses (rotation at the retracted radius every 10 deg at Z low and high; extension into
    every station every 40 mm with and without a wafer), the moving parts against chambers, valves, chucks, pins and
    the wafers in the cassettes; no interference.
  - `summary`: the clearances that remain, per station (blade to the wafer below 2.7 mm, carried wafer to the wafer
    above 2.2 mm, forearm to the slit 3.0 mm, swing to the TC wall 30.9 mm).
- `fe/results.json`: verification of the solver chain on an alumina cantilever against Euler-Bernoulli (deflection
  and first mode) at three mesh sizes, then the blade clamped under its clamp bar (three load cases, three meshes)
  and the extended arm (two meshes). The blade peak stress sits at the clamp edge, a fixed-boundary singularity, so it
  grows with refinement; displacements and frequencies converge.
- `drawings/WRH-00x/acceptance.json`: every requirement (station spacing, slit opening, swing envelope, blade
  outline and pads, joint distances, bearing seats, link heights) measured on the delivered DXF, not on the
  dimension text. `manifest.json` carries the drafting critique; `rules/rules_WRH-00x.json` the drawing-number rule
  used by the design review.

## FE simplifications

- The arm links meet only through their bearings; the FE meshes each bearing as a solid steel ring (d to D, width
  B) with an effective density that gives the CAD bearing mass, so the joints are rigid. Bearing, band and drive
  compliance are not modelled: the arm frequencies are upper bounds. Pulleys, bands, the elbow post, screws and the
  clamp are lumped masses at the elbow and the wrist.
- The arm mesh uses straight-sided C3D10 elements (mid-side nodes on the chords): curved quadratic tets on the small
  features of the detailed housings folded over (non-positive Jacobian).
- The blade is meshed without its edge chamfers and pad pockets; the wafer is three point masses at the pads.

## Not in the model

Motor windings, encoders and magnetic couplings inside the drive (the motor package is a simplified shell), the
vacuum seals of the drive (ferrofluid or bellows), cabling, the EFEM and the frame under the transfer chamber.
