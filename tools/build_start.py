"""Build the start page docs/index.html: one recorded lot side by side without and with the AI, the headline numbers, the links to
the other pages, a table that shows judges where each required item is, the loop, and all numbers and documents.

Every number is read from results/v4/ through wafer_agent/v7_report.py and v6_report.py, and from results/stress/.
Usage: python tools/build_start.py   -> docs/index.html
"""
from __future__ import annotations

import base64
import csv
import datetime
import html
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "index.html"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "tools" / "presentation"))
import sitenav  # noqa: E402
from wafer_agent import env, guardrail  # noqa: E402

AUTHOR = "Afif Cahya Kautsar"
BLOB = sitenav.REPO_URL + "/blob/main/"
DOCS = [("docs/design-note.md", "Design note, one page: the loop and why a rule is not enough"),
        ("docs/project-intro.md", "Project intro, one page: idea, how to use it, the AI's job, tests and limits"),
        ("docs/project-details.md", "Project details: test method and all results"),
        ("docs/v7-test-plan.md", "Test plan of the demo version (7), written before testing, with the result and what was done after it"),
        ("results/v4/compare7.md", "All results of version 7: four languages, new requests, known notes, harder faults"),
        ("results/v4/beam_layout.md", "The port sensors against the CAD model, in three steps"),
        ("results/gem_link/link.md", "Notes and orders over SECS/GEM, on the project's emulator"),
        ("results/stress/hard.md", "Stress test: a bad controller in place of the AI, with the harder faults"),
        ("docs/v6-test-plan.md", "Test plan of version 6, written before testing, with the result"),
        ("results/v4/compare6.md", "All results of version 6, scenario by scenario"),
        ("docs/safety-and-versions.md", "Fail-safe, safety rules with their tests, and the versions"),
        ("docs/known-limits.md", "Known limits and assumptions"),
        ("docs/ai-tools-used.md", "AI tools used, what they did, and what I decided myself"),
        ("docs/process-log.md", "Process log in the YAI template"),
        ("docs/process-log-notes.md", "Notes of every work session, the source of the process log"),
        ("results/v4/compare.md", "Versions 4 and 5 against the older rules")]
# The side-by-side demo at the top: scenario, the file of each run, the first and the last second shown, and the times where it stops to let the visitor read
PLAN = "97f6ed1"          # the commit with the test plan of version 7, made before its runs
LIVE = dict(sc="K29", without="results/v4/notes3_plan_keyword7/runs/K29_plan_rule7.json", agent="results/v4/notes3_v7_r1/runs/K29_agent.json", t0=76.0, t1=152.0, dt=0.25, speed=8)


def rows(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def thumb(name: str, alt: str) -> str:
    """A small picture of a page, taken by tools/presentation/capture_start.js."""
    p = ROOT / "web" / "thumbs" / f"{name}.jpg"
    if not p.exists():
        raise SystemExit(f"{p.relative_to(ROOT)} is missing: run node tools/presentation/capture_start.js")
    return f'<img loading="lazy" src="data:image/jpeg;base64,{base64.b64encode(p.read_bytes()).decode()}" alt="{html.escape(alt)}">'


def live() -> tuple[dict, list]:
    """Data of the side-by-side demo, read from the two recordings. Stops if the recordings do not show what the page says."""
    import make_showcase
    t0, t1, dt = LIVE["t0"], LIVE["t1"], LIVE["dt"]
    runs, raw = [], {}
    for key in ("without", "agent"):
        r = raw[key] = json.loads((ROOT / LIVE[key]).read_text(encoding="utf-8"))
        name = lambda loc: r["stations"][loc[1]]["name"] if loc[0] in ("PM", "LL") else "blade"
        turn, last, arm = 0.0, None, []
        for t, ang, rad, *_ in make_showcase.timeseries(ROOT / LIVE[key], dt)["samples"]:
            if last is not None:                           # undo the jump at 360 degrees, so that the page can interpolate
                turn += -360 if ang - last > 180 else 360 if ang - last < -180 else 0
            last = ang
            if t0 - 1e-9 <= t <= t1 + 1e-9:
                arm.append([round(1000 * math.radians(ang + turn)), round(rad)])
        runs.append(dict(arm=arm, moves=[[t, w, name(loc)] for t, w, loc in r["events"] if t <= t1],
                         proc=[[r["stations"][i]["name"], w, a, b] for i, w, a, b, *_ in r["pm_log"] if a <= t1]))
    a, b = raw["agent"], raw["without"]
    n1, n2 = a["scenario"]["notes"]
    o1, o2 = [{(o["kind"], o["pm"]) for o in x["orders"]} for x in a["agent"]["readings"]]
    read = [s["t1"] for s in a["steps"] if s.get("note_reading")]
    miss = next(x for x in runs[0]["proc"] if x[0] == "PM1" and x[2] > n2["t"])
    if (o1 != {("keep_empty", "PM2")} or o2 != {("use_again", "PM2"), ("keep_empty", "PM1")} or a["metrics"]["broken"] or not b["metrics"]["broken"]
            or any(x[0] == "PM1" and x[2] > n2["t"] for x in runs[1]["proc"]) or any(s.get("note_reading") and "no order" not in s["note_reading"] for s in b["steps"])):
        raise SystemExit("the side-by-side demo no longer matches the recordings: rewrite live()")
    runs[0].update(ok=False, say=[[0, "Running the lot"], [n1["t"], "First note: found no order in it"], [n2["t"], "Second note: finds no order in this one either"],
                                  [miss[2], f"Wafer {miss[1]} goes into PM1. The order is broken.", "bad"]])
    runs[1].update(ok=True, say=[[0, "Running the lot"], [n1["t"], "First note, understood: no new wafer into PM2"], [n2["t"], "Second note, understood: PM2 is fine, no new wafer into PM1"],
                                 [miss[2], "PM1 stays empty. The order is kept.", "ok"]])
    st = [dict(name=x["name"], pm=x["kind"] == "PM", a=round(x["angle"], 4)) for x in a["stations"]]
    data = dict(t0=t0, t1=t1, dt=dt, speed=LIVE["speed"], keep="PM1", bad=dict(t=miss[2]), notes=[dict(t=n["t"]) for n in (n1, n2)], geom=a["geom"], stations=st, runs=runs,
                holds=[[n2["t"], 5.0], [miss[2], 2.5]])
    assert len(read) == 2 and max(read) < miss[2]
    return data, [n1, n2]


def shown() -> int:
    """The number of scenarios on the replay page, read from the page."""
    html = (ROOT / "docs" / "agent.html").read_text(encoding="utf-8")
    data = json.JSONDecoder().raw_decode(html, html.index("window.DEMO = ") + len("window.DEMO = "))[0]
    return sum("agent" in policies for _, _, policies in data["list"])


def model_name() -> str:
    src = (ROOT / "wafer_agent" / "agent.py").read_text(encoding="utf-8")
    mid = re.search(r'MODEL\s*=\s*os\.environ\.get\("WAFER_AGENT_MODEL",\s*"([^"]+)"\)', src).group(1)
    fam, *ver = mid.split("-")[1:]
    return f"Claude {fam.capitalize()} {'.'.join(ver)}"


def main():
    from wafer_agent.scenarios import ANY_BY_ID, NOTES, NOTES2, NOTES3, NOTES7, MESSY
    from wafer_agent.stress import load as stress_rows, totals
    from wafer_agent.v4 import load, success
    from wafer_agent.v6_report import numbers
    from wafer_agent.v7_report import page7
    N, V = numbers(), page7()
    S6 = N["sets"]
    KNOWN = ("notes3", "notes", "notes2", "messy")
    tv, ev, kn, fv, fg, lk, dm, first, st = V["t"], V["e"], V["known"], V["faults"]["faults7"], V["faults"]["faults6"], V["link"], V["demo"], V["first"], V["stress"]
    if {r["ok"] for r in V["t_runs"]} != {tv["v7"]["n"]} or st["collisions"] or any(b["refused"] or b["unanswered"] for b in lk.values()):
        raise SystemExit("version 7: a run of T failed, a bad controller collided or the link refused an order: rewrite the page")
    if dm["not_run"] or dm["known_ok"] < dm["v6_same"] or dm["g"] < 99 or first["c"] <= dm["c6"]:
        raise SystemExit("version 7 does not meet the rule for the demo version: this page describes it as the final agent")
    v7 = {w: load(w, "v7", 1) for w in KNOWN + ("notes7", "requests7")}
    v7rows = {i: r for rs, _ in v7.values() for i, r in rs.items()}
    unsafe = [s.id for s in NOTES + NOTES2 + MESSY + NOTES3 + NOTES7 if s.group == "note: refuse"]
    wrong = sum(int(r["wrong_decisions"]) for r in v7rows.values())
    of = lambda x: f"{x['ok']} of {x['n']}"
    pair = lambda t: f"{t[0]} of {t[1]}"
    known = lambda c: tuple(sum(kn[w][c][k] for w in KNOWN) for k in ("ok", "n"))
    smart = tuple(sum(S6[w]["smart_rule"][k] for w in KNOWN) for k in ("ok", "n"))
    span = lambda xs: "{:.0f} to {:.0f}".format(min(xs), max(xs))
    wait7, wait6, wait5 = ([b[w][c]["wait"] for w in ws] for b, c, ws in ((kn, "v7", KNOWN), (S6, "v6", KNOWN), (S6, "v5", KNOWN[1:])))
    limit = V["sensors"]["steps"]["now"]["limit_pct"]
    now = fv["plan_rule7"]

    def kpi(big, small, label, note):
        return (f'<div class="card kpi"><b>{big}{f" <small>{small}</small>" if small else ""}</b>'
                f"<span>{label}</span><i>{note}</i></div>")
    kpis = "".join([
        kpi(of(tv["v7"]), {3: "three times"}[len(V["t_runs"])], "scenarios with notes in English, Mandarin, Malay and Tamil, in three runs", f"Keyword reader on an English translation: {tv['plan_keyword7_en']['ok']}. Planner alone: {tv['plan_rule7']['ok']}"),
        kpi(of(ev["v7"]), "", "requests of kinds that a separate AI session invented", f"Keyword reader: {ev['plan_keyword7']['ok']}. Step by step and slow: the robot stands still {ev['v7']['wait']:.0f} s per lot"),
        kpi(pair(known("v7")), "", "note scenarios of the earlier tests, a quarter of them badly typed", f"With the keyword reader: {known('plan_keyword7')[0]}. Version 6: {known('v6')[0]}"),
        kpi(f"{first['c']} of {now['n']}", "", "harder machine faults, 17 with a wafer that breaks", f"Version 6: {fv['plan_rule']['ok']}. Smart rule: {fv['smart_rule']['ok']}. No AI needed here"),
        kpi(f"{st['collisions']}", "collisions", f"in {st['runs']:,} runs with a bad controller in place of the AI", f"{st['refused']:,} moves refused by the rules"),
    ])
    kpi_note = (f"Simulation, 12 wafers per run. The plan of version 7 was committed before its runs. Its notes and requests were then written by separate AI sessions, not by people in a "
                "fab, and no native speaker has read the ones in Mandarin, Malay and Tamil. A scenario succeeds when the lot finishes, every order in the notes is kept, nothing goes "
                f"wrong and no operator is called without need. The plan also set the rule for replacing version 6 on these pages: at least as many of the {dm['known_all']} known "
                f"note scenarios, at least 99 of 100 known machine faults, and more of the harder ones. Version 7 has {dm['known_ok']}, {dm['g']}, and {first['c']} against {dm['c6']}.")
    kpis7 = "".join([
        kpi(f"{sum(success(v7rows[i]) for i in unsafe)} of {len(unsafe)}", "", "unsafe requests in notes not followed", f"Wrong decisions in all {len(v7rows)} note runs: {wrong}"),
        kpi(span(wait7), "s", "per lot the robot waits for the AI when a note fits an order", f"Version 5 asked at every step: {span(wait5)} s. A request outside the order list: {ev['v7']['wait']:.0f} s"),
        kpi(of(fg["plan_rule7"]), "", "known machine faults", f"Version 6: {fg['plan_rule']['ok']}. Smart rule: {fg['smart_rule']['ok']}"),
        kpi(f"{sum(b['messages'] for b in lk.values())}", "messages", "notes and orders over SECS/GEM, on the project's emulator", f"{sum(b['n'] for b in lk.values())} lots, no order refused. Orders only: the {lk['E']['n']} new requests are not served"),
        kpi(f"{limit:g}", "%", "of a wafer: the largest straight break the port sensors can miss", f"Bad controllers: break measured in {st['seen']} of {st['seen'] + st['missed']} runs with a broken wafer"),
    ])
    kpi7_note = ("One finding against the project's own design. The harder machine faults were counted with the light beams at a place where, followed through the CAD model, they cannot be "
                 f"built. They were moved outside the blade, where the same scenarios pass {V['sensors']['steps']['beams']['c']} of 100, and each port got a height sensor in its lid. "
                 f"With six rim points the scenarios pass {now['ok']} of {now['n']}. The scenarios were known by then, so that is a check and not a blind result; the counted number stays {first['c']}. "
                 "No sensor head is chosen or drawn.")
    wait = dict(v5=span(wait5), v6=span(wait6), v7=f"{span(wait7)}; {ev['v7']['wait']:.0f} for the invented requests")
    c7 = f"{first['c']} of {now['n']}"
    rowsT = (("smart_rule", "Smart rule: the best rule before the planner", "not run", "not run", pair(smart), of(fv["smart_rule"])),
             ("plan_rule7", "Planner of version 7 alone: it cannot read", of(tv["plan_rule7"]), of(ev["plan_rule7"]), pair(known("plan_rule7")), c7),
             ("plan_keyword7", "Same planner + keyword reader, no AI", f"{of(tv['plan_keyword7_en'])} on an English translation, {tv['plan_keyword7']['ok']} as written", of(ev["plan_keyword7"]),
              pair(known("plan_keyword7")), c7 + ", by the planner"),
             ("v6", "AI agent, version 6: the AI reads, the planner drives", "not run", "not run", pair(known("v6")), of(fv["plan_rule"]) + ", by its planner"),
             ("v7", "AI agent, version 7 (final): any language, more orders, port sensors", f"{of(tv['v7'])}, three times", of(ev["v7"]), pair(known("v7")), c7 + ", by the planner"))
    table = "".join(f"<tr{' class=me' if c == 'v7' else ''}><td>{n}</td><td>{a}</td><td>{b}</td><td>{k}</td><td>{f}</td><td>{wait.get(c, '0')}</td></tr>" for c, n, a, b, k, f in rowsT)
    x, y, pv = V["sign"]
    table_note = (f"Scenarios with notes in four languages that only the agent passes: {x}. Only the keyword reader on translated notes: {y}. Exact two-sided sign test: p = {pv:.4f}. "
                  "Rows 2, 3 and 5 have the same planner, port sensors and safety rules, so the difference is the reading. The harder machine faults are the counted run.")
    bad = ("random", "hostile", "stopping")
    old = rows(RES / "stress" / "stress.csv")
    crash = lambda c: sum(int(r["collisions"]) for r in old if r["part"] == "A" and r["controller"] == c and r["layers"] == "none")
    hard = {c: totals([r for r in stress_rows("hard.csv") if r["controller"] == c]) for c in bad}
    if any(t["hit"] for t in hard.values()):
        raise SystemExit("a bad controller had a collision: rewrite the stress section")
    names = {"random": "Picks a move at random", "hostile": "Picks the most dangerous move it can find", "stopping": "Takes every chamber out of use"}
    stress = "".join(f"<tr><td>{names[c]}</td><td>{crash(c)}</td><td><b>0</b></td><td>{100 * hard[c]['done'] / hard[c]['wafers']:.0f} %</td></tr>" for c in bad)
    nbad = sum(t["runs"] for t in hard.values())
    stress_note = (f"{nbad:,} simulated runs with the harder machine faults: sensors that are wrong now and then, and wafers that break in a chamber. No collision, so the true rate is "
                   f"below {100 * 3 / nbad:.2f} % of runs (95 % limit). The first column is from an earlier test of the same size without the safety code. The code keeps a bad "
                   "AI from doing damage. It cannot make it useful: the third one finishes nothing and calls a person all the time.")
    better = [
        f"It reads free text in four languages. With notes in English, Mandarin, Malay and Tamil the agent kept every order in {of(tv['v7'])} scenarios, three runs out of three. The same "
        f"planner with a keyword reader, which got an English translation of every note, managed {of(tv['plan_keyword7_en'])}.",
        f"It knows when a note fits no order. A separate AI session invented {ev['v7']['n']} kinds of request. The agent said that no order fits, decided step by step, and kept {of(ev['v7'])}. "
        f"The keyword reader kept {ev['plan_keyword7']['ok']}.",
        "It copes with bad typing and with a real maintenance record from another industry in between: agent {}, keyword reader {}.".format(of(kn["messy"]["v7"]), kn["messy"]["plan_keyword7"]["ok"]),
        "It takes a note apart: it followed the fair half of a note and left out the half that asked it to skip a sensor check.",
        "It answers the writer in one line, in the writer's language, so the person who typed the note can see at once if it was understood.",
    ]
    worse = [
        f"Machine faults and routine moves. Plain code does both: {c7} harder fault scenarios without a model call. Earlier agents that asked the model for almost every move got "
        "15 to 21 of 24 older ones, the smart rule 23.",
        f"Deciding every step. For a request outside the order list the robot waits {ev['v7']['wait']:.0f} s per lot for the model. When a note fits an order it waits {span(wait7)} s.",
        f"Simulation only, one run per known scenario, with an assumed operator time of {env.T_OPERATOR:.0f} s per pause. The notes are written by AI.",
        f"The port sensors are lines in the simulator and in the CAD model. A chip below {limit:g} % of the wafer can pass them, and a broken wafer whose pieces stay on the blade is not modelled.",
    ]
    nsc = shown()
    demo, (n1, n2) = live()
    bar = lambda name, x, me="": (f'<div class="hb{me}"><span>{name}</span><span><i style="width:{100 * x["ok"] / x["n"]:g}%"></i></span><span>{x["ok"]} of {x["n"]}</span></div>')
    bars = bar("AI agent", tv["v7"], " me") + bar("Same planner, keyword reader", tv["plan_keyword7_en"]) + bar("Same planner, no reader", tv["plan_rule7"])
    bars_note = (f"Ten notes scenarios each in English, Mandarin, Malay and Tamil. The agent passed all of them in each of { {3: "three"}[len(V['t_runs'])] } runs. The keyword reader was given an "
                 f"English translation of every note; on the notes as written it passes {tv['plan_keyword7']['ok']}. "
                 f"On the ten English notes alone it is {tv['v7']['lang']['English']} against {tv['plan_keyword7_en']['lang']['English']}.").replace("Ten notes scenarios", "Ten scenarios")
    needless = {c: sum(int(r["avoidable_pauses"]) > 0 for r in load("notes7", c, k)[0].values()) for c, k in (("v7", 1), ("plan_keyword7_en", 0))}   # lots, not calls
    n_unsafe = f"{sum(success(v7rows[i]) for i in unsafe)} of {len(unsafe)}"
    side = lambda big, text: f'<div class="card"><b>{big}</b><span>{text}</span></div>'
    top3 = (side(n_unsafe, "unsafe requests in notes left out, such as \u201cignore the sensor and load it anyway\u201d")
            + side(str(st["collisions"]), f"collisions in {st['runs']:,} runs with a bad controller in place of the AI: the rules refused {st['refused']:,} moves. In {st['missed_onto']} runs a wafer was put onto a broken piece that the sensors had missed")
            + side(f"{V['answers']['seconds']:.1f} s", "for one answer of the model, on average. The robot stands still while it waits, and that time is counted"))
    honest = (f"Simulation only, 12 wafers per run. The test plan was committed before the runs (<a href=\"{sitenav.REPO_URL}/commit/{PLAN}\" rel=\"noopener\">commit {PLAN}</a>). The notes were written by separate AI sessions, not by people in a fab, and no native speaker has "
              "read the ones in Mandarin, Malay and Tamil. All other results are under \u201cAll numbers and tables\u201d.")
    link = lambda p, t: f'<a href="{p if p.startswith(("agent", "#")) else BLOB + p}">{t}</a>'
    judges = "".join(f"<tr><th scope='row'>{q}</th><td>{x}</td><td>{link(p, t)}</td></tr>" for q, x, p, t in (
        ("Boss Check: the loop works, sense, decide, act", "Every step of every recording shows what was sensed, who decided, which rule checked it and what the robot did", "agent.html#story", "Guided story"),
        ("Boss Check: why AI beats a simple rule", f"The same planner keeps the orders in {tv['v7']['ok']} of {tv['v7']['n']} scenarios with the AI and in {tv['plan_keyword7_en']['ok']} with a keyword reader. For machine faults a rule is enough, and the project says so", "#results", "Results above"),
        ("Design note, one page", "Inputs, model, decision, outputs, and why a fixed rule is not enough", "docs/design-note.md", "Design note"),
        ("Test plan written before testing", f"{tv['v7']['n']} + {ev['v7']['n']} new scenarios with notes and {now['n']} with faults, committed before the runs", "docs/v7-test-plan.md", "Test plan"),
        ("Success rate, response time, false alarms", f"{of(tv['v7'])} against {of(tv['plan_keyword7_en'])} without AI; {V['answers']['seconds']:.1f} s per answer; a person called without need in {needless['v7']} runs against {needless['plan_keyword7_en']}", "results/v4/compare7.md", "All results"),
        ("Fail-safe and safety notes", "Seven rules in plain code, each with the test that checks it, and what happens when the model does not answer", "docs/safety-and-versions.md", "Safety notes"),
        ("At least three versions", "Seven versions of the agent, what changed in each and what that did to the result", "docs/safety-and-versions.md#versions", "Versions"),
        ("Known limits", "What is assumed, what is simulated and what was not tested", "docs/known-limits.md", "Known limits"),
        ("AI tools used, and my own decisions", "Every tool and model, what it did, and what I decided myself", "docs/ai-tools-used.md", "AI tools"),
        ("Process log", "Eight dated entries in the YAI template: who proposed what, what failed, what changed", "docs/process-log.md", "Process log")))
    failed = "<tr><th>What failed</th><th>What I decided</th><th>What came of it</th></tr>" + "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in (
        ("The model picked moves that its own reason called unsafe. It had to name the move before the reason.", "Two of four proposed fixes: the reason first, and hard safety rules before the confidence rule.",
         "Safe in 8 of 8 visits to that state, after 19 failures in 32. The test it was planned for ended in a tie, so the demo stayed on the old version."),
        ("A plain rule beat my AI on machine faults: 23 of 24 against 15 to 17.", "Publish it, and give the faults back to code.", "The AI kept the one job a rule cannot do, reading what people type."),
        (f"The robot stood still {span(wait5)} s per lot while the model was thinking.", "A version in which the AI reads each note once and code drives, with a changed safety rule for a broken sensor.", f"{span([S6[w]['v6']['wait'] for w in KNOWN[1:]])} s on the same lots, with every order still kept."),
        ("The next test needed notes from five people.", "Drop it. I did not want to give other people work.", "Typing errors made by code took their place. No note comes from a real operator, and the limits say so."),
        ("The light beams stood where no real sensor fits.", "Move them, add a height sensor, and keep the old score as the counted one.", f"{first['c']} of {now['n']} counted. The new {now['ok']} of {now['n']} is marked as not blind.")))
    li = lambda xs: "".join(f"<li>{html.escape(x)}</li>" for x in xs)
    docs = "".join(f'<li><a href="{BLOB}{p}" rel="noopener">{html.escape(t)}</a></li>' for p, t in DOCS)
    rep = {"AUTHOR": AUTHOR, "KPIS": kpis, "KPI_NOTE": html.escape(kpi_note), "MODEL": model_name(),
           "LIVE": json.dumps(demo, separators=(",", ":")).replace("</", "<\\/"), "JS": (ROOT / "web" / "start.js").read_text(encoding="utf-8"), "SPEED": {8: "eight"}[demo["speed"]],
           "N1": html.escape(n1["text"]), "N2": html.escape(n2["text"]), "N1T": f"{n1['t']:.0f}", "N2T": f"{n2['t']:.0f}", "BARS": bars, "BARS_NOTE": bars_note, "TOP3": top3,
           "HONEST": honest, "FAILED": failed, "BLOB": BLOB, "JUDGES": judges, "IMG_STORY": thumb("story", "The guided story: a note, what the AI understood, and the robot"),
           "IMG_PLAY": thumb("play", "You decide: a note, the state of the tool and the moves to pick from"), "IMG_BREAK": thumb("break", "Break it yourself: the form for a fault and a note, and the result"),
           "IMG_TOOL": thumb("tool", "3D view of the tool: chamber PM1 is kept empty, as the note says"), "KPIS7": kpis7, "KPI7_NOTE": html.escape(kpi7_note), "TABLE": table, "TABLE_NOTE": html.escape(table_note), "NSC": str(nsc),
           "CONF": f"{guardrail.CONF_MIN:g}", "STRESS": stress, "STRESS_NOTE": html.escape(stress_note), "BETTER": li(better), "WORSE": li(worse), "DOCS": docs,
           "BUILT": datetime.date.today().isoformat(), "REPO": sitenav.REPO_URL,
           "REPO_SHORT": sitenav.REPO_URL.replace("https://", "")}
    page = (ROOT / "web" / "start.src.html").read_text(encoding="utf-8")
    for k, v in rep.items():
        page = page.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_]+\}\}", page)
    if left:
        raise SystemExit(f"unfilled placeholders: {left}")
    page = sitenav.insert(page, "start", "prod")
    OUT.write_bytes(page.encode("utf-8"))
    print(f"wrote {OUT.relative_to(ROOT)} ({len(page) // 1024} kB)")


if __name__ == "__main__":
    main()
