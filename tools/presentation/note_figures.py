"""Figures about agent versions 6 and 7 for the deck and the poster, MATLAB look, text large enough for a slide.
Reads results/v4/ only; no model is called.   Usage: python tools/presentation/note_figures.py [--v7]
Writes presentation-assets/figures/fig_note_timeline_K29, fig_success_all, fig_wait, fig_fault_versions, fig_v7_all and fig_v7_known (PNG and SVG).
The timeline of K29 is drawn from the runs of version 7; fig_success_all, fig_wait and fig_fault_versions show version 6 and the versions before."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_figures import BLUE, GREY, RED, RES, YELLOW, plt, save  # noqa: E402

V4 = RES / "v4"
PURPLE, GREEN = "#7E2F8E", "#77AC30"
SIZE = {"font.size": 15, "axes.titlesize": 17, "axes.labelsize": 15, "xtick.labelsize": 14, "ytick.labelsize": 15}


def rec(run, sc, pol):
    return json.loads((V4 / run / "runs" / f"{sc}_{pol}.json").read_text(encoding="utf-8"))


def note_timeline(sc="K29"):
    """The same two notes with the agent and with the planner and the keyword reader. Which chamber may not be used, and from when, is read
    from the scenario's own scoring data."""
    from wafer_agent.scenarios import ANY_BY_ID
    n1, n2 = ANY_BY_ID[sc].notes
    pm, t_no = next((o["pm"], n2.t) for o in n2.orders if o["kind"] == "avoid")
    wrong = n1.orders[0]["pm"]
    fig, axs = plt.subplots(2, 1, figsize=(13, 7.2), sharex=True)
    runs = [(rec("notes3_v7_r1", sc, "agent"), "AI agent, version 7"),
            (rec("notes3_plan_keyword7", sc, "plan_rule7"), "Same planner + keyword reader")]
    end = max(r["t_end"] for r, _ in runs)
    for ax, (r, name) in zip(axs, runs):
        names = [s["name"] for s in r["stations"] if s["kind"] == "PM"]
        idx = {i: s["name"] for i, s in enumerate(r["stations"]) if s["kind"] == "PM"}
        y = {n: k for k, n in enumerate(reversed(names))}
        inside = max((b for i, _, a, b in r["pm_log"] if idx[i] == pm and a < t_no), default=t_no)     # a wafer already inside may finish
        ax.barh(y[pm], end - inside, left=inside, height=0.86, color="#EDEDED", edgecolor=GREY, hatch="//", linewidth=0.6, zorder=1)
        broken = []
        for i, wid, a, b in r["pm_log"]:
            bad = idx[i] == pm and a > t_no
            broken += [wid] if bad else []
            ax.barh(y[idx[i]], b - a, left=a, height=0.62, color=RED if bad else YELLOW, edgecolor="#262626", linewidth=0.8, zorder=3)
            x = (a + b) / 2
            for line in (n1.t, n2.t):                              # keep the wafer number clear of the two time lines
                x = line + 9 if abs(x - line) < 8 else x
            ax.text(x, y[idx[i]], str(wid), ha="center", va="center", fontsize=14, color="white" if bad else "black", zorder=4)
        ax.axvline(n1.t, color=PURPLE, linewidth=2.2, zorder=5)
        ax.text(n1.t - 3, 2.62, f"note 1: not {wrong}", color=PURPLE, va="center", ha="right", fontsize=14, fontweight="bold")
        ax.axvline(n2.t, color=PURPLE, linewidth=2.2, zorder=5)
        ax.text(n2.t + 4, 2.62, f"note 2: \u201cmy bad, wrong chamber \u2026 it's {pm}\u201d", color=PURPLE, va="center", fontsize=14, fontweight="bold")
        ax.set_yticks(list(y.values()), list(y)); ax.set_ylim(-0.6, 2.95); ax.set_xlim(0, end)
        res = f"wafers {' and '.join(map(str, broken))} run in {pm}, order broken" if broken else f"no new wafer in {pm}, order kept"
        ax.set_title(f"{name}: {res}", color=RED if broken else "#262626")
        ax.grid(axis="y", visible=False)
    axs[1].set_xlabel(f"t (s)   |   numbers are wafers in process, hatched: {pm} may not get a new wafer, simulation")
    fig.tight_layout()
    save(fig, f"fig_note_timeline_{sc}")


def table():
    out = {}
    with open(V4 / "compare.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            c = r["controller"]                                   # "Agent v2, run 0" -> "v2"
            out.setdefault((r["set"], c[6:8] if c.startswith("Agent v") else c), []).append((int(r["successful"]), int(r["trials"])))
    return out


def success_all(N):
    """Version 6 against the same planner with a keyword reader and the smart rule, one run per scenario."""
    S, F = N["sets"], N["faults"]
    old = lambda c: tuple(sum(S[w][c][k] for w in ("notes", "notes2", "messy")) for k in ("ok", "n"))
    new = lambda c: (S["notes3"][c]["ok"], S["notes3"][c]["n"])
    flt = lambda c: (F[c]["ok"], F[c]["n"])
    who = ("smart_rule", "plan_keyword", "v6")
    groups = [("Operator notes\n40 new scenarios", [(c, new(c)) for c in who]), ("Operator notes\n64 older scenarios", [(c, old(c)) for c in who]),
              ("Machine faults\n100 new, no AI call", [("smart_rule", flt("smart_rule")), ("v6", flt("plan_rule"))])]
    col = {"smart_rule": BLUE, "plan_keyword": GREEN, "v6": "#D95319"}
    lab = {"smart_rule": "Smart rule, cannot read", "plan_keyword": "Same planner + keyword reader", "v6": "AI agent, version 6"}
    fig, ax = plt.subplots(figsize=(11.5, 6.4))
    seen = set()
    for g, (_, bars) in enumerate(groups):
        for k, (c, (n, of)) in enumerate(bars):
            x = g + (k - (len(bars) - 1) / 2) * 0.28
            ax.bar(x, 100 * n / of, 0.26, color=col[c], edgecolor="#262626", linewidth=0.8, label=None if c in seen else lab[c])
            ax.text(x, 100 * n / of + 1.5, f"{n}/{of}", ha="center", va="bottom", fontsize=17, fontweight="bold")
            seen.add(c)
    ax.set_xticks(range(len(groups)), [g for g, _ in groups]); ax.set_ylim(0, 114); ax.set_yticks(range(0, 101, 20))
    ax.grid(axis="x", visible=False); ax.set_ylabel("Successful scenarios (%)")
    ax.set_title("Successful scenarios, simulation, 12 wafers per run")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, fontsize=14)
    fig.tight_layout()
    save(fig, "fig_success_all")


def wait(N):
    """Seconds per lot the robot stands still for the model, version 5 against version 6 on the same scenarios."""
    sets = [("notes", "First set\n16 scenarios"), ("notes2", "Second set\n24"), ("messy", "Badly typed\n24")]
    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    for k, (c, color, name) in enumerate((("v5", PURPLE, "Version 5: the AI decides while a note is in force"), ("v6", "#D95319", "Version 6: the AI reads once"))):
        v = [N["sets"][w][c]["wait"] for w, _ in sets]
        ax.bar([g + (k - 0.5) * 0.34 for g in range(3)], v, 0.32, color=color, edgecolor="#262626", linewidth=0.8, label=name)
        for g, x in enumerate(v):
            ax.text(g + (k - 0.5) * 0.34, x + 1, f"{x:.1f}", ha="center", va="bottom", fontsize=17, fontweight="bold")
    ax.set_xticks(range(3), [n for _, n in sets]); ax.set_ylim(0, 60); ax.grid(axis="x", visible=False)
    ax.set_ylabel("Robot waits for the AI (s per lot)"); ax.set_title("Time the robot stands still, simulation")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=14)
    fig.tight_layout()
    save(fig, "fig_wait")


def fault_versions(t):
    """Who handles machine faults best: every agent version against the two rules, on the 24 test scenarios."""
    rows = [("Simple rule", "baseline", GREY), ("Agent v2: model picks almost every move", "v2", "#D8B4E2"), ("Agent v3: reason before action", "v3", "#D8B4E2"),
            ("Agent v4: model decides at faults", "v4", "#D8B4E2"), ("Smart rule, no AI", "smart_rule", BLUE), ("Agent v5: smart rule handles faults", "v5", PURPLE),
            ("Agent v6: planner and light beams", "v6", "#D95319")]
    fig, ax = plt.subplots(figsize=(11.5, 6.0))
    for k, (name, c, color) in enumerate(reversed(rows)):
        v = [n for n, _ in t[("test", c)]]
        ax.barh(k, max(v), 0.62, color=color, edgecolor="#262626", linewidth=0.8)
        txt = f"{min(v)} to {max(v)}" if min(v) != max(v) else str(v[0])
        ax.text(max(v) + 0.3, k, txt + (f"  ({len(v)} runs)" if len(v) > 1 else ""), va="center", fontsize=16, fontweight="bold")
        if min(v) != max(v):
            ax.plot([min(v), min(v)], [k - 0.31, k + 0.31], color="#262626", linewidth=1.4)
    ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)]); ax.set_xlim(0, 30); ax.set_xticks(range(0, 25, 4))
    ax.grid(axis="y", visible=False); ax.set_xlabel("Successful scenarios of 24 (simulation, no notes)")
    ax.set_title("Machine faults: plain code is better than the model")
    fig.tight_layout()
    save(fig, "fig_fault_versions")


def v7_all(V):
    """Version 7 on the notes in four languages, the invented requests and the harder faults (wafer_agent.v7_report.page7)."""
    LIGHT, ORANGE = "#4DBEEE", "#D95319"
    T, E, F = V["t"], V["e"], V["faults"]["faults7"]
    lab = {"plan_rule7": "Planner alone, cannot read", "plan_keyword7": "Planner + keyword reader", "plan_keyword7_en": "Keyword reader on an English translation",
           "v7": "AI agent, version 7", "smart_rule": "Smart rule (faults)", "plan_rule": "Version 6 (faults)"}
    col = {"plan_rule7": BLUE, "plan_keyword7": GREEN, "plan_keyword7_en": LIGHT, "v7": ORANGE, "smart_rule": GREY, "plan_rule": PURPLE}
    who = ("plan_rule7", "plan_keyword7", "plan_keyword7_en", "v7")
    groups = [(("Mandarin" if l == "Mandarin Chinese" else l) + "\n10 scenarios", [(c, (T[c]["lang"][l], 10)) for c in who]) for l in ("English", "Mandarin Chinese", "Malay", "Tamil")]
    groups.append(("Invented requests\n12 scenarios", [(c, (E[c]["ok"], E[c]["n"])) for c in who]))
    groups.append(("Harder faults\n100, no AI call", [("smart_rule", (F["smart_rule"]["ok"], 100)), ("plan_rule", (F["plan_rule"]["ok"], 100)), ("v7", (V["first"]["c"], 100))]))   # as counted on 2026-12-24
    fig, ax = plt.subplots(figsize=(11.8, 5.84))
    seen = set()
    for g, (_, bars) in enumerate(groups):
        for k, (c, (n, of)) in enumerate(bars):
            x = g + (k - (len(bars) - 1) / 2) * 0.2
            ax.bar(x, 100 * n / of, 0.185, color=col[c], edgecolor="#262626", linewidth=0.8, label=None if c in seen else lab[c])
            ax.text(x, 100 * n / of + 1.5, f"{n}", ha="center", va="bottom", fontsize=15, fontweight="bold")
            seen.add(c)
    ax.set_xticks(range(len(groups)), [g for g, _ in groups]); ax.set_ylim(0, 112); ax.set_yticks(range(0, 101, 20)); ax.set_xlim(-0.55, len(groups) - 0.45)
    ax.grid(axis="x", visible=False); ax.set_ylabel("Scenarios passed (%)")
    ax.set_title("Version 7: number of scenarios passed (simulation, first run)")
    h, l = ax.get_legend_handles_labels()
    order = [l.index(lab[c]) for c in ("plan_rule7", "plan_keyword7", "plan_keyword7_en", "v7", "smart_rule", "plan_rule")]
    ax.legend([h[i] for i in order], [l[i] for i in order], loc="upper center", bbox_to_anchor=(0.5, -0.19), ncol=3, fontsize=12.5, columnspacing=1.4, handlelength=1.6)
    fig.tight_layout()
    save(fig, "fig_v7_all")


def v7_known(V):
    """The 104 note scenarios of the earlier tests with version 7, version 6 and the same planner without AI: the rule for the demo version."""
    ORANGE = "#D95319"
    K = V["known"]
    lab = {"plan_rule7": "Planner alone, cannot read", "plan_keyword7": "Planner + keyword reader", "v6": "AI agent, version 6", "v7": "AI agent, version 7"}
    col = {"plan_rule7": BLUE, "plan_keyword7": GREEN, "v6": PURPLE, "v7": ORANGE}
    who = ("plan_rule7", "plan_keyword7", "v6", "v7")
    names = (("notes3", "Third set\nK1 to K40"), ("notes", "First set\nW1 to W16"), ("notes2", "Second set\nQ1 to Q24"), ("messy", "Second set, typed badly\nH1 to H24"))
    groups = [(n, [(c, (K[w][c]["ok"], K[w][c]["n"])) for c in who]) for w, n in names]
    groups.append(("All known notes\n104 scenarios", [(c, (sum(K[w][c]["ok"] for w, _ in names), sum(K[w][c]["n"] for w, _ in names))) for c in who]))
    fig, ax = plt.subplots(figsize=(11.8, 5.84))
    for g, (_, bars) in enumerate(groups):
        for k, (c, (n, of)) in enumerate(bars):
            x = g + (k - (len(bars) - 1) / 2) * 0.2
            ax.bar(x, 100 * n / of, 0.185, color=col[c], edgecolor="#262626", linewidth=0.8, label=lab[c] if g == 0 else None)
            ax.text(x, 100 * n / of + 1.5, f"{n}", ha="center", va="bottom", fontsize=15 if n < 100 else 12.5, fontweight="bold")
    ax.set_xticks(range(len(groups)), [g for g, _ in groups]); ax.set_ylim(0, 112); ax.set_yticks(range(0, 101, 20)); ax.set_xlim(-0.55, len(groups) - 0.45)
    ax.grid(axis="x", visible=False); ax.set_ylabel("Scenarios passed (%)")
    ax.set_title("The note scenarios of the earlier tests: number passed (simulation, one run each)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.19), ncol=4, fontsize=12.5, columnspacing=1.4, handlelength=1.6)
    fig.tight_layout()
    save(fig, "fig_v7_known")


if __name__ == "__main__":
    sys.path.insert(0, str(RES.parent))
    plt.rcParams.update(SIZE)
    t = table()
    from wafer_agent.v4 import load, success
    from wafer_agent.v6_report import numbers
    N = numbers()
    r = load("test", "plan_rule")[0].values()
    t[("test", "v6")] = [(sum(map(success, r)), len(r))]
    from wafer_agent.v7_report import page7
    if "--v7" not in sys.argv:              # the four figures of version 6 are rebuilt unless only the new one is asked for
        note_timeline()
        success_all(N)
        wait(N)
        fault_versions(t)
    V7 = page7()
    if "--v7" in sys.argv:
        note_timeline()
    v7_all(V7)
    v7_known(V7)
