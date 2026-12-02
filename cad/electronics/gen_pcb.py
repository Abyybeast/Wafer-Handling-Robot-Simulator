#!/usr/bin/python3
"""Board WRH-E01 from netlist.py with the KiCad 7 Python API (pcbnew): outline, 4-layer stack, footprints from the
KiCad libraries with every pad on its net, placement by function, GND plane (In1), +24 V plane on part of In2.
Routing is done by our grid router (route.py); this script writes the unrouted board.

Run (system Python with pcbnew):  /usr/bin/python3 cad/electronics/gen_pcb.py  -> wrh-e01/wrh-e01-placed.kicad_pcb
"""
from __future__ import annotations

import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist  # noqa: E402

FPDIR = "/usr/share/kicad/footprints"
OUT = os.path.join(HERE, "wrh-e01")
MM = pcbnew.FromMM
W, H = 170.0, 120.0
HOLES = [(4.0, 4.0), (W - 4.0, 4.0), (4.0, H - 4.0), (W - 4.0, H - 4.0)]
# +24 V plane on In2: driver band (top), regulator column (left), connector band (bottom); signals on In2 elsewhere
PLANE24 = {"top": 47.0, "left": 44.0, "bottom": 102.0}
POWER_NETS = ("+24V", "+24V_IN", "+12V", "+5V", "M1_U", "M1_V", "M1_W", "M2_U", "M2_V", "M2_W", "Z_A1", "Z_A2", "Z_B1", "Z_B2",
              "BRAKE_N", "SPARE_OUT", "SH1_A", "SH1_B", "SH2_A", "SH2_B", "SH3_AB", "SH3_CD", "U8_SW", "U9_SW", "U10_SW")

# placement of the large parts: ref -> (x, y, rotation deg); top-left origin, y down
FIXED = {
    "J1": (18.0, 8.0, 180), "F1": (29.0, 18.5, 0), "D1": (29.0, 24.5, 0),
    "J2": (50.0, 10.5, 180), "J3": (95.0, 10.5, 180), "J5": (114.0, 10.5, 180), "J4": (150.0, 10.5, 180),
    "C1": (16.8, 35.0, 0), "C2": (63.6, 25.0, 0), "C3": (108.6, 25.0, 0),
    "U2": (45.0, 32.0, 90), "U3": (90.0, 32.0, 90), "U4": (140.0, 32.0, 90),
    "U8": (14.0, 56.0, 0), "L8": (28.0, 56.0, 0), "U9": (14.0, 78.0, 0), "L9": (28.0, 78.0, 0), "U10": (14.0, 100.0, 0), "L10": (28.0, 100.0, 0),
    "U1": (88.05, 82.05, 0),        # LQFP-64, 0.5 pitch: the 0.05 offset puts every pin axis on the 0.1 routing grid
    "Y1": (72.0, 92.0, 90), "J10": (100.0, 108.0, 0),
    "U5": (128.0, 82.0, 0), "U6": (150.0, 82.0, 0), "J6": (118.0, 112.0, 0), "J7": (140.0, 112.0, 0),
    "U7": (128.0, 60.0, 0), "J8": (162.0, 50.0, 90), "J9": (162.0, 64.0, 90),
    "J11": (48.0, 108.5, 0),
    "H1": HOLES[0] + (0,), "H2": HOLES[1] + (0,), "H3": HOLES[2] + (0,), "H4": HOLES[3] + (0,),
}
# regions for the small parts of each circuit: group key -> (x0, y0, x1)
REGION = {"U8": (6.0, 61.5, 40.0), "U9": (6.0, 83.5, 40.0), "U10": (6.0, 105.0, 40.0),
          "U2": (35.0, 44.0, 56.0), "U3": (80.0, 44.0, 101.0), "U4": (129.0, 44.0, 152.0),
          "U2p": (35.5, 14.5, 55.0), "U3p": (80.5, 14.5, 100.0), "U4p": (129.5, 14.5, 151.0),
          "U1": (99.5, 70.0, 117.0), "AN": (58.0, 66.0, 79.0), "U5": (122.0, 89.0, 136.0), "U6": (144.0, 89.0, 158.0),
          "U7": (136.0, 56.0, 152.0), "IN": (44.0, 96.0, 70.0), "LED": (100.0, 96.0, 116.0), "PWR": (31.0, 15.0, 36.0)}


def groups(parts):
    """Assign each small part to the circuit it was written with (netlist order), shunt bias networks to 'AN'."""
    g, cur = {}, "PWR"
    for p in parts:
        r = p["ref"]
        if r in FIXED and r[0] in "UJ":
            cur = r if r[0] == "U" else cur
            continue
        if r in FIXED:
            continue
        nets = set(p["pins"].values())
        if any(n.startswith("ISENS") for n in nets):
            g[r] = "AN"
        elif any(n in ("HOME_EXT", "LIMU_EXT", "LIMD_EXT", "IN_HOME", "IN_LIMU", "IN_LIMD") for n in nets):
            g[r] = "IN"
        elif any(n.startswith(("LED_", "D2_", "D3_", "D4_", "D5_")) for n in nets) or r in ("D2", "D3", "D4", "D5"):
            g[r] = "LED"
        elif any(n.startswith("SH") for n in nets) and p["fp"].endswith("R_2512_6332Metric"):      # current shunts
            g[r] = {"SH1": "U2p", "SH2": "U3p", "SH3": "U4p"}[next(n for n in nets if n.startswith("SH"))[:3]]
        elif any(n in ("CANH", "CANL", "CAN_TERM") for n in nets) or r == "JP1":
            g[r] = "U7"
        elif "VBUS_SENSE" in nets or any(n in ("+3V3A",) for n in nets) or r == "FB1":
            g[r] = "U1"
        elif r in ("C1", "C2", "C3"):
            g[r] = "PWR"
        elif cur in ("U2", "U3", "U4") and (any("_BST_" in n for n in nets) or
                                            (p["value"].startswith(("2.2u", "100n 100V")) and "+24V" in nets)):
            g[r] = cur + "p"                              # power side of the bridge, toward the motor connectors
        elif cur in REGION:
            g[r] = cur
        else:
            g[r] = "U1"
    return g


def load(fp_id):
    lib, name = fp_id.split(":")
    fp = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))          # library link, so DRC can compare the footprint with its library
    return fp


def crt(fp):
    xs, ys = [], []
    for gi in fp.GraphicalItems():
        if gi.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            bb = gi.GetBoundingBox()
            xs += [bb.GetLeft(), bb.GetRight()]
            ys += [bb.GetTop(), bb.GetBottom()]
    if not xs:
        bb = fp.GetBoundingBox(False, False)
        xs, ys = [bb.GetLeft(), bb.GetRight()], [bb.GetTop(), bb.GetBottom()]
    return (min(xs) / 1e6, min(ys) / 1e6, max(xs) / 1e6, max(ys) / 1e6)


def build():
    parts = netlist.build()
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(4)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_MIXED)
    ds = board.GetDesignSettings()
    ds.m_MinClearance = MM(0.15)
    ds.m_TrackMinWidth = MM(0.15)
    ds.m_ViasMinSize = MM(0.5)
    ds.m_MinThroughDrill = MM(0.2)                 # thermal vias of the DRV8412 footprint (0.2 drill); routed vias 0.3
    ds.m_CopperEdgeClearance = MM(0.5)
    ds.m_HoleToHoleMin = MM(0.25)
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(MM(0.2))
    nc.SetTrackWidth(MM(0.25))
    nc.SetViaDiameter(MM(0.6))
    nc.SetViaDrill(MM(0.3))
    # outline
    rect = pcbnew.PCB_SHAPE(board)
    rect.SetShape(pcbnew.SHAPE_T_RECT)
    rect.SetStart(pcbnew.VECTOR2I(MM(0), MM(0)))
    rect.SetEnd(pcbnew.VECTOR2I(MM(W), MM(H)))
    rect.SetLayer(pcbnew.Edge_Cuts)
    rect.SetWidth(MM(0.1))
    board.Add(rect)
    # nets
    netinfo = {}
    for n in sorted(netlist.nets(parts)):
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        netinfo[n] = ni
    grp = groups(parts)
    fps = {}
    for p in parts:
        fp = load(p["fp"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        for pad in fp.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n is not None and not netlist.is_nc(n):
                pad.SetNet(netinfo[n])
        board.Add(fp)
        fps[p["ref"]] = fp
    # fixed placement
    for r, (x, y, a) in FIXED.items():
        fp = fps[r]
        fp.SetOrientationDegrees(a)
        fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    # small parts: rows inside each circuit's region, courtyards 0.4 mm apart
    rows = {}
    for p in parts:
        r = p["ref"]
        if r in FIXED:
            continue
        key = grp[r]
        x0, y0, x1 = REGION[key]
        st = rows.setdefault(key, {"x": x0, "y": y0, "h": 0.0})
        fp = fps[r]
        c = crt(fp)
        w, h = c[2] - c[0], c[3] - c[1]
        if st["x"] + w > x1 and st["x"] > x0:
            st["x"], st["y"], st["h"] = x0, st["y"] + st["h"] + 0.4, 0.0
        fp.SetPosition(pcbnew.VECTOR2I(MM(st["x"] - c[0]), MM(st["y"] - c[1])))
        st["x"] += w + 0.4
        st["h"] = max(st["h"], h)
    # planes: GND on In1 (whole board), +24 V on In2 (PLANE24 region), 0.5 mm from the edge
    for layer, net in ((pcbnew.In1_Cu, "GND"), (pcbnew.In2_Cu, "+24V")):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(netinfo[net])
        z.SetIsRuleArea(False)
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.3))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        ol = z.Outline()
        ol.NewOutline()
        if net == "+24V":
            t, l, b = PLANE24["top"], PLANE24["left"], PLANE24["bottom"]
            pts = ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, t), (l, t), (l, b), (W - 0.5, b), (W - 0.5, H - 0.5), (0.5, H - 0.5))
        else:
            pts = ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5))
        for (x, y) in pts:
            ol.Append(MM(x), MM(y))
        board.Add(z)
    os.makedirs(OUT, exist_ok=True)
    # project footprint library table: the libraries the footprints come from (DRC compares each footprint with it)
    libs = sorted({p["fp"].split(":")[0] for p in parts})
    with open(os.path.join(OUT, "fp-lib-table"), "w") as fh:
        fh.write("(fp_lib_table\n  (version 7)\n")
        for lib in libs:
            fh.write(f'  (lib (name "{lib}")(type "KiCad")(uri "{FPDIR}/{lib}.pretty")(options "")(descr ""))\n')
        fh.write(")\n")
    path = os.path.join(OUT, "wrh-e01-placed.kicad_pcb")
    board.Save(path)
    # courtyard overlap check (own, before DRC)
    boxes = []
    for r, fp in fps.items():
        bb = None
        xs, ys = [], []
        for gi in fp.GraphicalItems():
            if gi.GetLayer() == pcbnew.F_CrtYd:
                b = gi.GetBoundingBox()
                xs += [b.GetLeft(), b.GetRight()]
                ys += [b.GetTop(), b.GetBottom()]
        if xs:
            bb = (min(xs) / 1e6, min(ys) / 1e6, max(xs) / 1e6, max(ys) / 1e6)
            boxes.append((r, bb))
    clash = [(a[0], b[0]) for i, a in enumerate(boxes) for b in boxes[i + 1:]
             if a[1][0] < b[1][2] and b[1][0] < a[1][2] and a[1][1] < b[1][3] and b[1][1] < a[1][3]]
    outside = [r for r, b in boxes if b[0] < 0.3 or b[1] < 0.3 or b[2] > W - 0.3 or b[3] > H - 0.3]
    print(f"placed {len(fps)} footprints on {W} x {H} mm; courtyard overlaps: {clash}; outside the board: {outside}")
    json.dump({"w": W, "h": H, "layers": 4, "thickness": 1.6, "parts": len(fps)}, open(os.path.join(HERE, "board.json"), "w"), indent=1)
    return path, clash, outside


if __name__ == "__main__":
    build()
