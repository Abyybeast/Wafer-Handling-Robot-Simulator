"""Geometry of the cluster-tool cell and its transfer robot (FreeCAD Part), version 2: machined parts with their
holes, seals, fasteners, bearings and belt drive. Every dimension comes from cad/design.py or is a named constant
here with its reason; standard parts follow the standards listed in the design table.

Frames
  cell parts          absolute: z = 0 on the TC floor, robot axis at x = y = 0
  station parts       built in a station frame (x radial, y tangential), then rotated to the station angle
  robot parts         local frames, z absolute: upper arm (shoulder at the origin, elbow at x = L1), forearm (elbow
                      at the origin, wrist at x = L2), wrist group (wrist axis at the origin, x toward the wafer)

build() returns a list of Part records: id, label, group (the mesh/mass group used by the simulator), material,
shape, station (or None), std (standard designation of a purchased part, or ""), and FEATURES (holes and threads
per part, in the part's own frame) for the drawings.
"""
from __future__ import annotations

import math
import os
import sys

import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design  # noqa: E402

D = design.D
Z = V(0, 0, 1)
O = V(0, 0, 0)

# ------------------------------------------------------------------------------------------------ standard parts
SHCS = {3: (5.5, 3.0, 2.5), 4: (7.0, 4.0, 3.0), 5: (8.5, 5.0, 4.0), 6: (10.0, 6.0, 5.0), 8: (13.0, 8.0, 6.0)}  # ISO 4762 dk, k, s
CSK4 = (8.96, 2.48, 2.5)                       # ISO 10642 M4: dk (theoretical), k, hex key
CLR = {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0}  # ISO 273 medium
PITCH = {3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25}  # ISO 261 coarse
TAP = {m: round(m - p, 1) for m, p in PITCH.items()}  # tap drill d - P
BRG = {"61806": (30.0, 42.0, 7.0), "61804": (20.0, 32.0, 7.0)}  # ISO 15 d, D, B
ORING_W, ORING_D = 7.2, 4.0                    # groove for a 5.33 mm cross-section (25 % squeeze, design)


def cbore(m):
    dk, k, _ = SHCS[m]
    return dk + 1.0, k + 0.4


# ------------------------------------------------------------------------------------------------ primitives
def cyl(r, h, x=0.0, y=0.0, z=0.0, d=Z):
    return Part.makeCylinder(r, h, V(x, y, z), d)


def ann(ro, ri, h, x=0.0, y=0.0, z=0.0, d=Z):
    d = V(d)
    d.normalize()
    p = V(x, y, z)
    return Part.makeCylinder(ro, h, p, d).cut(Part.makeCylinder(ri, h + 0.2, p - d * 0.1, d))


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def pface(pts, z=0.0):
    vs = [V(x, y, z) for (x, y) in pts]
    return Part.Face(Part.makePolygon(vs + [vs[0]]))


def round_convex(face, r):
    return face.makeOffset2D(-r, join=0).makeOffset2D(r, join=0)


def round_concave(face, r):
    return face.makeOffset2D(r, join=0).makeOffset2D(-r, join=0)


def rrect(cx, cy, w, h, r, z=0.0):
    f = pface([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)], z)
    return round_convex(f, r) if r > 0 else f


def ext(face, z0, h):
    f = face.copy()
    f.translate(V(0, 0, z0 - f.BoundBox.ZMin))
    return f.extrude(V(0, 0, h))


def ring_face(face, d_in, d_out):
    """Groove ring between offsets d_in and d_out of a face outline."""
    return face.makeOffset2D(d_out, join=0).cut(face.makeOffset2D(d_in, join=0))


def tapered(L, R0, R1):
    """Plan outline of a link: circles R0 at (0, 0) and R1 at (L, 0) joined by their outer tangents."""
    cg = (R0 - R1) / L
    sg = math.sqrt(1.0 - cg * cg)
    t0u, t1u = V(R0 * cg, R0 * sg, 0), V(L + R1 * cg, R1 * sg, 0)
    t0d, t1d = V(R0 * cg, -R0 * sg, 0), V(L + R1 * cg, -R1 * sg, 0)
    edges = [Part.Arc(t0u, V(-R0, 0, 0), t0d).toShape(), Part.LineSegment(t0d, t1d).toShape(),
             Part.Arc(t1d, V(L + R1, 0, 0), t1u).toShape(), Part.LineSegment(t1u, t0u).toShape()]
    return Part.Face(Part.Wire(edges))


def edge_y(L, R0, R1, x):
    """Half-width of the tapered outline at x (on the straight part)."""
    cg = (R0 - R1) / L
    sg = math.sqrt(1.0 - cg * cg)
    x0, y0, x1, y1 = R0 * cg, R0 * sg, L + R1 * cg, R1 * sg
    return y0 + (x - x0) * (y1 - y0) / (x1 - x0), (cg, sg)


def slot_x(x0, x1, w, h, r, zc, yc=0.0):
    """Prism along x from x0 to x1 with a rounded w (y) x h (z) section centred at (yc, zc)."""
    f = rrect(0, 0, h, w, r)                 # built in x-y: x stands for z, y for y
    s = f.extrude(V(0, 0, x1 - x0))          # along z
    s.rotate(O, V(0, 1, 0), 90)              # z -> x, x -> -z
    s.translate(V(x0, yc, zc))
    return s


def rotz(shape, deg, x=0.0, y=0.0):
    s = shape.copy()
    s.rotate(V(x, y, 0), Z, deg)
    return s


def mv(shape, x=0.0, y=0.0, z=0.0):
    s = shape.copy()
    s.translate(V(x, y, z))
    return s


def fuse(shapes):
    shapes = [s for s in shapes if s is not None]
    out = shapes[0]
    if len(shapes) > 1:
        out = out.fuse(shapes[1:])
    return out.removeSplitter()


def cut(base, tools):
    tools = [t for t in tools if t is not None]
    if not tools:
        return base
    return base.cut(Part.makeCompound(tools) if len(tools) > 1 else tools[0]).removeSplitter()


# ------------------------------------------------------------------------------------------------ fasteners
def shcs(m, L):
    """ISO 4762 socket head cap screw: head bearing face at z = 0, head up (0..k), shank down (-L..0)."""
    dk, k, s = SHCS[m]
    head = cyl(dk / 2, k, z=0)
    pts = [V(s / math.sqrt(3) * math.cos(math.radians(60 * i)), s / math.sqrt(3) * math.sin(math.radians(60 * i)), 0) for i in range(6)]
    hexf = Part.Face(Part.makePolygon(pts + [pts[0]]))
    sock = ext(hexf, k - 0.6 * k, 0.6 * k + 0.1)
    head = head.cut(sock)
    shank = cyl(m / 2, L, z=-L)
    try:
        head = head.makeChamfer(min(0.3, k * 0.1), [e for e in head.Edges if abs(e.BoundBox.ZMax - k) < 1e-6 and e.Curve.__class__.__name__ == "Circle" and abs(e.Curve.Radius - dk / 2) < 1e-6])
    except Exception:  # noqa: BLE001
        pass
    return fuse([head, shank])


def csk4(L):
    """ISO 10642 M4 countersunk socket screw, head top at z = 0, overall length L (head included)."""
    dk, k, s = CSK4
    cone = Part.makeCone(4.0 / 2, dk / 2, k, V(0, 0, -k))
    pts = [V(s / math.sqrt(3) * math.cos(math.radians(60 * i)), s / math.sqrt(3) * math.sin(math.radians(60 * i)), 0) for i in range(6)]
    sock = ext(Part.Face(Part.makePolygon(pts + [pts[0]])), -1.6, 1.7)
    shank = cyl(2.0, L - k, z=-L)
    return fuse([cone.cut(sock), shank])


def place(shape, x, y, z, flip=False):
    s = shape.copy()
    if flip:
        s.rotate(O, V(1, 0, 0), 180)
    s.translate(V(x, y, z))
    return s


def csk_hole(x, y, ztop, m=4):
    """Clearance + 90 deg countersink for an ISO 10642 screw, cutting tool."""
    dk = CSK4[0] + 0.2
    h = (dk - CLR[m]) / 2
    return fuse([Part.makeCone(CLR[m] / 2, dk / 2, h, V(x, y, ztop - h)), cyl(dk / 2, 1.0, x, y, ztop),
                 cyl(CLR[m] / 2, 30, x, y, ztop - 30)])


def bearing(code, z0, x=0.0, y=0.0):
    """Deep groove ball bearing as outer and inner ring (simplified, ISO 8826-1 in the drawings)."""
    d, Dd, B = BRG[code]
    mid = (d + Dd) / 4
    gap = 0.6
    outer = ann(Dd / 2, mid + gap / 2, B, x, y, z0)
    inner = ann(mid - gap / 2, d / 2, B, x, y, z0)
    return outer, inner


def pulley(od, w, bore, z0, lip=1.0, lip_h=0.5, x=0.0, y=0.0):
    core = ann(od / 2, bore / 2, w, x, y, z0)
    lips = [ann(od / 2 + lip / 2 + 0.5, bore / 2, lip_h, x, y, z0), ann(od / 2 + lip / 2 + 0.5, bore / 2, lip_h, x, y, z0 + w - lip_h)]
    return fuse([core] + lips)


def band(L, ra, rb, t, z0, w):
    return ext(tapered(L, ra + t, rb + t), z0, w).cut(ext(tapered(L, ra, rb), z0 - 0.1, w + 0.2))


# ------------------------------------------------------------------------------------------------ records
class Rec:
    __slots__ = ("id", "label", "group", "material", "shape", "station", "std", "qty_key")

    def __init__(self, id, label, group, material, shape, station=None, std="", qty_key=None):
        self.id, self.label, self.group, self.material, self.shape = id, label, group, material, shape
        self.station, self.std, self.qty_key = station, std, qty_key or label


FEATURES = {}          # part key -> list of hole/thread features in the part frame


def feat(part, kind, x, y, z, d, depth, note, axis=(0, 0, -1), n=1):
    FEATURES.setdefault(part, []).append({"kind": kind, "x": round(x, 4), "y": round(y, 4), "z": round(z, 4), "d": d,
                                          "depth": depth, "axis": list(axis), "note": note, "n": n})


# ------------------------------------------------------------------------------------------------ robot: links
UA = dict(L=D["L1"], R0=D["ua_w"] / 2, R1=D["ua_w1"] / 2, t=D["ua_t"], z0=D["ua_z0"], h=D["ua_h"], tc=3.0)
FA = dict(L=D["L2"], R0=D["fa_w"] / 2, R1=D["fa_w1"] / 2, t=D["fa_t"], z0=D["fa_z0"], h=D["fa_h"], tc=3.0)
Z_SH_FL = (40.0, D["ua_z0"])                  # theta-1 shaft flange
Z_BELT1 = (60.0, 68.0)                         # pulleys P1, P2 in the upper arm (band 61..67)
Z_BELT2 = (89.5, 93.5)                         # pulleys P3, P4 in the forearm (band 90..93)
Z_BL = D["z_tp"] - D["pad_h"] - D["bl_t"]      # blade underside 106.5
Z_WR = (Z_BL - D["wr_t"], Z_BL)                # wrist flange 101.5..106.5


def ua_cover_screws():
    L, R0, R1 = UA["L"], UA["R0"], UA["R1"]
    pts = []
    for x in (20.0, 105.0, 195.0, 280.0):          # on the line 6 mm inside the side edge, at round x
        ye, (cg, sg) = edge_y(L, R0, R1, x)
        cx, cy = x, ye - 6.0 / sg
        pts += [(cx, cy), (cx, -cy)]
    return pts


def fa_cover_screws():
    L, R0, R1 = FA["L"], FA["R0"], FA["R1"]
    pts = [(-R0 + 6.0, 0.0)]
    for x in (30.0, 150.0):
        ye, (cg, sg) = edge_y(L, R0, R1, x)
        cx, cy = x, ye - 6.0 / sg
        pts += [(cx, cy), (cx, -cy)]
    return pts


SH_PCD, SH_N = 68.0, 6                          # upper arm to theta-1 shaft flange, M4
POST_PCD, POST_N = 49.0, 3                      # elbow post flange, M3


def upper_arm_housing():
    L, R0, R1, t, z0 = UA["L"], UA["R0"], UA["R1"], UA["t"], UA["z0"]
    ztray = z0 + UA["h"] - UA["tc"]            # 75
    out = tapered(L, R0, R1)
    full = ext(out, z0, ztray - z0)
    body = full.cut(ext(out.makeOffset2D(-t, join=0), z0 + t, ztray - z0))
    bosses = [cyl(27.0, 7.0, 0, 0, z0 + t), cyl(28.0, 7.0, L, 0, z0 + t)]
    bosses += [cyl(5.5, ztray - z0 - t, x, y, z0 + t) for (x, y) in ua_cover_screws()]
    body = fuse([body] + bosses).common(full).removeSplitter()
    d, Dd, B = BRG["61806"]
    tools = [cyl(16.0, t + 0.2, 0, 0, z0 - 0.1), cyl(Dd / 2, B + 0.1, 0, 0, z0 + t),          # shoulder: shaft 2 + B1 seat
             cyl(8.25, t + 0.2, L, 0, z0 - 0.1), cyl(Dd / 2, B + 0.1, L, 0, z0 + t)]           # elbow: post + B2a seat
    feat("upper_arm", "bore", 0, 0, z0 + t, Dd, B, "B1 seat 42 H7, 61806")
    feat("upper_arm", "bore", L, 0, z0 + t, Dd, B, "B2a seat 42 H7, 61806")
    feat("upper_arm", "hole", 0, 0, z0, 32.0, t, "shaft passage")
    feat("upper_arm", "hole", L, 0, z0, 16.5, t, "post bore")
    for i in range(SH_N):
        a = math.radians(30 + 60 * i)
        x, y = SH_PCD / 2 * math.cos(a), SH_PCD / 2 * math.sin(a)
        tools.append(cyl(CLR[4] / 2, t + 0.2, x, y, z0 - 0.1))
        feat("upper_arm", "clear", x, y, z0 + t, CLR[4], t, "M4 clearance", axis=(0, 0, -1))
    for i in range(POST_N):
        a = math.radians(90 + 120 * i)
        x, y = L + POST_PCD / 2 * math.cos(a), POST_PCD / 2 * math.sin(a)
        tools.append(cyl(TAP[3] / 2, 10.0, x, y, z0 - 0.1))
        feat("upper_arm", "tapped", x, y, z0, 3, 10.0, "M3-6H, thread depth 8", axis=(0, 0, 1))
    for (x, y) in ua_cover_screws():
        tools.append(cyl(TAP[4] / 2, 10.1, x, y, ztray - 10.0))
        feat("upper_arm", "tapped", x, y, ztray, 4, 10.0, "M4-6H, thread depth 8")
    return cut(body, tools)


def upper_arm_cover():
    L, R0, R1, z0 = UA["L"], UA["R0"], UA["R1"], UA["z0"]
    zc0 = z0 + UA["h"] - UA["tc"]
    zc1 = z0 + UA["h"]
    out = tapered(L, R0, R1)
    plate = ext(out, zc0, UA["tc"])
    boss = ann(28.0, 21.0, 6.0, L, 0, zc0 - 6.0)
    body = fuse([plate, boss])
    tools = [cyl(21.0, 8.1, L, 0, zc0 - 6.1), cyl(18.0, 4.0, L, 0, zc1 - 2.0)]
    for (x, y) in ua_cover_screws():
        tools.append(csk_hole(x, y, zc1))
        feat("ua_cover", "csk", x, y, zc1, CLR[4], UA["tc"], "4.5 x 90 deg csk 9.2 (ISO 10642 M4)")
    feat("ua_cover", "bore", L, 0, zc0 - 6.0, 42.0, 7.0, "B2b seat 42 H7")
    feat("ua_cover", "hole", L, 0, zc1, 36.0, 1.0, "lip")
    return cut(body, tools)


def forearm_housing():
    L, R0, R1, t, z0 = FA["L"], FA["R0"], FA["R1"], FA["t"], FA["z0"]
    ztray = z0 + FA["h"] - FA["tc"]            # 98
    out = tapered(L, R0, R1)
    full = ext(out, z0, ztray - z0)
    body = full.cut(ext(out.makeOffset2D(-t, join=0), z0 + t, ztray - z0))
    bosses = [ann(20.0, 16.0, 5.0, L, 0, z0 + t)]
    bosses += [cyl(5.5, ztray - z0 - t, x, y, z0 + t) for (x, y) in fa_cover_screws()]
    body = fuse([body] + bosses).common(full).removeSplitter()
    spig_z0 = 52.5
    spigot = ann(15.0, 10.0, z0 - spig_z0 + t, 0, 0, spig_z0)
    body = fuse([body, spigot])
    d, Dd, B = BRG["61804"]
    tools = [cyl(10.0, z0 - spig_z0 + t + 0.4, 0, 0, spig_z0 - 0.2),                # spigot bore through the floor
             cyl(13.0, 1.2, L, 0, z0 - 0.1), cyl(Dd / 2, B + 0.1, L, 0, z0 + 1.0)]   # wrist: lip 26, B3a seat 32
    feat("forearm", "bore", L, 0, z0 + 1.0, Dd, B, "B3a seat 32 H7, 61804")
    feat("forearm", "hole", L, 0, z0, 26.0, 1.0, "lip")
    feat("forearm", "shaft", 0, 0, spig_z0, 30.0, z0 - spig_z0, "spigot 30 k5 for 61806")
    for (x, y) in fa_cover_screws():
        tools.append(cyl(TAP[4] / 2, 8.1, x, y, ztray - 8.0))
        feat("forearm", "tapped", x, y, ztray, 4, 8.0, "M4-6H, thread depth 6")
    return cut(body, tools)


def forearm_cover():
    L, R0, R1, z0 = FA["L"], FA["R0"], FA["R1"], FA["z0"]
    zc0 = z0 + FA["h"] - FA["tc"]
    zc1 = z0 + FA["h"]
    out = tapered(L, R0, R1)
    body = fuse([ext(out, zc0, FA["tc"]), ann(20.0, 16.0, 4.0, L, 0, zc0 - 4.0)])
    tools = [cyl(16.0, 8.0, L, 0, zc0 - 4.1)]
    for (x, y) in fa_cover_screws():
        tools.append(csk_hole(x, y, zc1))
        feat("fa_cover", "csk", x, y, zc1, CLR[4], FA["tc"], "4.5 x 90 deg csk 9.2 (ISO 10642 M4)")
    feat("fa_cover", "bore", L, 0, zc0 - 4.0, 32.0, 7.0, "B3b seat 32 H7")
    return cut(body, tools)


# ------------------------------------------------------------------------------------------------ robot: wrist, blade
WR_SCREWS = [(-12.0, 17.0), (-12.0, -17.0), (12.0, 17.0), (12.0, -17.0)]
WR_DOWELS = [(0.0, 22.0), (0.0, -22.0)]
PAD_ANG = (180.0, 60.0, -60.0)


def pad_xy():
    dw = D["d_w"]
    return [(dw + D["r_pad"] * math.cos(math.radians(a)), D["r_pad"] * math.sin(math.radians(a))) for a in PAD_ANG]


def wrist_flange_face():
    return Part.Face(Part.Wire(Part.makeCircle(D["wr_d"] / 2)))


def wrist_hub():
    z0, z1 = Z_WR
    shaft = cyl(10.0, z0 - 81.5, 0, 0, 81.5)
    flange = ext(wrist_flange_face(), z0, z1 - z0)
    body = fuse([shaft, flange])
    tools = []
    for (x, y) in WR_SCREWS:
        tools.append(cyl(TAP[3] / 2, z1 - z0 + 0.2, x, y, z0 - 0.1))
        feat("wrist", "tapped", x, y, z1, 3, z1 - z0, "M3-6H through")
    for (x, y) in WR_DOWELS:
        tools.append(cyl(1.5, z1 - z0 - 0.4 + 0.1, x, y, z0 + 0.4))
        feat("wrist", "dowel", x, y, z1, 3.0, z1 - z0 - 0.4, "3 H7 for ISO 8734 dowel")
    return cut(body, tools)


def blade_face():
    dw = D["d_w"]
    x0, x1, xt = D["bl_x0"] + dw, D["bl_x1"] + dw, D["bl_xt"] + dw
    yo, yi = D["bl_w"] / 2, D["bl_gap"] / 2
    f = pface([(x0, -yo), (xt, -yo), (xt, -yi), (x1, -yi), (x1, yi), (xt, yi), (xt, yo), (x0, yo)])
    f = round_concave(f, D["bl_r_in"])
    return round_convex(f, D["bl_r_out"])


def blade(chamfer=True, pockets=True):
    t = D["bl_t"]
    plate = ext(blade_face(), Z_BL, t)
    if chamfer:
        try:
            es = [e for e in plate.Edges if e.BoundBox.ZLength < 1e-6]
            plate = plate.makeChamfer(D["bl_chamfer"], es)
        except Exception as exc:  # noqa: BLE001
            print("blade chamfer skipped:", exc)
    tools = []
    for (x, y) in WR_SCREWS:
        tools.append(cyl(CLR[3] / 2, t + 0.2, x, y, Z_BL - 0.1))
        feat("blade", "clear", x, y, Z_BL + t, CLR[3], t, "3.4 through (M3)")
    for (x, y) in WR_DOWELS:
        tools.append(cyl(1.5, t + 0.2, x, y, Z_BL - 0.1))
        feat("blade", "dowel", x, y, Z_BL + t, 3.0, t, "3 H7 through")
    if pockets:
        for (x, y) in pad_xy():
            tools.append(cyl(D["pad_d"] / 2, 0.6, x, y, Z_BL + t - 0.5))
            feat("blade", "pocket", x, y, Z_BL + t, D["pad_d"], 0.5, "pad pocket 8 H8 x 0.5")
    return cut(plate, tools)


def pads():
    out = []
    for (x, y) in pad_xy():
        p = cyl(D["pad_d"] / 2, D["pad_h"] + 0.5, x, y, Z_BL + D["bl_t"] - 0.5)
        try:
            p = p.makeFillet(0.3, [e for e in p.Edges if e.BoundBox.ZMin > Z_BL + D["bl_t"] + D["pad_h"] - 0.6])
        except Exception:  # noqa: BLE001
            pass
        out.append(p)
    return out


def clamp_bar():
    z0 = Z_BL + D["bl_t"]
    body = ext(rrect(0.0, 0.0, 48.0, 56.0, 3.0), z0, 3.0)
    tools = [cyl(CLR[3] / 2, 3.2, x, y, z0 - 0.1) for (x, y) in WR_SCREWS]
    tools += [cyl(1.75, 3.2, x, y, z0 - 0.1) for (x, y) in WR_DOWELS]
    for (x, y) in WR_SCREWS:
        feat("clamp", "clear", x, y, z0 + 3.0, CLR[3], 3.0, "3.4 through")
    for (x, y) in WR_DOWELS:
        feat("clamp", "clear", x, y, z0 + 3.0, 3.5, 3.0, "3.5 dowel relief")
    return cut(body, tools)


def wafer():
    R = D["wafer_d"] / 2
    w = cyl(R, D["wafer_t"], 0, 0, 0)
    dn = D["notch_depth"]
    half = math.radians(D["notch_angle"] / 2)
    ya = -(R - dn)                              # notch apex on -y
    ext_r = 3.0
    pts = [(0.0, ya), (ext_r * math.tan(half) + dn * math.tan(half), ya - dn - ext_r), (-(ext_r + dn) * math.tan(half), ya - dn - ext_r)]
    notch = ext(pface(pts), -0.1, D["wafer_t"] + 0.2)
    return w.cut(notch)


# ------------------------------------------------------------------------------------------------ robot: drive and hub
HUB_PCD, HUB_N = 160.0, 6
DRV_PCD, DRV_N = 236.0, 8


def hub_part():
    h = D["hub_h"]
    body = ann(D["hub_d"] / 2, 32.0, h)
    try:
        body = body.makeChamfer(1.5, [e for e in body.Edges if abs(e.BoundBox.ZMin - h) < 1e-6 and abs(e.Curve.Radius - D["hub_d"] / 2) < 1e-6])
    except Exception:  # noqa: BLE001
        pass
    tools = [ann(76.2, 69.0, ORING_D + 0.1, z=-0.1)]
    cb_d, cb_h = cbore(6)
    for i in range(HUB_N):
        a = math.radians(60 * i)
        x, y = HUB_PCD / 2 * math.cos(a), HUB_PCD / 2 * math.sin(a)
        tools += [cyl(CLR[6] / 2, h + 0.2, x, y, -0.1), cyl(cb_d / 2, cb_h + 0.1, x, y, h - cb_h)]
        feat("hub", "cbore", x, y, h, CLR[6], h, "6.6 thru, cbore 11 x 6.4 (ISO 4762 M6)")
    feat("hub", "groove", 0, 0, 0, 152.4, ORING_D, "O-ring groove 138 / 152.4 x 4")
    return cut(body, tools)


# ------------------------------------------------------------------------------------------------ robot assembly lists
def robot_records():
    """Robot parts in local frames (see module docstring)."""
    L1, L2 = D["L1"], D["L2"]
    R = []
    import drive                                        # drive internals: housing, Z carriage, seals, motors, encoders
    R += drive.records()
    R.append(Rec("hub", "Drive cap", "hub", "Al6061-T6", hub_part()))
    cb_h = cbore(6)[1]
    for i in range(HUB_N):
        a = math.radians(60 * i)
        R.append(Rec(f"hub_screw{i + 1}", "Socket head cap screw M6 x 45", "hub", "SS304",
                     place(shcs(6, 45), HUB_PCD / 2 * math.cos(a), HUB_PCD / 2 * math.sin(a), D["hub_h"] - cb_h), std="ISO 4762 - M6 x 45 - A2-70"))
    # upper arm (link 1)
    z0 = UA["z0"]
    R += [Rec("ua_housing", "Upper arm housing", "upper_arm", "Al6061-T6", upper_arm_housing()),
          Rec("ua_cover", "Upper arm cover", "upper_arm", "Al6061-T6", upper_arm_cover())]
    for i, (x, y) in enumerate(ua_cover_screws()):
        R.append(Rec(f"ua_csk{i + 1}", "Countersunk screw M4 x 10", "upper_arm", "SS304", place(csk4(10), x, y, z0 + UA["h"]), std="ISO 10642 - M4 x 10 - A2-70"))
    for i in range(SH_N):
        a = math.radians(30 + 60 * i)
        R.append(Rec(f"ua_shcs{i + 1}", "Socket head cap screw M4 x 10", "upper_arm", "SS304",
                     place(shcs(4, 10), SH_PCD / 2 * math.cos(a), SH_PCD / 2 * math.sin(a), z0 + UA["t"]), std="ISO 4762 - M4 x 10 - A2-70"))
    for tag, x, zb in (("B1", 0.0, z0 + UA["t"]), ("B2a", L1, z0 + UA["t"]), ("B2b", L1, z0 + UA["h"] - UA["tc"] - 5.0)):
        o, i_ = bearing("61806", zb, x)
        R.append(Rec(f"brg_{tag}", f"Bearing 61806 ({tag})", "upper_arm", "Steel-52100", fuse([o, i_]) if False else Part.makeCompound([o, i_]), std="ISO 15 - 61806"))
    R.append(Rec("P1", "Pulley P1 (theta-2 shaft)", "upper_arm", "Al6061-T6", pulley(D["pulley_p1"], Z_BELT1[1] - Z_BELT1[0], 30.0, Z_BELT1[0])))
    R.append(Rec("P2", "Pulley P2 (forearm spigot)", "upper_arm", "Al6061-T6", pulley(D["pulley_p1"], Z_BELT1[1] - Z_BELT1[0], 30.0, Z_BELT1[0], x=L1)))
    R.append(Rec("band1", "Steel band 6 x 0.2, P1-P2", "upper_arm", "SS304",
                 band(L1, D["pulley_p1"] / 2, D["pulley_p1"] / 2, D["band_t"], Z_BELT1[0] + 1.0, Z_BELT1[1] - Z_BELT1[0] - 2.0)))
    post = fuse([cyl(28.0, 3.0, L1, 0, z0 - 3.0), cyl(8.0, Z_BELT2[1] - z0, L1, 0, z0)])
    post = cut(post, [cyl(CLR[3] / 2, 3.2, L1 + POST_PCD / 2 * math.cos(math.radians(90 + 120 * i)), POST_PCD / 2 * math.sin(math.radians(90 + 120 * i)), z0 - 3.1) for i in range(POST_N)])
    R.append(Rec("post", "Elbow post (fixed to the upper arm)", "upper_arm", "SS304", post))
    for i in range(POST_N):
        a = math.radians(90 + 120 * i)
        R.append(Rec(f"post_shcs{i + 1}", "Socket head cap screw M3 x 10", "upper_arm", "SS304",
                     place(shcs(3, 10), L1 + POST_PCD / 2 * math.cos(a), POST_PCD / 2 * math.sin(a), z0 - 3.0, flip=True), std="ISO 4762 - M3 x 10 - A2-70"))
    R.append(Rec("P3", "Pulley P3 (on the post)", "upper_arm", "Al6061-T6", pulley(D["pulley_p3"], Z_BELT2[1] - Z_BELT2[0], 16.0, Z_BELT2[0], x=L1)))
    # forearm (link 2), frame at the elbow
    R += [Rec("fa_housing", "Forearm housing", "forearm", "Al6061-T6", forearm_housing()),
          Rec("fa_cover", "Forearm cover", "forearm", "Al6061-T6", forearm_cover())]
    zf = FA["z0"] + FA["h"]
    for i, (x, y) in enumerate(fa_cover_screws()):
        R.append(Rec(f"fa_csk{i + 1}", "Countersunk screw M4 x 8", "forearm", "SS304", place(csk4(8), x, y, zf), std="ISO 10642 - M4 x 8 - A2-70"))
    for tag, zb in (("B3a", FA["z0"] + 1.0), ("B3b", zf - 7.0)):
        o, i_ = bearing("61804", zb, L2)
        R.append(Rec(f"brg_{tag}", f"Bearing 61804 ({tag})", "forearm", "Steel-52100", Part.makeCompound([o, i_]), std="ISO 15 - 61804"))
    R.append(Rec("band2", "Steel band 3 x 0.2, P3-P4", "forearm", "SS304",
                 band(L2, D["pulley_p3"] / 2, D["pulley_p4"] / 2, D["band_t"], Z_BELT2[0] + 0.5, Z_BELT2[1] - Z_BELT2[0] - 1.0)))
    # wrist group, frame at the wrist
    R.append(Rec("wrist_hub", "Wrist shaft with blade flange", "wrist", "Al6061-T6", wrist_hub()))
    R.append(Rec("P4", "Pulley P4 (wrist shaft)", "wrist", "Al6061-T6", pulley(D["pulley_p4"], Z_BELT2[1] - Z_BELT2[0], 20.0, Z_BELT2[0], lip=0.0, lip_h=0.5)))
    R.append(Rec("clamp", "Blade clamp bar", "wrist", "SS304", clamp_bar()))
    for i, (x, y) in enumerate(WR_SCREWS):
        R.append(Rec(f"clamp_shcs{i + 1}", "Socket head cap screw M3 x 10", "wrist", "SS304", place(shcs(3, 10), x, y, Z_BL + D["bl_t"] + 3.0), std="ISO 4762 - M3 x 10 - A2-70"))
    for i, (x, y) in enumerate(WR_DOWELS):
        R.append(Rec(f"dowel{i + 1}", "Dowel pin 3 x 8", "wrist", "SS304", cyl(1.5, 8.0, x, y, Z_WR[0] + 0.5), std="ISO 8734 - 3 x 8 - A - St"))
    R.append(Rec("blade", "End effector blade", "blade", "Alumina-99.5", blade()))
    for i, p in enumerate(pads()):
        R.append(Rec(f"pad{i + 1}", "Contact pad 8 x 1.5", "pads", "Alumina-99.5", p))
    R.append(Rec("wafer", "Wafer 300 mm (SEMI M1)", "wafer", "Silicon", mv(wafer(), 0, 0, D["z_tp"])))
    return R


# ------------------------------------------------------------------------------------------------ cell
ST = design.stations()
ANG = [s["angle_deg"] for s in ST]
AP_IN, AP_OUT = D["tc_apothem"], D["tc_apothem"] + D["tc_wall"]
ZC = D["slit_z0"] + D["slit_h"] / 2            # slit centre height 103
VALVE_THRU = [(105.0, 45.0), (-105.0, 45.0), (105.0, -45.0), (-105.0, -45.0), (210.0, 35.0), (-210.0, 35.0), (210.0, -35.0), (-210.0, -35.0)]
VALVE_TAP = [(150.0, 45.0), (-150.0, 45.0), (150.0, -45.0), (-150.0, -45.0)]


def pent(apothem, z=0.0):
    n = len(ANG)
    Rv = apothem / math.cos(math.pi / n)
    pts = [(Rv * math.cos(math.radians(t + 180 / n)), Rv * math.sin(math.radians(t + 180 / n))) for t in sorted(ANG)]
    return pface(pts, z)


def tc_parts():
    out_f = round_convex(pent(AP_OUT), D["tc_r_out"])
    in_f = round_convex(pent(AP_IN), D["tc_r_in"])
    h, fl = D["tc_h"], D["tc_floor"]
    body = ext(out_f, -fl, h + fl).cut(ext(in_f, 0.0, h + 1.0))
    tools = [ext(ring_face(in_f, 15.0 - ORING_W / 2, 15.0 + ORING_W / 2), h - ORING_D, ORING_D + 0.1)]
    for a in ANG:                                                         # ports and valve interfaces
        port = [slot_x(AP_IN - 5, AP_OUT + 5, D["slit_w"], D["slit_h"], 6.0, ZC)]
        g_out = rrect(0, 0, 2 * (37 + ORING_W / 2), 2 * (180 + ORING_W / 2), 15 + ORING_W / 2)    # x stands for z
        g_in = rrect(0, 0, 2 * (37 - ORING_W / 2), 2 * (180 - ORING_W / 2), 15 - ORING_W / 2)
        g = g_out.cut(g_in).extrude(V(0, 0, ORING_D + 0.1))
        g.rotate(O, V(0, 1, 0), 90)
        g.translate(V(AP_OUT - ORING_D, 0, ZC))
        port.append(g)
        for (y, dz) in VALVE_THRU:
            port.append(cyl(TAP[6] / 2, 19.0, AP_OUT - 18.0, y, ZC + dz, V(1, 0, 0)))
        tools += [rotz(p, a) for p in port]
    feat("tc", "tapped", AP_OUT, 0, ZC, 6, 18.0, "8 x M6-6H, thread depth 15 per port", axis=(-1, 0, 0))
    tools.append(cyl(65.0, fl + 0.2, z=-fl - 0.1))                    # drive bore 130
    for i in range(HUB_N):
        a = math.radians(60 * i)
        tools.append(cyl(TAP[6] / 2, 15.0, HUB_PCD / 2 * math.cos(a), HUB_PCD / 2 * math.sin(a), -15.0))
    for i in range(DRV_N):
        a = math.radians(22.5 + 45 * i)
        tools.append(cyl(TAP[8] / 2, 22.0, DRV_PCD / 2 * math.cos(a), DRV_PCD / 2 * math.sin(a), -fl - 0.1))
    px, py = 250.0 * math.cos(math.radians(270)), 250.0 * math.sin(math.radians(270))
    tools.append(cyl(51.0, fl + 0.2, px, py, -fl - 0.1))
    body = cut(body, tools)
    weld = fuse([ann(57.0, 51.0, 80.0, px, py, -fl - 80.0), ann(65.0, 51.0, 12.0, px, py, -fl - 92.0)])
    body = fuse([body, weld])
    # lid with viewport and KF ports
    lid_t = D["tc_lid"]
    lid = ext(out_f, h, lid_t)
    va = math.radians(54.0)
    vx, vy = 230.0 * math.cos(va), 230.0 * math.sin(va)
    kf = [(250.0, 198.0, 26.0, 22.0, 40.0, 50.0), (250.0, 270.0, 18.0, 14.0, 30.0, 40.0)]     # r, ang, tube OD/ID, collar OD, height
    ltools = [cyl(45.0, lid_t + 0.2, vx, vy, h - 0.1), cyl(61.0, 10.1, vx, vy, h + lid_t - 10.0)]
    for i in range(6):
        a = math.radians(30 + 60 * i)
        ltools.append(cyl(TAP[5] / 2, 12.0, vx + 73.0 * math.cos(a), vy + 73.0 * math.sin(a), h + lid_t - 12.0))
    stubs = []
    for (r, ang, od, idd, cod, ht) in kf:
        x, y = r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang))
        ltools.append(cyl(idd / 2, lid_t + 0.2, x, y, h - 0.1))
        stubs.append(fuse([ann(od / 2, idd / 2, ht, x, y, h + lid_t), ann(cod / 2, idd / 2, 6.0, x, y, h + lid_t + ht)]))
    eyes = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), a) for r, a in TC_EYE]     # hoist points (tc_eye)
    ltools += [eye_tap(x, y, h + lid_t) for x, y, _ in eyes]
    lid = cut(lid, ltools)
    lid = fuse([lid] + stubs)
    glass = cyl(60.0, 10.0, vx, vy, h + lid_t - 10.0)
    ring = cut(ann(85.0, 45.0, 8.0, vx, vy, h + lid_t), [cyl(CLR[5] / 2, 8.2, vx + 73.0 * math.cos(math.radians(30 + 60 * i)), vy + 73.0 * math.sin(math.radians(30 + 60 * i)), h + lid_t - 0.1) for i in range(6)])
    screws = [place(shcs(5, 16), vx + 73.0 * math.cos(math.radians(30 + 60 * i)), vy + 73.0 * math.sin(math.radians(30 + 60 * i)), h + lid_t + 8.0) for i in range(6)]
    R = [Rec("tc_body", "Transfer chamber body", "transfer_chamber", "Al6061-T6", body),
         Rec("tc_lid", "Transfer chamber lid", "transfer_chamber", "Al6061-T6", lid),
         Rec("tc_glass", "Sight glass 120 x 10", "transfer_chamber", "Glass-BF33", glass),
         Rec("tc_ring", "Viewport clamp ring", "transfer_chamber", "Al6061-T6", ring)]
    R += [Rec(f"tc_vscrew{i + 1}", "Socket head cap screw M5 x 16", "transfer_chamber", "SS304", s, std="ISO 4762 - M5 x 16 - A2-70") for i, s in enumerate(screws)]
    R += [Rec(f"tc_eye{i + 1}", "Lifting eye bolt M8", "transfer_chamber", "SS316", eye_at(x, y, h + lid_t, a), std="DIN 580 - M8 - A4")
          for i, (x, y, a) in enumerate(eyes)]
    return R


def slit_valve_parts():
    """Slit valve in the station frame (x radial): body, gate (open), bonnet, actuator, screws."""
    r0, r1 = AP_OUT, AP_OUT + D["valve_t"]
    w, hh = D["valve_w"], D["valve_h"]
    body = slot_x(r0, r1, w, hh, 10.0, ZC)
    tools = [slot_x(r0 - 1, r1 + 1, D["slit_w"], D["slit_h"], 6.0, ZC),
             box(r0 + 18, r0 + 32, -195, 195, ZC - hh / 2 - 0.1, ZC + 37)]
    cb_d, cb_h = cbore(6)
    for (y, dz) in VALVE_THRU:
        tools += [cyl(CLR[6] / 2, r1 - r0 + 0.2, r0 - 0.1, y, ZC + dz, V(1, 0, 0)), cyl(cb_d / 2, cb_h + 0.1, r1 - cb_h, y, ZC + dz, V(1, 0, 0))]
    for (y, dz) in VALVE_TAP:
        tools.append(cyl(TAP[6] / 2, 12.1, r1 - 12.0, y, ZC + dz, V(1, 0, 0)))
    body = cut(body, tools)
    zb = ZC - hh / 2
    bonnet = cut(box(r0 + 10, r0 + 40, -210, 210, zb - 50.0, zb), [box(r0 + 18, r0 + 32, -195, 195, zb - 48.0, zb + 0.1)])
    gate = box(r0 + 19, r0 + 31, -190, 190, zb - 46.0, D["slit_z0"] - 2.0)
    act = ext(rrect((r0 + 10 + r0 + 40) / 2, 0, 30.0, 160.0, 4.0), zb - 150.0, 100.0)
    rod = cyl(6.0, 4.0, (r0 + 10 + r0 + 40) / 2, 0, zb - 50.0)
    bonnet = cut(bonnet, [cyl(6.5, 2.2, (r0 + 10 + r0 + 40) / 2, 0, zb - 50.1)])
    act = fuse([act, rod])
    screws = []
    for (y, dz) in VALVE_THRU:
        s = shcs(6, 60)
        s.rotate(O, V(0, 1, 0), 90)            # axis +z -> +x (head toward +x)
        s.translate(V(r1 - cb_h, y, ZC + dz))
        screws.append(s)
    return [("valve_body", "Slit valve body (SMC XGTP class)", "Al6061-T6", body, ""),
            ("valve_gate", "Slit valve gate (open)", "Al6061-T6", gate, ""),
            ("valve_bonnet", "Slit valve bonnet", "Al6061-T6", bonnet, ""),
            ("valve_actuator", "Slit valve actuator", "Al6061-T6", act, "")] + \
           [(f"valve_screw{i + 1}", "Socket head cap screw M6 x 60", "SS304", s, "ISO 4762 - M6 x 60 - A2-70") for i, s in enumerate(screws)]


def pm_parts():
    """Process module in the station frame (x radial, chamber axis at x = r_st)."""
    rc, Ri, Ro = D["r_st"], D["pm_d"] / 2, D["pm_w"] / 2
    z0, z1 = D["pm_z0"], D["pm_z1"]
    r0 = AP_OUT + D["valve_t"]
    shell = cyl(Ro, z1 - z0, rc, 0, z0).cut(box(rc - Ro - 1, r0, -Ro - 1, Ro + 1, z0 - 1, z1 + 1))
    block = box(r0, r0 + 80.0, -D["valve_w"] / 2, D["valve_w"] / 2, 30.0, 176.0)
    body = fuse([shell, block])
    pump_xy = (rc, -125.0)
    rod_xy = (rc + 80.0 * math.cos(math.radians(60)), 80.0 * math.sin(math.radians(60)))
    tools = [cyl(Ri, z1 - z0 - 40.0 + 0.1, rc, 0, z0 + 40.0),
             slot_x(r0 - 1, rc, D["slit_w"], D["slit_h"], 6.0, ZC),
             ann(Ri + 26.4 + ORING_W, Ri + 26.4, ORING_D + 0.1, rc, 0, z1 - ORING_D),
             cyl(55.0, 40.2, rc, 0, z0 - 0.1), cyl(51.0, 40.2, pump_xy[0], pump_xy[1], z0 - 0.1),
             cyl(7.0, 40.2, rod_xy[0], rod_xy[1], z0 - 0.1),
             cyl(20.0, 90.0, rc, Ri - 10.0, 150.0, V(0, 1, 0))]
    for (y, dz) in VALVE_TAP:
        tools.append(cyl(CLR[6] / 2, 80.2, r0 - 0.1, y, ZC + dz, V(1, 0, 0)))
    flat = box(rc - Ro - 20.0, r0, -Ro - 20.0, Ro + 20.0, z0 - 1.0, z1 + 1.0)            # the TC side stays flat for the valve
    bands = [cut(ann(Ro + 12.0, Ro - 1.0, 25.0, rc, 0, z1 - 25.0), [flat]), cut(ann(Ro + 8.0, Ro - 1.0, 20.0, rc, 0, z0), [flat])]
    xv, zv = rc + Ro + 15.0, 190.0                                                       # viewport face and centre
    boss = box(rc + Ro - 25.0, xv, -95.0, 95.0, zv - 95.0, zv + 95.0)
    v_tools, v_glass, v_ring, v_screws = viewport_local(xv - (rc + Ri - 10.0))
    body = fuse([body, boss] + bands)
    body = cut(body, tools + [to_x(t, xv, 0, zv) for t in v_tools])
    neck = D["pm_neck"]
    z_fl = z0 - neck - 12.0                                                              # ISO-K flange face (collar 130 x 12)
    weld = fuse([ann(57.0, 51.0, neck, pump_xy[0], pump_xy[1], z0 - neck), ann(65.0, 51.0, 12.0, pump_xy[0], pump_xy[1], z_fl),
                 ann(24.0, 20.0, 50.0, rc, Ro - 5.0, 150.0, V(0, 1, 0)), ann(27.5, 20.0, 8.0, rc, Ro + 45.0, 150.0, V(0, 1, 0))])
    body = fuse([body, weld])
    valve = pendulum_valve(pump_xy[0], pump_xy[1], z_fl)
    pump = turbo(pump_xy[0], pump_xy[1], z_fl - D["pv_ftf"], (0.0, -1.0))
    zo = z_fl - D["pv_ftf"] - 12.0 - D["turbo_h"] + 30.0                                 # turbopump outlet axis
    branch = tube_net([([(rc, pump_xy[1] - TURBO_OUT_R, zo), (rc, FV_TEE_Y, zo), (rc, FV_TEE_Y, Z_FV + FV_STUB)], 16, "f", "f")])
    reducer = mv(axis_to_y(reducer_kf40_kf16()), rc, Ro + 53.0, 150.0)                    # on the KF40 side port face (design table: g_pm)
    gauge = mv(axis_to_y(gauge_cdg()), rc, Ro + 93.0, 150.0)
    st_frame, st_feet = stand((rc - 150.0, rc + 150.0), (-60.0, 150.0), z0)                # design table: stand_pm
    eyes = [(rc + r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), a) for r, a in PM_EYE]   # hoist points (pm_eye)
    lid = fuse([cut(cyl(Ro + 20.0, 30.0, rc, 0, z1), [cyl(7.0, 30.2, rc, 0, z1 - 0.1)] + [eye_tap(x, y, z1 + 30.0) for x, y, _ in eyes]),
                ann(9.0, 7.0, 40.0, rc, 0, z1 + 30.0), ann(15.0, 7.0, 6.0, rc, 0, z1 + 70.0)])
    holes = []
    for i in range(-3, 4):
        for j in range(-3, 4):
            x, y = 40.0 * (i + 0.5 * (j % 2)), 40.0 * 0.866 * j
            if math.hypot(x, y) < 160.0:
                holes.append(cyl(1.5, 10.2, rc + x, y, z1 - 20.1))
    shower = fuse([cut(cyl(180.0, 10.0, rc, 0, z1 - 20.0), holes), ann(185.0, 175.0, 10.0, rc, 0, z1 - 10.0)])
    pin_holes = [cyl(3.0, 60.0, rc + D["pin_r"] * math.cos(math.radians(a)), D["pin_r"] * math.sin(math.radians(a)), 15.0) for a in (0, 120, 240)]
    base = cut(fuse([cyl(150.0, 40.0, rc, 0, 20.0), ann(172.0, 149.0, 8.0, rc, 0, 44.0), ann(50.0, 40.0, 180.0, rc, 0, -160.0)]), pin_holes)
    puck = cut(cyl(D["chuck_d"] / 2, 10.0, rc, 0, D["chuck_z1"] - 10.0), pin_holes)
    ring = ann(170.0, 151.0, 16.0, rc, 0, 52.0)
    pins = []
    for a in (0, 120, 240):
        x, y = rc + D["pin_r"] * math.cos(math.radians(a)), D["pin_r"] * math.sin(math.radians(a))
        pins.append(fuse([cyl(D["pin_d"] / 2, D["pin_z1"] - 2.0 + 5.0, x, y, -5.0), Part.makeSphere(D["pin_d"] / 2, V(x, y, D["pin_z1"] - D["pin_d"] / 2))]))
    hoop = ann(88.0, 72.0, 10.0, rc, 0, -15.0)
    rod = cyl(6.0, 145.0, rod_xy[0], rod_xy[1], -160.0)
    lift = fuse([hoop, rod] + pins)
    return [("pm_chamber", "Process chamber body", "pm_body", "Al6061-T6", body),
            ("pm_lid", "Process chamber lid with gas inlet", "pm_body", "Al6061-T6", lid),
            ("pm_shower", "Showerhead", "pm_body", "Al6061-T6", shower),
            ("pm_base", "Chuck base and stem", "pm_chuck", "Al6061-T6", base),
            ("pm_puck", "Electrostatic chuck puck 298", "pm_chuck", "Alumina-99.5", puck),
            ("pm_ring", "Edge ring 302 / 340", "pm_chuck", "Alumina-99.5", ring),
            ("pm_lift", "Lift pins (3) with hoop and rod", "pm_pins", "SS304", lift),
            ("pm_glass", "Sight glass 120 x 10", "pm_body", "Glass-BF33", to_x(v_glass, xv, 0, zv)),
            ("pm_vring", "Viewport clamp ring", "pm_body", "Al6061-T6", to_x(v_ring, xv, 0, zv)),
            ("pm_valve", "Pendulum control valve DN100 ISO-F, VAT series 653 (envelope)", "pumps", "Al6061-T6", valve),
            ("turbo", "Turbopump DN100 ISO-K, 250-300 l/s class (envelope)", "pumps", "Al6061-T6", pump),
            ("fv_branch", "Fore-vacuum branch DN16, turbopump outlet to header", "pumps", "SS304", branch),
            ("pm_reducer", "Conical reducer DN 40 / DN 16 ISO-KF", "pumps", "SS304", reducer),
            ("pm_gauge", "Capacitance gauge INFICON CDG045D, DN 16 ISO-KF (envelope)", "pumps", "SS304", gauge),
            ("pm_gas_adpt", "Gas inlet adaptor DN 16 ISO-KF / 1/4 in VCR, INFICON 211-362 (envelope)", "gas", "SS304", mv(gas_adaptor(), rc, 0, z1 + 76.0)),
            ("sig_jb", "Junction box 120 x 60 x 160 (envelope, estimate)", "sig_cables", "Al6061-T6", junction_box(PM_JB, [(PM_JB_XY, "top"), (PM_JB_XY, "bottom")])),
            ("sig_gauge", "Gauge cable LAPP UNITRONIC LiYCY 8 x 0.25, CDG045D to junction box", "sig_cables", "Cable-LiYCY", sig_cable(PM_SIG["gauge"])),
            ("sig_valve", "Valve cable LAPP UNITRONIC LiYCY 8 x 0.25, pendulum valve to junction box", "sig_cables", "Cable-LiYCY", sig_cable(PM_SIG["valve"])),
            ("stand", "Process module stand, welded SHS 80 x 80 x 4", "support", "Steel-S235", st_frame)] + \
           [(f"vscrew{i + 1}", "Socket head cap screw M5 x 16", "pm_body", "SS304", to_x(sc, xv, 0, zv), "ISO 4762 - M5 x 16 - A2-70") for i, sc in enumerate(v_screws)] +            [(f"pm_eye{i + 1}", "Lifting eye bolt M8", "pm_body", "SS316", eye_at(x, y, z1 + 30.0, a), "DIN 580 - M8 - A4") for i, (x, y, a) in enumerate(eyes)] + \
           [(f"foot{i + 1}", "Levelling foot M16, pad 60", "support", "SS304", f) for i, f in enumerate(st_feet)]


def ll_parts():
    rc = D["r_st"]
    r0, r1 = AP_OUT + D["valve_t"], AP_OUT + D["valve_t"] + D["ll_depth"]
    w, zb_, zt = D["ll_w"], D["ll_z0"], D["ll_z1"]
    lid_t = 30.0
    outer = ext(rrect((r0 + r1) / 2, 0, r1 - r0, w, 15.0), zb_, zt - lid_t - zb_)
    cav_f = rrect((r0 + 20 + r1 - 30) / 2, 0, r1 - r0 - 50, w - 60, 20.0)
    body = outer.cut(ext(cav_f, zb_ + 30, zt - lid_t - zb_))
    tools = [slot_x(r0 - 1, r0 + 21, D["slit_w"], D["slit_h"], 6.0, ZC),
             ext(ring_face(cav_f, 12.5 - ORING_W / 2, 12.5 + ORING_W / 2), zt - lid_t - ORING_D, ORING_D + 0.1),
             slot_x(r1 - 31, r1 + 1, 380.0, 360.0, 10.0, 120.0),
             cyl(22.0, 30.2, rc, 0, zb_ - 0.1), cyl(20.0, 30.2, X_LLR, LL_PORT_Y, zb_ - 0.1),
             cyl(7.0, 30.2, LL_GAUGE[0], w / 2 - 30.1, LL_GAUGE[1], V(0, 1, 0))]                  # KF16 gauge port bore
    for (y, dz) in VALVE_TAP:
        tools.append(cyl(CLR[6] / 2, 20.2, r0 - 0.1, y, ZC + dz, V(1, 0, 0)))
    body = cut(body, tools)
    body = fuse([body, ann(24.0, 20.0, 60.0, X_LLR, LL_PORT_Y, zb_ - 60.0), ann(27.5, 20.0, 8.0, X_LLR, LL_PORT_Y, zb_ - 68.0),
                 ann(9.0, 7.0, 40.0, LL_GAUGE[0], w / 2, LL_GAUGE[1], V(0, 1, 0)), ann(15.0, 7.0, 6.0, LL_GAUGE[0], w / 2 + 40.0, LL_GAUGE[1], V(0, 1, 0))])
    gauge = mv(axis_to_y(gauge_loadlock()), LL_GAUGE[0], w / 2 + 46.0, LL_GAUGE[1])       # design table: ll_gauge_port, g_ll
    rvalve = mv(rotz(angle_valve_kf40(), -90.0), X_LLR, LL_PORT_Y, zb_ - 68.0)            # side port toward -y
    lid = ext(rrect((r0 + r1) / 2, 0, r1 - r0, w, 15.0), zt - lid_t, lid_t)
    v_tools, v_glass, v_ring, v_screws = viewport_local(lid_t)
    lid = cut(lid, [mv(t, rc, 0, zt) for t in v_tools])
    st_frame, st_feet = stand((r0 + 60.0, r1 - 30.0), (-180.0, 180.0), zb_)
    door, door_act = door_gate(), door_actuator()
    jb = junction_box(LL_JB, [(LL_JB_XY, "top"), (LL_JB_XY, "bottom")])
    elev = fuse([box(rc - 125, rc + 125, -160, 160, -33.0, -23.0), cyl(20.0, 267.0, rc, 0, -300.0),
                 ann(60.0, 22.0, 140.0, rc, 0, zb_ - 140.0), box(rc - 50, rc + 50, -50, 50, zb_ - 340.0, zb_ - 140.0)])
    # cassette, slot 13 (k = 12) at the transfer plane
    R, n, p = D["wafer_d"] / 2, int(D["n_slots"]), D["slot_pitch"]
    zb = D["z_tp"] + D["ll_handoff"] - 12 * p - 6       # slot 13 (k = 12) at the handoff height
    hgt = n * p + 12
    parts = []
    for s in (-1, 1):
        parts.append(box(rc - 120, rc + 120, *sorted((s * 158.0, s * 170.0)), zb, zb + hgt))
        for k in range(n):
            zt_k = zb + 6 + k * p
            parts.append(box(rc - 100, rc + 100, *sorted((s * 144.0, s * 158.0)), zt_k - 2.0, zt_k))
        parts.append(box(rc + 141, rc + 151, *sorted((s * 54.0, s * 66.0)), zb, zb + hgt))
    parts.append(cut(box(rc - 120, rc + 152, -170, 170, zb - 10, zb), [ext(rrect(rc, 0, 160.0, 200.0, 20.0), zb - 10.1, 10.2)]))
    parts.append(cut(box(rc - 120, rc + 152, -170, 170, zb + hgt, zb + hgt + 10), [ext(rrect(rc, 0, 160.0, 200.0, 20.0), zb + hgt - 0.1, 10.2)]))
    parts.append(fuse([box(rc - 100, rc + 100, -10, 10, zb + hgt + 30, zb + hgt + 40), box(rc - 100, rc - 85, -10, 10, zb + hgt + 10, zb + hgt + 30),
                       box(rc + 85, rc + 100, -10, 10, zb + hgt + 10, zb + hgt + 30)]))
    cassette = fuse(parts)
    wafers = [mv(wafer(), rc, 0, zb + 6 + k * p) for k in range(n)]
    return [("ll_chamber", "Load lock body", "ll_body", "Al6061-T6", body),
            ("ll_lid", "Load lock lid", "ll_body", "Al6061-T6", lid),
            ("ll_door", "Powered door gate 440 x 420 x 20 with actuator lug, L-motion (closed)", "efem", "Al6061-T6", door),
            ("ll_door_act", "Door actuator, guided pneumatic cylinder with retract slide (envelope, estimate)", "efem", "Al6061-T6", door_act),
            ("sig_jb", "Junction box 120 x 60 x 160 (envelope, estimate)", "sig_cables", "Al6061-T6", jb),
            ("sig_gauge", "Gauge cable LAPP UNITRONIC LiYCY 8 x 0.25, 901P to junction box", "sig_cables", "Cable-LiYCY", sig_cable(LL_SIG["gauge"])),
            ("sig_valve", "Valve cable LAPP UNITRONIC LiYCY 8 x 0.25, angle valve to junction box", "sig_cables", "Cable-LiYCY", sig_cable(LL_SIG["valve"])),
            ("ll_elevator", "Cassette elevator (platform, shaft, bellows housing, actuator)", "ll_body", "SS304", elev),
            ("ll_cassette", "Wafer cassette 25 slots, 10 mm pitch", "ll_cassette", "Al6061-T6", cassette),
            ("ll_glass", "Sight glass 120 x 10", "ll_body", "Glass-BF33", mv(v_glass, rc, 0, zt)),
            ("ll_vring", "Viewport clamp ring", "ll_body", "Al6061-T6", mv(v_ring, rc, 0, zt)),
            ("ll_rvalve", "Angle valve DN40 ISO-KF, pneumatic, Pfeiffer ESV type (envelope)", "pumps", "SS304", rvalve),
            ("ll_gauge", "Load-lock gauge MKS 901P, NW16 KF (envelope)", "pumps", "SS304", gauge),
            ("stand", "Load lock stand, welded SHS 80 x 80 x 4", "support", "Steel-S235", st_frame)] + \
           [(f"vscrew{i + 1}", "Socket head cap screw M5 x 16", "ll_body", "SS304", mv(sc, rc, 0, zt), "ISO 4762 - M5 x 16 - A2-70") for i, sc in enumerate(v_screws)] + \
           [(f"foot{i + 1}", "Levelling foot M16, pad 60", "support", "SS304", f) for i, f in enumerate(st_feet)], wafers


# ------------------------------------------------------------------------------------------------ powered load-lock door (design table: door_*)
DOOR_X = D["efem_port_r"]                    # seal face of the door insert, station x


def door_gate(dx=0.0, dz=0.0, lug=True):
    """Gate 440 x 420 x 20 on the EFEM face of the door insert (closed at dx = dz = 0) with the lug under it that
    joins the actuator carriage; open: dx = door_lmove, dz = -door_drop (L-motion)."""
    g = box(DOOR_X, DOOR_X + 20.0, -220.0, 220.0, -90.0, 330.0)
    if lug:
        g = fuse([g, box(DOOR_X + 5.0, DOOR_X + 50.0, -30.0, 30.0, -130.0, -90.0)])
    return mv(g, dx, 0.0, dz) if (dx or dz) else g


def door_actuator():
    """Actuator envelope under the gate inside the EFEM, on a bracket to the rear wall (door_act)."""
    return fuse([box(DOOR_X + 50.0, DOOR_X + 135.0, -45.0, 45.0, -640.0, -20.0), box(DOOR_X + 2.0, DOOR_X + 50.0, -45.0, 45.0, -640.0, -620.0)])


# ------------------------------------------------------------------------------------------------ signal cables (design table: sig_*)
SIG_RO, SIG_RB = D["sig_d"] / 2, D["sig_bend"]


def sig_cable(pts):
    return fuse(_route(pts, SIG_RO, SIG_RB))


def junction_box(b, entries, t=2.0):
    """Junction box shell b = (x0, x1, y0, y1, z0, z1) with D8 cable entries: (x, y) through the top or bottom, or
    (y, z) through the +x face ("side")."""
    x0, x1, y0, y1, z0, z1 = b
    tools = []
    for (u, v), where in entries:
        if where == "top":
            tools.append(cyl(4.0, t + 0.2, u, v, z1 - t - 0.1))
        elif where == "bottom":
            tools.append(cyl(4.0, t + 0.2, u, v, z0 - 0.1))
        else:
            tools.append(cyl(4.0, t + 0.2, x1 - t - 0.1, u, v, V(1, 0, 0)))
    return cut(box(x0, x1, y0, y1, z0, z1), [box(x0 + t, x1 - t, y0 + t, y1 - t, z0 + t, z1 - t)] + tools)


# PM (station frame): box on the +x face of the outer +y stand leg (x 790..870, y 110..190); gauge cable from the
# CDG045D connector (top of the envelope, y = Ro + 93 + 145.7) out along +y, down beside the chamber, over to the box
# top; valve cable from the bottom face of the pendulum valve actuator (z = -420.2) down, under the header level,
# along x = 900 to the box bottom
PM_JB = (870.0, 930.0, 90.0, 210.0, -420.0, -260.0)
PM_JB_XY = (900.0, 150.0)
_pm_gy = D["pm_w"] / 2 + 93.0 + 145.7
_pv_z = -D["pm_neck"] + D["pm_z0"] - 12.0 - D["pv_ftf"] - 158.2
PM_SIG = {"gauge": [(D["r_st"], _pm_gy, 150.0), (D["r_st"], 560.0, 150.0), (D["r_st"], 560.0, -200.0), (900.0, 560.0, -200.0),
                    (900.0, 150.0, -200.0), (900.0, 150.0, -280.0)],
          "valve": [(D["r_st"] + 120.0, -245.0, _pv_z), (D["r_st"] + 120.0, -245.0, -520.0), (900.0, -245.0, -520.0),
                    (900.0, 150.0, -520.0), (900.0, 150.0, -400.0)]}
# LL (station frame): box on the +y face of the outer +y stand leg (x 830..910, y 140..220); gauge cable from the 901P
# D-sub (y = w/2 + 46 + 49.1) out along +y, down, to the box top; valve cable from the angle valve actuator bottom
# (z = -416) 32 off its axis, so it passes 9 mm beside the LL-A roughing line (x_s 780, tube R19.05), under the line
# level to the box bottom
LL_JB = (760.0, 880.0, 220.0, 280.0, -420.0, -260.0)
LL_JB_XY = (820.0, 250.0)
_ll_gy = D["ll_w"] / 2 + 46.0 + 49.1
LL_SIG = {"gauge": [(780.0, _ll_gy, 250.0), (780.0, 390.0, 250.0), (780.0, 390.0, -200.0), (820.0, 250.0, -200.0), (820.0, 250.0, -280.0)],
          "valve": [(812.0, 140.0, D["ll_z0"] - 68.0 - 188.0), (812.0, 140.0, -520.0), (820.0, 250.0, -520.0), (820.0, 250.0, -400.0)]}


# ------------------------------------------------------------------------------------------------ chamber details, support, pumps
SHS, SHS_T = 80.0, 4.0                       # EN 10219-2 square hollow section 80 x 80 x 4 (design table: shs)
FOOT_H = 60.0                                # floor to the leg end plate (design table: foot)
PLATE = (100.0, 8.0)                         # leg end plate 100 x 100 x 8, welded (design)
Z_FLOOR = D["floor_z"]
Z_LEG0 = Z_FLOOR + FOOT_H
Z_LOW = Z_FLOOR + D["frame_low"]             # underside of the lower ring and cross members
CAT_MASS = {"turbo": D["turbo_m"], "tc_turbo": D["turbo_m"], "pm_valve": D["pv_mass"],     # purchased parts: catalogue mass, solid as drawn
            "bp_pump": D["bp_mass"], "ll_pump": D["lp_mass"], "ll_rvalve": D["llr_valve_mass"],
            "tc_gauge_fr": D["g_fr_mass"], "tc_gauge_cdg": D["g_cdg_mass"], "pm_gauge": D["g_cdg_mass"], "ll_gauge": D["g_ll_mass"]}
CAT_MASS.update({f"{p}_eye{i}": D["eye_mass"] for p in ("tc", "pm") for i in (1, 2, 3)})
CAT_MASS.update({"ll_door_act": D["door_act_m"], "gas_clamp": D["gas_clamp_m"]})


def viewport_local(depth):
    """Viewport on a flat face at z = 0, axis +z outward: cutting tools for the wall (bore R45 through `depth`,
    seat R61 x 10, 6 x M5 tapped on PCD 146), the 120 x 10 sight glass, the clamp ring R85 / R45 x 8 and its screws."""
    pcd = [(73.0 * math.cos(math.radians(30 + 60 * i)), 73.0 * math.sin(math.radians(30 + 60 * i))) for i in range(6)]
    tools = [cyl(45.0, depth + 0.2, 0, 0, -depth - 0.1), cyl(61.0, 10.1, 0, 0, -10.0)]
    tools += [cyl(TAP[5] / 2, 12.0, x, y, -12.0) for x, y in pcd]
    glass = cyl(60.0, 10.0, 0, 0, -10.0)
    ring = cut(ann(85.0, 45.0, 8.0), [cyl(CLR[5] / 2, 8.2, x, y, -0.1) for x, y in pcd])
    screws = [place(shcs(5, 16), x, y, 8.0) for x, y in pcd]
    return tools, glass, ring, screws


def to_x(shape, x, y, z):
    """Local +z turned to +x (a face looking outward along x), then moved to (x, y, z)."""
    s = shape.copy()
    s.rotate(O, V(0, 1, 0), 90)
    s.translate(V(x, y, z))
    return s


def shs_leg(x, y, z1, a=0.0):
    """Vertical leg: SHS 80 x 80 x 4 from the end plate (bottom at Z_LEG0) to z1, turned a deg about its axis."""
    w, t = PLATE
    leg = fuse([box(x - w / 2, x + w / 2, y - w / 2, y + w / 2, Z_LEG0, Z_LEG0 + t),
                cut(box(x - SHS / 2, x + SHS / 2, y - SHS / 2, y + SHS / 2, Z_LEG0 + t, z1),
                    [box(x - SHS / 2 + SHS_T, x + SHS / 2 - SHS_T, y - SHS / 2 + SHS_T, y + SHS / 2 - SHS_T, Z_LEG0 + t - 0.1, z1 + 0.1)])])
    return rotz(leg, a, x, y) if a else leg


def shs_beam(p0, p1, z0):
    """Horizontal SHS 80 x 80 x 4 between two points (x, y), underside at z0, ends capped."""
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    b = cut(box(0.0, L, -SHS / 2, SHS / 2, z0, z0 + SHS), [box(SHS_T, L - SHS_T, -SHS / 2 + SHS_T, SHS / 2 - SHS_T, z0 + SHS_T, z0 + SHS - SHS_T)])
    b.rotate(O, Z, math.degrees(math.atan2(y1 - y0, x1 - x0)))
    b.translate(V(x0, y0, 0))
    return b


def pent_ring(ap, z0):
    """Welded pentagonal ring of SHS 80 x 80 x 4, tube centre on apothem ap, underside at z0 (mitred corners)."""
    h, t, w = SHS, SHS_T, SHS / 2
    solid = ext(pent(ap + w), z0, h).cut(ext(pent(ap - w), z0 - 1.0, h + 2.0))
    hollow = ext(pent(ap + w - t), z0 + t, h - 2 * t).cut(ext(pent(ap - w + t), z0, h))
    return solid.cut(hollow)


def foot(x, y):
    """Levelling foot: pad 60 x 12 on the floor, M16 stud up to the leg end plate (design table: foot)."""
    return fuse([cyl(30.0, 12.0, x, y, Z_FLOOR), cyl(8.0, FOOT_H - 12.0, x, y, Z_FLOOR + 12.0)])


def turbo(x, y, ztop, out_dir=(1.0, 0.0)):
    """Turbopump envelope on a DN100 ISO-K port whose flange face is at ztop: collar flange 130 x 12, body,
    drive electronics under it, fore-vacuum outlet KF16 to the side (dimensions: design table, pumping)."""
    r, hb = D["turbo_d"] / 2, D["turbo_h"]
    z_b = ztop - 12.0 - hb
    dx, dy = out_dir
    d = V(dx, dy, 0)
    zo = z_b + 30.0
    shell = cyl(r, hb, x, y, z_b)
    shell = shell.makeChamfer(4.0, [e for e in shell.Edges if abs(e.BoundBox.ZMax - z_b) < 1e-6])   # bottom edge
    body = fuse([cyl(65.0, 12.0, x, y, ztop - 12.0), shell,
                 box(x - 60.0, x + 60.0, y - 60.0, y + 60.0, z_b - 50.0, z_b),
                 cyl(8.0, 40.0, x + dx * (r - 5.0), y + dy * (r - 5.0), zo, d),
                 cyl(15.0, 6.0, x + dx * (r + 35.0), y + dy * (r + 35.0), zo, d)])
    return body


# pendulum control valve DN100, VAT series 653 (design table: pm_valve, pv_*); valve frame: bore axis at the origin,
# seat face at z = 0, body below it; gate pocket toward -y, actuator toward +x (pv_orient)
PV_SEAT_T = 14.15                            # seat-side plate R95 (drawing 1280175: 14.15 + 55.85 = 70)
PV_R0, PV_R1, PV_C1 = 95.0, 100.0, 98.6      # seat plate radius, pocket arc radius and its offset from the bore axis
PV_WING = [(30.0, 85.0), (143.0, -32.0), (163.0, -52.0), (163.0, -124.0), (150.0, -137.0), (50.0, -137.0), (0.0, 0.0)]
PV_ACT = [(163.0, -4.0), (60.0, -4.0), (40.0, -175.0), (163.0, -175.0)]     # actuator and controller, less the R96 disc
PV_ACT_H, PV_ACT_R = 158.2, 96.0
ISOF_PCD, ISOF_M, PV_THREAD = 145.0, 8, 12.0  # ISO 1609 DN100 ISO-F, 8 x M8 on PCD 145; thread depth (pv_thread)


def pendulum_valve(x, y, ztop):
    """Pendulum control valve envelope with its seat face at ztop on the bore axis (x, y): seat plate, body with the
    gate pocket and the actuator-side wing, bore 100, 8 x M8 on PCD 145 in both faces, actuator and controller under
    the pump-side face (dimensions: design table, pm_valve and pv_*)."""
    ftf = D["pv_ftf"]
    hull = tapered(PV_C1, PV_R0, PV_R1)                  # R95 at the origin, R100 at (98.6, 0)
    hull.rotate(O, Z, -90.0)                              # pocket toward -y
    seat = cyl(PV_R0, PV_SEAT_T, 0, 0, -PV_SEAT_T)
    body = fuse([ext(hull, -ftf, ftf - PV_SEAT_T), ext(pface(PV_WING), -ftf, ftf - PV_SEAT_T)])
    act = ext(pface(PV_ACT), -ftf - PV_ACT_H, PV_ACT_H).cut(cyl(PV_ACT_R, PV_ACT_H + 0.2, 0, 0, -ftf - PV_ACT_H - 0.1))
    tools = [cyl(50.0, ftf + 0.2, 0, 0, -ftf - 0.1)]
    for i in range(8):
        a = math.radians(22.5 + 45.0 * i)
        hx, hy = ISOF_PCD / 2 * math.cos(a), ISOF_PCD / 2 * math.sin(a)
        tools += [cyl(TAP[ISOF_M] / 2, PV_THREAD + 3.0, hx, hy, -PV_THREAD - 3.0),       # tap drill 3 deeper than the thread
                  cyl(TAP[ISOF_M] / 2, PV_THREAD + 3.0, hx, hy, -ftf)]
    valve = cut(fuse([seat, body, act]), tools)
    return mv(valve, x, y, ztop)


def tc_support():
    """Welded TC frame (pentagonal rings top and bottom, 5 legs at the corners), feet and the TC turbopump."""
    ap, fl = D["frame_ap"], D["tc_floor"]
    rv = ap / math.cos(math.pi / len(ANG))
    va = [a + 180.0 / len(ANG) for a in sorted(ANG)]
    legs = [shs_leg(rv * math.cos(math.radians(a)), rv * math.sin(math.radians(a)), -fl, a) for a in va]
    frame = fuse([pent_ring(ap, -fl - SHS), pent_ring(ap, Z_LOW)] + legs)
    feet = [foot(rv * math.cos(math.radians(a)), rv * math.sin(math.radians(a))) for a in va]
    px, py = 250.0 * math.cos(math.radians(270)), 250.0 * math.sin(math.radians(270))
    tee = _st(next(s["angle_deg"] for s in ST if s["name"] == "PM3"), D["r_st"], D["fv_tc_tee"], 0.0)
    d = V(tee.x - px, tee.y - py, 0.0)
    d.normalize()
    pump = turbo(px, py, -fl - 92.0, (d.x, d.y))                 # outlet turned toward the header port under PM3
    R = [Rec("tc_frame", "Transfer chamber frame, welded SHS 80 x 80 x 4", "support", "Steel-S235", frame, std="EN 10219-2 - 80 x 80 x 4 - S235JRH")]
    R += [Rec(f"tc_foot{i + 1}", "Levelling foot M16, pad 60", "support", "SS304", f) for i, f in enumerate(feet)]
    R.append(Rec("tc_turbo", "Turbopump DN100 ISO-K, 250-300 l/s class (envelope)", "pumps", "Al6061-T6", pump))
    return R


# ------------------------------------------------------------------------------------------------ fore-vacuum and roughing
# Rigid welded 304L tube runs (design table: roughing). TUBE[dn] = (OD, wall), MKS ISO-KF weld stubs; KF[dn] = (collar
# radius, collar thickness), ISO 2861 outer diameter / estimate; bend centreline radius 2 x OD (fv_bend).
TUBE = {16: (19.05, 1.65), 25: (25.4, 1.65), 40: (38.1, 1.65)}
KF = {16: (15.0, 6.0), 25: (20.0, 8.0), 40: (27.5, 8.0)}
Z_FV = D["fv_z"]                             # fore-vacuum header axis under the process modules
Z_LLR = D["llr_z"]                           # load-lock roughing line axis under the load locks
Z_PUMP_IN = Z_FLOOR + 301.0                  # dry pump inlet flange face, 301 above the floor (nXRi brochure)
R_GAP = D["r_st"] / math.cos(math.radians(36.0))           # tangential line x_s = r_st meets the gap bisector
X_LLR = D["r_st"] + D["ll_port_dx"]          # load-lock roughing line and KF40 port, station x
FV_STUB = 40.0                               # header KF16 branch stub: flange face 40 above the header axis (design)
FV_TEE_Y = -290.0                            # PM branch: header tee at y_s = -290 (54 beyond the turbopump outlet face)
TURBO_OUT_R = D["turbo_d"] / 2 + 41.0        # turbopump KF16 outlet face from the pump axis (turbo())
TC_OUT_Z = -D["tc_floor"] - 92.0 - 12.0 - D["turbo_h"] + 30.0   # TC turbopump outlet axis height (tc_support, turbo())
LL_PORT_Y = 140.0                            # load-lock KF40 roughing port, station y
LLV_SIDE_Y = LL_PORT_Y - 65.0                # angle valve side flange face (A = 65), side port toward -y
LLV_SIDE_Z = D["ll_z0"] - 68.0 - 65.0        # side port axis: port collar face (ll_z0 - 68) less A
LLR_DROP_Y = -15.0                           # roughing line drops at y_s = -15 (straight 14 after the side flange, bend R76.2)
LLR_STUB = 40.0                              # KF40 branch stub on the line: flange face 40 above its axis (design)


def _st(a, x, y, z):
    """Station-frame point (x, y, z) of a station at a deg, in the cell frame."""
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return V(x * c - y * s, x * s + y * c, z)


def _route(pts, ro, rb):
    """Solid round bar of radius ro along the polyline pts, every corner bent to centreline radius rb: straight
    cylinders and exact toroidal bends (a disc revolved about the bend axis)."""
    P = [V(*p) if not isinstance(p, V) else p for p in pts]
    parts, cur = [], P[0]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        d1, d2 = (b - a), (c - b)
        d1.normalize()
        d2.normalize()
        ang = d1.getAngle(d2)
        if ang < 1e-9:
            continue
        t = rb * math.tan(ang / 2)
        assert (b - cur).Length >= t - 1e-6 and (c - b).Length >= t - 1e-6, f"bend R{rb} does not fit at {b}"
        p1 = b - d1 * t
        bis = d2 - d1
        bis.normalize()
        ctr = b + bis * (rb / math.cos(ang / 2))
        if (p1 - cur).Length > 1e-6:
            parts.append(Part.makeCylinder(ro, (p1 - cur).Length, cur, d1))
        n = d1.cross(d2)
        n.normalize()
        disc = Part.Face(Part.Wire(Part.makeCircle(ro, p1, d1)))
        parts.append(disc.revolve(ctr, n, math.degrees(ang)))
        cur = b + d2 * t
    d = P[-1] - cur
    if d.Length > 1e-6:
        parts.append(Part.makeCylinder(ro, d.Length, cur, d * (1.0 / d.Length)))
    return parts


def _ends(pts, e0, e1):
    """pts with the first point moved e0 back along the first leg and the last point e1 on along the last leg."""
    P = [V(*p) if not isinstance(p, V) else V(p) for p in pts]
    d0, d1 = P[1] - P[0], P[-1] - P[-2]
    d0.normalize()
    d1.normalize()
    P[0] = P[0] - d0 * e0
    P[-1] = P[-1] + d1 * e1
    return P


def tube_net(runs, stubs=()):
    """Welded tube network. runs: (points, dn, end0, end1) with end 'f' (flange face at the point, collar behind it),
    'c' (closed by a cap as thick as the wall), 't' (tee: ends on the axis of another run, bore open into it).
    stubs: (base, dir, length, dn) straight branch with a flange face at base + dir * length.
    The outer solids are fused, then all bores are cut, so the branches open into the header."""
    outer, bore = [], []
    for pts, dn, e0, e1 in runs:
        od, w = TUBE[dn]
        rb = 2.0 * od
        outer += _route(pts, od / 2, rb)
        reach = {"f": 0.5, "c": -w, "t": 0.0}                  # bore beyond a flange face, short of a cap, to a tee axis
        bore += _route(_ends(pts, reach[e0], reach[e1]), od / 2 - w, rb)
        for k, e in ((0, e0), (-1, e1)):
            if e == "f":
                p, q = V(pts[k]), V(pts[1 if k == 0 else -2])
                d = p - q
                d.normalize()
                outer.append(Part.makeCylinder(KF[dn][0], KF[dn][1], p - d * KF[dn][1], d))
    for base, d, L, dn in stubs:
        od, w = TUBE[dn]
        d = V(d)
        d.normalize()
        outer += [Part.makeCylinder(od / 2, L, V(base), d), Part.makeCylinder(KF[dn][0], KF[dn][1], V(base) + d * (L - KF[dn][1]), d)]
        bore.append(Part.makeCylinder(od / 2 - w, L + 0.5, V(base), d))
    return cut(fuse(outer), bore)


def dry_pump(kind, x, y, front_deg):
    """Dry pump envelope (Edwards nXRi, design table: rp_*), inlet axis at (x, y), standing on the floor, front face
    (control panel, inlet end) toward front_deg. Body B x 217 x 268 on four feet, inlet neck and KF collar to 301."""
    A, B, C, Dd, dn = {"nXR30i": (478.0, 443.0, 103.0, 339.0, 25), "nXR90i": (494.0, 461.0, 107.0, 370.0, 40)}[kind]
    zf, foot_h = Z_FLOOR, 15.0
    body = box(C - B, C, -108.5, 108.5, zf + foot_h, zf + 268.0)
    feet = [box(xf - 20.0, xf + 20.0, yf - 20.0, yf + 20.0, zf, zf + foot_h) for xf in (C - 45.0, C - 45.0 - Dd) for yf in (-75.0, 75.0)]
    front = box(C, C + 16.0, -30.0, 30.0, zf + 137.0, zf + 197.0)                       # connector (estimate)
    rear = box(C - B - (A - B - 16.0), C - B, -40.0, 40.0, zf + 40.0, zf + 200.0)        # exhaust and fittings (estimate)
    od, w = TUBE[dn]
    neck = cyl(od / 2, 301.0 - 268.0 - KF[dn][1], 0, 0, zf + 268.0)
    collar = cyl(KF[dn][0], KF[dn][1], 0, 0, zf + 301.0 - KF[dn][1])
    pump = cut(fuse([body, neck, collar] + feet + [front, rear]), [cyl(od / 2 - w, 301.0 - 268.0 + 20.0, 0, 0, zf + 268.0 - 20.0 + 0.1)])
    return mv(rotz(pump, front_deg), x, y)


def angle_valve_kf40():
    """Angle valve DN40 ISO-KF (Pfeiffer ESV type, design table: llr_valve), hung bonnet down from a port: axial flange
    face at the origin facing +z, body toward -z, side port along +x with its flange face at x = A = 65, z = -65."""
    A, B, Cc, Dd = 65.0, 150.0, 38.0, 76.0
    r_t = TUBE[40][0] / 2
    rf, tf = KF[40]
    ri = r_t - TUBE[40][1]
    body = fuse([cyl(rf, tf, 0, 0, -tf), cyl(r_t, 40.0 - tf, 0, 0, -40.0), cyl(27.5, 121.0 - 40.0, 0, 0, -121.0),
                 cyl(Dd / 2, B - 121.0, 0, 0, -B), cyl(Dd / 2, Cc, 0, 0, -B - Cc),
                 cyl(r_t, A - tf, 0, 0, -A, V(1, 0, 0)), cyl(rf, tf, A - tf, 0, -A, V(1, 0, 0))])
    return cut(body, [cyl(ri, A + ri + 0.1, 0, 0, -A - ri), cyl(ri, A + 0.1, 0, 0, -A, V(1, 0, 0))])


# pressure gauges (design table: gauges); each built with its flange face at the origin, axis +z away from the port
def gauge_fullrange():
    """Pfeiffer PKR 361, DN 25 ISO-KF (g_fr): KF25 collar, neck, 44 x 44 x 79 body 15 above the flange face."""
    rf, tf = KF[25]
    g = fuse([cyl(rf, tf), cyl(14.5, 15.0 - tf + 0.5, 0, 0, tf - 0.5), ext(rrect(0, 0, 44.0, 44.0, 4.0), 15.0, 79.0)])
    return cut(g, [cyl(11.0, 12.0, 0, 0, -0.1)])


def gauge_cdg():
    """INFICON SKY CDG045D, DN 16 ISO-KF (g_cdg): KF16 collar, neck, body D82 x 110.4 31.5 above the face, D-sub on top."""
    rf, tf = KF[16]
    g = fuse([cyl(rf, tf), cyl(6.35, 31.5 - tf + 0.5, 0, 0, tf - 0.5), cyl(41.0, 110.4, 0, 0, 31.5),
              box(-20.0, 20.0, -6.5, 6.5, 141.9 - 0.5, 145.7)])
    return cut(g, [cyl(4.5, 30.0, 0, 0, -0.1)])


def gauge_loadlock():
    """MKS 901P, NW16 KF (g_ll): KF16 collar, neck D20, body D40.8 x 30.8 12.9 above the face, D-sub to 49.1."""
    rf, tf = KF[16]
    g = fuse([cyl(rf, tf), cyl(10.0, 12.9 - tf + 0.5, 0, 0, tf - 0.5), cyl(20.4, 30.8, 0, 0, 12.9),
              box(-15.35, 15.35, -5.65, 5.65, 43.7 - 0.5, 49.1)])
    return cut(g, [cyl(7.0, 12.0, 0, 0, -0.1)])


def reducer_kf40_kf16():
    """ISO-KF conical reducer DN 40 / DN 16 (g_red): KF40 face at the origin, KF16 face at z = 40, bore 16."""
    r40, t40 = KF[40]
    r16, t16 = KF[16]
    g = fuse([cyl(r40, t40), Part.makeCone(24.0, 10.0, 40.0 - t40 - t16 + 1.0, V(0, 0, t40 - 0.5)), cyl(r16, t16, 0, 0, 40.0 - t16)])
    return cut(g, [cyl(8.0, 40.2, 0, 0, -0.1)])


def axis_to_y(shape):
    """Local +z turned to +y (rotation -90 deg about x)."""
    s = shape.copy()
    s.rotate(O, V(1, 0, 0), -90)
    return s


EYE = {"d1": 8.0, "l": 13.0, "d2": 20.0, "e": 6.0, "d3": 36.0, "d4": 20.0, "h": 36.0}   # DIN 580 - M8 (design table: eye_bolt)
TC_EYE = [(D["tc_eye_r"], a) for a in (6.0, 126.0, 246.0)]                                 # r, angle (design table: tc_eye)
PM_EYE = [(D["pm_eye_r"], a) for a in (90.0, 210.0, 330.0)]                                # r, angle about the chamber axis (pm_eye)


def eye_bolt():
    """DIN 580 lifting eye bolt (eye_bolt): contact face at z = 0, thread down, ring in the x-z plane. Collar d2 x e,
    ring as a torus (d3 outside, d4 inside) whose top is h above the face; the forged neck lies inside the union."""
    e = EYE
    rm, rs = (e["d3"] + e["d4"]) / 4, (e["d3"] - e["d4"]) / 4
    ring = Part.makeTorus(rm, rs, V(0, 0, e["h"] - e["d3"] / 2), V(0, 1, 0))
    return fuse([cyl(e["d2"] / 2, e["e"]), ring, cyl(e["d1"] / 2, e["l"], 0, 0, -e["l"])])


def eye_at(x, y, z, ang):
    """Eye bolt on a face at height z, ring plane along the direction ang (deg)."""
    return mv(rotz(eye_bolt(), ang), x, y, z)


def eye_tap(x, y, ztop):
    """Blind M8-6H tapped hole for an eye bolt, as the tap-drill cylinder (eye_tap)."""
    return cyl(TAP[8] / 2, D["eye_tap"], x, y, ztop - D["eye_tap"])


TC_KF = {"KF25": (250.0, 198.0, D["tc_h"] + D["tc_lid"] + 50.0 + 6.0), "KF16": (250.0, 270.0, D["tc_h"] + D["tc_lid"] + 40.0 + 6.0)}   # r, angle, collar face z (tc_parts)
LL_GAUGE = (780.0, 250.0)                    # load-lock KF16 gauge port on the +y_s wall: x_s, z (design table: ll_gauge_port)


def tc_gauges():
    """Gauges on the transfer-chamber lid ports (design table: g_tc), cell frame."""
    r, a, zf = TC_KF["KF25"]
    fr = mv(rotz(gauge_fullrange(), a), r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), zf)
    r, a, zf = TC_KF["KF16"]
    cdg = mv(rotz(gauge_cdg(), a), r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), zf)
    return [Rec("tc_gauge_fr", "Full-range gauge Pfeiffer PKR 361, DN 25 ISO-KF (envelope)", "pumps", "SS304", fr),
            Rec("tc_gauge_cdg", "Capacitance gauge INFICON CDG045D, DN 16 ISO-KF (envelope)", "pumps", "SS304", cdg)]


def tc_signal():
    """Cables from the two TC lid gauges, out over the lid edge on the gap bisector, down at r = 560 and in to a
    junction box on the outer face of the frame leg below (cell frame)."""
    rv = D["frame_ap"] / math.cos(math.pi / len(ANG))
    R = []
    for k, pts in tc_signal_points().items():
        a = {"fr": 198.0, "cdg": 270.0}[k]
        jb = rotz(junction_box((rv + 40.0, rv + 100.0, -60.0, 60.0, -400.0, -240.0), [((0.0, -320.0), "side")]), a)
        R += [Rec(f"tc_sig_jb_{k}", "Junction box 120 x 60 x 160 (envelope, estimate)", "sig_cables", "Al6061-T6", jb),
              Rec(f"tc_sig_{k}", "Gauge cable LAPP UNITRONIC LiYCY 8 x 0.25, TC lid gauge to junction box", "sig_cables", "Cable-LiYCY", sig_cable(pts))]
    return R


def tc_signal_points():
    rv = D["frame_ap"] / math.cos(math.pi / len(ANG))
    p = lambda r, a, z: V(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z)    # noqa: E731
    return {"fr": [p(250.0, 198.0, TC_KF["KF25"][2] + 94.0), p(250.0, 198.0, 430.0), p(560.0, 198.0, 430.0), p(560.0, 198.0, -320.0), p(rv + 80.0, 198.0, -320.0)],
            "cdg": [p(250.0, 270.0, TC_KF["KF16"][2] + 145.7), p(250.0, 270.0, 470.0), p(560.0, 270.0, 470.0), p(560.0, 270.0, -320.0), p(rv + 80.0, 270.0, -320.0)]}


def vacuum_lines():
    """Backing pump, fore-vacuum header and the TC branch; load-lock roughing pump and its line (cell frame).
    The PM branches and the load-lock angle valves are station parts (pm_parts, ll_parts)."""
    a_pm = [s["angle_deg"] for s in ST if s["kind"] == "PM"]          # PM1 162, PM2 90, PM3 18
    a_ll = {s["name"]: s["angle_deg"] for s in ST if s["kind"] == "LL"}
    pm1, pm2, pm3 = a_pm
    rc = D["r_st"]
    gap = lambda a, r, z: V(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z)   # noqa: E731
    # header: capped under PM1, along x_s = r_st under PM1, PM2, PM3, corners on the gap bisectors, down into the pump
    v_in = gap(pm3 - 36.0, R_GAP, Z_FV)
    tee_tc = _st(pm3, rc, D["fv_tc_tee"], Z_FV)
    hdr = [_st(pm1, rc, FV_TEE_Y + 25.0, Z_FV), gap(pm1 - 36.0, R_GAP, Z_FV), gap(pm2 - 36.0, R_GAP, Z_FV), v_in, V(v_in.x, v_in.y, Z_PUMP_IN)]
    stubs = [(_st(a, rc, FV_TEE_Y, Z_FV), (0, 0, 1), FV_STUB, 16) for a in a_pm] + [(tee_tc, (0, 0, 1), FV_STUB, 16)]
    header = tube_net([(hdr, 25, "c", "f")], stubs=stubs)
    # TC branch: from the TC turbopump outlet face (turned toward the header port under PM3) to that port
    p_tc = V(0.0, -250.0, TC_OUT_Z)
    d = V(tee_tc.x - p_tc.x, tee_tc.y - p_tc.y, 0.0)
    d.normalize()
    tc_line = tube_net([([p_tc + d * TURBO_OUT_R, V(tee_tc.x, tee_tc.y, TC_OUT_Z), tee_tc + V(0, 0, FV_STUB)], 16, "f", "f")])
    bp = dry_pump("nXR30i", v_in.x, v_in.y, D["bp_front"])
    # load-lock roughing: LL-B valve side port, under LL-B, across the front at y = llr_front_y, under LL-A, to the pump
    llb, lla = a_ll["LL-B"], a_ll["LL-A"]
    yf = D["llr_front_y"]
    t = lambda a: (yf - X_LLR * math.sin(math.radians(a))) / math.cos(math.radians(a))      # noqa: E731  y_s where the x_s = X_LLR line meets y = yf
    pv = _st(llb, X_LLR, LLV_SIDE_Y, LLV_SIDE_Z)
    v_ll = _st(lla, X_LLR, -X_LLR * math.tan(math.radians(36.0)), Z_LLR)
    ll_pts = [pv, _st(llb, X_LLR, LLR_DROP_Y, LLV_SIDE_Z), _st(llb, X_LLR, LLR_DROP_Y, Z_LLR), _st(llb, X_LLR, t(llb), Z_LLR),
              _st(lla, X_LLR, t(lla), Z_LLR), v_ll, V(v_ll.x, v_ll.y, Z_PUMP_IN)]
    ll_line = tube_net([(ll_pts, 40, "f", "f")], stubs=[(_st(lla, X_LLR, LLR_DROP_Y, Z_LLR), (0, 0, 1), LLR_STUB, 40)])
    lp = dry_pump("nXR90i", v_ll.x, v_ll.y, D["lp_front"])
    # LL-A branch: its valve side port down to the stub on the line
    pa = [_st(lla, X_LLR, LLV_SIDE_Y, LLV_SIDE_Z), _st(lla, X_LLR, LLR_DROP_Y, LLV_SIDE_Z), _st(lla, X_LLR, LLR_DROP_Y, Z_LLR + LLR_STUB)]
    ll_branch = tube_net([(pa, 40, "f", "f")])
    return [Rec("fv_header", "Fore-vacuum header DN25, 304L tube 25.4 x 1.65, 4 KF16 branch ports", "pumps", "SS304", header),
            Rec("fv_tc", "Fore-vacuum branch DN16, TC turbopump to header", "pumps", "SS304", tc_line),
            Rec("bp_pump", "Dry backing pump, Edwards nXR30i (envelope)", "pumps", "Al6061-T6", bp),
            Rec("llr_line", "Load-lock roughing line DN40, 304L tube 38.1 x 1.65, KF40 branch port", "pumps", "SS304", ll_line),
            Rec("llr_branch", "Load-lock roughing branch DN40, LL-A valve to line", "pumps", "SS304", ll_branch),
            Rec("ll_pump", "Dry load-lock pump, Edwards nXR90i (envelope)", "pumps", "Al6061-T6", lp)]


def stand(xs, ys, ztop):
    """Four-leg stand (SHS 80 x 80 x 4) at the corners xs x ys, tops at ztop, lower rectangle on Z_LOW, and its feet."""
    pts = [(x, y) for x in xs for y in ys]
    legs = [shs_leg(x, y, ztop) for x, y in pts]
    (xa, xb), (ya, yb) = xs, ys
    low = [shs_beam((xa, ya), (xb, ya), Z_LOW), shs_beam((xa, yb), (xb, yb), Z_LOW),
           shs_beam((xa, ya + SHS / 2), (xa, yb - SHS / 2), Z_LOW), shs_beam((xb, ya + SHS / 2), (xb, yb - SHS / 2), Z_LOW)]
    return fuse(legs + low), [foot(x, y) for x, y in pts]


# ------------------------------------------------------------------------------------------------ process gas (design table: gas)
GAS_RO, GAS_RI = D["gas_od"] / 2, D["gas_od"] / 2 - D["gas_wall"]
Z_GAS_SEAL = D["pm_z1"] + 76.0 + D["gas_adpt_A"]          # VCR seal face over the lid inlet: collar face 396 + A
GAS_IN_Y = {"PM1": 500.0, "PM2": 400.0, "PM3": 300.0}    # box top holes, PM2 station frame (design table: gas_in)
GAS_IN_X = D["gas_box_x"] + 100.0
VCR_M_THREAD = 9.0 / 16.0 * 25.4 / 2                      # 9/16-18 male thread, radius 7.14


def hexp(af, h, z0=0.0):
    """Hexagonal prism, af across flats, axis z."""
    r = af / math.sqrt(3)
    pts = [V(r * math.cos(math.radians(60 * i)), r * math.sin(math.radians(60 * i)), z0) for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, h))


def gas_adaptor():
    """INFICON DN 16 ISO-KF / 1/4 in VCR adaptor (gas_adpt): KF face at z = 0, VCR seal face at z = A; male nut
    hex below the female nut, its thread inside it (envelope)."""
    A = D["gas_adpt_A"]
    rf, tf = KF[16]
    g = fuse([cyl(rf, tf), cyl(GAS_RO, A - tf + 0.5, 0, 0, tf - 0.5), hexp(15.875, 7.7, A - 18.0), cyl(VCR_M_THREAD, 9.3, 0, 0, A - 10.3)])
    return cut(g, [cyl(GAS_RI, A + 0.2, 0, 0, -0.1)])


def gas_line(pts):
    """1/4 in tube from a VCR seal face (first point, leaving along +z) along pts, bends R = gas_bend, with the female
    nut on the first end (hex 19.05 x 20.6 centred on the seal face, open below for the male thread)."""
    p0 = V(*pts[0]) if not isinstance(pts[0], V) else pts[0]
    nut = mv(hexp(19.05, 20.6, -10.3), p0.x, p0.y, p0.z)
    outer = fuse(_route(pts, GAS_RO, D["gas_bend"]) + [nut])
    bore = _route(_ends(pts, 0.0, 0.5), GAS_RI, D["gas_bend"]) + [cyl(VCR_M_THREAD + 0.16, 10.4, p0.x, p0.y, p0.z - 10.4)]
    return cut(outer, bore)


def gas_parts():
    """Gas box on its stand beside the PM2 viewport and the three process lines to the lid inlets (cell frame)."""
    a2 = next(s["angle_deg"] for s in ST if s["name"] == "PM2")
    x0, w, d, h, t, zb = D["gas_box_x"], D["gas_box_w"], D["gas_box_d"], D["gas_box_h"], D["gas_box_t"], D["gas_box_z"]
    y0 = D["gas_box_y"]
    shell = cut(box(x0, x0 + d, y0, y0 + w, zb, zb + h),
                [box(x0 + t, x0 + d - t, y0 + t, y0 + w - t, zb + t, zb + h - t)]
                + [cyl(5.0, t + 0.2, GAS_IN_X, y, zb + h - t - 0.1) for y in GAS_IN_Y.values()])
    frame, feet = stand((x0 + 50.0, x0 + d - 50.0), (y0 + 50.0, y0 + w - 50.0), zb)
    R = [Rec("gas_box", "Gas box enclosure 620 x 300 x 500, 2 mm sheet (envelope, estimate)", "gas", "SS304", rotz(shell, a2)),
         Rec("gas_stand", "Gas box stand, welded SHS 80 x 80 x 4", "support", "Steel-S235", rotz(frame, a2))]
    R += [Rec(f"gas_foot{i + 1}", "Levelling foot M16, pad 60", "support", "SS304", rotz(f, a2)) for i, f in enumerate(feet)]
    zr = D["gas_z"]
    for s in ST:
        if s["kind"] != "PM":
            continue
        c = _st(s["angle_deg"], D["r_st"], 0.0, 0.0)
        e = _st(a2, GAS_IN_X, GAS_IN_Y[s["name"]], 0.0)
        pts = [V(c.x, c.y, Z_GAS_SEAL), V(c.x, c.y, zr), V(e.x, e.y, zr), V(e.x, e.y, zb + D["gas_box_h"] - 30.0)]
        R.append(Rec(f"gas_line_{s['name']}", "Process gas line, 316L tube 6.35 x 0.89, VCR female nut", "gas", "SS316", gas_line(pts)))
    clamp, post, _ = gas_clamp()
    R += [Rec("gas_clamp", "Tube clamp STAUFF 106.4-PP-DP-AS-U-W4, group 1, 6.4 mm (body)", "gas", "PP", clamp),
          Rec("gas_post", "Clamp post on the PM2 lid: base plate 60 x 60 x 8, tube 25 x 25 x 2, top plate 40 x 40 x 4", "gas", "SS304", post)]
    return R


def gas_clamp():
    """Clamp at the middle of the PM3 run over the PM2 lid (gas_clamp, gas_clamp_at, gas_post): clamp body, post and
    the two M6 tap-drill cylinders for the PM2 lid (cell frame)."""
    a2 = next(s["angle_deg"] for s in ST if s["name"] == "PM2")
    a3 = next(s["angle_deg"] for s in ST if s["name"] == "PM3")
    c, e = _st(a3, D["r_st"], 0.0, 0.0), _st(a2, GAS_IN_X, GAS_IN_Y["PM3"], 0.0)
    m = (c + e) * 0.5
    ang = math.degrees(math.atan2(e.y - c.y, e.x - c.x))
    zr, zl = D["gas_z"], D["pm_z1"] + 30.0                # tube axis, top of the PM2 lid
    zc0 = zr - 27.0 / 2
    body = cut(box(-15.0, 15.0, -14.0, 14.0, zc0, zc0 + 27.0), [cyl(GAS_RO + 0.05, 30.2, -15.1, 0.0, zr, V(1, 0, 0))])
    tube = cut(box(-12.5, 12.5, -12.5, 12.5, zl + 8.0, zc0 - 4.0), [box(-10.5, 10.5, -10.5, 10.5, zl + 7.9, zc0 - 3.9)])
    holes = [cyl(3.3, 8.2, x, 0.0, zl - 0.1) for x in (-20.0, 20.0)]
    post = fuse([cut(box(-30.0, 30.0, -30.0, 30.0, zl, zl + 8.0), holes), tube, box(-20.0, 20.0, -20.0, 20.0, zc0 - 4.0, zc0)])
    taps = [cyl(TAP[6] / 2, 12.0, x, 0.0, zl - 12.0) for x in (-20.0, 20.0)]
    place_ = lambda sh: mv(rotz(sh, ang), m.x, m.y, 0.0)                    # noqa: E731
    return place_(body), place_(post), [place_(t) for t in taps]


# ------------------------------------------------------------------------------------------------ EFEM (design table: efem)
EF_YB, EF_YR, EF_T, EF_Z1 = D["efem_bolts_y"], D["efem_track_y"], D["efem_t"], D["efem_z1"]
EF_LP_X = [(i - (int(D["efem_lp_n"]) - 1) / 2) * D["efem_lp_pitch"] for i in range(int(D["efem_lp_n"]))]
EF_PLATE = 10.0                                            # load-port mounting plate (estimate, see efem_lp)
CAT_MASS.update({f"efem_foup{i + 1}": D["efem_foup_m"] for i in range(len(EF_LP_X))})
CAT_MASS["efem_robot"] = D["efem_robot_m"]


def shell_box(x0, x1, y0, y1, z0, z1, t):
    return cut(box(x0, x1, y0, y1, z0, z1), [box(x0 + t, x1 - t, y0 + t, y1 - t, z0 + t, z1 - t)])


def efem_outline():
    """Outside plan outline of the enclosure, counter-clockwise: front wall on the BOLTS plane, side walls, the two
    rear walls on the planes r = efem_port_r of the load-lock frames, and the rear centre wall."""
    hw, yr, rp = D["efem_w"] / 2, D["efem_rear_y"], D["efem_port_r"]
    a = math.radians(next(s["angle_deg"] for s in ST if s["name"] == "LL-B"))
    c, s = math.cos(a), math.sin(a)                        # plane x c + y s = rp
    xi, ys = (rp - yr * s) / c, (rp - hw * c) / s
    return [(-hw, EF_YB), (hw, EF_YB), (hw, ys), (xi, yr), (-xi, yr), (-hw, ys)]


def efem_wrist_targets():
    """Wrist positions (cell frame, plan) with a wafer at each load-lock cassette centre and in each docked FOUP."""
    out = {}
    for s in ST:
        if s["kind"] == "LL":
            p = _st(s["angle_deg"], D["r_st"] + D["efem_ee"], 0.0, 0.0)
            out[s["name"]] = (p.x, p.y)
    yf = EF_YB - EF_PLATE - D["efem_foup_d"] / 2
    for i, x in enumerate(EF_LP_X):
        out[f"FOUP{i + 1}"] = (x, yf + D["efem_ee"])
    return out


def _bar(p0, p1, w, z0, z1, e=0.0):
    """Box of width w from p0 to p1 (plan), extended e past both ends, z0..z1."""
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    b = box(-e, L + e, -w / 2, w / 2, z0, z1)
    return mv(rotz(b, math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))), p0[0], p0[1], 0.0)


def efem_robot_reach(name):
    """EFEM robot envelope reaching into the load lock name (wafer at the cassette centre): base on the track under the
    wrist, links as in the home pose (upper z 40..65, fore z 70..95, 80 wide), blade z 100..103 and the wafer."""
    st = next(s for s in ST if s["name"] == name)
    w = efem_wrist_targets()[name]
    b = (w[0], EF_YR)
    d = math.hypot(w[0] - b[0], w[1] - b[1])
    h = math.sqrt(max(0.0, (D["efem_reach"] / 2) ** 2 - (d / 2) ** 2))
    ux, uy = (w[0] - b[0]) / d, (w[1] - b[1]) / d
    e = ((b[0] + w[0]) / 2 - uy * h, (b[1] + w[1]) / 2 + ux * h)
    c = _st(st["angle_deg"], D["r_st"], 0.0, 0.0)
    tip = (w[0] + (c.x - w[0]) * (D["efem_ee"] + 120.0) / D["efem_ee"], w[1] + (c.y - w[1]) * (D["efem_ee"] + 120.0) / D["efem_ee"])
    return fuse([_bar(b, e, 80.0, 40.0, 65.0, 40.0), _bar(e, w, 80.0, 70.0, 95.0, 40.0), _bar(w, tip, 100.0, 100.0, 103.0, 30.0),
                 cyl(D["wafer_d"] / 2, 0.775, c.x, c.y, 103.0)])


def efem_parts():
    """EFEM in front of the load locks: sheet enclosure, port frames on the lock faces, load ports with FOUPs,
    track robot (home pose at x = 0) and fan filter unit. Cell frame, floor at Z_FLOOR."""
    P = efem_outline()
    n = len(P)
    t, zf = EF_T, Z_FLOOR
    walls = []
    for i in range(n):
        (x0, y0), (x1, y1) = P[i], P[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L * t, (x1 - x0) / L * t     # inward normal of a counter-clockwise outline
        q = [V(x0, y0, zf), V(x1, y1, zf), V(x1 + nx, y1 + ny, zf), V(x0 + nx, y0 + ny, zf)]
        walls.append(Part.Face(Part.makePolygon(q + [q[0]])).extrude(V(0, 0, EF_Z1 - zf)))
    top = Part.Face(Part.makePolygon([V(x, y, EF_Z1 - t) for x, y in P] + [V(P[0][0], P[0][1], EF_Z1 - t)])).extrude(V(0, 0, t))
    rp = D["efem_port_r"]
    holes = [box(x - D["efem_bolts_w"] / 2, x + D["efem_bolts_w"] / 2, EF_YB - 1.0, EF_YB + t + 1.0,
                 zf + D["efem_bolts_z0"], zf + D["efem_bolts_z0"] + D["efem_bolts_h"]) for x in EF_LP_X]
    R = []
    for s in ST:
        if s["kind"] != "LL":
            continue
        holes.append(rotz(box(rp - 5.0, rp + t + 5.0, -230.0, 242.0, -100.0, 340.0), s["angle_deg"]))
        fr = cut(box(rp - 25.0, rp, -250.0, 250.0, -115.0, 355.0), [box(rp - 26.0, rp + 1.0, -190.0, 190.0, -60.0, 300.0)])
        R.append(Rec(f"efem_frame_{s['name']}", "Door insert on the load-lock face, 500 x 470 x 25, opening 380 x 360", "efem", "Al6061-T6", rotz(fr, s["angle_deg"])))
    R.insert(0, Rec("efem_enclosure", "EFEM enclosure, 2 mm sheet (envelope, estimate)", "efem", "SS304", cut(fuse(walls + [top]), holes)))
    w, d, h = D["efem_lp_w"], D["efem_lp_d"], D["efem_lp_h"]
    for i, x in enumerate(EF_LP_X):
        yp = EF_YB - EF_PLATE
        plate = cut(box(x - w / 2, x + w / 2, yp, EF_YB, zf, zf + h), [box(x - 190.0, x + 190.0, yp - 1.0, EF_YB + 1.0, 10.0, 330.0)])
        lp = fuse([plate, shell_box(x - w / 2, x + w / 2, EF_YB - d, yp, -60.0, 0.0, 3.0),
                   shell_box(x - w / 2, x + w / 2, EF_YB - 330.0, yp, zf, -60.0, 3.0),
                   shell_box(x - 200.0, x + 200.0, EF_YB, EF_YB + D["efem_lp_back"], zf + 120.0, -20.0, 3.0)])
        R.append(Rec(f"efem_lp{i + 1}", "FOUP load port TDK TAS300 Type-E4 (envelope)", "efem", "Al6061-T6", lp))
        R.append(Rec(f"efem_foup{i + 1}", "FOUP Entegris A300, 25 wafers (envelope)", "efem", "PC",
                     box(x - D["efem_foup_w"] / 2, x + D["efem_foup_w"] / 2, yp - D["efem_foup_d"], yp, 0.0, D["efem_foup_h"])))
    yr = EF_YR
    R.append(Rec("efem_track", "Robot track, linear axis 1500 (envelope, estimate)", "efem", "Al6061-T6", shell_box(-750.0, 750.0, yr - 100.0, yr + 100.0, zf, zf + 140.0, 5.0)))
    R.append(Rec("efem_carriage", "Track carriage 300 x 300 x 60 (envelope, estimate)", "efem", "Al6061-T6", box(-150.0, 150.0, yr - 150.0, yr + 150.0, zf + 140.0, zf + 200.0)))
    half = D["efem_reach"] / 2
    robot = fuse([cyl(110.0, 40.0 - (zf + 200.0), 0.0, yr, zf + 200.0),
                  box(-40.0, half + 40.0, yr - 40.0, yr + 40.0, 40.0, 65.0), cyl(20.0, 5.0, half, yr, 65.0),
                  box(-40.0, half + 40.0, yr - 40.0, yr + 40.0, 70.0, 95.0), cyl(20.0, 5.0, 0.0, yr, 95.0),
                  box(-30.0, D["efem_ee"] + 120.0, yr - 50.0, yr + 50.0, 100.0, 103.0)])
    R.append(Rec("efem_robot", "Atmospheric robot Tazmo MTE-D, home pose (envelope)", "efem", "Al6061-T6", robot))
    R.append(Rec("efem_ffu", "Fan filter unit 1500 x 800 x 250 (envelope, estimate)", "efem", "SS304",
                 shell_box(-750.0, 750.0, EF_YB + 60.0, EF_YB + 860.0, EF_Z1, EF_Z1 + 250.0, 2.0)))
    return R


# ------------------------------------------------------------------------------------------------ drive cables (design table: cables)
CAB_LEG = 54.0                                             # TC frame leg that carries the terminal box (cab_tbox)


def cable_points():
    """Centre-line points of the two cables (cell frame): gland in the +x wall of the electronics box, level run to
    under the terminal box, up into its bottom. Upper hole of the insert: CAN; lower: supply."""
    import drive as DRV
    w, h = DRV.box_size()
    yg, zg = DRV.BOX_Y0 + DRV.BOX_D / 2, DRV.BOX_Z0 + h / 2
    x0 = w / 2 - DRV.BOX_WALL
    rv = D["frame_ap"] / math.cos(math.pi / len(ANG))
    c = _st(CAB_LEG, rv - SHS / 2 - 30.0, 0.0, 0.0)        # middle of the 60 mm deep box, under its bottom
    bx = x0 + 88.0
    d = V(c.x - bx, c.y - yg, 0.0)
    d.normalize()
    out = {}
    for name, s in (("can", 1.0), ("pwr", -1.0)):
        z = zg + s * D["cab_pitch"] / 2
        e = V(c.x, c.y, 0.0) - d * (s * D["cab_pitch"] / 2)
        out[name] = [V(x0 + 3.0, yg, z), V(bx, yg, z), V(e.x, e.y, z), V(e.x, e.y, -280.0)]
    return out, (x0, yg, zg)


def cable_length(pts):
    L = sum((pts[i + 1] - pts[i]).Length for i in range(len(pts) - 1))
    for i in range(1, len(pts) - 1):
        a, b = pts[i] - pts[i - 1], pts[i + 1] - pts[i]
        th = a.getAngle(b)
        L -= D["cab_bend"] * (2.0 * math.tan(th / 2) - th)
    return L


def cable_parts():
    """Gland on the electronics box, CAN and supply cables, terminal box on the frame leg (cell frame)."""
    pts, (x0, yg, zg) = cable_points()
    X = V(1, 0, 0)
    ro = D["cab_d"] / 2
    bores = [cyl(3.0, 60.0, x0 - 10.0, yg, zg + s * D["cab_pitch"] / 2, X) for s in (1.0, -1.0)]
    gland = cut(fuse([cyl(10.0, 9.0, x0 - 6.0, yg, zg, X), cyl(12.5, 28.0, x0 + 3.0, yg, zg, X)]), bores)
    rv = D["frame_ap"] / math.cos(math.pi / len(ANG))
    r1 = rv - SHS / 2                                      # inner face of the leg
    tb = cut(box(r1 - 60.0, r1, -60.0, 60.0, -300.0, -140.0), [box(r1 - 58.0, r1 - 2.0, -58.0, 58.0, -298.0, -142.0)])
    tb = cut(rotz(tb, CAB_LEG), [cyl(3.25, 2.4, p[-1].x, p[-1].y, -300.2) for p in pts.values()])
    return [Rec("cab_gland", "Cable gland M20 x 1.5, LAPP SKINTOP ST-M with DIX-M 2 x 6 insert (envelope)", "cables", "PA66", gland),
            Rec("cab_can", "CAN cable LAPP UNITRONIC BUS CAN 1 x 2 x 0.22", "cables", "Cable-CAN", fuse(_route(pts["can"], ro, D["cab_bend"]))),
            Rec("cab_pwr", "Supply cable LAPP OLFLEX CLASSIC 110 3 G 0.75", "cables", "Cable-PVC", fuse(_route(pts["pwr"], ro, D["cab_bend"]))),
            Rec("cab_tbox", "Terminal box 120 x 60 x 160 (envelope, estimate)", "cables", "Al6061-T6", tb)]


def cell_records():
    R = tc_parts() + tc_gauges() + tc_signal() + tc_support() + vacuum_lines() + gas_parts() + efem_parts() + cable_parts()
    valve = slit_valve_parts()
    pm = pm_parts()
    ll, waf = ll_parts()
    for s in ST:
        a, nm = s["angle_deg"], s["name"]
        for (pid, label, mat, shp, std) in valve:
            R.append(Rec(f"{nm}/{pid}", label, "slit_valve", mat, rotz(shp, a), station=nm, std=std))
        if s["kind"] == "PM":
            for (pid, label, grp, mat, shp, *std) in pm:
                shp = rotz(shp, a)
                if nm == "PM2" and pid == "pm_lid":
                    shp = cut(shp, gas_clamp()[2])                  # 2 x M6 for the clamp post (gas_post)
                R.append(Rec(f"{nm}/{pid}", label, grp, mat, shp, station=nm, std=std[0] if std else ""))
        else:
            for (pid, label, grp, mat, shp, *std) in ll:
                R.append(Rec(f"{nm}/{pid}", label, grp, mat, rotz(shp, a), station=nm, std=std[0] if std else ""))
            for k, w in enumerate(waf):
                R.append(Rec(f"{nm}/wafer{k + 1:02d}", "Wafer 300 mm (SEMI M1)", "ll_wafers", "Silicon", rotz(w, a), station=nm))
    return R


# ------------------------------------------------------------------------------------------------ posing
MOVING = ("upper_arm", "forearm", "wrist", "blade", "pads", "wafer")
DRIVE_MOVING = ("drive_z", "theta1", "theta2")         # below the floor, checked against the static drive


def pose_transforms(phi_deg, r_wafer, dz=0.0, elbow=+1):
    t1, t2 = design.ik_wrist(r_wafer, math.radians(phi_deg), elbow)
    L1 = D["L1"]
    ex, ey = L1 * math.cos(t1), L1 * math.sin(t1)
    rw = r_wafer - D["d_w"]
    wx, wy = rw * math.cos(math.radians(phi_deg)), rw * math.sin(math.radians(phi_deg))
    cx, cy = r_wafer * math.cos(math.radians(phi_deg)), r_wafer * math.sin(math.radians(phi_deg))
    return {"upper_arm": (math.degrees(t1), 0.0, 0.0, dz), "forearm": (math.degrees(t1 + t2), ex, ey, dz),
            "wrist": (phi_deg, wx, wy, dz), "blade": (phi_deg, wx, wy, dz), "pads": (phi_deg, wx, wy, dz),
            "wafer": (0.0, cx, cy, dz),
            "drive_z": (0.0, 0.0, 0.0, dz), "theta1": (math.degrees(t1), 0.0, 0.0, dz),
            "theta2": (math.degrees(t1 + t2), 0.0, 0.0, dz)}, (t1, t2)


def posed(shape, tr):
    ang, x, y, z = tr
    s = shape.copy()
    s.rotate(O, Z, ang)
    s.translate(V(x, y, z))
    return s
