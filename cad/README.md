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

- **Robot** (200 parts): drive unit under the floor ([`drive.py`](drive.py), next item), hub, upper arm and forearm as machined Al 6061-T6 trays with
  bolted covers, ISO 15 deep groove ball bearings 61806 (shoulder and elbow) and 61804 (wrist), a belt-slaved wrist
  (steel bands 0.2 mm over pulleys 1:1 in the upper arm and 1:2 in the forearm, so the blade stays radial), wrist
  shaft with blade flange, CoorsTek AD-995 alumina blade with three contact pads, clamp bar, ISO 4762 / ISO 10642
  screws and ISO 8734 dowels.
- **Drive unit** ([`drive.py`](drive.py), drawing WRH-006): housing bolted under the floor, DN63CF edge-welded bellows
  for the Z stroke, Z carriage (upper body, theta-1 bearing plate, lower body, bearing cap) on two MGN12H guides,
  ball screw R12-05 with its 6000 pair in the bottom plate, NEMA 23 brake stepper, theta-1 hollow shaft and theta-2
  shaft (17-4PH, magnetic) in 6012 / 61812 and 6006 / 2 × 61806, two magnetic-fluid seals (430 pole pieces with 0.2 mm
  teeth at 0.1 mm gap, NdFeB rings), frameless KBM-35 / KBM-25 stators and rotors on hubs, AksIM-2 readheads and
  rings, slot sensor, electronics box with the controller board WRH-E01 on spacers. Catalogue masses override the
  simplified purchased solids (`drive.MASS`).
- **Cell** (262 parts): pentagonal transfer chamber with lid, ISO-KF / ISO-K ports, five SMC XGTP slit valves
  (body, gate, bonnet, actuator), two load locks with 25-slot cassettes on an elevator, three process modules with
  chuck, edge ring and lift pins, top and bottom flange bands on the process-module walls.
- **Support and pumping** (in the cell count): the transfer chamber stands on a welded frame of EN 10219-2 SHS
  80 × 80 × 4 (S235JRH, two pentagonal rings and five legs), each module on its own four-leg stand, all on M16
  levelling feet with 60 mm pads; the floor is 900 mm below the transfer-chamber floor, which leaves 264 mm under the
  drive unit. A turbopump hangs on an ISO 1609 DN100 ISO-K port under the transfer chamber and under each process
  module. The pumps are envelopes (Ø140 × 150 body, 120 × 120 × 50 drive, KF16 outlet): their sizes are estimates, the
  6.2 kg mass is the vendor figure for a 300 l/s class pump (`design.py`, pumping). Under each process module a
  throttling pendulum valve with isolation (VAT series 653, DN 100, ISO-F, 12 kg) sits between the port and the pump,
  seat on the chamber side: face to face 70, body 95 / 198.6 from the bore axis and 163 to the actuator side, actuator
  and controller 158.2 deep (VAT dimensional drawing 1280175 rev A), 8 × M8 on PCD 145 in both faces (ISO 1609 ISO-F).
  The ISO-K collar flanges of the chamber and the pump clamp onto it with claws. To make room the module's pump weld
  neck grew from 80 to 120 mm (valve 32 mm under the chuck stem end) and the stand's -y legs moved from y = -150 to
  -60 (valve 15.9 mm off the stand, actuator 11.8 mm off the pump; `checks.json`, `pm_pumping_line_clearance`). Five
  viewports (Ø120 × 10 BF33 glass, clamp ring, 6 × M5 on PCD 146) sit in the load-lock lids and the process-module
  walls.
- **Fore-vacuum and roughing** (in the cell count, group `pumps`; `design.py`, roughing): an Edwards nXR30i dry pump
  (30 m³/h, 27 kg) on the floor in the gap at 342 deg backs the four turbopumps. Four HiPace 300 class pumps need
  about 4 × 3.8 = 15.2 m³/h (the vendor's own pairing with an MVP 070); the process gas load is not checked. Its DN25
  header (304L tube 25.4 × 1.65) runs at z = -525 tangentially under the three process modules along x_s = r_st,
  97 mm clear of the stand legs and 38 mm under the turbopump electronics, and turns on the gap bisectors
  (r = 840.5). Each turbopump's KF16 outlet drops onto a KF16 stub on the header through a DN16 branch (19.05 × 1.65).
  The TC pump's outlet is turned 4.5 deg toward its stub under PM3, so its branch runs straight, 27 mm past the TC
  frame leg. The load locks have an Edwards nXR90i (90 m³/h, 29 kg, atmosphere at the inlet continuously) in the gap
  at 198 deg. A pneumatic DN40 angle valve (Pfeiffer ESV type: A 65, B 150, D 76; the actuator is an estimate) hangs
  from each load lock's KF40 port, 12 mm off the stand leg. The port moved from x_s = r_st + 120 to r_st + 100 for
  this: at + 120 the valve went 8 mm into the leg. A DN40 line (38.1 × 1.65) at z = -470 runs under both load locks,
  22 mm from the elevator bellows housing and 35 mm under the valves, and crosses the front at y = -850, behind the
  door line, to leave the 270 deg gap for the EFEM. Pump-down of one load lock (78.6 L) to 1 hPa: 21.8 s at the pump
  inlet, 22.6 s through the 2 m line from LL-B. The throughput model's 16 s (US 7,059,817 B2) would need about 1.4 ×
  this pump speed; the simulator value is left as it is. All runs are rigid welded tube with bends R = 2 × OD. An
  INFICON MF hose needs R115 for one DN25 bend, which does not fit between the turbopump electronics and the pump
  inlet. Clearances: `checks.json`, `roughing_clearance_mm`.
- **Pressure gauges** (group `pumps`; `design.py`, gauges; envelopes with the catalogue mass): a Pfeiffer PKR 361
  full-range gauge (Pirani / cold cathode, 44 × 44 × 79, < 280 g) on the TC lid KF25 port reads the TC base pressure
  and the turbopump crossover; an INFICON SKY CDG045D capacitance gauge (Ø82 × 110.4, 31.5 above the flange, 0.87 kg)
  on the TC lid KF16 port reads the TC pressure gas-independently, to match it to a process module before a slit valve
  opens. Each process module has a CDG045D on its KF40 side port through a DN 40 / DN 16 conical reducer (40 face to
  face, MKS 100313712 / INFICON 211-282): the pressure the VAT 653 controller regulates on. The module has no second
  port, so it has no high-vacuum gauge. The load locks had no free port; each now has a KF16 port in its +y side wall
  (x_s 780, z 250) with an MKS 901P MicroPirani / piezo transducer (Ø40.8 × 49.1, 170 g), which reads 1e-5 ... 1500 Torr
  and switches at atmosphere for the vent. On the wall the gauge stays put when the lid opens. Gaps: `checks.json`,
  `gauge_clearance_mm`.
- **Lid hoist points** (`design.py`, lifting): the transfer-chamber lid weighs 50.8 kg with its viewport and gauges,
  a process-module lid 23.2 kg with the showerhead that hangs from it. By the revised NIOSH lifting equation a lid
  held at its sides allows at most 23 × 25 / H kg, H being at least the lid's half width: 14.0 kg for the TC lid,
  20.5 kg for a PM lid, so both go up on a hoist. Each lid has three blind M8 holes (thread 16, 14 mm floor) at 120 deg
  with DIN 580 - M8 - A4 eye bolts (ELESA+Ganter: F1 1400 N axial, F3 700 N at up to 45 deg across the ring): on the
  TC lid at r 300, 6 / 126 / 246 deg, clear of the viewport and the two gauges; on each PM lid at r 220 over the
  chamber wall, outside the gas space above the showerhead, with the 120 deg gap about +x_s left for the gas line.
  The build solves the vertical share of each bolt about the lid's centre of mass and takes the leg tension at the
  45 deg sling limit: 243 N at most on the TC lid (0.35 × F3), 108 N on a PM lid (0.15 × F3); the TC sling legs pass
  the CDG045D by 60.5 mm (`checks.json`, `lid_lifting`). The M8 thread in Al 6061-T6 strips at about 30 kN
  (FED-STD-H28 shear area 219 mm² at the shear yield), 21.6 × F1.
- **Process gas** (group `gas`, in the cell count): each process-module lid inlet (KF16) carries an INFICON 211-362
  DN 16 ISO-KF / 1/4 in VCR adaptor (A = 35.8 mm, VCR seal face at z = 431.8). A 316L tube 6.35 × 0.89 with a Swagelok
  SS-4-VCR-1 female nut rises to z = 480, runs over the lids and drops 30 mm into the top of the gas box; bends
  R = 19.05 (Swagelok MS-HTB-4 bender). Lines: PM1 1044 mm, PM2 722 mm, PM3 1441 mm; the PM3 run of 1299 mm exceeds
  the 914 mm clamp spacing, so it carries one STAUFF group 1 PP twin clamp (30 × 28 × 27, 39 g) at mid-run on an SS 304
  post bolted to the PM2 lid top with 2 × M6 (TAP 12 deep), leaving a 650 mm free run (`gas_clamp`, `gas_post`). Smallest gaps: 25.5 mm line to its lid,
  66.6 mm between lines, 116.7 mm from the PM3 line to the PM2 lid. The gas box is an estimate: a 620 × 300 × 500
  shell of 2 mm 304 sheet (20.5 kg empty) sized for 12 gas sticks, on a four-leg SHS stand beside the PM2 viewport
  (PM2 frame x_s 1000 ... 1300, y_s 200 ... 820, z -100 ... 400), 140 mm clear of the viewport ring edge and
  105.4 mm from the PM2 chamber. Gas sticks, valves, the exhaust collar and the facility supply are not modelled
  (`checks.json`, `gas_lines`).
- **EFEM** (group `efem`, in the cell count, drawn on WRH-017 and left out of the WRH-001 views): every part is an
  envelope. Three TDK TAS300 Type-E4 load ports (leaflet of July 2018: 472 wide, 493 in front of the BOLTS plane,
  BOLTS opening 416 × 1189, horizontal datum plane 900 above the floor, which is z = 0 here) at an estimated 505 mm
  pitch carry Entegris A300 FOUPs (426 × 355 × 338, 8.2 kg with 25 wafers). The enclosure is 1600 wide, 2 mm sheet,
  1900 high with a fan filter unit envelope on top; its two rear walls lie on the outer door planes of the load
  locks (r = 925) and a 25 mm frame closes each wall to the lock body. Each load lock has a powered L-motion door of
  the VAT series 07.0 class: a 440 × 420 × 20 gate moves 25 mm off the 500 × 470 door insert and drops 400 mm in
  1.0 s, driven by an estimated 85 × 90 × 620 actuator envelope under it. Open gate to enclosure 23 mm, top of the
  open gate 10 mm under the 380 × 360 opening, robot reaching into the lock 140 mm from the open gate and 90 mm from
  the actuator (`checks.json`, `efem.powered_door`). The load-lock axes diverge at 72 deg, so the robot (Tazmo MTE-D as a candidate: arm reach 480,
  Z 330, independent wrist axis) rides a track at y = -1250. With 300 mm from the wrist to the wafer centre the wrist
  is 457.2 mm from the track line at a load lock and 457.5 mm at a docked FOUP, 22.5 mm inside the reach; the track
  needs 1152 mm of its 1200 mm stroke; a wafer turns about the wrist on R450 with 8 mm to the front and rear walls
  (`checks.json`, `efem`). Smallest gaps to the cell: 5 mm enclosure to the load-lock stands, 7 mm port frame to
  the door. The 480 mm reach excludes the end effector (Tazmo product page: base axis to wrist axis). Open point: the FOUP wafer position follows SEMI E47.1 / E15.1, which were not read, and
  is taken at the middle of the FOUP; the load-port mass is that of the drawn sheet envelope. Not modelled: the end effector, wafer mapping, an aligner, the enclosure frame, facility connections.
- **Drive cables** (group `cables`, in the cell count, drawn on WRH-018 and left out of the WRH-001 views): the
  electronics box is bolted to the drive housing, which stays still while the Z carriage moves inside it, so the two
  cables are laid fixed with no drag chain. Both leave the box through its one M20 hole in a LAPP SKINTOP ST-M 20 x 1.5
  gland with a SKINTOP DIX-M 2 x 6 insert (hole pitch 7, estimate): a LAPP UNITRONIC BUS CAN 1 x 2 x 0.22 (120 ohm, to
  J8 / J9) above, a LAPP OLFLEX CLASSIC 110 3 G 0.75 (24 V and PE, to J1) below, both 5.7 mm. They run 85 mm along +x
  at z = -362, level to under a terminal box (estimate, 120 x 60 x 160) on the inner face of the frame leg at 54 deg,
  and up into it, with bends R46 (8 x D of the CAN cable). Laid lengths 278 mm (CAN) and 292 mm (supply); the supply
  loop is 15.2 mOhm (IEC 60228 class 5, 26 Ohm/km), 76 mV at the 5 A fuse current (`checks.json`, `cables`). The
  motor, encoder, brake and sensor leads stay inside the drive housing and are not modelled.
- **Gauge and valve cables** (group `sig_cables`, in the cell count, 3D model only): one LAPP UNITRONIC LiYCY
  8 × 0.25 (0034408, D 7.1, 73 kg/km) per device, 12 in all: the 7 gauges, the 3 pendulum valves and the 2 load-lock
  angle valves, each to an estimated 120 × 60 × 160 junction box (one per PM and LL stand, two on the TC frame legs at
  198 and 270 deg). 9.3 m and 0.68 kg in all, bends R45 against 6 × D = 42.6 for fixed laying (`checks.json`,
  `signal_cables`). The trunk from the boxes to a controller cabinet and the VAT 653 motor supply are not modelled.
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
| 3D model | `freecadcmd cad/build_model.py` | `WaferRobotCell.FCStd`, `step/assembly.step`, `step/<group>.step`, `step/parts/*.step`, `step/fe/*.step`, `bom.json`, `features.json`, `mass_properties.json`, `checks.json` |
| Colours and visibility | `xvfb-run -a freecad cad/style_model.py` (Linux) or `freecad.exe cad\\style_model.py` (Windows), after `build_model.py` | material colours, see-through lid and glass, "Flat Lines" display, written by FreeCAD itself into `WaferRobotCell.FCStd` (FreeCAD 1.0 ignores a hand-written `GuiDocument.xml`, which left every part hidden). `STYLE_SHOTS=<dir>` also saves four views as PNG |
| Web meshes | run by `build_model.py` ([`export_web_mesh.py`](export_web_mesh.py)) | `mesh/parts.json` (one sub-mesh per material, 4.0 MB) |
| Console meshes | run by `build_model.py` ([`export_console_mesh.py`](export_console_mesh.py)) | `mesh/console.npz` (every BOM part, 463 parts, 0.63 M triangles, 4.3 MB) |
| Projections | `freecadcmd cad/make_projections.py` | `proj/views.json`: every view of the five sheets as HLR visible and hidden edges, section faces and hatch regions (plan section at z = 121, sections, details) |
| Sight lines of the light beams | `freecadcmd cad/beam_sight.py`, then `python cad/plot_beam_sight.py` | `beam_sight.json` (what stands in each beam and what covers it over the stroke, three layouts), `beam_sight.png` |
| FE | `python cad/fe/fe.py` then `python cad/fe/plot_fe.py` | `fe/results.json`, `fe/*.json` fields, report figures 11 and 12 |
| Sheet bases | `python ../drawings/sheets.py` | `../drawings/src/WRH-00x_base.dxf` (views, sections, hatching, dimensions, parts list, balloons, title block), `src/WRH-00x_mcp.json` (GD&T and texture placements), `req/WRH-00x.json` (requirements to measure) |
| GD&T and surface texture | AutoCAD MCP `cad_batch` with the steps printed by `python ../drawings/mcp_steps.py WRH-00x` | `../drawings/src/WRH-00x_mcp.dxf` (`datum_feature`, `gd_frame`, `surface_texture`) |
| Finish | `python ../drawings/finish.py WRH-001 ... WRH-005` | `../drawings/src/WRH-00x_final.dxf` (symbol font for the GD&T glyphs) |
| Delivery | AutoCAD MCP `drawing_deliver` with `mcp_steps.deliver_steps(id)` | `../drawings/WRH-00x/` (DXF, PDF, PNG, `acceptance.json`, `manifest.json`, `validation.json`) |
| Drive sheet bases | `python ../drawings/drive_sheets.py` | `../drawings/src/WRH-006..016_base.dxf`: turned parts dimensioned from their profile in `proj/views.json` (`_drive.profiles`), hole patterns from the end views |
| Sheet plots | `python ../drawings/plot_sheets.py` | `../drawings/WRH-0nn/WRH-0nn_sheet.pdf/.png` (A0 to A2 sheet at true scale) |
| Overlap check | `python ../drawings/overlap.py [ids] --src delivered` | `../drawings/WRH-0nn/overlap.json`: text on text and lines through text, from the glyph outlines |
| Blueprint renders | `python ../drawings/blueprint.py [ids]` | `../drawings/WRH-0nn/WRH-0nn_blueprint.pdf/.png` (white on Prussian blue; the DXF stays black on white) |
| Board | `/usr/bin/python3 ../pcb/gen_sch.py`, `verify.py`, `gen_pcb.py`; `ROUTE_ONLY=power ROUTE_TAG=-pw13 route.py` (planes, motor and supply tracks), `FIN_ONLY=power ROUTE_TAG=-pw13 FIN_TAG=-pw13f finish_route.py`; `FREEROUTING_JAR=.../freerouting-1.9.0.jar FR_SRC=-pw13f ROUTE_TAG=-fr13 freeroute.py` (signals; Freerouting 1.9.0 under `xvfb-run` on Linux, in its own window on Windows); `ROUTE_TAG=-fr13 FIN_TAG=-fr13f finish_route.py` (open connections, dangling copper); `kelvin_fix.py` (SH1_B sense tap); `bash electronics/finalize_board.sh -fr13k` (DRC, fab outputs with `kicad-cli`, schematic check, geometry, board drawings) | KiCad 7 schematic and board, netlist check, routed board, KiCad DRC, Gerber / drill / position / BOM / STEP |
| Board drawings | `python ../drawings/pcb_sheets.py` | `../drawings/src/WRH-E02/E03/E04_base.dxf` (fabrication drawing, assembly top, assembly bottom) |

## Drawings

| Sheet | Content | Size, scale | Requirements measured | Critique errors / warnings | Overlaps |
|---|---|---|---|---|---|
| [WRH-001](../drawings/WRH-001/WRH-001_sheet.pdf) | Cluster tool general arrangement: plan section at the slit, section A-A through PM2 down to the floor (frames, stands, feet, turbopump), pendulum valves in plan, dry pumps, load-lock angle valves and the fore-vacuum and roughing lines in plan and section, pressure gauges (process-module gauges on their reducers in plan, transfer-chamber and LL-A gauges in A-A), lid eye bolts in A-A, 27-item parts list | A2, 1:10 | 5 / 5 pass | 0 / 42 | 0 |
| [WRH-002](../drawings/WRH-002/WRH-002_sheet.pdf) | End-effector blade: front view, plan, sections B-B and C-C | A2, 1:1, 5:1 | 9 / 9 pass | 0 / 4 | 0 |
| [WRH-003](../drawings/WRH-003/WRH-003_sheet.pdf) | Upper arm housing: view from below, section A-A, plan, section B-B, detail D | A2, 1:1, 2:1 | 5 / 5 pass | 0 / 6 | 0 |
| [WRH-004](../drawings/WRH-004/WRH-004_sheet.pdf) | Forearm housing: section A-A, plan, section B-B, detail D | A2, 1:1, 2:1 | 5 / 5 pass | 0 / 10 | 0 |
| [WRH-005](../drawings/WRH-005/WRH-005_sheet.pdf) | Transfer robot arm assembly: section A-A, plan, details C, D, E, parts list with balloons | A1, 1:2, 2:1 | 4 / 4 pass | 0 / 175 | 0 |
| [WRH-006](../drawings/WRH-006/WRH-006_sheet.pdf) | Drive unit assembly: section A-A on the axis, section B-B through the carriage, view C, 58-item parts list with balloons | A0, 1:2 | 1 / 1 pass | 0 / 176 | 0 |
| [WRH-007](../drawings/WRH-007/WRH-007_sheet.pdf) | Drive housing: section E-E, views F (above), H (below), G (cable window side) | A1, 1:2 | 3 / 3 pass | 0 / 4 | 0 |
| [WRH-008](../drawings/WRH-008/WRH-008_sheet.pdf) | Bottom plate (screw support) and bearing cover: sections, view from below | A2, 1:1, 2:1 | 1 / 1 pass | 0 / 5 | 0 |
| [WRH-009](../drawings/WRH-009/WRH-009_sheet.pdf) | Z carriage upper body: section E-E, views from above, below and the guide-block side | A1, 1:1 | 1 / 1 pass | 0 / 1 | 0 |
| [WRH-010](../drawings/WRH-010/WRH-010_sheet.pdf) | Z carriage theta-1 bearing plate: section E-E, view from above | A2, 1:1 | 1 / 1 pass | 0 / 7 | 0 |
| [WRH-011](../drawings/WRH-011/WRH-011_sheet.pdf) | Z carriage lower body and bearing cap: sections, views from above and below | A1, 1:1 | 1 / 1 pass | 0 / 1 | 0 |
| [WRH-012](../drawings/WRH-012/WRH-012_sheet.pdf) | Theta-1 hollow shaft (17-4PH): section E-E, end views, fit zones | A2, 1:1 | 1 / 1 pass | 0 / 6 | 0 |
| [WRH-013](../drawings/WRH-013/WRH-013_sheet.pdf) | Theta-2 shaft (17-4PH): view, end view, fit zones Z1-Z6 | A2, 1:1 | 1 / 1 pass | 0 / 1 | 0 |
| [WRH-014](../drawings/WRH-014/WRH-014_sheet.pdf) | Hubs, spacers, end clamps, motor standoff (collective drawing, 1:1 / 2:1) | A1, 1:1, 2:1 | 2 / 2 pass | 0 / 13 | 0 |
| [WRH-015](../drawings/WRH-015/WRH-015_sheet.pdf) | Magnetic-fluid seal pole pieces and magnet rings, tooth details 20:1 | A2, 2:1, 20:1 | 2 / 2 pass | 0 / 189 | 0 |
| [WRH-016](../drawings/WRH-016/WRH-016_sheet.pdf) | Electronics box, lid and box standoff | A2, 1:1, 1:2, 2:1 | 1 / 1 pass | 0 / 3 | 0 |
| [WRH-017](../drawings/WRH-017/WRH-017_sheet.pdf) | EFEM arrangement: enclosure, 3 load ports with FOUPs, track robot, fan filter unit, with the two load locks; plan B-B and section A-A | A2, 1:10 | 3 / 3 pass | 0 / 1 | 0 |
| [WRH-018](../drawings/WRH-018/WRH-018_sheet.pdf) | Drive cable routing: gland, CAN and 24 V supply cables from the electronics box to the terminal box on the frame leg; plan B-B and view A | A1, 1:2 | 2 / 2 pass | 0 / 1 | 0 |

Standards applied: ISO 5457 (sheet, frame, centring marks, grid), ISO 7200 (title block), ISO 5456-2 (first angle,
symbol in the title block), ISO 128-20/24 (line types and widths 0.5 / 0.25), ISO 128-44/50 (sections, cutting
planes, hatching), ISO 129-1 (dimensions, decimal point, theoretically exact dimensions framed), ISO 1101 and
ISO 5459 (feature control frames, datums), ISO 21920-1 (surface texture, general requirement next to the title
block), ISO 6410-1 (threads), ISO 8826-1 (bearings, simplified), ISO 7573 and ISO 6433 (parts list, balloons),
ISO 3098 (lettering), ISO 2768-m and ISO 8015 (general tolerances, independency principle).

## Checks

- `checks.json`
  - `validity`: every solid valid and closed.
  - `assembly_fit`: boolean intersection of every pair of touching parts in the assembly (2003 pairs); thread
    engagement of screws in tapped holes is excluded; no interference.
  - `drive`: the drive at Z low and Z high (moving carriage, shafts and hubs against the static housing, rails and
    bellows), 9 cases, no interference; clearances (1.0 mm theta-1 shaft to the cap bore, 2.0 mm guide block to the
    rail end at Z high, 3.0 mm ball nut to the screw boss at Z low) and the Z-axis force budget (vacuum 477 N,
    bellows spring, weight, screw torque against the stepper and brake).
  - `poses`: 212 working poses (rotation at the retracted radius every 10 deg at Z low and high; extension into
    every station every 40 mm with and without a wafer), the moving parts against chambers, valves, chucks, pins and
    the wafers in the cassettes; no interference.
  - `summary`: the clearances that remain, per station (blade to the wafer below 2.7 mm, carried wafer to the wafer
    above 2.2 mm, forearm to the slit 3.0 mm, swing to the TC wall 30.9 mm).
- `fe/results.json`: verification of the solver chain on an alumina cantilever against Euler-Bernoulli (deflection
  and first mode) at three mesh sizes, then the blade clamped under its clamp bar (three load cases, three meshes)
  and the extended arm (two meshes). The blade peak stress sits at the clamp edge, a fixed-boundary singularity, so it
  grows with refinement; displacements and frequencies converge.
- `../drawings/WRH-00x/acceptance.json`: every requirement (station spacing, slit opening, swing envelope, blade
  outline and pads, joint distances, bearing seats, link heights) measured on the delivered DXF, not on the
  dimension text. `manifest.json` carries the drafting critique; `rules/rules_WRH-00x.json` the drawing-number rule
  used by the design review.

- `beam_sight.json`: the port sensors as vertical lines through the solids (`freecadcmd cad/beam_sight.py`, figure `beam_sight.png`).
  - `first`, the beam place until 2026-12-24 (440 mm from the robot axis, 100 mm to each side): at all three process-module ports the line crosses the valve body
    and the open gate. Over the stroke the blade covers each beam from 351 mm to 665 mm of wafer-centre radius, so the back edge of the wafer (expected at 551.8 mm)
    is not seen.
  - `simulator`, the place now (345 mm, 138 mm to each side, `wafer_sim/data/params.json`): free between floor and lid, 10 mm outside the blade, front and back
    edge of the wafer seen on both beams.
  - `height_sensor` (365 mm on the centre line of the port, `design.py` rows `r_top`, `top_band`, `top_sample`): the line is free of fixed parts. The wafer covers
    it from 215 mm to 514 mm of blade radius and is the highest part where it is (top at 110.775 mm). With an empty blade the highest parts under the line are the
    blade (109.0 mm), the back pad (110.0 mm), the clamp (112.0 mm) and the forearm cover (101.0 mm). The nearest to the wafer top is the back pad, 0.775 mm below;
    the sensor counts a reading within 0.5 mm as wafer.
  - The model has no sensor hardware, so this is a check of lines, not of parts. No sensor head is chosen; `top_sample` is an estimate.

## FE simplifications

- The arm links meet only through their bearings; the FE meshes each bearing as a solid steel ring (d to D, width
  B) with an effective density that gives the CAD bearing mass, so the joints are rigid. Bearing, band and drive
  compliance are not modelled: the arm frequencies are upper bounds. Pulleys, bands, the elbow post, screws and the
  clamp are lumped masses at the elbow and the wrist.
- The arm mesh uses straight-sided C3D10 elements (mid-side nodes on the chords): curved quadratic tets on the small
  features of the detailed housings folded over (non-positive Jacobian).
- The blade is meshed without its edge chamfers and pad pockets; the wafer is three point masses at the pads.

## Not in the model

Motor windings and magnets (stators and rotors are annuli with catalogue masses), the knife edges of the CF flanges
(noted on the drawings), the ferrofluid, cabling, the components on the controller board (a plate in the FreeCAD
model; the KiCad STEP in `../pcb/wrh-e01/fab/` has them), the EFEM, the gate plate and pocket inside the
pendulum valves (envelopes with the catalogue mass), the claw clamps and centring rings of the ISO-K and ISO-F
pump joints, the ISO-KF clamps and centring rings of the fore-vacuum and roughing lines, the dry pumps' exhaust lines,
and the inside of the dry pumps and angle valves (envelopes with the catalogue mass), the gauge cables, the light-beam sensors of the wafer centring (heads, mounts, fibres), the vent valves of the load locks, and the hoist and slings for the lids (the eye bolts are modelled; the sling check is in `checks.json`, `lid_lifting`).
