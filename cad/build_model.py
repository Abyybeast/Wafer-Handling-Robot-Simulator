"""FreeCAD model of the cluster-tool cell and its transfer robot, built from cad/design.py.

Run headless:  /opt/freecad/bin/freecadcmd cad/build_model.py     (FreeCAD 1.0)
Writes:
  cad/WaferRobotCell.FCStd          parametric document (assembly at the default pose)
  cad/step/*.step                   one STEP per part and the assembly
  cad/mesh/parts.json               tessellated parts for the web simulator (local frames, metres)
  cad/mass_properties.json          volume, mass, centre of mass and inertia of every part
  cad/checks.json                   interference and clearance checks over the robot's working poses
  cad/proj/*.dxf, *.svg             orthographic projections for the 2D drawings
"""
import json
import math
import os
import sys
import time

import FreeCAD as App
import Import
import MeshPart
import Part
import TechDraw
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design  # noqa: E402

D, MAT, PM = design.D, design.MATERIALS, design.PART_MATERIAL
for sub in ("step", "mesh", "proj"):
    os.makedirs(os.path.join(HERE, sub), exist_ok=True)
Z = V(0, 0, 1)
O = V(0, 0, 0)


def rot(shape, deg):
    s = shape.copy()
    s.rotate(O, Z, deg)
    return s


def move(shape, x=0, y=0, z=0):
    s = shape.copy()
    s.translate(V(x, y, z))
    return s


def sbox(r0, r1, w, z0, z1):
    """Box in a station frame: radial r0..r1, tangential +/- w/2, height z0..z1."""
    return Part.makeBox(r1 - r0, w, z1 - z0, V(r0, -w / 2, z0))


def ngon(apothem, angles_deg, z0, h):
    """Regular polygon prism whose facet normals point along angles_deg."""
    n = len(angles_deg)
    R = apothem / math.cos(math.pi / n)
    a = sorted(angles_deg)
    pts = [V(R * math.cos(math.radians(t + 180 / n)), R * math.sin(math.radians(t + 180 / n)), z0) for t in a]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.extrude(V(0, 0, h))


def link_housing(L, w, h, t, z0):
    """Closed hollow link: stadium outline between joint centres 0 and L, width w, height h, wall t."""
    def solid(length, width, height, zb):
        r = width / 2
        b = Part.makeBox(length, width, height, V(0, -r, zb))
        c0 = Part.makeCylinder(r, height, V(0, 0, zb))
        c1 = Part.makeCylinder(r, height, V(length, 0, zb))
        return b.fuse([c0, c1]).removeSplitter()
    outer = solid(L, w, h, z0)
    inner = solid(L, w - 2 * t, h - 2 * t, z0 + t)
    return outer.cut(inner)


def rounded(face, r):
    return face.makeOffset2D(-r, join=0).makeOffset2D(r, join=0)


# ------------------------------------------------------------------------------------------------ static cell
ST = design.stations()
ANG = [s["angle_deg"] for s in ST]


def transfer_chamber():
    ap, wall, h, fl = D["tc_apothem"], D["tc_wall"], D["tc_h"], D["tc_floor"]
    outer = ngon(ap + wall, ANG, -fl, h + fl)
    inner = ngon(ap, ANG, 0, h + 1)
    body = outer.cut(inner)
    for s in ST:                                                           # one port per facet
        port = sbox(ap - 5, ap + wall + 5, D["slit_w"], D["slit_z0"], D["slit_z0"] + D["slit_h"])
        body = body.cut(rot(port, s["angle_deg"]))
    return body.removeSplitter()


def slit_valve(angle):
    r0 = D["tc_apothem"] + D["tc_wall"]
    zc = D["slit_z0"] + D["slit_h"] / 2
    hous = sbox(r0, r0 + D["valve_t"], D["valve_w"], zc - D["valve_h"] / 2, zc + D["valve_h"] / 2)
    hole = sbox(r0 - 1, r0 + D["valve_t"] + 1, D["slit_w"], D["slit_z0"], D["slit_z0"] + D["slit_h"])
    return rot(hous.cut(hole), angle)


def process_module(angle):
    r0 = D["tc_apothem"] + D["tc_wall"] + D["valve_t"]
    rc = D["r_st"]
    bore_r = D["pm_d"] / 2
    r1 = rc + bore_r + 60
    body = sbox(r0, r1, D["pm_w"], D["pm_z0"], D["pm_z1"])
    bore = Part.makeCylinder(bore_r, D["pm_z1"] - D["pm_z0"] - 60, V(rc, 0, D["pm_z0"] + 40))
    throat = sbox(r0 - 1, rc, D["slit_w"], D["slit_z0"], D["slit_z0"] + D["slit_h"])
    body = body.cut(bore).cut(throat).removeSplitter()
    chuck = Part.makeCylinder(D["chuck_d"] / 2, 40, V(rc, 0, D["chuck_z1"] - 40))
    stem = Part.makeCylinder(60, D["chuck_z1"] - 40 - (D["pm_z0"] + 40), V(rc, 0, D["pm_z0"] + 40))
    chuck = chuck.fuse(stem).removeSplitter()
    pins = []
    for a in (0, 120, 240):
        x = rc + D["pin_r"] * math.cos(math.radians(a))
        y = D["pin_r"] * math.sin(math.radians(a))
        pins.append(Part.makeCylinder(D["pin_d"] / 2, D["pin_z1"] - (D["chuck_z1"] - 40), V(x, y, D["chuck_z1"] - 40)))
    pins = Part.makeCompound(pins)
    return rot(body, angle), rot(chuck, angle), rot(pins, angle)


def load_lock(angle):
    r0 = D["tc_apothem"] + D["tc_wall"] + D["valve_t"]
    r1 = r0 + D["ll_depth"]
    body = sbox(r0, r1, D["ll_w"], D["ll_z0"], D["ll_z1"])
    cav = sbox(r0 + 20, r1 - 30, D["ll_w"] - 60, D["ll_z0"] + 30, D["ll_z1"] - 30)
    throat = sbox(r0 - 1, r0 + 21, D["slit_w"], D["slit_z0"], D["slit_z0"] + D["slit_h"])
    body = body.cut(cav).cut(throat).removeSplitter()
    # cassette: two side frames with 25 slot ribs at 10 mm pitch, slot 13 at the transfer plane
    rc, R = D["r_st"], D["wafer_d"] / 2
    n, p = int(D["n_slots"]), D["slot_pitch"]
    zb = D["z_tp"] - 12 * p - 6
    parts = []
    for side in (-1, 1):
        parts.append(sbox(rc - 120, rc + 120, 12, zb, zb + n * p + 12).translated(V(0, side * (R + 14), 0)))
        for k in range(n):
            parts.append(sbox(rc - 100, rc + 100, 14, 0, 2).translated(V(0, side * (R + 1), zb + 6 + k * p - 2)))
    parts.append(sbox(rc - 120, rc + 120, 2 * R + 40, zb - 10, zb))
    cassette = Part.makeCompound(parts)
    wafers = [Part.makeCylinder(R, D["wafer_t"], V(rc, 0, zb + 6 + k * p)) for k in range(n)]
    return rot(body, angle), rot(cassette, angle), [rot(w, angle) for w in wafers]


# ------------------------------------------------------------------------------------------------ robot parts (local frames)
def robot_parts():
    """Moving parts in their own frames: upper arm (shoulder at origin, x to the elbow), forearm (elbow at origin,
    x to the wrist), end effector (wrist at origin, x toward the wafer centre at x = d_w), wafer (centre at origin)."""
    L1, L2, dw = D["L1"], D["L2"], D["d_w"]
    drive = Part.makeCylinder(D["drive_d"] / 2, D["drive_h"], V(0, 0, -D["tc_floor"] - D["drive_h"]))
    hub = Part.makeCylinder(D["hub_d"] / 2, D["hub_h"], V(0, 0, 0))
    ua = link_housing(L1, D["ua_w"], D["ua_h"], D["ua_t"], D["ua_z0"])
    riser = Part.makeCylinder(D["fa_w"] / 2, D["fa_z0"] - (D["ua_z0"] + D["ua_h"]), V(0, 0, D["ua_z0"] + D["ua_h"]))
    fa = link_housing(L2, D["fa_w"], D["fa_h"], D["fa_t"], D["fa_z0"]).fuse(riser).removeSplitter()
    z_bl = D["z_tp"] - D["pad_h"] - D["bl_t"]
    wrist = Part.makeCylinder(D["wr_d"] / 2, z_bl - (D["fa_z0"] + D["fa_h"]), V(0, 0, D["fa_z0"] + D["fa_h"]))
    # blade outline in the wafer-centre frame, then shifted so the wrist is at the origin
    x0, x1, xt = D["bl_x0"], D["bl_x1"], D["bl_xt"]
    yo, yi = D["bl_w"] / 2, D["bl_gap"] / 2
    pts = [(x0, -yo), (xt, -yo), (xt, -yi), (x1, -yi), (x1, yi), (xt, yi), (xt, yo), (x0, yo)]
    pts = [V(x + dw, y, z_bl) for (x, y) in pts]
    face = rounded(Part.Face(Part.makePolygon(pts + [pts[0]])), 6.0)
    blade = face.extrude(V(0, 0, D["bl_t"]))
    pads = []
    for a in (180, 60, -60):
        x = dw + D["r_pad"] * math.cos(math.radians(a))
        y = D["r_pad"] * math.sin(math.radians(a))
        pads.append(Part.makeCylinder(D["pad_d"] / 2, D["pad_h"], V(x, y, z_bl + D["bl_t"])))
    pads = Part.makeCompound(pads)
    wafer = Part.makeCylinder(D["wafer_d"] / 2, D["wafer_t"], V(0, 0, D["z_tp"]))
    return {"drive": drive, "hub": hub, "upper_arm": ua, "forearm": fa, "wrist": wrist, "blade": blade, "pads": pads, "wafer": wafer}


def pose_robot(parts, phi_deg, r_wafer, dz=0.0, elbow=+1, with_wafer=True):
    """Place the moving parts for a wafer centre at (r_wafer, phi) and Z offset dz."""
    t1, t2 = design.ik_wrist(r_wafer, math.radians(phi_deg), elbow)
    L1 = D["L1"]
    ex, ey = L1 * math.cos(t1), L1 * math.sin(t1)
    rw = r_wafer - D["d_w"]
    wx, wy = rw * math.cos(math.radians(phi_deg)), rw * math.sin(math.radians(phi_deg))
    out = {"drive": parts["drive"], "hub": parts["hub"]}
    out["upper_arm"] = move(rot(parts["upper_arm"], math.degrees(t1)), z=dz)
    out["forearm"] = move(rot(parts["forearm"], math.degrees(t1 + t2)), ex, ey, dz)
    for k in ("wrist", "blade", "pads"):
        out[k] = move(rot(parts[k], phi_deg), wx, wy, dz)
    if with_wafer:
        cx, cy = r_wafer * math.cos(math.radians(phi_deg)), r_wafer * math.sin(math.radians(phi_deg))
        out["wafer"] = move(parts["wafer"], cx, cy, dz)
    return out, (t1, t2)


# ------------------------------------------------------------------------------------------------ build
t_start = time.time()
static = {"transfer_chamber": transfer_chamber()}
valves, pm_bodies, pm_chucks, pm_pins, ll_bodies, ll_cass, ll_wafers = [], [], [], [], [], [], []
for s in ST:
    valves.append(slit_valve(s["angle_deg"]))
    if s["kind"] == "PM":
        b, c, p = process_module(s["angle_deg"])
        pm_bodies.append(b); pm_chucks.append(c); pm_pins.append(p)
    else:
        b, c, w = load_lock(s["angle_deg"])
        ll_bodies.append(b); ll_cass.append(c); ll_wafers += w
static["slit_valve"] = Part.makeCompound(valves)
static["pm_body"] = Part.makeCompound(pm_bodies)
static["pm_chuck"] = Part.makeCompound(pm_chucks)
static["pm_pins"] = Part.makeCompound(pm_pins)
static["ll_body"] = Part.makeCompound(ll_bodies)
static["ll_cassette"] = Part.makeCompound(ll_cass)
static["ll_wafers"] = Part.makeCompound(ll_wafers)
local = robot_parts()
default_phi = ST[2]["angle_deg"]                       # PM1, half extended: a readable default pose
posed, (t1, t2) = pose_robot(local, default_phi, 0.5 * (D["r_ret"] + D["r_st"]))

doc = App.newDocument("WaferRobotCell")
groups = {"Cell": doc.addObject("App::DocumentObjectGroup", "Cell"), "Robot": doc.addObject("App::DocumentObjectGroup", "Robot")}
objs = {}
for name, shp in list(static.items()) + list(posed.items()):
    o = doc.addObject("Part::Feature", name)
    o.Shape = shp
    mat = PM.get(name, "Silicon" if "wafer" in name else "Al6061-T6")
    o.addProperty("App::PropertyString", "Material", "Engineering").Material = mat
    o.addProperty("App::PropertyString", "MaterialSource", "Engineering").MaterialSource = MAT[mat]["source"]
    (groups["Robot"] if name in posed else groups["Cell"]).addObject(o)
    objs[name] = o
sheet = doc.addObject("Spreadsheet::Sheet", "DesignTable")
for i, r in enumerate(design.table_rows(), start=1):
    sheet.set(f"A{i}", r["key"]); sheet.set(f"B{i}", str(r["value"])); sheet.set(f"C{i}", r["unit"]); sheet.set(f"D{i}", "'" + r["source"])
doc.recompute()
doc.saveAs(os.path.join(HERE, "WaferRobotCell.FCStd"))

# STEP: every part (robot in local frames) and the assembly
for name, shp in list(static.items()) + [(k, v) for k, v in local.items()]:
    shp.exportStep(os.path.join(HERE, "step", name + ".step"))
Import.export(list(objs.values()), os.path.join(HERE, "step", "assembly.step"))

# mass properties
mp = {}
for name, shp in list(local.items()) + [(k, v) for k, v in static.items() if k not in ("ll_wafers",)]:
    mat = PM.get(name, "Al6061-T6")
    rho = MAT[mat]["rho"] * 1e-9                                  # kg/mm^3
    solids = shp.Solids
    vol = sum(s.Volume for s in solids)
    com = V(0, 0, 0)
    for s in solids:
        com += s.CenterOfMass * s.Volume
    com = com * (1.0 / vol)
    # inertia about the centre of mass (kg m^2), parallel axis per solid
    I = [[0.0] * 3 for _ in range(3)]
    for s in solids:
        Ms = s.MatrixOfInertia
        c = s.CenterOfMass - com
        d = [c.x, c.y, c.z]
        A = [[Ms.A11, Ms.A12, Ms.A13], [Ms.A21, Ms.A22, Ms.A23], [Ms.A31, Ms.A32, Ms.A33]]
        for i in range(3):
            for j in range(3):
                shift = s.Volume * ((d[0] ** 2 + d[1] ** 2 + d[2] ** 2) * (i == j) - d[i] * d[j])
                I[i][j] += (A[i][j] + shift) * rho * 1e-6
    mp[name] = {"material": mat, "volume_cm3": vol / 1000, "mass_kg": vol * rho, "com_mm": [com.x, com.y, com.z],
                "inertia_com_kg_m2": I, "Izz_about_origin_kg_m2": I[2][2] + vol * rho * (com.x ** 2 + com.y ** 2) * 1e-6}
mp["_frames"] = "robot parts in local frames: upper_arm origin at the shoulder, forearm at the elbow, wrist/blade/pads at the wrist (x toward the wafer), wafer at its centre"
with open(os.path.join(HERE, "mass_properties.json"), "w") as fh:
    json.dump(mp, fh, indent=1)

# tessellated meshes for the web page (metres, local frames for moving parts)
def tess(shp, lin=0.6, ang=0.35):
    m = MeshPart.meshFromShape(Shape=shp, LinearDeflection=lin, AngularDeflection=ang, Relative=False)
    pts = [round(c * 1e-3, 6) for p in m.Points for c in (p.x, p.y, p.z)]
    tri = [i for f in m.Facets for i in f.PointIndices]
    return {"v": pts, "f": tri, "n_tri": len(tri) // 3}
meshes = {}
for name in ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette"):
    meshes[name] = dict(tess(static[name], lin=1.0), material=PM[name], color=MAT[PM[name]]["color"], moving=False)
for name in ("drive", "hub", "upper_arm", "forearm", "wrist", "blade", "pads"):
    meshes[name] = dict(tess(local[name]), material=PM[name], color=MAT[PM[name]]["color"], moving=name not in ("drive", "hub"))
meshes["wafer"] = dict(tess(Part.makeCylinder(D["wafer_d"] / 2, D["wafer_t"]), ang=0.2), material="Silicon", color=MAT["Silicon"]["color"], moving=True)
meshes["_meta"] = {"units": "m", "z_tp_m": D["z_tp"] * 1e-3, "L1_m": D["L1"] * 1e-3, "L2_m": D["L2"] * 1e-3, "d_w_m": D["d_w"] * 1e-3,
                   "ll_slot_z_m": [(D["z_tp"] - 12 * D["slot_pitch"] + k * D["slot_pitch"]) * 1e-3 for k in range(int(D["n_slots"]))]}
with open(os.path.join(HERE, "mesh", "parts.json"), "w") as fh:
    json.dump(meshes, fh, separators=(",", ":"))

# ------------------------------------------------------------------------------------------------ checks
env = Part.makeCompound([static["transfer_chamber"], static["slit_valve"], static["pm_body"], static["pm_chuck"],
                         static["pm_pins"], static["ll_body"], static["ll_cassette"]])
env_tc = Part.makeCompound([static["transfer_chamber"]])


def interference(a, b):
    v = 0.0
    for sa in a.Solids:
        for sb in b.Solids:
            if sa.BoundBox.intersect(sb.BoundBox):
                c = sa.common(sb)
                v += c.Volume
    return v


checks = {"poses": [], "summary": {}}
moving_names = ("upper_arm", "forearm", "wrist", "blade", "pads", "wafer")
worst = 0.0
n = 0
# (a) retracted, full rotation, Z low and high
for phi in range(0, 360, 10):
    for dz in (0.0, D["z_stroke"]):
        pr, _ = pose_robot(local, phi, D["r_ret"], dz)
        rob = Part.makeCompound([pr[k] for k in moving_names])
        vi = interference(rob, env)
        n += 1; worst = max(worst, vi)
        if vi > 1e-3:
            checks["poses"].append({"case": "rotate retracted", "phi": phi, "dz": dz, "interference_mm3": vi})
# (b) extension into every station, approach (no wafer, Z low) and leave (wafer, Z high)
min_clear = {}
for s in ST:
    for r in [D["r_ret"] + k * 40 for k in range(13)] + [D["r_st"]]:
        for dz, ww in ((0.0, False), (D["z_stroke"], True)):
            pr, _ = pose_robot(local, s["angle_deg"], r, dz, with_wafer=ww)
            rob = Part.makeCompound([pr[k] for k in moving_names if k in pr])
            vi = interference(rob, env)
            n += 1; worst = max(worst, vi)
            if vi > 1e-3:
                checks["poses"].append({"case": "extend", "station": s["name"], "r": r, "dz": dz, "wafer": ww, "interference_mm3": vi})
    # slit clearance at full extension, wafer on blade at Z high and blade empty at Z low
    pr_hi, _ = pose_robot(local, s["angle_deg"], D["r_st"], D["z_stroke"])
    pr_lo, _ = pose_robot(local, s["angle_deg"], D["r_st"], 0.0, with_wafer=False)
    vs = static["slit_valve"]
    min_clear[s["name"]] = {
        "wafer_to_valve_mm": pr_hi["wafer"].distToShape(vs)[0],
        "forearm_to_valve_mm": min(pr_lo["forearm"].distToShape(vs)[0], pr_hi["forearm"].distToShape(vs)[0]),
        "blade_to_pins_mm": pr_lo["blade"].distToShape(static["pm_pins"])[0] if s["kind"] == "PM" else None,
    }
# (c) envelope while rotating retracted, distance to the TC wall
pr, _ = pose_robot(local, 0, D["r_ret"], D["z_stroke"])
env_clear = min(Part.makeCompound([pr[k] for k in moving_names]).distToShape(rot(env_tc, a))[0] for a in range(0, 72, 6))
checks["summary"] = {"poses_checked": n, "poses_with_interference": len(checks["poses"]), "max_interference_mm3": worst,
                     "slit_and_pin_clearance": min_clear, "rotation_clearance_to_tc_wall_mm": env_clear,
                     "l_derivation": design.l_derivation(), "elapsed_s": round(time.time() - t_start, 1)}
with open(os.path.join(HERE, "checks.json"), "w") as fh:
    json.dump(checks, fh, indent=1)

# ------------------------------------------------------------------------------------------------ projections for drawings
def proj(shape, name, direction=V(0, 0, 1)):
    try:
        open(os.path.join(HERE, "proj", name + ".svg"), "w").write(TechDraw.projectToSVG(shape, direction))
        open(os.path.join(HERE, "proj", name + ".dxf"), "w").write(TechDraw.projectToDXF(shape, direction))
    except Exception as e:  # noqa: BLE001
        print("projection failed", name, e)


layout = Part.makeCompound([static["transfer_chamber"], static["slit_valve"], static["pm_body"], static["pm_chuck"],
                            static["ll_body"], static["ll_cassette"]] + [posed[k] for k in ("hub", "upper_arm", "forearm", "wrist", "blade", "pads", "wafer")])
proj(layout, "layout_top")
proj(layout, "layout_front", V(0, -1, 0))
proj(local["blade"].fuse(local["pads"]), "blade_top")
proj(local["blade"].fuse(local["pads"]), "blade_side", V(0, -1, 0))
proj(local["upper_arm"], "upper_arm_top"); proj(local["upper_arm"], "upper_arm_side", V(0, -1, 0))
proj(local["forearm"], "forearm_top"); proj(local["forearm"], "forearm_side", V(0, -1, 0))

print(json.dumps({"default_pose_theta_deg": [math.degrees(t1), math.degrees(t2)], **checks["summary"]}, indent=1, default=str))
print("masses kg:", {k: round(v["mass_kg"], 4) for k, v in mp.items() if not k.startswith("_")})
print("triangles:", {k: v["n_tri"] for k, v in meshes.items() if not k.startswith("_")})
