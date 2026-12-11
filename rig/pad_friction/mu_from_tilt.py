"""Static friction coefficient of a wafer on the end-effector pads from tilting-plane trials.

    python rig/pad_friction/mu_from_tilt.py measurements.csv [--min-n 10]

mu = tan(theta) per trial; per condition: n, mean, sigma, design value mean - 2 sigma, outliers beyond 3 sigma.
Writes results.json beside the CSV. See PROCEDURE.md for the method and the CSV format.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


def analyse(rows: list[dict], min_n: int = 10) -> dict:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        theta = float(r["angle_deg"])
        if not 0.0 < theta < 89.0:
            raise ValueError(f"trial {r.get('trial')}: angle {theta} deg is outside 0 to 89 deg")
        by[r["condition"].strip().lower()].append({**r, "mu": math.tan(math.radians(theta))})
    out = {}
    for cond, trials in by.items():
        mu = [t["mu"] for t in trials]
        n = len(mu)
        res = {"n": n, "environments": sorted({t.get("environment", "") for t in trials})}
        if n < min_n:
            res["error"] = f"{n} trials, at least {min_n} needed"
            out[cond] = res
            continue
        m, s = statistics.fmean(mu), statistics.stdev(mu)
        res.update(mean=m, sigma=s, cv=s / m, design=m - 2 * s, min=min(mu), max=max(mu),
                   outliers=[{"trial": t.get("trial"), "wafer": t.get("wafer"), "mu": t["mu"]}
                             for t in trials if abs(t["mu"] - m) > 3 * s])
        out[cond] = res
    if "new" in out and "worn" in out and "mean" in out["new"] and "mean" in out["worn"]:
        out["drop_new_to_worn"] = out["new"]["mean"] - out["worn"]["mean"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--min-n", type=int, default=10)
    a = ap.parse_args(argv)
    with a.csv.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    res = analyse(rows, a.min_n)
    for cond, r in res.items():
        if not isinstance(r, dict):
            print(f"{cond}: {r:.3f}")
        elif "error" in r:
            print(f"{cond}: {r['error']}")
        else:
            print(f"{cond}: n {r['n']}, mean {r['mean']:.3f}, sigma {r['sigma']:.3f}, design (mean - 2 sigma) "
                  f"{r['design']:.3f}, outliers {len(r['outliers'])}")
    (a.csv.parent / "results.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
