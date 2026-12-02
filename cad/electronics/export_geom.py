#!/usr/bin/python3
"""Board geometry for the PCB drawings (WRH-E02 fabrication, WRH-E03 assembly): outline, holes and drill table,
footprints with their fabrication-layer graphics and courtyards, stack-up. Read with pcbnew (system Python),
written as JSON for cad/drawings/pcb_sheets.py (ezdxf, the drawing toolchain).

Run:  /usr/bin/python3 cad/electronics/export_geom.py  -> cad/electronics/wrh-e01/board_geom.json
"""
from __future__ import annotations

import json
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "wrh-e01", "wrh-e01.kicad_pcb")


def mm(v):
    return round(v / 1e6, 4)


def shape_prims(g):
    t = g.GetShape()
    if t == pcbnew.SHAPE_T_SEGMENT:
        return [["L", mm(g.GetStart().x), mm(g.GetStart().y), mm(g.GetEnd().x), mm(g.GetEnd().y)]]
    if t == pcbnew.SHAPE_T_RECT:
        x0, y0, x1, y1 = mm(g.GetStart().x), mm(g.GetStart().y), mm(g.GetEnd().x), mm(g.GetEnd().y)
        return [["L", x0, y0, x1, y0], ["L", x1, y0, x1, y1], ["L", x1, y1, x0, y1], ["L", x0, y1, x0, y0]]
    if t == pcbnew.SHAPE_T_CIRCLE:
        return [["C", mm(g.GetCenter().x), mm(g.GetCenter().y), mm(g.GetRadius())]]
    if t == pcbnew.SHAPE_T_ARC:
        return [["P", [[mm(p.x), mm(p.y)] for p in [g.GetStart(), g.GetArcMid(), g.GetEnd()]]]]
    if t == pcbnew.SHAPE_T_POLY:
        out = []
        ps = g.GetPolyShape()
        for i in range(ps.OutlineCount()):
            ol = ps.Outline(i)
            pts = [[mm(ol.CPoint(k).x), mm(ol.CPoint(k).y)] for k in range(ol.PointCount())]
            if pts:
                out.append(["P", pts + [pts[0]]])
        return out
    return []


def main():
    import sys
    sys.path.insert(0, HERE)
    import gen_pcb
    b = pcbnew.LoadBoard(PCB)
    out = {"w": gen_pcb.W, "h": gen_pcb.H, "x0": 0.0, "y0": 0.0,          # outline as drawn (edge box adds the line width)
           "layers": b.GetCopperLayerCount(), "thickness": mm(b.GetDesignSettings().GetBoardThickness()), "footprints": [], "drills": {}}
    ds = b.GetDesignSettings()
    out["rules"] = {"min_clearance": mm(ds.m_MinClearance), "min_track": mm(ds.m_TrackMinWidth), "min_via": mm(ds.m_ViasMinSize),
                    "min_drill": mm(ds.m_MinThroughDrill)}
    widths = sorted({mm(t.GetWidth()) for t in b.GetTracks() if t.GetClass() != "PCB_VIA"})
    out["track_widths"] = widths

    def drill(d, plated, kind):
        k = f"{d:.2f}|{'PTH' if plated else 'NPTH'}"
        e = out["drills"].setdefault(k, {"d": d, "plated": plated, "n": 0, "kinds": set(), "pts": []})
        e["n"] += 1
        e["kinds"].add(kind)
        return e
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            e = drill(mm(t.GetDrillValue()), True, "via")
            e["pts"].append([mm(t.GetPosition().x), mm(t.GetPosition().y)])
    for fp in b.GetFootprints():
        f = {"ref": fp.GetReference(), "value": fp.GetValue(), "fp": str(fp.GetFPID().GetLibItemName()),
             "x": mm(fp.GetPosition().x), "y": mm(fp.GetPosition().y), "rot": fp.GetOrientationDegrees(),
             "side": "B" if fp.IsFlipped() else "F", "fab": [], "crt": None, "pads": []}
        xs, ys = [], []
        for g in fp.GraphicalItems():
            if g.GetClass() not in ("PCB_SHAPE", "FP_SHAPE", "MGRAPHIC"):
                continue
            g = g.Cast() if hasattr(g, "Cast") else g
            lay = g.GetLayer()
            if lay in (pcbnew.F_Fab, pcbnew.B_Fab):
                f["fab"] += shape_prims(g)
            if lay in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                gb = g.GetBoundingBox()
                xs += [mm(gb.GetLeft()), mm(gb.GetRight())]
                ys += [mm(gb.GetTop()), mm(gb.GetBottom())]
        if xs:
            f["crt"] = [min(xs), min(ys), max(xs), max(ys)]
        ep_num = None
        if "ThermalVias" in f["fp"]:
            big = max(fp.Pads(), key=lambda q: q.GetBoundingBox().GetWidth() * q.GetBoundingBox().GetHeight())
            ep_num = big.GetNumber()
        for p in fp.Pads():
            pb = p.GetBoundingBox()
            f["pads"].append([mm(pb.GetLeft()), mm(pb.GetTop()), mm(pb.GetRight()), mm(pb.GetBottom())])
            if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) and p.GetDrillSize().x > 0:
                kind = "mounting" if fp.GetReference().startswith("H") else ("thermal via" if p.GetNumber() == ep_num else "component")
                e = drill(mm(p.GetDrillSize().x), p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH, kind)
                e["pts"].append([mm(p.GetPosition().x), mm(p.GetPosition().y)])
        out["footprints"].append(f)
    for e in out["drills"].values():
        e["kinds"] = sorted(e["kinds"])
    out["drills"] = sorted(out["drills"].values(), key=lambda e: (e["d"], not e["plated"]))
    json.dump(out, open(os.path.join(HERE, "wrh-e01", "board_geom.json"), "w"), indent=0)
    print("footprints", len(out["footprints"]), "drill sizes", [(e["d"], e["n"], e["plated"]) for e in out["drills"]])


if __name__ == "__main__":
    main()
