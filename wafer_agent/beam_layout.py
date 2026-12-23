"""What the fault results of agent version 7 become with a beam layout that fits the CAD model. Not a counted run.

The counted runs (docs/v7-test-plan.md) use the simulator's beams: 440 mm from the robot axis, 100 mm to each side of the line of
travel. cad/beam_sight.json shows with the solids of the CAD model that this place cannot be built: the line goes through the slit
valve and its gate, and the blade hides the back edge of the wafer. The candidate there that sees both edges stands 345 mm from the
axis and 138 mm to each side, outside the blade. Its four rim points lie 67 degrees to each side of travel instead of 42, so a
straight break of up to 25.7 % of the wafer can pass unseen, where the simulated layout misses at most 11 %.

This script runs the two fault sets again with that layout and nothing else changed: same planner, same rules, same seeds. The
planner and the beams are not tuned to it. No model is called.

  python -m wafer_agent.beam_layout        writes results/v4/beam_layout.md and beam_layout.csv
"""
from __future__ import annotations

import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from wafer_sim import params

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "v4"
SIGHT = ROOT / "cad" / "beam_sight.json"


def cut_share(k):
    """Share of the wafer area that a straight break at k times the radius from the centre takes off."""
    return (math.acos(k) - k * math.sqrt(1 - k * k)) / math.pi


def layout(name="outside_blade"):
    lay = next(l for l in json.loads(SIGHT.read_text(encoding="utf-8"))["layouts"] if l["id"] == name)
    return dict(r_sens=lay["r"] / 1000.0, s_sens=lay["s"] / 1000.0), lay


def run(which, geom):
    """Every scenario of a fault set with planner and beams of version 7 and the given beam place: {id: row}."""
    from .harness import run_one
    from .v4 import ALL_RULES, SETS
    load = params.load
    params.load = lambda **kw: dict(load(**kw), **geom)         # the tool and the planner both read the moved beams
    try:
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(lambda sc: run_one(sc, ALL_RULES["plan_rule7"]())[0], SETS[which]))
    finally:
        params.load = load
    return {r["scenario"]: r for r in rows}


def centring(**mm):
    """Largest placement error (um) at the process modules for 30 wafers that come in 0.5 mm off centre (as studies/run_all.py)."""
    from wafer_sim import cluster
    tool = cluster.ClusterTool(params.load(f_offcenter=0.5, n_wafers=30, **mm), physics=True).run()
    return max(math.hypot(*p["err"]) for p in tool.places if p["is_pm"]) * 1e6


def main():
    from .beams import check_time, clearance
    from .v4 import SETS, folder, success
    geom, lay = layout()
    P = dict(params.load(), **geom)
    head = ["# Fault results with a beam layout that fits the CAD model", "",
            "Simulation, and not a counted run. The counted runs of version 7 use the simulator's beams (440 mm from the robot axis, 100 mm to",
            "each side). `cad/beam_sight.json` shows that this place cannot be built with the valve and the blade of the CAD model. Here the two",
            f"fault sets are run again with the candidate that can: {lay['r']:.0f} mm from the axis, {lay['s']:.0f} mm to each side, outside the blade.",
            "Planner, rules and seeds are unchanged and nothing was tuned to the new place. Written by `python -m wafer_agent.beam_layout`.", "",
            f"With this layout the largest straight break that can pass unseen is {lay['largest_missed_break_pct']} % of the wafer (simulated layout: 11 %). A beam check",
            f"takes {check_time(P):.2f} s and leaves {1000 * clearance(P):.0f} mm between the wafer on the blade and a wafer in the chamber.", "",
            "| Set | Passed, simulated layout | Passed, layout that fits | Broken wafers | Of these passed, simulated | Of these passed, layout that fits |", "|---|---|---|---|---|---|"]
    rows, notes, table = [], [], []
    for which, name in (("faults7", "C1 to C100"), ("faults6", "G1 to G100")):
        was = {r["scenario"]: r for r in csv.DictReader((folder(which, "plan_rule7") / "results.csv").open(encoding="utf-8"))}
        now = run(which, geom)
        broke = {s.id: next(f.factor for f in s.faults if f.kind == "broken") for s in SETS[which] if any(f.kind == "broken" for f in s.faults)}
        ok0, ok1 = [i for i in was if success(was[i])], [i for i in now if success(now[i])]
        rows.append(f"| {name} | {len(ok0)} of {len(was)} | {len(ok1)} of {len(now)} | {len(broke)} | {sum(i in ok0 for i in broke)} | {sum(i in ok1 for i in broke)} |")
        for s in SETS[which]:
            table.append(dict(scenario=s.id, set=which, broken_pct=round(100 * cut_share(broke[s.id]), 1) if s.id in broke else "",
                              ok_simulated=int(s.id in ok0), ok_fits=int(s.id in ok1), wph_simulated=was[s.id]["wph"], wph_fits=now[s.id]["wph"]))
        say = lambda ids: ", ".join(f"{i} ({100 * cut_share(broke[i]):.1f} % broken off)" if i in broke else i for i in sorted(ids, key=lambda i: int(i[1:])))  # noqa: E731
        lost, gained = [i for i in ok0 if i not in ok1], [i for i in ok1 if i not in ok0]
        if lost or gained:
            notes.append(f"{name}: " + "; ".join(x for x in (f"no longer passed: {say(lost)}" if lost else "", f"newly passed: {say(gained)}" if gained else "") if x) + ".")
    c0, c1, tol = centring(), centring(r_sens=lay["r"], s_sens=lay["s"]), 1e6 * params.load()["tol_place"]
    notes += ["", "Wafer centring uses the same beams. For 30 wafers that come in 0.5 mm off centre (the case of `studies/run_all.py`), the largest",
              f"placement error at the process modules is {c0:.1f} um with the simulated layout and {c1:.1f} um with the layout that fits. The tolerance is {tol:.0f} um."]
    text = head + rows + [""] + notes + ["", "The 3,000 runs with bad controllers (results/stress/hard.md) were not repeated with this layout.", ""]
    (OUT / "beam_layout.md").write_text("\n".join(text), encoding="utf-8", newline="\n")
    with (OUT / "beam_layout.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    print("\n".join(text))


if __name__ == "__main__":
    main()
