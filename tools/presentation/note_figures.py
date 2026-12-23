"""Figures about the final agent (version 5) for the deck and the poster, MATLAB look, text large enough for a slide.
Reads results/v4/ only; no model is called.   Usage: python tools/presentation/note_figures.py
Writes presentation-assets/figures/fig_note_timeline_W2, fig_success_all and fig_fault_versions (PNG and SVG)."""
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


def note_timeline(sc="W2"):
    """The same note with the agent and with the keyword reader. The chamber, its opening time and the broken process are
    read from the scenario's own scoring data."""
    from wafer_agent.scenarios import ANY_BY_ID
    note = ANY_BY_ID[sc].notes[0]
    order = note.orders[0]
    pm, t_open = order["pm"], order["t_from"]
    fig, axs = plt.subplots(2, 1, figsize=(13, 7.2), sharex=True)
    runs = [(rec("notes_v5_r1", sc, "agent"), "AI agent, version 5"),
            (rec("notes_keyword_rule", sc, "keyword_rule"), "Smart rule + keyword reader")]
    end = max(r["t_end"] for r, _ in runs)
    for ax, (r, name) in zip(axs, runs):
        names = [s["name"] for s in r["stations"] if s["kind"] == "PM"]
        idx = {i: s["name"] for i, s in enumerate(r["stations"]) if s["kind"] == "PM"}
        y = {n: k for k, n in enumerate(reversed(names))}
        ax.barh(y[pm], end - t_open, left=t_open, height=0.86, color="#EDEDED", edgecolor=GREY, hatch="//", linewidth=0.6, zorder=1)
        broken = None
        for i, wid, a, b in r["pm_log"]:
            bad = idx[i] == pm and b > t_open
            broken = (wid, a, b) if bad else broken
            ax.barh(y[idx[i]], b - a, left=a, height=0.62, color=RED if bad else YELLOW, edgecolor="#262626", linewidth=0.8, zorder=3)
            x = (a + b) / 2
            for line in (note.t, t_open):                          # keep the wafer number clear of the two time lines
                x = line + 9 if abs(x - line) < 8 else x
            ax.text(x, y[idx[i]], str(wid), ha="center", va="center", fontsize=14, color="white" if bad else "black", zorder=4)
        ax.axvline(note.t, color=PURPLE, linewidth=2.2, zorder=5)
        ax.text(note.t + 4, 2.62, "note arrives", color=PURPLE, va="center", fontsize=14, fontweight="bold")
        ax.axvline(t_open, color="#262626", linewidth=1.8, linestyle="--", zorder=5)
        ax.text(t_open + 4, 2.62, f"{pm} is opened", va="center", fontsize=14, fontweight="bold")
        ax.set_yticks(list(y.values()), list(y)); ax.set_ylim(-0.6, 2.95); ax.set_xlim(0, end)
        res = (f"wafer {broken[0]} runs in {pm} from {broken[1]:.0f} to {broken[2]:.0f} s, order broken" if broken
               else f"{pm} is empty when it is opened, order kept")
        ax.set_title(f"{name}: {res}", color=RED if broken else "#262626")
        ax.grid(axis="y", visible=False)
    axs[1].set_xlabel("t (s)   |   numbers are wafers in process, simulation")
    fig.tight_layout()
    save(fig, f"fig_note_timeline_{sc}")


def table():
    out = {}
    with open(V4 / "compare.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            c = r["controller"]                                   # "Agent v2, run 0" -> "v2"
            out.setdefault((r["set"], c[6:8] if c.startswith("Agent v") else c), []).append((int(r["successful"]), int(r["trials"])))
    return out


def success_all(t):
    """One run per scenario: the first run of the agent."""
    both = lambda c: tuple(sum(t[(s, c)][0][k] for s in ("notes", "notes2")) for k in (0, 1))
    groups = [("Operator notes\n40 scenarios", [("smart_rule", both("smart_rule")), ("keyword_rule", both("keyword_rule")), ("v5", both("v5"))]),
              ("Machine faults\n24 test scenarios", [(c, t[("test", c)][0]) for c in ("baseline", "smart_rule", "v5")]),
              ("Machine faults\n40 random scenarios", [(c, t[("random", c)][0]) for c in ("baseline", "smart_rule", "v5")])]
    col = {"baseline": GREY, "smart_rule": BLUE, "keyword_rule": GREEN, "v5": PURPLE}
    lab = {"baseline": "Simple rule", "smart_rule": "Smart rule", "keyword_rule": "Smart rule + keyword reader", "v5": "AI agent, version 5"}
    fig, ax = plt.subplots(figsize=(11.5, 6.4))
    seen = set()
    for g, (_, bars) in enumerate(groups):
        for k, (c, (n, of)) in enumerate(bars):
            x = g + (k - 1) * 0.28
            ax.bar(x, 100 * n / of, 0.26, color=col[c], edgecolor="#262626", linewidth=0.8, label=None if c in seen else lab[c])
            ax.text(x, 100 * n / of + 1.5, f"{n}/{of}", ha="center", va="bottom", fontsize=17, fontweight="bold")
            seen.add(c)
    ax.set_xticks(range(len(groups)), [g for g, _ in groups]); ax.set_ylim(0, 114); ax.set_yticks(range(0, 101, 20))
    ax.grid(axis="x", visible=False); ax.set_ylabel("Successful scenarios (%)")
    ax.set_title("Successful scenarios, simulation, 12 wafers per run")
    h, l = ax.get_legend_handles_labels()
    order = [l.index(lab[c]) for c in lab]
    ax.legend([h[i] for i in order], [l[i] for i in order], loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=15)
    fig.tight_layout()
    save(fig, "fig_success_all")


def fault_versions(t):
    """Who handles machine faults best: every agent version against the two rules, on the 24 test scenarios."""
    rows = [("Simple rule", "baseline", GREY), ("Agent v2: model picks almost every move", "v2", "#D8B4E2"), ("Agent v3: reason before action", "v3", "#D8B4E2"),
            ("Agent v4: model decides at faults", "v4", "#D8B4E2"), ("Smart rule, no AI", "smart_rule", BLUE), ("Agent v5: smart rule handles faults", "v5", PURPLE)]
    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    for k, (name, c, color) in enumerate(reversed(rows)):
        v = [n for n, _ in t[("test", c)]]
        ax.barh(k, max(v), 0.62, color=color, edgecolor="#262626", linewidth=0.8)
        txt = f"{min(v)} to {max(v)}" if min(v) != max(v) else str(v[0])
        ax.text(max(v) + 0.3, k, txt + (f"  ({len(v)} runs)" if len(v) > 1 else ""), va="center", fontsize=16, fontweight="bold")
        if min(v) != max(v):
            ax.plot([min(v), min(v)], [k - 0.31, k + 0.31], color="#262626", linewidth=1.4)
    ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)]); ax.set_xlim(0, 30); ax.set_xticks(range(0, 25, 4))
    ax.grid(axis="y", visible=False); ax.set_xlabel("Successful scenarios of 24 (simulation, no notes)")
    ax.set_title("Machine faults: the rule is better than the model")
    fig.tight_layout()
    save(fig, "fig_fault_versions")


if __name__ == "__main__":
    sys.path.insert(0, str(RES.parent))
    plt.rcParams.update(SIZE)
    t = table()
    note_timeline()
    success_all(t)
    fault_versions(t)
