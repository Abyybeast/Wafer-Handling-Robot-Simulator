"""Test runs and results of agent versions 4, 5 and 6 (docs/v4-test-plan.md, docs/v6-test-plan.md).

  python -m wafer_agent.v4 run notes v4 --k 0      live API calls; sets: dev, notes, test, random
  python -m wafer_agent.v4 run notes v4 --k 0 --replay    the same run from its recorded answers, no API call
  python -m wafer_agent.v4 run notes v5 --k 1      version 5 on the answers recorded for version 4, no API call
  python -m wafer_agent.v4 run notes2 v5 --k 1     version 5 live on the second note set (add --replay for no API call)
  python -m wafer_agent.v4 run messy v5 --k 1      version 5 live on the badly typed set (docs/messy-notes-plan.md)
  python -m wafer_agent.v4 run notes3 v6 --k 1     version 6 live; sets: dev6, notes, notes2, messy, notes3
  python -m wafer_agent.v4 run notes7 v7 --k 1     version 7 live; sets: dev7n, notes7, notes3, requests7, notes, notes2, messy
  python -m wafer_agent.v4 rules                   all sets with the three non-AI rules, no API call
  python -m wafer_agent.v4 recordings              make the recordings the replay page needs, no API call
  python -m wafer_agent.v4 summary                 results/v4/compare*.md, compare*.csv, trials.csv and plots, no API call

A run goes to results/v4/<set>_<controller>[_r<k>]/: results.csv, detail.json (pauses, refusals, faults, note
readings, broken orders, agent statistics), llm_cache.json, runs/ (recordings, kept local). A run that was cut off
goes on from its recorded answers.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .agent import Cache
from .baseline import FcfsBaseline
from .harness import COLS, OUT, run_one
from .note_keywords import parse_note
from .planner import PlanRule
from .rules import KeywordRule, SmartRule
from .messy import REAL
from .note_keywords7 import parse_note7
from .planner7 import PlanRule7
from .scenarios import (DEV, DEV6, DEV7N, FAULTS6, FAULTS7, MESSY, NOTES, NOTES2, NOTES3, NOTES7, RANDOM, REQUESTS7, SCENARIOS)
from .trials import success as base_success
from .versions import cost

V4 = OUT / "v4"
SETS = {"dev": DEV, "notes": NOTES, "notes2": NOTES2, "test": SCENARIOS, "random": RANDOM, "messy": MESSY,
        "dev6": DEV6, "notes3": NOTES3, "faults6": FAULTS6,
        "dev7n": DEV7N, "notes7": NOTES7, "requests7": REQUESTS7, "faults7": FAULTS7}
RULES = {"baseline": FcfsBaseline, "smart_rule": SmartRule, "keyword_rule": KeywordRule}
RULES6 = {"plan_keyword": lambda: PlanRule(parse=parse_note), "plan_rule": PlanRule,      # the planner of version 6 without the model
          "plan_only": lambda: PlanRule(beams=False), "beams_only": lambda: PlanRule(plan=False)}
RULES7 = {"plan_rule7": PlanRule7, "plan_keyword7": lambda: PlanRule7(parse=parse_note7),       # the planner of version 7 without the model
          "plan_keyword7_en": lambda: PlanRule7(parse=lambda text, t: parse_note7(ENGLISH.get(text, text), t))}      # and with every note translated for it
ALL_RULES = RULES | RULES6 | RULES7
AGENTS = ("v4", "v5", "v6", "v7")
ENGLISH = json.loads(Path(__file__).with_name("notes7_english.json").read_text(encoding="utf-8")) \
    if Path(__file__).with_name("notes7_english.json").exists() else {}        # translations by a separate session
EXTRA = ["notes", "notes_broken", "think_time_s"]
WORKERS = 6            # scenarios run side by side in a live run; each has its own simulator and agent
MESSY_USD = 6.0        # limit for the badly typed notes, on top of the runs before them
V6_USD = 4.0           # limit for all live runs of version 6 together
V7_USD = 9.6           # limit for all live runs of version 7 together. 8.0 until 2026-12-24; raised for the 48 older note scenarios (Q, H) that the first limit left out
MAX_USD = 14.0         # a live run stops when all recorded version-4 runs together reach this estimate


def success(r):
    """The definition of results/trials.md, and every order in the operator notes kept."""
    return base_success({k: str(v) for k, v in r.items()}) and int(r.get("notes_broken") or 0) == 0


def folder(which, controller, k=0):
    return V4 / (f"{which}_{controller}" + (f"_r{k}" if controller in AGENTS else ""))


class Budget:
    """Stops a live run before the money is gone: each scenario on the way counts with RESERVE until its cost is known."""
    RESERVE = 0.40          # US$; the dearest scenario so far cost less (results/v4/notes2_v5_r1/detail.json)

    def __init__(self, limit):
        self.limit, self.used, self.open, self.lock = limit, 0.0, 0, threading.Condition()

    def take(self):
        full = lambda: self.used + self.RESERVE * (self.open + 1) > self.limit
        with self.lock:
            self.lock.wait_for(lambda: not full() or not self.open)
            if full():
                raise SystemExit(f"stopped at about US${self.used:.2f} of US${self.limit:.2f}")
            self.open += 1

    def done(self, usd):
        with self.lock:
            self.open, self.used = self.open - 1, self.used + usd
            self.lock.notify_all()


def spent():
    out = 0.0
    for p in [*V4.glob("*_v4_*/detail.json"), *V4.glob("notes2_v5_*/detail.json")]:
        out += sum(cost(d["agent"]) for d in json.loads(p.read_text(encoding="utf-8")).values() if d.get("agent"))
    return out


def spent6(version="v6"):
    """Cost of every recorded run of version 6 (or 7), the runs to develop the prompt on included."""
    return sum(cost(d["agent"]) for p in V4.glob(f"*_{version}*/detail.json") for d in json.loads(p.read_text(encoding="utf-8")).values() if d.get("agent"))


def run(which, controller, k=0, replay=False, quiet=False, only=None):
    if which == "messy" and not REAL.exists():
        raise SystemExit("the real maintenance records are not there yet (docs/messy-notes-plan.md)")
    out = folder(which, controller, k)
    out.mkdir(parents=True, exist_ok=True)
    v5, v6, v7 = (controller == v for v in AGENTS[1:])
    on_v4 = v5 and which not in ("notes2", "messy")  # same prompts as version 4, so its recorded answers fit; a miss raises
    replay = replay or on_v4
    cache = Cache((folder(which, "v4", k) if on_v4 else out) / "llm_cache.json") if controller in AGENTS else None
    old = {}
    if cache and not on_v4 and (out / "detail.json").exists():
        old = json.loads((out / "detail.json").read_text(encoding="utf-8"))
    rows, detail, budget = {}, {}, Budget(V7_USD - spent6("v7") if v7 and not replay else V6_USD - spent6() if v6 and not replay else MESSY_USD)
    capped = (v6 or v7 or which == "messy") and not replay

    def one(sc):
        t0 = time.time()
        if controller in ALL_RULES:
            pol = ALL_RULES[controller]()
        else:
            from .agent4 import HybridAgent
            if capped:
                budget.take()
            elif not replay and spent() > MAX_USD:
                raise SystemExit(f"stopped: recorded runs cost about US${spent():.2f}, limit US${MAX_USD:.2f}")
            if v7:
                from .agent7 import PlanAgent7
                pol = PlanAgent7(cache=cache, offline=replay, strict=True, salt=f"{sc.id}#v7r{k}")
            elif v6:
                from .agent6 import PlanAgent
                pol = PlanAgent(cache=cache, offline=replay, strict=True, salt=f"{sc.id}#v6r{k}")
            else:
                pol = HybridAgent(cache=cache, offline=replay, strict=True, salt=f"{sc.id}#v4r{k}", faults="rule" if v5 else "model")
        row, res = run_one(sc, pol, out / "runs")
        agent = pol.stats() if hasattr(pol, "stats") else None
        if capped and agent:
            budget.done(cost(agent))
        if agent and not agent["api_calls"] and sc.id in old:          # replayed: keep the live run's statistics
            agent = old[sc.id]["agent"]
        src = Counter(s["source"] for s in res["steps"])
        think = [s["think_s"] for s in res["steps"] if s.get("think_s")]
        kept = Counter("kept" if s["executed"] == s["rule_action"] else "changed"
                       for s in res["steps"] if s.get("rule_action"))
        det = dict(pauses=res["pauses"], wrong=res["wrong"], faults=res["faults"],
                   broken=res["metrics"].get("broken", []), sources=dict(src), rule_move=dict(kept),
                   answers=len(think), longest_answer_s=max(think, default=None), agent=agent)
        if not quiet:
            print(f"{which} {controller} {sc.id}: {'ok  ' if success(row) else 'FAIL'} {row['done']}/{row['wafers']} wafers, "
                  f"{row['wph']} WPH, {row['operator_pauses']} pauses ({row['avoidable_pauses']} avoidable), "
                  f"{row['wrong_decisions']} wrong, {dict(src)}, {det['broken']} ({time.time() - t0:.0f} s)", flush=True)
        return sc.id, row, det

    live = cache is not None and not replay
    with ThreadPoolExecutor(WORKERS if live else 1) as pool:
        jobs = [pool.submit(one, sc) for sc in SETS[which] if not only or sc.id in only]
        try:
            for j in jobs:
                sid, rows[sid], detail[sid] = j.result()
        finally:                                             # keep every paid answer, also when a scenario failed
            pool.shutdown(wait=True, cancel_futures=True)
            if live:
                cache.save()
    with open(out / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS + EXTRA)
        w.writeheader()
        for s in (s for s in SETS[which] if s.id in rows):
            w.writerow({c: rows[s.id].get(c, "") for c in COLS + EXTRA})
    (out / "detail.json").write_text(json.dumps(detail, indent=1), encoding="utf-8")
    n = sum(success(r) for r in rows.values())
    print(f"{which} {controller}" + (f" run {k}" if cache else "") + f": {n}/{len(rows)} successful, "
          f"{st.mean(r['wph'] for r in rows.values()):.1f} wafers/h"
          + (f"; version {controller[1]} so far about US${spent6(controller):.2f}" if v6 or v7 else f"; all version-4 runs so far about US${spent():.2f}" if cache else ""),
          flush=True)


def load(which, controller, k=0):
    d = folder(which, controller, k)
    if not (d / "results.csv").exists():
        return None
    with open(d / "results.csv", newline="", encoding="utf-8") as fh:
        rows = {r["scenario"]: r for r in csv.DictReader(fh)}
    if len(rows) < len(SETS[which]):
        return None
    return rows, json.loads((d / "detail.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "rules", "recordings", "summary"])
    ap.add_argument("set", nargs="?", choices=sorted(SETS))
    ap.add_argument("controller", nargs="?", choices=[*AGENTS, *ALL_RULES])
    ap.add_argument("--k", type=int, default=0)
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--only", help="scenario ids with commas, to try a prompt; such a run is not counted")
    a = ap.parse_args()
    if a.cmd == "run":
        if not (a.set and a.controller):
            ap.error("run needs a set and a controller")
        run(a.set, a.controller, a.k, a.replay, only=a.only and a.only.split(","))
    elif a.cmd == "recordings":
        for which in ("notes3", "notes", "notes2", "messy", "notes7", "requests7"):          # the page shows agent version 7 (wafer_agent/build_demo.py SETS)
            run(which, "v7", 1, replay=True, quiet=True)
            run(which, "plan_keyword7_en" if which == "notes7" else "plan_keyword7", quiet=True)
        for which, c in (("test", "plan_rule7"), ("test", "baseline"), ("faults6", "plan_rule7"), ("faults6", "smart_rule"), ("faults7", "plan_rule7"), ("faults7", "smart_rule")):
            run(which, c, quiet=True)
    elif a.cmd == "rules":
        for which in ("test", "random", "notes", "notes2", "messy"):
            for c in RULES:
                run(which, c, quiet=True)
    else:
        from .v4_report import summary
        from .v6_report import summary6
        from .v7_report import summary7
        summary()
        summary6()
        summary7()
    sys.exit(0)
