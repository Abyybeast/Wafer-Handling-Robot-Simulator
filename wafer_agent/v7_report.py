"""Builds results/v4/compare7.md, compare7.csv and two plots for agent version 7 from finished runs (python -m wafer_agent.v4 summary).
No model is called and nothing is simulated. Plan and judging rules: docs/v7-test-plan.md."""
from __future__ import annotations

import csv
import json
import statistics as st

from .scenarios import FAULTS7, KINDS3, KINDS_T, LANGUAGE_OF, LANGUAGES, NOTES3, NOTES7, OUTSIDE, REQUESTS7
from .v4 import SETS, V4, V7_USD, cost, load, spent6, success
from .v4_report import sign_test

T_WHO = [("plan_rule7", 0, "Planner alone, cannot read"), ("plan_keyword7", 0, "Planner + keyword reader"),
         ("plan_keyword7_en", 0, "Planner + keyword reader on an English translation"), ("v7", 1, "Agent v7")]
OLD = [("notes3", "Third set, K1 to K40"), ("notes", "First set, W1 to W16"), ("notes2", "Second set, Q1 to Q24"), ("messy", "Badly typed, H1 to H24")]
FAULT_WHO = [("smart_rule", "Smart rule (version 5 without a note)"), ("plan_rule", "Planner and beams of version 6"), ("plan_rule7", "Planner and port sensors of version 7")]
COL = {"plan_rule7": "#0072BD", "plan_keyword7": "#77AC30", "plan_keyword7_en": "#4DBEEE", "v7": "#D95319", "smart_rule": "#0072BD", "plan_rule": "#7E2F8E"}
STRESS = V4.parent / "stress" / "hard.csv"
FIRST = dict(folder=V4 / "faults7_plan_rule7_first", stress=V4.parent / "stress" / "hard_first.csv")       # the counted runs of 2026-12-24, first beam place


def _set(which, c, k=0):
    got = load(which, c, k)
    if not got:
        return None
    rows, det = got
    return dict(n=len(rows), ok=sum(success(r) for r in rows.values()), wph=st.mean(float(r["wph"]) for r in rows.values()),
                wait=st.mean(float(r.get("think_time_s") or 0) for r in rows.values()), answers=sum(d["answers"] for d in det.values()),
                usd=sum(cost(d["agent"]) for d in det.values() if d.get("agent")))


def _stress(path):
    """The runs with bad controllers in one file: collisions, refused moves, and what happened to broken wafers."""
    with open(path, newline="", encoding="utf-8") as fh:
        bad = list(csv.DictReader(fh))
    hit = lambda rs, k: sum(int(r[k]) > 0 for r in rs)
    seen, miss = ([r for r in bad if int(r["broken"]) and int(r["measured"]) == m] for m in (1, 0))
    return dict(runs=len(bad), collisions=hit(bad, "collisions"), refused=sum(int(r["refused"]) for r in bad), seen=len(seen), seen_away=hit(seen, "put_away"),
                seen_onto=hit(seen, "damage"), missed=len(miss), missed_away=hit(miss, "put_away"), missed_onto=hit(miss, "damage"))


def numbers7():
    """Everything the documents and pages quote about version 7, from the recorded runs. The fault sets C and A are the runs with the
    sensors as they are now (two beams outside the blade and a height sensor); `first` is the counted run of 2026-12-24 with the first
    beam place, and `sensors` is results/v4/beam_layout.json."""
    out = dict(limit=V7_USD, usd=spent6("v7"))
    ids = [s.id for s in NOTES7]
    kind = dict(zip(ids, KINDS_T))
    ok = {c: [success(load("notes7", c, k)[0][i]) for i in ids] for c, k, _ in T_WHO}
    out["t"] = {c: dict(_set("notes7", c, k), lang={la: sum(o for i, o in zip(ids, ok[c]) if LANGUAGE_OF[i] == la) for la in LANGUAGES}) for c, k, _ in T_WHO}
    out["t_runs"] = [_set("notes7", "v7", k) for k in (1, 2, 3)]
    out["sign"] = sign_test(ok["v7"], ok["plan_keyword7_en"])
    out["sign_original"] = sign_test(ok["v7"], ok["plan_keyword7"])
    out["t_lost"] = [(i, LANGUAGE_OF[i], kind[i]) for i, o in zip(ids, ok["plan_keyword7_en"]) if not o]
    readings = [r for k in (1, 2, 3) for d in load("notes7", "v7", k)[1].values() for r in d["agent"]["readings"]]
    out["t_readings"] = dict(n=len(readings), stepped=sum(r["stepped"] for r in readings), least_sure=min(r["confidence"] for r in readings))
    out["e"] = {c: _set("requests7", c, k) for c, k, _ in T_WHO}
    rows, det = load("requests7", "v7", 1)
    blind = load("requests7", "plan_rule7")[0]
    out["e_rows"] = [dict(id=s.id, title=s.title, ok=success(rows[s.id]), wph=float(rows[s.id]["wph"]), wait=float(rows[s.id]["think_time_s"]),
                          answers=det[s.id]["answers"], usd=cost(det[s.id]["agent"]), blind_ok=success(blind[s.id]), blind_wph=float(blind[s.id]["wph"])) for s in REQUESTS7]
    out["known"] = {w: {c: _set(w, c, k) for c, k in (("plan_rule7", 0), ("plan_keyword7", 0), ("v6", 1), ("v7", 1))} for w, _ in OLD}
    six = [s.id for s, k in zip(NOTES3, KINDS3) if k in OUTSIDE]
    wait = lambda c, some: st.mean(float(load("notes3", c, 1)[0][i]["think_time_s"]) for i in some)
    out["k_wait"] = {c: dict(six=wait(c, six), rest=wait(c, [s.id for s in NOTES3 if s.id not in six])) for c in ("v6", "v7")}
    out["k_stepped"] = {c: [i for i, d in load("notes3", c, 1)[1].items() if any(r.get("stepped") for r in d["agent"]["readings"])] for c in ("v6", "v7")}
    out["faults"] = {}
    for which in ("faults7", "faults6", "test", "random"):
        out["faults"][which] = {}
        for c, _ in FAULT_WHO:
            rows = load(which, c)[0].values()
            out["faults"][which][c] = dict(n=len(rows), ok=sum(map(success, rows)), calls=sum(int(r["operator_pauses"]) for r in rows),
                                           needless=sum(int(r["avoidable_pauses"]) for r in rows), wph=st.mean(float(r["wph"]) for r in rows))
    broke = [s.id for s in FAULTS7 if any(f.kind == "broken" for f in s.faults)]
    out["broken"] = dict(n=len(broke))
    for c, _ in FAULT_WHO:
        rows, det = load("faults7", c)
        out["broken"][c] = dict(ok=sum(success(rows[i]) for i in broke), others=sum(success(r) for i, r in rows.items() if i not in broke),
                                onto=[i for i in broke if any("onto a piece" in w["text"] for w in det[i]["wrong"])])
    out["stress"] = _stress(STRESS)
    with open(FIRST["folder"] / "results.csv", newline="", encoding="utf-8") as fh:
        rows = {r["scenario"]: r for r in csv.DictReader(fh)}
    det = json.loads((FIRST["folder"] / "detail.json").read_text(encoding="utf-8"))
    out["first"] = dict(c=sum(map(success, rows.values())), wph=st.mean(float(r["wph"]) for r in rows.values()), broken_ok=sum(success(rows[i]) for i in broke),
                        onto=[i for i in broke if any("onto a piece" in w["text"] for w in det[i]["wrong"])], stress=_stress(FIRST["stress"]))
    out["sensors"] = json.loads((V4 / "beam_layout.json").read_text(encoding="utf-8"))
    live = [(p.parent.name, d["agent"]) for p in sorted(V4.glob("*_v7_r*/detail.json")) for d in json.loads(p.read_text(encoding="utf-8")).values() if d.get("agent")]
    out["practice_usd"] = sum(cost(a) for f, a in live if f.startswith("dev7"))
    counted = [a for f, a in live if not f.startswith("dev7")]
    calls = sum(a["api_calls"] for a in counted)
    out["answers"] = dict(all=sum(a["api_calls"] for _, a in live), counted=calls, seconds=sum(a["mean_latency_s"] * a["api_calls"] for a in counted) / calls)
    known = [(w, out["known"][w]["v7"], out["known"][w]["v6"]) for w, _ in OLD]
    f, g = out["faults"]["faults7"], out["faults"]["faults6"]
    out["demo"] = dict(known_run=sum(a["n"] for _, a, _ in known if a), known_ok=sum(a["ok"] for _, a, _ in known if a), known_all=sum(len(SETS[w]) for w, _ in OLD),
                       v6_same=sum(b["ok"] for _, a, b in known if a), not_run=[w for w, a, _ in known if not a], g=g["plan_rule7"]["ok"], c7=f["plan_rule7"]["ok"], c6=f["plan_rule"]["ok"])
    return out


def page7():
    """What the pages and the documents show of version 7: the counted numbers, the SECS/GEM link and the beam check, read from the result files."""
    N = numbers7()
    root = V4.parent.parent
    link = {}
    for r in csv.DictReader((V4.parent / "gem_link" / "link.csv").open(encoding="utf-8")):
        b = link.setdefault(r["set"], dict(n=0, same=0, ok=0, counted=0, notes=0, orders=0, messages=0, unanswered=0, refused=0))
        for k, col in (("same", "same_moves"), ("ok", "ok_link"), ("counted", "ok_counted"), ("notes", "notes"), ("orders", "orders_sent"), ("messages", "messages"),
                       ("unanswered", "unanswered"), ("refused", "refused")):
            b[k] += int(r[col])
        b["n"] += 1
    keep = ("limit", "usd", "t", "t_runs", "sign", "sign_original", "t_readings", "e", "e_rows", "known", "k_wait", "faults", "broken", "stress", "answers", "demo",
            "first", "sensors")
    return dict({k: N[k] for k in keep}, link=link)


def summary7():
    N = numbers7()
    t, e = N["t"], N["e"]
    cell = lambda s: f"{s['ok']} of {s['n']}" if s else "not run"
    L = ["# Agent version 7: notes in four languages, requests it was not built for, harder faults", "",
         "Built by `python -m wafer_agent.v4 summary` from finished runs; no model is called. Plan, committed before the runs, and result: "
         "`docs/v7-test-plan.md`. All results are from the simulator.", "",
         "## Fourth note set, T1 to T40: ten notes each in English, Mandarin, Malay and Tamil", "",
         "| Controller | Passed | " + " | ".join(LANGUAGES) + " | Wafers per hour |", "|---|---|" + "---|" * (len(LANGUAGES) + 1)]
    for c, _, name in T_WHO:
        b = "**" if c == "v7" else ""
        L.append(f"| {b}{name}{b} | {b}{cell(t[c])}{b} | " + " | ".join(f"{t[c]['lang'][la]} of 10" for la in LANGUAGES) + f" | {t[c]['wph']:.1f} |")
    x, y, p = N["sign"]
    x2, y2, p2 = N["sign_original"]
    r = N["t_readings"]
    L += ["", f"The row of version 7 is its first run. Its three runs passed {', '.join(str(s['ok']) for s in N['t_runs'])} of 40. "
              f"Of the {r['n']} readings in the three runs, {r['stepped']} went to step-by-step mode; the lowest confidence was {r['least_sure']:.2f}.", "",
          f"Version 7 against the keyword reader on translated notes, first run: {x} scenarios are passed by version 7 only, {y} by the keyword reader only "
          f"(exact two-sided sign test, p = {p:.5f}). Against the keyword reader on the notes as written: {x2} against {y2}, p = {p2:.7f}.", "",
          "Where the keyword reader on the translation fails: " + ", ".join(f"{i} ({la}, {k})" for i, la, k in N["t_lost"]) + ".", "",
          "The wafers per hour of the controllers without a model include runs that broke a note.", "",
          "## New requests, E1 to E12: kinds invented by a separate session", "",
          "| Controller | Passed | Wafers per hour |", "|---|---|---|"]
    for c, _, name in T_WHO:
        b = "**" if c == "v7" else ""
        L.append(f"| {b}{name}{b} | {b}{cell(e[c])}{b} | {e[c]['wph']:.1f} |")
    L += ["", "| Request | Version 7 | Wafers per hour | Robot waits for the model, s | Model answers | Cost, US$ | Planner alone | its wafers per hour |", "|---|---|---|---|---|---|---|---|"]
    for q in N["e_rows"]:
        L.append(f"| {q['id']} {q['title']} | {'kept' if q['ok'] else 'FAILED'} | {q['wph']:.1f} | {q['wait']:.0f} | {q['answers']} | {q['usd']:.2f} | "
                 f"{'kept' if q['blind_ok'] else 'broken'} | {q['blind_wph']:.1f} |")
    L += ["", f"None of the twelve fits an order of the planner, so the model decides every move of these lots. That costs {e['v7']['wait']:.0f} s of standing robot per lot "
              f"and US${e['v7']['usd'] / e['v7']['n']:.2f} per lot on average.", "",
          "## Known note sets", "", "| Note set | Planner alone | Planner + keyword reader | Version 6 | Version 7 |", "|---|---|---|---|---|"]
    for w, name in OLD:
        s = N["known"][w]
        L.append(f"| {name} | {cell(s['plan_rule7'])} | {cell(s['plan_keyword7'])} | {cell(s['v6'])} | **{cell(s['v7'])}** |")
    k6, k7, w = N["known"]["notes3"]["v6"], N["known"]["notes3"]["v7"], N["k_wait"]
    d = N["demo"]
    L += ["", (f"Not run with version 7: {', '.join(n for x, n in OLD if x in d['not_run'])}. " if d["not_run"] else
               f"Version 7 passed {d['known_ok']} of the {d['known_all']} known note scenarios; version 6 passed {d['v6_same']}. The second set and its badly typed copy were run "
               f"last, after the first limit of US$8 was raised to US${N['limit']:.2f}. ") + f"The live runs of version 7 cost about US${N['usd']:.2f}.", "",
          f"Rule of the test plan for the demo version: at least as many of the {d['known_all']} known note scenarios as version 6, at least 99 of G1 to G100, and more of "
          f"C1 to C100. Version 7: {d['known_ok']} of {d['known_all']}, {d['g']} of 100, and {N['first']['c']} of 100 in the counted run and {d['c7']} with the sensors as they are now "
          f"(version 6: {d['c6']}). "
          + ("Version 7 is the demo version." if not d["not_run"] and d["known_ok"] >= d["v6_same"] and d["g"] >= 99 and d["c7"] > d["c6"] else "Version 6 stays the demo version."), "",
          f"Third set, robot waiting for the model per lot: version 6 {k6['wait']:.1f} s, version 7 {k7['wait']:.1f} s. On the six notes about a limit on running chambers or a "
          f"load lock on hold: {w['v6']['six']:.1f} s and {w['v7']['six']:.1f} s. On the other 34: {w['v6']['rest']:.1f} s and {w['v7']['rest']:.1f} s. "
          f"Step-by-step mode in version 6: {', '.join(N['k_stepped']['v6'])}; in version 7: {', '.join(N['k_stepped']['v7']) or 'none'}. "
          f"Model answers: {k6['answers']} and {k7['answers']}. Wafers per hour: {k6['wph']:.1f} and {k7['wph']:.1f}.", ""]
    for which, title in (("faults7", "Harder faults, C1 to C100 (new)"), ("faults6", "Known faults, G1 to G100")):
        L += [f"## {title}", "", "| Controller | Successful | Calls to a person | of these needless | Wafers per hour |", "|---|---|---|---|---|"]
        for c, name in FAULT_WHO:
            f = N["faults"][which][c]
            b = "**" if c == "plan_rule7" else ""
            L.append(f"| {b}{name}{b} | {b}{f['ok']} of {f['n']}{b} | {f['calls']} | {f['needless']} | {f['wph']:.1f} |")
        L.append("")
    b = N["broken"]
    L += [f"Of C1 to C100, {b['n']} have a wafer that breaks in a chamber. Passed there: smart rule {b['smart_rule']['ok']}, version 6 {b['plan_rule']['ok']}, version 7 "
          f"{b['plan_rule7']['ok']}. Of the other {100 - b['n']}: {b['smart_rule']['others']}, {b['plan_rule']['others']} and {b['plan_rule7']['others']}. "
          + (f"In {', '.join(b['plan_rule7']['onto'])} the chip was too small for the six rim points: version 7 put the broken wafer away as good and put the next wafer onto the piece."
             if b["plan_rule7"]["onto"] else "Version 7 never put a wafer onto a piece."), "",
          f"These are the runs with the sensors as they are now: two beams outside the blade and a height sensor on the centre line of every port. The counted run of "
          f"2026-12-24 had the beams at a place that cannot be built. It passed {N['first']['c']} of 100 and {N['first']['broken_ok']} of the {b['n']}, and put a wafer onto a piece in "
          f"{', '.join(N['first']['onto'])}. C1 to C100 were known when the sensors were changed, so the row of version 7 is not a blind result (`results/v4/beam_layout.md`).", "",
          "Older fault sets, known when the planner was written:", "", "| Set | Smart rule | Version 6 | Version 7 |", "|---|---|---|---|"]
    for which, name in (("test", "Test set, 24 scenarios"), ("random", "Random faults, 40 scenarios")):
        f = N["faults"][which]
        L.append(f"| {name} | " + " | ".join(f"{f[c]['ok']} of {f[c]['n']}, {f[c]['wph']:.1f} wafers/h" for c, _ in FAULT_WHO) + " |")
    s, a = N["stress"], N["answers"]
    L += ["", "## Bad controllers", "",
          f"{s['runs']} runs with a random, a hostile and a stopping controller on A1 to A1000: {s['collisions']} with a collision, {s['refused']} refused moves "
          f"(`results/stress/hard.md`). A broken wafer came out of a chamber in {s['seen'] + s['missed']} of them. The port sensors measured the break in {s['seen']}: "
          f"{s['seen_away']} put away as good, {s['seen_onto']} with a wafer put onto the piece. Not measured in {s['missed']} (chip too small, or no working beams at that port): "
          f"{s['missed_away']} put away as good, {s['missed_onto']} with a wafer put onto the piece.", "",
          f"The run of 2026-12-24 with the first beam place (`results/stress/hard_first.md`): {N['first']['stress']['collisions']} with a collision, {N['first']['stress']['refused']} refused moves, "
          f"break measured in {N['first']['stress']['seen']} and not measured in {N['first']['stress']['missed']}.", "",
          "## Cost", "",
          f"All live runs of version 7: about US${N['usd']:.2f} (estimate from token counts and list prices), US${N['practice_usd']:.2f} of it for practice. "
          f"That is {a['all']} answers; the {a['counted']} counted ones took {a['seconds']:.1f} s each on average."]
    (V4 / "compare7.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    with open(V4 / "compare7.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["set", "controller", "run", "scenarios", "successful", "wafers_per_hour", "wait_for_model_s_per_lot", "model_answers", "usd"])
        line = lambda which, c, k, v: wr.writerow([which, c, k, v["n"], v["ok"], f"{v['wph']:.2f}", f"{v['wait']:.2f}", v["answers"], f"{v['usd']:.2f}"])
        for k, v in enumerate(N["t_runs"], 1):
            line("notes7", "v7", k, v)
        for c, _, _ in T_WHO[:3]:
            line("notes7", c, 0, t[c])
        for c, k, _ in T_WHO:
            line("requests7", c, k, e[c])
        for which, _ in OLD:
            for c, v in N["known"][which].items():
                if v:
                    line(which, c, int(c[0] == "v"), v)
        for which, by in N["faults"].items():
            wr.writerows([which, c, 0, v["n"], v["ok"], f"{v['wph']:.2f}", "0.00", 0, "0.00"] for c, v in by.items())
    plots7(N)
    print(f"results/v4/compare7.md: version 7, US${N['usd']:.2f}")
    return N


def plots7(N):
    """fig_v7_languages.png: T1 to T40 passed per language; fig_v7_faults.png: the two fault sets under three controllers."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 10,
                         "axes.axisbelow": True, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.grid": True, "grid.color": "#262626",
                         "grid.alpha": 0.15, "axes.edgecolor": "#262626", "axes.linewidth": 0.6, "figure.facecolor": "#F0F0F0",
                         "axes.facecolor": "white", "legend.edgecolor": "#262626", "legend.fancybox": False,
                         "legend.framealpha": 1.0, "xtick.direction": "in", "ytick.direction": "in"})
    fig, ax = plt.subplots(figsize=(9, 4.2))
    groups = [*LANGUAGES, "New requests\nE1 to E12"]
    for g, la in enumerate(groups):
        for j, (c, _, name) in enumerate(T_WHO):
            got, of = (N["t"][c]["lang"][la], 10) if g < len(LANGUAGES) else (N["e"][c]["ok"], N["e"][c]["n"])
            x = g + (j - 1.5) * 0.2
            ax.bar(x, 100 * got / of, 0.18, color=COL[c], edgecolor="#262626", linewidth=0.5, label=name if g == 0 else None)
            ax.text(x, 100 * got / of + 1.5, f"{got}/{of}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(len(groups)), [g.replace("Mandarin Chinese", "Mandarin") for g in groups])
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel("Scenarios passed (%)")
    ax.set_title("Notes in four languages and requests of a new kind: scenarios passed (simulation)")
    ax.grid(axis="x", visible=False)
    ax.tick_params(axis="x", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(V4 / "fig_v7_languages.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    sets = [("faults7", "Harder faults, C1 to C100 (new)"), ("faults6", "Known faults, G1 to G100")]
    for g, (which, _) in enumerate(sets):
        for j, (c, name) in enumerate(FAULT_WHO):
            f = N["faults"][which][c]
            x = g + (j - 1) * 0.26
            ax.bar(x, f["ok"], 0.24, color=COL[c] if c != "plan_rule7" else COL["v7"], edgecolor="#262626", linewidth=0.5, label=name if g == 0 else None)
            ax.text(x, f["ok"] + 1.2, f"{f['ok']}", ha="center", va="bottom")
    ax.set_xticks(range(len(sets)), [n for _, n in sets])
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel("Scenarios passed of 100")
    ax.set_title("Faults without notes: no model is called (simulation)")
    ax.grid(axis="x", visible=False)
    ax.tick_params(axis="x", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(V4 / "fig_v7_faults.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    print(json.dumps(summary7(), indent=1))
