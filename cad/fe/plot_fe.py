"""MATLAB-style figures of the FE results (fields exported by cad/fe/fe.py). Writes report/figures/fig11_fe_blade.png,
fig12_fe_arm.png and web/fe_*.png (embedded in the simulator page)."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
R = json.loads((HERE / "results.json").read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9, "axes.titleweight": "bold",
                     "axes.edgecolor": "#262626", "axes.grid": True, "grid.color": "#e6e6e6", "savefig.dpi": 170})


def field(name):
    d = json.loads((HERE / f"field_{name}.json").read_text())
    v = np.array(d["v"]).reshape(-1, 3) * 1000.0
    f = np.array(d["f"]).reshape(-1, 3)
    return v, f, np.array(d["val"]), d


def top_view(ax, name, title, unit, cmap="parula", undeform=None):
    v, f, val, d = field(name)
    if undeform is not None:
        v = undeform
    P = v[f]
    nv = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    keep = np.abs(nv[:, 2]) > 0.9 * np.linalg.norm(nv, axis=1)     # faces of the top and bottom surfaces (any winding)
    order = np.argsort(P[keep][:, :, 2].mean(axis=1))               # bottom first, the top surface drawn last
    polys = P[keep][order][:, :, :2]
    vals = val[f[keep][order]].mean(axis=1)
    pc = PolyCollection(polys, array=vals, cmap=matlab_parula() if cmap == "parula" else cmap, edgecolors="face", linewidths=0.2)
    ax.add_collection(pc)
    ax.autoscale(); ax.set_aspect("equal")
    ax.set_xlabel("x from the wrist axis (mm)"); ax.set_ylabel("y (mm)")
    ax.set_title(title)
    cb = plt.colorbar(pc, ax=ax, fraction=0.035, pad=0.02); cb.set_label(unit)
    return v


def matlab_parula():
    from matplotlib.colors import LinearSegmentedColormap
    pts = ["#352a87", "#0f5cdd", "#1481d6", "#06a4ca", "#2eb7a4", "#87bf77", "#d1bb59", "#fec832", "#f9fb0e"]
    return LinearSegmentedColormap.from_list("parula", pts)


# ---- blade
fig, ax = plt.subplots(1, 3, figsize=(14, 4.3), gridspec_kw={"width_ratios": [1, 1, 1.05]})
bs = R["blade_static"][-1]
lc = bs["LC2 gravity + radial a"]
v, f, val, d = field("blade_disp")
scale = d["deform_scale"]
v_disp = v.copy()
top_view(ax[0], "blade_disp", f"Displacement, gravity + 2.44 m/s$^2$ radial\nmax {lc['max_disp_mm'] * 1000:.0f} um at the tine tips", "um")
top_view(ax[1], "blade_stress", f"Max principal stress (same load)\npeak {lc['max_principal_MPa']:.1f} MPa at the clamp edge", "MPa")
# mode 1, side view of the deformed shape
vm, fm, valm, dm = field("blade_mode1")
a = ax[2]
P = vm[fm]
order = np.argsort(-P[:, :, 1].mean(axis=1))
pc = PolyCollection(P[order][:, :, [0, 2]], array=valm[fm[order]].mean(axis=1), cmap=matlab_parula(), edgecolors="face", linewidths=0.2)
a.add_collection(pc); a.autoscale()
a.set_xlabel("x from the wrist axis (mm)"); a.set_ylabel("z (mm); largest deflection drawn as %g mm" % dm["deform_scale"])
bm = R["blade_modes"][-1]["freq_hz"]
bd = R["blade_modes"][-1].get("dominant_direction", [])
allz = len(bd) >= 4 and all(d.startswith("z") for d in bd[:4])
a.set_title(f"Mode 1 with the wafer as three point masses: {bm[0]:.1f} Hz\nmodes 2-4: {bm[1]:.1f}, {bm[2]:.0f}, {bm[3]:.0f} Hz" + (" (all vertical)" if allz else ""))
cb = plt.colorbar(pc, ax=a, fraction=0.035, pad=0.02); cb.set_label("normalised")
fig.tight_layout()
fig.savefig(ROOT / "report" / "figures" / "fig11_fe_blade.png")
fig.savefig(ROOT / "web" / "fe_blade.png", dpi=110)
plt.close(fig)

# ---- arm mode 1 (3D, deformed)
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
v, f, val, d = field("arm_mode1")
fig = plt.figure(figsize=(9.5, 4.6))
ax = fig.add_subplot(1, 2, 1, projection="3d")
P = v[f]
pc = Poly3DCollection(P, array=val[f].mean(axis=1), cmap=matlab_parula(), edgecolors="none")
ax.add_collection3d(pc)
mn, mx = P.reshape(-1, 3).min(axis=0), P.reshape(-1, 3).max(axis=0)
ax.set_xlim(mn[0], mx[0]); ax.set_ylim(mn[1], mx[1]); ax.set_zlim(mn[2] - 100, mx[2] + 100)
ax.set_box_aspect((mx[0] - mn[0], mx[1] - mn[1], (mx[2] - mn[2]) + 200))
ax.view_init(25, -60); ax.set_proj_type("ortho")
am = R["arm_modes"][-1]
ax.set_title(f"Arm at full extension, mode 1: {am['freq_hz'][0]:.1f} Hz\n(bearings as rigid rings; peak drawn as {d['deform_scale']:g} mm)")
ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
b = fig.add_subplot(1, 2, 2)
fr = am["freq_hz"]; dirs = am["dominant_direction"]
cols = ["#0072BD" if "vertical" in s else "#D95319" for s in dirs]
b.bar(range(1, len(fr) + 1), fr, color=cols)
for i, (x, s) in enumerate(zip(fr, dirs)):
    b.text(i + 1, x + 4, f"{x:.0f}", ha="center", fontsize=8)
b.set_xlabel("mode"); b.set_ylabel("frequency (Hz)")
b.set_title("Arm modes: blue vertical, orange in-plane")
coarse = R["arm_modes"][0]["freq_hz"]
b.text(0.02, 0.97, "mesh 8 mm vs 6 mm: mode 1 %.1f vs %.1f Hz" % (coarse[0], fr[0]), transform=b.transAxes, va="top", fontsize=8)
fig.tight_layout()
fig.savefig(ROOT / "report" / "figures" / "fig12_fe_arm.png")
fig.savefig(ROOT / "web" / "fe_arm.png", dpi=110)
plt.close(fig)
print("FE figures written")
