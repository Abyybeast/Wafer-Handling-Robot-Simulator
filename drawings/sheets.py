"""Drawing sheets WRH-001 ... WRH-005 built on the projected views (sheetlib.Sheet).

Run:  python drawings/sheets.py [WRH-002 ...]
Writes drawings/src/<id>_base.dxf (views, hatching, centre lines, dimensions, cutting planes, labels, notes),
drawings/src/<id>_mcp.json (the title block, GD&T, datums, surface texture and balloons to stamp with AutoCAD
MCP, positions in model space) and drawings/req/<id>.json (requirements measured on the delivered DXF).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from declutter import declutter  # noqa: E402
from sheetlib import CAD, D, FEAT, VIEWS, Sheet, balloon, frame, line_region, notes_block, parts_list, title_block  # noqa: E402

sys.path.insert(0, str(CAD))
import design  # noqa: E402

SRC = HERE / "src"
REQ = HERE / "req"
SRC.mkdir(exist_ok=True)
REQ.mkdir(exist_ok=True)
META = VIEWS["_meta"]
MP = json.loads((CAD / "mass_properties.json").read_text())
MASS = {c["id"]: c["mass_kg"] for g, v in MP.items() if not g.startswith("_") for c in v["components"]}
OWNER = design.AUTHOR
DIAM = "⌀"
DEPTH = "↧"


def region(P, x0, y0, x1, y1, pad=0.05):
    a, b = P(x0, y0), P(x1, y1)
    return [min(a[0], b[0]) - pad, min(a[1], b[1]) - pad, max(a[0], b[0]) + pad, max(a[1], b[1]) + pad]


# ================================================================================================ WRH-002 blade
def wrh002():
    sh = Sheet("WRH-002", "END EFFECTOR BLADE", "A2", 1.0)
    dw, zb, t = D["d_w"], META["z_bl"], D["bl_t"]
    x0, x1, xt = D["bl_x0"] + dw, D["bl_x1"] + dw, D["bl_xt"] + dw          # -35, 95, 280
    yo, yi = D["bl_w"] / 2, D["bl_gap"] / 2
    pads = META["pads"]
    OX = 80.0
    PF = sh.view("bl_front", OX, 372.0 - zb, hidden=True)                  # front view (viewer at -y)
    PT = sh.view("bl_top", OX, 205.0, hidden=False)                         # plan below (first angle)
    # wafer outline, adjacent part, ISO 128 05.1
    sh.msp.add_circle(PT(dw, 0), D["wafer_d"] / 2, dxfattribs={"layer": "PHANTOM"})
    sh.text("WAFER " + DIAM + "300 (SEMI M1)", PT(dw + 60, 152), h=3.5, align="BOTTOM_LEFT")
    # centre lines: symmetry axis, pitch circle of the pads, wafer centre
    sh.line(PT(x0 - 6, 0), PT(xt + 6, 0), "CENTER")
    sh.msp.add_arc(PT(dw, 0), D["r_pad"], 40, 200, dxfattribs={"layer": "CENTER"})
    sh.msp.add_arc(PT(dw, 0), D["r_pad"], -80, -40, dxfattribs={"layer": "CENTER"})
    sh.line(PT(dw, -10), PT(dw, 10), "CENTER")
    # ---- plan dimensions
    sh.dim_lin(PT(x0, -100), PT(xt, -110), base=PT(0, -yo - 16), angle=0)                  # 315
    sh.dim_lin(PT(x0, 60), PT(0, 22), base=PT(0, yo + 10), angle=0)                         # 35
    sh.dim_lin(PT(0, 22), PT(x1, 60), base=PT(0, yo + 10), angle=0)                         # 95
    sh.dim_lin(PT(0, 22), PT(dw, 0), base=PT(0, yo + 19), angle=0)                          # 190 (wafer centre)
    sh.dim_lin(PT(-12, 17), PT(12, 17), base=PT(0, yo + 28), angle=0)                       # 24
    sh.dim_lin(PT(274 - 0.0, -yo), PT(274, yo), base=PT(xt + 14, 0), angle=90)              # 256
    sh.dim_lin(PT(230, -yi), PT(230, yi), base=PT(230, 0), angle=90)                        # 194
    sh.dim_lin(PT(0, -22), PT(0, 22), base=PT(x0 - 12, 0), angle=90)                        # 44 dowels
    sh.dim_lin(PT(-12, -17), PT(-12, 17), base=PT(x0 - 22, 0), angle=90)                    # 34 clamp holes
    sh.dim_rad(PT(dw, 0), D["r_pad"], 60.0)
    sh.dim_ang(PT(dw, 0), PT(pads[1][0], pads[1][1]), PT(pads[0][0], pads[0][1]), base=PT(dw - 40, 75))
    r_in = D["bl_r_in"]
    ca = (x1 + r_in - r_in * math.cos(math.radians(45)), yi - r_in + r_in * math.sin(math.radians(45)))
    sh.leader([PT(*ca), PT(ca[0] + 18, ca[1] - 22), PT(ca[0] + 26, ca[1] - 22)], ["R10"], side=1)
    sh.leader([PT(pads[2][0] - 2.83, pads[2][1] - 2.83), PT(pads[2][0] - 30, pads[2][1] - 30), PT(pads[2][0] - 40, pads[2][1] - 30)],
              ["3× " + DIAM + "8 H8 " + DEPTH + "0.5 EQS"], side=-1)
    sh.leader([PT(-12 - 1.2, -17 - 1.2), PT(-22, -58), PT(-16, -58)], ["4× " + DIAM + "3.4 THRU"], side=1)
    sh.leader([PT(1.06, 22 + 1.06), PT(30, 55), PT(36, 55)], ["2× " + DIAM + "3 H7 THRU"], side=1)
    # cutting planes B-B (through pad 2, seen in +y) and C-C (across the tines at x = 260, seen in +x)
    py = pads[1][1]
    sh.cutting_plane(PT(232, py), PT(288, py), "B", (0, 1))
    sh.cutting_plane(PT(260, -yo - 8), PT(260, yo + 8), "C", (1, 0))
    # ---- front view
    sh.dim_lin(PF(xt, zb), PF(xt, zb + t), base=PF(xt + 12, zb), angle=90, tol=(0.05, 0.05))
    # ---- detail B-B (5:1) through a pad pocket
    k = 5.0
    px = pads[1][0]
    bx, by = 430.0, 300.0
    PB = sh.view("bl_sec_b", bx - k * (px - 10), by - k * (zb - 1), k=k)
    sh.label("B-B (5:1)", (bx + 50, by + 35))
    sh.dim_lin(PB(px - 4, zb + t), PB(px + 4, zb + t), base=PB(px, zb + t + 1.6), angle=0, k=k, text=DIAM + "<> H8")
    sh.dim_lin(PB(px + 4, zb + t), PB(px + 4, zb + t - 0.5), base=PB(px + 7, zb), angle=90, k=k, tol=(0.05, 0.0))
    sh.dim_lin(PB(px - 10, zb), PB(px - 10, zb + t), base=PB(px - 8.5, zb), angle=90, k=k, text="(<>)")
    # ---- section C-C (5:1), one tine
    cx_, cy_ = 412.0, 222.0
    PC = sh.view("bl_sec_c", cx_ - k * (-yo - 3), cy_ - k * (zb - 1), k=k)
    sh.label("C-C (5:1)", (cx_ + 92, cy_ + 32))
    sh.dim_lin(PC(-yo, zb + t), PC(-yi, zb + t), base=PC(0, zb + t + 1.8), angle=0, k=k, text="(<>)")
    ch = D["bl_chamfer"]
    sh.leader([PC(-yo + ch / 2, zb + t - ch / 2), PC(-yo - 1.0, zb + t + 2.6), PC(-yo - 2.0, zb + t + 2.6)], ["0.2 × 45°"], side=-1)
    # ---- notes
    sh.notes = ["1  Dimensions in mm. Tolerancing ISO 8015. General tolerance unless otherwise stated ±0.1 (ground ceramic, design value).",
                "2  Material alumina 99.5 % (CoorsTek AD-995 or equivalent), fired and diamond ground.",
                "3  Edges chamfered 0.2 × 45° all round; outer corners R6 unless otherwise stated.",
                "4  No chips or cracks > 0.1 mm. Clean for vacuum service, particle-free packing.",
                "5  Pads (3× " + DIAM + "8, WRH-005 item 8) pressed into the pockets, top 1.0 above the blade."]
    # GD&T, datums, surface texture, title block: stamped with AutoCAD MCP (gd_frame, datum_feature, surface_texture)
    pyx = pads[1]
    mcp = {
        "datums": [{"letter": "A", "x": PF(150, zb)[0], "y": PF(150, zb)[1], "below": True},
                   {"letter": "B", "x": PT(36, 55)[0] + 30, "y": PT(36, 55)[1]},
                   {"letter": "C", "x": PT(-16, -58)[0] + 22, "y": PT(-16, -58)[1] - 1.0}],
        "frames": [{"symbol": "flatness", "tolerance": 0.05, "x": PF(40, zb + t)[0], "y": PF(40, zb + t)[1] + 6, "leader_to": PF(60, zb + t)},
                   {"symbol": "parallelism", "tolerance": 0.03, "datums": ["A"], "x": PF(40, zb + t)[0] + 30, "y": PF(40, zb + t)[1] + 6, "leader_to": PF(110, zb + t)},
                   {"symbol": "position", "tolerance": 0.05, "diameter": True, "datums": ["A", "B", "C"], "x": PT(pads[2][0] - 40, 0)[0] - 92, "y": PT(0, pads[2][1] - 30)[1] - 9},
                   {"symbol": "position", "tolerance": 0.1, "diameter": True, "datums": ["A", "B", "C"], "x": PT(-16, 0)[0], "y": PT(0, -58)[1] - 20}],
        "textures": [{"x": PF(200, zb + t)[0], "y": PF(200, zb + t)[1], "ra": 0.8, "machining": "required", "process": "ground"},
                     {"x": PB(px + 1.5, zb + t + 4)[0], "y": PB(px + 1.5, zb + t + 4)[1], "ra": 0.8, "machining": "required",
                      "leader_to": PB(px + 1.5, zb + t - 0.5)}],
        "general_texture": {"ra": 1.6, "machining": "required"},
        "title": {"title": "END EFFECTOR BLADE", "subtitle": "Transfer robot, item 6 of WRH-005", "drawing_no": "WRH-002",
                  "scale": "1:1, 5:1", "material": "Alumina 99.5 % (AD-995)", "mass": f"{MASS['blade']:.3f} kg",
                  "tolerances": "Unless otherwise stated \u00b10.1; ISO 8015", "texture": "Ra 1.6 general, Ra 0.8 where shown"},
    }
    # ---- requirements, measured on the delivered DXF
    R = sh.require
    R("B1", "distance", xt - x0, [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PT(x0, 0), False)},
                                 {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PT(xt, -(yo + yi) / 2), False)}],
      "bl_x0 = -225, bl_xt = 90 from the wafer centre: blade length 315")
    R("B2", "distance", D["bl_w"], [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PT(100, -yo))},
                                    {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PT(100, yo))}], "bl_w = 256")
    R("B3", "distance", D["bl_gap"], [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PT(200, -yi))},
                                      {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PT(200, yi))}], "bl_gap = 194")
    R("B4", "count", None, [{"kind": "predicate", "type": "circle", "region": region(PT, x0, -yo, xt, yo, 1), "radius_min": 3.99, "radius_max": 4.01}],
      "3 pad pockets, pad_d = 8", exact=3)
    R("B5", "distance", 2 * D["r_pad"] * math.sin(math.radians(60)),
      [{"kind": "predicate", "type": "circle", "region": region(PT, pads[0][0] - 4.1, -4.1, pads[0][0] + 4.1, 4.1), "radius_min": 3.99, "radius_max": 4.01},
       {"kind": "predicate", "type": "circle", "region": region(PT, pads[1][0] - 4.1, pads[1][1] - 4.1, pads[1][0] + 4.1, pads[1][1] + 4.1), "radius_min": 3.99, "radius_max": 4.01}],
      "r_pad = 130, pads 120 deg apart: chord 2 r_pad sin 60 = 225.17", provenance="derived")
    R("B6", "count", None, [{"kind": "predicate", "type": "circle", "region": region(PT, -5, -30, 5, 30, 1), "radius_min": 1.49, "radius_max": 1.51}],
      "2 dowel holes 3 H7 (datums B, C)", exact=2)
    R("B7", "count", None, [{"kind": "predicate", "type": "circle", "region": region(PT, -20, -25, 20, 25, 1), "radius_min": 1.69, "radius_max": 1.71}],
      "4 clamp holes 3.4 (M3)", exact=4)
    R("B8", "distance", t, [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PF(150, zb))},
                            {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PF(150, zb + t))}], "bl_t = 2.5")
    R("B9", "distance", math.hypot(pads[0][0], 22.0),
      [{"kind": "predicate", "type": "circle", "region": region(PT, -1.6, 20.4, 1.6, 23.6), "radius_min": 1.49, "radius_max": 1.51},
       {"kind": "predicate", "type": "circle", "region": region(PT, pads[0][0] - 4.1, -4.1, pads[0][0] + 4.1, 4.1), "radius_min": 3.99, "radius_max": 4.01}],
      "d_w - r_pad = 60 from the dowel line; dowel at y = 22: pad 1 to dowel B = 63.91", provenance="derived")
    return sh, mcp


# ================================================================================================ WRH-003 / WRH-004 links
def edge_y(L, R0, R1, x):
    """Half-width of a link outline (outer tangents of R0 at 0 and R1 at L) at x; same as geometry.edge_y."""
    cg = (R0 - R1) / L
    sg = math.sqrt(1.0 - cg * cg)
    x0, y0, x1, y1 = R0 * cg, R0 * sg, L + R1 * cg, R1 * sg
    return y0 + (x - x0) * (y1 - y0) / (x1 - x0), (cg, sg)


def thread_section(sh, P, x, ztop, major, depth, down=True):
    """ISO 6410-1 tapped hole in section: major diameter narrow, thread end wide (minor = the drilled hole)."""
    sgn = -1 if down else 1
    zt = ztop + sgn * depth
    sh.line(P(x - major / 2, ztop), P(x - major / 2, zt), "THIN")
    sh.line(P(x + major / 2, ztop), P(x + major / 2, zt), "THIN")
    sh.line(P(x - major / 2, zt), P(x + major / 2, zt), "GEOMETRY")


def link_sheet(sid, key):
    ua = key == "ua"
    title = "UPPER ARM HOUSING" if ua else "FOREARM HOUSING"
    sh = Sheet(sid, title, "A2", 1.0)
    L = D["L1"] if ua else D["L2"]
    R0 = (D["ua_w"] if ua else D["fa_w"]) / 2
    R1 = (D["ua_w1"] if ua else D["fa_w1"]) / 2
    t = D["ua_t"] if ua else D["fa_t"]
    z0 = D["ua_z0"] if ua else D["fa_z0"]
    zt = z0 + (D["ua_h"] if ua else D["fa_h"]) - 3.0          # top of the tray (cover seat)
    screws = META["ua_cover_screws"] if ua else META["fa_cover_screws"]
    OX = 75.0 if ua else 80.0
    yb, yf, yp = (352.0, 250.0, 150.0) if ua else (None, 318.0, 195.0)
    zlow = z0 if ua else 52.5
    PB = sh.view(f"{key}_bottom", OX, yb, hidden=False) if ua else None  # view from below: above the front view
    PF = sh.view(f"{key}_sec_a", OX, yf - zlow)                          # section A-A on the plane y = 0
    PT = sh.view(f"{key}_top", OX, yp, hidden=True)                      # view from above: below the front view
    sh.label("A-A", PF(L / 2, zt + 9))
    # symmetry axes
    for P_ in (PB, PT):
        if P_ is not None:
            sh.line(P_(-R0 - 6, 0), P_(L + R1 + 6, 0), "CENTER")
    # cutting plane A-A on the plan (y = 0, seen in +y) and B-B (x = L/2, seen in +x)
    sh.cutting_plane(PT(-R0 - 9, 0), PT(L + R1 + 9, 0), "A", (0, 1))
    sh.cutting_plane(PT(L / 2, -R0 - 8), PT(L / 2, R0 + 8), "B", (1, 0))
    # thread ends in the plan (cover screws, tapped from the top)
    for (x, y) in screws:
        sh.thread_ends(PT, x, y, 4.0)
    # ---- plan: joint distance as a theoretically exact dimension, end radii, screw pattern
    sh.dim_lin(PT(0, 0), PT(L, 0), base=PT(0, -R0 - 14), angle=0, ted=True)
    sh.dim_lin(PT(-R0, 0), PT(L + R1, 0), base=PT(0, -R0 - 26), angle=0, text="(<>)")
    sh.dim_rad(PT(0, 0), R0, 135.0)
    sh.dim_rad(PT(L, 0), R1, 45.0)
    xs = sorted({x for (x, y) in screws if abs(y) > 1})
    ys = {x: y for (x, y) in screws if y > 1}
    prev = 0.0
    for x in xs:
        sh.dim_lin(PT(prev, 0 if prev == 0 else ys[prev]), PT(x, ys[x]), base=PT(0, R0 + 18), angle=0)
        prev = x
    # screw row 6 mm inside the side edge: centre line along the row and the distance to the edge
    if any(abs(y) < 1e-6 for (x, y) in screws):
        xe_ = [x for (x, y) in screws if abs(y) < 1e-6][0]
        sh.dim_lin(PT(xe_, 0), PT(0, 0), base=PT(0, -14), angle=0)
    xa, xb = xs[0], xs[-1]
    ya, yb_ = ys[xa], ys[xb]
    sh.line(PT(xa - 10, ya + (yb_ - ya) * (-10) / (xb - xa)), PT(xb + 10, yb_ + (yb_ - ya) * 10 / (xb - xa)), "CENTER")
    xq = xs[1] + 14
    ye, (cg_, sg_) = edge_y(L, R0, R1, xq)
    pe = (xq, ye)                                   # point on the side edge and its foot on the screw row (normal (cg, sg))
    pr = (xq - 6.0 * cg_, ye - 6.0 * sg_)
    sh.dim_al(PT(*pr), PT(*pe), 6.0)
    n_sc = len(screws)
    sh.leader([PT(xs[-1] - 1.2, -ys[xs[-1]] - 1.2), PT(xs[-1] - 22, -R0 - 6), PT(xs[-1] - 30, -R0 - 6)],
              [f"{n_sc}× M4-6H {DEPTH}{8 if ua else 6}", f"    {DIAM}3.3 {DEPTH}{10 if ua else 8}"], side=-1)
    # ---- section A-A heights (datum A = the bottom face for the upper arm, the spigot axis for the forearm)
    xr = L + R1 + 10
    sh.dim_lin(PF(L + R1, z0), PF(L + R1, zt), base=PF(xr, 0), angle=90)                         # tray height
    sh.dim_lin(PF(L * 0.62, z0), PF(L * 0.62, z0 + t), base=PF(L * 0.62, 0), angle=90)          # floor
    d, Dd, B = (30.0, 42.0, 7.0) if ua else (20.0, 32.0, 7.0)
    if ua:
        for xc, hole in ((0.0, 32.0), (L, 16.5)):
            sh.dim_lin(PF(xc - Dd / 2, z0 + t + B), PF(xc + Dd / 2, z0 + t + B), base=PF(xc, zt + 3 + (0 if xc == 0 else 0)), angle=0,
                       text=DIAM + "<> H7")
            sh.dim_lin(PF(xc - hole / 2, z0), PF(xc + hole / 2, z0), base=PF(xc, z0 - 8), angle=0, text=DIAM + "<>")
        sh.dim_lin(PF(-27, z0), PF(-27, z0 + t + B), base=PF(-R0 - 10, 0), angle=90)               # boss top 11
        sh.dim_lin(PF(L - 28, z0 + t), PF(L - 28, z0 + t + B), base=PF(L - 40, 0), angle=90)       # bore depth 7
    else:
        sh.dim_lin(PF(-15, 52.5), PF(15, 52.5), base=PF(0, 52.5 - 8), angle=0, text=DIAM + "<> k5")
        sh.dim_lin(PF(-10, 60.0), PF(10, 60.0), base=PF(0, 64.0), angle=0, text=DIAM + "<>")
        sh.dim_lin(PF(-15, 52.5), PF(-15, z0), base=PF(-R0 - 10, 0), angle=90)                   # spigot length 28.5
        sh.dim_lin(PF(L - 16, z0 + 1), PF(L + 16, z0 + 1), base=PF(L, zt + 4), angle=0, text=DIAM + "<> H7")
        sh.dim_lin(PF(L - 13, z0), PF(L + 13, z0), base=PF(L, z0 - 7), angle=0, text=DIAM + "<>")
        sh.dim_lin(PF(L - 20, z0), PF(L - 20, z0 + 1 + B), base=PF(L - 30, 0), angle=90)          # seat bottom 8 from the face
        thread_section(sh, PF, -R0 + 6.0, zt, 4.0, 6.0)
    # ---- view from below: bolt patterns (upper arm) / spigot end (forearm)
    if ua:
        sh.msp.add_circle(PB(0, 0), 34.0, dxfattribs={"layer": "CENTER"})
        sh.msp.add_circle(PB(L, 0), 24.5, dxfattribs={"layer": "CENTER"})
        for i in range(3):
            a = math.radians(90 + 120 * i)
            sh.thread_ends(PB, L + 24.5 * math.cos(a), -24.5 * math.sin(a), 3.0)
        sh.dim_dia(PB(0, 0), 34.0, 200.0)
        sh.dim_dia(PB(L, 0), 24.5, 160.0)
        a = math.radians(30)
        sh.leader([PB(34 * math.cos(a) + 1.6, -34 * math.sin(a) - 1.6), PB(75, -27), PB(83, -27)],
                  ["6× " + DIAM + "4.5 THRU EQS"], side=1)
        a = math.radians(210)
        sh.leader([PB(L + 24.5 * math.cos(a) - 1.1, -24.5 * math.sin(a) + 1.1), PB(L - 45, 24), PB(L - 53, 24)],
                  ["3× M3-6H " + DEPTH + "8 EQS", "    " + DIAM + "2.5 " + DEPTH + "10"], side=-1)
        sh.dim_ang(PB(0, 0), PB(34 * math.cos(math.radians(30)), -34 * math.sin(math.radians(30))), PB(60, 0), base=PB(52, -12))
    # ---- section B-B (2:1) at mid-length
    k = 2.0
    bx = 480.0                                    # section B-B at 1:1 in projection position (view from the left)
    PS = sh.view(f"{key}_sec_b", bx, yf - zlow)
    sh.label("B-B", PS(0, zt + 12))
    ye, _ = edge_y(L, R0, R1, L / 2)
    sh.dim_lin(PS(-ye, zt), PS(ye, zt), base=PS(0, zt + 6), angle=0, text="(<>)")
    sh.dim_lin(PS(ye, zt - 2), PS(ye - t, zt - 2), base=PS(0, zt + 2.5), angle=0)
    # ---- detail at the distal joint (2:1)
    clip = VIEWS[f"{key}_det"]["clip"]
    dx0, dy0 = (415.0, 150.0) if ua else (420.0, 160.0)
    PD = sh.view(f"{key}_det", dx0 - k * clip[0], dy0 - k * clip[1], k=k)
    sh.label(("D (2:1)" if ua else "D (2:1)"), (dx0 + k * (clip[2] - clip[0]) / 2, dy0 + k * (clip[3] - clip[1]) + 4))
    sh.detail_circle(PF(L, (z0 + zt) / 2), 40.0 if ua else 36.0, "D")
    if ua:
        sh.dim_lin(PD(L - 21, z0 + t), PD(L - 21, z0 + t + B), base=PD(L - 30, 0), angle=90, k=k)
        sh.dim_lin(PD(L + 28, z0 + t), PD(L + 28, z0 + t + B), base=PD(L + 34, 0), angle=90, k=k)
        sh.dim_lin(PD(L - 28, z0 + t + B), PD(L + 28, z0 + t + B), base=PD(L, zt + 0.5), angle=0, k=k, text=DIAM + "<>")
    else:
        sh.dim_lin(PD(L - 16, z0 + 1), PD(L - 16, z0 + 1 + B), base=PD(L - 26, 0), angle=90, k=k)
        sh.dim_lin(PD(L + 16, z0), PD(L + 16, z0 + 1), base=PD(L + 24, 0), angle=90, k=k)
        sh.dim_lin(PD(L - 20, z0 + t + 5), PD(L + 20, z0 + t + 5), base=PD(L, zt + 1.0), angle=0, k=k, text=DIAM + "<>")
    sh.notes = ["1  Dimensions in mm. Tolerancing ISO 8015. General tolerances ISO 2768-m.",
                "2  Material Al 6061-T6 (EN AW-6061 T6), stress relieved before finish machining.",
                "3  Threads ISO 261 coarse, tolerance class 6H; representation ISO 6410-1.",
                "4  Break sharp edges 0.2 max. Internal edges R0.5 max.",
                "5  Clean for vacuum service: no anodizing, no lubricant, vented blind holes not required (covered).",
                "6  Bearing seats " + ("B2b (cover) machined with the cover fitted to the housing." if ua else "for 61804 (ISO 15).")]
    S_ = sh
    if ua:
        mcp = {"datums": [{"letter": "A", "x": PF(L * 0.55, z0)[0], "y": PF(L * 0.55, z0)[1], "below": True},
                          {"letter": "B", "x": PF(-21, zt + 3)[0], "y": PF(-21, zt + 3)[1] + 1.5, "flip": True}],
               "frames": [{"symbol": "flatness", "tolerance": 0.01, "x": PF(L * 0.4, z0)[0] + 8, "y": PF(L * 0.4, z0)[1] - 22, "leader_to": PF(L * 0.4 + 4, z0)},
                          {"symbol": "perpendicularity", "tolerance": 0.01, "diameter": True, "datums": ["A"], "x": PF(0, zt)[0] + 26, "y": PF(0, zt)[1] + 12, "leader_to": PF(21, zt + 3)},
                          {"symbol": "position", "tolerance": 0.02, "diameter": True, "datums": ["A", "B"], "x": PF(L, zt)[0] + 30, "y": PF(L, zt)[1] + 12, "leader_to": PF(L + 21, zt + 3)},
                          {"symbol": "parallelism", "tolerance": 0.02, "datums": ["A"], "x": PF(L * 0.25, zt)[0], "y": PF(L * 0.25, zt)[1] + 12, "leader_to": PF(L * 0.25 + 4, zt)}],
               "textures": [{"x": PD(L - 12, zt + 1.5)[0] - 43, "y": PD(L - 12, zt + 1.5)[1] + 5, "ra": 0.8, "machining": "required", "leader_to": PD(L - 21, z0 + t + 3.5)},
                            {"x": PF(L * 0.75, z0 - 12)[0], "y": PF(L * 0.75, z0 - 12)[1], "ra": 0.8, "machining": "required", "leader_to": PF(L * 0.75 - 8, z0)},
                            {"x": PF(L * 0.6, zt)[0], "y": PF(L * 0.6, zt)[1], "ra": 1.6, "machining": "required"}],
               "general_texture": {"ra": 3.2, "machining": "required"}, "notes_at": (415.0, 142.0), "notes_width": 92,
               "title": {"title": title, "subtitle": "Transfer robot, item 1 of WRH-005", "drawing_no": sid, "scale": "1:1, 2:1",
                         "material": "Al 6061-T6", "mass": f"{MASS['ua_housing']:.3f} kg", "texture": "Ra 3.2 general, finer where shown"}}
    else:
        mcp = {"datums": [{"letter": "A", "x": PF(-15, 52.5 - 8)[0], "y": PF(-15, 52.5 - 8)[1] - 1.5, "below": True},
                          {"letter": "B", "x": PF(L * 0.55, z0)[0], "y": PF(L * 0.55, z0)[1], "below": True}],
               "frames": [{"symbol": "cylindricity", "tolerance": 0.005, "x": PF(0, 52.5)[0] + 34, "y": PF(0, 52.5)[1] - 4, "leader_to": PF(15, 56.0)},
                          {"symbol": "perpendicularity", "tolerance": 0.01, "datums": ["A"], "x": PF(L * 0.4, z0)[0] + 8, "y": PF(L * 0.4, z0)[1] - 22, "leader_to": PF(L * 0.4 + 4, z0)},
                          {"symbol": "position", "tolerance": 0.02, "diameter": True, "datums": ["A", "B"], "x": PF(L, zt)[0] + 30, "y": PF(L, zt)[1] + 14, "leader_to": PF(L + 16, zt + 4)},
                          {"symbol": "parallelism", "tolerance": 0.02, "datums": ["B"], "x": PF(L * 0.25, zt)[0], "y": PF(L * 0.25, zt)[1] + 12, "leader_to": PF(L * 0.25 + 4, zt)}],
               "textures": [{"x": PD(L - 8, zt + 1.5)[0] - 48, "y": PD(L - 8, zt + 1.5)[1] + 10, "ra": 0.8, "machining": "required", "leader_to": PD(L - 16, z0 + 4)},
                            {"x": PF(40, 62)[0], "y": PF(40, 62)[1], "ra": 0.4, "machining": "required", "leader_to": PF(15, 70)},
                            {"x": PF(L * 0.6, zt)[0], "y": PF(L * 0.6, zt)[1], "ra": 1.6, "machining": "required"}],
               "general_texture": {"ra": 3.2, "machining": "required"}, "notes_at": (418.0, 150.0), "notes_width": 90,
               "title": {"title": title, "subtitle": "Transfer robot, item 3 of WRH-005", "drawing_no": sid, "scale": "1:1, 2:1",
                         "material": "Al 6061-T6", "mass": f"{MASS['fa_housing']:.3f} kg", "texture": "Ra 3.2 general, finer where shown"}}
    # ---- requirements
    R = S_.require
    lab = "L1" if ua else "L2"
    hole0 = 16.0 if ua else 10.0                     # circle seen at the proximal joint in the plan
    hole1 = 21.0 if ua else 16.0
    R("L1", "distance", L, [{"kind": "predicate", "type": "circle", "region": region(PT, -hole0 - 0.2, -hole0 - 0.2, hole0 + 0.2, hole0 + 0.2), "radius_min": hole0 - 0.01, "radius_max": hole0 + 0.01},
                            {"kind": "predicate", "type": "circle", "region": region(PT, L - hole1 - 0.2, -hole1 - 0.2, L + hole1 + 0.2, hole1 + 0.2), "radius_min": hole1 - 0.01, "radius_max": hole1 + 0.01}],
      f"{lab} = {L:g} (joint axis to joint axis)")
    R("L2", "distance", zt - z0, [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PF(L * 0.5 + 3, z0))},
                                  {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PF(L * 0.5 + 3, zt))}],
      ("ua_h - cover 3 = 27" if ua else "fa_h - cover 3 = 17") + " (tray height, section A-A)", provenance="derived")
    R("L3", "count", None, [{"kind": "predicate", "type": "circle", "region": region(PT, -R0 - 5, -R0 - 5, L + R1 + 5, R0 + 5, 0.1),
                             "radius_min": 1.64, "radius_max": 1.66}], f"{n_sc} cover screw holes M4 (drill 3.3)", exact=n_sc)
    if ua:
        R("L4", "count", None, [{"kind": "predicate", "type": "circle", "region": region(PB, -40, -40, 40, 40, 0.1), "radius_min": 2.24, "radius_max": 2.26}],
          "6 x 4.5 on PCD 68 (theta-1 shaft flange)", exact=6)
        R("L5", "diameter", 42.0, [{"kind": "predicate", "type": "circle", "region": region(PT, -21.2, -21.2, 21.2, 21.2), "radius_min": 20.99, "radius_max": 21.01}],
          "61806 bearing seat D = 42 (ISO 15)")
    else:
        R("L4", "diameter", 32.0, [{"kind": "predicate", "type": "circle", "region": region(PT, L - 16.2, -16.2, L + 16.2, 16.2), "radius_min": 15.99, "radius_max": 16.01}],
          "61804 bearing seat D = 32 (ISO 15)")
        R("L5", "distance", 30.0, [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PF(-15, 62.0), False)},
                                   {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PF(15, 62.0), False)}], "spigot 30 = 61806 bore (ISO 15)")
    return sh, mcp


def wrh003():
    return link_sheet("WRH-003", "ua")


def wrh004():
    return link_sheet("WRH-004", "fa")

# ================================================================================================ WRH-005 arm assembly
ARM_ITEMS = [  # item, qty, designation, reference / standard, material, part ids (for the mass)
    (1, 1, "Upper arm housing", "WRH-003", "Al 6061-T6"), (2, 1, "Upper arm cover", "match-machined with 1", "Al 6061-T6"),
    (3, 1, "Forearm housing", "WRH-004", "Al 6061-T6"), (4, 1, "Forearm cover", "-", "Al 6061-T6"),
    (5, 1, "Wrist shaft with blade flange", "-", "Al 6061-T6"), (6, 1, "End effector blade", "WRH-002", "Alumina 99.5 %"),
    (7, 1, "Blade clamp bar 48 × 56 × 3", "-", "SS 304"), (8, 3, "Contact pad " + DIAM + "8 × 1.5", "-", "Alumina 99.5 %"),
    (9, 1, "Elbow post", "-", "SS 304"), (10, 1, "Pulley P1 " + DIAM + "50", "-", "Al 6061-T6"),
    (11, 1, "Pulley P2 " + DIAM + "50", "-", "Al 6061-T6"), (12, 1, "Pulley P3 " + DIAM + "28", "-", "Al 6061-T6"),
    (13, 1, "Pulley P4 " + DIAM + "56", "-", "Al 6061-T6"), (14, 1, "Steel band 6 × 0.2, P1-P2", "-", "SS 304"),
    (15, 1, "Steel band 3 × 0.2, P3-P4", "-", "SS 304"), (16, 3, "Deep groove ball bearing 61806", "ISO 15", "Bearing steel"),
    (17, 2, "Deep groove ball bearing 61804", "ISO 15", "Bearing steel"), (18, 1, "Drive cap", "-", "Al 6061-T6"),
    (19, 1, "Theta-1 hollow shaft", "WRH-012, item of 21", "17-4PH"), (20, 1, "Theta-2 shaft", "WRH-013, item of 21", "17-4PH"),
    (21, 1, "Drive unit (Z, seals, motors)", "WRH-006", "see WRH-006"), (22, 7, "Socket head cap screw M3 × 10", "ISO 4762", "A2-70"),
    (23, 6, "Socket head cap screw M4 × 10", "ISO 4762", "A2-70"), (24, 8, "Countersunk screw M4 × 10", "ISO 10642", "A2-70"),
    (25, 5, "Countersunk screw M4 × 8", "ISO 10642", "A2-70"), (26, 6, "Socket head cap screw M6 × 45", "ISO 4762", "A2-70"),
    (27, 8, "Socket head cap screw M8 × 25", "ISO 4762", "A2-70"), (28, 2, "Dowel pin 3 × 8", "ISO 8734", "Steel, hardened"),
]




def balloon_row(sh, P, items, y_paper, gap=11.5, x_min=30.0, x_max=640.0):
    S = sh.S
    pts = sorted([(P(*t)[0] / S, n, P(*t)) for n, t in items])
    xs = [p[0] for p in pts]
    for i in range(1, len(xs)):                       # push right to keep the gap
        xs[i] = max(xs[i], xs[i - 1] + gap)
    shift = max(0.0, xs[-1] - x_max)
    xs = [x - shift for x in xs]
    for i in range(len(xs) - 2, -1, -1):              # then pull left if pushed past the end
        xs[i] = min(xs[i], xs[i + 1] - gap)
    xs = [max(x, x_min) for x in xs]
    for x, (_, n, tgt) in zip(xs, pts):
        balloon(sh, n, (x * S, y_paper * S), tgt)


def wrh005():
    S = 2.0
    sh = Sheet("WRH-005", "TRANSFER ROBOT ARM ASSEMBLY", "A1", S)
    L1, L2, dw = D["L1"], D["L2"], D["d_w"]
    PS = sh.view("arm_sec_a", 210.0, 1005.0)
    PP = sh.view("arm_plan", 210.0, 670.0)
    sh.label("A-A", PS(450, 132))
    # adjacent parts (ISO 128 05.1): TC floor and the wafer on the pads
    sh.line(PS(-220, 0), PS(420, 0), "PHANTOM")
    sh.line(PS(-220, -30), PS(420, -30), "PHANTOM")
    sh.text("TRANSFER CHAMBER FLOOR (ADJACENT PART)", PS(170, 4), h=2.5, align="BOTTOM_LEFT", move=90.0)
    wx = L1 + L2 + dw
    sh.line(PS(wx - 150, D["z_tp"]), PS(wx + 150, D["z_tp"]), "PHANTOM")
    sh.line(PS(wx - 150, D["z_tp"] + D["wafer_t"]), PS(wx + 150, D["z_tp"] + D["wafer_t"]), "PHANTOM")
    sh.msp.add_circle(PP(wx, 0), 150.0, dxfattribs={"layer": "PHANTOM"})
    for P_ in (PS, PP):
        sh.line(P_(wx, -12 if P_ is PP else 100), P_(wx, 12 if P_ is PP else 125), "CENTER")
    sh.line(PP(-140, 0), PP(L1 + L2 + 300, 0), "CENTER")
    sh.cutting_plane(PP(-150, 0), PP(L1 + L2 + 300, 0), "A", (0, 1))
    # ---- functional dimensions (heights from the chamber floor in the section, lengths in the plan)
    xr = L1 + L2 + 330
    for i, z in enumerate((D["ua_z0"], D["fa_z0"], D["z_tp"])):
        sh.dim_lin(PS(420, 0), PS(xr - 40, z), base=PS(xr + 16 * (i + 1), 0), angle=90)
    sh.dim_lin(PP(0, 0), PP(L1, 0), base=PP(0, -150), angle=0)
    sh.dim_lin(PP(L1, 0), PP(L1 + L2, 0), base=PP(0, -150), angle=0)
    sh.dim_lin(PP(L1 + L2, 0), PP(wx, 0), base=PP(0, -150), angle=0)
    # ---- details
    k = 4.0                                     # details 2:1 on a 1:2 sheet
    for name, ox, oy, letter, cen, rr in (("arm_det_e", 280.0, -24.0, "E", (0, 54), 48.0), ("arm_det_c", -510.0, -72.0, "C", (L1, 71), 45.0),
                                          ("arm_det_d", -1370.0, -192.0, "D", (L1 + L2 + 15, 97), 55.0)):
        P = sh.view(name, ox, oy, k=k)
        c = VIEWS[name]["clip"]
        sh.label(f"{letter} (2:1)", P((c[0] + c[2]) / 2, c[3] + 3))
        sh.detail_circle(PS(*cen), rr, letter)
        if letter == "E":
            sh.dim_lin(P(-21, 59), P(21, 59), base=P(0, 69), angle=0, k=k, text=DIAM + "<> H7")
            sh.dim_lin(P(-15, 45), P(15, 45), base=P(0, 40), angle=0, k=k, text=DIAM + "<> k5")
        elif letter == "C":
            sh.dim_lin(P(L1 - 21, 77), P(L1 + 21, 77), base=P(L1, 101), angle=0, k=k, text=DIAM + "<> H7")
            sh.dim_lin(P(L1 - 15, 52.5), P(L1 + 15, 52.5), base=P(L1, 41), angle=0, k=k, text=DIAM + "<> k5")
        else:
            sh.dim_lin(P(L1 + L2 - 16, 101), P(L1 + L2 + 16, 101), base=P(L1 + L2, 114.5), angle=0, k=k, text=DIAM + "<> H7")
            sh.dim_lin(P(L1 + L2 - 10, 82), P(L1 + L2 + 10, 82), base=P(L1 + L2, 80), angle=0, k=k, text=DIAM + "<> k5")
    # ---- balloons (ISO 6433)
    sec_left = [(10, (-22, 64)), (16, (18, 55.5)), (18, (60, 20)), (19, (26, -100)), (20, (0, -110)), (21, (-95, -120)),
                (23, (31, 54)), (26, (80, 35)), (27, (109, -20)), (1, (150, 50))]
    sec_right = [(2, (160, 76.5)), (14, (200, 64)), (9, (L1, 86)), (22, (L1, 43.5)), (11, (L1 + 20, 64)), (12, (L1 + 11, 91.5)),
                 (25, (L1 - 29, 99.5)), (3, (450, 82.5)), (15, (480, 91.5)), (4, (500, 99.5)), (17, (L1 + L2 + 13, 85.5)),
                 (5, (L1 + L2 - 15, 104)), (13, (L1 + L2 + 20, 91.5)), (7, (L1 + L2 + 16, 110.5)), (8, (L1 + L2 + 60, 109.5)),
                 (6, (L1 + L2 + 120, 107.75))]
    # balloons in rows, each near its target and sorted so the leaders do not cross (ISO 6433)
    balloon_row(sh, PS, sec_left, 566.0)
    balloon_row(sh, PS, sec_right, 470.0)
    balloon_row(sh, PP, [(24, (105, 36.2)), (28, (L1 + L2, 22))], 415.0)
    sh.notes = ["1  Links shown in line (theta1 = theta2 = 0), a drawing position outside the working range. Working poses, "
                "interference and clearances: cad/checks.json (212 poses, no interference).",
                "2  Fasteners, dowels and solid shafts not sectioned (ISO 128-44). Bearings in simplified representation (ISO 8826-1).",
                "3  Fits: bearing seats " + DIAM + "42 H7 / " + DIAM + "32 H7 in the housings, shafts " + DIAM + "30 k5 / " + DIAM + "20 k5.",
                "4  P1:P2 = 1:1, P3:P4 = 1:2: the wrist turns -theta2/2 relative to the forearm and keeps the blade radial.",
                "5  Stainless fasteners A2-70 (ISO 3506-1); no thread-locking compound inside the vacuum chamber.",
                "6  Adjacent parts (transfer chamber floor, wafer " + DIAM + "300 SEMI M1) in long-dash double-dotted narrow lines (ISO 128).",
                f"7  Moving masses from the CAD: upper arm group {MP['upper_arm']['mass_kg']:.3f} kg, forearm group {MP['forearm']['mass_kg']:.3f} kg, "
                f"wrist and blade {MP['wrist']['mass_kg'] + MP['blade']['mass_kg'] + MP['pads']['mass_kg']:.3f} kg."]
    parts = [[str(n), str(q), des, ref, mat] for (n, q, des, ref, mat) in ARM_ITEMS]
    mass = sum(MP[g]["mass_kg"] for g in ("upper_arm", "forearm", "wrist", "blade", "pads"))
    mcp = {"title": {"title": "TRANSFER ROBOT ARM ASSEMBLY", "subtitle": "2-link arm, belt-slaved wrist, alumina blade", "drawing_no": "WRH-005",
                     "scale": "1:2, 2:1", "material": "see parts list", "mass": f"{mass:.2f} kg (arm)", "doctype": "Assembly drawing",
                     "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "see part drawings"},
           "parts": parts, "notes_width": 74}
    # requirements: centre lines of the joint axes in section A-A, transfer plane height
    R = sh.require
    def axis(x):
        return {"kind": "predicate", "type": "line", "layer": "CENTER", "region": region(PS, x, -145, x, 135, 2.0)}
    R("E1", "distance", L1, [axis(0.0), axis(L1)], "L1 = 300 (shoulder to elbow axis)")
    R("E2", "distance", L2, [axis(L1), axis(L1 + L2)], "L2 = 300 (elbow to wrist axis)")
    R("E3", "distance", dw, [axis(L1 + L2), axis(wx)],
      "d_w = 190 (wrist axis to wafer centre)")
    R("E4", "distance", D["z_tp"], [{"kind": "predicate", "type": "line", "layer": "PHANTOM", "region": region(PS, -221, -0.1, 421, 0.1, 0.1)},
                                    {"kind": "predicate", "type": "line", "layer": "PHANTOM", "region": region(PS, wx - 151, D["z_tp"] - 0.01, wx + 151, D["z_tp"] + 0.01, 0.1)}],
      "z_tp = 110 (transfer plane above the chamber floor)")
    return sh, mcp

# ================================================================================================ WRH-001 general arrangement
GA_ITEMS = [(1, 1, "Transfer chamber body", "-", "Al 6061-T6"), (2, 1, "Transfer chamber lid with viewport", "BF33 glass 120 × 10", "Al 6061-T6"),
            (3, 5, "Slit valve, opening 336 × 50", "SMC XGTP class", "Al 6061-T6"), (4, 3, "Process chamber body", "-", "Al 6061-T6"),
            (5, 3, "Process chamber lid, gas inlet KF16", "ISO 2861", "Al 6061-T6"), (6, 3, "Showerhead", "-", "Al 6061-T6"),
            (7, 3, "Electrostatic chuck " + DIAM + "298, edge ring", "-", "Alumina 99.5 % / Al"), (8, 3, "Lift pin assembly, 3 pins", "-", "SS 304"),
            (9, 2, "Load lock body", "-", "Al 6061-T6"), (10, 2, "Load lock lid", "-", "Al 6061-T6"), (11, 2, "Powered door, L-motion (EFEM side)", "WRH-017, items 9, 10", "Al 6061-T6"),
            (12, 2, "Cassette elevator", "-", "SS 304"), (13, 2, "Wafer cassette, 25 slots, pitch 10", "SEMI E1.9 pitch", "Al 6061-T6"),
            (14, 1, "Transfer robot", "WRH-005", "see WRH-005"), (15, 53, "Wafer " + DIAM + "300", "SEMI M1", "Silicon"),
            (16, 1, "Transfer chamber frame, welded", "EN 10219-2 80 × 80 × 4", "S235JRH"),
            (17, 6, "Stand, welded (3 PM, 2 LL, gas box)", "EN 10219-2 80 × 80 × 4", "S235JRH"),
            (18, 29, "Levelling foot M16, pad " + DIAM + "60", "-", "SS 304"),
            (19, 4, "Turbopump DN100 ISO-K (envelope)", "ISO 1609", "Al"),
            (20, 5, "Viewport " + DIAM + "120 × 10, clamp ring", "6 × M5, PCD 146", "BF33 / Al 6061-T6"),
            (21, 3, "Pendulum control valve DN100 (envelope)", "VAT 653, ISO-F (ISO 1609)", "Al 6061"),
            (22, 2, "Dry pump nXR30i / nXR90i (envelope)", "Edwards nXRi, ISO 2861", "-"),
            (23, 2, "Angle valve DN40, pneumatic (envelope)", "Pfeiffer ESV type, ISO 2861", "SS 304"),
            (24, 7, "Vacuum lines DN16 / DN25 / DN40, welded", "ISO 2861 (ISO-KF)", "SS 304L"),
            (25, 7, "Pressure gauge (envelope)", "PKR 361, CDG045D, 901P", "-"),
            (26, 3, "Reducer DN40 / DN16, conical", "ISO 2861 (ISO-KF)", "SS 304"),
            (27, 12, "Lifting eye bolt M8, 3 per TC and PM lid", "DIN 580 - M8 - A4", "Stainless A4"),
            (28, 1, "Gas box (envelope), 3 gas lines 6.35 × 0.89", "INFICON 211-362, ISO 2861", "SS 304 / 316L")]


def rot(x, y, deg):
    a = math.radians(deg)
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


def wrh001():
    S = 10.0
    sh = Sheet("WRH-001", "CLUSTER TOOL GENERAL ARRANGEMENT", "A2", S)
    rst = D["r_st"]
    ang = {s_["name"]: s_["angle_deg"] for s_ in design.stations()}
    PL = sh.view("ga_plan", 1400.0, 2500.0, mark_min_r=40.0)
    PA = sh.view("ga_sec_a", 3710.0, 3450.0, mark_min_r=40.0)
    sh.label("B-B", PL(-510, 1380))
    sh.label("A-A", PA(-100, 580))
    # axes and the robot swing envelope (r_ret + wafer radius)
    for a in ang.values():
        sh.line(PL(0, 0), PL(*rot(rst + 340, 0, a)), "CENTER")
    sh.line(PL(-120, 0), PL(1000, 0), "CENTER")
    sh.msp.add_circle(PL(0, 0), D["r_ret"] + D["wafer_d"] / 2, dxfattribs={"layer": "PHANTOM"})
    sh.cutting_plane(PL(0, -1010), PL(0, 1010), "A", (-1, 0))
    sh.cutting_plane(PA(-1000, 121), PA(980, 121), "B", (0, -1))
    # plan dimensions
    p3 = rot(rst, 0, ang["PM3"])
    sh.dim_al(PL(0, 0), PL(*p3), -70.0)
    sh.dim_ang(PL(0, 0), PL(*rot(300, 0, ang["PM3"])), PL(*rot(300, 0, ang["PM2"])), base=PL(*rot(330, 0, 54)), text="5× <>")
    sh.dim_ang(PL(0, 0), PL(300, 0), PL(*rot(300, 0, ang["PM3"])), base=PL(*rot(420, 0, 9)))
    sh.dim_rad(PL(0, 0), D["r_ret"] + D["wafer_d"] / 2, 252.0)
    sh.dim_lin(PL(0, 0), PL(-250, D["tc_apothem"]), base=PL(-300, 0), angle=90)
    sh.dim_lin(PL(-250, D["tc_apothem"]), PL(-250, D["tc_apothem"] + D["tc_wall"]), base=PL(-300, 0), angle=90)
    a_ll = ang["LL-A"]
    q1, q2 = rot(380, -168, a_ll), rot(380, 168, a_ll)
    sh.dim_al(PL(*q1), PL(*q2), 140.0)
    c1 = rot(rst, 0, ang["PM1"])
    sh.dim_dia(PL(*c1), D["pm_d"] / 2, 100.0, text=DIAM + "<>")
    b1, b2 = rot(460, 240, ang["LL-B"]), rot(900, 240, ang["LL-B"])
    sh.dim_al(PL(*b1), PL(*b2), -160.0)
    # section A-A dimensions (u = y, v = z)
    ypm = D["tc_apothem"] + 15
    sh.dim_lin(PA(395, 0), PA(395, D["slit_z0"]), base=PA(300, 0), angle=90)
    sh.dim_lin(PA(395, D["slit_z0"]), PA(395, D["slit_z0"] + D["slit_h"]), base=PA(300, 0), angle=90)
    sh.dim_lin(PA(200, 0), PA(200, D["tc_h"]), base=PA(150, 0), angle=90)
    sh.dim_lin(PA(rst - 149, D["chuck_z1"]), PA(rst + 149, D["chuck_z1"]), base=PA(rst, -120), angle=0, text=DIAM + "<>")
    # balloons, ISO 6433
    plan_items = [(1, (250, 395)), (3, rot(435, 200, ang["PM3"])), (4, rot(915, 0, ang["PM3"])), (7, rot(840, 0, ang["PM1"])),
                  (9, rot(885, 100, ang["LL-B"])), (11, rot(900, -100, ang["LL-B"])), (13, rot(680, 164, ang["LL-B"])),
                  (14, (-86, 122)), (15, (60, 700)), (21, rot(rst, -300, ang["PM3"])),
                  (22, (775.0, -360.0)), (24, rot(rst + D["ll_port_dx"], -347.3, ang["LL-A"])),     # backing pump; LL roughing line
                  (25, rot(660, 412, ang["PM3"])), (26, rot(690, 318, ang["PM1"]))]                   # PM gauge and its reducer
    for n, t in plan_items:
        r_ = math.hypot(*t)
        c = (t[0] / r_ * 1070.0, t[1] / r_ * 1070.0)
        balloon(sh, n, PL(*c), PL(*t))
    # section balloons: a row above the view and a row below the feet (z = -900), leaders clear of the feet
    sec_top = [(10, -560, (-550, 365)), (2, 220, (300, 215)), (6, 560, (rst - 100, 305)), (5, 820, (rst + 120, 335)),
               (8, 960, (rst + 80, 60)), (20, 1100, (959, 240)), (25, -420, (-262, 400)), (27, 390, (374, 382)),   # 27: PM1 eye bolt
               (28, 1240, (1200, 400))]                                                                      # 28: gas box top
    sec_low = [(23, -900, (-700, -380)), (12, -760, (-550, -300)), (16, -520, (-420, -560)), (19, -250, (-250, -300))]
    for rows, y_b in ((sec_top, 580), (sec_low, -1040)):
        for n, xb, t in rows:
            balloon(sh, n, PA(xb, y_b), PA(*t))
    for n, c, t in ((17, (1420, -420), (1290, -500)), (18, (1420, -700), (1280, -893))):     # right of the view, above the parts list
        balloon(sh, n, PA(*c), PA(*t))
    sh.notes = ["1  Plan B-B cut at z = 121 (through the slits, above the wafer on the blade); section A-A on the plane x = 0 through PM2 and the robot axis. "
                "Robot in PM2 at Z high with a wafer; wafers on the lift pins in PM1 and PM3. Fasteners not shown.",
                "2  z = 0 on the transfer-chamber floor; transfer plane z = 110 (wafer underside on the pads), Z stroke 10.",
                "3  Station radius 680, 5 stations at 72 deg; robot swing envelope R350 (wafer edge at the retracted radius).",
                "4  Interference over 212 working poses and the clearances: cad/checks.json. Robot details: WRH-005.",
                "5  Material Al 6061-T6 unless stated in the parts list. Vacuum seals: O-rings 5.33 (ISO 3601), grooves 7.2 × 4.0.",
                "6  Floor 900 below the TC floor. Frames and stands welded from EN 10219-2 80 × 80 × 4, S235JRH, painted. "
                "Turbopumps drawn as envelopes on ISO 1609 DN100 ISO-K ports; envelope sizes are estimates (cad/design.py, pumping). "
                "Under each process module a pendulum control valve DN100 (VAT series 653, ISO-F, face to face 70) sits between "
                "the port and the pump, also an envelope; its gate pocket and actuator show beyond the module in plan B-B.",
                "7  Backing: dry pump nXR30i in the gap at 342 deg; header DN25 at z = -525 under the three process modules, "
                "DN16 branches from the four turbopump outlets. Load-lock roughing: dry pump nXR90i in the gap at 198 deg; DN40 line "
                "at z = -470 from a pneumatic angle valve DN40 under each load lock. Welded 304L tube 19.05 / 25.4 / 38.1 × 1.65, bends R = 2 × OD, ISO-KF "
                "joints (clamps and centring rings not shown). Pump-down of one load lock to 1 hPa about 22.6 s (cad/design.py, roughing).",
                "8  Gauges (envelopes): TC lid full-range PKR 361 (KF25) and capacitance CDG045D (KF16); each process "
                "module a CDG045D on its KF40 side port through the reducer, the pressure for the pendulum valve; each load lock an "
                "MKS 901P on a KF16 port in the +y side wall. Gauge and valve cables (12 × LiYCY 8 × 0.25, 7 junction boxes): "
                "3D model only (cad/design.py, gauges, sig_cables).",
                "9  Hoist points: 3 eye bolts DIN 580 M8 per TC and PM lid, 3-leg sling at most 45 deg. TC lid 50.8 kg, PM lid with "
                "showerhead 23.2 kg, both over the NIOSH hand-lift limit (cad/checks.json).",
                "10  Process gas: one 316L line 6.35 × 0.89 per process module, from the gas box beside the PM2 viewport over the "
                "lids at z = 480 to the lid inlet through a DN 16 ISO-KF / 1/4 in VCR adaptor (INFICON 211-362). Bends R19.05; "
                "clamps every 914 at most: one STAUFF clamp mid-way on the 1299 PM3 run, post on the PM2 lid (2 × M6). "
                "Gas box 620 × 300 × 500: estimated envelope (cad/design.py, gas).",
                "11  EFEM and powered load-lock doors: WRH-017. Drive cables: WRH-018."]
    parts = [[str(n), str(q), des, ref, mat] for (n, q, des, ref, mat) in GA_ITEMS]
    m_tot = sum(MP[g]["mass_kg"] for g in ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette", "drive", "hub",
                                           "upper_arm", "forearm", "wrist", "blade", "pads", "support", "pumps", "gas"))
    mcp = {"title": {"title": "CLUSTER TOOL GENERAL ARRANGEMENT", "subtitle": "1 transfer chamber, 3 process modules, 2 load locks",
                     "drawing_no": "WRH-001", "scale": "1:10", "material": "see parts list", "mass": f"{m_tot:.0f} kg", "doctype": "General arrangement",
                     "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "see part drawings"},
           "parts": parts, "notes_width": 74, "notes_at": (270.0, 200.0)}
    R = sh.require
    pm1, pm3 = rot(rst, 0, ang["PM1"]), rot(rst, 0, ang["PM3"])
    ring = lambda c: {"kind": "predicate", "type": "circle", "region": region(PL, c[0] - 171, c[1] - 171, c[0] + 171, c[1] + 171, 1.0),
                      "radius_min": 169.9, "radius_max": 170.1}
    R("G1", "distance", 2 * rst * math.sin(math.radians(72)), [ring(pm1), ring(pm3)],
      "r_st = 680, stations 144 deg apart (PM1, PM3): 2 r_st sin 72 = 1293.4", provenance="derived")
    R("G2", "count", None, [{"kind": "predicate", "type": "circle", "region": region(PL, -1000, -1000, 1000, 1000, 1.0), "radius_min": 169.9, "radius_max": 170.1}],
      "edge rings 340 visible in full in PM1 and PM3 (PM2 under the robot)", exact=2)
    R("G3", "distance", D["slit_w"], [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PL(-168, 395), False, 0.2)},
                                      {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PL(168, 395), False, 0.2)}],
      "SMC XGTP 300 mm slit valve opening 336 (PM2 port in the TC wall)")
    R("G4", "radius", D["r_ret"] + D["wafer_d"] / 2, [{"kind": "predicate", "type": "circle", "layer": "PHANTOM", "region": region(PL, -360, -360, 360, 360, 1.0)}],
      "swing envelope r_ret + wafer_d / 2 = 350", provenance="derived")
    R("G5", "distance", D["slit_h"], [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PA(395, D["slit_z0"]), True, 0.2)},
                                      {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PA(395, D["slit_z0"] + D["slit_h"]), True, 0.2)}],
      "SMC XGTP slit opening height 50 (TC wall at PM2, section A-A)")
    return sh, mcp


# ================================================================================================ WRH-017 EFEM arrangement
EF_ITEMS = [(1, 1, "EFEM enclosure, sheet 2 (envelope)", "estimate, cad/design.py", "SS 304"),
            (2, 2, "Door insert 500 × 470 × 25, open 380 × 360", "-", "Al 6061-T6"),
            (3, 3, "FOUP load port (envelope)", "TDK TAS300 Type-E4", "-"),
            (4, 3, "FOUP, 25 wafers (envelope)", "Entegris A300", "PC"),
            (5, 1, "Atmospheric robot, R / T / W / Z (envelope)", "Tazmo MTE-D (candidate)", "-"),
            (6, 1, "Robot track 1500 with carriage (envelope)", "estimate, cad/design.py", "Al 6061-T6"),
            (7, 1, "Fan filter unit 1500 × 800 × 250 (envelope)", "estimate, cad/design.py", "SS 304"),
            (8, 2, "Load lock", "WRH-001, items 9 to 13", "see WRH-001"),
            (9, 2, "Door gate 440 × 420 × 20, L-motion", "VAT series 07.0 type", "Al 6061-T6"),
            (10, 2, "Door actuator (envelope)", "estimate, cad/design.py", "-")]


def wrh017():
    S = 10.0
    sh = Sheet("WRH-017", "EFEM ARRANGEMENT", "A2", S)
    yb, yr, hw = D["efem_bolts_y"], D["efem_track_y"], D["efem_w"] / 2
    lpw, lpd, pitch = D["efem_lp_w"], D["efem_lp_d"], D["efem_lp_pitch"]
    zf = D["floor_z"]
    PL = sh.view("efem_plan", 1400.0, 4000.0, mark_min_r=40.0)
    PA = sh.view("efem_sec_a", 5300.0, 2550.0, mark_min_r=40.0)
    sh.label("B-B", PL(0, -130))
    sh.label("A-A", PA(-1300, D["efem_z1"] + 300))
    sh.cutting_plane(PL(0, -330), PL(0, yb - lpd - 60), "A", (-1, 0))
    sh.cutting_plane(PA(yb - lpd - 110, 121), PA(-330, 121), "B", (0, -1))
    sh.line(PL(-hw - 60, yr), PL(hw + 60, yr), "CENTER")                       # track line
    # plan dimensions
    sh.dim_lin(PL(-hw, yb), PL(hw, yb), base=PL(0, yb - lpd - 190), angle=0)
    sh.dim_lin(PL(0, yb - lpd), PL(pitch, yb - lpd), base=PL(0, yb - lpd - 110), angle=0)
    sh.dim_lin(PL(-pitch - lpw / 2, yb - lpd), PL(-pitch + lpw / 2, yb - lpd), base=PL(0, yb - lpd - 110), angle=0)
    sh.dim_lin(PL(hw, yb), PL(hw, yr), base=PL(hw + 110, 0), angle=90)
    sh.dim_lin(PL(hw, yr), PL(hw, D["efem_rear_y"]), base=PL(hw + 110, 0), angle=90)
    sh.dim_lin(PL(-hw, yb), PL(-hw, yb - lpd), base=PL(-hw - 110, 0), angle=90)
    # section dimensions (u = y, v = z)
    sh.dim_lin(PA(yb - lpd, zf), PA(yb - lpd, 0.0), base=PA(yb - lpd - 110, 0), angle=90)
    sh.dim_lin(PA(yb, zf), PA(yb, D["efem_z1"]), base=PA(yb - lpd - 220, 0), angle=90)
    sh.dim_lin(PA(yb - lpd, D["efem_foup_h"]), PA(yb - lpd, 0.0), base=PA(yb - lpd - 110, 0), angle=90)
    # balloons, ISO 6433
    for n, c, t in ((1, (-1000, -1450), (-hw, -1450)), (3, (-1000, -2200), (-pitch - 200, -2240)), (4, (-1000, -1950), (-pitch - 150, -1950)),
                    (5, (1100, -1130), (90, -1290)), (6, (1100, -1500), (700, -1330)), (2, (1100, -560), (700, -660)),
                    (8, (1100, -330), (600, -500)), (9, (-1000, -700), rot(935, 120, 234.0)), (10, (-1000, -1000), rot(1040, -30, 234.0))):
        balloon(sh, n, PL(*c), PL(*t))
    for n, c, t in ((7, (-600, 1150), (-960, 1125)), (1, (-600, 800), (-900, 760)), (5, (-1500, 520), (-1250, 70)),
                    (8, (-350, 680), (-480, 380))):
        balloon(sh, n, PA(*c), PA(*t))
    sh.notes = ["1  EFEM in front of the two load locks of the cluster tool WRH-001; plan B-B cut at z = 121 as on WRH-001, section A-A on "
                "the plane x = 0. z = 0 on the transfer-chamber floor, floor at z = -900. Robot at its home pose at x = 0, no wafer.",
                "2  Every EFEM part is an envelope. Load port: TDK TAS300 Type-E4 leaflet (July 2018): width 472, 493 in front of the BOLTS "
                "plane, horizontal datum plane 900 above the floor, BOLTS opening 416 × 1189. FOUP: Entegris A300, 426 × 355 × 338, 8.2 kg "
                "with 25 wafers. Load-port pitch 505 is an estimate (cad/design.py, efem).",
                "3  Robot: Tazmo MTE-D as a candidate, arm reach 480 (excluding the end effector), Z stroke 330, independent wrist axis W; body and link sizes are "
                "estimates. It rides a track at y = -1250 because the load-lock axes diverge at 72 deg. Wrist to wafer centre 300.",
                "4  Reach from the track line to the wrist: 457.2 at a load lock (wafer at the cassette centre), 457.5 at a docked FOUP; "
                "track stroke needed 1152 of 1200. A wafer turns about the wrist on R450 inside the 916 deep enclosure (cad/checks.json, efem).",
                "5  The two rear walls lie on the planes r = 925 of the load locks; a 25 door insert closes each to the lock body. "
                "Powered door on the EFEM side of each lock: gate 440 × 420 × 20 sealing on the insert, L-motion 25 off the seal "
                "and 400 down (VAT series 07.0 type, open and close at most 1 s each); open gate 23 from the wall, actuator 90 from "
                "the robot reaching into the lock. The end effector, wafer mapping, an aligner, the enclosure frame and the "
                "facility connections are not modelled."]
    parts = [[str(n), str(q), des, ref, mat] for (n, q, des, ref, mat) in EF_ITEMS]
    mcp = {"title": {"title": "EFEM ARRANGEMENT", "subtitle": "Enclosure, 3 load ports, track robot; front end of WRH-001",
                     "drawing_no": "WRH-017", "scale": "1:10", "material": "see parts list", "mass": f"{MP['efem']['mass_kg']:.0f} kg",
                     "doctype": "General arrangement", "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "-"},
           "parts": parts, "notes_width": 74, "notes_at": (255.0, 150.0)}
    R = sh.require
    vline = lambda x, y: {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PL(x, y), False, 0.2)}
    R("F1", "distance", D["efem_w"], [vline(-hw, -1500.0), vline(hw, -1500.0)], "efem_w = 1600 (outside width of the enclosure, plan B-B)")
    R("F2", "distance", pitch, [vline(-lpw / 2, yb - lpd + 40.0), vline(pitch - lpw / 2, yb - lpd + 40.0)],
      "efem_lp_pitch = 505 (left edges of load ports 2 and 3, plan B-B)")
    fw = D["efem_foup_w"] / 2
    R("F3", "distance", D["efem_foup_w"], [vline(-fw, yb - 200.0), vline(fw, yb - 200.0)], "efem_foup_w = 426 (FOUP on load port 2, plan B-B; Entegris A300)")
    return sh, mcp


# ================================================================================================ WRH-018 drive cable routing
CB_ITEMS = [(1, 1, "Electronics box with board WRH-E01", "WRH-016, WRH-E02", "Al 6061-T6"),
            (2, 1, "Cable gland M20 × 1.5 with insert 2 × 6", "LAPP SKINTOP ST-M, DIX-M", "PA"),
            (3, 1, "CAN cable 1 × 2 × 0.22, " + DIAM + "5.7", "LAPP UNITRONIC BUS CAN", "-"),
            (4, 1, "Supply cable 3 G 0.75, " + DIAM + "5.7", "LAPP OLFLEX CLASSIC 110", "-"),
            (5, 1, "Terminal box 120 × 60 × 160 (envelope)", "estimate, cad/design.py", "Al"),
            (6, 1, "Transfer chamber frame, leg at 54 deg", "WRH-001, item 16", "S235JRH"),
            (7, 1, "Drive housing", "WRH-007", "Al 6061-T6")]


def wrh018():
    S = 2.0
    sh = Sheet("WRH-018", "DRIVE CABLE ROUTING", "A1", S)
    PL = sh.view("cab_plan", 300.0, 500.0, mark_min_r=3.0)
    PB = sh.view("cab_back", 1120.0, 1040.0, mark_min_r=3.0)          # view from +y: u = -x, v = z
    sh.label("B-B", PL(90, 420))
    sh.label("VIEW A", PB(-90, 0))
    sh.cutting_plane(PB(-345, -200), PB(165, -200), "B", (0, -1))
    sh.dim_lin(PL(95, 135), PL(180, 135), base=PL(0, 95), angle=0)
    sh.dim_lin(PL(-95, 160), PL(95, 160), base=PL(0, 200), angle=0)
    sh.dim_lin(PB(-272, -300), PB(-272, -140), base=PB(-310, 0), angle=90)
    sh.dim_lin(PB(95, -462), PB(95, -262), base=PB(125, 0), angle=90)
    for n, c, t_ in ((1, (-125, 250), (-60, 150)), (2, (150, 45), (112, 126)), (5, (305, 190), (245, 250)), (6, (305, 370), (262, 352)),
                     (7, (-125, -120), (-80, -60))):
        balloon(sh, n, PL(*c), PL(*t_))
    for n, c, t_ in ((1, (130, -210), (60, -290)), (2, (-60, -230), (-110, -352)), (3, (-375, -300), (-150, -356)), (4, (-375, -430), (-150, -368)),
                     (5, (-310, -90), (-240, -170))):
        balloon(sh, n, PB(*c), PB(*t_))
    ck = json.loads((CAD / "checks.json").read_text())["summary"]["cables"]
    sh.notes = ["1  Cables from the electronics box of the drive unit (WRH-006, WRH-016) to a terminal box on the transfer-chamber frame leg at "
                "54 deg (between PM2 and PM3). Plan B-B cut at z = -200, view A from +y; z = 0 on the transfer-chamber floor.",
                "2  The box and the drive housing are fixed, so both cables are laid fixed: no drag chain. Both pass the one M20 gland "
                "(LAPP SKINTOP ST-M 20 × 1.5) through a SKINTOP DIX-M insert 2 × 6, CAN above, supply below, 7 apart (estimate).",
                "3  CAN: LAPP UNITRONIC BUS CAN 1 × 2 × 0.22, 120 ohm, to J8 / J9 of the board. Supply: LAPP OLFLEX CLASSIC 110 3 G 0.75, 24 V and "
                "protective earth to J1 (5 A fuse). Bend radius 46 on both (8 × 5.7 of the CAN cable).",
                f"4  Laid length {ck['length_mm']['can']:.0f} (CAN) and {ck['length_mm']['pwr']:.0f} (supply); supply loop {ck['supply_loop_resistance_ohm'] * 1e3:.1f} mohm, "
                f"{ck['supply_drop_at_fuse_current_V'] * 1e3:.0f} mV at 5 A (IEC 60228 class 5, 26 ohm/km). Clearances: cad/checks.json, cables.",
                "5  The terminal box is an estimated envelope, the hand-over to the facility supply and the host. Not modelled: the motor, encoder, "
                "brake and sensor leads inside the drive housing, the gland lock nut, cable ties, the gauge and valve cables of the cell."]
    parts = [[str(n), str(q), des, ref, mat] for (n, q, des, ref, mat) in CB_ITEMS]
    mcp = {"title": {"title": "DRIVE CABLE ROUTING", "subtitle": "Supply and CAN from the electronics box to the terminal box",
                     "drawing_no": "WRH-018", "scale": "1:2", "material": "see parts list", "mass": f"{MP['cables']['mass_kg']:.2f} kg",
                     "doctype": "Arrangement drawing", "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "-"},
           "parts": parts, "notes_width": 74, "notes_at": (330.0, 150.0)}
    R = sh.require
    R("C1", "distance", 190.0, [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PL(-95, 115), False, 0.2)},
                                {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PL(95, 115), False, 0.2)}],
      "electronics box width 190 (board 170 + 20, cad/drive.py box_size), plan B-B")
    R("C2", "distance", 160.0, [{"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PB(-200, -300), True, 0.2)},
                                {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PB(-200, -140), True, 0.2)}],
      "cab_tbox height 160 (z -300 ... -140), view A")
    return sh, mcp


SHEETS = {"WRH-001": wrh001, "WRH-002": wrh002, "WRH-003": wrh003, "WRH-004": wrh004, "WRH-005": wrh005, "WRH-017": wrh017, "WRH-018": wrh018}


def main(ids):
    for sid in ids:
        sh, mcp = SHEETS[sid]()
        finish_sheet(sid, sh, mcp)


def finish_sheet(sid, sh, mcp):
    """Frame, title block, parts list, notes, general surface texture, leaders of the GD&T frames, declutter, save."""
    if True:
        frame(sh)
        t = dict(mcp["title"])
        t.setdefault("owner", OWNER)
        x0, ytop = title_block(sh, t)
        if mcp.get("parts"):
            ytop = parts_list(sh, mcp["parts"], x0, ytop)
        from sheetlib import wrap
        nl = sum(len(wrap(n_, mcp.get("notes_width", 70))) for n_ in sh.notes)
        nx, ny = mcp.get("notes_at", (x0, ytop + 6 + 4.3 * nl + 6))
        notes_block(sh, sh.notes, nx, ny, width_chars=mcp.get("notes_width", 70))
        if mcp.get("general_texture"):                  # ISO 21920-1 general requirement: Ra x ( basic symbol )
            S0 = sh.S
            gx, gy = (x0 - 18.0) * S0, 22.0 * S0       # clear of the title block; the Ra symbol (MCP) at x0 - 48
            mcp["general_texture"]["x"], mcp["general_texture"]["y"] = (x0 - 48.0) * S0, 22.0 * S0
            sh.text("(", (gx - 7.0 * S0, gy + 2.0 * S0), h=7.0, align="BOTTOM_LEFT", move=0)
            sh.text(")", (gx + 7.5 * S0, gy + 2.0 * S0), h=7.0, align="BOTTOM_LEFT", move=0)
            c60 = 1.0 / math.tan(math.radians(60))
            sh.msp.add_lwpolyline([(gx - 5.0 * c60 * S0, gy + 5.0 * S0), (gx, gy), (gx + 10.5 * c60 * S0, gy + 10.5 * S0)], dxfattribs={"layer": "DIM"})
        keep = [(x0, 10.0, sh.W - 10.0, ytop + 2.0)] + list(mcp.get("keep_out", []))   # title block, parts list, tables
        S_ = sh.S
        fh = 3.5 / 0.6 * S_                                  # frame height (mcp_steps: text 0.6 of the frame)
        for fr in mcp.get("frames", []):               # leader from the feature control frame to the feature (ISO 1101)
            n_ch = len(("\u2300" if fr.get("diameter") else "") + f"{fr['tolerance']:g}")
            wdt = fh + (2.625 * n_ch + 2.917) * fh / 5.8333 + fh * len(fr.get("datums") or [])
            if fr.get("leader_to"):
                tx, ty = fr["leader_to"]
                if fr["x"] - 3.0 * S_ <= tx <= fr["x"] + wdt + 3.0 * S_:      # target under the frame: move the frame beside it
                    placed = [k for k in keep[1:]]
                    opts = sorted([tx - wdt - 10.0 * S_, tx + 10.0 * S_], key=lambda v: abs(v - fr["x"]))
                    for xo in opts:
                        bx_ = ((xo - 0.5 * S_) / S_, (fr["y"] - 0.5 * S_) / S_, (xo + wdt + 0.5 * S_) / S_, (fr["y"] + fh + 0.5 * S_) / S_)
                        if not any(bx_[0] < k[2] and k[0] < bx_[2] and bx_[1] < k[3] and k[1] < bx_[3] for k in placed):
                            fr["x"] = xo
                            break
                right = tx > fr["x"] + wdt
                fx = fr["x"] + wdt if right else fr["x"]
                fy = fr["y"] + fh / 2
                st = fx + (4.0 if right else -4.0) * S_
                sh.msp.add_lwpolyline([(fx, fy), (st, fy), (tx, ty)], dxfattribs={"layer": "DIM"})
                ang = math.atan2(fy - ty, st - tx)
                b_ = (tx + 3.0 * S_ * math.cos(ang), ty + 3.0 * S_ * math.sin(ang))
                n_ = (-math.sin(ang) * 0.5 * S_, math.cos(ang) * 0.5 * S_)
                hh = sh.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
                hh.set_solid_fill(color=256, style=0)
                hh.paths.add_polyline_path([(tx, ty), (b_[0] + n_[0], b_[1] + n_[1]), (b_[0] - n_[0], b_[1] - n_[1])], is_closed=True)
            keep.append(((fr["x"] - 0.5 * S_) / S_, (fr["y"] - 0.5 * S_) / S_, (fr["x"] + wdt + 0.5 * S_) / S_, (fr["y"] + fh + 0.5 * S_) / S_))
        ds = 3.5 / 0.84 * S_                                 # datum size (mcp_steps)
        for dt in mcp.get("datums", []):                     # apex at (x, y); box below, or above when flipped
            x_, y_ = dt["x"], dt["y"]
            y0_, y1_ = (y_, y_ + 2.4 * ds) if dt.get("flip") else (y_ - 2.4 * ds, y_)
            keep.append(((x_ - 0.75 * ds) / S_, y0_ / S_, (x_ + 0.75 * ds) / S_, y1_ / S_))
        for tx_ in mcp.get("textures", []):
            keep.append(((tx_["x"] - 3.5 * S_) / S_, (tx_["y"] - 1.0 * S_) / S_, (tx_["x"] + 17.0 * S_) / S_, (tx_["y"] + 11.0 * S_) / S_))
            if tx_.get("leader_to"):                          # the leader of the symbol, as a thin box
                lx, ly = tx_["leader_to"]
                keep.append((min(lx, tx_["x"]) / S_ - 0.6, min(ly, tx_["y"]) / S_ - 0.6, max(lx, tx_["x"]) / S_ + 0.6, max(ly, tx_["y"]) / S_ + 0.6))
        log = declutter(sh, keep_out=keep)
        stuck = [x for x in log if x[2] is None]
        sh.save(SRC / f"{sid}_base.dxf")
        print(sid, f"declutter: {len(log) - len(stuck)} moved, {len(stuck)} without a free place:", [(x[0], x[1]) for x in stuck])
        mcp["notes"] = sh.notes
        mcp["S"] = sh.S
        (SRC / f"{sid}_mcp.json").write_text(json.dumps(mcp, indent=1, default=list))
        (REQ / f"{sid}.json").write_text(json.dumps({"units": "mm", "items": sh.req}, indent=1))
        print(sid, "written:", len(sh.msp), "entities,", len(sh.req), "requirements")


if __name__ == "__main__":
    main(sys.argv[1:] or list(SHEETS))
