"""Repeat runs of the agent, to measure the run-to-run spread of the model.

  python -m wafer_agent.repeat run 1          one more full agent run, written to results/repeats/r1/
  python -m wafer_agent.repeat run 1 --only S1,S2
  python -m wafer_agent.repeat summary        results/repeats/spread.csv and spread.md from all runs found

Each repeat has its own answer cache (salt "<scenario>#r<k>"), so it is a fresh sample of the model. The published
run in results/ counts as run 0. The baseline is deterministic and is not repeated.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
import sys
import time
from pathlib import Path

from .agent import Cache, LlmAgent
from .harness import COLS, OUT, run_one
from .scenarios import BY_ID, SCENARIOS

REP = OUT / "repeats"
KEYS = ["wph", "done", "operator_pauses", "avoidable_pauses", "recovered", "contained", "needed_operator", "wrong_decisions"]


def run(k, only=""):
    out = REP / f"r{k}"
    out.mkdir(parents=True, exist_ok=True)
    cache = Cache(out / "llm_cache.json")
    path = out / "results.csv"
    rows, detail = {}, {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as fh:
            rows = {r["scenario"]: r for r in csv.DictReader(fh)}
    if (out / "pauses.json").exists():
        detail = json.loads((out / "pauses.json").read_text(encoding="utf-8"))
    for sc in ([BY_ID[i] for i in only.split(",")] if only else SCENARIOS):
        if sc.id in rows and not only:
            continue                                   # resume after an interrupted run
        t0 = time.time()
        pol = LlmAgent(cache=cache, salt=f"{sc.id}#r{k}")
        row, res = run_one(sc, pol, out / "runs")
        rows[sc.id] = row | dict(llm_calls=pol.calls)
        detail[sc.id] = dict(pauses=res["pauses"], wrong=res["wrong"], faults=res["faults"], agent=pol.stats())
        print(f"r{k} {sc.id}: {row['done']}/{row['wafers']} wafers, {row['wph']} WPH, {row['operator_pauses']} pauses, "
              f"{row['wrong_decisions']} wrong ({time.time() - t0:.0f} s)", flush=True)
        cache.save()
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS)
            w.writeheader()
            for s in SCENARIOS:
                if s.id in rows:
                    w.writerow({c: rows[s.id].get(c, "") for c in COLS})
        (out / "pauses.json").write_text(json.dumps(detail, indent=1), encoding="utf-8")


def load():
    with open(OUT / "results.csv", newline="", encoding="utf-8") as fh:
        pub = list(csv.DictReader(fh))
    base = {r["scenario"]: r for r in pub if r["policy"] == "baseline"}
    runs = {0: {r["scenario"]: r for r in pub if r["policy"] == "agent"}}
    for d in sorted(REP.glob("r*")):
        if (d / "results.csv").exists():
            with open(d / "results.csv", newline="", encoding="utf-8") as fh:
                runs[int(d.name[1:])] = {r["scenario"]: r for r in csv.DictReader(fh)}
    return base, runs


def summary():
    base, runs = load()
    full = [k for k in runs if len(runs[k]) == len(SCENARIOS)]
    lines, rows = [], []
    for sc in SCENARIOS:
        v = [float(runs[k][sc.id]["wph"]) for k in full]
        p = [int(float(runs[k][sc.id]["operator_pauses"])) for k in full]
        d = [int(float(runs[k][sc.id]["done"])) for k in full]
        b = float(base[sc.id]["wph"])
        rows.append(dict(scenario=sc.id, group=sc.group, baseline_wph=b, agent_wph_mean=round(st.mean(v), 2), agent_wph_min=min(v),
                         agent_wph_max=max(v), agent_wph_sd=round(st.stdev(v), 2) if len(v) > 1 else "",
                         runs_faster=sum(x > b + 0.5 for x in v), runs_slower=sum(x < b - 0.5 for x in v), baseline_pauses=base[sc.id]["operator_pauses"],
                         agent_pauses=" ".join(map(str, p)), agent_done=" ".join(map(str, d)), baseline_done=base[sc.id]["done"]))
    REP.mkdir(parents=True, exist_ok=True)
    with open(REP / "spread.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tot = []
    for k in full:
        r = runs[k].values()
        tot.append(dict(run=k, mean_wph=round(st.mean(float(x["wph"]) for x in r), 1),
                        mean_wph_no_fault=round(st.mean(float(x["wph"]) for x in r if x["group"] == "normal"), 1),
                        **{q: int(sum(float(x[q]) for x in r)) for q in KEYS[1:]}))
    with open(REP / "spread_runs.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tot[0]))
        w.writeheader()
        w.writerows(tot)
    br = base.values()
    lines += [f"# Run-to-run spread of the agent ({len(full)} runs of 24 scenarios)", "",
              "Run 0 is the published run in `results/`; the others are in `results/repeats/r<k>/`. Same prompt, same seeds,",
              "fresh model answers. The baseline is deterministic. Built by `python -m wafer_agent.repeat summary`.", "",
              "| Run | Mean wafers/h | No-fault wafers/h | Wafers done | Operator pauses | Avoidable | Recovered | Contained | Stopped for operator | Wrong decisions |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for t in tot:
        lines.append(f"| {t['run']} | {t['mean_wph']} | {t['mean_wph_no_fault']} | {t['done']} | {t['operator_pauses']} | {t['avoidable_pauses']} | "
                     f"{t['recovered']} | {t['contained']} | {t['needed_operator']} | {t['wrong_decisions']} |")
    lines.append(f"| baseline | {st.mean(float(x['wph']) for x in br):.1f} | {st.mean(float(x['wph']) for x in br if x['group'] == 'normal'):.1f} | "
                 f"{int(sum(float(x['done']) for x in br))} | {int(sum(float(x['operator_pauses']) for x in br))} | "
                 f"{int(sum(float(x['avoidable_pauses']) for x in br))} | {int(sum(float(x['recovered']) for x in br))} | "
                 f"{int(sum(float(x['contained']) for x in br))} | {int(sum(float(x['needed_operator']) for x in br))} | "
                 f"{int(sum(float(x['wrong_decisions']) for x in br))} |")
    lines += ["", "| Scenario | Baseline wafers/h | Agent mean | min | max | sd | Runs faster / slower | Agent pauses per run | Baseline pauses | Agent wafers done per run |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['scenario']} | {r['baseline_wph']} | {r['agent_wph_mean']} | {r['agent_wph_min']} | {r['agent_wph_max']} | {r['agent_wph_sd']} | "
                     f"{r['runs_faster']} / {r['runs_slower']} | {r['agent_pauses']} | {r['baseline_pauses']} | {r['agent_done']} |")
    (REP / "spread.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "summary"])
    ap.add_argument("k", nargs="?", type=int, default=1)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    run(a.k, a.only) if a.cmd == "run" else summary()
    sys.exit(0)
