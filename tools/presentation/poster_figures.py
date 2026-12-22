"""The two plots and two crops of the poster (presentation-assets/poster/poster_v2.html), drawn at the size they are
printed so their text stays readable. Same data and colours as make_figures.py; 1 inch = 100 px on the 2100 px sheet.
Usage: python tools/presentation/poster_figures.py"""
import json

import matplotlib.pyplot as plt
from PIL import Image

from make_figures import BLUE, GREY, ORANGE, RED, RES, ROOT, YELLOW, agent_runs, rows

OUT = ROOT / "presentation-assets" / "poster" / "assets"
REND = ROOT / "presentation-assets" / "renders"
EDGE = "#262626"
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12.5, "figure.facecolor": "white", "savefig.facecolor": "white"})


def save(fig, name):
    fig.savefig(OUT / name, dpi=300)
    plt.close(fig)
    print("wrote", name)


def throughput():
    rs = rows()
    runs = agent_runs(rs)
    ids = list(dict.fromkeys(r["scenario"] for r in rs))
    base = {r["scenario"]: r["wph"] for r in rs if r["policy"] == "baseline"}
    vals = [[run[i]["wph"] for run in runs] for i in ids]
    mean = [sum(v) / len(v) for v in vals]
    err = [[m - min(v) for m, v in zip(mean, vals)], [max(v) - m for m, v in zip(mean, vals)]]
    fig, ax = plt.subplots(figsize=(6.33, 2.95))
    x = range(len(ids))
    ax.bar([i - 0.21 for i in x], [base[i] for i in ids], 0.42, color=ORANGE, label="Fixed rule")
    ax.bar([i + 0.21 for i in x], mean, 0.42, yerr=err, error_kw=dict(elinewidth=1, ecolor=EDGE), color=BLUE,
           label=f"Agent, mean of {len(runs)} runs (line: min to max)")
    ax.set_xticks(list(x)); ax.set_xticklabels(ids, fontsize=10, rotation=90); ax.set_xlim(-0.7, len(ids) - 0.3)
    ax.set_ylim(0, 1.2 * max(max(v) for v in vals)); ax.set_ylabel("wafers per hour"); ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right", ncol=2, fontsize=10.5, columnspacing=1.2, handlelength=1.3)
    fig.tight_layout(pad=0.5)
    save(fig, "p_throughput.png")


def timelines(sc="S3"):
    """The same scenario under both controllers, on one time axis."""
    fig, axs = plt.subplots(1, 2, figsize=(10.9, 3.1), sharey=True)
    recs = [json.loads((RES / "runs" / f"{sc}_{p}.json").read_text(encoding="utf-8")) for p in ("agent", "baseline")]
    end = max(r["t_end"] for r in recs)
    for ax, r, who in zip(axs, recs, ("Agent", "Fixed rule")):
        pm = {i: s["name"] for i, s in enumerate(r["stations"]) if s["kind"] == "PM"}
        cats = ["Operator", "Robot"] + sorted(pm.values(), reverse=True)
        y = {n: k for k, n in enumerate(cats)}
        for idx, wid, a, b in r["pm_log"]:
            ax.barh(y[pm[idx]], b - a, left=a, height=0.66, color=YELLOW, edgecolor=EDGE, linewidth=0.6)
            ax.text((a + b) / 2, y[pm[idx]], str(wid), ha="center", va="center", fontsize=10)
        for g in r["segments"]:
            if g["kind"] != "wait":
                ax.barh(y["Robot"], g["T"], left=g["t0"], height=0.5, color=BLUE, linewidth=0)
            elif g.get("why") == "operator":
                ax.barh(y["Operator"], g["T"], left=g["t0"], height=0.66, color=RED)
                ax.text(g["t0"] + g["T"] / 2, y["Operator"], f"pause {g['T']:.0f} s", color="white", ha="center", va="center", fontsize=11)
        for e in r["log"]:
            if e["kind"] == "offline":
                nm = e["text"].split()[0]
                ax.barh(y[nm], r["t_end"] - e["t"], left=e["t"], height=0.66, color="#EFEFEF", edgecolor=GREY, hatch="//", linewidth=0.6, zorder=1)
                ax.text((e["t"] + r["t_end"]) / 2, y[nm], "out of use", ha="center", va="center", fontsize=11, bbox=dict(facecolor="white", edgecolor="none", pad=1.2))
            if e["kind"] == "fault":
                ax.axvline(e["t"], color=RED, linewidth=1.6, linestyle="--", zorder=3)
                ax.text(e["t"] - 6, len(cats) - 0.42, "wafer sticks", color=RED, fontsize=11, ha="right", va="center")
        ax.set_yticks(range(len(cats))); ax.set_yticklabels(cats); ax.set_ylim(-0.6, len(cats) - 0.05)
        ax.set_xlim(0, end); ax.set_xlabel("time (s)"); ax.grid(axis="y", visible=False)
        m = r["metrics"]
        ax.set_title(f"{who}: {m['done']} of {m['wafers']} wafers, {m['wph']:.1f} wafers/h, {m['operator_pauses']} operator call{'' if m['operator_pauses'] == 1 else 's'}")
    fig.tight_layout(pad=0.5, w_pad=1.6)
    save(fig, "p_timelines.png")


def crops():
    """Crops that keep the whole tool in the picture."""
    Image.open(REND / "cad_hero_1920x1080.png").convert("RGB").crop((430, 75, 1430, 1075)).save(OUT / "p_hero.jpg", quality=93)
    Image.open(REND / "cad_top_labelled_1080x1080.png").convert("RGB").crop((85, 148, 975, 938)).save(OUT / "p_top.jpg", quality=95)
    print("wrote p_hero.jpg, p_top.jpg")


if __name__ == "__main__":
    throughput()
    timelines()
    crops()
