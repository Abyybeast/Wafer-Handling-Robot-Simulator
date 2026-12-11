"""Orthographic views of the FreeCAD model for the 2D drawings (geometry from cad/geometry.py).

Run headless:  /opt/freecad/bin/freecadcmd -c "exec(open('cad/make_projections.py').read())"
Writes cad/proj/views.json: for every view, in view coordinates (mm, x right, y up on the sheet, true size):
  visible / hidden   edges after hidden-line removal (TechDraw.projectEx), as lines, circles, arcs or polylines
  sections           faces in the cutting plane, per part, as closed loops (for the hatching, ISO 128-50)
  bearings           ISO 8826-1 simplified rectangles for the bearings in a section
  centres            centre marks and centre lines from the cylindrical faces (ISO 128-24, long-dash dotted narrow)
  breaks             edges on the boundary of a detail view (drawn narrow, ISO 128-24 01.1)

View frames (first-angle arrangement, ISO 5456-2): front = viewer at -y (u = +x, v = +z), top = viewer at +z
(u = +x, v = +y), left = viewer at -x (u = -y, v = +z), right_x = viewer at +x (u = +y, v = +z).
In a longitudinal section, fasteners, dowels and solid shafts are not cut (ISO 128-44); bearings are drawn
as simplified symbols.
"""
import json
import math
import os
import sys
import time

import FreeCAD as App
import Part
import TechDraw
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "cad")
sys.path.insert(0, HERE)
import design  # noqa: E402
import geometry as G  # noqa: E402

D = design.D
os.makedirs(os.path.join(HERE, "proj"), exist_ok=True)
FRAMES = {"front": (V(1, 0, 0), V(0, 0, 1), V(0, -1, 0)), "top": (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)),
          "left": (V(0, -1, 0), V(0, 0, 1), V(-1, 0, 0)), "right_x": (V(0, 1, 0), V(0, 0, 1), V(1, 0, 0)),
          "bottom": (V(1, 0, 0), V(0, -1, 0), V(0, 0, -1)), "back": (V(-1, 0, 0), V(0, 0, 1), V(0, 1, 0)),
          "front_h": (V(0, 0, 1), V(-1, 0, 0), V(0, -1, 0))}   # front_h: axis horizontal, +z to the right, viewer at -y
FASTENER = ("ISO 4762", "ISO 10642", "ISO 8734")
SOLID_SHAFTS = ("shaft2", "post")


def frame_matrix(u, v, w):
    return App.Matrix(u.x, u.y, u.z, 0, v.x, v.y, v.z, 0, w.x, w.y, w.z, 0, 0, 0, 0, 1)


def to_view(shape, fr):
    s = shape.copy()
    s.transformShape(frame_matrix(*FRAMES[fr]))
    return s


R4 = lambda x: round(x, 7)  # noqa: E731


def prims(edges):
    out = []
    for e in edges:
        try:
            c = e.Curve
        except Exception:  # noqa: BLE001
            continue
        n = c.__class__.__name__
        if e.Length < 1e-4:
            continue
        if n in ("Line", "LineSegment"):
            p1, p2 = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter)
            out.append(["L", R4(p1.x), R4(p1.y), R4(p2.x), R4(p2.y)])
        elif n == "Circle":
            cc, r = c.Center, c.Radius
            if e.isClosed() or abs(e.LastParameter - e.FirstParameter - 2 * math.pi) < 1e-6:
                out.append(["C", R4(cc.x), R4(cc.y), R4(r)])
            else:
                ps, pe = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter)
                a_s = math.degrees(math.atan2(ps.y - cc.y, ps.x - cc.x))
                a_e = math.degrees(math.atan2(pe.y - cc.y, pe.x - cc.x))
                if c.Axis.z < 0:
                    a_s, a_e = a_e, a_s
                out.append(["A", R4(cc.x), R4(cc.y), R4(r), R4(a_s), R4(a_e)])
        else:
            pts = e.discretize(Deflection=0.01)
            out.append(["P", [[R4(p.x), R4(p.y)] for p in pts]])
    return out


def sample(p, step=0.5):
    t = p[0]
    if t == "L":
        x1, y1, x2, y2 = p[1:]
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / step) + 1)
        return [(x1 + (x2 - x1) * i / (n - 1), y1 + (y2 - y1) * i / (n - 1)) for i in range(n)]
    if t == "C":
        x, y, r = p[1:]
        n = max(8, int(2 * math.pi * r / step))
        return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    if t == "A":
        x, y, r, a0, a1 = p[1:]
        span = (a1 - a0) % 360 or 360
        n = max(4, int(math.radians(span) * r / step) + 1)
        return [(x + r * math.cos(math.radians(a0 + span * i / (n - 1))), y + r * math.sin(math.radians(a0 + span * i / (n - 1)))) for i in range(n)]
    return [tuple(q) for q in p[1]]


def dedupe(ps):
    seen, out = set(), []
    for p in ps:
        if p[0] == "L":
            a, b = (round(p[1], 2), round(p[2], 2)), (round(p[3], 2), round(p[4], 2))
            if a == b:
                continue
            k = ("L",) + tuple(sorted([a, b]))
        elif p[0] == "C":
            k = ("C", round(p[1], 2), round(p[2], 2), round(p[3], 2))
        elif p[0] == "A":
            k = ("A", round(p[1], 2), round(p[2], 2), round(p[3], 2), round(p[4] % 360, 1), round(p[5] % 360, 1))
        else:
            k = ("P", tuple((round(x, 2), round(y, 2)) for x, y in p[1][:: max(1, len(p[1]) // 6)]))
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def drop_covered(hidden, visible, tol=0.05):
    grid = {}
    cell = 1.0
    for p in visible:
        for (x, y) in sample(p, 0.25):
            grid.setdefault((int(math.floor(x / cell)), int(math.floor(y / cell))), []).append((x, y))

    def near(x, y):
        i, j = int(math.floor(x / cell)), int(math.floor(y / cell))
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for (a, b) in grid.get((i + di, j + dj), ()):
                    if (a - x) ** 2 + (b - y) ** 2 < 0.3 ** 2:
                        return True
        return False
    out = []
    for p in hidden:
        pts = sample(p, 1.0)
        if not all(near(x, y) for (x, y) in pts):
            out.append(p)
    return out


def centres(shapes, r_min=0.0, r_max=1e9, ext=3.0):
    marks, lines = {}, {}
    for s in shapes:
        for f in s.Faces:
            srf = f.Surface
            if srf.__class__.__name__ != "Cylinder":
                continue
            r = srf.Radius
            if r < r_min or r > r_max:
                continue
            u0, u1, _, _ = f.ParameterRange
            if u1 - u0 < math.pi - 1e-3:
                continue
            a, c = srf.Axis, srf.Center
            ts = [(vx.Point - c).dot(a) for vx in f.Vertexes] or [0.0]
            if abs(a.z) > 0.999:
                k = (round(c.x, 2), round(c.y, 2))
                marks[k] = max(marks.get(k, 0.0), r)
            elif abs(a.z) < 1e-3:
                d = V(a.x, a.y, 0)
                d.normalize()
                if d.x < -1e-9 or (abs(d.x) < 1e-9 and d.y < 0):
                    d = d * -1
                    ts = [-t for t in ts]
                p0 = V(c.x, c.y, 0)
                off = round(p0.x * d.y - p0.y * d.x, 2)            # signed distance of the axis line from the origin
                t0 = p0.x * d.x + p0.y * d.y
                key = (round(d.x, 4), round(d.y, 4), off)
                lines.setdefault(key, []).append((t0 + min(ts) - ext, t0 + max(ts) + ext))
    ml = []
    for (dx, dy, off), iv in lines.items():
        iv.sort()
        cur = list(iv[0])
        for a, b in iv[1:]:
            if a <= cur[1] + 1e-6:
                cur[1] = max(cur[1], b)
            else:
                ml.append((dx, dy, off, cur[0], cur[1]))
                cur = [a, b]
        ml.append((dx, dy, off, cur[0], cur[1]))
    out_lines = []
    for dx, dy, off, a, b in ml:
        nx, ny = dy, -dx                                          # point on the line: off * n
        out_lines.append([R4(off * nx + a * dx), R4(off * ny + a * dy), R4(off * nx + b * dx), R4(off * ny + b * dy)])
    return {"marks": [[x, y, R4(r)] for (x, y), r in marks.items()], "lines": out_lines}


def section_faces(shape, z_cut, tol=1e-4):
    loops = []
    for f in shape.Faces:
        bb = f.BoundBox
        if bb.ZLength > tol or abs(bb.ZMax - z_cut) > tol:
            continue
        ws = []
        for w in [f.OuterWire] + [w for w in f.Wires if not w.isSame(f.OuterWire)]:
            pts = w.discretize(Deflection=0.01)
            ws.append([[R4(p.x), R4(p.y)] for p in pts])
        loops.append(ws)
    return loops


def make_view(name, recs, frame, cut=None, clip=None, hidden=False, unsectioned=(), bearings_as_symbols=True,
              c_rmin=0.0, c_rmax=1e9, c_parts=None, c_ext=3.0, extra_whole=()):
    """recs: list of (rec, shape in world coords). cut: z_view of the cutting plane (material z_view <= cut is kept).
    clip: [x0, y0, x1, y1] in view coordinates (detail view). extra_whole: unsectioned parts kept whole although they lie
    entirely in front of the cut (a part that carries another part crossing the cut)."""
    t0 = time.time()
    shapes, keep_recs, sec, brg = [], [], [], []
    BIG = 1e5
    for rec, shp in recs:
        sv = to_view(shp, frame)
        is_brg = rec.id.startswith("brg_")
        whole = cut is None or any(f in rec.std for f in FASTENER) or rec.id in SOLID_SHAFTS or rec.id in unsectioned
        piece = sv
        if cut is not None and whole and sv.BoundBox.ZMin > cut + 1e-6 and rec.id not in extra_whole:
            continue                                 # unsectioned part entirely in front of the cutting plane: removed
        if cut is not None and not whole:
            box = Part.makeBox(2 * BIG, 2 * BIG, BIG, V(-BIG, -BIG, cut - BIG))
            if not sv.BoundBox.intersect(box.BoundBox):
                continue
            piece = sv.common(box)
            if piece.Volume < 1e-6:
                continue
        if clip is not None:
            cb = Part.makeBox(clip[2] - clip[0], clip[3] - clip[1], 2 * BIG, V(clip[0], clip[1], -BIG))
            if not piece.BoundBox.intersect(cb.BoundBox):
                continue
            piece = piece.common(cb)
            if piece.Volume < 1e-6:
                continue
        shapes.append(piece)
        keep_recs.append(rec)
        if cut is not None and not whole:
            lp = section_faces(piece, cut)
            if lp:
                if is_brg and bearings_as_symbols:
                    for face in lp:
                        xs = [p[0] for p in face[0]]
                        ys = [p[1] for p in face[0]]
                        brg.append({"part": rec.id, "box": [min(xs), min(ys), max(xs), max(ys)]})
                else:
                    sec.append({"part": rec.id, "label": rec.label, "material": rec.material, "loops": lp})
    if not shapes:
        return None
    comp = Part.makeCompound(shapes)
    res = TechDraw.projectEx(comp, V(0, 0, 1))
    vis = []
    for i in (0, 1, 2, 3):
        if res[i] is not None:
            vis += res[i].Edges
    vis_p = dedupe(prims(vis))
    hid_p = []
    if hidden:
        hid = []
        for i in (5, 7, 8):
            if res[i] is not None:
                hid += res[i].Edges
        hid_p = drop_covered(dedupe(prims(hid)), vis_p)
    breaks = []
    if clip is not None:
        def on_boundary(p):
            pts = sample(p, 2.0)
            return all(min(abs(x - clip[0]), abs(x - clip[2])) < 1e-3 or min(abs(y - clip[1]), abs(y - clip[3])) < 1e-3 for x, y in pts)
        breaks = [p for p in vis_p if on_boundary(p)]
        vis_p = [p for p in vis_p if not on_boundary(p)]
    # merge bearing ring pairs into one rectangle per side of the axis
    merged = []
    for b in brg:
        x0, y0, x1, y1 = b["box"]
        for m in merged:
            if m["part"] == b["part"] and not (x1 < m["box"][0] - 1.0 or x0 > m["box"][2] + 1.0 or y1 < m["box"][1] - 1.0 or y0 > m["box"][3] + 1.0):
                m["box"] = [min(m["box"][0], x0), min(m["box"][1], y0), max(m["box"][2], x1), max(m["box"][3], y1)]
                break
        else:
            merged.append({"part": b["part"], "box": [x0, y0, x1, y1]})
    if cut is None and clip is None:
        cshapes = [to_view(shp, frame) for rec, shp in recs if (c_parts is None or rec.id in c_parts) and not any(f in rec.std for f in FASTENER)]
    else:                                   # sections and details: only the features left in the cut material
        cshapes = [s for s, rec in zip(shapes, keep_recs) if (c_parts is None or rec.id in c_parts) and not any(f in rec.std for f in FASTENER)]
    cen = centres(cshapes, c_rmin, c_rmax, c_ext)
    if clip is not None:
        cen["marks"] = [m for m in cen["marks"] if clip[0] <= m[0] <= clip[2] and clip[1] <= m[1] <= clip[3]]
        cl = []
        for x1, y1, x2, y2 in cen["lines"]:
            if abs(x1 - x2) < 1e-6 and clip[0] <= x1 <= clip[2]:
                cl.append([x1, max(min(y1, y2), clip[1] - c_ext), x2, min(max(y1, y2), clip[3] + c_ext)])
            elif abs(y1 - y2) < 1e-6 and clip[1] <= y1 <= clip[3]:
                cl.append([max(min(x1, x2), clip[0] - c_ext), y1, min(max(x1, x2), clip[2] + c_ext), y2])
        cen["lines"] = [c for c in cl if (c[2] - c[0]) ** 2 + (c[3] - c[1]) ** 2 > 1.0]
    bb = comp.BoundBox
    out = {"frame": frame, "cut": cut, "clip": clip, "visible": vis_p, "hidden": hid_p, "sections": sec, "bearings": merged,
           "centres": cen, "breaks": breaks, "bbox": [R4(bb.XMin), R4(bb.YMin), R4(bb.XMax), R4(bb.YMax)],
           "parts": sorted({r.id for r in keep_recs}), "elapsed_s": round(time.time() - t0, 1)}
    print(f"{name}: {len(vis_p)} visible, {len(hid_p)} hidden, {len(sec)} section parts, {len(merged)} bearings, "
          f"{len(cen['marks'])} marks, {len(cen['lines'])} centre lines, {out['elapsed_s']} s")
    return out


# ------------------------------------------------------------------------------------------------ records and poses
robot = G.robot_records()
cell = G.cell_records()
REC = {r.id: r for r in robot}


def posed_robot(tr, groups=G.MOVING + ("drive", "hub", "bellows") + G.DRIVE_MOVING, skip=()):
    out = []
    for r in robot:
        if r.group not in groups or r.id in skip:
            continue
        out.append((r, G.posed(r.shape, tr[r.group]) if r.group in tr else r.shape))
    return out


def straight_pose():
    """Drawing pose of the arm: theta1 = theta2 = 0 (links in line along +x), wrist at L1 + L2."""
    L1, L2 = D["L1"], D["L2"]
    return {"upper_arm": (0.0, 0.0, 0.0, 0.0), "forearm": (0.0, L1, 0.0, 0.0), "wrist": (0.0, L1 + L2, 0.0, 0.0),
            "blade": (0.0, L1 + L2, 0.0, 0.0), "pads": (0.0, L1 + L2, 0.0, 0.0), "wafer": (0.0, L1 + L2 + D["d_w"], 0.0, 0.0)}


views = {}
t_all = time.time()
# -- WRH-001 general arrangement: robot in PM2 at Z high with a wafer; wafers on the PM1/PM3 chucks
tr_ga, _ = G.pose_transforms(90.0, D["r_st"], D["z_stroke"])
ga = [(r, r.shape) for r in cell if not any(f in r.std for f in FASTENER) and r.group not in ("efem", "cables", "sig_cables")]      # the EFEM and the drive cables have their own sheets, WRH-017 and WRH-018; the gauge and valve cables are in the 3D model only
ga += [(r, s) for r, s in posed_robot(tr_ga) if not any(f in r.std for f in FASTENER) and not r.id.startswith("brg_")]
for s in G.ST:
    if s["kind"] == "PM" and s["name"] != "PM2":
        w = G.Rec(f"{s['name']}/wafer_pins", "Wafer on the lift pins", "pm_wafer", "Silicon", G.rotz(G.mv(G.wafer(), D["r_st"], 0, D["pin_z1"]), s["angle_deg"]))
        ga.append((w, w.shape))
robot_ids = {r.id for r in robot}
pumps = {r.id for r, _ in ga if r.group in ("pumps", "gas") and not r.id.split("/")[-1].startswith(("fv_", "llr_", "gas_line"))}   # purchased envelopes, drawn
#   in view (not hatched); the welded fore-vacuum and roughing tube runs are sectioned like made parts
# the PM gauges (axis z = 150) cross the plan cut and are drawn whole; their reducers, which lie entirely above it, are
# kept with them so the gauges do not float off the chamber
pm_reducers = {r.id for r, _ in ga if r.id.endswith("/pm_reducer")}
views["ga_plan"] = make_view("ga_plan", ga, "top", cut=121.0, unsectioned=robot_ids | pumps, c_rmin=40.0, extra_whole=pm_reducers,
                             c_parts={r.id for r, _ in ga if r.id.endswith(("pm_chamber", "pm_puck")) or r.id in ("hub",)})
views["ga_sec_a"] = make_view("ga_sec_a", ga, "right_x", cut=0.0, unsectioned=robot_ids | pumps, c_rmin=40.0,
                              c_parts={r.id for r, _ in ga if r.id.endswith(("pm_chamber", "pm_puck")) or r.id in ("hub", "drive_housing")})
# -- WRH-017 EFEM arrangement: the EFEM with the two load locks it serves; plan cut at z = 121 as on WRH-001, section on x = 0
ef = [(r, r.shape) for r in cell if (r.group == "efem" or (r.station or "").startswith("LL")) and not any(f in r.std for f in FASTENER)]
ef_uns = {r.id for r, _ in ef if (r.group == "efem" and not r.id.startswith(("efem_enclosure", "efem_frame"))) or r.group == "pumps"}
views["efem_plan"] = make_view("efem_plan", ef, "top", cut=121.0, unsectioned=ef_uns, c_rmin=40.0)
views["efem_sec_a"] = make_view("efem_sec_a", ef, "right_x", cut=0.0, unsectioned=ef_uns, c_rmin=40.0)
# -- WRH-018 drive cable routing: electronics box, gland, the two cables and the terminal box on the frame leg; plan cut at
#    z = -200 (through the box and the terminal box, above the cables) and the view from +y
cb_ids = {"drive_housing", "bottom_plate", "ebox", "ebox_lid", "pcb", "tc_frame"} | {f"box_standoff{i}" for i in (1, 2, 3, 4)}
cb = [(r, r.shape) for r in list(cell) + list(robot) if r.group == "cables" or r.id in cb_ids]
cb_uns = {"cab_gland", "cab_can", "cab_pwr", "pcb"}
views["cab_plan"] = make_view("cab_plan", cb, "top", cut=-200.0, unsectioned=cb_uns, clip=[-150.0, -150.0, 330.0, 400.0], c_rmin=3.0)
views["cab_back"] = make_view("cab_back", cb, "back", hidden=False, clip=[-330.0, -520.0, 150.0, -20.0], c_rmin=3.0)
# -- WRH-005 arm assembly, links in line
st = straight_pose()
arm = posed_robot(st)
arm = [(r, s) for r, s in arm if r.group != "wafer"]
uns = {"drive_housing"}
views["arm_sec_a"] = make_view("arm_sec_a", arm, "front", cut=0.0, clip=[-200.0, -140.0, 1000.0, 130.0], c_rmin=1.0)
views["arm_plan"] = make_view("arm_plan", arm, "top", hidden=False, c_rmin=1.0)
views["arm_det_c"] = make_view("arm_det_c", arm, "front", cut=0.0, unsectioned=uns, clip=[D["L1"] - 45.0, 38.0, D["L1"] + 45.0, 104.0], c_rmin=1.0)
views["arm_det_d"] = make_view("arm_det_d", arm, "front", cut=0.0, unsectioned=uns,
                               clip=[D["L1"] + D["L2"] - 35.0, 78.0, D["L1"] + D["L2"] + 65.0, 117.0], c_rmin=1.0)
views["arm_det_e"] = make_view("arm_det_e", arm, "front", cut=0.0, unsectioned=uns, clip=[-50.0, 36.0, 50.0, 72.0], c_rmin=1.0)
# -- part drawings
for key, rid in (("ua", "ua_housing"), ("fa", "fa_housing")):
    rec = REC[rid]
    one = [(rec, rec.shape)]
    L = D["L1"] if key == "ua" else D["L2"]
    views[f"{key}_sec_a"] = make_view(f"{key}_sec_a", one, "front", cut=0.0, c_rmin=1.0)
    views[f"{key}_top"] = make_view(f"{key}_top", one, "top", hidden=True, c_rmin=1.0)
    views[f"{key}_bottom"] = make_view(f"{key}_bottom", one, "bottom", hidden=False, c_rmin=1.0)
    # transverse section B-B at mid-length, seen from -x (viewer on the shoulder/elbow side), placed right of the front view
    views[f"{key}_sec_b"] = make_view(f"{key}_sec_b", one, "left", cut=-(L / 2), c_rmin=1.0)
    # detail at the distal joint, section A-A enlarged
    zc = rec.shape.BoundBox
    views[f"{key}_det"] = make_view(f"{key}_det", one, "front", cut=0.0,
                                    clip=[L - 40.0, zc.ZMin - 6.0, L + 45.0, zc.ZMax + 2.0] if key == "ua" else [L - 40.0, zc.ZMin - 2.0, L + 40.0, zc.ZMax + 2.0], c_rmin=1.0)
for cov, rid in (("uac", "ua_cover"), ("fac", "fa_cover")):
    rec = REC[rid]
    views[f"{cov}_top"] = make_view(f"{cov}_top", [(rec, rec.shape)], "top", hidden=True, c_rmin=1.0)
    views[f"{cov}_sec_a"] = make_view(f"{cov}_sec_a", [(rec, rec.shape)], "front", cut=0.0, c_rmin=1.0)
bl = [(REC["blade"], REC["blade"].shape)]
bl_plain = [(REC["blade"], G.blade(chamfer=False))]       # 0.2 mm chamfer by note at 1:1, drawn in the 5:1 section
views["bl_top"] = make_view("bl_top", bl_plain, "top", hidden=False, c_rmin=1.0)
views["bl_front"] = make_view("bl_front", bl_plain, "front", hidden=True, c_rmin=1.0)
px, py = G.pad_xy()[1]
views["bl_sec_b"] = make_view("bl_sec_b", bl, "front", cut=-py, clip=[px - 10.0, G.Z_BL - 1.0, px + 10.0, G.Z_BL + D["bl_t"] + 1.0], c_rmin=1.0)
views["bl_sec_c"] = make_view("bl_sec_c", bl, "left", cut=-(D["d_w"] + D["bl_xt"] - 20.0), c_rmin=1.0,
                             clip=[-D["bl_w"] / 2 - 3.0, G.Z_BL - 1.0, -D["bl_gap"] / 2 + 3.0, G.Z_BL + D["bl_t"] + 1.0])
# -- drive unit (WRH-006) and its parts (WRH-007 ...), drive at Z low, theta = 0
import drive as DR  # noqa: E402
DRIVE_GROUPS = ("drive", "bellows") + G.DRIVE_MOVING
dr = [(r, r.shape) for r in robot if r.group in DRIVE_GROUPS]
DR_UNS = {"ball_screw", "rail_a", "rail_b", "block_a", "block_b", "z_motor", "coupling", "home_sensor"} | {r.id for r, _ in dr if r.id.startswith("standoff")}
views["dr_sec_a"] = make_view("dr_sec_a", dr, "front", cut=0.0, unsectioned=DR_UNS, c_rmin=3.0,
                              c_parts={"drive_housing", "bottom_plate", "shaft1", "shaft2", "ball_screw", "carriage_low"})
views["dr_sec_b"] = make_view("dr_sec_b", dr, "top", cut=-205.0, unsectioned=DR_UNS - {"rail_a", "rail_b", "block_a", "block_b"}, c_rmin=3.0,
                              c_parts={"drive_housing", "shaft1", "shaft2"})
views["dr_view_c"] = make_view("dr_view_c", dr, "right_x", hidden=False, c_rmin=3.0, c_parts={"drive_housing"})
PARTV = {  # part: [(view key, frame, kwargs)]
    "drive_housing": [("sec_a", "front", dict(cut=0.0)), ("top", "top", {}), ("bottom", "bottom", {}), ("back", "back", {})],
    "bottom_plate": [("sec_a", "front", dict(cut=0.0)), ("bottom", "bottom", {})],
    "bearing_cover": [("sec_a", "front", dict(cut=0.0)), ("top", "top", {})],
    "carriage_upper": [("sec_a", "front", dict(cut=0.0)), ("top", "top", {}), ("bottom", "bottom", {}), ("side", "right_x", {})],
    "carriage_mid": [("sec_a", "front", dict(cut=0.0)), ("top", "top", {})],
    "carriage_low": [("sec_a", "front", dict(cut=0.0)), ("top", "top", {}), ("bottom", "bottom", {})],
    "carriage_cap": [("sec_a", "front", dict(cut=0.0)), ("bottom", "bottom", {})],
    "shaft1": [("sec_a", "front_h", dict(cut=0.0)), ("end_t", "top", {}), ("end_b", "bottom", {})],
    "shaft2": [("front", "front_h", {}), ("end_b", "bottom", {})],
    "ebox": [("back", "back", {}), ("top", "top", {}), ("side", "right_x", {})],
    "ebox_lid": [("back", "back", {})],
    "box_standoff1": [("front", "front", {}), ("side", "right_x", {})],
    "standoff1": [("front", "front", {})],
}
for pid in ("rotor1_hub", "rotor2_hub", "enc1_hub", "enc2_hub", "spacer1", "spacer1b", "spacer2", "sleeve_61806_1",
            "seal1_magnet", "seal2_magnet"):
    PARTV[pid] = [("sec_a", "front", dict(cut=0.0))]
for pid in ("shaft1_clamp", "shaft2_clamp"):
    PARTV[pid] = [("sec_a", "front", dict(cut=0.0)), ("top", "top", {})]
for pid, sd in (("seal1_pole_a", DR.SEAL1), ("seal2_pole_a", DR.SEAL2)):
    PARTV[pid] = [("sec_a", "front", dict(cut=0.0)),
                  ("det", "front", dict(cut=0.0, clip=[sd["ri"] - 0.4, sd["z0"] - 0.3, sd["ri"] + DR.TOOTH["h"] + 1.2, sd["z0"] + sd["pole"] + 0.3]))]


def profile(shape):
    """Axisymmetric features about the z axis: cylinders (r, z0, z1, bore?), planes normal to z (z, r_in, r_out), cones."""
    cyl_, pl_, cone_ = [], [], []
    for f in shape.Faces:
        srf = f.Surface
        n = srf.__class__.__name__
        u0, u1, v0, v1 = f.ParameterRange
        um, vm = (u0 + u1) / 2, (v0 + v1) / 2
        if n == "Cylinder" and abs(abs(srf.Axis.z) - 1) < 1e-6 and math.hypot(srf.Center.x, srf.Center.y) < 1e-4:
            p, nv = f.valueAt(um, vm), f.normalAt(um, vm)
            inner = (nv.x * p.x + nv.y * p.y) < 0
            bb = f.BoundBox
            cyl_.append([R4(srf.Radius), R4(bb.ZMin), R4(bb.ZMax), inner, R4(math.degrees(u1 - u0))])
        elif n == "Plane" and abs(abs(f.normalAt(um, vm).z) - 1) < 1e-6:
            z = f.BoundBox.ZMin
            ro = max(math.hypot(p.x, p.y) for p in f.OuterWire.discretize(Deflection=0.01))
            ri = 0.0
            if not f.isInside(V(0, 0, z), 1e-4, True):
                rs = [e.Curve.Radius for w in f.Wires for e in w.Edges
                      if e.Curve.__class__.__name__ == "Circle" and math.hypot(e.Curve.Center.x, e.Curve.Center.y) < 1e-4]
                ri = min(rs) if rs else min(math.hypot(p.x, p.y) for w in f.Wires for p in w.discretize(Deflection=0.01))
            pl_.append([R4(z), R4(ri), R4(ro), R4(f.normalAt(um, vm).z)])
        elif n == "Cone" and abs(abs(srf.Axis.z) - 1) < 1e-6:
            bb = f.BoundBox
            cone_.append([R4(bb.ZMin), R4(bb.ZMax), R4(min(math.hypot(v.Point.x, v.Point.y) for v in f.Vertexes)),
                          R4(max(math.hypot(v.Point.x, v.Point.y) for v in f.Vertexes))])
    return {"cyl": cyl_, "plane": pl_, "cone": cone_}


profiles = {}
for pid, vl in PARTV.items():
    rec = REC[pid]
    one = [(rec, rec.shape)]
    for key, fr, kw in vl:
        views[f"p_{pid}_{key}"] = make_view(f"p_{pid}_{key}", one, fr, hidden=("cut" not in kw), c_rmin=0.5, **kw)
    bb = rec.shape.BoundBox
    profiles[pid] = dict(profile(rec.shape), bbox=[R4(bb.XMin), R4(bb.YMin), R4(bb.ZMin), R4(bb.XMax), R4(bb.YMax), R4(bb.ZMax)],
                         volume_mm3=R4(rec.shape.Volume), material=rec.material, label=rec.label)
bbx = {}
for r, shp in dr:
    bb = shp.BoundBox
    bbx[r.id] = [R4(bb.XMin), R4(bb.YMin), R4(bb.ZMin), R4(bb.XMax), R4(bb.YMax), R4(bb.ZMax)]
views["_drive"] = {"profiles": profiles, "bbox": bbx, "seal1": DR.SEAL1, "seal2": DR.SEAL2, "tooth": DR.TOOTH,
                   "tooth_z1": DR.tooth_z(DR.SEAL1), "tooth_z2": DR.tooth_z(DR.SEAL2)}
views["_meta"] = {"z_bl": G.Z_BL, "pads": G.pad_xy(), "wr_screws": G.WR_SCREWS, "wr_dowels": G.WR_DOWELS,
                  "ua_cover_screws": G.ua_cover_screws(), "fa_cover_screws": G.fa_cover_screws(), "elapsed_s": round(time.time() - t_all, 1),
                  "ga_pose": {"phi_deg": 90.0, "r_mm": D["r_st"], "dz_mm": D["z_stroke"]}, "ga_cut_z": 121.0}
with open(os.path.join(HERE, "proj", "views.json"), "w") as fh:
    json.dump(views, fh, separators=(",", ":"))
print("done", round(time.time() - t_all, 1), "s")
