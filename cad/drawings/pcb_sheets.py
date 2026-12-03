"""PCB drawings of the axis controller board WRH-E01: fabrication drawing WRH-E02 and assembly drawings WRH-E03 (top)
and WRH-E04 (bottom, seen from below),
from the routed KiCad board (cad/electronics/export_geom.py -> wrh-e01/board_geom.json). The schematic sheet
WRH-E01 is exported by KiCad itself (kicad-cli sch export dxf / pdf).

Board coordinates (KiCad, y down) map to the sheet with y up. Drill symbols per hole size (IPC-D-350 practice),
drill table, stack-up table, board and mounting-hole dimensions (ISO 129-1).

Run:  python cad/drawings/pcb_sheets.py [WRH-E02 WRH-E03 WRH-E04]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sheetlib import CAD, Sheet  # noqa: E402
from sheets import DIAM, finish_sheet  # noqa: E402
import design  # noqa: E402  (on the path through sheetlib)

G = json.loads((CAD / "electronics" / "wrh-e01" / "board_geom.json").read_text())
REPORT = json.loads((CAD / "electronics" / "wrh-e01" / "route_report.json").read_text())
OWNER = design.AUTHOR


def mapper(sh, ox, oy, k):
    """Board point (x right, y down, mm) -> model point on the sheet (paper ox, oy = board top-left corner)."""
    S = sh.S

    def P(x, y):
        return (ox * S + k * x, oy * S - k * y)
    return P


def table(sh, x0, y_top, cols, rows, h=2.5, rh=6.0, title=None):
    """Ruled table (paper mm), header first; returns the bottom y."""
    S = sh.S
    W = sum(w for _, w in cols)
    y = y_top
    if title:
        sh.text(title, (x0 * S, (y + 2.0) * S), h=3.5, layer="TEXT", align="BOTTOM_LEFT", move=0)
    allrows = [[c for c, _ in cols]] + rows
    yb = y - rh * len(allrows)
    sh.msp.add_lwpolyline([(x0 * S, y * S), ((x0 + W) * S, y * S), ((x0 + W) * S, yb * S), (x0 * S, yb * S)], close=True,
                          dxfattribs={"layer": "TITLEBLOCK"})
    xx = x0
    for _, w in cols[:-1]:
        xx += w
        sh.line((xx * S, y * S), (xx * S, yb * S), "TITLEBLOCK")
    for i, r in enumerate(allrows):
        yy = y - rh * (i + 1)
        if i < len(allrows) - 1:
            sh.line((x0 * S, yy * S), ((x0 + W) * S, yy * S), "TITLEBLOCK")
        xx = x0
        for (name, w), v in zip(cols, r):
            sh.text(str(v), ((xx + 1.2) * S, (yy + 1.6) * S), h=h, layer="TITLEBLOCK", align="BOTTOM_LEFT", move=0)
            xx += w
    return yb


SYMBOLS = ["plus", "cross", "square", "triangle", "diamond", "circle_plus", "hex", "circle_x", "asterisk", "square_x"]


def drill_symbol(sh, c, kind, s):
    x, y = c
    L = []
    if kind == "plus":
        L = [((x - s, y), (x + s, y)), ((x, y - s), (x, y + s))]
    elif kind == "cross":
        L = [((x - s, y - s), (x + s, y + s)), ((x - s, y + s), (x + s, y - s))]
    elif kind == "square":
        L = [((x - s, y - s), (x + s, y - s)), ((x + s, y - s), (x + s, y + s)), ((x + s, y + s), (x - s, y + s)), ((x - s, y + s), (x - s, y - s))]
    elif kind == "triangle":
        p = [(x, y + s), (x + s * 0.866, y - s / 2), (x - s * 0.866, y - s / 2)]
        L = [(p[0], p[1]), (p[1], p[2]), (p[2], p[0])]
    elif kind == "diamond":
        p = [(x, y + s), (x + s, y), (x, y - s), (x - s, y)]
        L = [(p[i], p[(i + 1) % 4]) for i in range(4)]
    elif kind == "hex":
        p = [(x + s * math.cos(math.radians(60 * i)), y + s * math.sin(math.radians(60 * i))) for i in range(6)]
        L = [(p[i], p[(i + 1) % 6]) for i in range(6)]
    elif kind == "asterisk":
        L = [((x - s * math.cos(math.radians(a)), y - s * math.sin(math.radians(a))),
              (x + s * math.cos(math.radians(a)), y + s * math.sin(math.radians(a)))) for a in (90, 30, 150)]
    elif kind == "square_x":
        L = [((x - s, y - s), (x + s, y - s)), ((x + s, y - s), (x + s, y + s)), ((x + s, y + s), (x - s, y + s)), ((x - s, y + s), (x - s, y - s)),
             ((x - s, y - s), (x + s, y + s)), ((x - s, y + s), (x + s, y - s))]
    if kind in ("circle_plus", "circle_x"):
        sh.msp.add_circle(c, s, dxfattribs={"layer": "DIM"})
        L = [((x - s, y), (x + s, y)), ((x, y - s), (x, y + s))] if kind == "circle_plus" else \
            [((x - 0.7 * s, y - 0.7 * s), (x + 0.7 * s, y + 0.7 * s)), ((x - 0.7 * s, y + 0.7 * s), (x + 0.7 * s, y - 0.7 * s))]
    for a, b in L:
        sh.line(a, b, "DIM")


# ================================================================================================ WRH-E02
def wrhe02():
    S = 1.0
    k = 2.0
    sh = Sheet("WRH-E02", "PCB FABRICATION DRAWING", "A2", S)
    W, H = G["w"], G["h"]
    ox, oy = 60.0, 395.0
    P = mapper(sh, ox, oy, k)
    corners = [P(0, 0), P(W, 0), P(W, H), P(0, H)]
    for a, b in zip(corners, corners[1:] + corners[:1]):      # four lines: the width requirement binds to the edges
        sh.line(a, b)
    sh.text("TOP SIDE", (P(W / 2, 0)[0], P(W / 2, 0)[1] + 4 * S), h=3.5, align="BOTTOM_CENTER", move=0)
    # holes: mounting holes drawn, every hole marked with the symbol of its size
    rows = []
    for i, e in enumerate(G["drills"]):
        sym = SYMBOLS[i % len(SYMBOLS)]
        for (x, y) in e["pts"]:
            if "mounting" in e["kinds"]:
                sh.msp.add_circle(P(x, y), k * e["d"] / 2, dxfattribs={"layer": "GEOMETRY"})
            drill_symbol(sh, P(x, y), sym, 0.9 * S)
        rows.append([sym, f"{DIAM}{e['d']:.2f}", "yes" if e["plated"] else "no", str(e["n"]), ", ".join(e["kinds"])])
    # dimensions: outline and mounting holes from the lower-left corner (datum corner)
    sh.dim_lin(P(0, H), P(W, H), base=P(0, H + 14), angle=0, k=k)
    sh.dim_lin(P(0, H), P(0, 0), base=P(-14, 0), angle=90, k=k)
    sh.dim_lin(P(0, H), P(4, H - 4), base=P(0, H + 7), angle=0, k=k)
    sh.dim_lin(P(4, H - 4), P(W - 4, H - 4), base=P(0, H + 21), angle=0, k=k)
    sh.dim_lin(P(0, H), P(4, H - 4), base=P(-7, 0), angle=90, k=k)
    sh.dim_lin(P(4, H - 4), P(4, 4), base=P(-21, 0), angle=90, k=k)
    mh = sorted([e for e in G["drills"] if "mounting" in e["kinds"]], key=lambda e: -e["d"])
    if mh:
        x, y = mh[0]["pts"][0]
        sh.leader_up([P(x + 1.6, y + 1.6), P(x + 14, y + 12), P(x + 18, y + 12)],
                     [f"4× {DIAM}{mh[0]['d']:.1f} {'PTH' if mh[0]['plated'] else 'NPTH'}"], side=1) if hasattr(sh, "leader_up") else \
            sh.leader([P(x + 1.6, y + 1.6), P(x + 14, y + 12), P(x + 18, y + 12)], [f"4× {DIAM}{mh[0]['d']:.1f}"], side=1)
    # drill table and stack-up
    yb = table(sh, 404.0, 400.0, [("Symbol", 22), ("Drill", 20), ("Plated", 16), ("Qty", 14), ("Use", 108)],
               [[r[0], r[1], r[2], r[3], r[4]] for r in rows], title="DRILL TABLE (finished hole sizes)")
    stack = [["L1", "F.Cu, signal + GND pour", "70 µm (2 oz)", "-"], ["", "Prepreg", "-", "0.2"],
             ["L2", "In1.Cu, GND plane", "35 µm (1 oz)", "-"], ["", "Core FR-4", "-", "0.25"],
             ["L3", "In2.Cu, signal", "35 µm (1 oz)", "-"], ["", "Prepreg", "-", "0.4"],
             ["L4", "In3.Cu, signal", "35 µm (1 oz)", "-"], ["", "Core FR-4", "-", "0.25"],
             ["L5", "In4.Cu, +24 V plane / signal", "35 µm (1 oz)", "-"], ["", "Prepreg", "-", "0.2"],
             ["L6", "B.Cu, signal + GND pour", "70 µm (2 oz)", "-"]]
    yb = table(sh, 404.0, yb - 12.0, [("Layer", 14), ("Function", 74), ("Copper", 50), ("Dielectric", 42)], stack,
               title="STACK-UP, 1.6 ± 0.16 OVERALL")
    tw = ", ".join(f"{w:g}" for w in G.get("track_widths", []))
    sh.notes = ["1  Dimensions in mm. Board outline and holes from the KiCad board wrh-e01.kicad_pcb (Gerber X2 and Excellon files "
                "in cad/electronics/wrh-e01/fab).",
                "2  Base material FR-4, Tg 150 °C min (IPC-4101/126 or equivalent), 6 layers, overall 1.6 ± 10 %. Dielectric "
                "thicknesses nominal; the fabricator may adjust them to its own stack-up within the overall tolerance.",
                "3  Copper finished: outer 70 µm (2 oz), inner 35 µm (1 oz). Surface finish ENIG.",
                "4  Solder mask LPI green both sides; legend white, top. Track widths used: " + tw + "; min. clearance 0.2.",
                "5  Vias: power and plane nets " + DIAM + "0.6 / " + DIAM + "0.3 drill, signals " + DIAM + "0.45 / " + DIAM + "0.2 drill "
                "(aspect ratio 8:1), tented both sides; thermal vias of the DRV8412 exposed pads " + DIAM + "0.2 drill (KiCad "
                "footprint, plugged). Vias inside SMD pads (decoupling capacitors, regulators, current shunts) filled and "
                "capped, IPC-4761 type VII. Minimum annular ring 0.12.",
                "6  Fabrication and acceptance IPC-6012 class 2, IPC-A-600 class 2. 100 % electrical test against the netlist.",
                "7  Drill symbols mark every hole of a size; plated holes tolerance ±0.08, non-plated ±0.05."]
    t = {"title": "PCB FABRICATION DRAWING", "subtitle": "Axis controller board WRH-E01, 6 layers", "drawing_no": "WRH-E02",
         "scale": "2:1", "material": "FR-4, 1.6, 6 layers", "mass": "-", "doctype": "Fabrication drawing",
         "tolerances": "Outline ±0.15; holes see note 7", "texture": "-", "owner": OWNER}
    sh.require("F1", "distance", W * k, [{"kind": "predicate", "type": "line", "region": [P(0, H / 2)[0] - 0.1, P(0, H)[1] - 0.1, P(0, H / 2)[0] + 0.1, P(0, 0)[1] + 0.1]},
                                     {"kind": "predicate", "type": "line", "region": [P(W, H / 2)[0] - 0.1, P(W, H)[1] - 0.1, P(W, H / 2)[0] + 0.1, P(W, 0)[1] + 0.1]}],
               f"board width {W:g} (gen_pcb.W), view drawn at {k:g}:1")
    return sh, {"title": t, "keep_out": [(400.0, yb - 2.0, 586.0, 412.0)]}


# ================================================================================================ WRH-E03 / E04
def assembly(side):
    """Assembly drawing of one side. The bottom side is drawn as seen from below (mirrored left to right)."""
    S = 1.0
    k = 3.0
    top = side == "F"
    sid = "WRH-E03" if top else "WRH-E04"
    title = "PCB ASSEMBLY DRAWING, " + ("TOP" if top else "BOTTOM")
    sh = Sheet(sid, title, "A1", S)
    W, H = G["w"], G["h"]
    ox, oy = 40.0, 560.0
    P0 = mapper(sh, ox, oy, k)

    def P(x, y):
        return P0(x, y) if top else P0(W - x, y)
    corners = [P(0, 0), P(W, 0), P(W, H), P(0, H)]
    for a, b in zip(corners, corners[1:] + corners[:1]):      # four lines: the width requirement binds to the edges
        sh.line(a, b)
    y_lo, y_hi = sorted((P(0, 0)[1], P(0, H)[1]))
    sh.require("F1", "distance", W * k, [{"kind": "predicate", "type": "line", "region": [x - 0.1, y_lo - 0.1, x + 0.1, y_hi + 0.1]}
                                         for x in sorted((P(0, 0)[0], P(W, 0)[0]))],
               f"board width {W:g} (gen_pcb.W), view drawn at {k:g}:1")
    if not top:
        sh.text("VIEWED FROM THE BOTTOM SIDE", (P(W / 2, 0)[0], P(W / 2, 0)[1] + 4 * S), h=3.5, align="BOTTOM_CENTER", move=0)
    n = 0
    for f in G["footprints"]:
        if f["side"] != side:
            continue
        for pr in f["fab"]:
            if pr[0] == "L":
                sh.line(P(pr[1], pr[2]), P(pr[3], pr[4]), "THIN")
            elif pr[0] == "C":
                sh.msp.add_circle(P(pr[1], pr[2]), k * pr[3], dxfattribs={"layer": "THIN"})
            else:
                sh.msp.add_lwpolyline([P(x, y) for x, y in pr[1]], dxfattribs={"layer": "THIN"})
        if not f["fab"] and f["crt"]:
            c = f["crt"]
            sh.msp.add_lwpolyline([P(c[0], c[1]), P(c[2], c[1]), P(c[2], c[3]), P(c[0], c[3])], close=True, dxfattribs={"layer": "THIN"})
        # designator: centred on the part when it fits, else moved by declutter to free space nearby
        h = 2.5
        sh.text(f["ref"], P(f["x"], f["y"]), h=h, layer="TEXT", align="MIDDLE_CENTER", move=8.0)
        n += 1
    n_top = sum(f["side"] == "F" for f in G["footprints"])
    n_bot = sum(f["side"] == "B" for f in G["footprints"])
    sides = f"5  {n_top} parts on the top side (WRH-E03), {n_bot} on the bottom side (WRH-E04)."
    if top:
        sh.notes = ["1  Assembly to IPC-A-610 class 2, soldering J-STD-001, lead-free SAC305. Moisture-sensitive parts handled to J-STD-033.",
                    "2  Parts, values and footprints: bill of materials cad/electronics/wrh-e01 (KiCad netlist / BOM export).",
                    "3  Pin 1 and polarity as marked on the fabrication outlines (narrow lines); designators placed beside small parts.",
                    "4  Exposed pads of U2, U3, U4 (DRV8412) soldered to the thermal vias; void area below 25 %.",
                    sides,
                    "6  Conformal coating not required (atmosphere side of the drive, in the electronics box WRH-016)."]
    else:
        sh.notes = ["1  Assembly to IPC-A-610 class 2, soldering J-STD-001, lead-free SAC305. Bottom side reflowed first.",
                    "2  Parts, values and footprints: bill of materials cad/electronics/wrh-e01 (KiCad netlist / BOM export).",
                    "3  View from below: left and right are mirrored against the top view WRH-E03.",
                    "4  R23, R26, R29, R32, R35, R38: 10 mOhm 2512 current shunts. The current-sense via in each shunt pad is "
                    "plugged and capped (IPC-4761 type VII) so solder does not wick into it.",
                    sides]
    t = {"title": title, "subtitle": "Axis controller board WRH-E01", "drawing_no": sid,
         "scale": "3:1", "material": "see BOM", "mass": "-", "doctype": "Assembly drawing", "tolerances": "-", "texture": "-", "owner": OWNER}
    return sh, {"title": t}


def wrhe03():
    return assembly("F")


def wrhe04():
    return assembly("B")


SHEETS = {"WRH-E02": wrhe02, "WRH-E03": wrhe03, "WRH-E04": wrhe04}


def main(ids):
    from drive_sheets import Sheet as _S  # noqa: F401  (adds Sheet.leader_up)
    for sid in ids:
        sh, mcp = SHEETS[sid]()
        finish_sheet(sid, sh, mcp)


if __name__ == "__main__":
    main(sys.argv[1:] or list(SHEETS))
