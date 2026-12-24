"""The port sensors of agent version 7 in three steps: where they stood, where they can be built, and what a third sensor adds.

  first   the first beam place: 440 mm from the robot axis, 100 mm to each side of the line of travel. The counted runs of 2026-12-24
          (docs/v7-test-plan.md) used it. cad/beam_sight.json then showed with the solids of the CAD model that it cannot be built:
          the line goes through the slit valve and its gate, and the blade hides the back edge of the wafer.
  beams   the two beams where they can be built: 345 mm from the axis, 138 mm to each side, outside the blade (params.json now).
          Their four rim points lie 67 degrees to each side of travel, so a break at the front or at the back passes unseen.
  now     the same beams and a height sensor in the lid on the centre line of the port (beams7.TOP): six rim points.
          This is the simulator and the counted result now.

This script runs the two fault sets with the first two steps again, reads the third from the counted folder, and scans for each step
the largest straight break the shape check lets pass. Planner, rules and seeds are the same in all three. No model is called.

C1 to C100 were known when the beams were moved and the height sensor was added. The numbers of the two later steps are therefore
not a blind test of the sensors; the limit in per cent follows from the geometry and from the 1 mm tolerance of the check alone.

  python -m wafer_agent.beam_layout        writes results/v4/beam_layout.md, beam_layout.csv and beam_layout.json
"""
from __future__ import annotations

import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from wafer_sim import params

from . import beams7
from .beams import FIRST

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "v4"
SIGHT = ROOT / "cad" / "beam_sight.json"
STEPS = (("first", "First beam place (counted on 2026-12-24)"), ("beams", "Beams outside the blade"), ("now", "Beams and height sensor (simulator now)"))


def cut_share(k):
    """Share of the wafer area that a straight break at k times the radius from the centre takes off."""
    return (math.acos(k) - k * math.sqrt(1 - k * k)) / math.pi


def geometry(step):
    """(beam place for params.load in m, height sensor on?) of a step."""
    return (dict(r_sens=FIRST["r_sens"], s_sens=FIRST["s_sens"]) if step == "first" else {}), step == "now"


class place:
    """with place(step): the tool, the planner and the shape check all read the sensors of that step."""

    def __init__(self, step):
        self.geom, self.top = geometry(step)

    def __enter__(self):
        self.load, self.was = params.load, beams7.TOP["on"]
        load = self.load
        params.load = lambda **kw: dict(load(**kw), **self.geom)
        beams7.TOP["on"] = self.top
        return dict(load(), **self.geom)

    def __exit__(self, *exc):
        params.load, beams7.TOP["on"] = self.load, self.was


def limit(step, d_deg=0.25, d_mm=0.1):
    """Largest share of the wafer that a straight break can take off without the shape check of this step noticing it.
    Scans the direction of the break every d_deg and its distance from the centre every d_mm."""
    with place(step) as P:
        n, worst = int(round(1000 * P["R_w"] / d_mm)), 0.0
        for a in range(int(round(360 / d_deg))):
            for k in range(n - 1, -1, -1):                      # from the rim inward: the first break that is seen ends this direction
                if beams7.seen_break(P, k / n, a * d_deg):
                    break
                worst = max(worst, cut_share(k / n))
    return worst


def run(which, step):
    """Every scenario of a fault set with planner and rules of version 7 and the sensors of a step: {id: row}."""
    from .harness import run_one
    from .v4 import ALL_RULES, SETS
    with place(step):
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(lambda sc: run_one(sc, ALL_RULES["plan_rule7"]())[0], SETS[which]))
    return {r["scenario"]: r for r in rows}


def centring(**mm):
    """Largest placement error (um) at the process modules for 30 wafers that come in 0.5 mm off centre (as studies/run_all.py)."""
    from wafer_sim import cluster
    tool = cluster.ClusterTool(params.load(f_offcenter=0.5, n_wafers=30, **mm), physics=True).run()
    return max(math.hypot(*p["err"]) for p in tool.places if p["is_pm"]) * 1e6


def drift(**mm):
    """Largest placement error (um) at the process modules in a lot of 30 wafers while the theta encoder drifts 20 mdeg/min and nobody
    re-homes the robot. The beams see the drift at their own radius and the robot corrects that part (wafer_sim/cluster.py)."""
    from wafer_sim import cluster
    tool = cluster.ClusterTool(params.load(f_drift=20, n_wafers=30, **mm), physics=True).run()
    return max(math.hypot(*p["err"]) for p in tool.places if p["is_pm"]) * 1e6


def main():
    from .beams import check_time, clearance, inside
    from .v4 import SETS, folder, success
    sight = json.loads(SIGHT.read_text(encoding="utf-8"))
    lay = {l["id"]: l for l in sight["layouts"]}
    top = sight["height_sensor"]
    P = params.load()
    read = lambda p: {r["scenario"]: r for r in csv.DictReader(p.open(encoding="utf-8"))}  # noqa: E731
    table, notes, sets = [], [], {}
    for which, name in (("faults7", "C1 to C100"), ("faults6", "G1 to G100")):
        got = dict(first=run(which, "first"), beams=run(which, "beams"), now=read(folder(which, "plan_rule7") / "results.csv"))
        record = folder(which, "plan_rule7").with_name(folder(which, "plan_rule7").name + "_first") / "results.csv"
        if record.exists():                                     # the files of the counted run of 2026-12-24
            rec = read(record)
            same = all(success(rec[i]) == success(got["first"][i]) and float(rec[i]["wph"]) == float(got["first"][i]["wph"]) for i in rec)
            notes.append(f"{name}: the run with the first beam place gives {'the same result and the same wafers per hour in every scenario as' if same else 'ANOTHER RESULT THAN'} "
                         f"the counted run of 2026-12-24 (`results/v4/{record.parent.name}`).")
        broke = {s.id: next(f.factor for f in s.faults if f.kind == "broken") for s in SETS[which] if any(f.kind == "broken" for f in s.faults)}
        ok = {k: [i for i in v if success(v[i])] for k, v in got.items()}
        sets[which] = dict(n=len(got["now"]), broken=len(broke), **{k: dict(ok=len(ok[k]), broken_ok=sum(i in ok[k] for i in broke)) for k in got})
        for s in SETS[which]:
            table.append(dict(scenario=s.id, set=which, broken_pct=round(100 * cut_share(broke[s.id]), 1) if s.id in broke else "",
                              **{f"ok_{k}": int(s.id in ok[k]) for k in got}, **{f"wph_{k}": got[k][s.id]["wph"] for k in got}))
        say = lambda ids: ", ".join(f"{i} ({100 * cut_share(broke[i]):.1f} % broken off)" if i in broke else i for i in sorted(ids, key=lambda i: int(i[1:])))  # noqa: E731
        for a, b, what in (("first", "beams", "from the first place to the beams outside the blade"), ("beams", "now", "with the height sensor added")):
            lost, gained = [i for i in ok[a] if i not in ok[b]], [i for i in ok[b] if i not in ok[a]]
            if lost or gained:
                notes.append(f"{name}, {what}: " + "; ".join(x for x in (f"no longer passed: {say(lost)}" if lost else "", f"newly passed: {say(gained)}" if gained else "") if x) + ".")
    steps = {}
    for step, name in STEPS:
        geom, on = geometry(step)
        g = dict(P, **geom)
        cad = lay["first" if step == "first" else "simulator"]
        steps[step] = dict(name=name, r=round(1000 * g["r_sens"]), s=round(1000 * g["s_sens"]), height_sensor=on,
                           free=cad["line_free_of_fixed_parts_inside_the_chamber"] and (top["line_free_of_fixed_parts_inside_the_chamber"] or not on),
                           points_simulated=6 if on else 4, points_cad=cad["rim_points_seen"] + (2 if on and top["front_edge_seen"] else 0),
                           limit_pct=round(100 * limit(step), 1), c=sets["faults7"][step]["ok"], g=sets["faults6"][step]["ok"],
                           broken_ok=sets["faults7"][step]["broken_ok"],
                           centring_um=round(centring(r_sens=1000 * g["r_sens"], s_sens=1000 * g["s_sens"]), 1),
                           drift_um=round(drift(r_sens=1000 * g["r_sens"], s_sens=1000 * g["s_sens"])),
                           drift_left_pct=round(100 * (P["r_st"] - g["r_sens"]) / P["r_st"]))
    out = dict(steps=steps, n=sets["faults7"]["n"], broken=sets["faults7"]["broken"], tolerance_um=round(1e6 * P["tol_place"]),
               check=dict(time_s=round(check_time(P), 2), clearance_mm=round(1000 * clearance(P)), inside_mm=round(1000 * inside(P)),
                          inside_first_mm=round(1000 * inside(dict(P, **geometry("first")[0])))),
               height_sensor=dict(r=top["r"], band=top["band"], nearest=top["nearest_other_part"], wafer=top["wafer"][0]))
    row = lambda label, f: f"| {label} | " + " | ".join(str(f(steps[k])) for k, _ in STEPS) + " |"  # noqa: E731
    n, b = out["n"], out["broken"]
    text = ["# The light beams and the height sensor at the ports: three steps", "",
            "Simulation. Written by `python -m wafer_agent.beam_layout`; no model is called. Planner, rules and seeds are the same in all three columns.", "",
            "The counted runs of 2026-12-24 had the two light beams 440 mm from the robot axis and 100 mm to each side. `cad/beam_sight.json` showed that this",
            "place cannot be built: the line goes through the slit valve and its gate, and the blade hides the back edge of the wafer. The beams were moved to",
            f"{steps['now']['r']} mm and {steps['now']['s']} mm, outside the blade, where the CAD model lets them see both edges. From there they cannot see a break at the front or",
            f"at the back of the wafer. So every port got a height sensor in the lid, {top['r']:.0f} mm from the axis on the centre line. It tells the wafer from the blade by",
            f"its height. The nearest other part under it is `{top['nearest_other_part']['part']}`, {top['nearest_other_part']['from_wafer_top']} mm below the wafer top.", "",
            "| | " + " | ".join(name for _, name in STEPS) + " |", "|---|---|---|---|",
            row("Beams from the robot axis / to each side (mm)", lambda s: f"{s['r']} / {s['s']}"),
            row("Height sensor on the centre line", lambda s: "yes" if s["height_sensor"] else "no"),
            row("Can be built in the CAD model", lambda s: "yes" if s["free"] and s["points_cad"] == s["points_simulated"] else "no"),
            row("Rim points the simulator used", lambda s: s["points_simulated"]),
            row("Rim points the CAD model lets the sensors see", lambda s: s["points_cad"]),
            row("Largest straight break that passes unseen (% of the wafer)", lambda s: s["limit_pct"]),
            row(f"C1 to C100 passed (of {n})", lambda s: s["c"]),
            row(f"Of the {b} with a broken wafer", lambda s: s["broken_ok"]),
            row("G1 to G100 passed (of 100)", lambda s: s["g"]),
            row("Largest placement error, 30 wafers 0.5 mm off centre (um)", lambda s: s["centring_um"]),
            row("Largest placement error in a lot of 30 wafers while the theta encoder drifts 20 mdeg/min (um)", lambda s: s["drift_um"]), ""] + notes + [
            "", "C1 to C100 were known when the beams were moved and the height sensor was added, so the two later columns are not a blind test. The limit in",
            "per cent is a scan over every direction and depth of a straight break with the 1 mm tolerance of the check.", "",
            f"The stroke of a beam check was kept as it was tested ({out['check']['time_s']:.2f} s, {out['check']['clearance_mm']} mm between the wafer on the blade and a wafer in the chamber), so every",
            f"recorded run keeps its timing. At the turning point the beams now lie {out['check']['inside_mm']} mm inside the rim of the wafer (first place: {out['check']['inside_first_mm']} mm). A shorter",
            f"stroke would do. The placement tolerance is {out['tolerance_um']} um.", "",
            "The move has a price. The beams see a drift of the theta encoder at their own radius, and the robot corrects that part. Nearer to the robot they see",
            f"less of it: {steps['now']['drift_left_pct']} % of the drift is left at the chamber instead of {steps['first']['drift_left_pct']} %. In a lot of 30 wafers with 20 mdeg/min of drift and no",
            f"re-homing, the largest placement error is {steps['now']['drift_um'] / 1000:.2f} mm instead of {steps['first']['drift_um'] / 1000:.2f} mm. Both are far over the tolerance, and the alarm for a",
            "drift comes at the same wafer in the tool emulator (`tests/test_console.py`), but the wafers placed before it lie further off.", "",
            "Not modelled: sensor heads, mounts, windows and cables; a height sensor that is wrong; the notch of the wafer (1 mm), which the aligner has to keep",
            "away from the six rim points. The 3,000 runs with bad controllers were repeated with the sensors of the third column (`results/stress/hard.md`);",
            "the run of 2026-12-24 is kept in `results/stress/hard_first.md`.", ""]
    (OUT / "beam_layout.md").write_text("\n".join(text), encoding="utf-8", newline="\n")
    (OUT / "beam_layout.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (OUT / "beam_layout.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    print("\n".join(text))


if __name__ == "__main__":
    main()
