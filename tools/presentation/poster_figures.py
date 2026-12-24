"""The two plots and two crops of the poster (presentation-assets/poster/poster_v2.html), drawn at the size they are
printed so their text stays readable. Same data (results/v4/) and colours as note_figures.py; 1 inch = 100 px on the 2100 px sheet.
Usage: python tools/presentation/poster_figures.py"""
import sys

import matplotlib.pyplot as plt
from PIL import Image

from make_figures import BLUE, GREY, RED, ROOT, YELLOW
from note_figures import PURPLE, rec

sys.path.insert(0, str(ROOT))
from wafer_agent.scenarios import ANY_BY_ID  # noqa: E402
from wafer_agent.v7_report import numbers7  # noqa: E402

OUT = ROOT / "presentation-assets" / "poster" / "assets"
REND = ROOT / "presentation-assets" / "renders"
EDGE = "#262626"
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12.5, "figure.facecolor": "white", "savefig.facecolor": "white"})


def save(fig, name):
    fig.savefig(OUT / name, dpi=300)
    plt.close(fig)
    print("wrote", name)


def timelines(sc="K29"):
    """The same two notes with both readers, on one time axis: which chamber runs which wafer, and when the robot waits for the model."""
    n1, n2 = ANY_BY_ID[sc].notes
    pm = next(o["pm"] for o in n2.orders if o["kind"] == "avoid")
    fig, axs = plt.subplots(1, 2, figsize=(10.9, 3.1), sharey=True)
    recs = [rec("notes3_v7_r1", sc, "agent"), rec("notes3_plan_keyword7", sc, "plan_rule7")]
    end = max(r["t_end"] for r in recs)
    for ax, r, who in zip(axs, recs, ("AI agent, version 7", "Keyword reader")):
        idx = {i: s["name"] for i, s in enumerate(r["stations"]) if s["kind"] == "PM"}
        cats = ["AI reads", "Robot"] + sorted(idx.values(), reverse=True)
        y = {n: k for k, n in enumerate(cats)}
        t0 = max((b for i, _, a, b in r["pm_log"] if idx[i] == pm and a < n2.t), default=n2.t)     # a wafer already inside may finish
        ax.barh(y[pm], end - t0, left=t0, height=0.86, color="#EDEDED", edgecolor=GREY, hatch="//", linewidth=0.6, zorder=1)
        bad = []
        for i, wid, a, b in r["pm_log"]:
            late = idx[i] == pm and a > n2.t
            bad += [wid] if late else []
            ax.barh(y[idx[i]], b - a, left=a, height=0.66, color=RED if late else YELLOW, edgecolor=EDGE, linewidth=0.6, zorder=3)
            x = (a + b) / 2
            for line in (n1.t, n2.t):
                x = line + 9 if abs(x - line) < 8 else x
            ax.text(x, y[idx[i]], str(wid), ha="center", va="center", fontsize=10, color="white" if late else "black", zorder=4)
        for g in r["segments"]:
            if g["kind"] != "wait":
                ax.barh(y["Robot"], g["T"], left=g["t0"], height=0.5, color=BLUE, linewidth=0)
            elif g.get("why") == "think":
                ax.barh(y["AI reads"], g["T"], left=g["t0"], height=0.5, color=PURPLE, linewidth=0)
        for n in (n1, n2):
            ax.axvline(n.t, color=PURPLE, linewidth=1.6, zorder=5)
        ax.text(n1.t - 4, len(cats) - 0.36, "note 1", color=PURPLE, fontsize=11, fontweight="bold", va="center", ha="right")
        ax.text(n2.t + 4, len(cats) - 0.36, f"note 2: “… it's {pm}”", color=PURPLE, fontsize=11, fontweight="bold", va="center")
        ax.set_yticks(range(len(cats))); ax.set_yticklabels(cats); ax.set_ylim(-0.6, len(cats) - 0.02)
        ax.set_xlim(0, end); ax.set_xlabel("time (s)"); ax.grid(axis="y", visible=False)
        m = r["metrics"]
        ax.set_title(f"{who}: {m['done']} of {m['wafers']} wafers, " + (f"{' and '.join(map(str, bad))} against the note" if bad else f"nothing new into {pm}"),
                     color=RED if bad else EDGE)
    fig.tight_layout(pad=0.5, w_pad=1.6)
    save(fig, "p_timelines.png")


def faults():
    """The 100 harder fault scenarios (C1 to C100, 17 with a broken wafer): runs done right, and wafers per hour. No model is called in any
    of them. The last bar is not a blind result: the faults were known when the beams were moved and the height sensor was added."""
    V = numbers7()
    F = V["faults"]["faults7"]
    now = F["plan_rule7"]            # the simulator as it is now: beams moved, height sensor added
    bars = [("Earlier rule", F["smart_rule"]["ok"], F["smart_rule"]["wph"], GREY, None),
            ("Version 6", F["plan_rule"]["ok"], F["plan_rule"]["wph"], PURPLE, None),
            ("Version 7, counted", V["first"]["c"], V["first"]["wph"], "#EA5B0C", None),
            ("Version 7 now *", now["ok"], now["wph"], "#F7C9A8", "//")]
    fig, ax = plt.subplots(figsize=(6.33, 3.15))
    for k, (name, ok, wph, color, hatch) in enumerate(reversed(bars)):
        ax.barh(k, ok, 0.66, color=color, edgecolor=EDGE, linewidth=0.6, hatch=hatch)
        ax.text(ok - 2, k, str(ok), va="center", ha="right", fontsize=13, fontweight="bold", color="white" if color in (GREY, PURPLE) else "black",
                bbox=dict(facecolor=color, edgecolor="none", pad=1.5) if hatch else None)
        ax.text(103, k, f"{wph:.1f}", va="center", fontsize=12.5)
    ax.text(103, len(bars) - 0.42, "wafers/h", fontsize=11, color=EDGE)
    ax.set_yticks(range(len(bars)), [b[0] for b in reversed(bars)], fontsize=12); ax.set_xlim(0, 100); ax.set_ylim(-0.5, len(bars) - 0.5)
    ax.set_xlabel("harder fault scenarios done right, of 100"); ax.grid(axis="y", visible=False)
    fig.tight_layout(pad=0.5)
    fig.subplots_adjust(right=0.86, top=0.9)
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
