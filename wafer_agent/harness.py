"""Test harness: run every scenario with the agent and the baseline, write the results table, plots and the list
of wrong decisions.

  python -m wafer_agent.harness                    both policies, all scenarios
  python -m wafer_agent.harness --policy baseline  no API call needed
  python -m wafer_agent.harness --only S1,S4       a subset
  python -m wafer_agent.harness --replay           agent answers from the decision cache only (no API call)
  python -m wafer_agent.harness --report           rebuild table, plots and wrong_decisions.md from results.csv

Output in results/: results.csv (one row per scenario and policy), summary.csv, results.md, wrong_decisions.md,
fig_*.png, runs/<scenario>_<policy>.json (full recording for the replay page), llm_cache.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from .baseline import FcfsBaseline
from .beams7 import TOP
from .env import Env
from .runner import run_episode
from .scenarios import BY_ID, SCENARIOS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
COLS = ["scenario", "group", "title", "policy", "status", "wafers", "done", "scrapped", "held", "makespan_s", "wph",
        "robot_idle_s", "robot_idle_pct", "operator_time_s", "faults", "recovered", "contained", "needed_operator",
        "operator_pauses", "avoidable_pauses", "wrong_decisions", "tracking_matches_truth", "decisions", "llm_calls"]


def record(sc, res, env, extra=None):
    """Everything the replay page needs: scenario, steps, robot timeline, wafer events, process log."""
    tool = env.tool
    segs = []
    for s in tool.segments:
        d = {k: v for k, v in s.items() if k in ("kind", "t0", "T", "phi", "d", "sign", "why", "station", "dry")}
        if "prof" in s:
            d["prof"] = [[round(x, 6) for x in p] for p in s["prof"]]
        d["t0"], d["T"], d["phi"] = round(d["t0"], 4), round(d["T"], 4), round(d["phi"], 6)
        segs.append(d)
    steps = []
    for st in res["steps"]:
        o = st["obs"]
        state = dict(blade=[o["robot"]["blade_tracked_wafer"], o["robot"]["blade_sensor_present"]],
                     pm=[[c["tracked_wafer"], c["sensor_present"], c["process"], c["expected_remaining_s"], c["online"]]
                         for c in o["chambers"]],
                     done=o["wafers"]["done"], unaccounted=o["unaccounted_wafers"], unidentified=o["unidentified_at"])
        if "beams" in o:
            bm = o["beams"]
            state["beams"] = dict(blade=bm["blade"], inside=list(bm["inside"].values()), aside=bm["set_aside"], dead=bm["dead_ports"])
        steps.append({k: v for k, v in st.items() if k != "obs"} | {"mismatches": o["mismatches"], "state": state})
    return dict(scenario=sc.to_dict(), policy=res["policy"], status=res["status"], metrics=res["metrics"],
                steps=steps, log=res["log"], pauses=res["pauses"], wrong=res["wrong"], faults=res["faults"],
                held=res["held"], t_end=round(tool.t, 3),
                stations=[dict(name=s["name"], kind=s["kind"], angle=s["angle"]) for s in tool.P["stations"]],
                geom=dict({k: tool.P[k] for k in ("r_st", "r_ret", "L1", "L2", "R_w", "d_w", "z_stroke", "r_sens", "s_sens")},
                          **(dict(r_top=TOP["r"]) if getattr(env, "v7", False) and TOP["on"] else {})),         # the height sensor of version 7
                segments=segs, events=[[round(t, 3), w, list(loc)] for t, w, loc in tool.events],
                pm_log=[[i, w, round(a, 3), round(b, 3)] for i, w, a, b in tool.pm_log], **(extra or {}))


def run_one(sc, policy, runs_dir=None, verbose=False):
    env = Env(sc.params(), sc.faults, notes=sc.notes, beams=getattr(policy, "beams", False))

    def show(st):
        if verbose:
            flag = "" if st["verdict"] == "allow" else f"  [{st['verdict']} {st['rule']}]"
            print(f"    t={st['t0']:7.1f}  {st['executed']:18s} {st['reason']}{flag}")
    res = run_episode(env, policy, on_step=show)
    m = res["metrics"]
    row = dict(scenario=sc.id, group=sc.group, title=sc.title, policy=policy.name, status=res["status"],
               decisions=len(res["steps"]), llm_calls=sum(1 for s in res["steps"] if s["source"] == "llm"), **m)
    if runs_dir:
        runs_dir.mkdir(parents=True, exist_ok=True)
        extra = dict(agent=policy.stats()) if hasattr(policy, "stats") else None
        (runs_dir / f"{sc.id}_{policy.name}.json").write_text(json.dumps(record(sc, res, env, extra)), encoding="utf-8")
    return row, res


def make_policy(name, cache, replay, salt=""):
    if name == "baseline":
        return FcfsBaseline()
    from .agent import LlmAgent
    return LlmAgent(cache=cache, offline=replay, salt=salt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--policy", choices=["both", "agent", "baseline"], default="both")
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.report:
        from . import report
        report.build(out)
        return 0
    scs = [BY_ID[i] for i in a.only.split(",")] if a.only else SCENARIOS
    names = ["baseline", "agent"] if a.policy == "both" else [a.policy]
    cache = None
    if "agent" in names:
        from .agent import Cache
        cache = Cache(out / "llm_cache.json")
    csv_path = out / "results.csv"
    rows = {}
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as fh:
            rows = {(r["scenario"], r["policy"]): r for r in csv.DictReader(fh)}
    wrong_path = out / "wrong_decisions.json"
    wrong = json.loads(wrong_path.read_text(encoding="utf-8")) if wrong_path.exists() else {}
    for sc in scs:
        for name in names:
            t0 = time.time()
            print(f"{sc.id} {name}: {sc.title}", flush=True)
            policy = make_policy(name, cache, a.replay, salt=sc.id)
            row, res = run_one(sc, policy, out / "runs", a.verbose)
            rows[(sc.id, name)] = row
            wrong[f"{sc.id}|{name}"] = dict(wrong=res["wrong"], pauses=res["pauses"], faults=res["faults"])
            print(f"   {row['status']}: {row['done']}/{row['wafers']} wafers, {row['wph']} WPH, "
                  f"{row['operator_pauses']} pauses, {row['wrong_decisions']} wrong decisions "
                  f"({time.time() - t0:.1f} s)", flush=True)
            if cache:
                cache.save()
            order = {s.id: i for i, s in enumerate(SCENARIOS)}
            with open(csv_path, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=COLS)
                w.writeheader()
                for key in sorted(rows, key=lambda k: (order[k[0]], k[1] != "baseline")):
                    w.writerow({c: rows[key].get(c, "") for c in COLS})
            wrong_path.write_text(json.dumps(wrong, indent=1), encoding="utf-8")
    from . import report
    report.build(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
