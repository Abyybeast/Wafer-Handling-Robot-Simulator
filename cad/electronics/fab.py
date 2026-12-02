#!/usr/bin/env python3
"""Fabrication and assembly outputs of the routed board with kicad-cli (KiCad 7):
Gerber X2 (copper, mask, paste, silkscreen, outline), Excellon drill files with a drill map, component positions,
STEP model with the KiCad 3D library parts, schematic PDF (standard and blueprint theme), BOM (KiCad XML) and a CSV BOM.

Run:  python3 cad/electronics/fab.py   -> cad/electronics/wrh-e01/fab/
"""
from __future__ import annotations

import csv
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = HERE / "wrh-e01"
FAB = B / "fab"
PCB = B / "wrh-e01.kicad_pcb"
SCH = B / "wrh-e01.kicad_sch"
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"


def run(*args):
    r = subprocess.run(["kicad-cli", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"kicad-cli {' '.join(args[:3])} failed: {r.stderr[-800:]}")
    return r.stdout


def main():
    FAB.mkdir(exist_ok=True)
    (FAB / "gerbers").mkdir(exist_ok=True)
    run("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", str(FAB / "gerbers") + "/", str(PCB))
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
        "-o", str(FAB / "gerbers") + "/", str(PCB))
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", str(FAB / "wrh-e01-pos.csv"), str(PCB))
    try:
        run("pcb", "export", "step", "--subst-models", "-f", "-o", str(FAB / "wrh-e01.step"), str(PCB))
    except SystemExit as e:                       # 3D library missing: board only
        print("STEP with models failed, board only:", e)
        run("pcb", "export", "step", "--board-only", "-f", "-o", str(FAB / "wrh-e01.step"), str(PCB))
    run("sch", "export", "pdf", "-o", str(B / "wrh-e01.pdf"), str(SCH))
    run("sch", "export", "pdf", "-t", "blueprint", "-o", str(B / "wrh-e01_blueprint.pdf"), str(SCH))
    run("sch", "export", "python-bom", "-o", str(FAB / "wrh-e01-bom.xml"), str(SCH))
    root = ET.parse(FAB / "wrh-e01-bom.xml").getroot()
    groups = {}
    for c in root.iter("comp"):
        ref = c.get("ref")
        val = c.findtext("value") or ""
        fp = c.findtext("footprint") or ""
        mpn = next((f.text for f in c.iter("field") if f.get("name") == "MPN"), "") or ""
        groups.setdefault((val, fp, mpn), []).append(ref)
    with open(FAB / "wrh-e01-bom.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Qty", "References", "Value", "Footprint", "MPN"])
        for (val, fp, mpn), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            w.writerow([len(refs), " ".join(sorted(refs, key=lambda r: (r.rstrip("0123456789"), int("0" + r[len(r.rstrip("0123456789")):])))), val, fp, mpn])
    print("fab outputs in", FAB, ":", sorted(p.name for p in FAB.rglob("*") if p.is_file())[:40])


if __name__ == "__main__":
    main()
