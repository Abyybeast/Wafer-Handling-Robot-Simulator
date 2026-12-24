"""Builds results/v4/compare6.md, compare6.csv and two plots for agent version 6 from finished runs (python -m wafer_agent.v4 summary).
No model is called and nothing is simulated. Plan and judging rules: docs/v6-test-plan.md."""
from __future__ import annotations

import csv
import json
import statistics as st

from .scenarios import KINDS3, NOTES3, OUTSIDE
from .v4 import SETS, V4, load, spent6, success
from .v4_report import _by_scenario, sign_test

NOTE_SETS = [("notes3", "Third set, new"), ("notes", "First set"), ("notes2", "Second set"), ("messy", "Second set, badly typed")]
WHO = [("smart_rule", 0, "Smart rule, cannot read"), ("keyword_rule", 0, "Smart rule + keyword reader"),
       ("plan_keyword", 0, "Planner + keyword reader"), ("v5", 1, "Agent v5"), ("v6", 1, "Agent v6")]
FAULT_WHO = [("smart_rule", "Smart rule"), ("plan_only", "Planner alone"), ("beams_only", "Port beams alone"), ("plan_rule", "Planner and port beams (v6)")]
COL = {"smart_rule": "#0072BD", "keyword_rule": "#77AC30", "plan_keyword": "#4DBEEE", "v5": "#7E2F8E", "v6": "#D95319"}


def outside():
    return [s.id for s, k in zip(NOTES3, KINDS3) if k in OUTSIDE]


def numbers():
    """Everything the documents and pages quote about version 6, from the recorded runs."""
    out = dict(sets={}, faults={}, usd=spent6())
    for which, _ in NOTE_SETS:
        out["sets"][which] = {}
        for c, k, _ in WHO:
            got = load(which, c, k)
            if got:
                rows, det = got
                out["sets"][which][c] = dict(
                    n=len(rows), ok=sum(success(r) for r in rows.values()), wph=st.mean(float(r["wph"]) for r in rows.values()),
                    wait=st.mean(float(r.get("think_time_s") or 0) for r in rows.values()), answers=sum(d["answers"] for d in det.values()))
    k3 = {c: load("notes3", c, k)[0] for c, k, _ in WHO if load("notes3", c, k)}
    out["outside"] = {c: sum(success(r[i]) for i in outside()) for c, r in k3.items()}
    ids = [s.id for s in NOTES3]
    ok = {c: [success(r[i]) for i in ids] for c, r in k3.items()}
    out["sign"] = sign_test(ok["v6"], ok["plan_keyword"])
    for c, _ in FAULT_WHO:
        rows = load("faults6", c)[0].values()
        out["faults"][c] = dict(n=len(rows), ok=sum(map(success, rows)), calls=sum(int(r["operator_pauses"]) for r in rows),
                                needless=sum(int(r["avoidable_pauses"]) for r in rows), wph=st.mean(float(r["wph"]) for r in rows))
    return out


def summary6():
    N = numbers()
    L = ["# Agent version 6 against version 5 and the non-AI controllers", "",
         "Built by `python -m wafer_agent.v4 summary` from finished runs; no model is called. Plan, committed before the runs, and result: "
         "`docs/v6-test-plan.md`. All results are from the simulator.", "",
         "Version 6 reads each operator note once and turns it into orders. A planner in plain code plans the whole lot by them, with the light beams "
         "at the chamber ports as a second witness for the blade. The model's answer time runs on the simulated clock.", "",
         "## Operator notes: scenarios passed", "", "| Note set | " + " | ".join(n for _, _, n in WHO) + " |", "|" + "---|" * (len(WHO) + 1)]
    cell = lambda s, c: f"{s[c]['ok']} of {s[c]['n']}" if c in s else "not run"
    for which, name in NOTE_SETS:
        L.append(f"| {name} | " + " | ".join(("**%s**" if c == "v6" else "%s") % cell(N["sets"][which], c) for c, _, _ in WHO) + " |")
    L.append("| Third set, only the 6 notes that ask for something version 6 has no order for | "
             + " | ".join(f"{N['outside'][c]} of 6" if c in N["outside"] else "not run" for c, _, _ in WHO) + " |")
    x, y, p = N["sign"]
    L += ["", f"Third set, version 6 against the planner with the keyword reader: {x} scenarios are passed by version 6 only, {y} by the keyword reader only "
              f"(exact two-sided sign test, p = {p:.4f}).", "", "## Speed", "",
          "| Note set | Wafers per hour: planner + keyword reader | v5 | v6 | Robot waits for the model, s per lot: v5 | v6 | Model answers: v5 | v6 |",
          "|---|---|---|---|---|---|---|---|"]
    for which, name in NOTE_SETS:
        s = N["sets"][which]
        f = lambda c, k, d=1: f"{s[c][k]:.{d}f}" if c in s else "–"
        L.append(f"| {name} | {f('plan_keyword', 'wph')} | {f('v5', 'wph')} | **{f('v6', 'wph')}** | {f('v5', 'wait')} | **{f('v6', 'wait')}** | "
                 f"{f('v5', 'answers', 0)} | {f('v6', 'answers', 0)} |")
    L += ["", "The keyword reader's wafers per hour include runs that broke a note.", "", "## Faults without notes: 100 new scenarios", "",
          "| Controller | Successful | Calls to a person | of these needless | Wafers per hour |", "|---|---|---|---|---|"]
    for c, name in FAULT_WHO:
        f = N["faults"][c]
        L.append(f"| {name} | {f['ok']} of {f['n']} | {f['calls']} | {f['needless']} | {f['wph']:.1f} |")
    L += ["", "Without a note version 5 is the smart rule and version 6 the planner with the beams; no model is called.", "",
          "On the older fault scenarios, which were known when the planner was written:", "", "| Set | Smart rule | Planner and port beams (v6) |", "|---|---|---|"]
    for which, name in (("test", "Test set, 24 scenarios"), ("random", "Random faults, 40 scenarios")):
        a, b = (load(which, c)[0].values() for c in ("smart_rule", "plan_rule"))
        f = lambda rows: f"{sum(map(success, rows))} of {len(rows)}, {st.mean(float(r['wph']) for r in rows):.1f} wafers/h"
        L.append(f"| {name} | {f(a)} | {f(b)} |")
    L += ["", "## Third set, scenario by scenario", ""]
    runs = [(c, k, *load("notes3", c, k)) for c, k, _ in WHO if load("notes3", c, k)]
    L += [x.replace("plan_keyword r0", "planner + keyword") for x in _by_scenario(runs, NOTES3)]
    L += ["", f"fa = needless call to a person. All live runs of version 6, practice included: about US${N['usd']:.2f} (estimate from token counts and list prices)."]
    (V4 / "compare6.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    with open(V4 / "compare6.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["set", "controller", "scenarios", "successful", "wafers_per_hour", "wait_for_model_s_per_lot", "model_answers"])
        for which, s in N["sets"].items():
            w.writerows([which, c, v["n"], v["ok"], f"{v['wph']:.2f}", f"{v['wait']:.2f}", v["answers"]] for c, v in s.items())
        w.writerows(["faults6", c, v["n"], v["ok"], f"{v['wph']:.2f}", "0.00", 0] for c, v in N["faults"].items())
    plots6(N)
    print(f"results/v4/compare6.md: version 6, US${N['usd']:.2f}")
    return N


def plots6(N):
    """fig_v6_notes.png: scenarios passed per note set; fig_v6_wait.png: time the robot waits for the model, v5 against v6."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 10,
                         "axes.axisbelow": True, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.grid": True, "grid.color": "#262626",
                         "grid.alpha": 0.15, "axes.edgecolor": "#262626", "axes.linewidth": 0.6, "figure.facecolor": "#F0F0F0",
                         "axes.facecolor": "white", "legend.edgecolor": "#262626", "legend.fancybox": False,
                         "legend.framealpha": 1.0, "xtick.direction": "in", "ytick.direction": "in"})
    fig, ax = plt.subplots(figsize=(9, 4.2))
    seen = set()
    for g, (which, _) in enumerate(NOTE_SETS):
        cs = [(c, n) for c, _, n in WHO if c in N["sets"][which]]
        for j, (c, name) in enumerate(cs):
            s = N["sets"][which][c]
            x, y = g + (j - (len(cs) - 1) / 2) * 0.175, 100 * s["ok"] / s["n"]
            ax.bar(x, y, 0.16, color=COL[c], edgecolor="#262626", linewidth=0.5, label=None if c in seen else name)
            ax.text(x, y + 1.5, f"{s['ok']}/{s['n']}", ha="center", va="bottom", fontsize=7.5)
            seen.add(c)
    ax.set_xticks(range(len(NOTE_SETS)), [n.replace(", ", ",\n") for _, n in NOTE_SETS])
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel("Scenarios passed (%)")
    ax.set_title("Operator notes: scenarios passed (simulation)")
    ax.grid(axis="x", visible=False)
    ax.tick_params(axis="x", length=0)
    h, la = ax.get_legend_handles_labels()
    order = [la.index(n) for _, _, n in WHO if n in la]
    ax.legend([h[i] for i in order], [la[i] for i in order], loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=5, fontsize=8)
    fig.tight_layout()
    fig.savefig(V4 / "fig_v6_notes.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 3.6))
    both = [(w, n) for w, n in NOTE_SETS if "v5" in N["sets"][w]]
    for g, (which, _) in enumerate(both):
        for j, c in enumerate(("v5", "v6")):
            v = N["sets"][which][c]["wait"]
            ax.bar(g + (j - 0.5) * 0.34, v, 0.32, color=COL[c], edgecolor="#262626", linewidth=0.5, label=f"Agent {c}" if g == 0 else None)
            ax.text(g + (j - 0.5) * 0.34, v + 0.8, f"{v:.1f} s", ha="center", va="bottom")
    ax.set_xticks(range(len(both)), [n for _, n in both])
    ax.set_ylim(0, 60)
    ax.set_ylabel("Seconds per lot")
    ax.set_title("Time the robot stands still for the model (same notes, simulation)")
    ax.grid(axis="x", visible=False)
    ax.tick_params(axis="x", length=0)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(V4 / "fig_v6_wait.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    print(json.dumps(summary6(), indent=1))
