"""Presentation figures from the harness output, MATLAB look. Agent values are the mean over every full agent run
(run 0 in results/results.csv, repeats in results/repeats/r*/results.csv) with the min-max range as error bars; the
baseline is deterministic (one run). Timelines use one recording (results/runs/*.json).
Writes PNG (300 dpi) and SVG to presentation-assets/figures/.   Usage: python tools/presentation/make_figures.py [--run S2]"""
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

ROOT = Path(__file__).resolve().parents[2]
RES, OUT = ROOT / "results", ROOT / "presentation-assets" / "figures"
BLUE, ORANGE, YELLOW, GREEN, RED, GREY = "#0072BD", "#D95319", "#EDB120", "#77AC30", "#A2142F", "#7F7F7F"
COLOR = {"agent": BLUE, "baseline": ORANGE}
LABEL = {"agent": "Agent (LLM)", "baseline": "Baseline (fixed rules)"}
GROUP = {"normal": "No fault", "late": "Late process", "stuck": "Stuck wafer", "drop": "Lost wafer",
         "blade sensor": "Blade sensor\nmisread", "chamber sensor": "Chamber sensor\nmisread", "mixed": "Mixed faults"}
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold",
                     "figure.facecolor": "#F0F0F0", "savefig.facecolor": "#F0F0F0", "axes.facecolor": "white", "axes.edgecolor": "#262626",
                     "axes.grid": True, "grid.color": "#D9D9D9", "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": True,
                     "legend.edgecolor": "#262626", "legend.fancybox": False, "legend.framealpha": 1, "svg.fonttype": "none"})


def rows():
    with open(RES / "results.csv", newline="", encoding="utf-8") as fh:
        rs = list(csv.DictReader(fh))
    for r in rs:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except (TypeError, ValueError):
                pass
    return rs


def agent_runs(rs):
    """List of {scenario: row} per full agent run: run 0 from results.csv, then results/repeats/r*/results.csv."""
    runs = [{r["scenario"]: r for r in rs if r["policy"] == "agent"}]
    for d in sorted((RES / "repeats").glob("r*")):
        f = d / "results.csv"
        if f.exists():
            with open(f, newline="", encoding="utf-8") as fh:
                run = {}
                for r in csv.DictReader(fh):
                    for k, v in r.items():
                        try:
                            r[k] = float(v)
                        except (TypeError, ValueError):
                            pass
                    run[r["scenario"]] = r
            if len(run) == len(runs[0]):
                runs.append(run)
    return runs


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=300)
    fig.savefig(OUT / f"{name}.svg")
    plt.close(fig)
    print("wrote", name)


def per_scenario(rs, runs, key, ylabel, title, name, box_title):
    ids = list(dict.fromkeys(r["scenario"] for r in rs))
    n = len(runs)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw=dict(width_ratios=[4.2, 1]))
    base = {r["scenario"]: r[key] for r in rs if r["policy"] == "baseline"}
    ax.bar([i - 0.2 for i in range(len(ids))], [base[i] for i in ids], 0.4, color=COLOR["baseline"], edgecolor="#262626", linewidth=0.5, label=LABEL["baseline"])
    vals = [[run[i][key] for run in runs] for i in ids]
    mean = [sum(v) / n for v in vals]
    err = [[m - min(v) for m, v in zip(mean, vals)], [max(v) - m for m, v in zip(mean, vals)]]
    ax.bar([i + 0.2 for i in range(len(ids))], mean, 0.4, yerr=err, capsize=2.5, error_kw=dict(elinewidth=0.9, ecolor="#262626"),
           color=COLOR["agent"], edgecolor="#262626", linewidth=0.5, label=f"{LABEL['agent']}, mean of {n} runs, bar = min to max")
    ax.set_xticks(range(len(ids))); ax.set_xticklabels(ids); ax.set_xlim(-0.7, len(ids) - 0.3)
    ax.set_xlabel("Scenario (N no fault, L late, S stuck, D lost wafer, B blade sensor, P chamber sensor, M mixed)")
    ax.set_ylabel(ylabel); ax.set_title(title)
    top = max(max(base.values()), max(max(v) for v in vals))
    ax.set_ylim(0, 1.22 * top); ax.legend(loc="upper right", ncol=2)
    bm = sum(base.values()) / len(base)
    am = [sum(run[i][key] for i in ids) / len(ids) for run in runs]
    bx.plot([1], [bm], "o", color=COLOR["baseline"], markeredgecolor="#262626", markersize=8)
    bx.plot([2] * n, am, "o", color=COLOR["agent"], markeredgecolor="#262626", markersize=7, alpha=0.9)
    bx.annotate(f"{bm:.1f}", (1, bm), textcoords="offset points", xytext=(10, -3), fontsize=8)
    bx.annotate(f"{min(am):.1f} to {max(am):.1f}", (2, max(am)), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    bx.set_xticks([1, 2]); bx.set_xticklabels(["Baseline\n(1 run)", f"Agent\n({n} runs)"]); bx.set_xlim(0.5, 2.5)
    bx.set_title(box_title); bx.set_ylabel("mean over 24 scenarios")
    lo, hi = min([bm] + am), max([bm] + am)
    bx.set_ylim(lo - 0.25 * (hi - lo) - 1, hi + 0.35 * (hi - lo) + 1)
    fig.tight_layout()
    save(fig, name)


def recovery(rs, runs):
    groups = [g for g in GROUP if g != "normal" and any(r["group"] == g for r in rs)]
    panels = [("recovered", "Faults recovered without operator"), ("needed_operator", "Faults that stopped the tool for the operator"),
              ("operator_pauses", "Operator pauses (all sources)"), ("wrong_decisions", "Wrong decisions (refused or interlocked)")]
    n = len(runs)
    fig, axs = plt.subplots(2, 2, figsize=(12, 6.6), sharex=True)
    for ax, (key, title) in zip(axs.flat, panels):
        vb = [sum(r[key] for r in rs if r["policy"] == "baseline" and r["group"] == g) for g in groups]
        b = ax.bar([i - 0.19 for i in range(len(groups))], vb, 0.38, color=COLOR["baseline"], edgecolor="#262626", linewidth=0.5, label=LABEL["baseline"])
        ax.bar_label(b, fmt="%d", fontsize=8, padding=1)
        va = [[sum(r[key] for r in run.values() if r["group"] == g) for run in runs] for g in groups]
        m = [sum(v) / n for v in va]
        x = [i + 0.19 for i in range(len(groups))]
        ax.bar(x, m, 0.38, yerr=[[a - min(v) for a, v in zip(m, va)], [max(v) - a for a, v in zip(m, va)]], capsize=2.5,
               error_kw=dict(elinewidth=0.9, ecolor="#262626"), color=COLOR["agent"], edgecolor="#262626", linewidth=0.5,
               label=f"{LABEL['agent']}, mean of {n} runs, bar = min to max")
        for xi, a, v in zip(x, m, va):
            ax.annotate(f"{min(v):g}-{max(v):g}" if min(v) != max(v) else f"{a:g}", (xi, max(v)), textcoords="offset points", xytext=(0, 2), ha="center", fontsize=7.5)
        top = max([1] + vb + [max(v) for v in va])
        ax.set_title(title); ax.set_ylim(0, top * 1.35 + 0.5); ax.set_ylabel("count")
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax.set_xticks(range(len(groups)))
        k = [sum(r["faults"] for r in rs if r["policy"] == "baseline" and r["group"] == g) for g in groups]
        ax.set_xticklabels([f"{GROUP[g]}\n({int(c)} injected)" for g, c in zip(groups, k)], fontsize=8)
    axs[0, 0].legend(loc="upper right", fontsize=8)
    fig.suptitle(f"Error handling per fault type, 20 fault scenarios, same seeds for both controllers, agent over {n} runs", fontweight="bold")
    fig.tight_layout()
    save(fig, "fig_recovery_by_fault_type")


def timeline(sc, pol="agent"):
    r = json.loads((RES / "runs" / f"{sc}_{pol}.json").read_text(encoding="utf-8"))
    pm = [(i, s["name"]) for i, s in enumerate(r["stations"]) if s["kind"] == "PM"]
    cats = ["Operator", "Agent recovery", "Robot moves"] + [n for _, n in reversed(pm)]
    y = {n: k for k, n in enumerate(cats)}
    fig, ax = plt.subplots(figsize=(12, 4.2))
    for idx, wid, a, b in r["pm_log"]:
        nm = dict(pm)[idx]
        ax.barh(y[nm], b - a, left=a, height=0.62, color=YELLOW, edgecolor="#262626", linewidth=0.5)
        ax.text((a + b) / 2, y[nm], f"wafer {wid}", ha="center", va="center", fontsize=7)
    for g in r["segments"]:
        if g["kind"] != "wait":
            ax.barh(y["Robot moves"], g["T"], left=g["t0"], height=0.5, color=BLUE, linewidth=0)
        elif g.get("why") == "operator":
            ax.barh(y["Operator"], g["T"], left=g["t0"], height=0.62, color=RED, edgecolor="#262626", linewidth=0.5)
            ax.text(g["t0"] + g["T"] / 2, y["Operator"], "operator pause", color="white", ha="center", va="center", fontsize=8)
    mark = {"recheck": ("o", GREEN, "read sensors again"), "resync": ("s", GREEN, "accept sensor readings"),
            "take_offline": ("X", ORANGE, "take chamber out of use"), "bring_online": ("P", ORANGE, "bring chamber back"), "ask_operator": ("D", RED, "ask operator")}
    seen = set()
    for st in r["steps"]:
        k = st["executed"].split(":")[0]
        if k in mark:
            m, c, lab = mark[k]
            ax.plot(st["t0"], y["Agent recovery"], m, color=c, markeredgecolor="#262626", markersize=7, label=None if k in seen else lab, zorder=4)
            seen.add(k)
        for b in st["blocked"]:
            ax.plot(st["t0"], y["Agent recovery"], "x", color=RED, markersize=7, label=None if "x" in seen else "proposal refused by guardrail", zorder=4)
            seen.add("x")
    for e in r["log"]:
        if e["kind"] == "offline":
            nm = e["text"].split()[0]
            ax.barh(y[nm], r["t_end"] - e["t"], left=e["t"], height=0.62, color="#E6E6E6", edgecolor=GREY, hatch="//", linewidth=0.5, zorder=1)
            ax.text((e["t"] + r["t_end"]) / 2, y[nm], f"{nm} out of use, wafer held for the operator after the run", ha="center", va="center", fontsize=7.5,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
        if e["kind"] == "fault":
            ax.axvline(e["t"], color=RED, linewidth=1.4, linestyle="--", zorder=3)
            ax.annotate("fault: " + e["text"], (e["t"], len(cats) - 0.45), xytext=(4, 0), textcoords="offset points", color=RED, fontsize=8, va="top")
    ax.set_yticks(range(len(cats))); ax.set_yticklabels(cats); ax.set_ylim(-0.6, len(cats) - 0.2)
    ax.set_xlim(0, r["t_end"]); ax.set_xlabel("t (s)")
    m = r["metrics"]
    ax.set_title(f"Timeline of one run: {r['scenario']['id']} {r['scenario']['title']}, {LABEL[pol]}: {m['done']}/{m['wafers']} wafers, "
                 f"{m['wph']:.1f} wafers/h, {m['operator_pauses']} operator pauses")
    if seen:
        ax.legend(loc="lower right", ncol=3, fontsize=8)
    fig.tight_layout()
    save(fig, f"fig_timeline_{sc}_{pol}")


if __name__ == "__main__":
    rs = rows()
    runs = agent_runs(rs)
    print(len(runs), "agent runs")
    per_scenario(rs, runs, "wph", "Throughput (wafers per hour)", "Throughput per scenario, 12 wafers, operator time (assumed 120 s per pause) included",
                 "fig_throughput_agent_vs_baseline", "Mean per run")
    per_scenario(rs, runs, "robot_idle_pct", "Robot idle time (% of run time)", "Robot idle time per scenario", "fig_robot_idle_agent_vs_baseline", "Mean per run")
    recovery(rs, runs)
    for sc in (sys.argv[sys.argv.index("--run") + 1].split(",") if "--run" in sys.argv else ["S2"]):
        for pol in ("agent", "baseline"):
            if (RES / "runs" / f"{sc}_{pol}.json").exists():
                timeline(sc, pol)
