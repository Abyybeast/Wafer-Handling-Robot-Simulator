"""Builds results/v4/compare.md, compare.csv, trials.csv and two plots from finished runs (python -m wafer_agent.v4
summary). No model is called and nothing is simulated."""
from __future__ import annotations

import csv
import json
import statistics as st

from .scenarios import MESSY, NOTES, NOTES2, RANDOM, SCENARIOS
from .trials import load_runs
from .v4 import V4, load, spent, success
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


def sign_test(a, b):
    """Exact two-sided sign test on paired successes: (only a succeeds, only b succeeds, p)."""
    from math import comb
    only_a, only_b = sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))
    n, k = only_a + only_b, min(only_a, only_b)
    return only_a, only_b, min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0


def paired(which, scs):
    """Success per scenario of version 5 (run 1) and of the keyword reader on one note set."""
    v, k = load(which, "v5", 1), load(which, "keyword_rule")
    return ([success(v[0][s.id]) for s in scs], [success(k[0][s.id]) for s in scs]) if v and k else None


def handed_orders(scs):
    """Mean wafers/h of the smart rule when it is handed the correct orders of every note: the price of the notes alone."""
    from .harness import run_one
    from .rules import KeywordRule
    out = []
    for sc in scs:
        table = {n.t: [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
        out.append(run_one(sc, KeywordRule(parse=lambda text, t, table=table: table[t]))[0]["wph"])
    return sum(out) / len(out)


def summary():
    rules = ["baseline", "smart_rule"]
    notes = _runs("notes", ["smart_rule", "keyword_rule", "v4", "v5"])
    notes2 = _runs("notes2", ["smart_rule", "keyword_rule", "v5"])
    messy = _runs("messy", ["smart_rule", "keyword_rule", "v5"])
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
         "first run, and every change made after it: `docs/v4-test-plan.md`. All results are from the simulator.", "",
         "Version 4: the smart rule plans, the model reads operator notes and decides when a note is in force or a sensor "
         "disagrees. Version 5: the same, but with no note in force the smart rule handles faults alone. The model's answer "
         "time runs on the simulated clock in both.", "",
         "## Operator notes, first set (16 scenarios)", "",
         "A trial counts as successful when the lot finishes with no false alarm and no wrong decision, and every order in "
         "the notes is kept. The smart rule cannot see notes; the keyword reader is the fair opponent. Version 5 replays "
         "version 4's recorded answers.", ""]
    L += _table(notes, notes=True) + [""] + _by_scenario(notes, NOTES)
    if notes2:
        L += ["", "## Operator notes, second set (24 scenarios)", "",
              "Planned and committed after the first set's results and before the wording existed (`docs/v4-test-plan.md`). "
              "Chambers, times and wafers are drawn by code. Version 5 ran live, once.", ""]
        L += _table(notes2, notes=True) + [""] + _by_scenario(notes2, NOTES2)
        p1, p2 = paired("notes", NOTES), paired("notes2", NOTES2)
        if p1 and p2:
            L += ["", "Version 5 (run 1) against the keyword reader, scenario by scenario, exact two-sided sign test:", "",
                  "| Set | Agent v5 | Keyword reader | Only the agent succeeds | Only the keyword reader succeeds | p |", "|---|---|---|---|---|---|"]
            for n, (a, b) in (("First set", p1), ("Second set", p2), ("Both", (p1[0] + p2[0], p1[1] + p2[1]))):
                x, y, p = sign_test(a, b)
                L += [f"| {n} | {sum(a)} of {len(a)} | {sum(b)} of {len(b)} | {x} | {y} | {p:.3f} |"]
            mean = lambda c: sum(float(r["wph"]) for w in ("notes", "notes2") for r in load(w, c)[0].values()) / len(NOTES + NOTES2)
            L += ["", "What following the notes costs, mean wafers/h over the 40 note scenarios:", "",
                  "| Controller | Wafers/h |", "|---|---|", f"| Smart rule, ignores the notes | {mean('smart_rule'):.1f} |",
                  f"| Smart rule that is handed the correct orders (a limit, not a product; rerun for this table) | {handed_orders(NOTES + NOTES2):.1f} |",
                  f"| Agent v5, run 1 | {mean('v5_r1'):.1f} |", f"| Smart rule + keyword reader | {mean('keyword_rule'):.1f} |"]
    if messy:
        L += ["", "## The second set typed badly, with real maintenance records in between (24 scenarios)", "",
              "The same faults, times and orders as the second set. Code made the typing errors and drew one record per scenario from "
              "MaintIE, work orders written by technicians. Plan, committed before the run: `docs/messy-notes-plan.md`. "
              "Version 5 ran live, once. The scenarios are pairs of the second set, so they are not added to the 40.", ""]
        L += _table(messy, notes=True) + [""] + _by_scenario(messy, MESSY)
        x, y, p = sign_test(*paired("messy", MESSY))
        v = next(d for c, _, _, d in messy if c == "v5")
        from .messy import real_lines
        rec = [r["changes_schedule"] for d in v.values() for r in d["agent"]["readings"] if r["text"] in real_lines()]
        L += ["", f"Only the agent succeeds: {x}. Only the keyword reader: {y}. Exact two-sided sign test: p = {p:.3f}. "
                  f"The agent read {rec.count(False)} of the {len(rec)} real records as asking for nothing."]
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
    live = [*V4.glob("*_v4_*/detail.json"), *V4.glob("notes2_v5_*/detail.json"), *V4.glob("messy_v5_*/detail.json")]
    usd = spent() + sum(stats(r, d)["usd"] for c, _, r, d in messy if c == "v5")
    calls = sum(d["answers"] for p in live
                for d in json.loads(p.read_text(encoding="utf-8")).values())
    L += ["", f"fa = false alarm. All live runs of versions 4 and 5 together: {calls} model answers, about US${usd:.2f} (estimate from token "
              "counts and list prices).", ""]
    (V4 / "compare.md").write_text("\n".join(L), encoding="utf-8", newline="\n")

    with open(V4 / "compare.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["set", "controller", "run", "trials", "successful", "broken_orders", "false_alarms", "needed_pauses",
                    "wrong_decisions", "wafers_per_hour", "model_answers", "model_step_share_pct", "kept", "changed"])
        for which, runs in (("notes", notes), ("notes2", notes2), ("messy", messy), ("random", rand), ("test", test)):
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
        for which, runs, scs in (("notes", notes, NOTES), ("notes2", notes2, NOTES2), ("messy", messy, MESSY), ("random", rand, RANDOM), ("test", test, SCENARIOS)):
            for s in scs:
                for c, k, rows, det in runs:
                    r = rows[s.id]
                    w.writerow([which, s.id, s.title, c, k or "", int(success(r)), r["done"], r["wph"], r.get("notes_broken") or 0,
                                r["avoidable_pauses"], r["wrong_decisions"], "; ".join(det[s.id]["broken"])])
    plots(notes, notes2, rand, test, old)
    print(f"results/v4/compare.md: {len(notes)} note runs, {len(rand)} random runs, {len(test)} test runs, US${usd:.2f}")


def plots(notes, notes2, rand, test, old):
    """fig_success.png: share of successful trials per set; fig_wph.png: wafers per hour on the test set."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 10,
                         "axes.axisbelow": True, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.grid": True, "grid.color": "#262626",
                         "grid.alpha": 0.15, "axes.edgecolor": "#262626", "axes.linewidth": 0.6, "figure.facecolor": "#F0F0F0",
                         "axes.facecolor": "white", "legend.edgecolor": "#262626", "legend.fancybox": False,
                         "legend.framealpha": 1.0, "xtick.direction": "in", "ytick.direction": "in"})
    col = {"baseline": "#8c8c8c", "smart_rule": "#0072BD", "keyword_rule": "#77AC30", "v4": "#D8B4E2", "v5": "#7E2F8E"}
    lab = {"baseline": "Simple rule", "smart_rule": "Smart rule", "keyword_rule": "Smart rule + keyword reader",
           "v4": "Agent v4", "v5": "Agent v5 (final)"}

    def share(runs, c):
        got = [stats(r) for cc, _, r, _ in runs if cc == c]
        return (sum(g["ok"] for g in got), sum(g["trials"] for g in got)) if got else None
    fig, ax = plt.subplots(figsize=(9, 4.2))
    groups = [("Operator notes\nfirst set, 16", notes)] + ([("Operator notes\nsecond set, 24", notes2)] if notes2 else [])
    groups += [("Random faults\n40 scenarios", rand), ("Test set (faults)\n24 scenarios", test)]
    seen = set()
    for g, (_, runs) in enumerate(groups):
        cs = [c for c in lab if share(runs, c)]
        for j, c in enumerate(cs):
            ok, n = share(runs, c)
            x = g + (j - (len(cs) - 1) / 2) * 0.19
            ax.bar(x, 100 * ok / n, 0.17, color=col[c], edgecolor="#262626", linewidth=0.5, label=None if c in seen else lab[c])
            ax.text(x, 100 * ok / n + 1.5, f"{ok}/{n}", ha="center", va="bottom", fontsize=8.5)
            seen.add(c)
    ax.set_xticks(range(len(groups)), [g[0] for g in groups])
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel("Successful trials (%)")
    ax.set_title("Successful trials per scenario set (simulation)")
    ax.grid(axis="x", visible=False)
    h, la = ax.get_legend_handles_labels()
    order = [la.index(v) for v in lab.values() if v in la]
    ax.legend([h[i] for i in order], [la[i] for i in order], loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=5, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(V4 / "fig_success.png", dpi=150)
    plt.close(fig)

    v2 = [s for n, s in old if "v2" in n]
    v3 = [s for n, s in old if "v3" in n]
    one = lambda c: st.mean(stats(r)["wph"] for cc, _, r, _ in test if cc == c)
    bars = [("Simple rule", one("baseline"), col["baseline"]), ("Agent v2", st.mean(s["wph_charged"] for s in v2), "#EDB120"),
            ("Agent v3", st.mean(s["wph_charged"] for s in v3), "#D95319"), ("Agent v4", one("v4"), col["v4"]),
            ("Smart rule", one("smart_rule"), col["smart_rule"]), ("Agent v5 (final)", one("v5"), col["v5"])]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for i, (n, v, c) in enumerate(bars):
        ax.bar(i, v, 0.6, color=c, edgecolor="#262626", linewidth=0.5)
        ax.text(i, v + 1.2, f"{v:.1f}", ha="center", va="bottom")
    ax.set_xticks(range(len(bars)), [b[0] for b in bars])
    ax.set_ylim(0, 125)
    ax.set_ylabel("Wafers per hour")
    ax.set_title("Test set, model answer time included (v2 and v3: added afterwards, worst case)")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(V4 / "fig_wph.png", dpi=150)
    plt.close(fig)
