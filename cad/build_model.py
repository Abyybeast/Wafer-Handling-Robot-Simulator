"""FreeCAD model of the cluster-tool cell and its transfer robot, version 2 (geometry in cad/geometry.py).

Run headless:  /opt/freecad/bin/freecadcmd -c "exec(open('cad/build_model.py').read())"     (FreeCAD 1.0)
Writes:
  cad/WaferRobotCell.FCStd     document: Robot (App::Part links driven by the Pose spreadsheet), Cell (chambers,
                               valves, stations), DesignTable; colours per material: run cad/style_model.py next
  cad/step/assembly.step       whole cell at the default pose
  cad/step/<group>.step        mesh/mass groups (robot groups in their local frames)
  cad/step/parts/<id>.step     machined robot parts in their own frames
  cad/step/fe/<link>.step      single solids for the FE studies (housing + cover fused, blade without chamfers)
  cad/mesh/parts.json          tessellated groups for the web page (metres), split by material
  cad/mesh/console.npz         every part of the BOM, finer, for the host console's 3D view (metres)
  cad/mass_properties.json     mass, centre of mass and inertia per group, with the parts in each group
  cad/bom.json                 parts list (quantity, designation, standard, material) per group
  cad/features.json            holes and threads per machined part, for the drawings
  cad/checks.json              shape validity, assembly fit at the default pose, interference over 212 working
                               poses (chambers, valves, chucks, pins, cassettes and the wafers in them), clearances
"""
import json
import math
import re
import os
import sys
import time

import FreeCAD as App
import Import
import MeshPart
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "cad")
sys.path.insert(0, HERE)
import design  # noqa: E402
import geometry as G  # noqa: E402
import drive  # noqa: E402

D, MAT = design.D, design.MATERIALS
for sub in ("step", "step/parts", "step/fe", "mesh"):
    os.makedirs(os.path.join(HERE, sub), exist_ok=True)
t_start = time.time()

robot = G.robot_records()
cell = G.cell_records()
ALL = robot + cell
print(f"built {len(robot)} robot and {len(cell)} cell parts in {time.time() - t_start:.1f} s")

validity = {}
for r in ALL:
    ok = r.shape.isValid()
    if not ok:
        fixed = r.shape.copy()
        fixed.fix(1e-7, 1e-7, 1e-7)
        if fixed.isValid():
            r.shape = fixed
            ok = True
    validity[r.id] = ok
print("invalid shapes:", [k for k, v in validity.items() if not v])

STATIC_GROUPS = ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette", "support", "pumps", "gas", "efem", "cables", "sig_cables")
ROBOT_GROUPS = ("drive", "bellows", "drive_z", "theta1", "theta2", "hub", "upper_arm", "forearm", "wrist", "blade", "pads", "wafer")
default_phi = G.ST[2]["angle_deg"]                       # PM1, half extended: a readable default pose
TR, (t1, t2) = G.pose_transforms(default_phi, 0.5 * (D["r_ret"] + D["r_st"]))


def world(r, tr=TR):
    return G.posed(r.shape, tr[r.group]) if r.group in tr else r.shape


# ------------------------------------------------------------------------------------------------ FreeCAD document
doc = App.newDocument("WaferRobotCell")
doc.CreatedBy = doc.LastModifiedBy = design.AUTHOR
pose = doc.addObject("Spreadsheet::Sheet", "Pose")
pose_rows = [("th_1", math.degrees(t1), "deg, upper arm angle (theta 1)"), ("th_2", math.degrees(t2), "deg, elbow angle (theta 2)"),
             ("L_1", D["L1"], "mm"), ("L_2", D["L2"], "mm"), ("d_w", D["d_w"], "mm, wrist to wafer centre"),
             ("z_lift", 0.0, "mm, Z stroke 0..10")]
for i, (alias, val, note) in enumerate(pose_rows, start=1):
    pose.set(f"A{i}", alias)
    pose.set(f"B{i}", f"{val:.6f}")
    pose.setAlias(f"B{i}", alias)
    pose.set(f"C{i}", "'" + note)
pose.set("A8", "'Set th_1 and th_2 (e.g. from design.ik_wrist) and recompute: links, wrist and wafer follow.")
sheet = doc.addObject("Spreadsheet::Sheet", "DesignTable")
for i, r in enumerate(design.table_rows(), start=1):
    sheet.set(f"A{i}", r["key"]); sheet.set(f"B{i}", "'" + str(r["value"])); sheet.set(f"C{i}", r["unit"]); sheet.set(f"D{i}", "'" + r["source"])

robot_part = doc.addObject("App::Part", "Robot")
cont = {}
for name, label in (("Drive", "Drive housing, bellows, Z axis and cap (static)"), ("ZCarriage", "Z carriage: seals, bearings, stators, readheads (z_lift)"),
                    ("Theta1", "Theta-1 shaft, rotor and encoder ring (theta 1, z_lift)"), ("Theta2", "Theta-2 shaft, rotor and encoder ring (theta 1 + theta 2, z_lift)"),
                    ("Link1", "Upper arm (theta 1)"), ("Link2", "Forearm (theta 1 + theta 2)"),
                    ("Wrist", "Wrist and end effector (phi = theta 1 + theta 2 / 2)"), ("WaferOnBlade", "Wafer on the blade")):
    c = doc.addObject("App::Part", name)
    c.Label = label
    robot_part.addObject(c)
    cont[name] = c
E1 = "Pose.L_1 * cos(Pose.th_1 * 1 deg)"
F1 = "Pose.L_1 * sin(Pose.th_1 * 1 deg)"
E2 = "Pose.L_2 * cos((Pose.th_1 + Pose.th_2) * 1 deg)"
F2 = "Pose.L_2 * sin((Pose.th_1 + Pose.th_2) * 1 deg)"
PHI = "(Pose.th_1 + Pose.th_2 / 2) * 1 deg"
cont["ZCarriage"].setExpression(".Placement.Base.z", "Pose.z_lift")
cont["Theta1"].setExpression("Placement.Rotation.Angle", "Pose.th_1 * 1 deg")
cont["Theta1"].setExpression(".Placement.Base.z", "Pose.z_lift")
cont["Theta2"].setExpression("Placement.Rotation.Angle", "(Pose.th_1 + Pose.th_2) * 1 deg")
cont["Theta2"].setExpression(".Placement.Base.z", "Pose.z_lift")
cont["Link1"].setExpression("Placement.Rotation.Angle", "Pose.th_1 * 1 deg")
cont["Link1"].setExpression(".Placement.Base.z", "Pose.z_lift")
cont["Link2"].setExpression("Placement.Rotation.Angle", "(Pose.th_1 + Pose.th_2) * 1 deg")
cont["Link2"].setExpression(".Placement.Base.x", E1)
cont["Link2"].setExpression(".Placement.Base.y", F1)
cont["Link2"].setExpression(".Placement.Base.z", "Pose.z_lift")
cont["Wrist"].setExpression("Placement.Rotation.Angle", PHI)
cont["Wrist"].setExpression(".Placement.Base.x", f"{E1} + {E2}")
cont["Wrist"].setExpression(".Placement.Base.y", f"{F1} + {F2}")
cont["Wrist"].setExpression(".Placement.Base.z", "Pose.z_lift")
cont["WaferOnBlade"].setExpression(".Placement.Base.x", f"{E1} + {E2} + Pose.d_w * cos({PHI})")
cont["WaferOnBlade"].setExpression(".Placement.Base.y", f"{F1} + {F2} + Pose.d_w * sin({PHI})")
cont["WaferOnBlade"].setExpression(".Placement.Base.z", "Pose.z_lift")
GROUP_CONT = {"drive": "Drive", "bellows": "Drive", "hub": "Drive", "drive_z": "ZCarriage", "theta1": "Theta1", "theta2": "Theta2",
              "upper_arm": "Link1", "forearm": "Link2", "wrist": "Wrist", "blade": "Wrist", "pads": "Wrist", "wafer": "WaferOnBlade"}

cell_part = doc.addObject("App::Part", "Cell")
sub = {}


def subgroup(key, label):
    if key not in sub:
        g = doc.addObject("App::DocumentObjectGroup", key.replace("-", "_"))
        g.Label = label
        cell_part.addObject(g)
        sub[key] = g
    return sub[key]


names = set()
objs = {}
for r in ALL:
    nm = "".join(ch if ch.isalnum() else "_" for ch in r.id)
    while nm in names:
        nm += "_"
    names.add(nm)
    o = doc.addObject("Part::Feature", nm)
    o.Label = (f"{r.station} " if r.station else "") + r.label
    o.Shape = r.shape
    o.addProperty("App::PropertyString", "Material", "Engineering").Material = r.material
    o.addProperty("App::PropertyString", "MaterialSource", "Engineering").MaterialSource = MAT[r.material]["source"]
    o.addProperty("App::PropertyString", "Standard", "Engineering").Standard = r.std
    o.addProperty("App::PropertyString", "SimGroup", "Engineering").SimGroup = r.group
    if r.group in GROUP_CONT:
        cont[GROUP_CONT[r.group]].addObject(o)
    elif r.group == "support":
        subgroup("Support", "Support frame, stands and levelling feet").addObject(o)
    elif r.group == "pumps":
        subgroup("Pumps", "Pumps, valves, gauges (envelopes) and fore-vacuum / roughing lines").addObject(o)
    elif r.group == "gas" and not r.station:
        subgroup("Gas", "Gas box and process gas lines").addObject(o)
    elif r.group == "cables":
        subgroup("Cables", "Drive supply and CAN cables, gland, terminal box").addObject(o)
    elif r.group == "sig_cables":
        subgroup("SignalCables", "Gauge and valve cables, junction boxes").addObject(o)
    elif r.group == "efem":
        subgroup("EFEM", "Equipment front end module: enclosure, load ports, FOUPs, track robot").addObject(o)
    elif r.station:
        subgroup(r.station, f"Station {r.station}").addObject(o)
    else:
        subgroup("TransferChamber", "Transfer chamber").addObject(o)
    objs[r.id] = o
doc.recompute()
fcstd = os.path.join(HERE, "WaferRobotCell.FCStd")
doc.saveAs(fcstd)

# colours, transparency and visibility: cad/style_model.py (FreeCAD GUI), run after this script

# ------------------------------------------------------------------------------------------------ STEP
App.ParamGet("User parameter:BaseApp/Preferences/Mod/Part/STEP").SetString("Author", design.AUTHOR)   # read by Import.export
STEP_AUTHOR = re.compile(r"(FILE_NAME\('[^']*','[^']*',\(\s*)'[^']*'")


def step_author(path):
    """Shape.exportStep writes the author 'FreeCAD' whatever the preference: put design.AUTHOR in the FILE_NAME header."""
    with open(path, encoding="utf-8", newline="") as fh:
        txt = fh.read()
    head, sep, rest = txt.partition("ENDSEC;")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(STEP_AUTHOR.sub(lambda m: m.group(1) + "'" + design.AUTHOR + "'", head, count=1) + sep + rest)


Import.export([robot_part, cell_part], os.path.join(HERE, "step", "assembly.step"))
groups = {}
for r in ALL:
    groups.setdefault(r.group, []).append(r)
for g, rs in groups.items():
    if g == "ll_wafers":
        continue
    Part.makeCompound([r.shape for r in rs]).exportStep(os.path.join(HERE, "step", g + ".step"))
PART_STEP = ("ua_housing", "ua_cover", "fa_housing", "fa_cover", "wrist_hub", "clamp", "blade", "pad1", "post", "P1", "P2", "P3", "P4",
             "band1", "band2", "hub", "shaft1", "shaft2", "tc_body", "tc_lid", "wafer") + drive.DRAWN
for r in ALL:
    if r.id in PART_STEP:
        r.shape.exportStep(os.path.join(HERE, "step", "parts", r.id + ".step"))
for r in cell:
    if r.station == G.ST[0]["name"] and r.id.split("/")[1] in ("valve_body", "ll_chamber", "ll_cassette"):
        G.rotz(r.shape, -G.ST[0]["angle_deg"]).exportStep(os.path.join(HERE, "step", "parts", r.id.split("/")[1] + ".step"))
    if r.station == G.ST[2]["name"] and r.id.split("/")[1] in ("pm_chamber", "pm_base", "pm_puck"):
        G.rotz(r.shape, -G.ST[2]["angle_deg"]).exportStep(os.path.join(HERE, "step", "parts", r.id.split("/")[1] + ".step"))
REC = {r.id: r for r in robot}
FE = {"upper_arm": REC["ua_housing"].shape.fuse(REC["ua_cover"].shape).removeSplitter(),
      "forearm": REC["fa_housing"].shape.fuse(REC["fa_cover"].shape).removeSplitter(),
      "wrist": REC["wrist_hub"].shape, "blade": G.blade(chamfer=False, pockets=False)}
fe_info = {}
for k, s in FE.items():
    s.exportStep(os.path.join(HERE, "step", "fe", k + ".step"))
    fe_info[k] = {"solids": len(s.Solids), "volume_mm3": s.Volume}
for dp, _, fs in os.walk(os.path.join(HERE, "step")):
    for f_ in fs:
        if f_.endswith(".step"):
            step_author(os.path.join(dp, f_))
print("FE solids:", fe_info)

# ------------------------------------------------------------------------------------------------ mass properties
def mass_props(recs, frame_note=""):
    tot_m, com, comps = 0.0, V(0, 0, 0), []
    sol = []
    for r in recs:
        rho = MAT[r.material]["rho"] * 1e-9                         # kg/mm^3
        cat = drive.MASS.get(r.id, G.CAT_MASS.get(r.id.split("/")[-1]))
        if cat is not None:                                          # purchased parts: catalogue mass, solid as drawn
            rho = cat / (r.shape.Volume * 1e-9) * 1e-9
        m_r = 0.0
        for s in r.shape.Solids:
            m = s.Volume * rho
            sol.append((s, rho, m))
            com += s.CenterOfMass * m
            tot_m += m
            m_r += m
        comps.append({"id": r.id, "label": r.label, "material": r.material, "mass_kg": round(m_r, 6)})
    com = com * (1.0 / tot_m)
    I = [[0.0] * 3 for _ in range(3)]
    for s, rho, m in sol:
        M = s.MatrixOfInertia
        c = s.CenterOfMass - com
        d = [c.x, c.y, c.z]
        A = [[M.A11, M.A12, M.A13], [M.A21, M.A22, M.A23], [M.A31, M.A32, M.A33]]
        for i in range(3):
            for j in range(3):
                I[i][j] += (A[i][j] * rho + m * ((d[0] ** 2 + d[1] ** 2 + d[2] ** 2) * (i == j) - d[i] * d[j])) * 1e-6
    mats = {}
    for c in comps:
        mats[c["material"]] = mats.get(c["material"], 0.0) + c["mass_kg"]
    return {"material": max(mats, key=mats.get), "mass_by_material_kg": {k: round(v, 6) for k, v in mats.items()},
            "volume_cm3": sum(s.Volume for s, _, _ in sol) / 1000, "mass_kg": tot_m, "com_mm": [com.x, com.y, com.z],
            "inertia_com_kg_m2": I, "Izz_about_origin_kg_m2": I[2][2] + tot_m * (com.x ** 2 + com.y ** 2) * 1e-6,
            "components": comps}


mp = {}
for g in ROBOT_GROUPS + STATIC_GROUPS:
    mp[g] = mass_props(groups[g])
for k, s in FE.items():
    mat = "Alumina-99.5" if k == "blade" else "Al6061-T6"
    mp[k]["fe_solid_mass_kg"] = s.Volume * MAT[mat]["rho"] * 1e-9
mp["_frames"] = ("robot groups in local frames: upper_arm origin at the shoulder, forearm at the elbow, wrist/blade/pads at the "
                 "wrist (x toward the wafer), wafer at its centre; z absolute. fe_solid_mass_kg: the part of the group meshed in the FE "
                 "study (the rest is lumped at the joints)")
with open(os.path.join(HERE, "mass_properties.json"), "w") as fh:
    json.dump(mp, fh, indent=1)

# ------------------------------------------------------------------------------------------------ parts list and features
bom = {}
for r in ALL:
    if r.group == "ll_wafers":
        continue
    key = (r.group, r.label, r.std, r.material)
    bom[key] = bom.get(key, 0) + 1
bom_list = [{"group": g, "designation": l, "standard": s, "material": m, "qty": q} for (g, l, s, m), q in sorted(bom.items())]
with open(os.path.join(HERE, "bom.json"), "w") as fh:
    json.dump(bom_list, fh, indent=1)
with open(os.path.join(HERE, "features.json"), "w") as fh:
    json.dump(G.FEATURES, fh, indent=1)

# ------------------------------------------------------------------------------------------------ web meshes
exec(open(os.path.join(HERE, "export_web_mesh.py")).read())        # writes mesh/parts.json from ALL
meshes = json.load(open(os.path.join(HERE, "mesh", "parts.json")))
exec(open(os.path.join(HERE, "export_console_mesh.py")).read())    # writes mesh/console.npz (every part) from ALL

# ------------------------------------------------------------------------------------------------ checks
FASTENER = ("ISO 4762", "ISO 10642", "DIN 580")


def solids_of(recs, tr=None):
    out = []
    for r in recs:
        shp = G.posed(r.shape, tr[r.group]) if (tr and r.group in tr) else r.shape
        for s in shp.Solids:
            out.append((r, s, s.BoundBox))
    return out


def overlap(a, b, tol=0.0):
    return a.intersect(b) if tol == 0 else a.intersect(App.BoundBox(b.XMin - tol, b.YMin - tol, b.ZMin - tol, b.XMax + tol, b.YMax + tol, b.ZMax + tol))


# (1) assembly fit at the default pose: every pair of solids whose boxes overlap
t_fit = time.time()
world_sol = solids_of(ALL, TR)
fit = {"pairs_tested": 0, "thread_engagement": 0, "interference": []}
n = len(world_sol)
for i in range(n):
    ri, si, bi = world_sol[i]
    for j in range(i + 1, n):
        rj, sj, bj = world_sol[j]
        if ri.id == rj.id or not bi.intersect(bj):
            continue
        fit["pairs_tested"] += 1
        v = si.common(sj).Volume
        if v > 1e-3:
            if any(f in ri.std for f in FASTENER) or any(f in rj.std for f in FASTENER):
                fit["thread_engagement"] += 1
            else:
                fit["interference"].append({"a": ri.id, "b": rj.id, "volume_mm3": round(v, 4)})
fit["elapsed_s"] = round(time.time() - t_fit, 1)
print("assembly fit:", {k: (v if not isinstance(v, list) else len(v)) for k, v in fit.items()})

# (2) motion: robot against the cell over the working poses
static_sol = solids_of([r for r in cell if r.group != "ll_wafers"])
ll_wafer = {s["name"]: [r for r in cell if r.group == "ll_wafers" and r.station == s["name"]] for s in G.ST if s["kind"] == "LL"}
pin_wafers = []
for s in G.ST:
    if s["kind"] == "PM":
        w = G.mv(G.wafer(), D["r_st"], 0, D["pin_z1"])
        pin_wafers.append(G.rotz(w, s["angle_deg"]))
moving_recs = [r for r in robot if r.group in G.MOVING]


def robot_world(tr, with_wafer=True):
    return [(r, G.posed(r.shape, tr[r.group])) for r in moving_recs if with_wafer or r.group != "wafer"]


def interference(rob, env):
    hits, vol = [], 0.0
    for r, shp in rob:
        for s in shp.Solids:
            bb = s.BoundBox
            for (re, se, be) in env:
                if bb.intersect(be):
                    v = s.common(se).Volume
                    if v > 1e-3:
                        vol += v
                        hits.append(f"{r.id} x {re.id if hasattr(re, 'id') else re}")
    return vol, hits


class _W:
    def __init__(self, id_):
        self.id = id_


poses, worst, n_pose = [], 0.0, 0
for phi in range(0, 360, 10):
    for dz in (0.0, D["z_stroke"]):
        tr, _ = G.pose_transforms(phi, D["r_ret"], dz)
        vi, hits = interference(robot_world(tr), static_sol)
        n_pose += 1
        worst = max(worst, vi)
        if vi > 1e-3:
            poses.append({"case": "rotate retracted", "phi": phi, "dz": dz, "interference_mm3": vi, "hits": hits[:6]})
clear = {}
for s in G.ST:
    extra_lo, extra_hi = [], []
    if s["kind"] == "PM":
        extra_lo = [(_W("wafer on the lift pins"), w, w.BoundBox) for w in pin_wafers]
    else:
        ws = ll_wafer[s["name"]]
        extra_lo = solids_of(ws)
        extra_hi = solids_of([w for w in ws if not w.id.endswith("wafer13")])
    for r in [D["r_ret"] + k * 40 for k in range(13)] + [D["r_st"]]:
        for dz, ww, extra in ((0.0, False, extra_lo), (D["z_stroke"], True, extra_hi)):
            tr, _ = G.pose_transforms(s["angle_deg"], r, dz)
            vi, hits = interference(robot_world(tr, ww), static_sol + extra)
            n_pose += 1
            worst = max(worst, vi)
            if vi > 1e-3:
                poses.append({"case": "extend", "station": s["name"], "r": r, "dz": dz, "wafer": ww, "interference_mm3": vi, "hits": hits[:6]})
    tr_hi, _ = G.pose_transforms(s["angle_deg"], D["r_st"], D["z_stroke"])
    tr_lo, _ = G.pose_transforms(s["angle_deg"], D["r_st"], 0.0)
    W_hi = dict(robot_world(tr_hi))
    W_lo = dict(robot_world(tr_lo, False))
    by = {}
    for r, shp in list(W_hi.items()):
        by.setdefault(("hi", r.group), []).append(shp)
    for r, shp in list(W_lo.items()):
        by.setdefault(("lo", r.group), []).append(shp)
    comp = {k: Part.makeCompound(v) for k, v in by.items()}
    valve = Part.makeCompound([r.shape for r in cell if r.station == s["name"] and r.group == "slit_valve"])
    tcw = Part.makeCompound([r.shape for r in cell if r.id == "tc_body"])
    c = {"wafer_to_valve_mm": comp[("hi", "wafer")].distToShape(valve)[0],
         "forearm_to_valve_mm": min(comp[("lo", "forearm")].distToShape(valve)[0], comp[("hi", "forearm")].distToShape(valve)[0]),
         "forearm_to_tc_wall_mm": min(comp[("lo", "forearm")].distToShape(tcw)[0], comp[("hi", "forearm")].distToShape(tcw)[0]),
         "wrist_group_to_valve_mm": comp[("hi", "wrist")].distToShape(valve)[0]}
    body = Part.makeCompound([r.shape for r in cell if r.station == s["name"] and r.id.split("/")[-1] in ("pm_chamber", "ll_chamber")])
    c["wrist_group_to_chamber_mm"] = min(comp[("hi", "wrist")].distToShape(body)[0], comp[("lo", "wrist")].distToShape(body)[0])
    c["blade_to_chamber_mm"] = min(comp[("hi", "blade")].distToShape(body)[0], comp[("lo", "blade")].distToShape(body)[0])
    if s["kind"] == "PM":
        pins = Part.makeCompound([r.shape for r in cell if r.station == s["name"] and r.group == "pm_pins"])
        c["blade_to_pins_mm"] = comp[("lo", "blade")].distToShape(pins)[0]
        c["pads_to_wafer_on_pins_mm"] = comp[("lo", "pads")].distToShape(Part.makeCompound(pin_wafers))[0]
    else:
        ws = {w.id.split("/")[-1]: w.shape for w in ll_wafer[s["name"]]}
        below, target, above = ws["wafer12"], ws["wafer13"], ws["wafer14"]
        c["blade_to_wafer_below_mm"] = comp[("lo", "blade")].distToShape(below)[0]
        c["pads_to_target_wafer_mm"] = comp[("lo", "pads")].distToShape(target)[0]
        c["forearm_to_wafer_below_mm"] = comp[("lo", "forearm")].distToShape(below)[0]
        c["wrist_group_to_wafers_mm"] = min(comp[("lo", "wrist")].distToShape(below)[0], comp[("hi", "wrist")].distToShape(above)[0])
        c["carried_wafer_to_wafer_above_mm"] = comp[("hi", "wafer")].distToShape(above)[0]
    clear[s["name"]] = {k: round(v, 3) for k, v in c.items()}
# (2b) pumping line under each process module: pendulum valve (body and actuator) against the chuck stem, lift rod,
# stand and turbopump; the valve's faces touch the chamber flange and the pump collar (fit check above)
pumping = {}
for s in G.ST:
    if s["kind"] != "PM":
        continue
    rs = {r.id.split("/")[-1]: r.shape for r in cell if r.station == s["name"]}
    pv, tp = rs["pm_valve"], rs["turbo"]
    act = pv.common(Part.makeBox(4000.0, 4000.0, 2000.0, V(-2000.0, -2000.0, tp.BoundBox.ZMax - 2000.01)))   # below the pump-side face
    pumping[s["name"]] = {k: round(v, 3) for k, v in {
        "valve_to_chuck_stem_mm": pv.distToShape(rs["pm_base"])[0], "valve_to_lift_rod_mm": pv.distToShape(rs["pm_lift"])[0],
        "valve_to_stand_mm": pv.distToShape(rs["stand"])[0], "actuator_to_turbopump_mm": act.distToShape(tp)[0],
        "valve_seat_face_z": pv.BoundBox.ZMax, "turbopump_bottom_z": tp.BoundBox.ZMin}.items()}
print("pumping line:", pumping)
# (2c) fore-vacuum and load-lock roughing (design table: roughing): smallest gap from each line, valve and dry pump to
# the parts around it; the mating flange faces touch (fit check above)
by_id = {r.id: r.shape for r in cell}
pm_ids, ll_ids = [s["name"] for s in G.ST if s["kind"] == "PM"], [s["name"] for s in G.ST if s["kind"] == "LL"]
near = {"fv_header": [f"{n}/{k}" for n in pm_ids for k in ("turbo", "stand", "pm_valve")] + ["tc_frame", "bp_pump"],
        "fv_tc": ["tc_frame", "LL-B/stand", "LL-B/ll_chamber", "PM3/pm_valve", "PM3/turbo"],
        "bp_pump": ["PM3/stand", "LL-B/stand", "tc_frame"],
        "llr_line": [f"{n}/{k}" for n in ll_ids for k in ("ll_elevator", "stand")] + ["LL-A/ll_rvalve", "ll_pump"],
        "llr_branch": ["LL-A/ll_elevator", "LL-A/stand"],
        "ll_pump": ["LL-A/stand", "PM1/stand", "tc_frame"]}
near.update({f"{n}/fv_branch": [f"{n}/pm_valve", f"{n}/stand"] for n in pm_ids})
near.update({f"{n}/ll_rvalve": [f"{n}/stand", f"{n}/ll_elevator"] for n in ll_ids})
roughing = {}
for a_, bs in near.items():
    for b_ in bs:
        if b_ in ("ll_pump", "bp_pump") and a_ in ("llr_line", "fv_header"):
            continue                                              # flange faces touch
        roughing[f"{a_} to {b_}"] = round(by_id[a_].distToShape(by_id[b_])[0], 3)
ehs = min(by_id[f"{n}/turbo"].BoundBox.ZMin for n in pm_ids)
roughing["header_under_turbopump_electronics"] = round(ehs - (D["fv_z"] + G.TUBE[25][0] / 2), 3)
roughing["header_over_backing_pump_body"] = round((D["fv_z"] - G.TUBE[25][0] / 2) - (D["floor_z"] + 268.0), 3)
print("roughing:", roughing)
# (2d) pressure gauges (design table: gauges): smallest gap from each gauge to the parts around it (the flange faces
# touch: fit check above)
gnear = {"tc_gauge_fr": ["tc_ring", "tc_gauge_cdg"], "tc_gauge_cdg": ["tc_ring", "LL-A/ll_lid", "LL-B/ll_lid"]}
gnear.update({f"{n}/pm_gauge": [f"{n}/pm_chamber", f"{n}/pm_lid"] for n in pm_ids})
gnear.update({f"{n}/ll_gauge": [f"{n}/ll_lid", f"{n}/ll_door"] for n in ll_ids})
gnear["PM1/pm_gauge"].append("LL-A/ll_chamber")
gnear["PM2/pm_gauge"].append("PM1/pm_lid")
gnear["PM3/pm_gauge"].append("PM2/pm_chamber")
gnear["LL-A/ll_gauge"].append("LL-B/ll_chamber")
gnear["LL-B/ll_gauge"].append("PM3/pm_chamber")
gauges = {f"{a_} to {b_}": round(by_id[a_].distToShape(by_id[b_])[0], 3) for a_, bs in gnear.items() for b_ in bs}
print("gauges:", gauges)
# (2d-2) process gas (design table: gas): length and longest free run of each line against the clamp spacing, and the
# smallest gap from each line, the adaptors and the gas box to the parts around them (the VCR and KF faces touch: fit check)
gas = {"lines": {}, "clearance_mm": {}}
zr, zb = D["gas_z"], D["gas_box_z"]
a2 = math.radians(next(s["angle_deg"] for s in G.ST if s["name"] == "PM2"))
for n in pm_ids:
    a0 = math.radians(next(s["angle_deg"] for s in G.ST if s["name"] == n))
    cx, cy = D["r_st"] * math.cos(a0), D["r_st"] * math.sin(a0)
    ex, ey = G.GAS_IN_X * math.cos(a2) - G.GAS_IN_Y[n] * math.sin(a2), G.GAS_IN_X * math.sin(a2) + G.GAS_IN_Y[n] * math.cos(a2)
    run = math.hypot(ex - cx, ey - cy)
    rb = D["gas_bend"]
    length = (zr - G.Z_GAS_SEAL) + run + (zr - (zb + D["gas_box_h"] - 30.0)) - 2 * (2 - math.pi / 2) * rb
    clamps = max(0, math.ceil(run / D["gas_span"]) - 1)
    fitted = 1 if n == "PM3" else 0                       # gas_clamp_at: one clamp at the middle of the PM3 run
    gas["lines"][n] = {"length_mm": round(length, 1), "horizontal_run_mm": round(run, 1), "clamp_spacing_mm": D["gas_span"],
                       "clamps_needed_on_the_run": clamps, "clamps_fitted": fitted, "longest_free_run_mm": round(run / (fitted + 1), 1),
                       "tube_mass_kg": round(by_id[f"gas_line_{n}"].Volume * MAT["SS316"]["rho"] * 1e-9, 3)}
    ln = by_id[f"gas_line_{n}"]
    near = [f"{n}/pm_lid"] + [f"{n}/pm_eye{i}" for i in (1, 2, 3)] + ["gas_stand", "PM2/pm_lid", "PM2/pm_eye1", "PM2/pm_eye2", "PM2/pm_eye3", "PM2/pm_gauge"]
    for b_ in dict.fromkeys(near):
        gas["clearance_mm"][f"gas_line_{n} to {b_}"] = round(ln.distToShape(by_id[b_])[0], 3)
    others = [m for m in pm_ids if m != n]
    for m in others:
        if m > n:
            gas["clearance_mm"][f"gas_line_{n} to gas_line_{m}"] = round(ln.distToShape(by_id[f"gas_line_{m}"])[0], 3)
for b_ in ("PM2/pm_vring", "PM2/pm_chamber", "PM2/stand", "PM2/pm_gauge", "PM1/pm_chamber", "PM1/stand", "fv_header"):
    gas["clearance_mm"][f"gas_box and stand to {b_}"] = round(min(by_id["gas_box"].distToShape(by_id[b_])[0], by_id["gas_stand"].distToShape(by_id[b_])[0]), 3)
for a_ in ("gas_clamp", "gas_post"):
    for b_ in ("gas_line_PM2", "PM2/pm_gas_adpt", "PM2/pm_eye1", "PM2/pm_eye2", "PM2/pm_eye3", "gas_line_PM1"):
        gas["clearance_mm"][f"{a_} to {b_}"] = round(by_id[a_].distToShape(by_id[b_])[0], 3)
gas["clamp_bore_to_tube_mm"] = round(by_id["gas_clamp"].distToShape(by_id["gas_line_PM3"])[0], 3)
gas["box_side_to_pm2_viewport_ring_edge_mm"] = round(D["gas_box_y"] - 60.0, 1)
gas["runs_over_box_top_mm"] = round(zr - (zb + D["gas_box_h"]), 1)
gas["box_shell_mass_kg"] = round(by_id["gas_box"].Volume * MAT["SS304"]["rho"] * 1e-9, 2)
print("gas:", gas)
# (2d-3) EFEM (design table: efem): wrist reach from the track line to each handoff against the robot's reach, the
# track stroke, the room to turn a wafer about the wrist, and the smallest gaps from the EFEM to the rest of the cell
ef_t = G.efem_wrist_targets()
ef_reach = {k: round(abs(v[1] - D["efem_track_y"]), 1) for k, v in ef_t.items()}
ef_depth = (D["efem_rear_y"] - D["efem_t"]) - (D["efem_bolts_y"] + D["efem_t"])
ef_ids = [r.id for r in cell if r.group == "efem"]
ef_near = []
for a_ in ef_ids:
    for r in cell:
        if r.group != "efem" and by_id[a_].BoundBox.intersect(r.shape.BoundBox):
            ef_near.append((round(by_id[a_].distToShape(r.shape)[0], 3), f"{a_} to {r.id}"))
efem = {"wrist_reach_from_track_mm": ef_reach, "reach_limit_mm": D["efem_reach"],
        "reach_margin_mm": round(D["efem_reach"] - max(ef_reach.values()), 1),
        "track_stroke_needed_mm": round(max(v[0] for v in ef_t.values()) - min(v[0] for v in ef_t.values()), 1),
        "track_stroke_available_mm": 1500.0 - 300.0,
        "wafer_turn_radius_about_wrist_mm": D["efem_ee"] + D["wafer_d"] / 2, "interior_depth_mm": round(ef_depth, 1),
        "turn_clearance_each_side_mm": round(ef_depth / 2 - (D["efem_ee"] + D["wafer_d"] / 2), 1),
        "dock_table_z_mm": D["floor_z"] + D["efem_hdp"],
        "smallest_gaps_mm": {k: v for v, k in sorted(ef_near)[:12]},
        "mass_kg": {a_: None for a_ in ()}}
del efem["mass_kg"]
door = {"t_open_s": D["door_t_open"], "t_close_s": D["door_t_close"], "l_move_mm": D["door_lmove"], "drop_mm": D["door_drop"]}
for n in ll_ids:
    a_ = next(s["angle_deg"] for s in G.ST if s["name"] == n)
    op = G.rotz(G.door_gate(D["door_lmove"], -D["door_drop"], lug=False), a_)
    rob = G.efem_robot_reach(n)
    act = by_id[f"{n}/ll_door_act"]
    door[n] = {k: round(v, 3) for k, v in {
        "open_gate_to_enclosure_mm": op.distToShape(by_id["efem_enclosure"])[0], "open_gate_to_actuator_mm": op.distToShape(act)[0],
        "open_gate_top_under_opening_mm": -60.0 - op.BoundBox.ZMax, "open_gate_to_robot_in_lock_mm": op.distToShape(rob)[0],
        "actuator_to_robot_in_lock_mm": act.distToShape(rob)[0], "robot_in_lock_to_door_insert_mm": rob.distToShape(by_id[f"efem_frame_{n}"])[0],
        "robot_in_lock_to_enclosure_mm": rob.distToShape(by_id["efem_enclosure"])[0],
        "closed_gate_to_wall_opening_mm": by_id[f"{n}/ll_door"].distToShape(by_id["efem_enclosure"])[0],
        "actuator_to_lock_stand_mm": act.distToShape(by_id[f"{n}/stand"])[0]}.items()}
    door[n]["open_gate_interference"] = [r.id for r in cell if r.id != f"{n}/ll_door" and op.BoundBox.intersect(r.shape.BoundBox) and op.common(r.shape).Volume > 1e-3]
efem["powered_door"] = door
print("efem:", efem)
# (2d-4) drive cables (design table: cables): laid length and mass of each cable, the supply voltage drop at the fuse
# current, the bend radius against the 8 x D of the CAN cable, and the smallest gaps to the drive and the cell
cb_pts, _ = G.cable_points()
cb_len = {k: round(G.cable_length(v), 1) for k, v in cb_pts.items()}
rob_id = {r.id: r.shape for r in robot}
cb_near = []
for a_ in ("cab_gland", "cab_can", "cab_pwr", "cab_tbox"):
    bb = by_id[a_].BoundBox
    bb.enlarge(40.0)
    for k_, s_ in list(by_id.items()) + list(rob_id.items()):
        if k_ != a_ and bb.intersect(s_.BoundBox):
            cb_near.append((round(by_id[a_].distToShape(s_)[0], 3), f"{a_} to {k_}"))
cables = {"length_mm": cb_len,
          "mass_kg": {"can": round(cb_len["can"] * 1e-6 * D["cab_can_kg_km"], 4), "pwr": round(cb_len["pwr"] * 1e-6 * D["cab_pwr_kg_km"], 4)},
          "supply_loop_resistance_ohm": round(2 * cb_len["pwr"] * 1e-6 * D["cab_r_km"], 5),
          "supply_drop_at_fuse_current_V": round(2 * cb_len["pwr"] * 1e-6 * D["cab_r_km"] * D["cab_i"], 4),
          "bend_radius_mm": D["cab_bend"], "bend_radius_min_mm": 8 * D["cab_d"],
          "smallest_gaps_mm": {k: v for v, k in sorted(cb_near)[:12]}}
print("cables:", cables)
# (2d-5) gauge and valve signal cables (design table: sig_*): laid length, mass, bend radius against 6 x D, smallest gaps
sig_pts = {"tc_sig_fr": G.tc_signal_points()["fr"], "tc_sig_cdg": G.tc_signal_points()["cdg"]}
for s in G.ST:
    src = G.PM_SIG if s["kind"] == "PM" else G.LL_SIG
    for k, v in src.items():
        sig_pts[f"{s['name']}/sig_{k}"] = [G._st(s["angle_deg"], *p) for p in v]


def sig_length(pts):
    L = sum((pts[i + 1] - pts[i]).Length for i in range(len(pts) - 1))
    for i in range(1, len(pts) - 1):
        th = (pts[i] - pts[i - 1]).getAngle(pts[i + 1] - pts[i])
        L -= D["sig_bend"] * (2.0 * math.tan(th / 2) - th)
    return L


sig_len = {k: round(sig_length(v), 1) for k, v in sig_pts.items()}
sig_near = []
for a_ in [r.id for r in cell if r.group == "sig_cables"]:
    bb = by_id[a_].BoundBox
    bb.enlarge(40.0)
    for k_, s_ in by_id.items():
        if k_ != a_ and bb.intersect(s_.BoundBox):
            d_ = by_id[a_].distToShape(s_)[0]
            if d_ > 1e-6 or not (k_.split("/")[-1].startswith(("sig_", "tc_sig")) or k_.split("/")[-1] in
                                  ("pm_gauge", "ll_gauge", "tc_gauge_fr", "tc_gauge_cdg", "pm_valve", "ll_rvalve", "stand", "tc_frame")):
                sig_near.append((round(d_, 3), f"{a_} to {k_}"))
sig_cables = {"n_cables": len(sig_len), "n_junction_boxes": len([r for r in cell if r.group == "sig_cables" and "jb" in r.id]),
              "length_mm": sig_len, "total_length_m": round(sum(sig_len.values()) / 1000.0, 2),
              "total_mass_kg": round(sum(sig_len.values()) * 1e-6 * D["sig_kg_km"], 3),
              "bend_radius_mm": D["sig_bend"], "bend_radius_min_mm": round(6 * D["sig_d"], 1),
              "smallest_gaps_mm": {k: v for v, k in sorted(sig_near)[:12]},
              "note": "contact at the connector faces and the stand / frame faces under the boxes is by design and not listed"}
print("signal cables:", sig_cables)
# (2e) lid lifting (design table: lifting): mass and centre of mass of each lid as lifted, the vertical share of each eye
# bolt from statics (sum F = W, sum F x = W x_c, sum F y = W y_c), the leg tension at the 45 deg sling limit against the
# DIN 580 F3 rating, the NIOSH bound for a hand lift, and the gap from the TC sling legs (hook above the centre of mass,
# longest leg at 45 deg) to the gauges and the viewport ring


def lid_lift(ids, eyes, half_width):
    recs = [r for r in cell if r.id in ids]
    mpl = mass_props(recs)
    m, c = mpl["mass_kg"], mpl["com_mm"]
    W = m * 9.81
    (x1, y1), (x2, y2), (x3, y3) = eyes
    det = (x2 * y3 - x3 * y2) - (x1 * y3 - x3 * y1) + (x1 * y2 - x2 * y1)
    rhs = (W, W * c[0], W * c[1])

    def solve(col):
        M = [[1.0, 1.0, 1.0], [x1, x2, x3], [y1, y2, y3]]
        for k in range(3):
            M[k][col] = rhs[k]
        return (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1]) - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
                + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0])) / det
    Fv = [solve(k) for k in range(3)]
    T = [f / math.cos(math.radians(D["lift_beta"])) for f in Fv]
    return {"parts": len(recs), "mass_kg": round(m, 3), "com_mm": [round(v, 1) for v in c],
            "eye_vertical_N": [round(f, 1) for f in Fv], "leg_tension_N": [round(t, 1) for t in T],
            "F3_utilisation": round(max(T) / D["eye_F3"], 3),
            "niosh_rwl_max_kg": round(D["lift_lc"] * 25.0 / (half_width / 10.0), 2), "over_niosh": m > D["lift_lc"] * 25.0 / (half_width / 10.0)}


lids = {}
tc_eyes = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for r, a in G.TC_EYE]
tc_ids = {"tc_lid", "tc_glass", "tc_ring", "tc_gauge_fr", "tc_gauge_cdg"} | {f"tc_vscrew{i}" for i in range(1, 7)} | {f"tc_eye{i}" for i in (1, 2, 3)}
lids["TC"] = lid_lift(tc_ids, tc_eyes, G.AP_OUT)
for st in G.ST:
    if st["kind"] != "PM":
        continue
    n, a0 = st["name"], math.radians(st["angle_deg"])
    loc = [(D["r_st"] + r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for r, a in G.PM_EYE]
    eyes = [(x * math.cos(a0) - y * math.sin(a0), x * math.sin(a0) + y * math.cos(a0)) for x, y in loc]
    ids = {f"{n}/pm_lid", f"{n}/pm_shower"} | {f"{n}/pm_eye{i}" for i in (1, 2, 3)} | {f"{n}/pm_gas_adpt"}
    lids[n] = lid_lift(ids, eyes, D["pm_w"] / 2 + 20.0)
z_top = D["tc_h"] + D["tc_lid"] + G.EYE["h"]
c = lids["TC"]["com_mm"]
span = max(math.hypot(x - c[0], y - c[1]) for x, y in tc_eyes)
hook = V(c[0], c[1], z_top + span / math.tan(math.radians(D["lift_beta"])))
legs = Part.makeCompound([Part.LineSegment(V(x, y, z_top), hook).toShape() for x, y in tc_eyes])
lids["TC"]["sling_gap_mm"] = {k: round(legs.distToShape(by_id[k])[0], 1) for k in ("tc_gauge_fr", "tc_gauge_cdg", "tc_ring")}
lids["TC"]["hook_above_lid_mm"] = round(hook.z - (D["tc_h"] + D["tc_lid"]), 1)
print("lid lifting:", lids)
# (3) drive internals over the Z stroke and at several shaft angles: moving carriage, shafts and rotors against the
# static housing, Z axis and cap, and against each other (the bellows changes length and is checked by its stroke)
t_dr = time.time()
static_drive = solids_of([r for r in robot if r.group in ("drive", "hub")] + [r for r in cell if r.id == "tc_body"])
mov_drive = [r for r in robot if r.group in G.DRIVE_MOVING]
drv = {"cases": 0, "interference": []}
for dz in (0.0, D["z_stroke"] / 2, D["z_stroke"]):
    for a1, a2 in ((0.0, 0.0), (37.0, 81.0), (180.0, -95.0)):
        tr_d = {"drive_z": (0.0, 0.0, 0.0, dz), "theta1": (a1, 0.0, 0.0, dz), "theta2": (a2, 0.0, 0.0, dz)}
        mw = [(r, G.posed(r.shape, tr_d[r.group])) for r in mov_drive]
        vi, hits = interference(mw, static_drive)
        for i in range(len(mw)):
            ri, si = mw[i]
            for j in range(i + 1, len(mw)):
                rj, sj = mw[j]
                if ri.group == rj.group or not si.BoundBox.intersect(sj.BoundBox):
                    continue
                v = si.common(sj).Volume
                if v > 1e-3 and not any(f in ri.std + rj.std for f in FASTENER):
                    vi += v
                    hits.append(f"{ri.id} x {rj.id}")
        drv["cases"] += 1
        if vi > 1e-3:
            drv["interference"].append({"dz": dz, "theta": [a1, a2], "volume_mm3": round(vi, 3), "hits": hits[:8]})
REC_ = {r.id: r for r in robot}


def _dist(a, b, dz_a=0.0):
    sa = G.posed(REC_[a].shape, (0, 0, 0, dz_a)) if REC_[a].group in G.DRIVE_MOVING else REC_[a].shape
    return round(sa.distToShape(REC_[b].shape)[0], 3)


drv["clearance_mm"] = {
    "bellows_convolutions_z_high": round((drive.Z_FL[0] - drive.CF["t"] - drive.BEL["neck"]) - (drive.Z_CAR + drive.CF["t"] + drive.BEL["neck"] + D["z_stroke"]), 3),
    "ball_nut_to_boss_z_low": _dist("ball_nut", "bottom_plate", 0.0),
    "screw_top_to_theta2_clamp_z_low": round((drive.Z_B6006[0] - 5.0) - drive.Z_THREAD[1], 3),
    "screw_engagement_z_high_mm": round(drive.Z_THREAD[1] - (drive.Z_LOW[0] + D["z_stroke"]), 3),
    "block_to_rail_end_z_high": round(drive.RAIL["z"][1] - (drive.Z_BLK[1] + D["z_stroke"]), 3),
    "carriage_to_tube": _dist("carriage_upper", "drive_housing", 0.0),
    "theta1_shaft_to_cap_bore": round(32.0 - 31.0, 3),
    "flag_in_sensor_slot_x": round(2.5 - 0.75, 3)}
drv["bellows_length_mm"] = {"z_low": D["bel_len"], "z_high": D["bel_len"] - D["z_stroke"], "catalogue_range": [76.0, 96.0]}
# Z axis load: vacuum on the bellows pushes the carriage up, gravity pulls everything that rides on the ball nut down,
# the bellows spring (12 N/mm about its free length 86) acts on the carriage
m_z = sum(mp[g]["mass_kg"] for g in ("drive_z", "theta1", "theta2", "upper_arm", "forearm", "wrist", "blade", "pads", "wafer"))
g_ = 9.81
for zz, L in (("z_low", D["bel_len"]), ("z_high", D["bel_len"] - D["z_stroke"])):
    f_vac = D["z_load"]                                   # up, under vacuum
    f_spr = 12.0 * (L - 86.0)                             # + : bellows longer than free, pulls the carriage up
    drv.setdefault("z_axis", {})[zz] = {"vacuum_N": round(f_vac, 1), "weight_N": round(-m_z * g_, 1), "spring_N": round(f_spr, 1),
                                        "net_up_vacuum_N": round(f_vac - m_z * g_ + f_spr, 1), "net_up_vented_N": round(-m_z * g_ + f_spr, 1)}
f_max = max(abs(v[k]) for v in drv["z_axis"].values() for k in ("net_up_vacuum_N", "net_up_vented_N"))
eta = 0.9                                                 # ball screw efficiency (estimate)
drv["z_axis"]["moving_mass_kg"] = round(m_z, 3)
drv["z_axis"]["max_screw_force_N"] = round(f_max, 1)
drv["z_axis"]["motor_torque_needed_Nm"] = round(f_max * 0.005 / (2 * math.pi * eta), 3)
drv["z_axis"]["motor_holding_Nm"] = 1.26
drv["z_axis"]["brake_Nm"] = 2.0
drv["z_axis"]["note"] = "lead 5 mm, efficiency 0.9 (estimate); holding torque and brake from the 23HS22-2804D-B200 listing"
drv["elapsed_s"] = round(time.time() - t_dr, 1)
print("drive internals:", {k: (v if not isinstance(v, list) else len(v)) for k, v in drv.items()})

tr, _ = G.pose_transforms(0, D["r_ret"], D["z_stroke"])
rob0 = Part.makeCompound([shp for _, shp in robot_world(tr)])
tcb = next(r.shape for r in cell if r.id == "tc_body")
env_clear = min(rob0.distToShape(G.rotz(tcb, a))[0] for a in range(0, 72, 6))
checks = {"validity": {"shapes": len(validity), "invalid": [k for k, v in validity.items() if not v]},
          "assembly_fit": fit, "poses": poses, "drive": drv,
          "summary": {"poses_checked": n_pose, "poses_with_interference": len(poses), "max_interference_mm3": worst,
                      "slit_and_pin_clearance": clear, "pm_pumping_line_clearance": pumping, "roughing_clearance_mm": roughing, "gauge_clearance_mm": gauges, "gas_lines": gas, "efem": efem, "cables": cables, "signal_cables": sig_cables, "lid_lifting": lids, "rotation_clearance_to_tc_wall_mm": round(env_clear, 3),
                      "l_derivation": design.l_derivation(), "parts": len(ALL), "robot_parts": len(robot),
                      "elapsed_s": round(time.time() - t_start, 1)}}
with open(os.path.join(HERE, "checks.json"), "w") as fh:
    json.dump(checks, fh, indent=1)

print(json.dumps({"default_pose_theta_deg": [math.degrees(t1), math.degrees(t2)], **checks["summary"]}, indent=1, default=str))
print("masses kg:", {k: round(v["mass_kg"], 4) for k, v in mp.items() if not k.startswith("_")})
print("triangles:", {k: v["n_tri"] for k, v in meshes.items() if not k.startswith("_")})
