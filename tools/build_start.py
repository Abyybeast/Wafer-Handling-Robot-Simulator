"""Build the start page docs/index.html: what the project is, three test notes, the headline numbers, the loop, the
comparison with the rules, and links to the other pages and the documents.

Every number is read from results/v4/ through wafer_agent/v7_report.py and v6_report.py, and from results/stress/.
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
        ("docs/process-log-notes.md", "Dated process log"),
        ("results/v4/compare.md", "Versions 4 and 5 against the older rules")]
# The three notes shown at the top: (scenario, note number, what the agent did). The note text and the outcome are
# read from the runs; the third field only says in plain words what the log shows.
SHOW = [("K29", 1, "Lifted its first order for PM2 and kept PM1 empty instead."),
        ("T14", 0, "The note is in Mandarin and asks to take the new wafers of LL-B first. The agent did so and answered in Mandarin."),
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
    for sid, _, _ in SHOW:                       # the page says these went well: stop if a run says otherwise
        if not success(v7rows[sid]):
            raise SystemExit(f"{sid} failed with version 7: change SHOW")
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
    kpi7_note = ("One finding against my own design. The harder machine faults were counted with the light beams at a place where, followed through the CAD model, they cannot be "
                 f"built. I moved them outside the blade, where the same scenarios pass {V['sensors']['steps']['beams']['c']} of 100, and added a height sensor in the lid of each port. "
                 f"With six rim points the scenarios pass {now['ok']} of {now['n']}. I knew the scenarios by then, so that is a check and not a blind result; the counted number stays {first['c']}. "
                 "No sensor head is chosen or drawn.")
    wait = dict(v5=span(wait5), v6=span(wait6), v7=f"{span(wait7)}; {ev['v7']['wait']:.0f} for the invented requests")
    c7 = f"{first['c']} of {now['n']}"
    rowsT = (("smart_rule", "Smart rule: my best rule before the planner", "not run", "not run", pair(smart), of(fv["smart_rule"])),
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
        f"Machine faults and routine moves. Plain code does both: {c7} harder fault scenarios without a model call. My earlier agents that asked the model for almost every move got "
        "15 to 21 of 24 older ones, the smart rule 23.",
        f"Deciding every step. For a request outside the order list the robot waits {ev['v7']['wait']:.0f} s per lot for the model. When a note fits an order it waits {span(wait7)} s.",
        f"Simulation only, one run per known scenario, with an assumed operator time of {env.T_OPERATOR:.0f} s per pause. The notes are written by AI.",
        f"The port sensors are lines in the simulator and in the CAD model. A chip below {limit:g} % of the wafer can pass them, and a broken wafer whose pieces stay on the blade is not modelled.",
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
