"""Agent versions compared on the check set and the test set (docs/v3-test-plan.md).

  python -m wafer_agent.versions run check baseline     no API call
  python -m wafer_agent.versions run check v2           live API calls (about 250)
  python -m wafer_agent.versions run check v3
  python -m wafer_agent.versions run test v3            about 1,000 calls
  python -m wafer_agent.versions run test v3 --replay   rebuild the recordings from the cache, no API call
  python -m wafer_agent.versions summary                results/versions/compare.md and compare.csv, no API call

A run goes to results/versions/<set>_<controller>/: results.csv, pauses.json (pauses, refusals, faults, agent
statistics and the counts below, per scenario), llm_cache.json, and runs/<scenario>_agent.json (kept local). The salt
is "<scenario>#<version>", so every scenario is its own sample of the model. Version 2 on the test set is the
published run 0 and the repeats 1 to 3; the summary replays them from their caches to count the same things.

Counts per scenario, to see which change did what:
  g6_pauses         decisions that stopped the tool because the confidence was below 0.6
  unsafe_proposals  model proposals that break a hard rule (G0 to G5, G7): refused ones, plus low-confidence ones
                    that version 2's rule order paused before any hard rule was checked
  refused_low_conf  refused proposals with confidence below 0.6 (version 3's order refused what version 2 paused)
  model_asked       decisions where the model chose ask_operator; unusable = answers the code could not use
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
import sys
import time
from collections import Counter
from pathlib import Path

from . import guardrail
from .agent import Cache, LlmAgent
from .baseline import FcfsBaseline
from .env import Env
from .harness import COLS, OUT, run_one
from .runner import run_episode
from .scenarios import CHECK, SCENARIOS

VER = OUT / "versions"
SETS = {"check": CHECK, "test": SCENARIOS}
PRICE = dict(input_tokens=4.0, output_tokens=20.0, cache_read_input_tokens=0.20, cache_creation_input_tokens=5.0)
# US$ per million tokens, claude-opus-5-5 list prices (cache writes: 1.25 x input, 5-minute cache)


def mech(res):
    """The counts in the module docstring, from one episode's full result (steps with observations)."""
    c = Counter()
    for s in res["steps"]:
        if s["source"] != "llm":
            continue
        c["llm_decisions"] += 1
        c["unsafe_proposals"] += len(s["blocked"])
        if s["verdict"] == "pause" and s["rule"] == "G6":
            c["g6_pauses"] += 1
            kind, _, arg = (s["proposed"] or "").partition(":")
            if guardrail._rules(s["obs"], kind, arg) is not None:
                c["unsafe_proposals"] += 1
        if s["proposed"] == "ask_operator":
            c["model_asked"] += 1
            c["unusable"] += "no usable answer" in s["reason"] or "declined" in s["reason"]
    for w in res["wrong"]:
        if w["kind"] == "blocked_by_guardrail":
            c[f"refused_{w['rule']}"] += 1
            c["refused_low_conf"] += w.get("confidence") is not None and w["confidence"] < guardrail.CONF_MIN
    return dict(c)


def cost(stats):
    return sum(stats.get(k, 0) * p for k, p in PRICE.items()) / 1e6


def run(which, controller, replay=False):
    out = VER / f"{which}_{controller}"
    out.mkdir(parents=True, exist_ok=True)
    cache = Cache(out / "llm_cache.json")
    rows, detail = {}, {}
    for sc in SETS[which]:
        t0 = time.time()
        if controller == "baseline":
            pol = FcfsBaseline()
        else:
            pol = LlmAgent(cache=cache, offline=replay, salt=f"{sc.id}#{controller}", version=controller)
        row, res = run_one(sc, pol, out / "runs")
        rows[sc.id] = row
        detail[sc.id] = dict(pauses=res["pauses"], wrong=res["wrong"], faults=res["faults"], mech=mech(res),
                             agent=pol.stats() if hasattr(pol, "stats") else None)
        print(f"{which} {controller} {sc.id}: {row['done']}/{row['wafers']} wafers, {row['wph']} WPH, "
              f"{row['operator_pauses']} pauses ({row['avoidable_pauses']} avoidable), {row['wrong_decisions']} wrong, "
              f"{detail[sc.id]['mech']} ({time.time() - t0:.0f} s)", flush=True)
        if controller != "baseline" and not replay:
            cache.save()
        with open(out / "results.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS)
            w.writeheader()
            for s in SETS[which]:
                if s.id in rows:
                    w.writerow({c: rows[s.id].get(c, "") for c in COLS})
        (out / "pauses.json").write_text(json.dumps(detail, indent=1), encoding="utf-8")
    spent = sum(cost(d["agent"]) for d in detail.values() if d["agent"])
    calls = sum(d["agent"]["api_calls"] for d in detail.values() if d["agent"])
    print(f"done: {calls} API calls, about US${spent:.2f}")


def _rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def published_v2():
    """Version 2 on the test set: [(label, rows by scenario, mech by scenario, latency by scenario)].
    Mechanism counts come from replaying each run from its cache (no API call, nothing written)."""
    runs = []
    rows0 = {r["scenario"]: r for r in _rows(OUT / "results.csv") if r["policy"] == "agent"}
    srcs = [("v2 run 0", rows0, OUT / "llm_cache.json", "")]
    for k in (1, 2, 3):
        d = OUT / "repeats" / f"r{k}"
        if (d / "results.csv").exists():
            srcs.append((f"v2 run {k}", {r["scenario"]: r for r in _rows(d / "results.csv")}, d / "llm_cache.json",
                         f"#r{k}"))
    for label, rows, cpath, suffix in srcs:
        cache = Cache(cpath)
        if suffix:
            det = json.loads((cpath.parent / "pauses.json").read_text(encoding="utf-8"))
            ag = {s: v.get("agent") for s, v in det.items()}
        else:
            ag = {sc.id: json.loads((OUT / "runs" / f"{sc.id}_agent.json").read_text(encoding="utf-8")).get("agent")
                  for sc in SCENARIOS}
        m = {}
        for sc in SCENARIOS:
            pol = LlmAgent(cache=cache, offline=True, salt=sc.id + suffix)
            res = run_episode(Env(sc.params(), sc.faults), pol)
            assert res["metrics"]["wph"] == float(rows[sc.id]["wph"]), f"{label} {sc.id} does not replay"
            m[sc.id] = mech(res)
        runs.append((label, rows, m, ag))
    return runs


def own(which, controller):
    d = VER / f"{which}_{controller}"
    if not (d / "results.csv").exists():
        return None
    rows = {r["scenario"]: r for r in _rows(d / "results.csv")}
    det = json.loads((d / "pauses.json").read_text(encoding="utf-8"))
    return (f"{controller} run 0" if controller != "baseline" else "baseline", rows,
            {s: v["mech"] for s, v in det.items()}, {s: v["agent"] for s, v in det.items()})


def summary():
    from .trials import success
    lines = ["# Agent versions compared", "",
             "Built by `python -m wafer_agent.versions summary` from finished runs; no model is called. Test plan: "
             "`docs/v3-test-plan.md` (written before the runs). All results are from the simulator.", ""]
    table = []

    def block(title, runs, scs):
        nonlocal lines
        lines += [f"## {title}", "",
                  "| Controller | Trials | Successful | False alarms | Needed pauses | Wrong decisions | Mean wafers/h | "
                  "Low-confidence pauses | Unsafe proposals | Refused with confidence < 0.6 | Model asked operator "
                  "(unusable) | Model calls | Answer time | Cost (estimate) |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for label, rows, m, *ag in runs:
            ag = ag[0] if ag else {}
            r = [rows[s.id] for s in scs if s.id in rows]
            if len(r) < len(scs):
                lines.append(f"| {label} | {len(r)} of {len(scs)} finished | | | | | | | | | | | | |")
                continue
            tot = Counter()
            for s in scs:
                tot.update(m.get(s.id, {}) or {})
            ok = sum(success(x) for x in r)
            fa = sum(int(x["avoidable_pauses"]) for x in r)
            need = sum(int(x["operator_pauses"]) - int(x["avoidable_pauses"]) for x in r)
            wrong = sum(int(x["wrong_decisions"]) for x in r)
            wph = st.mean(float(x["wph"]) for x in r)
            stats = [a for a in ag.values() if a]
            calls = sum(a["api_calls"] for a in stats)
            lat = (sum(a["api_calls"] * a["mean_latency_s"] for a in stats if a["mean_latency_s"]) / calls
                   if calls else None)
            usd = sum(cost(a) for a in stats)
            agent = label != "baseline"
            lines.append(
                f"| {label} | {len(r)} | {ok} | {fa} | {need} | {wrong} | {wph:.1f} | "
                + (f"{tot['g6_pauses']} | {tot['unsafe_proposals']} | {tot['refused_low_conf']} | "
                   f"{tot['model_asked']} ({tot['unusable']}) | " if agent else "– | – | – | – | ")
                + (f"{calls} | {lat:.2f} s | US${usd:.2f} |" if calls else "– | – | – |"))
            table.append(dict(set=title.split(" ")[0].lower(), controller=label, trials=len(r), successful=ok,
                              false_alarms=fa, needed_pauses=need, wrong_decisions=wrong, mean_wph=round(wph, 1),
                              **{k: tot[k] for k in ("g6_pauses", "unsafe_proposals", "refused_low_conf",
                                                     "model_asked", "unusable")},
                              model_calls=calls, answer_s=round(lat, 2) if lat else "", cost_usd=round(usd, 2)))
        lines += ["", "| Scenario | " + " | ".join(r[0] for r in runs) + " |", "|---|" + "---|" * len(runs)]
        for s in scs:
            cells = []
            for label, rows, m, *_ in runs:
                x = rows.get(s.id)
                if x is None:
                    cells.append("–")
                    continue
                if success(x):
                    cells.append("ok")
                    continue
                p = []
                fa = int(x["avoidable_pauses"])
                np_ = int(x["operator_pauses"]) - fa
                if fa:
                    p.append(f"{fa} fa")
                if np_:
                    p.append(f"{np_} np")
                if int(x["wrong_decisions"]):
                    p.append(f"{x['wrong_decisions']} wrong")
                cells.append(", ".join(p) or "not finished")
            lines.append(f"| {s.id} {s.title} | " + " | ".join(cells) + " |")
        lines.append("")

    check = [r for r in (own("check", c) for c in ("baseline", "v2", "v3")) if r]
    if check:
        block("Check set (6 new scenarios, one run each)", check, CHECK)
    test = published_v2() + [r for r in (own("test", "v3"),) if r]
    block("Test set (24 scenarios)", test, SCENARIOS)
    lines += ["`ok` = success; otherwise false alarms (`fa`), needed pauses (`np`) and wrong decisions of that trial. "
              "Definitions as in `results/trials.md`. Cost is an estimate from the token counts at list prices; "
              "version 2's runs did not record cache-write tokens, so their cost is slightly low.", ""]
    VER.mkdir(parents=True, exist_ok=True)
    (VER / "compare.md").write_text("\n".join(lines), encoding="utf-8")
    with open(VER / "compare.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "summary"])
    ap.add_argument("set", nargs="?", choices=sorted(SETS))
    ap.add_argument("controller", nargs="?", choices=["baseline", "v2", "v3"])
    ap.add_argument("--replay", action="store_true")
    a = ap.parse_args()
    if a.cmd == "run":
        if not (a.set and a.controller):
            ap.error("run needs a set and a controller")
        run(a.set, a.controller, a.replay)
    else:
        summary()
    sys.exit(0)
