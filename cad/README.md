# CAD, finite elements and drawings

Everything here is generated from [`design.py`](design.py), the design table of the cell: one row per dimension
with its source (standard, datasheet, vendor, patent, design choice with the reason, or derived with the formula).

## Tools

FreeCAD 1.0, gmsh 4.15 and CalculiX 2.24 from conda-forge (Ubuntu 24.04 has no FreeCAD package):

```bash
micromamba create -y -p /opt/freecad -c conda-forge freecad=1.0 calculix gmsh python=3.11
```

The scripts call `/opt/freecad/bin/freecadcmd`, `/opt/freecad/bin/gmsh` and `/opt/freecad/bin/ccx`
(override with the `GMSH` and `CCX` environment variables).

## Pipeline

| Step | Command | Output |
|---|---|---|
| 3D model | `freecadcmd cad/build_model.py` | `WaferRobotCell.FCStd`, `step/*.step`, `mesh/parts.json`, `mass_properties.json`, `checks.json` |
| Projections | `freecadcmd cad/make_projections.py` | `proj/*.dxf` (plan section at z = 125, section A-A, part views) |
| FE | `python cad/fe/fe.py` then `python cad/fe/plot_fe.py` | `fe/results.json`, report figures 11 and 12 |
| Drawing bases | `python cad/drawings/make_base.py` | `drawings/src/WRH-00x_base.dxf` |
| Drawings | AutoCAD MCP (headless ezdxf): dimensions, notes, A2 layout, viewport, ISO 7200 title block, declutter, critique, `drawing_deliver` with the requirement sets | `drawings/WRH-00x/` (DXF, PDF of model space, PNG, `acceptance.json`, `manifest.json`) |
| Sheet plots | `python cad/drawings/plot_sheets.py` | `drawings/WRH-00x/WRH-00x_sheet.pdf/.png` (the A2 sheet with frame and title block) |

## Checks

- `checks.json`: boolean interference of the moving parts with the chambers, valves, chucks, pins and cassettes over
  212 poses (rotation at the retracted radius every 10 deg at Z low and high; extension into every station every
  40 mm with and without a wafer), and the clearances that remain.
- `fe/results.json`: verification of the solver chain on an alumina cantilever against Euler-Bernoulli (deflection
  and first mode) at three mesh sizes, then the blade (three load cases, three meshes) and the arm (two meshes).
  The blade peak stress sits at the clamp edge, a fixed-boundary singularity, so it grows with refinement;
  displacements and frequencies converge.
- `drawings/WRH-00x/acceptance.json`: every requirement (station radius, chuck and bore diameters, slit opening,
  transfer plane, blade and link dimensions) measured on the delivered DXF, not on the dimension text.

## Not in the model

Fasteners, belts and pulleys inside the link housings, bearings, the drive motors and magnetic couplings, the
slit-valve gate mechanism, the EFEM. The arm FE treats the joints as rigid, so its frequencies are upper bounds.
