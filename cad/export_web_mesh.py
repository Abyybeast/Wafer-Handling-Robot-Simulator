"""Tessellated FreeCAD parts for the web page (cad/mesh/parts.json, metres), grouped as the simulator poses them
and split by material; static chamber parts coarser, static fasteners left out (hidden inside the valves).

Run headless:  /opt/freecad/bin/freecadcmd -c "exec(open('cad/export_web_mesh.py').read())"   (also run by build_model.py)
"""
import json
import os
import sys

import MeshPart

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "cad")
sys.path.insert(0, HERE)
import design  # noqa: E402
import geometry as G  # noqa: E402

D, MAT = design.D, design.MATERIALS
STATIC = ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette", "support", "pumps", "gas", "efem", "cables", "sig_cables")
ROBOT = ("drive", "bellows", "drive_z", "theta1", "theta2", "hub", "upper_arm", "forearm", "wrist", "blade", "pads")
DRIVE = ("drive", "bellows", "drive_z", "theta1", "theta2")         # below the floor: coarser mesh, no fasteners
FAST = ("ISO 4762", "ISO 10642", "ISO 8734")


def tess(shp, lin, ang):
    m = MeshPart.meshFromShape(Shape=shp, LinearDeflection=lin, AngularDeflection=ang, Relative=False)
    return [(p.x, p.y, p.z) for p in m.Points], [f.PointIndices for f in m.Facets]


def merge(items):
    pts, tri = [], []
    for p, f in items:
        o = len(pts)
        pts += p
        tri += [(a + o, b + o, c + o) for (a, b, c) in f]
    return {"v": [round(c * 1e-3, 5) for q in pts for c in q], "f": [i for t in tri for i in t], "n_tri": len(tri)}


def export(records):
    groups = {}
    for r in records:
        if (r.group in STATIC or r.group in DRIVE) and any(f in r.std for f in FAST):
            continue
        groups.setdefault(r.group, []).append(r)
    meshes = {}
    for g in STATIC + ROBOT:
        mass = {}
        for r in groups.get(g, []):
            mass[r.material] = mass.get(r.material, 0.0) + r.shape.Volume * MAT[r.material]["rho"]
        main = max(mass, key=mass.get)
        by = {}
        for r in groups[g]:
            by.setdefault(r.material, []).append(r)
        for mat, rs in by.items():
            lin, ang = (3.0, 0.9) if g in STATIC else (1.0, 0.6) if g in DRIVE else (0.4, 0.5)
            key = g if mat == main else f"{g}~{mat}"
            m = merge([tess(r.shape, lin, ang) for r in rs])
            m.update(material=mat, color=MAT[mat]["color"], moving=g in ("upper_arm", "forearm", "wrist", "blade", "pads"), follow=g)
            meshes[key] = m
    meshes["wafer"] = dict(merge([tess(G.wafer(), 0.3, 0.2)]), material="Silicon", color=MAT["Silicon"]["color"], moving=True, follow="wafer")
    p = D["slot_pitch"]
    meshes["_meta"] = {"units": "m", "z_tp_m": D["z_tp"] * 1e-3, "L1_m": D["L1"] * 1e-3, "L2_m": D["L2"] * 1e-3, "d_w_m": D["d_w"] * 1e-3,
                       "ll_slot_z_m": [(D["z_tp"] + D["ll_handoff"] - 12 * p + k * p) * 1e-3 for k in range(int(D["n_slots"]))],
                       "subs": {g: [k for k in meshes if k.startswith(g + "~")] for g in STATIC + ROBOT}}
    os.makedirs(os.path.join(HERE, "mesh"), exist_ok=True)
    with open(os.path.join(HERE, "mesh", "parts.json"), "w") as fh:
        json.dump(meshes, fh, separators=(",", ":"))
    return meshes


if __name__ == "__main__" or "build_model" not in sys.modules:
    if "ALL" not in globals():
        ALL = G.robot_records() + G.cell_records()
    M = export(ALL)
    print("triangles:", sum(v["n_tri"] for k, v in M.items() if not k.startswith("_")), {k: v["n_tri"] for k, v in M.items() if not k.startswith("_")})
