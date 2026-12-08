# Handoff: continuing the FreeCAD design on a local machine

State on 2026-12-03, branch `claude/tender-gates-grjttd`. Read `CLAUDE.md` first (conventions, toolchain, order of
work, checks), then `cad/README.md` (model, pipeline, drawing set).

## Where the model stands

- `cad/WaferRobotCell.FCStd`: 491 parts, 200 of them in the robot. Built by `cad/build_model.py` from the design table
  `cad/design.py` (every dimension with its source) and the solids in `cad/geometry.py` and `cad/drive.py`.
- `cad/checks.json`: 491 valid shapes; 0 interferences among 2003 touching part pairs (203 screw-in-thread overlaps
  excluded as thread engagement); 0 collisions over 212 working poses; drive unit 9 cases, 0 interferences.
- Added in the last pass, so the cell no longer floats in space:
  - welded support frame under the transfer chamber and a four-leg stand under each module, EN 10219-2 SHS
    80 × 80 × 4, S235JRH (344 kg with the feet and the gas-box stand), on 29 M16 levelling feet; floor 900 mm below the transfer-chamber floor;
  - four turbopumps on ISO 1609 DN100 ISO-K ports (one under the transfer chamber, one under each process module);
  - a VAT series 653 DN100 ISO-F pendulum control valve between each process module and its turbopump (item 1 of
    the list below, done): pump weld neck 80 -> 120 mm, the stands' -y legs moved from y = -150 to -60; valve 32 mm
    under the chuck stem, 15.9 mm off the stand, actuator 11.8 mm off the pump (`checks.json`,
    `pm_pumping_line_clearance`);
  - fore-vacuum and load-lock roughing (item 2 of the list below, done): an Edwards nXR30i dry pump in the gap at
    342 deg backs the four turbopumps through a DN25 header at z = -525 under the process modules and DN16 branches;
    an Edwards nXR90i in the gap at 198 deg roughs both load locks through a pneumatic DN40 angle valve under each and
    a DN40 line at z = -470. The load-lock KF40 port moved from x_s = r_st + 120 to r_st + 100 so the valve clears the
    stand leg (12 mm). Smallest gaps: valve to stand 12 mm, roughing line to the elevator bellows housing 22 mm, TC
    branch to the TC frame leg 27 mm (`checks.json`, `roughing_clearance_mm`). Pump-down of one load lock to 1 hPa
    is about 22.6 s with this pump, against 16 s in the throughput model (`design.py`, `ll_pumpdown`); the simulator
    value is not changed;
  - pressure gauges (item 3 of the list below, done): a Pfeiffer PKR 361 full-range gauge and an INFICON CDG045D
    capacitance gauge on the transfer-chamber lid ports, a CDG045D on each process module's KF40 side port through
    a DN 40 / DN 16 reducer (the pressure the pendulum valve regulates on), and an MKS 901P on a new KF16 port in
    each load lock's +y side wall. Smallest gaps: process-module gauge to its chamber 40 mm, load-lock gauge to the
    lid 97 mm (`checks.json`, `gauge_clearance_mm`). The process modules still have no high-vacuum gauge (one port);
  - hoist points on the lids (item 4 of the list below, done): three DIN 580 - M8 - A4 eye bolts at 120 deg on the
    transfer-chamber lid (50.8 kg as lifted) and on each process-module lid (23.2 kg with the showerhead); both lids
    are over the NIOSH hand-lift limit for their width (14.0 and 20.5 kg). Leg tension at a 45 deg sling at most
    243 N, 0.35 of the bolt's 700 N rating; the TC sling legs pass the CDG045D by 60.5 mm (`checks.json`,
    `lid_lifting`);
  - five viewports (BF33 glass Ø120 × 10, clamp ring, 6 × M5): in the load-lock lids and in the process-module walls;
  - top and bottom flange bands on the process-module walls.
- Colours and visibility are written by `cad/style_model.py`, which runs in the FreeCAD GUI. FreeCAD 1.0 does not
  read a hand-written `GuiDocument.xml`; the earlier files opened with every part hidden or grey. Run it after every
  `build_model.py`.
- Credits: every credit field carries `design.AUTHOR` (Afif Cahya Kautsar). That covers the title-block Created by,
  Legal owner and Approved by, the DXF `$LASTSAVEDBY`, the Author metadata of the sheet and blueprint PDF/PNG, FreeCAD
  CreatedBy, the STEP FILE_NAME author, the KiCad title-block company, and the report author. Not yet regenerated:
  `pcb/wrh-e01/wrh-e01.pdf` and `wrh-e01_blueprint.pdf` still print the old company until `fab.py` runs
  under KiCad 7. The company field was set by hand in the `.kicad_sch` and the netlist and BOM XML, because
  `gen_sch.py` writes new UUIDs on every run. The `drawing.pdf` that `drawing_deliver` writes has no Author: its sha256
  is in `manifest.json`, so it is not patched afterwards.

## Estimates still in the model (replace with vendor data when you have it)

| Item | Now | What to get |
|---|---|---|
| Turbopump envelope | Ø140 × 150 body, 120 × 120 × 50 drive box, KF16 outlet (`design.py`: `turbo_d`, `turbo_h`, `turbo_drive`, all estimates) | the vendor STEP or dimensioned drawing of the chosen 300 l/s class pump with DN100 ISO-K inlet (for example Pfeiffer HiPace 300, Edwards nEXT300, Leybold TURBOVAC 350i). The vendor sites were blocked from the cloud session. |
| Pendulum valve outline | face to face 70, body 95 / 198.6 / 163 / 98 about the bore, actuator 158.2 deep and the 8 × M8 ISO-F holes are from VAT drawing 1280175 rev A; the pocket arc (R100 at 98.6) and the corner outline of body and actuator are scaled from that drawing (`pv_pocket`, `pv_actuator`, estimates) | the VAT STEP of the chosen valve (for example 65340-PAGH) |
| Dry pump envelopes | A, B, C, D, width, height and inlet face from the Edwards nXRi brochure; feet, front connector and rear fittings scaled from its drawing (`rp_detail`, estimate) | the Edwards outline drawing of nXR30i and nXR90i |
| Load-lock angle valve | Pfeiffer ESV-S04100 (manual) A 65, B 150, C 38, D 76, 1.2 kg; the pneumatic ESVP actuator is taken inside B + C and D, and the housing outline is scaled (`llr_valve`, `llr_valve_outline`, estimates) | the ESVP-S04100 dimensional drawing |
| ISO-KF collar thickness | KF16 6, KF25 8, KF40 8 (`kf_collar`, estimate) | the ISO 2861 / DIN 28403 flange table |
| Gauge details | body sizes and flange-to-body heights of the PKR 361, CDG045D and MKS 901P from the vendor drawings; necks, connector blocks and the reducer outline between its collars scaled from those drawings (`g_fr_detail`, `g_cdg_detail`, `g_ll_detail`, `g_red_outline`, estimates); CDG045D mass 0.87 kg, the lowest of the datasheet range 870 ... 942 g (`g_cdg_mass`) | the vendor STEP files of the three gauges and the reducer |
| Floor height | 900 mm below the transfer-chamber floor (design choice, leaves 264 mm under the drive) | the wafer-handling height of the EFEM you dock to (SEMI E15.1 load ports hand off at 900 mm above the floor), then move `floor_z` |

## What the FreeCAD model does not have yet

In order of what a reviewer would notice first:

1. ~~A gate or throttle valve between each process module and its turbopump~~: done, VAT series 653 DN100 pendulum
   valve; WRH-001 shows it (item 21) and is delivered again: requirements 5 / 5, critique 0 errors / 33 warnings,
   0 overlaps.
2. ~~Fore-vacuum lines from the KF16 outlets to a roughing pump, and the roughing line of the load locks~~: done,
   Edwards nXR30i backing pump and nXR90i load-lock pump with welded DN16 / DN25 / DN40 lines; WRH-001 shows them
   (items 22-24) and is delivered again: requirements 5 / 5, critique 0 errors / 34 warnings, 0 overlaps.
3. ~~Pressure gauges on the free ISO-KF ports~~: done, PKR 361, CDG045D and MKS 901P; WRH-001 shows them (items
   25-26) and is delivered again: requirements 5 / 5, critique 0 errors / 34 warnings, 0 overlaps.
4. ~~Lid hinges or a hoist point on the process-module lids and the transfer-chamber lid~~: done, three DIN 580
   M8 eye bolts per lid in blind M8 holes; WRH-001 shows them (item 27) and is delivered again: requirements 5 / 5,
   critique 0 errors / 34 warnings, 0 overlaps.
5. ~~Gas lines to the process-module lid inlets, and the gas box~~: done, one 316L tube 6.35 × 0.89 per module with a
   VCR female nut on an INFICON 211-362 KF16 / VCR adaptor, run at z = 480 to an estimated 620 × 300 × 500 gas box on
   its own stand beside the PM2 viewport (lines 722 / 1044 / 1441 mm; the PM3 run of 1299 mm has one Stauff PP twin
   clamp on a post bolted to the PM2 lid at mid-run, longest free run 650 mm against the 914 mm spacing); WRH-001 shows them (item 28, note 10) and is delivered again: requirements
   5 / 5, critique 0 errors / 42 warnings, 0 overlaps.
6. ~~An EFEM in front of the load-lock doors~~: done as envelopes, 2 mm sheet enclosure on the two door planes, three
   TDK TAS300 load ports with Entegris A300 FOUPs, a Tazmo MTE-D class robot on a 1500 mm track (wrist reach 457.5 of
   480 mm, stroke 1152 of 1200 mm), fan filter unit; new sheet WRH-017: requirements 3 / 3, critique 0 errors /
   1 warning, 0 overlaps. WRH-001 carries note 11 and is delivered again: 5 / 5, 0 errors / 42 warnings, 0 overlaps.
   The robot reach 480 mm is from the Tazmo product page (base axis to wrist axis, end effector excluded). The
   hinged load-lock doors are replaced by powered L-motion doors (VAT series 07.0 class gate, 1.0 s open / close;
   actuator envelope estimated), with the open gate, actuator and robot-in-lock clearances in `checks.json`
   (`efem.powered_door`). Still open: SEMI E47.1 / E15.1 for the FOUP wafer position (sold by SEMI, not read).
7. ~~Cable routing from the drive's electronics box~~: done, 24 V supply (LAPP OLFLEX CLASSIC 110 3 G 0.75) and CAN
   (LAPP UNITRONIC BUS CAN) through one SKINTOP M20 gland with a 2 x 6 insert, laid fixed to an estimated terminal box
   on the TC frame leg at 54 deg: 278 / 292 mm, 76 mV supply drop at 5 A, bends R46; new sheet WRH-018: requirements
   2 / 2, critique 0 errors / 1 warning, 0 overlaps. The gauge and valve cables of the cell (7 gauges, 3 pendulum
   valves, 2 angle valves) run in LAPP UNITRONIC LiYCY 8 x 0.25 (D 7.1, bends 45 mm) to estimated junction boxes (`checks.json`,
   `signal_cables`).

Each new part follows the same steps: a row in `cad/design.py` with its source, the solid in `cad/geometry.py`
(return a record with id, name, group, material, shape and, for a standard part, its standard string), a group in
`STATIC_GROUPS` of `cad/build_model.py` if it is new, then the order of work in `CLAUDE.md`.

## Setup on Windows

```bash
git clone -b claude/tender-gates-grjttd https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator "D:\Wafer Handling"
```

1. Python 3.11+: `pip install -r requirements.txt`, then `python -m pytest` (100 tests).
2. FreeCAD 1.0 from freecad.org (a per-user install goes to `%LOCALAPPDATA%\Programs\FreeCAD 1.0\bin`, not
   `C:\Program Files`). From the repository root:
   - model: `"C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe" -c "exec(open('cad/build_model.py').read())"`
     (about 9 minutes);
   - colours: `"C:\Program Files\FreeCAD 1.0\bin\freecad.exe" cad\style_model.py` (closes itself; set
     `STYLE_NO_QUIT=1` to keep it open and look at the model);
   - projections for the drawings: `freecadcmd.exe -c "exec(open('cad/make_projections.py').read())"`.
3. gmsh 4.15 and CalculiX 2.24 for `cad/fe/fe.py`; set `GMSH` and `CCX` to their executables.
4. KiCad: under WSL2 Ubuntu 24.04, `sudo apt install kicad` gives 7.0.11, which the scripts in `pcb`
   were written for. Freerouting 1.9.0 jar with Java 17+, path in `FREEROUTING_JAR`.
5. AutoCAD MCP Pro plugin in Claude Code for the GD&T stamping and sheet delivery (`cad_batch`, `drawing_deliver`).
6. Node 18+ and Playwright with Chromium for `web/check.mjs`.

## Pitfalls met so far

- `Shape.translate()` and `Shape.rotate()` move the shape in place. The helpers `mv`, `rotz` and `to_x` in
  `geometry.py` copy first; use them.
- A chamfer or fillet must take its edges from the same solid it is applied to; select edges by position
  (for example `e.BoundBox.ZMax == z`) after the solid is built.
- In the FreeCAD GUI, `import PartGui` before opening the document, and filter on `TypeId == "Part::Feature"`:
  `App::Part` containers also carry a `Material` property.
- A GUI script that raises keeps FreeCAD open; end scripts with `os._exit(0)`.
- Drawings must keep 0 overlaps (`python drawings/overlap.py WRH-001 --src delivered`) and pass their
  requirements in `acceptance.json` after any geometry change shown on them.
- On Windows ezdxf does not find the ISO 3098 font the sheets name (`osifont.ttf`) and falls back to a wider font,
  which gives false overlap findings (7 on the committed WRH-001). Copy FreeCAD's
  `Mod/TechDraw/Resources/fonts/osifont-lgpl3fe.ttf` to a folder as `osifont.ttf`, list that folder in
  `support_dirs` of an `ezdxf.ini` named by `EZDXF_CONFIG_FILE`, rebuild the ezdxf font cache, and set
  `PYTHONIOENCODING=utf-8` (the report prints ⌀).
- On Windows with AutoCAD installed the AutoCAD MCP plugin drives AutoCAD over COM. Its DXF export writes
  group 42 = -1 into every dimension (11 extra `dim_group42_stale` warnings) and its `drawing_deliver` crashed
  AutoCAD (RPC server unavailable). The sheets were stamped and delivered with the headless backend: start the
  plugin's server with `AUTOCAD_MCP_BACKEND=ezdxf` (same tools, same results as the cloud runs).
- `freecadcmd -c` on Windows shows no `print` output; redirect `sys.stdout` to a file inside the `-c` string.

## Message to paste into Claude Code

```text
Lanjutkan desain FreeCAD proyek ini. Baca dulu CLAUDE.md, HANDOFF.md dan cad/README.md.
Kerjakan daftar "What the FreeCAD model does not have yet" di HANDOFF.md, mulai dari nomor 1
(gate/throttle valve antara process module dan turbopump). Setiap dimensi baru masuk ke cad/design.py
dengan sumbernya (standar, datasheet, katalog vendor, atau design choice dengan alasan); estimasi diberi label
estimate. Setelah setiap perubahan geometri: jalankan cad/build_model.py, cek cad/checks.json (0 interference,
semua shape valid), jalankan cad/style_model.py, lalu cad/make_projections.py dan pipeline gambar untuk sheet yang
menampilkan part itu (overlap 0, requirements pass). Semua file dalam bahasa Inggris, bicara denganku dalam bahasa
Indonesia. Commit per langkah dengan angka yang membuktikannya.

(English: Continue the FreeCAD design of this project. Read CLAUDE.md, HANDOFF.md and cad/README.md first. Work
through "What the FreeCAD model does not have yet" in HANDOFF.md, starting with item 1. Every new dimension goes
into cad/design.py with its source; label estimates. After each geometry change run build_model.py, check
checks.json, run style_model.py, then make_projections.py and the drawing pipeline for the sheets that show the
part. Files in English, talk to me in Indonesian. Commit each step with the numbers that prove it.)
```
