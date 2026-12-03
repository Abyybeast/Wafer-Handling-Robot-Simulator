"""Finish a stamped sheet: GD&T symbols that the ISO 3098 font (osifont) lacks are set in DejaVu Sans
(parallelism U+2225, perpendicularity drawn as U+22A5, the same ISO 1101 symbol).

Run:  python cad/drawings/finish.py WRH-002 ...   (reads src/<id>_mcp.dxf, writes src/<id>_final.dxf)
"""
import json
import math
import sys
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment

SRC = Path(__file__).resolve().parent / "src"
for sid in sys.argv[1:]:
    fn = SRC / f"{sid}_mcp.dxf" if (SRC / f"{sid}_mcp.dxf").exists() else SRC / f"{sid}_base.dxf"
    doc = ezdxf.readfile(fn)
    if "GDTSYM" not in doc.styles:
        doc.styles.new("GDTSYM", dxfattribs={"font": "DejaVuSans.ttf"})
    n = 0
    for e in doc.modelspace().query("TEXT MTEXT"):
        txt = e.dxf.text if e.dxftype() == "TEXT" else e.text
        if "⟂" in txt or "∥" in txt:
            txt = txt.replace("⟂", "⊥")
            if e.dxftype() == "TEXT":
                e.dxf.text = txt
            else:
                e.text = txt
            e.dxf.style = "GDTSYM"
            n += 1
    # ISO 1101 symbol glyphs centred in their compartment (the MCP frame left-aligns them; wide glyphs touched the
    # separator line)
    GDT = set("\u23e5\u2225\u22a5\u27c2\u2316\u232d\u25cb\u232f\u2312\u2313\u2220\u2197\u2330\u23e4")
    vlines = [e for e in doc.modelspace().query("LINE") if abs(e.dxf.start.x - e.dxf.end.x) < 1e-6]
    for e in doc.modelspace().query("TEXT"):
        if e.dxf.text not in GDT:
            continue
        x, y = e.dxf.insert.x, e.dxf.insert.y
        h = e.dxf.height
        cand = [v for v in vlines if min(v.dxf.start.y, v.dxf.end.y) - 1e-6 <= y <= max(v.dxf.start.y, v.dxf.end.y) + 1e-6
                and abs(v.dxf.start.x - x) < 3.0 * h]
        right = min((v.dxf.start.x for v in cand if v.dxf.start.x > x + 0.2), default=None)
        if right is None:
            continue
        vv = next(v for v in cand if abs(v.dxf.start.x - right) < 1e-6)
        hf = abs(vv.dxf.end.y - vv.dxf.start.y)          # the symbol compartment is square: frame height wide
        left = right - hf
        ymid = (vv.dxf.start.y + vv.dxf.end.y) / 2
        e.set_placement(((left + right) / 2, ymid), align=TextEntityAlignment.MIDDLE_CENTER)
        n += 1
    # datum symbols marked "flip" (datum on a dimension line, ISO 5459): turn triangle and box about the apex so
    # the box stands clear of the extension line; the letter stays upright
    mj = SRC / f"{sid}_mcp.json"
    flips = [d for d in (json.loads(mj.read_text()).get("datums", []) if mj.exists() else []) if d.get("flip")]
    msp = doc.modelspace()
    for dt in flips:
        ax, ay = dt["x"], dt["y"]
        tri = next((e for e in msp.query("LWPOLYLINE") if len(list(e.get_points("xy"))) == 4
                    and math.dist(list(e.get_points("xy"))[0], (ax, ay)) < 1e-3), None)
        if tri is None:
            continue
        base_y = min(p[1] for p in tri.get_points("xy"))
        box = next((e for e in msp.query("LWPOLYLINE") if e is not tri and abs(max(p[1] for p in e.get_points("xy")) - base_y) < 1e-3
                    and min(p[0] for p in e.get_points("xy")) < ax < max(p[0] for p in e.get_points("xy"))), None)
        letter = next((e for e in msp.query("TEXT") if e.dxf.text == dt["letter"] and box is not None
                       and min(p[0] for p in box.get_points("xy")) <= e.dxf.insert.x <= max(p[0] for p in box.get_points("xy"))
                       and min(p[1] for p in box.get_points("xy")) - 0.5 <= e.dxf.insert.y <= base_y), None)
        for e in (tri, box):
            if e is not None:
                e.set_points([(2 * ax - x, 2 * ay - y) for x, y in e.get_points("xy")], format="xy")
        if letter is not None and box is not None:
            ys = [p[1] for p in box.get_points("xy")]
            xs = [p[0] for p in box.get_points("xy")]
            letter.set_placement(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), align=TextEntityAlignment.MIDDLE_CENTER)
        n += 1
    doc.saveas(SRC / f"{sid}_final.dxf")
    print(sid, "symbols restyled:", n, "->", f"{sid}_final.dxf")
