"""Assemble the base DXF of each drawing sheet from the FreeCAD projections (cad/proj/*.dxf).

Geometry stays at 1:1 in model space (mm); the sheets show it through scaled viewports. Views are placed by
first-angle projection (ISO 128-30): the plan below the front view, the right-hand view on the left.
Output: cad/drawings/src/WRH-00x_base.dxf. Dimensions, title blocks and checks are added afterwards with the
AutoCAD MCP tools (see cad/drawings/README.md).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import ezdxf
from ezdxf import units

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent / "proj"
OUT = HERE / "src"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(HERE.parent))
import design  # noqa: E402

D = design.D


def parse(name):
    """Entities of a TechDraw projection fragment: [('LINE', p, q) | ('ARC', c, r, a0, a1) | ('CIRCLE', c, r) | ('SPLINE', deg, knots, ctrl)]."""
    raw = (PROJ / f"{name}.dxf").read_text().splitlines()
    pairs = [(raw[i].strip(), raw[i + 1].strip()) for i in range(0, len(raw) - 1, 2)]
    ents, cur = [], None
    for code, val in pairs:
        if code == "0":
            if cur:
                ents.append(cur)
            cur = {"type": val, "g": []}
        elif cur is not None:
            cur["g"].append((int(code), val))
    if cur:
        ents.append(cur)
    out = []
    for e in ents:
        g = e["g"]
        f = {}
        for c, v in g:
            f.setdefault(c, []).append(v)
        num = lambda c, i=0: float(f[c][i])  # noqa: E731
        if e["type"] == "LINE":
            out.append(("LINE", (num(10), num(20)), (num(11), num(21))))
        elif e["type"] == "CIRCLE":
            out.append(("CIRCLE", (num(10), num(20)), num(40)))
        elif e["type"] == "ARC":
            out.append(("ARC", (num(10), num(20)), num(40), num(50), num(51)))
        elif e["type"] == "SPLINE":
            deg = int(f[71][0])
            knots = [float(x) for x in f.get(40, [])]
            ctrl = [(float(x), float(y)) for x, y in zip(f[10], f[20])]
            out.append(("SPLINE", deg, knots, ctrl))
    return out


def turn(ents, k):
    """Rotate projection entities by k * 90 deg about the origin (TechDraw returns side views turned)."""
    def r(p):
        x, y = p
        return (-y, x) if k == 1 else (y, -x)
    out = []
    for e in ents:
        if e[0] == "LINE":
            out.append(("LINE", r(e[1]), r(e[2])))
        elif e[0] == "CIRCLE":
            out.append(("CIRCLE", r(e[1]), e[2]))
        elif e[0] == "ARC":
            out.append(("ARC", r(e[1]), e[2], e[3] + 90 * k, e[4] + 90 * k))
        elif e[0] == "SPLINE":
            out.append(("SPLINE", e[1], e[2], [r(p) for p in e[3]]))
    return out


def bbox(ents):
    xs, ys = [], []
    for e in ents:
        if e[0] == "LINE":
            xs += [e[1][0], e[2][0]]; ys += [e[1][1], e[2][1]]
        elif e[0] in ("CIRCLE", "ARC"):
            xs += [e[1][0] - e[2], e[1][0] + e[2]]; ys += [e[1][1] - e[2], e[1][1] + e[2]]
        elif e[0] == "SPLINE":
            xs += [p[0] for p in e[3]]; ys += [p[1] for p in e[3]]
    return min(xs), min(ys), max(xs), max(ys)


def new_doc():
    doc = ezdxf.new("R2018", setup=["linetypes", "styles"])          # no ezdxf dimstyles (their DIMLFAC is not 1)
    doc.units = units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    if "HIDDEN" not in doc.linetypes:                                  # ISO 128 dashed line for hidden edges
        doc.linetypes.add("HIDDEN", pattern=[9.0, 6.0, -3.0], description="Hidden __ __ __")
    for name, color, lt, lw in (("OUTLINE", 7, "CONTINUOUS", 50), ("CENTER", 1, "CENTER", 25), ("HATCH", 8, "CONTINUOUS", 18),
                                ("ENVELOPE", 5, "DASHED", 25), ("ANNOT", 3, "CONTINUOUS", 25)):
        doc.layers.add(name, color=color, linetype=lt, lineweight=lw)
    return doc


def dedupe(ents):
    """Drop coincident edges that the projection returns once per touching solid."""
    seen, out = set(), []
    for e in ents:
        if e[0] == "LINE":
            p, q = sorted([(round(e[1][0], 3), round(e[1][1], 3)), (round(e[2][0], 3), round(e[2][1], 3))])
            if p == q:
                continue
            k = ("L", p, q)
        elif e[0] == "CIRCLE":
            k = ("C", round(e[1][0], 3), round(e[1][1], 3), round(e[2], 3))
        elif e[0] == "ARC":
            k = ("A", round(e[1][0], 3), round(e[1][1], 3), round(e[2], 3), round(e[3] % 360, 2), round(e[4] % 360, 2))
        else:
            k = ("S", tuple((round(x, 2), round(y, 2)) for x, y in e[3]))
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


def place(msp, ents, dx, dy, layer="OUTLINE"):
    for e in dedupe(ents):
        if e[0] == "LINE":
            msp.add_line((e[1][0] + dx, e[1][1] + dy), (e[2][0] + dx, e[2][1] + dy), dxfattribs={"layer": layer})
        elif e[0] == "CIRCLE":
            msp.add_circle((e[1][0] + dx, e[1][1] + dy), e[2], dxfattribs={"layer": layer})
        elif e[0] == "ARC":
            msp.add_arc((e[1][0] + dx, e[1][1] + dy), e[2], e[3], e[4], dxfattribs={"layer": layer})
        elif e[0] == "SPLINE":
            sp = msp.add_open_spline([(x + dx, y + dy) for x, y in e[3]], degree=e[1], knots=e[2] or None, dxfattribs={"layer": layer})
            del sp


def label(msp, text, x, y, h):
    msp.add_text(text, height=h, dxfattribs={"layer": "ANNOT", "style": "OpenSans"}).set_placement((x, y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)


def centerline(msp, p, q):
    msp.add_line(p, q, dxfattribs={"layer": "CENTER"})


def centre_mark(msp, c, r):
    e = r + max(3.0, 0.2 * r)
    centerline(msp, (c[0] - e, c[1]), (c[0] + e, c[1]))
    centerline(msp, (c[0], c[1] - e), (c[0], c[1] + e))


placements = {}

# ---------------------------------------------------------------------------------------------- WRH-001 layout (1:10)
doc = new_doc(); msp = doc.modelspace()
plan = parse("plan_section")
place(msp, plan, 0, 0)
msp.add_point((0, 0), dxfattribs={"layer": "CENTER"})               # robot axis, datum for the station radius
for s in design.stations():
    a = s["angle"]
    centerline(msp, (0, 0), (1050 * math.cos(a), 1050 * math.sin(a)))
    msp.add_point((D["r_st"] * math.cos(a), D["r_st"] * math.sin(a)), dxfattribs={"layer": "CENTER"})
msp.add_circle((0, 0), D["r_ret"] + D["wafer_d"] / 2, dxfattribs={"layer": "ENVELOPE"})   # swing envelope, retracted wafer edge
msp.add_circle((0, 0), D["r_st"], dxfattribs={"layer": "CENTER"})                     # station pitch circle
label(msp, "PLAN SECTION AT z = 125 (INSIDE THE SLIT)", 0, -1150, 35)
elev = turn(parse("elev_section"), 1)          # (z, -y) -> (y, z): seen from +x, +y to the right
x0, y0, x1, y1 = bbox(elev)
ex, ey = 2350.0, 300.0                                                # model (y, z) = (0, 0) of the section placed here
place(msp, elev, ex, ey)
centerline(msp, (ex, ey - D["drive_h"] - 80), (ex, ey + 520))          # robot axis in the elevation (y = 0 -> x = ex)
msp.add_line((ex - 1120, ey + D["z_tp"]), (ex + 1050, ey + D["z_tp"]), dxfattribs={"layer": "CENTER"})   # transfer plane
label(msp, "SECTION A-A ON x = 0 (THROUGH PM2)", ex, ey - 470, 35)
label(msp, "TRANSFER PLANE z = 110", ex - 1010, ey + D["z_tp"] + 160, 25)
placements["WRH-001"] = {"plan": [0, 0], "elev_offset": [ex, ey], "elev_bbox": [x0 + ex, y0 + ey, x1 + ex, y1 + ey], "scale": 0.1}
doc.saveas(OUT / "WRH-001_base.dxf")

# ---------------------------------------------------------------------------------------------- WRH-002 end effector (1:1)
doc = new_doc(); msp = doc.modelspace()
top = parse("blade_top"); side = turn(parse("blade_side"), -1)   # (-z, x) -> (x, z)
place(msp, top, 0, 0)                                                # wrist axis at (0, 0), wafer centre at (d_w, 0)
sx0, sy0, sx1, sy1 = bbox(side)
sdy = 93.5                                                           # front view above the plan (first angle): z = 106.5 at y = 200
place(msp, side, 0, sdy)
msp.add_point((0, 0), dxfattribs={"layer": "CENTER"})
msp.add_point((D["d_w"], 0), dxfattribs={"layer": "CENTER"})
centerline(msp, (-60, 0), (260, 0))
centre_mark(msp, (D["d_w"], 0), 10)
msp.add_circle((D["d_w"], 0), D["r_pad"], dxfattribs={"layer": "CENTER"})          # pad pitch circle
msp.add_circle((D["d_w"], 0), D["wafer_d"] / 2, dxfattribs={"layer": "ENVELOPE"})  # wafer outline (phantom)
for a in (180, 60, -60):
    c = (D["d_w"] + D["r_pad"] * math.cos(math.radians(a)), D["r_pad"] * math.sin(math.radians(a)))
    centre_mark(msp, c, D["pad_d"] / 2)
    msp.add_point(c, dxfattribs={"layer": "CENTER"})
centre_mark(msp, (0, 0), D["wr_d"] / 2)
msp.add_circle((0, 0), D["wr_d"] / 2, dxfattribs={"layer": "ENVELOPE"})            # wrist hub clamp area
label(msp, "FRONT VIEW", 100, sdy + sy1 + 25, 7)
label(msp, "PLAN", 100, -185, 7)
placements["WRH-002"] = {"plan_bbox": bbox(top), "front_offset": [0, sdy], "front_bbox": [sx0, sy0 + sdy, sx1, sy1 + sdy], "scale": 1.0, "sheet": "A2"}
doc.saveas(OUT / "WRH-002_base.dxf")

# ---------------------------------------------------------------------------------------------- WRH-003 arm links (1:2)
doc = new_doc(); msp = doc.modelspace()
rows = {}
for k, (link, L, w) in enumerate((("upper_arm", D["L1"], D["ua_w"]), ("forearm", D["L2"], D["fa_w"]))):
    ox = k * 520
    top, side, sec = parse(link + "_top"), turn(parse(link + "_side"), -1), turn(parse(link + "_sec"), 1)
    place(msp, top, ox, 0)
    sx0, sy0, sx1, sy1 = bbox(side)
    fdy = 120.0 - D["ua_z0"]                                          # front views: z = ua_z0 sits at y = 120
    place(msp, side, ox, fdy)
    cx0, cy0, cx1, cy1 = bbox(sec)
    sdx = ox - 120 - (cx0 + cx1) / 2                                  # right-hand view on the left (first angle)
    place(msp, sec, sdx, fdy)
    # hatch the cut wall of the section (outer minus inner rectangle)
    lines = [e for e in sec if e[0] == "LINE"]
    pts = sorted({(round(p[0], 6), round(p[1], 6)) for e in lines for p in (e[1], e[2])})
    ys = sorted({p[1] for p in pts}); xs = sorted({p[0] for p in pts})
    if len(xs) == 4 and len(ys) == 4:
        h = msp.add_hatch(color=8, dxfattribs={"layer": "HATCH"})
        h.set_pattern_fill("ANSI31", scale=0.5)
        h.paths.add_polyline_path([(xs[0] + sdx, ys[0] + fdy), (xs[3] + sdx, ys[0] + fdy), (xs[3] + sdx, ys[3] + fdy), (xs[0] + sdx, ys[3] + fdy)], is_closed=True)
        h.paths.add_polyline_path([(xs[1] + sdx, ys[1] + fdy), (xs[2] + sdx, ys[1] + fdy), (xs[2] + sdx, ys[2] + fdy), (xs[1] + sdx, ys[2] + fdy)], is_closed=True)
    for jx in (0, L):
        msp.add_point((ox + jx, 0), dxfattribs={"layer": "CENTER"})
        centre_mark(msp, (ox + jx, 0), w / 2)
        centerline(msp, (ox + jx, fdy + sy0 - 8), (ox + jx, fdy + sy1 + 8))
    centerline(msp, (ox - w / 2 - 10, 0), (ox + L + w / 2 + 10, 0))
    # cutting-plane mark A-A at mid-length on the plan
    msp.add_line((ox + L / 2, -w / 2 - 18), (ox + L / 2, -w / 2 - 6), dxfattribs={"layer": "CENTER"})
    msp.add_line((ox + L / 2, w / 2 + 6), (ox + L / 2, w / 2 + 18), dxfattribs={"layer": "CENTER"})
    name = "UPPER ARM (L1)" if link == "upper_arm" else "FOREARM (L2)"
    tag = "A-A" if link == "upper_arm" else "B-B"
    label(msp, tag, ox + L / 2, w / 2 + 26, 7)
    label(msp, name + " - PLAN", ox + L / 2, -95, 7)
    label(msp, name + " - FRONT VIEW", ox + L / 2, fdy + sy1 + 22, 7)
    label(msp, "SECTION " + tag, sdx + (cx0 + cx1) / 2, fdy + sy1 + (56 if link == "upper_arm" else 58), 7)
    rows[link] = {"plan_origin": [ox, 0], "front_offset": [ox, fdy], "front_bbox": [sx0 + ox, sy0 + fdy, sx1 + ox, sy1 + fdy],
                  "section_offset": [sdx, fdy], "section_bbox": [cx0 + sdx, cy0 + fdy, cx1 + sdx, cy1 + fdy]}
placements["WRH-003"] = dict(rows, scale=0.5)
doc.saveas(OUT / "WRH-003_base.dxf")

(OUT / "placements.json").write_text(json.dumps(placements, indent=1, default=list))
print(json.dumps(placements, indent=1, default=list))
