"""Clear every text of the sheet before it is saved (ISO 129-1 5.3, ISO 128-22): values and notes shall not be
crossed or touched by any line or by another text.

1. Dimensions: the value moves along its own dimension line; if no free place is found, the dimension line
   moves away from the part (4 mm steps) and the search repeats. A value pushed outside the extension lines
   gets its dimension line carried on under it.
2. Annotation groups registered by sheetlib (leaders with their texts, view labels, cutting-plane letters,
   detail letters, free texts): the whole group moves, the arrow tip or dot stays on the feature.
Candidate places are tried nearest first and must stay inside the drawing frame, clear of the title block,
parts list and notes.

Used by sheets.py: declutter(sheet) after everything is drawn, before the MCP symbols are added.
"""
from __future__ import annotations

import math
from collections import defaultdict

from overlap import CLEAR, TT_CLEAR, boxes_overlap, explode, seg_hits_box, segments, shrink, text_box

CELL = 10.0     # mm on paper, grid of the spatial index


class Index:
    def __init__(self):
        self.g = defaultdict(list)

    def add(self, item, box):
        for i in range(int(box[0] // CELL), int(box[2] // CELL) + 1):
            for j in range(int(box[1] // CELL), int(box[3] // CELL) + 1):
                self.g[(i, j)].append(item)

    def near(self, box):
        seen = set()
        for i in range(int(box[0] // CELL), int(box[2] // CELL) + 1):
            for j in range(int(box[1] // CELL), int(box[3] // CELL) + 1):
                for it in self.g.get((i, j), ()):
                    if id(it) not in seen:
                        seen.add(id(it))
                        yield it


def _sbox(p, q):
    return (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))


def _parts(e, S):
    """Text boxes and segments of one entity (exploded)."""
    boxes, sg = [], []
    for s, _ in explode(e, e.dxf.handle):
        if s.dxftype() in ("TEXT", "MTEXT", "ATTRIB"):
            b = text_box(s, S)
            if b:
                boxes.append(b)
        else:
            sg += segments(s, S)
    return boxes, sg


def _dim_parts(doc, dim, S):
    blk = doc.blocks.get(dim.dxf.geometry)
    boxes, sg = [], []
    for s in blk:
        if s.dxftype() in ("MTEXT", "TEXT"):
            b = text_box(s, S)
            if b:
                boxes.append(b)
        else:
            sg += segments(s, S)
    return boxes, sg


class World:
    """Texts and segments of everything that is fixed or already placed."""

    def __init__(self, sh, skip):
        self.S = sh.S
        self.segs, self.texts = Index(), Index()
        W, H = sh.W, sh.H
        self.frame = (20.5, 10.5, W - 10.5, H - 10.5)
        self.keep_out = []
        for e in sh.doc.modelspace():
            if e.dxf.handle in skip:
                continue
            self.add(e.dxf.handle, *_parts(e, self.S))

    def add(self, owner, boxes, segs):
        for b in boxes:
            self.texts.add((b, owner), b)
        for p, q in segs:
            self.segs.add((p, q, owner), _sbox(p, q))

    def clash(self, boxes, segs, own):
        for b in boxes:
            if not (b[0] >= self.frame[0] and b[1] >= self.frame[1] and b[2] <= self.frame[2] and b[3] <= self.frame[3]):
                return True
            if any(boxes_overlap(b, k) for k in self.keep_out):
                return True
            bx = shrink(b, CLEAR)
            for p, q, owner in self.segs.near(bx):
                if owner not in own and seg_hits_box(p, q, bx):
                    return True
            tb = shrink(b, TT_CLEAR / 2)
            for ob, owner in self.texts.near(tb):
                if owner not in own and boxes_overlap(tb, shrink(ob, TT_CLEAR / 2)):
                    return True
        for p, q in segs:                              # the moved lines must not cut other texts either
            for ob, owner in self.texts.near(_sbox(p, q)):
                if owner not in own and seg_hits_box(p, q, shrink(ob, CLEAR)):
                    return True
        return False


# ------------------------------------------------------------------------------------------------ dimensions
def _place_dim(sh, w, d, max_shift=40.0, step=1.5):
    S, doc = sh.S, sh.doc
    e = d.dimension
    h = e.dxf.handle
    boxes, sg = _dim_parts(doc, e, S)
    if not boxes or not w.clash(boxes, [], {h}):
        return boxes, sg, 0.0, 0.0
    linear = (e.dxf.dimtype & 7) == 0
    p1, p2 = e.dxf.defpoint2, e.dxf.defpoint3

    def reset_location():
        e.set_flag_state(e.USER_LOCATION_OVERRIDE, state=False, name="dimtype")
        for k_ in ("user_location", "relative_user_location"):
            d.dimstyle_attribs.pop(k_, None)
        d.dimstyle_attribs["dimtmove"] = 0
    if linear:
        ang = math.radians(e.dxf.get("angle", 0.0))
    else:
        ang = math.atan2(p2.y - p1.y, p2.x - p1.x)
    ux, uy = math.cos(ang), math.sin(ang)
    nx, ny = -uy, ux                                  # normal; the dimension line lies on the side of base
    base0 = e.dxf.defpoint
    side = (base0.x - p1.x) * nx + (base0.y - p1.y) * ny
    sgn_n = 1.0 if side >= 0 else -1.0
    half = abs((p2.x - p1.x) * ux + (p2.y - p1.y) * uy) / 2 / S
    base0 = e.dxf.defpoint.copy() if hasattr(e.dxf.defpoint, "copy") else e.dxf.defpoint
    shifts = [0.0, 4.0, 8.0, 12.0, 16.0, 20.0] + [v for v in (-4.0, -8.0) if abs(side) / S + v >= 7.0]
    for nshift in shifts:
        if nshift and not linear:
            break
        if nshift:
            e.dxf.defpoint = (base0.x + sgn_n * nshift * S * nx, base0.y + sgn_n * nshift * S * ny, 0.0)
            reset_location()
            d.render()
        boxes, sg = _dim_parts(doc, e, S)
        blk = doc.blocks.get(e.dxf.geometry)
        mt = next(x for x in blk if x.dxftype() in ("MTEXT", "TEXT"))
        loc0 = (mt.dxf.insert.x, mt.dxf.insert.y)
        for k in range(0, int(max_shift / step) + 1):
            for sg_ in ((1,) if k == 0 else (1, -1)):
                s = sg_ * k * step
                if k:
                    d.set_location((loc0[0] + s * S * ux, loc0[1] + s * S * uy), leader=False, relative=False)
                    d.render()
                boxes, sg = _dim_parts(doc, e, S)
                if w.clash(boxes, sg, {h}):
                    continue
                tw = (boxes[0][2] - boxes[0][0]) if abs(ux) > 0.5 else (boxes[0][3] - boxes[0][1])
                if abs(s) + tw / 2 > half - 1.0:         # outside the extension lines: carry the line on
                    dl = e.dxf.defpoint
                    mid = ((p1.x + p2.x) / 2, (p1.y + p2.y) / 2)
                    tm = (mid[0] - dl.x) * ux + (mid[1] - dl.y) * uy
                    a0 = tm + math.copysign(half, s) * S
                    a1 = tm + (s + math.copysign(tw / 2 + 1.0, s)) * S
                    # part of the dimension itself: drawn into its geometry block
                    blk_ = doc.blocks.get(e.dxf.geometry)
                    ext = blk_.add_line((dl.x + a0 * ux, dl.y + a0 * uy), (dl.x + a1 * ux, dl.y + a1 * uy), dxfattribs={"layer": "0"})
                    sg = sg + segments(ext, S)
                return boxes, sg, s, nshift
    # nothing free: back to the start
    e.dxf.defpoint = base0
    reset_location()
    d.render()
    boxes, sg = _dim_parts(doc, e, S)
    return boxes, sg, None, None


# ------------------------------------------------------------------------------------------------ radial dims
def _place_rdim(sh, w, spec):
    S = sh.S
    e = spec["d"].dimension
    boxes, sg = _dim_parts(sh.doc, e, S)
    if not boxes or not w.clash(boxes, sg, {e.dxf.handle}):
        return boxes, sg, e.dxf.handle, 0
    a0 = dict(spec["args"])
    if spec["kind"] in ("rad", "dia"):
        cands = [{"angle": a0["angle"] + sgn * k} for k in range(8, 181, 8) for sgn in (1, -1)]
    else:
        c, b = a0["c"], a0["base"]
        vx, vy = b[0] - c[0], b[1] - c[1]
        cands = [{"base": (c[0] + vx * f, c[1] + vy * f)} for f in (0.9, 1.1, 0.8, 1.2, 0.7, 1.3, 0.6, 1.4, 1.5)]
    for ch in cands:
        sh.remake(spec, **{**a0, **ch})
        e = spec["d"].dimension
        boxes, sg = _dim_parts(sh.doc, e, S)
        if not w.clash(boxes, sg, {e.dxf.handle}):
            return boxes, sg, e.dxf.handle, ch
    # value on a leader (ISO 129-1 5.3, little space): nearest free place around the default position
    sh.remake(spec, **a0)
    e = spec["d"].dimension
    blk = sh.doc.blocks.get(e.dxf.geometry)
    mt = next(x for x in blk if x.dxftype() in ("MTEXT", "TEXT"))
    x0, y0 = mt.dxf.insert.x, mt.dxf.insert.y
    for rr in range(8, 71, 4):
        for k in range(24):
            a = math.radians(15 * k)
            loc = (x0 + rr * S * math.cos(a), y0 + rr * S * math.sin(a))
            d = spec["d"]
            d.set_location(loc, leader=True, relative=False)
            try:
                d.render()
            except TypeError:                         # ezdxf: text box cutting the line once at this place
                continue
            boxes, sg = _dim_parts(sh.doc, e, S)
            if not w.clash(boxes, sg, {e.dxf.handle}):
                return boxes, sg, e.dxf.handle, {"leader_to": (round(rr, 1), 15 * k)}
    sh.remake(spec, **a0)
    e = spec["d"].dimension
    boxes, sg = _dim_parts(sh.doc, e, S)
    return boxes, sg, e.dxf.handle, None


# ------------------------------------------------------------------------------------------------ groups
def _translate(ent, dx, dy, pin):
    t = ent.dxftype()
    if t == "TEXT":
        ent.dxf.insert = (ent.dxf.insert.x + dx, ent.dxf.insert.y + dy, 0)
        if ent.dxf.hasattr("align_point"):
            ent.dxf.align_point = (ent.dxf.align_point.x + dx, ent.dxf.align_point.y + dy, 0)
    elif t == "MTEXT":
        ent.dxf.insert = (ent.dxf.insert.x + dx, ent.dxf.insert.y + dy, 0)
    elif t == "LINE":
        if ent is not pin:
            ent.dxf.start = (ent.dxf.start.x + dx, ent.dxf.start.y + dy, 0)
        ent.dxf.end = (ent.dxf.end.x + dx, ent.dxf.end.y + dy, 0)
    elif t == "LWPOLYLINE":
        pts = list(ent.get_points("xy"))
        ent.set_points([pts[0] if (ent is pin and i == 0) else (x + dx, y + dy) for i, (x, y) in enumerate(pts)], format="xy")
    elif t == "CIRCLE":
        ent.dxf.center = (ent.dxf.center.x + dx, ent.dxf.center.y + dy, 0)


def _group_parts(g, S):
    boxes, sg = [], []
    for e in g["ents"]:
        b, s = _parts(e, S)
        boxes += b
        sg += s
    return boxes, sg


def _place_group(sh, w, g):
    S = sh.S
    own = {e.dxf.handle for e in g["ents"]}
    boxes, sg = _group_parts(g, S)
    if not boxes or not w.clash(boxes, sg, own):
        return boxes, sg, (0.0, 0.0)
    r = g["r"]
    cands = []
    st = 1.0 if r <= 30 else 2.0
    n = int(r / st)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            dd = math.hypot(i * st, j * st)
            if 0 < dd <= r:
                cands.append((dd, i * st, j * st))
    cands.sort()
    cur = (0.0, 0.0)
    for _, dx, dy in cands:
        mx, my = (dx - cur[0]) * S, (dy - cur[1]) * S
        for e in g["ents"]:
            _translate(e, mx, my, g["pin"])
        cur = (dx, dy)
        boxes, sg = _group_parts(g, S)
        if not w.clash(boxes, sg, own):
            return boxes, sg, cur
    for e in g["ents"]:
        _translate(e, -cur[0] * S, -cur[1] * S, g["pin"])
    boxes, sg = _group_parts(g, S)
    return boxes, sg, None


def declutter(sh, keep_out=()):
    """Place dimension values, then movable annotations. Returns a log of (what, handle, move or None)."""
    dims = [d for d in getattr(sh, "dims", []) if (d.dimension.dxf.dimtype & 7) in (0, 1)]
    rdims = list(getattr(sh, "rdims", []))
    groups = list(getattr(sh, "groups", []))
    movable = ({d.dimension.dxf.handle for d in dims} | {r["d"].dimension.dxf.handle for r in rdims}
               | {e.dxf.handle for g in groups for e in g["ents"]})
    w = World(sh, movable)
    w.keep_out = list(keep_out)
    log = []
    for d in dims:
        boxes, sg, s, n = _place_dim(sh, w, d)
        w.add(d.dimension.dxf.handle, boxes, sg)
        if s != 0.0 or n not in (0.0,):
            log.append(("dim", d.dimension.dxf.handle, None if s is None else (s, n)))
    for spec in rdims:
        boxes, sg, hd, ch = _place_rdim(sh, w, spec)
        w.add(hd, boxes, sg)
        if ch != 0:
            log.append(("rdim", hd, ch))
    for g in groups:
        boxes, sg, mv = _place_group(sh, w, g)
        hd = g["ents"][0].dxf.handle
        for b in boxes:
            w.texts.add((b, hd), b)
        for p, q in sg:
            w.segs.add((p, q, hd), _sbox(p, q))
        if mv != (0.0, 0.0):
            log.append(("group", hd, mv))
    return log
