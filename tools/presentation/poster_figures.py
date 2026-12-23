"""The two plots and two crops of the poster (presentation-assets/poster/poster_v2.html), drawn at the size they are
printed so their text stays readable. Same data (results/v4/) and colours as note_figures.py; 1 inch = 100 px on the 2100 px sheet.
Usage: python tools/presentation/poster_figures.py"""
import sys

import matplotlib.pyplot as plt
from PIL import Image

from make_figures import BLUE, GREY, RED, ROOT, YELLOW
from note_figures import PURPLE, rec, table

sys.path.insert(0, str(ROOT))
from wafer_agent.scenarios import ANY_BY_ID  # noqa: E402

OUT = ROOT / "presentation-assets" / "poster" / "assets"
REND = ROOT / "presentation-assets" / "renders"
EDGE, LILAC = "#262626", "#D8B4E2"
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12.5, "figure.facecolor": "white", "savefig.facecolor": "white"})


def save(fig, name):
    fig.savefig(OUT / name, dpi=300)
    plt.close(fig)
    print("wrote", name)


def timelines(sc="W2"):
    """The same note with both readers, on one time axis: which chamber runs which wafer, and when the robot waits for the model."""
    order = ANY_BY_ID[sc].notes[0].orders[0]
    note_t, pm, t_open = ANY_BY_ID[sc].notes[0].t, order["pm"], order["t_from"]
    fig, axs = plt.subplots(1, 2, figsize=(10.9, 3.1), sharey=True)
    recs = [rec("notes_v5_r1", sc, "agent"), rec("notes_keyword_rule", sc, "keyword_rule")]
    end = max(r["t_end"] for r in recs)
    for ax, r, who in zip(axs, recs, ("AI agent", "Keyword reader")):
        idx = {i: s["name"] for i, s in enumerate(r["stations"]) if s["kind"] == "PM"}
        cats = ["AI thinks", "Robot"] + sorted(idx.values(), reverse=True)
        y = {n: k for k, n in enumerate(cats)}
        ax.barh(y[pm], end - t_open, left=t_open, height=0.86, color="#EDEDED", edgecolor=GREY, hatch="//", linewidth=0.6, zorder=1)
        bad = None
        for i, wid, a, b in r["pm_log"]:
            late = idx[i] == pm and b > t_open
            bad = wid if late else bad
            ax.barh(y[idx[i]], b - a, left=a, height=0.66, color=RED if late else YELLOW, edgecolor=EDGE, linewidth=0.6, zorder=3)
            x = (a + b) / 2
            for line in (note_t, t_open):
                x = line + 10 if abs(x - line) < 9 else x
            ax.text(x, y[idx[i]], str(wid), ha="center", va="center", fontsize=10, color="white" if late else "black", zorder=4)
        for g in r["segments"]:
            if g["kind"] != "wait":
                ax.barh(y["Robot"], g["T"], left=g["t0"], height=0.5, color=BLUE, linewidth=0)
            elif g.get("why") == "think":
                ax.barh(y["AI thinks"], g["T"], left=g["t0"], height=0.5, color=PURPLE, linewidth=0)
        ax.axvline(note_t, color=PURPLE, linewidth=1.8, zorder=5)
        ax.text(note_t + 5, len(cats) - 0.36, "note", color=PURPLE, fontsize=11, fontweight="bold", va="center")
        ax.axvline(t_open, color=EDGE, linewidth=1.6, linestyle="--", zorder=5)
        ax.text(t_open + 5, len(cats) - 0.36, f"{pm} is opened", fontsize=11, fontweight="bold", va="center")
        ax.set_yticks(range(len(cats))); ax.set_yticklabels(cats); ax.set_ylim(-0.6, len(cats) - 0.02)
        ax.set_xlim(0, end); ax.set_xlabel("time (s)"); ax.grid(axis="y", visible=False)
        m = r["metrics"]
        ax.set_title(f"{who}: {m['done']} of {m['wafers']} wafers, " + (f"wafer {bad} breaks the order" if bad else f"{pm} empty in time"),
                     color=RED if bad else EDGE)
    fig.tight_layout(pad=0.5, w_pad=1.6)
    save(fig, "p_timelines.png")


def faults():
    """Fault scenarios done right, of 24: the two rules and every agent version."""
    t = table()
    bars = [("Simple rule", "baseline", GREY), ("Agent v2", "v2", LILAC), ("Agent v3", "v3", LILAC), ("Agent v4", "v4", LILAC),
            ("Smart rule, no AI", "smart_rule", BLUE), ("Agent v5 = smart rule", "v5", PURPLE)]
    fig, ax = plt.subplots(figsize=(6.33, 3.15))
    for k, (name, c, color) in enumerate(reversed(bars)):
        v = [n for n, _ in t[("test", c)]]
        ax.barh(k, max(v), 0.66, color=color, edgecolor=EDGE, linewidth=0.6)
        ax.text(max(v) + 0.35, k, f"{min(v)} to {max(v)}" if min(v) != max(v) else str(v[0]), va="center", fontsize=12.5, fontweight="bold")
    ax.set_yticks(range(len(bars)), [b[0] for b in reversed(bars)], fontsize=12); ax.set_xlim(0, 27); ax.set_xticks(range(0, 25, 4))
    ax.set_xlabel("fault scenarios done right, of 24"); ax.grid(axis="y", visible=False)
    fig.tight_layout(pad=0.5)
    save(fig, "p_faults.png")


def crops():
    """Crops that keep the whole tool in the picture."""
    Image.open(REND / "cad_hero_1920x1080.png").convert("RGB").crop((430, 75, 1430, 1075)).save(OUT / "p_hero.jpg", quality=93)
    Image.open(REND / "cad_top_labelled_1080x1080.png").convert("RGB").crop((85, 148, 975, 938)).save(OUT / "p_top.jpg", quality=95)
    print("wrote p_hero.jpg, p_top.jpg")


if __name__ == "__main__":
    timelines()
    faults()
    crops()
