"""Provisional physics-sim lab: one page with the tabs Interactive, 3D study, Electronics and Report.

It reuses the checked simulator (web/*.js, the JS port verified against wafer_sim by web/check.mjs) and adds
  - Electronics: the routed board pcb/wrh-e01/wrh-e01.kicad_pcb drawn layer by layer, with a DC IR-drop study on
    the track network of any net (sim/electronics.js);
  - 3D study: an in-page beam cross-check of the CalculiX verification case next to the FE results (sim/study3d.js).
Usage: python sim/build.py   -> sim/lab.html
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "sim"
PCB = ROOT / "pcb" / "wrh-e01" / "wrh-e01.kicad_pcb"
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "cad"))
import build as webbuild  # noqa: E402  (web/build.py)
import design  # noqa: E402

CU_LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
# finished copper per layer, drawing WRH-E02 note 3 and stack table (drawings/pcb_sheets.py): outer 70 um, inner 35 um
CU_UM = {"F.Cu": 70.0, "In1.Cu": 35.0, "In2.Cu": 35.0, "In3.Cu": 35.0, "In4.Cu": 35.0, "B.Cu": 70.0}


def blocks(text, head):
    """Top-level s-expression blocks that start with '(' + head, by bracket matching."""
    out, i = [], 0
    while True:
        i = text.find("(" + head + " ", i)
        if i < 0:
            return out
        depth, j = 0, i
        while True:
            c = text[j]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            elif c == '"':
                j = text.find('"', j + 1)
            j += 1
        out.append(text[i:j + 1])
        i = j + 1


def board():
    t = PCB.read_text(encoding="utf-8")
    nets = {int(n): name for n, name in re.findall(r'\(net (\d+) "([^"]*)"\)', t)}
    L = {n: i for i, n in enumerate(CU_LAYERS)}
    segs = [[float(a), float(b), float(c), float(d), float(w), L[lay], int(n)]
            for a, b, c, d, w, lay, n in re.findall(
                r'\(segment\s+(?:locked\s+)?\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\)\s+\(width ([\d.]+)\)\s+\(layer "([^"]+)"\)\s+\(net (\d+)\)', t)]
    vias = [[float(x), float(y), float(s), float(dr), L[l0], L[l1], int(n)]
            for x, y, s, dr, l0, l1, n in re.findall(
                r'\(via\s+(?:\w+\s+)*\(at ([-\d.]+) ([-\d.]+)\)\s+\(size ([\d.]+)\)\s+\(drill ([\d.]+)\)\s+\(layers "([^"]+)" "([^"]+)"\)[^\n]*?\(net (\d+)\)', t)]
    pads, parts = [], []
    for fp in blocks(t, "footprint"):
        m = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', fp)
        fx, fy, rot = float(m.group(1)), float(m.group(2)), math.radians(float(m.group(3) or 0.0))
        ref = re.search(r'\(fp_text reference "([^"]+)"', fp).group(1)
        val = re.search(r'\(fp_text value "([^"]*)"', fp).group(1)
        parts.append([ref, val, fx, fy])
        for pd in blocks(fp, "pad"):
            pm = re.match(r'\(pad "([^"]*)" (\w+) (\w+)\s+\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)\s+\(size ([\d.]+) ([\d.]+)\)', pd)
            nm = re.search(r'\(net (\d+) "', pd)
            lm = re.search(r'\(layers ([^)]*)\)', pd)
            if not pm or not nm or not lm:
                continue
            px, py = float(pm.group(4)), float(pm.group(5))
            x = fx + px * math.cos(rot) + py * math.sin(rot)          # KiCad: y down, angle counter-clockwise on screen
            y = fy - px * math.sin(rot) + py * math.cos(rot)
            prot = math.radians(float(pm.group(6) or 0.0))
            sx, sy = float(pm.group(7)), float(pm.group(8))
            if abs(math.sin(prot)) > 0.7:                             # pad angle is absolute in the board file
                sx, sy = sy, sx
            lays = lm.group(1).replace('"', "").split()
            mask = sum(1 << i for i, n in enumerate(CU_LAYERS) if n in lays or "*.Cu" in lays)
            if mask:
                pads.append([ref, pm.group(1), round(x, 4), round(y, 4), sx, sy, mask, int(nm.group(1))])
    zones = [[int(n), name, L[lay]] for n, name, lay in re.findall(r'\(zone \(net (\d+)\) \(net_name "([^"]*)"\) \(layer "([^"]+)"\)', t)]
    g = json.loads((PCB.parent / "board_geom.json").read_text())          # outline: Edge.Cuts rectangle, as exported for WRH-E02
    x0, y0, x1, y1 = g["x0"], g["y0"], g["x0"] + g["w"], g["y0"] + g["h"]
    edge = [[x0, y0, x1, y0], [x1, y0, x1, y1], [x1, y1, x0, y1], [x0, y1, x0, y0]]
    if len(vias) != t.count("(via "):
        raise SystemExit(f"parsed {len(vias)} of {t.count('(via ')} vias")
    if len(segs) != t.count("(segment "):
        raise SystemExit(f"parsed {len(segs)} of {t.count('(segment ')} track segments")
    return {"file": "pcb/wrh-e01/wrh-e01.kicad_pcb", "layers": CU_LAYERS, "cu_um": [CU_UM[n] for n in CU_LAYERS], "nets": nets, "segs": segs,
            "vias": vias, "pads": pads, "parts": parts, "zones": zones, "edge": edge}


def main():
    par = webbuild.parity()
    web = ROOT / "web"
    html = (web / "index.src.html").read_text(encoding="utf-8")
    css = (web / "app.css").read_text(encoding="utf-8") + "\n" + (SIM / "lab.css").read_text(encoding="utf-8")
    table = json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text(encoding="utf-8"))
    js = "\n".join((web / f).read_text(encoding="utf-8") for f in webbuild.JS)
    js += "\n" + (SIM / "pcbsolve.js").read_text(encoding="utf-8") + "\n" + (SIM / "electronics.js").read_text(encoding="utf-8") + "\n" + (SIM / "study3d.js").read_text(encoding="utf-8")
    cdat = webbuild.cad_data()
    brd = board()
    al = design.MATERIALS["Alumina-99.5"]
    lab = {"board": brd, "alumina": {"E": al["E"], "rho": al["rho"], "source": al["source"]}, "author": design.AUTHOR}

    def swap(old, new):
        nonlocal html
        if html.count(old) != 1:
            raise SystemExit("template changed: " + old[:50])
        html = html.replace(old, new)

    swap('<button data-tab="p-cad">CAD &amp; FE</button>', '<button data-tab="p-cad">3D study</button>\n    <button data-tab="p-ele">Electronics</button>')
    swap('<div class="page" id="p-rep">', '<div class="page" id="p-ele"></div>\n    <div class="page" id="p-rep">')
    swap("<title>Wafer Handling Robot Simulator</title>", "<title>Wafer Handling Robot: physics-sim lab (provisional)</title>")
    init = f'\nwindow.PARITY = {json.dumps(par)};\nInteractiveApp.build();\nStudies.build();\nLabElectronics.build();\nLabStudy3D.build();\n'
    html = html.replace("/*CSS*/", css).replace("/*PARAMS*/", json.dumps(table, separators=(",", ":")) + ";\nwindow.CAD_DATA = "
                                                + json.dumps(cdat, separators=(",", ":")) + ";\nwindow.LAB = " + json.dumps(lab, separators=(",", ":")))
    html = html.replace("<script>/*JS*/</script>", "<script>\n" + js.replace("</script", "<\\/script") + init + "</script>")
    out = SIM / "lab.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote sim/lab.html ({len(html) / 1024:.0f} kB); parity: {par}; board: {len(brd['segs'])} segments, {len(brd['vias'])} vias, "
          f"{len(brd['pads'])} pads, {len(brd['nets'])} nets")


if __name__ == "__main__":
    main()
