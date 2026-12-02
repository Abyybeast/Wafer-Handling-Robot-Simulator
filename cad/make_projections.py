"""Orthographic projections of the FreeCAD model for the 2D drawings (run after build_model.py).

Run headless:  /opt/freecad/bin/freecadcmd cad/make_projections.py
Writes cad/proj/<view>.dxf (entity fragments, mm, model coordinates of the view plane) and cad/proj/views.json.

Views
  plan_section   whole cell, everything above z = 125 mm removed (inside the slit), seen from +z (robot reaching into PM2)
  elev_section   cell cut on the plane x = 0 (through PM2 and the robot axis), seen from +x
  blade_top, blade_side, upper_arm_top, upper_arm_side, upper_arm_sec, forearm_top, forearm_side, forearm_sec
"""
import json
import math
import os
import sys

import FreeCAD as App  # noqa: F401
import Part
import TechDraw
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design  # noqa: E402

D = design.D
S = {n: Part.read(os.path.join(HERE, "step", n + ".step")) for n in
     ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette", "drive", "hub",
      "upper_arm", "forearm", "wrist", "blade", "pads", "wafer")}


def rot(s, deg):
    c = s.copy(); c.rotate(V(0, 0, 0), V(0, 0, 1), deg); return c


def mv(s, x=0, y=0, z=0):
    c = s.copy(); c.translate(V(x, y, z)); return c


def posed(phi_deg, r, dz=0.0):
    t1, t2 = design.ik_wrist(r, math.radians(phi_deg))
    ex, ey = D["L1"] * math.cos(t1), D["L1"] * math.sin(t1)
    rw = r - D["d_w"]
    wx, wy = rw * math.cos(math.radians(phi_deg)), rw * math.sin(math.radians(phi_deg))
    out = [S["drive"], S["hub"], mv(rot(S["upper_arm"], math.degrees(t1)), z=dz),
           mv(rot(S["forearm"], math.degrees(t1 + t2)), ex, ey, dz)]
    out += [mv(rot(S[k], phi_deg), wx, wy, dz) for k in ("wrist", "blade", "pads")]
    out.append(mv(S["wafer"], r * math.cos(math.radians(phi_deg)), r * math.sin(math.radians(phi_deg)), dz))
    return out


def solids(shapes):
    out = []
    for s in shapes:
        out += s.Solids if s.Solids else [s]
    return out


def clip(shapes, box):
    out = []
    for s in solids(shapes):
        if s.BoundBox.intersect(box.BoundBox):
            c = s.common(box)
            if c.Volume > 1e-6:
                out.append(c)
    return Part.makeCompound(out)


def write(name, shape, direction):
    dxf = TechDraw.projectToDXF(shape, direction)
    open(os.path.join(HERE, "proj", name + ".dxf"), "w").write(dxf)
    return shape.BoundBox


views = {}
# wafers on the PM chucks and in the load-lock slot at the transfer plane
chuck_wafers = []
for s in design.stations():
    if s["kind"] == "LL":
        chuck_wafers.append(rot(mv(S["wafer"], D["r_st"], 0, 0), s["angle_deg"]))
cell = [S[k] for k in ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette")]
robot = posed(90.0, D["r_st"], D["z_stroke"])                # reaching into PM2 at Z high, wafer above the lift pins
below = Part.makeBox(4000, 4000, 1125, V(-2000, -2000, -1000))   # keeps z < 125 (inside the slit, above the wafer)
plan = clip(cell + robot + chuck_wafers, below)
bb = write("plan_section", plan, V(0, 0, 1))
views["plan_section"] = {"plane": "xy", "z_cut_mm": 125, "direction": [0, 0, 1], "bbox": [bb.XMin, bb.YMin, bb.XMax, bb.YMax]}

half = Part.makeBox(2000, 4000, 4000, V(-2000, -2000, -2000))   # keeps x < 0: section on x = 0, seen from +x
elev = clip(cell + robot + chuck_wafers, half)
bb = write("elev_section", elev, V(1, 0, 0))
views["elev_section"] = {"plane": "yz", "cut": "x = 0", "direction": [1, 0, 0], "bbox": [bb.YMin, bb.ZMin, bb.YMax, bb.ZMax]}

blade = S["blade"].fuse(S["pads"])
bb = write("blade_top", blade, V(0, 0, 1))
views["blade_top"] = {"plane": "xy", "origin": "wrist axis; wafer centre at x = d_w", "bbox": [bb.XMin, bb.YMin, bb.XMax, bb.YMax]}
bb = write("blade_side", blade, V(0, -1, 0))
views["blade_side"] = {"plane": "xz", "bbox": [bb.XMin, bb.ZMin, bb.XMax, bb.ZMax]}
for link, L in (("upper_arm", D["L1"]), ("forearm", D["L2"])):
    sh = S[link]
    bb = write(link + "_top", sh, V(0, 0, 1))
    views[link + "_top"] = {"plane": "xy", "origin": "proximal joint axis", "bbox": [bb.XMin, bb.YMin, bb.XMax, bb.YMax]}
    bb = write(link + "_side", sh, V(0, -1, 0))
    views[link + "_side"] = {"plane": "xz", "bbox": [bb.XMin, bb.ZMin, bb.XMax, bb.ZMax]}
    # section A-A at mid-length, seen along +x: the cut face of the slice x <= L/2
    cut = sh.common(Part.makeBox(L / 2 + 500, 1000, 1000, V(-500, -500, -500)))
    face = Part.makeCompound([f for f in cut.Faces if abs(f.CenterOfMass.x - L / 2) < 1e-6])
    bb = write(link + "_sec", face, V(1, 0, 0))
    views[link + "_sec"] = {"plane": "yz", "cut": f"x = {L / 2}", "bbox": [bb.YMin, bb.ZMin, bb.YMax, bb.ZMax],
                            "area_mm2": face.Area}
json.dump(views, open(os.path.join(HERE, "proj", "views.json"), "w"), indent=1)
print(json.dumps(views, indent=1))
