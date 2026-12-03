#!/bin/bash
# Promote a routed board to the release copy and rebuild everything that depends on it:
# DRC, fabrication files, schematic check, board geometry for the web page, the PCB drawings WRH-E02..E04
# and their overlap check.
#
# Run:  bash cad/electronics/finalize_board.sh -fr13k
#   KICAD_PY  Python with pcbnew (Linux: /usr/bin/python3; Windows: KiCad's bin/python.exe)
#   PY        Python with numpy, matplotlib and ezdxf (for fab, schematic check and drawings)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
KICAD_PY=${KICAD_PY:-/usr/bin/python3}
PY=${PY:-python3}
TAG=${1:?usage: finalize_board.sh <route tag, e.g. -fr13k>}
cd "$HERE"
cp "wrh-e01/wrh-e01$TAG.kicad_pcb" wrh-e01/wrh-e01.kicad_pcb
cp "wrh-e01/route_report$TAG.json" wrh-e01/route_report.json
"$KICAD_PY" drc.py | tail -1
"$PY" fab.py | tail -1
"$PY" sch_check.py wrh-e01/wrh-e01.pdf | head -1
"$KICAD_PY" export_geom.py | tail -1
cd ../drawings
"$PY" pcb_sheets.py | tail -4
for s in WRH-E02 WRH-E03 WRH-E04; do "$PY" overlap.py "$s" --src base | grep findings; done
