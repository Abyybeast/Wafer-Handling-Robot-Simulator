# Wafer Handling Robot Simulator

A 300 mm vacuum cluster tool (pentagonal transfer chamber, 3 process modules, 2 load locks) with a 2-link SCARA-type
transfer robot. The repository holds the Python reference models, an interactive MATLAB-style web simulator, a FreeCAD
model of the cell, robot and drive unit, CalculiX FE studies, ISO drawings, and a KiCad axis controller board.
`README.md` has the results and the data sources. `cad/README.md` has the CAD, FE and drawing pipeline, step by step.

## Conventions

- Everything written to files is in English: code, comments, plots, drawings, reports, the web page. Talk to the user in
  Indonesian.
- Interactive simulators look like MATLAB (figure windows, axes with grids, toolstrip-style controls). Control
  consoles (the SECS/GEM host console in `wafer_gem/console/`) are PySide6 desktop apps in product style: light warm
  cards, one orange accent, Helvetica/Arial, the FreeCAD model in the centre, and no text over the model.
- Do not invent data. Every dimension in `cad/design.py` carries its source: a standard, a datasheet, a vendor
  catalogue, a patent, a design choice with its reason, or a derivation with its formula. A new dimension gets a row
  there first. Label estimates as estimates.
- Drawings follow ISO: 128 (lines, views, sections), 129-1 (dimensions), 3098 (lettering), 5456-2 (first angle),
  5457 / 7200 (sheet and title block), 1101 / 5459 (GD&T, datums), 2768 and 8015 (general tolerances),
  21920-1 (surface texture), 6410-1 (threads). They must have zero text or graphic overlaps:
  `python drawings/overlap.py <id> --src delivered` must report 0 findings. Each sheet also has a blueprint
  render (white on Prussian blue).
- Prose in README, reports and drawing notes is plain and specific: numbers, names and mechanisms, no filler.

## Toolchain

| Tool | Version used | Used for |
|---|---|---|
| Python | 3.11+ with `pip install -r requirements.txt` | models, tests, studies, drawings (ezdxf) |
| FreeCAD | 1.0 (`freecadcmd`) | `cad/build_model.py`, `cad/make_projections.py`, web meshes |
| gmsh, CalculiX | 4.15, 2.24 (env `GMSH`, `CCX`) | `cad/fe/fe.py` |
| KiCad | 7.0.11, Python `pcbnew` | `pcb/*.py` (not tested on KiCad 8/9; the pcbnew API changed there) |
| Freerouting | 1.9.0 jar, Java 17+ (env `FREEROUTING_JAR`) | signal routing in `pcb/freeroute.py` |
| AutoCAD MCP Pro | plugin (`cad_batch`, `drawing_deliver`) | GD&T stamping and delivery of the sheets (`acceptance.json`) |
| Node + Playwright | Chromium | `web/check.mjs` (JS vs Python parity), `tools/record_demo.js` |

On Windows, FreeCAD runs natively:

```bash
"C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe" -c "exec(open('cad/build_model.py').read())"
```

Run that from the repository root. Run the KiCad scripts under WSL2 Ubuntu 24.04 (`sudo apt install kicad` gives
7.0.11), or set `KICAD_PY` to KiCad's own `python.exe` and expect API differences.

## Order of work after a geometry change

1. Edit `cad/design.py` (dimension and source) and `cad/geometry.py` or `cad/drive.py` (solids).
2. `freecadcmd cad/build_model.py`, then read `cad/checks.json`: every shape valid, no interference over the 212
   working poses, clearances as listed. Then `freecad cad/style_model.py` (GUI, `xvfb-run -a` on Linux) to write the
   colours and visibility into the FCStd; without it every part opens hidden in FreeCAD 1.0.
3. `freecadcmd cad/make_projections.py`, then the sheet pipeline in `cad/README.md` for every sheet that shows the part.
4. `python cad/fe/fe.py` if the arm, forearm or blade changed.
5. `python -m pytest`, `python studies/run_all.py`, `python studies/make_report.py`, `python web/build.py`.

## Checks before calling anything done

- `python -m pytest` passes (132 tests on 2026-12-11).
- `cad/checks.json`: no interference, all shapes valid.
- Every delivered sheet: requirements pass in `acceptance.json`, 0 critique errors, 0 overlaps.
- Board: `pcb/wrh-e01/drc.json` shows 0 violations and 0 unconnected.

## Git

Work on a branch. Commit messages say what changed and why, with the numbers that prove it (DRC counts, test counts,
overlap counts).
