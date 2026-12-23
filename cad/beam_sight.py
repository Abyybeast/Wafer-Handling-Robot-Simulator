"""Sight lines of the wafer-centring light beams, checked against the solids of the CAD model.

  freecadcmd -c "exec(open('cad/beam_sight.py').read())"      (from the repository root; writes cad/beam_sight.json)

The simulator puts two vertical through-beams at every process-module port, at (r_sens, +/- s_sens) in the station frame
(wafer_sim/data/params.json), and assumes each beam sees the front and the back edge of the wafer as the blade extends. The
model has no sensor hardware. This script asks the solids whether such a beam would work: what stands in a vertical line at
that place, and what covers it while the blade moves out with a wafer and without one.

Three layouts are checked. Only the first is the simulator's; the other two are candidates, not part of the design.
A beam is a line without width. Sensor heads, their mounts and the fibre routing are not modelled.
"""
import json
import math
import os
import sys

import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "cad")
sys.path.insert(0, HERE)
import design  # noqa: E402
import geometry as G  # noqa: E402

D = design.D
P = {r["key"]: r["value"] for r in json.load(open(os.path.join(HERE, "..", "wafer_sim", "data", "params.json"), encoding="utf-8"))["params"]}
R_W = D["wafer_d"] / 2 if "wafer_d" in D else 150.0
STEP = 1.0                                              # mm of blade travel between two looks
Z_LO, Z_HI = -200.0, D["tc_h"] + 100.0                  # the line is followed from under the floor frame to above the lid
INSIDE = (0.5, D["tc_h"] - 0.5)                         # between the chamber floor and the underside of the lid
LAYOUTS = [
    dict(id="simulator", r=float(P["r_sens"]), s=float(P["s_sens"]), note="params.json: r_sens, s_sens"),
    dict(id="in_chamber", r=345.0, s=float(P["s_sens"]), note="candidate: same spacing, 35 mm inside the chamber wall"),
    dict(id="outside_blade", r=345.0, s=138.0, note="candidate: 10 mm outside the blade (half width 128), 35 mm inside the wall"),
]

robot, cell = G.robot_records(), G.cell_records()
static = [(r, s, s.BoundBox) for r in cell if r.group != "ll_wafers" for s in r.shape.Solids]
moving = [r for r in robot if r.group in G.MOVING]
pm = [s for s in G.ST if s["kind"] == "PM"]


def ray(x, y, a_deg, z0=Z_LO, z1=Z_HI):
    a = math.radians(a_deg)
    X, Y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
    return Part.makeLine(V(X, Y, z0), V(X, Y, z1)), X, Y


def crossed(line, X, Y, solids):
    """ids of the solids the line goes through, with the z range of each crossing."""
    out = {}
    for r, s, bb in solids:
        if bb.XMin - 0.01 <= X <= bb.XMax + 0.01 and bb.YMin - 0.01 <= Y <= bb.YMax + 0.01:
            c = s.common(line)
            if c.Length > 1e-3:
                zb = c.BoundBox
                lo, hi = out.get(r.id, (1e9, -1e9))
                out[r.id] = (min(lo, zb.ZMin), max(hi, zb.ZMax))
    return {k: [round(v[0], 1), round(v[1], 1)] for k, v in out.items()}


def spans(flags, r0):
    """[[first, last], ...] blade radii (wafer centre, mm) over which flags is true."""
    out, start = [], None
    for i, f in enumerate(flags + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append([r0 + start * STEP, r0 + (i - 1) * STEP])
            start = None
    return out


result = dict(units="mm", step_mm=STEP, wafer_radius=R_W, layouts=[],
              blade=dict(half_width=D["bl_w"] / 2, tine_inner=D["bl_gap"] / 2, tine_tip_x=D["bl_xt"], palm_front_x=D["bl_x1"], palm_back_x=D["bl_x0"]))
radii = [D["r_ret"] + k * STEP for k in range(int(round((D["r_st"] - D["r_ret"]) / STEP)) + 1)]
st = pm[1]                                              # PM2 for the moving parts; the three ports are alike
for lay in LAYOUTS:
    h = math.sqrt(R_W ** 2 - lay["s"] ** 2)
    row = dict(lay, rim_angle_deg=round(math.degrees(math.asin(lay["s"] / R_W)), 1), half_chord=round(h, 1), fixed={}, beams={})
    for s_ in pm:                                       # what stands in the line at every PM port
        for sign in (+1, -1):
            line, X, Y = ray(lay["r"], sign * lay["s"], s_["angle_deg"])
            row["fixed"][f"{s_['name']} {'+' if sign > 0 else '-'}s"] = crossed(line, X, Y, static)
    for sign in (+1, -1):
        line, X, Y = ray(lay["r"], sign * lay["s"], st["angle_deg"], *INSIDE)
        by = {}                                         # group -> one flag per blade radius
        for i, r_w in enumerate(radii):
            tr, _ = G.pose_transforms(st["angle_deg"], r_w, 0.0)
            for rec in moving:
                shp = G.posed(rec.shape, tr[rec.group])
                bb = shp.BoundBox
                if bb.XMin - 0.01 <= X <= bb.XMax + 0.01 and bb.YMin - 0.01 <= Y <= bb.YMax + 0.01 and shp.common(line).Length > 1e-3:
                    by.setdefault(rec.group, [False] * len(radii))[i] = True
        waf = by.pop("wafer", [False] * len(radii))
        other = [any(f[i] for f in by.values()) for i in range(len(radii))]
        ws = spans(waf, radii[0])
        beam = dict(wafer=ws, parts={g: spans(f, radii[0]) for g, f in sorted(by.items())})
        if ws:
            a, b = ws[0][0], ws[-1][1]
            ia, ib = radii.index(a), radii.index(b)
            beam["front_edge_seen"] = ia > 0 and not other[ia - 1]
            beam["back_edge_seen"] = ib + 1 < len(radii) and not other[ib + 1]
            beam["front_edge_expected_at"] = round(lay["r"] - h, 1)
            beam["back_edge_expected_at"] = round(lay["r"] + h, 1)
            clear_after = next((k for k in range(1, len(radii) - ib) if other[ib + k]), None)
            beam["clear_travel_after_back_edge"] = None if clear_after is None else round((clear_after - 1) * STEP, 1)
        beam["covered_with_empty_blade"] = spans(other, radii[0])
        row["beams"]["+s" if sign > 0 else "-s"] = beam
    row["sees_both_edges_on_both_beams"] = all(b.get("front_edge_seen") and b.get("back_edge_seen") for b in row["beams"].values())
    row["line_free_of_fixed_parts_inside_the_chamber"] = all(
        not any(z[1] > INSIDE[0] and z[0] < INSIDE[1] for z in f.values()) for f in row["fixed"].values())
    # a straight break is missed when its cap holds none of the rim points that can be seen
    pts = []
    for b_, sgn in ((row["beams"]["+s"], +1), (row["beams"]["-s"], -1)):
        ang = math.degrees(math.asin(lay["s"] / R_W))
        if b_.get("front_edge_seen"):
            pts.append(sgn * ang % 360)
        if b_.get("back_edge_seen"):
            pts.append((180 - sgn * ang) % 360)
    pts.sort()
    gaps = [(pts[(i + 1) % len(pts)] - p) % 360 or 360.0 for i, p in enumerate(pts)] if pts else [360.0]
    half = math.radians(min(max(gaps), 360.0) / 2)
    row["rim_points_seen"] = len(pts)
    row["largest_gap_deg"] = round(max(gaps), 1)
    row["largest_missed_break_pct"] = None if max(gaps) >= 180 else round(100 * (half - math.sin(half) * math.cos(half)) / math.pi, 1)
    result["layouts"].append(row)
    print(lay["id"], "both edges:", row["sees_both_edges_on_both_beams"], "free line:", row["line_free_of_fixed_parts_inside_the_chamber"],
          "rim points:", row["rim_points_seen"], "missed break up to:", row["largest_missed_break_pct"])

with open(os.path.join(HERE, "beam_sight.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(result, f, indent=1)
print("wrote cad/beam_sight.json")
