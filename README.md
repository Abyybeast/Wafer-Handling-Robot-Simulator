# Wafer Handling Robot Simulator

Simulator of a vacuum wafer-transfer robot in a 300 mm cluster tool: arm kinematics, jerk-limited S-curve
moves, wafer slip on a passive end effector, throughput (WPH) of single-arm and dual-arm robots, auto wafer
centering, and four fault scenarios with troubleshooting. Interactive page in a MATLAB figure style, a Python
reference package with tests, a technical report and a demo video.

![Demo: worn pads on a dual-arm robot, the wafer slides off the pads on the 180 deg swap and the robot stops](docs/demo.gif)

| | |
|---|---|
| Online pages (GitHub Pages, no login) | [start page](https://abyybeast.github.io/Wafer-Handling-Robot-Simulator/) with the same lot with and without the AI, the guided story, all recordings, 3D showcase and simulator |
| Interactive simulator | [`docs/sim.html`](docs/sim.html), one file, opens offline in any browser |
| Technical report (8 pages) | [`report/report.pdf`](report/report.pdf), LaTeX source [`report/report.tex`](report/report.tex) |
| Demo video (2 min) | [`docs/demo.mp4`](docs/demo.mp4) |
| Portfolio and explainer videos (release [videos-2026-12-11](https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator/releases/tag/videos-2026-12-11)) | [portfolio](https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator/releases/download/videos-2026-12-11/WaferRobot_portfolio.mp4) (64 MB; [small](https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator/releases/download/videos-2026-12-11/WaferRobot_portfolio_small.mp4), 28 MB), [60 s explainer](https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator/releases/download/videos-2026-12-11/WaferRobot_explainer_60s.mp4), [30 s simulator demo](https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator/releases/download/videos-2026-12-11/WaferRobot_sim_demo_30s.mp4), [SECS/GEM demo](https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator/releases/download/videos-2026-12-11/WaferRobot_secsgem_demo.mp4) |
| Figures and numbers | [`report/figures/`](report/figures), [`report/results.json`](report/results.json) |
| FreeCAD 3D model | [`cad/WaferRobotCell.FCStd`](cad/WaferRobotCell.FCStd), STEP per part in [`cad/step/`](cad/step) |
| 2D CAD drawings, ISO (DXF, PDF) | 18 sheets: cell and arm [WRH-001](drawings/WRH-001/WRH-001_sheet.pdf) to [WRH-005](drawings/WRH-005/WRH-005_sheet.pdf), drive unit [WRH-006](drawings/WRH-006/WRH-006_sheet.pdf) and its parts WRH-007 to WRH-016, EFEM [WRH-017](drawings/WRH-017/WRH-017_sheet.pdf), drive cables [WRH-018](drawings/WRH-018/WRH-018_sheet.pdf) (table below) |
| Blueprint renders (white on Prussian blue) | `drawings/WRH-0nn/WRH-0nn_blueprint.png` / `.pdf`, schematic [`wrh-e01_blueprint.pdf`](pcb/wrh-e01/wrh-e01_blueprint.pdf) |
| Controller board WRH-E01 (KiCad 7) | schematic [`wrh-e01.pdf`](pcb/wrh-e01/wrh-e01.pdf), board [`wrh-e01.kicad_pcb`](pcb/wrh-e01/wrh-e01.kicad_pcb), Gerber / drill / BOM / STEP in [`fab/`](pcb/wrh-e01/fab), drawings [WRH-E02 fabrication](drawings/WRH-E02/WRH-E02_sheet.pdf), [WRH-E03 assembly top](drawings/WRH-E03/WRH-E03_sheet.pdf), [WRH-E04 assembly bottom](drawings/WRH-E04/WRH-E04_sheet.pdf) |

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
| Placement error with AWC, 0.5 mm incoming offsets | 0.014 mm | 0.1 mm | OK |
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

## Host control over SECS/GEM

The robot model also runs as a virtual tool that a host drives over SECS/GEM, the protocol a fab's host
system uses to start lots on real equipment and collect their events and alarms.

```mermaid
flowchart LR
  subgraph EQ["Equipment process (virtual tool)"]
    M["wafer_sim.cluster<br/>robot + cluster model"] --> G["wafer_gem.gem_model<br/>events, alarms, IDs,<br/>fault rules"]
    G --> A["wafer_gem.adapter<br/>WhrEquipment (secsgem)<br/>HSMS passive :5000"]
  end
  A <-- "HSMS / SECS-II<br/>S1F3 S2F33/35/37 S2F41<br/>S5F1 S5F3 S6F11" --> H
  subgraph HO["Host process"]
    H["wafer_gem.adapter<br/>WhrHost, HSMS active"] --> S["wafer_gem.host<br/>log every message"]
    S --> DB[("SQLite<br/>messages, events,<br/>alarms, SV, commands")]
    S --> W["host console<br/>PySide6 + VTK desktop app,<br/>S2F41 commands"]
  end
```

- `gem_model` holds every ID and turns each step of the cluster model into GEM events. It imports no
  communication library, so the fault rules are tested without a network. `adapter` is the only module that
  imports secsgem (pinned to 0.3.0, which its author labels work in progress).
- **GEM model:** 11 status variables (SVID 1101 to 1111; 1001 to 1005 are secsgem's own clock, control state and
  alarm lists), 12 data values, 4 equipment constants (AccelMax, PadMuStatic, SlipAwarePlanner, SimSpeed),
  11 collection events (LotStarted, WaferPicked, WaferPlaced, LotCompleted, SlipRiskHigh, ControlStateChanged,
  AlarmSet, AlarmCleared, RemoteCommandDone, and ProcessStarted / ProcessCompleted per PM step with the wafer,
  the PM and its process time from `t_proc`), 5 alarms and 7 remote commands (START, STOP, PAUSE, RESUME, ABORT,
  SET_ARM_MODE, and INJECT_FAULT, which exists only in the emulator). Remote commands are accepted in
  ONLINE-REMOTE only.
- **Alarms are the fault signatures:** 5001 WaferOffCenter (AWC radial > 0.3 mm), 5002 WaferSlipDetected (slip >
  0.1 mm or wafer lost), 5003 PositionError (> 0.1 mm), 5004 ThetaDriftSuspected (same-sign tangential AWC offset
  at two or more PMs, radial small), 5005 FrictionMarginLow (a loaded move above 80 % of μ_s g). The host
  diagnoses a lot from the pattern of its alarms, root cause first: a slipped wafer also arrives off centre,
  and drift also misplaces wafers. 10 of 10 fault runs (4 faults and nominal, single- and dual-arm) are
  diagnosed correctly.
- **The tool runs with the slip-aware planner on** (EC 2003 SlipAwarePlanner, default 1). The simulator baseline
  (`slip_aware` Off in `params.json`) limits the tangential acceleration r φ'' ≤ a_max = 2.0 m/s² and the speed
  φ' ≤ 180°/s one by one; close to cruise speed both act on the wafer at once and their vector sum is
  2.437 m/s² = 82.8 % of μ_s g, above the 80 % that the slip margin 1.25 allows. A nominal lot with the planner
  off raises 5005 on its first loaded turn (t = 3.6 s). With the planner on, each loaded turn is stretched by
  1.0 to 1.7 % (0.816 to 0.824 s for 72°, 1.214 to 1.235 s for 144°), the lowest friction margin of the lot is
  20.0 % (SV 1111 FrictionMarginMin) and the lot raises no alarm; the rate inside a lot stays 141.0 WPH because
  the tool is PM-bound (bound 145.0 WPH from `cluster.bounds`).
- **Throughput (SV 1105)** is the rate over 10 completed wafers, averaged over the last 3 completions, one per
  PM. A single 10-wafer window starts and ends on wafers of the same PM and reads that PM alone: 141.6 WPH on
  PM1 (cycle 76.28 s), 140.7 on PM2 and PM3 (76.75 s); their mean, 141.0 WPH, is the tool. The value is 0 until
  12 wafers are back (over fewer it reads the burst of the 3 PMs unloading, 312 WPH over 3 wafers) and is steady
  from wafer 15, when the start-up cycle has left the windows. The 139.7 WPH of the results table is the
  simulator's figure over 2 lots of 25 with the load-lock exchange between them.
- **Every report carries the status of its own moment.** The model lists the moves, hand-offs and PM steps of
  one robot visit together and a PM step ends 60 s later, so `LotRun` runs each item when the model clock
  reaches it; a status snapshot taken when the item was listed wrote an older placement error and wafer count
  back over the newer ones. Each S6F11 report also carries the 10 status variables the console shows (all but
  ArmMode), so a card never waits for the 4 Hz poll: in a time-lapse the poll is tens of model seconds behind
  the events. `tests/test_gem.py` compares the host's SQLite log with the model report by report over a real
  HSMS link.
- **Pad friction** is still the literature value μ_s = 0.30. With the planner on, throughput is 135.7 WPH at
  μ_s = 0.15, 139.6 at 0.30 and flat above 0.33 (PM-bound), so a low measured value costs 3 % at most.
  [`rig/pad_friction/PROCEDURE.md`](rig/pad_friction/PROCEDURE.md) is the tilting-plane procedure (μ = tan θ,
  n ≥ 10 for new and worn pads, design value mean − 2σ) and `mu_from_tilt.py` the analysis. No measurement yet.

Run the tool and the host console in one process: double-click `WHR Control.bat` (or the `WHR Control.lnk`
shortcut with the app icon, made per machine by `python tools/make_launcher.py`). The shortcut opens the console as
for a real tool (`--operator-view`): the virtual tool runs in real time, 60 s per process step, about 11.5 min for a
lot of 25. For the emulator view with SimSpeed (default 20 model seconds per second) and fault injection:

```bash
python -m wafer_gem demo
```

The host console (`wafer_gem/console/`) is a PySide6 desktop app. The Overview page shows the FreeCAD model of the
cell in VTK, with the arm moved from the WaferPicked and WaferPlaced events through the same inverse kinematics as the
simulator, and the PM lid rings coloured by state (orange processing, green done, red alarm, latched until the next
lot). It draws every part of the BOM one by one (`cad/mesh/console.npz`, 463 parts, 0.63 M triangles, written by
`cad/export_console_mesh.py`), in its material colour as in FreeCAD: the cluster and its stands, the gas box on its
stand, pumps, valves, gauges and cables, and the EFEM with three load ports, FOUPs, track and robot. Enclosures
(transfer chamber, process modules, load locks, EFEM enclosure and fan filter unit) are see-through, so the robot and
the wafers stay in view; depth peeling and ambient occlusion keep the layers readable. The default view looks from
behind PM3, with the EFEM behind the cluster: from the front the 1.2 m EFEM hides the load locks. The view is fitted on the rendered silhouette, so the tool
fills the card height; callout cards for throughput, friction margin and the last placement error sit in the side
gutters, never over it. Dragging turns the tool as on a turntable: z stays up, the camera stays 2° to 89° above the
floor plane, the cards are hidden while it turns and the view is fitted again on release (`tests/test_console.py`
checks all of this). The friction-margin card and callout show the lowest margin of the lot, not the last move (an extension at
68 % of μ_s g follows every turn and would hide it), and the throughput card takes its bound from
`cluster.bounds` for the tool's present constants. Under the model, one tile per module as the tool reports it:
LL-A and LL-B (at vacuum while the lot runs, then lot complete or lot stopped, wafers in the slots, lot; the tool
loads each new lot into the load lock the last lot did not use, as the EFEM does with the next FOUP),
PM1 to PM3 (Idle, Loading, Processing with the seconds left from ProcessStarted, Done waiting for the robot, or
Stopped with the wafer inside, plus the wafer count and the last placement error) and the TM robot (wafer on the
blade, last hand-off). The top bar carries the SEMI E10 state derived by the host: Productive while a lot runs,
Standby when idle or paused, Unscheduled down when it is not running and a fault alarm (5001 to 5004) stands
(the tool clears its alarms when the next lot starts); with no link the pill shows "–". The
right column holds lot control (S2F41 START, PAUSE, RESUME, STOP, ABORT; in the emulator view also INJECT_FAULT and
SimSpeed through S2F15), lot progress with the lot time and the diagnosis, and alarms and events. The robot in the
CAD is single-arm, so the console shows no arm mode: the dual-arm mode of the GEM model (ArmMode, SET_ARM_MODE) is
kept for the throughput study only. The other pages are Lots (placement error and AWC charts, lot history with the
result and the wafers back), Alarms (diagnosis, history, definitions), SECS log (every message with a filter, CSV
export of each SQLite table) and Equipment (constants, status variables, the GEM model). `--operator-view` hides the
emulator-only controls (SimSpeed, INJECT_FAULT) and sets SimSpeed to 1, so lot time is real time. The Overview fits a 1536 x 816 screen (1920 x 1080 at 125 %)
without scrolling; a smaller window scrolls.

Or one lot without communication, with the diagnosis:

```bash
python -m wafer_gem lot --fault DRIFT --arm DUAL
```

`python -m wafer_gem equipment` and `python -m wafer_gem host --address <ip>` run the two sides apart.

## CAD, structure and drawings

The cell and robot were designed in **FreeCAD 1.0** from a design table in which every dimension has a source
([`cad/design.py`](cad/design.py)), turned into solids by [`cad/geometry.py`](cad/geometry.py) and, for the drive under
the chamber floor, [`cad/drive.py`](cad/drive.py): 514 parts, 200 of them in the robot, 344 kg of SHS frames, stands and feet under the chambers, four turbopump envelopes, a VAT series 653 DN100 pendulum control valve between each process module and its pump, an Edwards nXR30i dry backing pump on a DN25 fore-vacuum header, and an Edwards nXR90i roughing the load locks through DN40 angle valves and line, and seven pressure gauges (Pfeiffer PKR 361 and INFICON CDG045D on the transfer-chamber lid, a CDG045D on each process module for the valve's pressure control, an MKS 901P in each load lock), and three DIN 580 M8 eye bolts on the transfer-chamber lid and on each process-module lid as hoist points, and a 1/4 in 316L process gas line (Swagelok VCR, INFICON 211-362 KF16 adaptor on the lid inlet) from each process module to a gas box beside PM2 (an estimated 620 × 300 × 500 envelope on its own stand), and an EFEM in front of the load-lock doors (2 mm sheet enclosure with its rear walls on the two door planes, powered L-motion load-lock doors of the VAT series 07.0 class (1.0 s open, 1.0 s close), three TDK TAS300 load-port envelopes with Entegris A300 FOUPs at the 900 mm load height, a Tazmo MTE-D class robot envelope on a 1500 mm track, a fan filter unit envelope; 465 kg as drawn), drawn on [WRH-017](drawings/WRH-017/WRH-017_sheet.pdf), and the 24 V supply and CAN cables of the drive (LAPP OLFLEX CLASSIC 110 3 G 0.75 and UNITRONIC BUS CAN through one SKINTOP M20 gland) to a terminal box on the transfer-chamber frame, drawn on [WRH-018](drawings/WRH-018/WRH-018_sheet.pdf), and the cables of the 7 gauges, 3 pendulum valves and 2 angle valves (12 × LAPP UNITRONIC LiYCY 8 × 0.25, 9.3 m, bends R45 against 6 × D = 42.6) to 7 junction boxes (estimated envelopes), and a STAUFF PP twin clamp on a post on the PM2 lid at the middle of the 1299 mm PM3 gas run (free run 650 mm against the 914 mm spacing). SEMI M1 wafer with its notch, SMC XGTP 300 mm slit opening 50 × 336 mm, SEMI 10 mm slot pitch,
ISO 15 bearings 61806 / 61804 at the joints, a belt-slaved wrist (0.2 mm steel bands, pulleys 1:1 and 1:2),
ISO 4762 / 10642 screws, ISO 8734 dowels, ISO-KF / ISO-K ports, CoorsTek AD-995 alumina blade, Al 6061-T6 links
and chambers. The model is the input of the re-simulation:

| From the CAD | Value | Used for |
|---|---|---|
| Link lengths L1 = L2, wrist offset d_w | 300 mm, 190 mm | kinematics; elbow 178.1 deg folded, 70.5 deg stretched |
| Why d_w = 190 mm (was 150) | at 150 mm the forearm end and the wrist flange ran under the wafers below the target slot of a 10 mm pitch cassette; at 190 mm the forearm end stays 8.2 mm outside them | geometry of the simulator |
| Assembly fit (FreeCAD booleans) | 0 interferences among 2113 touching part pairs (thread engagements excluded) | model check |
| Interference, 212 working poses, with the wafers in the cassettes and on the pins | 0 collisions; 30.9 mm to the TC wall, 3.0 mm forearm to slit, 2.7 mm blade to the wafer below, 2.2 mm carried wafer to the wafer above | layout check |
| Load-lock pump-down with the modelled roughing pump (Edwards nXR90i, 25 L/s, 78.6 L, 2 m of DN40 line) | 22.6 s to 1 hPa (LL-B, the longer line) | `t_pump` in the throughput model is now 22.6 s (was 16 s from US 7,059,817 B2) |
| EFEM exchange time per lot the cell can hide (200 wafers, doors 1.0 s + 1.0 s, single-arm) | WPH unchanged up to t_atm = 500 s; -0.19 % at 550 s, -3.1 % at 600 s, -9.2 % at 700 s | the EFEM must swap a 25-wafer cassette (25 out, 25 in) in about 500 s, 10 s per move or less (`t_atm` is a project placeholder) |
| Masses and inertias (upper arm, forearm, wrist + blade + wafer) | 1.164, 0.570, 0.705 kg | joint torques: peak 0.46 / 0.57 N m extend, 0.84 N m rotation |
| Blade FE (gmsh + CalculiX C3D10), clamped under its 48 × 56 mm clamp bar | sag 170 um at 1 g with the wafer, peak stress 10.1 MPa (3 % of 379 MPa), first mode 45.4 Hz | slot-pitch and strength checks |
| Arm FE, bearings meshed as rigid steel rings | first vertical mode 25.0 Hz, first in-plane 80.1 Hz (120 Hz in the first model, whose links were fused) | arm-compliance frequency f_n = 80 Hz in the simulator |
| FE verification | cantilever vs Euler-Bernoulli: -0.8 % deflection, +0.5 % frequency | |

### Drive unit (under the chamber floor)

The drive (WRH-006) is modelled part by part: an edge-welded DN63CF bellows (VACOM EWB63R-20) seals the 10 mm Z stroke
(the arrangement of US 5,234,303); two magnetic-fluid seals of our own design, theta-1 shaft to carriage and theta-2
shaft to theta-1 shaft (US 7,950,672), with rectangular pole teeth 0.2 mm wide at a 0.1 mm gap (16 and 12 stages), keep
the motors, encoders and bearings on the atmosphere side; frameless Kollmorgen KBM-35 and KBM-25 motors drive the
shafts directly, RLS AksIM-2 absolute encoders (BiSS-C) read rings on the hubs, and a HIWIN R12-05 ball screw on two
MGN12H guides lifts the carriage, driven by a NEMA 23 stepper with a 24 V brake. The drive passes its interference
checks at Z low and Z high (9 cases, 0 interferences, 1.0 mm theta-1 shaft to the cap bore at the tightest).

Reading the model for assembly found faults that no interference check sees, and the design was changed: the 6000
pair of the screw support and the 6006 of the theta-2 shaft sat in bores closed at both ends (now open toward a cover
and a new bearing cap that also carries the ball nut), the housing flange screws could not pass the foot (now 8
notches), the 6012 had no stop downward (DIN 472 ring) and the theta-2 hub stack had nothing closing it (split
collar).

| Drive load (default recipe, loaded moves) | Value | Limit |
|---|---|---|
| Motor current, extend 480 mm, peak (motor 1 / motor 2) | 0.75 / 0.61 A | 3 A board phase limit; KBM Ic 5.41 / 3.10 A |
| Motor current, rotate 180 deg, peak / rms | 0.62 / 0.33 A (motor 1) | same |
| Z screw torque, worst case (vented, Z high) | 0.32 N m | stepper holding 1.26 N m, brake 2.0 N m |
| Z screw force under vacuum, Z low | -237 N (the bellows lifts the carriage, the screw pulls down) | |

### Controller board WRH-E01

The board in the electronics box under the housing (item 45 of WRH-006) is 170 x 120 mm, six layers, 186 parts.
The netlist is written in code ([`netlist.py`](pcb/netlist.py)) with a source for every part; KiCad 7
draws the schematic from it, and the netlist KiCad reads back equals the source on every pin
([`verify.json`](pcb/wrh-e01/verify.json)).

- STM32G474RET6: TIM1 and TIM8 drive the two frameless motors, TIM2 the Z stepper, TIM15 the brake. The six
  internal amplifiers (gain 32) read 10 mOhm low-side shunts, +-5.2 A full scale. SPI1 and SPI3 are the BiSS-C
  masters (MA clock 2 MHz), FDCAN1 goes to the host.
- Three DRV8412, four half bridges each with cycle-by-cycle current limit: theta-1 motor and Z brake, theta-2
  motor and a spare output, Z stepper. Each has its own analog ground joined to GND through 1 Ohm, 22 uF on VDD
  and 100 nF at every PVDD pin (TI SLES242H).
- Two ADM3491E RS-485 transceivers for the AksIM-2 encoders, a TCAN332G CAN FD transceiver, and three LMR36510
  buck converters (12 V, 5 V, 3.3 V) from the 24 V input behind a 5 A fuse and an SMAJ33A TVS.

Stack-up: F.Cu and B.Cu (2 oz) carry signals and a GND pour, In1 is a GND plane, In2 and In3 are signal layers,
and In4 is a +24 V plane under the bridges, the regulators and the connectors and a fifth signal layer in the rest.
The 0.8 mm motor and bridge tracks stay on the 2 oz outer layers. A four-layer version left 41 to 46 connections
open around the MCU and the DRV8412 pins, so the board went to six layers.

Routing runs in three passes. Our grid router ([`route.py`](pcb/route.py), A* on a 0.1 mm grid with
rip-up and reroute) lays the planes, the 0.8 mm motor and shunt tracks and the bootstrap nets, and locks them.
Freerouting 1.9.0 ([`freeroute.py`](pcb/freeroute.py)) routes the signals and the logic supplies around
that copper in 196 s. [`finish_route.py`](pcb/finish_route.py) closes what Freerouting left (3
connections) and removes dangling vias and track ends. At the DRV8412 the pins 27 to 32 (+24 V, M_U, SH_A, SH_B,
M_V, +24 V) share 2.5 mm, so the +24 V and shunt pins drop to vias in two staggered rows and each motor output
leaves on a 0.25 mm neck past one via at a time, then widens to 0.8 mm after about 3 mm.
[`kelvin_fix.py`](pcb/kelvin_fix.py) moves the one sense tap that landed on the current track (SH1_B)
onto its shunt pad. The routed board has 1568 track segments (5.2 m) and 403 vias; KiCad's DRC reports 0
violations and 0 unconnected pads ([`drc.json`](pcb/wrh-e01/drc.json)).

Limits of this layout: each shunt and +24 V pin of the DRV8412 goes through a single 0.6/0.3 mm via, and the
motor outputs through a 0.25 mm neck. By the IPC-2221 formula for outer conductors a 0.3 mm via barrel (25 um plating) carries about
1.8 A for a 10 K rise and the neck about 1.5 A; the simulated moves need 0.75 A peak and 0.33 A rms, the
firmware limit is 3 A peak. Vias inside SMD pads (decoupling capacitors, regulators, shunts) must be filled and
capped (WRH-E02 note 5).

Reading the datasheets changed the design. The DRV8412 allows at most 10 mOhm or 100 mV on a low-side shunt (the
first version had 50 mOhm, 150 mV at 3 A). The plain TCAN332 is a 1 Mbps part, so the CAN FD transceiver is now
the TCAN332G. The DRV8412 mode pins, VREG capacitor and OC_ADJ resistor now go to the analog ground.

Not confirmed from a datasheet: the ADM3491E pinout and rating (KiCad symbol; analog.com refuses scripted
downloads) and the SMAJ33A clamp voltage (Littelfuse page summary; the Diodes SMBJ33A datasheet gives the same
53.3 V). On the MCU, OPAMP4 and OPAMP6 take their input on each other's output pad, which works only in the
internal-output mode (ST DS12288 section 3.18.4); confirm in the reference manual RM0440 before release.

![Board, top copper](pcb/wrh-e01/render_top.png)

### Drawings

The 2D drawings are projections of the 3D model (hidden-line removal in FreeCAD), drawn to ISO 128 (lines,
sections, hatching), ISO 129-1 (dimensions), ISO 5457 / ISO 7200 (A0 to A2 sheets, title block), ISO 5456-2 (first
angle), ISO 1101 / ISO 5459 (GD&T, datums), ISO 21920-1 (surface texture), ISO 6410-1 (threads), ISO 8826-1
(bearings), ISO 7573 / ISO 6433 (parts list, balloons) and ISO 2768-m / ISO 8015. Turned parts of the drive are
dimensioned from their axisymmetric profile in the model (every diameter, every axial level from the datum face,
fits from the feature notes) and hole patterns are found as equal circles on a pitch circle and called out with the
ISO 129-1 symbols. Datums, feature control frames and texture symbols were placed and every sheet delivered with
**AutoCAD MCP**; each requirement was measured on the delivered DXF. An overlap checker
([`drawings/overlap.py`](drawings/overlap.py)) takes the outline of every glyph and reports text on text and
lines through text; a declutter pass moves dimensions, leaders and labels to free space before delivery. Every sheet
is also rendered in blueprint style ([`drawings/blueprint.py`](drawings/blueprint.py)).

| Sheet | Content | Size, scale | Requirements measured | Critique errors / warnings | Overlaps |
|---|---|---|---|---|---|
| [WRH-001](drawings/WRH-001/WRH-001_sheet.pdf) | Cluster tool general arrangement: plan section at the slit, section A-A through PM2 down to the floor (frames, stands, feet, turbopump), pendulum valves in plan, dry pumps, load-lock angle valves and the fore-vacuum and roughing lines in plan and section, pressure gauges (process-module gauges on their reducers in plan, transfer-chamber and LL-A gauges in A-A), lid eye bolts in A-A, gas lines, parts list with balloons | A2, 1:10 | 5 / 5 pass | 0 / 6 | 0 |
| [WRH-002](drawings/WRH-002/WRH-002_sheet.pdf) | End-effector blade: front view, plan, sections B-B and C-C | A2, 1:1, 5:1 | 9 / 9 pass | 0 / 4 | 0 |
| [WRH-003](drawings/WRH-003/WRH-003_sheet.pdf) | Upper arm housing: view from below, section A-A, plan, section B-B, detail D | A2, 1:1, 2:1 | 5 / 5 pass | 0 / 6 | 0 |
| [WRH-004](drawings/WRH-004/WRH-004_sheet.pdf) | Forearm housing: section A-A, plan, section B-B, detail D | A2, 1:1, 2:1 | 5 / 5 pass | 0 / 10 | 0 |
| [WRH-005](drawings/WRH-005/WRH-005_sheet.pdf) | Transfer robot arm assembly: section A-A, plan, details C, D, E, parts list with balloons | A1, 1:2, 2:1 | 4 / 4 pass | 0 / 175 | 0 |
| [WRH-006](drawings/WRH-006/WRH-006_sheet.pdf) | Drive unit assembly: section A-A on the axis, section B-B through the carriage, view C, 58-item parts list with balloons | A0, 1:2 | 1 / 1 pass | 0 / 176 | 0 |
| [WRH-007](drawings/WRH-007/WRH-007_sheet.pdf) | Drive housing: section E-E, views F (above), H (below), G (cable window side) | A1, 1:2 | 3 / 3 pass | 0 / 4 | 0 |
| [WRH-008](drawings/WRH-008/WRH-008_sheet.pdf) | Bottom plate (screw support) and bearing cover: sections, view from below | A2, 1:1, 2:1 | 1 / 1 pass | 0 / 5 | 0 |
| [WRH-009](drawings/WRH-009/WRH-009_sheet.pdf) | Z carriage upper body: section E-E, views from above, below and the guide-block side | A1, 1:1 | 1 / 1 pass | 0 / 1 | 0 |
| [WRH-010](drawings/WRH-010/WRH-010_sheet.pdf) | Z carriage theta-1 bearing plate: section E-E, view from above | A2, 1:1 | 1 / 1 pass | 0 / 7 | 0 |
| [WRH-011](drawings/WRH-011/WRH-011_sheet.pdf) | Z carriage lower body and bearing cap: sections, views from above and below | A1, 1:1 | 1 / 1 pass | 0 / 1 | 0 |
| [WRH-012](drawings/WRH-012/WRH-012_sheet.pdf) | Theta-1 hollow shaft (17-4PH): section E-E, end views, fit zones | A2, 1:1 | 1 / 1 pass | 0 / 6 | 0 |
| [WRH-013](drawings/WRH-013/WRH-013_sheet.pdf) | Theta-2 shaft (17-4PH): view, end view, fit zones Z1-Z6 | A2, 1:1 | 1 / 1 pass | 0 / 1 | 0 |
| [WRH-014](drawings/WRH-014/WRH-014_sheet.pdf) | Hubs, spacers, end clamps, motor standoff (collective drawing, 1:1 / 2:1) | A1, 1:1, 2:1 | 2 / 2 pass | 0 / 13 | 0 |
| [WRH-015](drawings/WRH-015/WRH-015_sheet.pdf) | Magnetic-fluid seal pole pieces and magnet rings, tooth details 20:1 | A2, 2:1, 20:1 | 2 / 2 pass | 0 / 189 | 0 |
| [WRH-016](drawings/WRH-016/WRH-016_sheet.pdf) | Electronics box, lid and box standoff | A2, 1:1, 1:2, 2:1 | 1 / 1 pass | 0 / 3 | 0 |
| [WRH-017](drawings/WRH-017/WRH-017_sheet.pdf) | EFEM arrangement: enclosure, 3 load ports with FOUPs, track robot, fan filter unit, with the two load locks; plan B-B and section A-A | A2, 1:10 | 3 / 3 pass | 0 / 1 | 0 |
| [WRH-018](drawings/WRH-018/WRH-018_sheet.pdf) | Drive cable routing: gland, CAN and 24 V supply cables from the electronics box to the terminal box on the frame leg; plan B-B and view A | A1, 1:2 | 2 / 2 pass | 0 / 1 | 0 |

Line ends closer than 0.05 mm on paper (hidden-line removal gaps, 0.2-0.3 mm in the model at 1:10) are joined when the
sheets are written, which took WRH-001 from 41 to 6 warnings. The critique warnings left are line ends closer than 0.5 mm flagged as possible untrimmed corners: model geometry under
0.3 mm on paper (steps, fillets, the 0.2 mm bands, the 0.2 mm seal teeth) and the dimensions of enlarged details,
which the dimension style scales back to true size. They pull the MCP drafting score down; none of them marks missing
or wrong geometry. Not yet checked: company-specific rules (edge distances, drawing-number format beyond `WRH-nnn`).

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
python drawings/sheets.py
```

```bash
python drawings/drive_sheets.py
```

The GD&T / texture stamping and the delivery of the sheets run through AutoCAD MCP (`drawings/mcp_steps.py`
prints the batches); the full pipeline, with the controller board, is in [`cad/README.md`](cad/README.md).

## AI agent (YAI Singapore 2026/27)

`wafer_agent/` adds an AI agent that reads the notes people on shift type ("PM1 gets opened up in about 3 min") and
runs the single-arm robot by them. The AI reads, the planner drives, the rules check: Claude Opus 5.5 reads each note once, in any language,
writes it as orders and answers the writer in one line; a planner in plain code plans the whole lot by the orders and handles machine faults; seven
rules in plain code check every move. When a note fits no order, the model decides step by step. Everything below is simulation.

### Version 7, the demo version (2026-12-24)

| Note scenarios passed | Four languages, T1 to T40 | Requests of invented kinds, E1 to E12 | 104 known note scenarios |
|---|---|---|---|
| Planner alone, cannot read | 9 of 40 | 1 of 12 | 23 of 104 |
| Planner + keyword reader | 15 of 40 | 2 of 12 | 84 of 104 |
| Planner + keyword reader on an English translation | 28 of 40 | 2 of 12 | same notes |
| AI agent, version 7 | 40 of 40 in each of three runs | 12 of 12, step by step | 104 of 104 |

| Fault scenarios passed, no model call | Harder faults, C1 to C100 | Known faults, G1 to G100 |
|---|---|---|
| Smart rule | 74 | 84 |
| Planner and beams of version 6 | 75 | 99 |
| Version 7, counted run | 98 | 100 |
| Version 7 with the port sensors as they are now | 100 | 100 |

- T1 to T40 have ten scenarios each in English, Mandarin, Malay and Tamil. 12 scenarios are passed by version 7 only and none by the keyword reader on translated notes
  only (exact sign test, p = 0.00049). No native speaker has read the notes.
- E1 to E12 were invented by a separate AI session and fit no order. The model decides every move of these lots: 95 s of standing robot and US$0.34 per lot.
- The 104 known note scenarios are the sets of versions 5 and 6 (K, W, Q, H). The last 48 were run after the limit for live runs was raised from US$8 to US$9.60.
  All live runs of version 7 cost about US$8.61.
- 17 of C1 to C100 have a wafer that breaks in a chamber. The smart rule and version 6 pass none. Version 7 measures the rim of every wafer that leaves a chamber
  and passed 15 in the counted run.
- **Port sensors against the CAD model.** `cad/beam_sight.py` follows each sensor line through the solids. The counted runs had the two light beams where the line
  goes through the slit valve and the blade hides the back edge of the wafer. The beams were moved outside the blade (97 of 100 on C), and a height sensor in the
  lid was added on the centre line of each port (100 of 100). Six rim points now see every straight break above 4.3 % of the wafer. C1 to C100 were known when the
  sensors were changed, so the last row of the table is not a blind test. The move has a price: the beams see less of a theta-encoder drift from there, so with
  20 mdeg/min of drift the largest placement error in a lot is 1.43 mm instead of 1.02 mm (`results/v4/beam_layout.md`).
- Bad controllers in place of the planner: 3,000 runs with the harder faults, 0 collisions, 24,155 refused moves (`results/stress/hard.md`).
- **Over SECS/GEM.** `python -m wafer_gem agent --all` sends every note from the tool to a host as S6F11 and the AI's orders back as S2F41, on the emulator:
  108 lots, 996 messages, the same moves as the counted run in 95 of the 96 lots with orders. The link carries orders only, so E1 to E12 are not served over it
  (`results/gem_link/link.md`).
- **Break it yourself** (`docs/agent.html#break`): the Python code of version 7 runs in the visitor's browser (Pyodide 314.0.8 in `docs/vendor/`). No model is called.
- Version 7 met the rule that the test plan set before its runs (104 known note scenarios as version 6, at least 99 of G1 to G100, more of C1 to C100), so the
  recordings on the pages are version 7.

Plan, written before the runs, and result: `docs/v7-test-plan.md`. All numbers: `results/v4/compare7.md`. Limits: `docs/known-limits.md`.

### Version 6 (2026-12-23)

The first version where the AI only reads and a planner drives. It was the demo version until version 7 met its rule.

| Note scenarios passed | Third set, K | First set, W | Second set, Q | Badly typed, H |
|---|---|---|---|---|
| Smart rule, cannot read notes | 9 of 40 | 6 of 16 | 5 of 24 | 5 of 24 |
| Planner of version 6 + keyword reader, no AI | 27 of 40 | 14 of 16 | 19 of 24 | 18 of 24 |
| AI agent, version 6 | 40 of 40 | 16 of 16 | 24 of 24 | 24 of 24 |

On its 100 machine-fault scenarios, where no model is called, the planner with the light beams at the chamber ports passes 99 and the smart rule 84.
The badly typed set holds real maintenance records from [MaintIE](https://github.com/nlp-tlp/maintie) (MIT licence) between its notes.

With three deliberately bad controllers in place of the AI, 3,000 runs with faults had no collision (`results/stress/beams.md`). Without the safety code
the same kind of test gave 318 (`results/stress/stress.md`).

All numbers: `results/v4/compare6.md`. Test plan, written before the runs: `docs/v6-test-plan.md`. Versions 4 and 5: `results/v4/compare.md`,
`docs/v4-test-plan.md`.

- Pages, no login: start page `docs/index.html`, guided story `docs/agent.html#story`, You decide `docs/agent.html#play`, Break it yourself
  `docs/agent.html#break`, all recordings `docs/agent.html#replay`, results `docs/agent.html#results`, 3D showcase `docs/showcase.html`.
- Documents: `docs/project-intro.md` (one page), `docs/process-log.md` (YAI template), `docs/design-note.md`, `docs/project-details.md`,
  `docs/safety-and-versions.md`, `docs/known-limits.md`, `docs/ai-tools-used.md`, `docs/process-log-notes.md` (notes of every session).

```bash
python -m wafer_agent.live --note "60: keep PM2 empty please"   # your own note, live; needs `ant auth login` or ANTHROPIC_API_KEY
python -m wafer_agent.v4 run notes7 v7 --k 1 --replay   # replay a recorded test run of version 7 on the notes in four languages, no API call
python -m wafer_agent.v4 run notes3 v6 --k 1      # the same for version 6 on its note set
python -m wafer_gem agent --all                   # notes and orders over SECS/GEM on the emulator, recorded answers, about a minute
python -m wafer_agent.beam_layout                 # the fault sets with the port sensors in their three steps, no API call
python -m wafer_agent.v4 summary                  # tables and plots in results/v4/
python -m wafer_agent.v4 recordings               # recordings for the replay page, no API call
python -m wafer_agent.play                        # rounds of the You decide tab, no API call
python -m wafer_agent.stress run                  # stress test, about a minute, no API call
python -m wafer_agent.stress beams                # the same with the rules of version 6
python -m wafer_agent.stress hard                 # the same with the harder faults and the rules of version 7
python -m wafer_agent.build_demo                  # rebuild docs/agent.html and docs/agent_runs.js
node tools/presentation/capture_start.js cards    # pictures on the cards of the start page (Playwright, Google Chrome)
python tools/build_start.py                       # rebuild the start page
node tools/presentation/capture_start.js preview  # docs/preview.jpg, the picture shown with a link to the start page
python tools/presentation/make_showcase.py        # data of the 3D showcase from the recorded runs of version 7
python tools/showcase/build_showcase.py           # rebuild the 3D showcase
python tools/showcase/verify.py                   # all tests, four files at a time, about 90 s
python tools/video/make_video.py                  # judge video from the recorded runs (Playwright, ffmpeg, a local voice model)
```

Versions 1 to 3 and their results: `results/results.md`, `results/trials.md`, `results/versions/compare.md`.
Presentation assets: `presentation-assets/` (built by `tools/presentation/`).

## Run it

Open the simulator: double-click `docs/sim.html` (no server, no install). Tabs:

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
| Throughput | discrete-event model of robot visits (rotate, slit valve, extend, Z, retract), backward dispatching (single-arm), PM swap (dual-arm), a new wafer to the free PM nearest its load lock (LL-A fills PM1, PM2, PM3, LL-B the mirror PM3, PM2, PM1), load-lock vent/exchange/pump, parallel or serial flow | WPH, utilisation, waits, bottleneck |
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

The board parts were checked against their datasheets: ST DS12288 Rev 6 (STM32G474), TI SLES242H (DRV8412),
SLLSEQ7F (TCAN332G), SNVSBD7B (LMR36510), Diodes DS19002 (SMBJ clamp voltages) and Renishaw L-9517-9665-01-B
(BiSS C timing and cable length).

Measure first on real hardware: the pad friction coefficient on wafers in vacuum (every slip margin scales
with it), the arm-blade natural frequency and damping (tap test), and the AWC sensor latency and jitter.

Left out: wafer spin relative to the blade (reported only as a pad utilisation), Z acceleration on the normal
force, motor and drive dynamics and joint compliance (the arm FE treats the joints as rigid), frog-leg
kinematics, MuJoCo dynamics, EFEM and a second robot, optimal scheduling.

## Repository layout

| Folder | What it holds | Open first |
|---|---|---|
| `wafer_sim/` | Core of the project: the Python reference models (kinematics, S-curve trajectory, slip, cluster-tool throughput, dynamics) and `data/params.json`, the one parameter table with sources | `wafer_sim/params.py` |
| `cad/` | 3D design: the FreeCAD model of the cell, robot and drive unit (`WaferRobotCell.FCStd`), the design table `design.py`, the solids `geometry.py` and `drive.py`, STEP files in `step/`, web meshes, BOM, mass properties, `checks.json`, FE studies in `fe/` | `cad/WaferRobotCell.FCStd`, `cad/README.md` |
| `drawings/` | 2D CAD: the ISO sheets WRH-001 to WRH-018 and WRH-E02 to WRH-E04, one folder per sheet with DXF, PDF, PNG, blueprint render, acceptance and overlap reports; sheet scripts beside them | `drawings/WRH-001/WRH-001_sheet.pdf` |
| `pcb/` | PCB: the axis controller board WRH-E01. Netlist in code, KiCad 7 schematic and routed six-layer board in `wrh-e01/`, DRC, Gerbers, drill files, BOM and pick-and-place in `wrh-e01/fab/` | `pcb/wrh-e01/wrh-e01.kicad_pcb` |
| `web/`, `docs/` | Published pages: sources in `web/`, built pages in `docs/` (start page `index.html` with the video `story.mp4`, simulator `sim.html`, agent demo `agent.html` with most recordings in `agent_runs.js`, showcase `showcase.html`), demo video of the simulator | `docs/index.html` |
| `sim/` | Provisional physics-sim lab: the simulator plus an Electronics tab (DC IR drop on the routed board) and a beam cross-check of the FE case | `sim/lab.html` |
| `studies/`, `report/` | Batch studies (`run_all.py`), the technical report and its figures | `report/report.pdf` |
| `wafer_gem/` | SECS/GEM virtual tool: GEM model and fault rules, secsgem adapter, host service with SQLite log, desktop host console | `python -m wafer_gem demo` |
| `rig/` | Pad friction rig: tilting-plane procedure and analysis script | `rig/pad_friction/PROCEDURE.md` |
| `tests/` | pytest suite and the golden cases shared with the web page | |
| `tools/` | `record_demo.js` (video and GIF) | |

