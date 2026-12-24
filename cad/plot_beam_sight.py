"""Plan view of the blade, the wafer, the light beams and the height sensor from cad/beam_sight.json.

  python cad/plot_beam_sight.py        writes cad/beam_sight.png

x points along the line of travel, from the wafer centre; the blade moves and the sensors stand still, so a beam scans the line y = s
and the height sensor, which looks down from the lid, scans the line y = 0.
"""
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon  # noqa: E402

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "beam_sight.json").read_text(encoding="utf-8"))
b, R = d["blade"], d["wafer_radius"]
lay = {l["id"]: l for l in d["layouts"]}
yo, yi, xt, x1, x0 = b["half_width"], b["tine_inner"], b["tine_tip_x"], b["palm_front_x"], b["palm_back_x"]

plt.rcParams.update({"font.family": "Arial", "font.size": 10})
fig, ax = plt.subplots(figsize=(9.6, 6.4), dpi=150)
ax.add_patch(Polygon([(x0, -yo), (xt, -yo), (xt, -yi), (x1, -yi), (x1, yi), (xt, yi), (xt, yo), (x0, yo)], closed=True, fc="#d9d9d9", ec="#404040", lw=1.2, label="blade (alumina)"))
ax.add_patch(Circle((0, 0), R, fc="#0072bd", alpha=0.18, ec="#0072bd", lw=1.5, label="wafer, 300 mm"))
for key, colour, name in (("first", "#d95319", "first place"), ("simulator", "#77ac30", "simulator now")):
    L = lay[key]
    s, h = L["s"], L["half_chord"]
    for sign in (+1, -1):
        beam = L["beams"]["+s" if sign > 0 else "-s"]
        ax.plot([x0 - 30, R + 30], [sign * s, sign * s], color=colour, lw=1.0, ls="--", label=f"line a beam scans, {name}: y = \u00b1{s:.0f} mm" if sign > 0 else None)
        for x, seen in ((h, beam["front_edge_seen"]), (-h, beam["back_edge_seen"])):
            ax.plot(x, sign * s, marker="o" if seen else "x", ms=9, mew=2.2, color=colour, mfc=colour if seen else "none", ls="none")
top = d["height_sensor"]
ax.plot([x0 - 30, R + 30], [0, 0], color="#7e2f8e", lw=1.0, ls="--", label="line the height sensor scans from above: y = 0")
for x, seen in ((R, top["front_edge_seen"]), (-R, top["back_edge_seen"])):
    ax.plot(x, 0, marker="s" if seen else "x", ms=9, mew=2.2, color="#7e2f8e", mfc="#7e2f8e" if seen else "none", ls="none")
ax.plot([], [], marker="s", ms=9, color="#7e2f8e", ls="none", label="rim point the height sensor sees")
ax.plot([], [], marker="o", ms=9, color="#404040", ls="none", label="rim point a beam can see")
ax.plot([], [], marker="x", ms=9, mew=2.2, color="#404040", ls="none", label="rim point hidden by the blade")
ax.annotate("", xy=(R + 68, 0), xytext=(R + 8, 0), arrowprops=dict(arrowstyle="->", color="#404040"))
ax.text(R + 38, 9, "travel", ha="center", va="bottom", color="#404040")
ax.set_xlim(x0 - 45, R + 75)
ax.set_ylim(-yo - 75, yo + 75)
ax.set_aspect("equal")
ax.grid(True, color="#d0d0d0", lw=0.6)
ax.set_axisbelow(True)
ax.set_xlabel("x from the wafer centre, along the line of travel (mm)")
ax.set_ylabel("y (mm)")
was, now = lay["first"], lay["simulator"]
six = d["beams_and_height_sensor"]["rim_points_seen"]
ax.set_title(f"Rim points seen past this blade: first beam place {was['rim_points_seen']}, beams outside the blade {now['rim_points_seen']}, "
             f"with the height sensor {six}", fontsize=11)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=2, frameon=False, fontsize=9)
for side in ax.spines.values():
    side.set_color("#262626")
fig.tight_layout()
fig.savefig(HERE / "beam_sight.png")
print("wrote cad/beam_sight.png")
