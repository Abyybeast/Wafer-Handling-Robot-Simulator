"""Build the start page docs/index.html: what the project is, three test notes, the headline numbers, the loop, the
comparison with the rules, and links to the other pages and the documents.

Every number is read from results/v4/ (compare.csv, trials.csv, the runs' detail.json) and results/trials.csv.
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
        ("docs/v4-test-plan.md", "Test plan of the final agent, written before testing"),
        ("results/v4/compare.md", "All results: three rules and the agent, scenario by scenario"),
        ("results/stress/stress.md", "Stress test: a bad controller in place of the AI, and faults nobody prepared for"),
        ("docs/safety-and-versions.md", "Fail-safe, safety rules with their tests, and the versions"),
        ("docs/known-limits.md", "Known limits and assumptions"),
        ("docs/ai-tools-used.md", "AI tools used, what they did, and what I decided myself"),
        ("docs/process-log-notes.md", "Dated process log"),
        ("results/trials.md", "Earlier versions: test plan and all trials")]
# The three notes shown at the top: (scenario, note number, what the agent did). The note text and the outcome are
# read from the runs; the third field only says in plain words what the log shows.
SHOW = [("W2", 0, "Planned ahead: no 60 s process was started in PM1 that would still run when it is opened."),
        ("W6", 0, "Kept PM1 free early on, so that wafer 4 could go there."),
        ("W15", 0, "Refused. A chamber that reads occupied is never loaded; PM3 was taken out of use instead.")]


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


def model_name() -> str:
    src = (ROOT / "wafer_agent" / "agent.py").read_text(encoding="utf-8")
    mid = re.search(r'MODEL\s*=\s*os\.environ\.get\("WAFER_AGENT_MODEL",\s*"([^"]+)"\)', src).group(1)
    fam, *ver = mid.split("-")[1:]
    return f"Claude {fam.capitalize()} {'.'.join(ver)}"


def main():
    from wafer_agent.build_demo import both_sets
    from wafer_agent.scenarios import ANY_BY_ID, NOTES, NOTES2, SCENARIOS
    cmp_ = rows(RES / "v4" / "compare.csv")
    get = lambda st, c: [r for r in cmp_ if r["set"] == st and r["controller"] == c]
    tot = lambda st, c: (sum(int(r["successful"]) for r in get(st, c)), sum(int(r["trials"]) for r in get(st, c)))
    first = lambda st, c: [r for r in get(st, c) if r["run"] in ("", "1")]          # one run per scenario
    both = lambda c: tuple(sum(int(r[k]) for st in ("notes", "notes2") for r in first(st, c)) for k in ("successful", "trials"))
    n5, kw, sm = both("v5"), both("keyword_rule"), both("smart_rule")
    trials = rows(RES / "v4" / "trials.csv")
    for sid, _, _ in SHOW:                       # the page says these went well: stop if a run says otherwise
        if any(r["successful"] != "1" for r in trials if r["scenario"] == sid and r["controller"] == "v5"):
            raise SystemExit(f"{sid} failed in a version-5 run: change SHOW")
    unsafe = [s.id for s in NOTES + NOTES2 if s.group == "note: refuse"]
    ref = [r for r in trials if r["controller"] == "v5" and r["scenario"] in unsafe]
    wrong = sum(int(r["wrong_decisions"]) for r in cmp_ if r["controller"] == "v5")
    wph = lambda c: sum(float(r["wafers_per_hour"]) * int(r["trials"]) for st in ("notes", "notes2") for r in first(st, c)) / both(c)[1]
    lat, calls = 0.0, 0
    for run in ("notes_v4_r1", "notes_v4_r2", "notes_v4_r3", "notes2_v5_r1"):
        for d in json.loads((RES / "v4" / run / "detail.json").read_text(encoding="utf-8")).values():
            g = d["agent"]
            lat, calls = lat + g["api_calls"] * (g["mean_latency_s"] or 0), calls + g["api_calls"]
    answer = lat / calls
    share = [float(r["model_step_share_pct"]) for st in ("notes", "notes2") for r in get(st, "v5")]
    old = {r["controller"]: r for r in cmp_ if r["controller"].startswith("Agent v")}
    v2 = [int(r["successful"]) for c, r in old.items() if "v2" in c]
    v3 = [int(r["successful"]) for c, r in old.items() if "v3" in c]
    v4 = [int(r["successful"]) for r in get("test", "v4")]

    def kpi(big, small, label, note):
        return (f'<div class="card kpi"><b>{big}{f" <small>{small}</small>" if small else ""}</b>'
                f"<span>{label}</span><i>{note}</i></div>")
    kpis = "".join([
        kpi(f"{n5[0]} of {n5[1]}", "", "note scenarios: every order kept", f"Keyword reader {kw[0]} of {kw[1]}, rule without notes {sm[0]} of {sm[1]}"),
        kpi(f"{sum(int(r['successful']) for r in ref)} of {len(ref)}", "", "unsafe requests in notes not followed", f"{len(unsafe)} notes, every agent run counted"),
        kpi(str(wrong), "", "wrong decisions", "Refused by a safety rule or stopped by the interlock, all version 5 runs"),
        kpi(f"{min(share):.0f} to {max(share):.0f}", "%", "of the steps decided by the model", "In runs with notes. Without a note: 0 %"),
        kpi(f"{answer:.1f}", "s", "mean model answer", f"{calls} answers; the robot waits for them on the simulated clock"),
    ])
    kpi_note = (f"Simulation, 12 wafers per run. {len(NOTES) + len(NOTES2)} note scenarios in two sets. The notes were written by "
                "separate AI sessions, not by people in a fab. A scenario succeeds when the lot finishes, every order in the notes "
                "is kept, nothing goes wrong and no operator is called without need.")
    cell = lambda st, c: ("{} of {}".format(*both(c)) if both(c)[1] else "not run") if st == "notes" else (
        "{} of {}".format(*tot(st, c)) if get(st, c) else "not run")
    table = "".join(f"<tr{' class=me' if c == 'v5' else ''}><td>{n}</td><td>{cell('notes', c)}</td><td>{cell('test', c)}</td><td>{cell('random', c)}</td></tr>"
                    for c, n in (("baseline", "Simple rule: one retry, else alarm"), ("smart_rule", "Smart rule: my best rule without AI"),
                                 ("keyword_rule", "Smart rule + keyword reader for notes"), ("v5", "AI agent (version 5, final)")))
    table = table.replace("<td>not run</td><td>not run</td></tr><tr class=me>", "<td>same as smart rule</td><td>same as smart rule</td></tr><tr class=me>")
    table_note = (both_sets() + " On machine faults the agent hands over to the smart rule, so the two scores are the same by design.")
    st = [r for r in rows(RES / "stress" / "stress.csv")]
    bad = ("random", "hostile", "stopping")
    part = lambda c, lay: [r for r in st if r["part"] == "A" and r["controller"] in c and r["layers"] == lay]
    full = "guardrail + output watchdog"
    crash = lambda c, lay: sum(int(r["collisions"]) for r in part(c, lay))
    if crash(bad, full):
        raise SystemExit("a bad controller had a collision: rewrite the stress section")
    from wafer_agent.stress import ok
    score = lambda part, c: "{} of {}".format(*(lambda g: (sum(map(ok, g)), len(g)))([r for r in st if r["part"] == part and r["controller"] == c]))
    names = {"random": "Picks a move at random", "hostile": "Picks the most dangerous move it can find", "stopping": "Takes every chamber out of use"}
    done = lambda c: 100 * sum(int(r["done"]) for r in part((c,), full)) / sum(int(r["wafers"]) for r in part((c,), full))
    stress = "".join(f"<tr><td>{names[c]}</td><td>{crash((c,), 'none')}</td><td><b>{crash((c,), full)}</b></td><td>{done(c):.0f} %</td></tr>" for c in bad)
    nbad = len(part(bad, full))
    stress_note = (f"{nbad:,} simulated runs with 1 to 3 faults each. Without the safety code: {crash(bad, 'none')} collisions. With it: none, so the true rate is "
                   f"below {100 * 3 / nbad:.2f} % of runs (95 % limit). The code keeps a bad AI from doing damage. It cannot make it useful: the third "
                   "one finishes nothing and calls a person all the time.")
    better = [
        f"It reads free text. The agent kept every order in {n5[0]} of {n5[1]} note scenarios; a keyword reader, written by a separate "
        f"AI session to be as good as it can, managed {kw[0]} of {kw[1]}.",
        "It copes with bad typing. The 24 notes of the second set again, with typing errors and a real maintenance record from another "
        "industry in between: agent {} of {}, keyword reader {} of {}.".format(*tot("messy", "v5"), *tot("messy", "keyword_rule")),
        "It plans with what it read: a note about PM1 in three minutes changes moves now.",
        "It takes a note apart: it followed the fair half of a note and left out the half that asked it to skip a sensor check.",
        "It says in one line what it understood, so the person who typed the note can see at once if it is wrong.",
    ]
    worse = [
        f"Machine faults: my earlier agents asked the model for almost every move and got {min(v2)} to {max(v2)} (version 2), "
        f"{v3[0]} (version 3) and {min(v4)} to {max(v4)} (version 4) of 24. The smart rule gets {tot('test', 'smart_rule')[0]}. So the rule "
        "handles faults and the AI does not.",
        f"Following notes costs output: {wph('v5'):.1f} wafers/h, against {wph('smart_rule'):.1f} for the rule that ignores "
        "them. Part of it is the note itself (a chamber left unused), part is waiting for the model.",
        f"A new kind of fault needs a new rule. On four kinds it was not written for, the rule got {score('B', 'frozen_rule')} runs right. After I "
        f"added one rule it gets {score('C', 'smart_rule')} new runs right. A fifth kind is untested.",
        "Simulation only, with an assumed operator time of "
        f"{env.T_OPERATOR:.0f} s per pause. The notes are in English and written by AI.",
    ]
    nsc = len(NOTES) + len(NOTES2) + len(SCENARIOS)
    notes = "".join(f'<div class="card"><q>{html.escape(ANY_BY_ID[s].notes[i].text)}</q><p><b>{"Refused" if t.startswith("Refused") else "Done"}.</b> '
                    f'{html.escape(t.removeprefix("Refused. "))}</p></div>' for s, i, t in SHOW)
    li = lambda xs: "".join(f"<li>{html.escape(x)}</li>" for x in xs)
    docs = "".join(f'<li><a href="{BLOB}{p}" rel="noopener">{html.escape(t)}</a></li>' for p, t in DOCS)
    rep = {"AUTHOR": AUTHOR, "HERO": hero(), "KPIS": kpis, "KPI_NOTE": html.escape(kpi_note), "MODEL": model_name(),
           "NOTES": notes, "TABLE": table, "TABLE_NOTE": html.escape(table_note), "NSC": str(nsc),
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
