"""Builds results/v4/compare.md, compare.csv and trials.csv from finished runs (python -m wafer_agent.v4 summary).
No model is called and nothing is simulated."""
from __future__ import annotations

import csv
import json
import statistics as st

from .scenarios import NOTES, RANDOM, SCENARIOS
from .trials import load_runs
from .v4 import V4, load, success
from .versions import cost

NAME = {"baseline": "Simple rule (`baseline`)", "smart_rule": "Smart rule (`smart_rule`)",
        "keyword_rule": "Smart rule + keyword reader (`keyword_rule`)", "v4": "Agent v4", "v5": "Agent v5"}


def _num(r, k):
    return float(r.get(k) or 0)


def stats(rows, detail=None):
    """One run in numbers. rows: scenario -> csv row; detail: scenario -> dict with 'agent' and 'sources'."""
    rs = list(rows.values())
    out = dict(trials=len(rs), ok=sum(success(r) for r in rs), alarms=sum(int(r["avoidable_pauses"]) for r in rs),
               needed=sum(int(r["operator_pauses"]) - int(r["avoidable_pauses"]) for r in rs),
               wrong=sum(int(r["wrong_decisions"]) for r in rs), broken=sum(int(r.get("notes_broken") or 0) for r in rs),
               wph=st.mean(_num(r, "wph") for r in rs))
    ag = [d["agent"] for d in (detail or {}).values() if d.get("agent")]
    if ag:
        src = [d["sources"] for d in detail.values()]
        steps = sum(sum(s.values()) for s in src)
        out |= dict(calls=sum(d["answers"] for d in detail.values()), usd=sum(cost(a) for a in ag),
                    share=100 * (steps - sum(s.get("rule", 0) for s in src)) / steps,
                    kept=sum(d["rule_move"].get("kept", 0) for d in detail.values()),
                    changed=sum(d["rule_move"].get("changed", 0) for d in detail.values()),
                    slowest=max((d["longest_answer_s"] or 0) for d in detail.values()))
    return out


def _older():
    """Versions 2 and 3 on the test set, with the answer time added to each run's length (worst case)."""
    out = []
    for label, rows, lat in load_runs():
        if label == "baseline":
            continue
        s = stats(rows)
        s["wph_charged"] = st.mean(
            3600 * int(r["done"]) / (_num(r, "makespan_s") + lat[i][0] * (lat[i][1] or 0)) for i, r in rows.items())
        out.append((label.replace("agent v2 run", "Agent v2, run").replace("agent v3 run", "Agent v3, run"), s))
    return out


def _runs(which, controllers):
    out = []
    for c in controllers:
        for k in ((1, 2, 3) if c in ("v4", "v5") else (0,)):
            got = load(which, c, k)
            if got:
                out.append((c, k, got[0], got[1]))
    return out


def _table(runs, notes=False):
    head = ["Controller", "Trials", "Successful"] + (["Broken orders"] if notes else []) + [
        "False alarms", "Needed pauses", "Wrong decisions", "Mean wafers/h", "Steps by the model", "Model kept / changed the rule's move",
        "Slowest answer"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for c, k, rows, det in runs:
        s = stats(rows, det)
        ai = "calls" in s
        row = [NAME[c] + (f", run {k}" if k else ""), s["trials"], f"**{s['ok']}**"] + ([s["broken"]] if notes else []) + [
            s["alarms"], s["needed"], s["wrong"], f"{s['wph']:.1f}", f"{s['share']:.0f} %" if ai else "–",
            f"{s['kept']} / {s['changed']}" if ai else "–", f"{s['slowest']:.1f} s" if ai and s["calls"] else "–"]
        lines.append("| " + " | ".join(map(str, row)) + " |")
    return lines


def _cell(row, det):
    if success(row):
        return "ok"
    why = []
    if int(row.get("notes_broken") or 0):
        why.append(f"{row['notes_broken']} broken")
    if int(row["avoidable_pauses"]):
        why.append(f"{row['avoidable_pauses']} fa")
    if int(row["wrong_decisions"]):
        why.append(f"{row['wrong_decisions']} wrong")
    return ", ".join(why) or "not finished"


def _by_scenario(runs, scs):
    head = ["Scenario"] + [{"baseline": "simple", "smart_rule": "smart", "keyword_rule": "keyword"}.get(c, f"{c} r{k}")
                           for c, k, _, _ in runs]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for s in scs:
        lines.append("| " + " | ".join([f"{s.id} {s.title}"] + [_cell(r[s.id], d[s.id]) for _, _, r, d in runs]) + " |")
    return lines


def summary():
    rules = ["baseline", "smart_rule"]
    notes = _runs("notes", ["smart_rule", "keyword_rule", "v4", "v5"])
    rand = _runs("random", rules + ["v4", "v5"])
    test = _runs("test", rules + ["v4", "v5"])
    old = _older()
    first = V4 / "test_v4_before-fix"
    before = None
    if (first / "results.csv").exists():
        with open(first / "results.csv", newline="", encoding="utf-8") as fh:
            before = {r["scenario"]: r for r in csv.DictReader(fh)}
    L = ["# Agent versions 4 and 5 against three non-AI rules", "",
         "Built by `python -m wafer_agent.v4 summary` from finished runs; no model is called. Test plan, written before the "
         "first run, and the two changes made after it: `docs/v4-test-plan.md`. All results are from the simulator.", "",
         "Version 4: the smart rule plans, the model reads operator notes and decides when a note is in force or a sensor "
         "disagrees. Version 5: the same, but with no note in force the smart rule handles faults alone. The model's answer "
         "time runs on the simulated clock in both.", "",
         "## Operator notes (16 scenarios)", "",
         "A trial counts as successful when the lot finishes with no false alarm and no wrong decision, and every order in "
         "the notes is kept. The smart rule cannot see notes; the keyword reader is the fair opponent. Version 5 replays "
         "version 4's recorded answers.", ""]
    L += _table(notes, notes=True) + [""] + _by_scenario(notes, NOTES)
    L += ["", "## Random faults (40 scenarios drawn by code, no notes)", "",
          "Version 5 makes no model call here, so its result is the smart rule's by construction.", ""]
    L += _table(rand)
    bad = [s for s in RANDOM if any(not success(r[s.id]) for c, _, r, _ in rand if c != "baseline")]
    L += ["", "Scenarios where a controller other than the simple rule failed:", ""] + _by_scenario(rand, bad)
    L += ["", "## Test set (the 24 scenarios of version 2, no notes)", "",
          "The smart rule was written with these scenarios known. Two errors in version 4 were found here and fixed, so "
          "version 4's score on this set is not blind either.", ""]
    L += _table(test)
    if before:
        s = stats(before)
        L += ["", f"Version 4 before the fix (one run, not in the table): {s['ok']} of 24 successful, {s['alarms']} false alarms, "
                  f"{s['wrong']} wrong decisions, {s['wph']:.1f} wafers/h."]
    L += ["", "Versions 2 and 3 asked the model for almost every move and their answer time was not on the clock:", "",
          "| Controller | Successful | False alarms | Wafers/h as reported | Wafers/h with answer time added |", "|---|---|---|---|---|"]
    L += [f"| {n} | {s['ok']} of {s['trials']} | {s['alarms']} | {s['wph']:.1f} | {s['wph_charged']:.1f} |" for n, s in old]
    L += ["", "The last column is calculated afterwards: the sum of the recorded answer times is added to the length of each "
              "run, as if the robot had waited for every answer and no process had gone on. It is a worst case.", "",
          "Scenarios where a controller other than the simple rule failed:", ""]
    bad = [s for s in SCENARIOS if any(not success(r[s.id]) for c, _, r, _ in test if c != "baseline")]
    L += _by_scenario(test, bad)
    usd = sum(cost(d["agent"]) for p in V4.glob("*_v4_*/detail.json")
              for d in json.loads(p.read_text(encoding="utf-8")).values() if d.get("agent"))
    calls = sum(d["answers"] for p in V4.glob("*_v4_*/detail.json")
                for d in json.loads(p.read_text(encoding="utf-8")).values())
    L += ["", f"fa = false alarm. All version-4 runs together: {calls} model answers, about US${usd:.2f} (estimate from token "
              "counts and list prices).", ""]
    (V4 / "compare.md").write_text("\n".join(L), encoding="utf-8", newline="\n")

    with open(V4 / "compare.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["set", "controller", "run", "trials", "successful", "broken_orders", "false_alarms", "needed_pauses",
                    "wrong_decisions", "wafers_per_hour", "model_answers", "model_step_share_pct", "kept", "changed"])
        for which, runs in (("notes", notes), ("random", rand), ("test", test)):
            for c, k, rows, det in runs:
                s = stats(rows, det)
                w.writerow([which, c, k or "", s["trials"], s["ok"], s["broken"], s["alarms"], s["needed"], s["wrong"],
                            f"{s['wph']:.2f}", s.get("calls", ""), f"{s['share']:.1f}" if "share" in s else "",
                            s.get("kept", ""), s.get("changed", "")])
        for n, s in old:
            w.writerow(["test", n, "", s["trials"], s["ok"], 0, s["alarms"], s["needed"], s["wrong"], f"{s['wph']:.2f}", "", "", "", ""])
    with open(V4 / "trials.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["set", "scenario", "title", "controller", "run", "successful", "done", "wafers_per_hour", "broken_orders",
                    "false_alarms", "wrong_decisions", "what_broke"])
        for which, runs, scs in (("notes", notes, NOTES), ("random", rand, RANDOM), ("test", test, SCENARIOS)):
            for s in scs:
                for c, k, rows, det in runs:
                    r = rows[s.id]
                    w.writerow([which, s.id, s.title, c, k or "", int(success(r)), r["done"], r["wph"], r.get("notes_broken") or 0,
                                r["avoidable_pauses"], r["wrong_decisions"], "; ".join(det[s.id]["broken"])])
    print(f"results/v4/compare.md: {len(notes)} note runs, {len(rand)} random runs, {len(test)} test runs, US${usd:.2f}")
