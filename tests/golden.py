"""Golden cases shared by the Python tests and web/check.mjs (JS port must match the Python reference)."""
import json
import math
from pathlib import Path

from wafer_sim import cluster, motion, params, slip, trajectory as tr

OUT = Path(__file__).resolve().parents[1] / "web" / "golden.json"

CASES = [
    {"name": "default", "over": {}},
    {"name": "dual-serial", "over": {"robot": "Dual-arm", "flow": "Serial", "n_wafers": 30}},
    {"name": "single-cap2", "over": {"ll_cap": 2, "n_wafers": 12}},
    {"name": "dual-parallel-trap", "over": {"robot": "Dual-arm", "profile": "Trapezoid", "a_max": 2.5}},
    {"name": "faults", "over": {"f_offcenter": 0.4, "f_teach_dr": 0.3, "f_teach_dt": -0.2, "f_drift": 8,
                                "f_mu_drop": 0.08, "f_mu_drop_start": 400, "n_wafers": 30}},
    {"name": "slip-aware", "over": {"a_max": 4.0, "w_max": 300, "slip_aware": "On", "robot": "Dual-arm"}},
    {"name": "compliance", "over": {"compliance": "On", "f_n": 6, "n_wafers": 12}},
]


def build():
    out = {"profiles": [], "slip": [], "cluster": []}
    for (h, v, a, j) in [(0.48, 1.0, 2.0, 20.0), (3.0, 1.0, 2.0, 20.0), (1e-3, 1.0, 2.0, 20.0), (-0.3, 0.5, 4.0, 15.0)]:
        p = tr.double_s(h, v, a, j)
        q = tr.trapezoid(h, v, a)
        out["profiles"].append({"in": [h, v, a, j], "T": p.T, "Ttrap": q.T,
                                "mid": [float(x[0]) for x in p.eval(p.T * 0.37)]})
    P = params.load()
    for mu, kind, d in [(0.3, "rot", math.pi), (0.2, "rot", math.radians(144)), (0.15, "ext", 0.48),
                        (0.12, "rot", math.radians(72))]:
        r = slip.move_rot(P, d, mu_s=mu) if kind == "rot" else slip.move_ext(P, d, mu_s=mu)
        out["slip"].append({"mu": mu, "kind": kind, "d": d, "p_end": r["p_end"].tolist(), "lost": r["lost"],
                            "umax": float(r["util"].max())})
    Pc = params.load(compliance="On", f_n=6)
    r = slip.move_ext(Pc, 0.48, tail=0.3)
    out["slip"].append({"mu": None, "kind": "ext-compliance", "d": 0.48, "p_end": r["p_end"].tolist(),
                        "lost": r["lost"], "umax": float(r["util"].max())})
    for c in CASES:
        Pc = params.load(**c["over"])
        ct = cluster.ClusterTool(Pc, physics=True).run()
        m = ct.metrics()
        out["cluster"].append({
            "name": c["name"], "over": c["over"], "wph": m["wph"], "makespan": m["makespan"],
            "robot_util": m["robot_util"], "n_segments": len(ct.segments), "done": ct.done,
            "alarm": None if ct.alarm is None else ct.alarm["t"],
            "places": [[pl["t"], pl["station"], pl["err"][0], pl["err"][1]] for pl in ct.places],
        })
    return out


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=0))
    print("wrote", OUT)
