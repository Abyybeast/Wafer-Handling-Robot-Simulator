"""Offline render of cad/mesh/parts.json (matplotlib polygons, same projection as the web view). Checks handedness."""
import json, math, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
sys.path.insert(0, str(Path(__file__).parent))
import design
M = json.loads((Path(__file__).parent / "mesh" / "parts.json").read_text())

def tris(name, R=np.eye(3), t=np.zeros(3)):
    v = np.array(M[name]["v"]).reshape(-1, 3) @ R.T + t
    return v[np.array(M[name]["f"]).reshape(-1, 3)]

def Rz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

def posed(phi_deg, r_mm, dz=0.0):
    D = design.D; phi = math.radians(phi_deg)
    t1, t2 = design.ik_wrist(r_mm, phi)
    e = np.array([D["L1"] * math.cos(t1), D["L1"] * math.sin(t1), 0]) * 1e-3
    rw = (r_mm - D["d_w"]) * 1e-3; w = np.array([rw * math.cos(phi), rw * math.sin(phi), 0])
    z = np.array([0, 0, dz * 1e-3]); out = []
    out.append(("upper_arm", tris("upper_arm", Rz(t1), z)))
    out.append(("forearm", tris("forearm", Rz(t1 + t2), e + z)))
    for k in ("wrist", "blade", "pads"): out.append((k, tris(k, Rz(phi), w + z)))
    c = np.array([r_mm * math.cos(phi), r_mm * math.sin(phi), D["z_tp"]]) * 1e-3
    out.append(("wafer", tris("wafer", np.eye(3), c + z)))
    return out

fig = plt.figure(figsize=(12, 6))
for k, (az, el, title) in enumerate(((-37.5, 30, "view(3)"), (-90, 90, "top"))):
    ax = fig.add_subplot(1, 2, k + 1, projection="3d")
    items = [(n, tris(n)) for n in ("transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "pm_pins", "ll_body", "ll_cassette", "hub")]
    items += posed(162, 680) + posed(90 + 180, 200)
    for n, T in items:
        alpha = 0.25 if n in ("pm_body", "ll_body", "transfer_chamber") else 1.0
        pc = Poly3DCollection(T, facecolor=M[n]["color"] if n != "upper_arm" else "#0072BD", edgecolor="none", alpha=alpha)
        ax.add_collection3d(pc)
    ax.set_xlim(-1.1, 1.1); ax.set_ylim(-1.1, 1.1); ax.set_zlim(-0.3, 0.5); ax.set_box_aspect((2.2, 2.2, 0.8))
    ax.view_init(el, az); ax.set_proj_type("ortho"); ax.set_title(title)
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "/tmp/preview.png", dpi=110, bbox_inches="tight")
