"""Legibility check of a drawing sheet (ISO 128-1, ISO 129-1, ISO 3098): no text may touch another text, no line
may run through a text, and no view may overlap another view, the notes or the title block.

The sheet DXF is exploded (dimensions, blocks), every text is measured with its real font (osifont, ISO 3098)
and every line, arc, circle, arrowhead and hatch pattern line is flattened; all checks run in paper millimetres.
A text box is shrunk by CLEAR before the tests, so a leader that ends at a text or an underline below it does
not count, while a line through the letters does.

Run:  python cad/drawings/overlap.py [WRH-001 ...] [--src delivered|final|base]   -> exit code 1 on any finding
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import ezdxf
from ezdxf import bbox as ebbox
from ezdxf import path as epath
from ezdxf.addons import text2path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sheet_index import SHEETS  # noqa: E402

CLEAR = 0.30          # mm on paper: text box shrink before the line test
TT_CLEAR = 0.20       # mm on paper: minimum gap between two texts
TEXTS = ("TEXT", "MTEXT", "ATTRIB")
CURVES = ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE")


def explode(e, owner, depth=0):
    """Yield (entity, owner handle) for e and everything inside dimensions and block references."""
    t = e.dxftype()
    if t in ("DIMENSION", "INSERT", "LEADER", "MLEADER", "ACAD_TABLE") and depth < 4:
        try:
            subs = list(e.virtual_entities())
        except Exception:  # noqa: BLE001
            subs = []
        for s in subs:
            yield from explode(s, owner, depth + 1)
        if t == "INSERT":
            for a in e.attribs:
                yield a, owner
        return
    yield e, owner


def text_box(e, S):
    if e.dxftype() in ("TEXT", "ATTRIB") and not e.dxf.text.strip():
        return None
    if e.dxftype() == "MTEXT" and not e.plain_text().strip():
        return None
    try:                                        # ink box of the glyph outlines, the letters as plotted
        b = epath.bbox(text2path.make_paths_from_entity(e))
    except Exception:  # noqa: BLE001
        b = ebbox.extents([e], fast=False)
    if not b.has_data:
        return None
    return (b.extmin.x / S, b.extmin.y / S, b.extmax.x / S, b.extmax.y / S)


def segments(e, S):
    t = e.dxftype()
    out = []
    try:
        if t in CURVES:
            p = epath.make_path(e)
            pts = [(v.x / S, v.y / S) for v in p.flattening(0.05 * S)]
            out += list(zip(pts, pts[1:]))
        elif t in ("SOLID", "TRACE", "3DFACE"):
            v = [e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx3, e.dxf.vtx2]
            pts = [(q.x / S, q.y / S) for q in v] + [(v[0].x / S, v[0].y / S)]
            out += list(zip(pts, pts[1:]))
        elif t == "HATCH":
            for bp in epath.from_hatch(e):
                pts = [(v.x / S, v.y / S) for v in bp.flattening(0.05 * S)]
                out += list(zip(pts, pts[1:]))
            if e.dxf.solid_fill == 0:
                from ezdxf.render import hatching
                for ln in hatching.hatch_entity(e):
                    out.append(((ln.start.x / S, ln.start.y / S), (ln.end.x / S, ln.end.y / S)))
    except Exception:  # noqa: BLE001
        pass
    return out


def seg_hits_box(p, q, b):
    """Liang-Barsky: does segment pq cross the open box b?"""
    x0, y0, x1, y1 = b
    if x1 <= x0 or y1 <= y0:
        return False
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-12:
            if qq <= 0:
                return False
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return t1 - t0 > 1e-9


def shrink(b, d):
    return (b[0] + d, b[1] + d, b[2] - d, b[3] - d)


def boxes_overlap(a, b, gap=0.0):
    return a[0] < b[2] + gap and b[0] < a[2] + gap and a[1] < b[3] + gap and b[1] < a[3] + gap


def zone(x, y, W, H):
    """ISO 5457 grid reference (letters from the top, numbers from the left)."""
    nx = {420: 8, 594: 12, 841: 16}.get(W, 12)
    ny = {297: 6, 420: 8, 594: 12}.get(H, 8)
    c = min(nx, max(1, int((x - 20) / ((W - 30) / nx)) + 1))
    r = min(ny, max(1, int((H - 10 - y) / ((H - 20) / ny)) + 1))
    return f"{'ABCDEFGHJKLMNOP'[r - 1]}{c}"


def check(sid, src="delivered"):
    size, S = SHEETS[sid]["size"], SHEETS[sid]["S"]
    W, H = {"A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}[size]
    path = {"delivered": HERE / sid / "drawing.dxf", "final": HERE / "src" / f"{sid}_final.dxf",
            "base": HERE / "src" / f"{sid}_base.dxf"}[src]
    if not path.exists():
        path = HERE / "src" / f"{sid}_final.dxf"
    doc = ezdxf.readfile(path)
    texts, segs = [], []
    for e in doc.modelspace():
        for s, owner in explode(e, e.dxf.handle):
            t = s.dxftype()
            if t in TEXTS:
                b = text_box(s, S)
                if b:
                    txt = s.plain_text() if t == "MTEXT" else s.dxf.text
                    texts.append({"box": b, "owner": owner, "text": txt.replace("\n", " ")[:40], "layer": s.dxf.layer})
            else:
                for p, q in segments(s, S):
                    segs.append((p, q, owner, s.dxf.layer, t))
    found = []
    # text against text
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            if boxes_overlap(shrink(a["box"], TT_CLEAR / 2), shrink(b["box"], TT_CLEAR / 2)):
                cx, cy = (a["box"][0] + a["box"][2]) / 2, (a["box"][1] + a["box"][3]) / 2
                found.append({"kind": "text on text", "a": a["text"], "b": b["text"], "at": [round(cx, 1), round(cy, 1)], "zone": zone(cx, cy, W, H)})
    # line through text
    for t in texts:
        bx = shrink(t["box"], CLEAR)
        hits = {}
        for p, q, owner, layer, et in segs:
            if owner == t["owner"]:
                continue
            if not (min(p[0], q[0]) < bx[2] and max(p[0], q[0]) > bx[0] and min(p[1], q[1]) < bx[3] and max(p[1], q[1]) > bx[1]):
                continue
            if seg_hits_box(p, q, bx):
                hits.setdefault((layer, et), 0)
                hits[(layer, et)] += 1
        if hits:
            cx, cy = (t["box"][0] + t["box"][2]) / 2, (t["box"][1] + t["box"][3]) / 2
            found.append({"kind": "line through text", "a": t["text"], "b": ", ".join(f"{l}/{e} x{n}" for (l, e), n in sorted(hits.items())),
                          "at": [round(cx, 1), round(cy, 1)], "zone": zone(cx, cy, W, H)})
    # view boxes (written by sheets.py) against each other and against the text blocks
    vj = HERE / "src" / f"{sid}_layout.json"
    if vj.exists():
        lay = json.loads(vj.read_text())
        items = list(lay.get("views", {}).items()) + list(lay.get("blocks", {}).items())
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (na, ba), (nb, bb) = items[i], items[j]
                if boxes_overlap(ba, bb, -0.5):
                    cx, cy = (max(ba[0], bb[0]) + min(ba[2], bb[2])) / 2, (max(ba[1], bb[1]) + min(ba[3], bb[3])) / 2
                    found.append({"kind": "region overlap", "a": na, "b": nb, "at": [round(cx, 1), round(cy, 1)], "zone": zone(cx, cy, W, H)})
    return {"sheet": sid, "source": path.name, "texts": len(texts), "segments": len(segs), "findings": found}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src = "delivered"
    if "--src" in sys.argv:
        src = sys.argv[sys.argv.index("--src") + 1]
        args = [a for a in args if a != src]
    bad = 0
    out = {}
    for sid in args or list(SHEETS):
        r = check(sid, src)
        out[sid] = r
        bad += len(r["findings"])
        print(f"{sid}: {r['texts']} texts, {r['segments']} segments, {len(r['findings'])} findings")
        for f in r["findings"]:
            print(f"   {f['zone']:>4} {f['kind']:<17} '{f['a']}' / '{f['b']}' at {f['at']}")
        (HERE / sid).mkdir(exist_ok=True)
        (HERE / sid / "overlap.json").write_text(json.dumps(r, indent=1))
    sys.exit(1 if bad else 0)
