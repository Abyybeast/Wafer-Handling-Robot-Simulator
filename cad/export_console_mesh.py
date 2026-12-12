"""Tessellated FreeCAD parts for the host console's 3D view (cad/mesh/console.npz, metres), one entry per part.

cad/mesh/parts.json is made for the web page: groups merged by material and tessellated coarsely (3 mm static), with
the static fasteners left out. The console draws the tool as the operator's product view, so it gets every part of
the bill of materials, one by one, finer (0.4 mm static, 0.15 mm drive, 0.08 mm robot). Robot parts come in the same
local frames as in parts.json (upper arm at the shoulder, forearm at the elbow, wrist group at the wrist).
Wafers are left out: the console draws them where the tool reports them.

Run headless:  freecadcmd -c "exec(open('cad/export_console_mesh.py').read())"   (also run by build_model.py)
Check:         python -m pytest tests/test_console.py -k whole_tool   (every BOM part is drawn)
"""
import json
import os
import sys
import time

import numpy as np
import MeshPart

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "cad")
sys.path.insert(0, HERE)
import design  # noqa: E402
import geometry as G  # noqa: E402

ROBOT = ("hub", "upper_arm", "forearm", "wrist", "blade", "pads")
DRIVE = ("drive", "bellows", "drive_z", "theta1", "theta2")
SKIP = ("wafer", "ll_wafers")                    # product, not tool: drawn from the tool's events


def tolerance(group):
    """(linear deflection mm, angular deflection rad) of the tessellation."""
    if group in ROBOT:
        return 0.08, 0.15
    if group in DRIVE:
        return 0.15, 0.20
    return 0.40, 0.30


def export_console(records):
    t0 = time.time()
    arrays, index = {}, []
    for r in records:
        if r.group in SKIP:
            continue
        lin, ang = tolerance(r.group)
        m = MeshPart.meshFromShape(Shape=r.shape, LinearDeflection=lin, AngularDeflection=ang, Relative=False)
        f = np.array([fa.PointIndices for fa in m.Facets], dtype=np.int32)
        if len(f) == 0:
            raise RuntimeError(f"part {r.id} gave no triangles")       # never drop a part silently
        i = len(index)
        arrays[f"v_{i}"] = np.array([(p.x, p.y, p.z) for p in m.Points], dtype=np.float32) * 1e-3
        arrays[f"f_{i}"] = f
        index.append({"id": r.id, "group": r.group, "material": r.material, "station": getattr(r, "station", None),
                      "std": getattr(r, "std", ""), "color": design.MATERIALS[r.material]["color"],
                      "n_tri": int(len(f))})
    arrays["index"] = np.array(json.dumps(index))
    os.makedirs(os.path.join(HERE, "mesh"), exist_ok=True)
    np.savez_compressed(os.path.join(HERE, "mesh", "console.npz"), **arrays)
    print("console mesh:", len(index), "parts,", sum(p["n_tri"] for p in index), "triangles,",
          round(time.time() - t0, 1), "s")
    return index


if __name__ == "__main__" or "build_model" not in sys.modules:
    if "ALL" not in globals():
        ALL = G.robot_records() + G.cell_records()
    export_console(ALL)
