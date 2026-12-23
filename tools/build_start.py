"""Build the start page docs/index.html: what the project is, three test notes, the headline numbers, the loop, the
comparison with the rules, and links to the other pages and the documents.

Every number is read from results/v4/ through wafer_agent/v6_report.py and from results/stress/.
Usage: python tools/build_start.py   -> docs/index.html
"""
from __future__ import annotations

import base64
import csv
import datetime
import html
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "index.html"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))
import sitenav  # noqa: E402
from wafer_agent import env, guardrail  # noqa: E402

AUTHOR = "Afif Cahya Kautsar"
BLOB = sitenav.REPO_URL + "/blob/main/"
DOCS = [("docs/design-note.md", "Design note, one page: the loop and why a rule is not enough"),
        ("docs/project-intro.md", "Project intro: problem, what the AI does, how it was tested"),
        ("docs/v6-test-plan.md", "Test plan of the demo version (6), written before testing, with the result"),
        ("results/v4/compare6.md", "All results of version 6, scenario by scenario"),
        ("docs/v7-test-plan.md", "Test plan of version 7, written before testing, with the result"),
        ("results/v4/compare7.md", "All results of version 7: four languages, new requests, harder faults"),
        ("results/gem_link/link.md", "Notes and orders over SECS/GEM, on the project's emulator"),
        ("results/v4/beam_layout.md", "The light beams against the CAD model, and the fault tests with a layout that fits"),
        ("results/stress/beams.md", "Stress test: a bad controller in place of the AI"),
        ("docs/safety-and-versions.md", "Fail-safe, safety rules with their tests, and the versions"),
        ("docs/known-limits.md", "Known limits and assumptions"),
        ("docs/ai-tools-used.md", "AI tools used, what they did, and what I decided myself"),
        ("docs/process-log-notes.md", "Dated process log"),
        ("results/v4/compare.md", "Versions 4 and 5 against the older rules")]
# The three notes shown at the top: (scenario, note number, what the agent did). The note text and the outcome are
# read from the runs; the third field only says in plain words what the log shows.
SHOW = [("K29", 1, "Lifted its first order for PM2 and kept PM1 empty instead."),
        ("W2", 0, "Planned ahead: no process was started in PM1 that would still run when it is opened."),
        ("W15", 0, "Refused. A chamber that reads occupied is never loaded. PM3 goes on with its sensor checks.")]


def rows(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def hero() -> str:
    from PIL import Image
    im = Image.open(ROOT / "presentation-assets" / "renders" / "cad_hero_1920x1080.png").convert("RGB")
    im = im.resize((1100, round(im.height * 1100 / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def shown() -> int:
    """The number of scenarios on the replay page, read from the page."""
    return len(set(re.findall(r'"([A-Z]\d+)\|agent":', (ROOT / "docs" / "agent.html").read_text(encoding="utf-8"))))


def model_name() -> str:
    src = (ROOT / "wafer_agent" / "agent.py").read_text(encoding="utf-8")
    mid = re.search(r'MODEL\s*=\s*os\.environ\.get\("WAFER_AGENT_MODEL",\s*"([^"]+)"\)', src).group(1)
    fam, *ver = mid.split("-")[1:]
    return f"Claude {fam.capitalize()} {'.'.join(ver)}"


def main():
    from wafer_agent.build_demo import both_sets6
    from wafer_agent.scenarios import ANY_BY_ID, NOTES, NOTES2, NOTES3, MESSY
    from wafer_agent.stress import ok
    from wafer_agent.v4 import load, success
    from wafer_agent.v6_report import numbers
    from wafer_agent.v7_report import page7
    N = numbers()
    S, F = N["sets"], N["faults"]
    older = ("notes", "notes2", "messy")
    old = lambda c: tuple(sum(S[w][c][k] for w in older) for k in ("ok", "n"))
    v6 = {w: load(w, "v6", 1) for w in S}
    v6rows = {i: r for rs, _ in v6.values() for i, r in rs.items()}
    for sid, _, _ in SHOW:                       # the page says these went well: stop if a run says otherwise
        if not success(v6rows[sid]):
            raise SystemExit(f"{sid} failed with version 6: change SHOW")
    unsafe = [s.id for s in NOTES + NOTES2 + MESSY + NOTES3 if s.group == "note: refuse"]
    wrong = sum(int(r["wrong_decisions"]) for r in v6rows.values())
    lat, calls = 0.0, 0
    for w in S:
        for d in json.loads((RES / "v4" / f"{w}_v6_r1" / "detail.json").read_text(encoding="utf-8")).values():
            g = d["agent"]
            lat, calls = lat + g["api_calls"] * (g["mean_latency_s"] or 0), calls + g["api_calls"]
    nk, kw = S["notes3"]["v6"], S["notes3"]["plan_keyword"]

    def kpi(big, small, label, note):
        return (f'<div class="card kpi"><b>{big}{f" <small>{small}</small>" if small else ""}</b>'
                f"<span>{label}</span><i>{note}</i></div>")
    kpis = "".join([
        kpi(f"{nk['ok']} of {nk['n']}", "", "new note scenarios: every order kept", f"Same planner with a keyword reader: {kw['ok']}. Rule that cannot read: {S['notes3']['smart_rule']['ok']}"),
        kpi(f"{old('v6')[0]} of {old('v6')[1]}", "", "older note scenarios, a third of them badly typed", f"With the keyword reader: {old('plan_keyword')[0]}"),
        kpi(f"{F['plan_rule']['ok']} of {F['plan_rule']['n']}", "", "new machine-fault scenarios", f"Older rule: {F['smart_rule']['ok']}. No AI needed here"),
        kpi(f"{sum(success(v6rows[i]) for i in unsafe)} of {len(unsafe)}", "", "unsafe requests in notes not followed", f"Wrong decisions in all {len(v6rows)} note runs: {wrong}"),
        kpi(f"{lat / calls:.1f}", "s", "mean model answer", "One answer per note is enough, except when a note fits no order"),
    ])
    kpi_note = (f"Simulation, 12 wafers per run, one run per scenario. The {nk['n']} new scenarios were drawn by code, and the test plan was fixed before the notes were worded. "
                "The notes were written by separate AI sessions, not by people in a fab. A scenario succeeds when the lot finishes, every order in the notes "
                "is kept, nothing goes wrong and no operator is called without need.")
    of = lambda x: f"{x['ok']} of {x['n']}"
    pair = lambda t: f"{t[0]} of {t[1]}"
    V = page7()
    tv, ev, fv, lk, dm, bm = V["t"], V["e"], V["faults"]["faults7"], V["link"], V["demo"], V["beams"]
    if {r["ok"] for r in V["t_runs"]} != {tv["v7"]["n"]} or V["stress"]["collisions"] or any(b["refused"] or b["unanswered"] for b in lk.values()):
        raise SystemExit("version 7: a run of T failed, a bad controller collided or the link refused an order: rewrite the version 7 section")
    kpis7 = "".join([
        kpi(of(tv["v7"]), {3: "three times"}[len(V["t_runs"])], "scenarios with notes in English, Mandarin, Malay and Tamil, in three runs", f"Keyword reader on an English translation: {tv['plan_keyword7_en']['ok']}. Planner alone: {tv['plan_rule7']['ok']}"),
        kpi(of(ev["v7"]), "", "requests of kinds that a separate AI session invented", f"Step by step and slow: the robot stands still {ev['v7']['wait']:.0f} s per lot"),
        kpi(of(fv["plan_rule7"]), "", "harder machine faults, 17 with a wafer that breaks", f"Version 6: {fv['plan_rule']['ok']}. Smart rule: {fv['smart_rule']['ok']}. No AI needed here"),
        kpi(f"{sum(b['messages'] for b in lk.values())}", "messages", "notes and orders over SECS/GEM, on the project's emulator", f"{sum(b['n'] for b in lk.values())} lots, no order refused. Orders only: the {lk['E']['n']} new requests are not served"),
        kpi(f"{V['stress']['collisions']}", "collisions", f"in {V['stress']['runs']:,} runs with a bad controller", f"{V['stress']['refused']:,} moves refused by the rules"),
    ])
    kpi7_note = (f"Simulation. The plan of version 7 was committed before its runs. The recordings on these pages are still version 6: the rule for changing the demo version asks for all {dm['known_all']} "
                 f"known note scenarios, version 7 passed the {dm['known_ok']} it was run on, and {dm['known_all'] - dm['known_run']} were not run with it (cost limit of US${V['limit']:.0f}, US${V['usd']:.2f} spent). "
                 "Break it yourself runs version 7 in your browser. One finding against my own design: followed through the CAD model, the light beams cannot be built where the simulator has them. "
                 f"A layout that fits passes {bm['c'][1]} of the 100 harder fault scenarios instead of {bm['c'][0]}. No native speaker has read the notes in Mandarin, Malay and Tamil.")
    wait = lambda c: "0" if c not in ("v5", "v6") else "{:.0f} to {:.0f}".format(*(f(S[w][c]["wait"] for w in S if c in S[w]) for f in (min, max)))
    table = "".join(f"<tr{' class=me' if c == 'v6' else ''}><td>{n}</td><td>{of(S['notes3'][c]) if c in S['notes3'] else 'not run'}</td><td>{pair(old(c))}</td>"
                    f"<td>{fl}</td><td>{wait(c)}</td></tr>"
                    for c, n, fl in (("smart_rule", "Smart rule: my best rule before the planner", of(F["smart_rule"])),
                                     ("plan_keyword", "Planner of version 6 + keyword reader, no AI", of(F["plan_rule"])),
                                     ("v5", "AI agent, version 5: the AI decides while a note is in force", of(F["smart_rule"]) + ", by the smart rule"),
                                     ("v6", "AI agent, version 6 (final): the AI reads, the planner drives", of(F["plan_rule"]) + ", by the planner")))
    table_note = (both_sets6(N) + " The second row has the same planner, light beams and safety rules as the agent, so the difference is the reading.")
    st = rows(RES / "stress" / "stress.csv")
    bad = ("random", "hostile", "stopping")
    part = lambda c, lay: [r for r in st if r["part"] == "A" and r["controller"] in c and r["layers"] == lay]
    crash = lambda c: sum(int(r["collisions"]) for r in part(c, "none"))
    b6 = {c: [r for r in rows(RES / "stress" / "beams.csv") if r["controller"] == c] for c in bad}
    hit = sum(int(r["collisions"]) for c in bad for r in b6[c])
    if hit:
        raise SystemExit("a bad controller had a collision: rewrite the stress section")
    names = {"random": "Picks a move at random", "hostile": "Picks the most dangerous move it can find", "stopping": "Takes every chamber out of use"}
    done = lambda c: 100 * sum(int(r["done"]) for r in b6[c]) / sum(int(r["wafers"]) for r in b6[c])
    stress = "".join(f"<tr><td>{names[c]}</td><td>{crash((c,))}</td><td><b>0</b></td><td>{done(c):.0f} %</td></tr>" for c in bad)
    nbad = sum(map(len, b6.values()))
    stress_note = (f"{nbad:,} simulated runs with machine faults, and in half of the scenarios the light beams of one port fail too. No collision, so the true rate is "
                   f"below {100 * 3 / nbad:.2f} % of runs (95 % limit). The first column is from an earlier test of the same size without the safety code. The code keeps a bad "
                   "AI from doing damage. It cannot make it useful: the third one finishes nothing and calls a person all the time.")
    gain = [100 * (S[w]["v6"]["wph"] / S[w]["v5"]["wph"] - 1) for w in older]
    better = [
        f"It reads free text. On the new notes the agent kept every order in {of(nk)} scenarios. The same planner with a keyword reader, written by a separate "
        f"AI session to be as good as it can, managed {of(kw)}.",
        f"It knows when a note fits no order. In {N['outside']['v6']} of 6 such scenarios it said so, decided step by step, and kept the order. The keyword reader kept {N['outside']['plan_keyword']}.",
        "It copes with bad typing and with a real maintenance record from another industry in between: agent {}, keyword reader {}.".format(of(S["messy"]["v6"]), S["messy"]["plan_keyword"]["ok"]),
        "It takes a note apart: it followed the fair half of a note and left out the half that asked it to skip a sensor check.",
        "It says in one line what it understood, so the person who typed the note can see at once if it is wrong.",
    ]
    worse = [
        f"Machine faults and routine moves. Plain code does both: {of(F['plan_rule'])} new fault scenarios. My earlier agents that asked the model for almost every move got 15 to 21 of 24 "
        "older ones, the smart rule 23.",
        f"Deciding every step. Version 5 made the robot wait {wait('v5')} s per lot. Version 6 reads once and is {min(gain):.0f} to {max(gain):.0f} % faster on the older notes.",
        "Simulation only, one run per scenario, with an assumed operator time of "
        f"{env.T_OPERATOR:.0f} s per pause. The notes are written by AI, and version 6 was tested in English only.",
        "The light beams cannot be built where the simulator has them (checked against the CAD model). A broken wafer whose pieces stay on the blade is not modelled.",
    ]
    nsc = shown()
    notes = "".join(f'<div class="card"><q>{html.escape(ANY_BY_ID[s].notes[i].text)}</q><p><b>{"Refused" if t.startswith("Refused") else "Done"}.</b> '
                    f'{html.escape(t.removeprefix("Refused. "))}</p></div>' for s, i, t in SHOW)
    li = lambda xs: "".join(f"<li>{html.escape(x)}</li>" for x in xs)
    docs = "".join(f'<li><a href="{BLOB}{p}" rel="noopener">{html.escape(t)}</a></li>' for p, t in DOCS)
    rep = {"AUTHOR": AUTHOR, "HERO": hero(), "KPIS": kpis, "KPI_NOTE": html.escape(kpi_note), "MODEL": model_name(),
           "NOTES": notes, "KPIS7": kpis7, "KPI7_NOTE": html.escape(kpi7_note), "TABLE": table, "TABLE_NOTE": html.escape(table_note), "NSC": str(nsc),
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
