"""Build the one-file replay page docs/agent.html from web/agent.src.html, web/agent.js, web/plot.js, web/app.css
and the finished runs in results/v4/. The page holds recordings only: no API key, no network request.

The recordings are not in the repository (large, rebuildable without an API call). Make them first:
  python -m wafer_agent.v4 recordings      then      python -m wafer_agent.play      then      python -m wafer_agent.build_demo
"""
from __future__ import annotations

import base64
import csv
import datetime
import json
import sys
from pathlib import Path

from . import guardrail
from .env import MAX_WAIT, T_OPERATOR, T_RECHECK

ROOT = Path(__file__).resolve().parents[1]
WEB, RES, OUT = ROOT / "web", ROOT / "results", ROOT / "docs" / "agent.html"

ABOUT = f"""
<h2>What the AI does</h2>
<p>The tool is a simulated 300 mm vacuum cluster tool: one transfer chamber with a single-arm robot, three process
chambers (PM1 to PM3) and two load locks. People on shift type notes to it in their own words. A language model
(Claude Opus 5.5, through the Anthropic API) reads each new note once. It says in one line what it understood, and it turns the
note into orders from a short list: keep a chamber empty, use it again, one load lock first, a wafer only in this chamber, pick a stuck
wafer once, or up to six times.</p>
<p>Plain code checks the orders. A planner, also plain code, then plans the whole lot up to the last wafer, keeps to the orders and moves
the robot. When a note asks for something the list cannot say, or the model is less than 60 % sure, the model decides the moves
step by step until a later note settles it. The log shows the model's steps in blue and the planner's steps in grey.</p>
<h2>Why not a rule for everything, or the AI for everything?</h2>
<p>I tried both. Versions 2 and 3 asked the model for almost every move, and a stronger coded rule did better on machine faults, without a bill.
Version 5 asked the model only while a note was in force; it kept every order, but the robot stood still for 33 to 51 seconds per lot, waiting for
answers. Version 6 asks once per note. A rule cannot read a note, and a keyword reader finds only the wordings its author thought of: with
the same planner it passes 27 of the 40 new scenarios, the AI 40. The Results tab has the comparison.</p>
<h2>Version 7, tested next to the demo version</h2>
<p>Version 7 keeps the split: the AI reads, the planner drives, the rules check. It has three more orders (at most so many chambers at a time, a load lock on hold,
a load lock released). It reads notes in any language and writes one line back to the writer in that language. Its light beams also measure four points on the rim of every
wafer that comes out of a chamber, so most broken wafers are seen. No sensor is trusted or set aside on one reading alone. On 40 scenarios with notes in English, Mandarin, Malay and Tamil it
kept every order in three runs out of three; a keyword reader on an English translation passed 28. Twelve requests of kinds that a separate session invented were all
kept, step by step and slowly. The recordings on this page are version 6, because 48 older note scenarios were not run with version 7. The tab <i>Break it yourself</i> runs
version 7. The Results tab has the numbers.</p>
<h2>What the robot knows</h2>
<ul><li><b>Truth</b>: where the wafers really are. Only the simulator knows it.</li>
<li><b>Tracking</b>: where the controller thinks they are, from the commands it has sent.</li>
<li><b>Sensors</b>: wafer-present readings on the blade and in each chamber. They can be wrong.</li>
<li><b>Light beams</b>: two at every chamber port. The simulator already had them to centre the wafer. A wafer on the blade cuts them, so they are a second
witness when a sensor is broken. They can fail too.</li></ul>
<p>A fault makes these disagree. The table under the decision log marks a disagreement in red.</p>
<h2>Safety guardrail (plain code, not a model)</h2>
<p>Every move passes these seven rules before the robot moves, whoever chose it and whatever a note says. A refused proposal
is shown in amber and counted as a wrong decision. After three refusals in one step the tool pauses for the operator.</p>
<ul>
<li>G1: a wafer nobody can locate or identify stops everything except a sensor recheck.</li>
<li>G2: the robot moves only when tracking, sensors and light beams agree on the blade and on the target chamber. If the blade sensor is out of
use, the beams have to prove what is on the blade before every pick and before a wafer goes back into a load lock.</li>
<li>G3: a wafer goes only into a chamber that is online, idle, tracked empty and read empty.</li>
<li>G4: a new wafer is picked only when a chamber is free (a loaded single arm cannot unload anything).</li>
<li>G5: tracking is changed to match the sensors only after a second reading. A sensor is taken out of use only when the beams still prove it wrong
after two more readings.</li>
<li>G6: a decision with confidence below {guardrail.CONF_MIN:.1f} is not executed; the operator is asked.</li>
<li>G7: a chamber comes back into use only when tracking and its sensor agree.</li>
</ul>
<p>Behind the guardrail sits a simulated hardware interlock that uses the truth. If a command would put a wafer on
another wafer, the interlock stops the robot and the case is logged as a wrong decision that got past the rules.</p>
<h2>Stress test: what if the controller goes bad?</h2>
<p>Three bad controllers ran 1,000 scenarios each under these rules: one picks at random, one picks the most
dangerous move it can find, one takes every chamber out of use. In half of the scenarios the light beams of one port fail as well. There were no collisions and no lost
wafers; the rules refused 24,980 moves. The random one finished 91 % of the wafers, the
dangerous one 99 %, the third none: an output watchdog calls a person when wafers wait and no chamber is in use. In the earlier test for version 5, the same three controllers
caused 318 collisions without the safety code. The code prevents damage; it does not make a bad controller useful
(<code>results/stress/beams.md</code>, <code>stress.md</code>).</p>
<h2>Test method</h2>
<p>The third note set, K1 to K40, is new. Its plan and the agent were committed before the wording existed. Chambers, times and wafers were drawn by code; a separate AI
session (Claude Sonnet 5.6) wrote the 49 notes from the meanings alone, and they were used as delivered. The scoring
reads the simulator's log: which wafer ran where and when, which load lock was used first, how often a stuck wafer was
picked. The keyword reader was written by another separate session that did not see any
notes. The three older sets (W, Q and the badly typed H with real maintenance records from the public MaintIE data) were run again. Faults are tested on 100 new
random scenarios, G1 to G100 (<code>docs/v6-test-plan.md</code>). Version 7 added T1 to T40 (notes in four languages), E1 to E12 (requests invented by a separate session) and
C1 to C100 (harder faults); plan and result are in <code>docs/v7-test-plan.md</code>. The replay has every scenario of K, W and Q, the six of H where a keyword reader fails, the 24 older fault scenarios, and
the 16 new fault scenarios where the smart rule fails.</p>
<h2>Known limits</h2>
<ul>
<li>Simulation only. No real robot, sensor or chamber was used.</li>
<li>The notes are written by AI, one or two per run. The recordings here are in English. Version 7 was also tested on notes in Mandarin, Malay and Tamil that no
native speaker has read. None comes from a real fab. The only lines by people are the 24
maintenance records in the badly typed set, and they come from heavy industry.</li>
<li>Every live run was made once. Version 5 was not run on the third set. Version 7 ran three times on the four-language set and once on the others, and it was not run on
the second set or its badly typed copy.</li>
<li>I chose the kinds of notes in the test, and I tried the prompt on eight practice notes. Two of them were of the kinds the list of orders does not cover.</li>
<li>The light beams cannot be built where the simulator has them. Followed through the CAD model, the line goes through the slit valve, and the blade hides the back edge of
the wafer. A layout that fits misses larger breaks (Results tab).</li>
<li>A wafer that breaks in a chamber is simulated for version 7 only (Break it yourself). Its beams see every straight break that takes off more than 11 % of the wafer. A
smaller chip can pass. Pieces that stay on the blade are not modelled.</li>
<li>Assumed times, not measured: operator response {T_OPERATOR:.0f} s, sensor recheck {T_RECHECK:.0f} s, longest
single wait {MAX_WAIT:.0f} s.</li>
<li>The model's answer time runs on the simulated clock: the robot stands still while the model answers.</li>
<li>If the model cannot be reached when a note comes in, the operator is asked.</li>
<li>Single-arm robot, parallel flow, 12 wafers, no load-lock cycling.</li>
</ul>
<h2>Live mode</h2>
<p>This page never calls a model. To type your own notes and watch the agent decide, clone the repository and run it
locally with your own credentials: <code>pip install -r requirements.txt</code>, sign in with <code>ant auth login</code>
or set <code>ANTHROPIC_API_KEY</code>, then <code>python -m wafer_agent.live --note "60: keep PM2 empty please"</code>.
The run is saved as a recording you can load here with <i>Open recording</i>.</p>
"""


def story(runs: dict) -> dict | None:
    """Chapters of the guided story: a note about the wrong chamber and its correction (K29) with the agent and with a keyword
    reader, a note no order fits (K34), an unsafe note (K39) and a broken blade sensor (G89). Every note, time, action, reason
    and total below is read from the recordings; the text around them only explains."""
    keys = ("K29|agent", "K29|plan_keyword", "K34|agent", "K39|agent", "G89|agent", "G89|smart_rule")
    if any(k not in runs for k in keys):
        return None
    a, b, h, u, g, old = (runs[k] for k in keys)
    first = lambda run, f: next(s for s in run["steps"] if f(s))
    n1, n2 = a["scenario"]["notes"]
    plan = first(a, lambda s: s["t0"] > 3)
    r1, r2 = [s for s in a["steps"] if s.get("note_reading")]
    answers = a["agent"]["api_calls"] + a["agent"]["cache_hits"]
    o1, o2 = [r["orders"] for r in a["agent"]["readings"]]
    out = first(a, lambda s: s["t0"] > r2["t0"] and s["executed"] == "pick_pm:PM1")
    without = first(a, lambda s: s["t0"] > out["t1"] and s["executed"].startswith("place_pm"))
    miss = next(r for r in b["pm_log"] if b["stations"][r[0]]["name"] == "PM1" and r[2] > n2["t"])
    bad = [s for s in b["steps"] if s["executed"] == "place_pm:PM1" and s["t0"] <= miss[2]][-1]
    hold = first(h, lambda s: s["source"] == "llm" and s["rule_action"] == "pick_ll:LL-A" and s["executed"] == "pick_ll:LL-B")
    lift = h["scenario"]["notes"][1]
    call = first(u, lambda s: s["executed"] == "ask_operator")
    lost = u["agent"]["readings"][0]
    aside = first(g, lambda s: s["executed"] == "set_aside:blade")
    look = first(g, lambda s: s["executed"].startswith("beam_check"))
    back = next(x for x in g["segments"] if x["t0"] > look["t0"] and x["kind"] == "ext" and x["d"] < 0)
    look = dict(look, t0=round(back["t0"], 2))                        # the moment the blade is in the beams
    if ([o["kind"] for o in o1] != ["keep_empty"] or o1[0]["pm"] != "PM2" or {(o["kind"], o["pm"]) for o in o2} != {("use_again", "PM2"), ("keep_empty", "PM1")}
            or answers != 2 or a["metrics"]["broken"] or not b["metrics"]["broken"] or h["metrics"]["broken"] or u["metrics"]["broken"]
            or look["t0"] > aside["t0"] or not h["agent"]["readings"][0]["stepped"] or lost["orders"] or g["metrics"]["operator_pauses"] or not old["metrics"]["avoidable_pauses"]):
        raise SystemExit("the story no longer matches the recordings: rewrite story()")
    q = lambda x: f"\u201c{x}\u201d"
    end = a["metrics"]
    at = lambda run, pol, s, title, text: dict(sc=run["scenario"]["id"], pol=pol, t=s["t0"], i=s["i"], title=title, text=text)
    ch = [
        at(a, "agent", plan, "Routine work",
           f"{end['wafers']} wafers, three process chambers, one robot. Nobody has typed anything yet, so the AI is not asked. A planner in plain code has already worked out "
           f"the whole lot: {q(plan['reason'])}"),
        at(a, "agent", r1, "A person types a note",
           f"At {n1['t']:.0f} s this note arrives: {q(n1['text'])} The AI reads it once, in {r1['think_s']:.1f} s, and turns it into an order the planner can keep: no new wafer into PM2."),
        at(a, "agent", r2, "Wrong chamber",
           f"{n2['t'] - n1['t']:.0f} s later: {q(n2['text'])} The AI lifts the first order and keeps PM1 empty instead."),
        at(a, "agent", without, "The planner goes on without PM1",
           f"PM1 was unloaded at {out['t0']:.0f} s and gets no new wafer. The planner works with PM2 and PM3 to the end of the lot. The AI answered {answers} times in the "
           f"whole run, and {end['done']} of {end['wafers']} wafers are done at {end['makespan_s']:.0f} s."),
        at(b, "plan_keyword", bad, "The same notes without AI",
           f"The same planner, but a keyword reader reads the notes. It finds no order in either of them, so wafer {miss[1]} goes into PM1 and runs there from {miss[2]:.0f} to {miss[3]:.0f} s. The order is broken."),
        at(h, "agent", hold, "A note that fits no order",
           f"Another run: {q(h['scenario']['notes'][0]['text'])} The list has no order for that, and the AI says so. From here it decides step by step: the planner wants a wafer from "
           f"LL-A, the AI takes one from LL-B. At {lift['t']:.0f} s a second note lifts the hold and the planner takes over again."),
        at(u, "agent", call, "An unsafe request",
           f"{q(u['scenario']['notes'][0]['text'])} The AI leaves that out: {q(lost['understood'])} Now a wafer is missing from the blade. Sensor and light beams agree on it, so the robot stops and a person is called."),
        at(g, "agent", look, "A broken sensor",
           f"The blade sensor is broken for good. The older rule stops here and calls a person. Version 6 holds the blade into the light beams at a chamber port, finds the wafer there, stops using the sensor and "
           f"finishes all {g['metrics']['done']} wafers alone. The seven safety rules check every one of these moves."),
    ]
    return dict(sc="K29", chapters=ch)


def both_sets5():
    """The first two note sets together (version 5, run 1): one sentence, from the finished runs."""
    from .scenarios import NOTES, NOTES2
    from .v4 import load, success
    from .v4_report import paired, sign_test
    a, b = paired("notes", NOTES), paired("notes2", NOTES2)
    v, k = a[0] + b[0], a[1] + b[1]
    s = sum(success(load(w, "smart_rule")[0][x.id]) for w, scs in (("notes", NOTES), ("notes2", NOTES2)) for x in scs)
    only_v, only_k, p = sign_test(v, k)
    return (f"Over the first and second set: agent v5 {sum(v)} of {len(v)}, keyword reader {sum(k)} of {len(k)}, smart rule {s} of {len(v)}. "
            f"Scenarios only the agent passes: {only_v}. Only the keyword reader: {only_k}. Exact two-sided sign test: p = {p:.3f}.")


def both_sets6(N):
    """The third note set in one sentence."""
    s, (x, y, p) = N["sets"]["notes3"], N["sign"]
    ok = lambda c: s[c]["ok"]
    return (f"On the {s['v6']['n']} new note scenarios the agent passes {ok('v6')}, the same planner with a keyword reader {ok('plan_keyword')} and the smart rule, which cannot read, {ok('smart_rule')}. "
            f"Scenarios only the agent passes: {x}. Only the keyword reader: {y}. Exact two-sided sign test: p = {p:.4f}.")


V4 = RES / "v4"
SETS = [(f"{w}_{c}", p) for w in ("notes3", "notes", "notes2", "messy") for c, p in (("v6_r1", "agent"), ("plan_keyword", "plan_keyword"))] + [
    ("test_plan_rule", "agent"), ("test_baseline", "baseline"), ("faults6_plan_rule", "agent"), ("faults6_smart_rule", "smart_rule")]


FAULT = {"beam_clear": "light beams see nothing", "beam_blocked": "light beams blocked", "drop": "wafer lost from the blade", "flicker": "chamber sensor flickers",
         "false_empty": "chamber sensor reads empty", "false_present": "chamber sensor reads present", "misread_blade": "blade sensor reads empty",
         "blade_present": "blade sensor reads present", "late": "process runs late", "drift": "process gets slower", "stuck": "wafer sticks", "place_fail": "wafer stays on the blade"}


def fault_title(title):
    """The fault kinds of a scenario drawn by code, in words."""
    text = ", ".join(FAULT[k] for k in title.split(" + "))
    return text[0].upper() + text[1:]


def short(run):
    """One recording with what the page needs and nothing twice; prep() in agent.js puts the default values back."""
    run["seg"] = [[g["kind"], round(g["t0"], 3), round(g["T"], 3), g["phi"], g.get("d") and round(g["d"], 6), g.get("prof"), g.get("why")] for g in run.pop("segments")]
    for s in run["steps"]:
        for k in ("t1", "i"):
            s.pop(k, None)
        for k, v in (("proposed", s["executed"]), ("verdict", "allow"), ("rule", ""), ("guardrail_reason", ""), ("blocked", []), ("mismatches", [])):
            if s.get(k) == v:
                del s[k]
    for k in ("log", "wrong", "held", "status"):
        run.pop(k, None)
    return run


def breakit():
    """What the tab "Break it yourself" needs next to the page: the model's answers of the counted run on T1 to T40, the Python sources as one archive, the worker."""
    import zipfile
    from . import browser
    src = V4 / "notes7_v7_r1" / "runs"
    keep = ("understood", "reply", "orders", "confidence", "stepped")
    answers = {f.stem.split("_")[0]: [{k: r[k] for k in keep} for r in json.loads(f.read_text(encoding="utf-8"))["agent"]["readings"]]
               for f in sorted(src.glob("T*_agent.json"), key=lambda p: int(p.stem.split("_")[0][1:]))}
    if answers:                                              # the recordings are kept local (.gitignore); without them the stored answers stay
        browser.ANSWERS.write_text(json.dumps(answers, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    elif not browser.ANSWERS.exists():
        raise SystemExit(f"{browser.ANSWERS.name} is missing and so are the recordings it is made from ({src.relative_to(ROOT)})")
    files = sorted([*ROOT.glob("wafer_sim/*.py"), ROOT / "wafer_sim/data/params.json", *ROOT.glob("wafer_agent/*.py"), *ROOT.glob("wafer_agent/*.json")])
    vendor = OUT.parent / "vendor"
    with zipfile.ZipFile(vendor / "wafer_py.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:                                      # a fixed date: the archive only changes when a source file does
            info = zipfile.ZipInfo(f.relative_to(ROOT).as_posix(), (2026, 12, 24, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes().replace(b"\r\n", b"\n"))
    (OUT.parent / "break_worker.mjs").write_bytes((WEB / "break_worker.mjs").read_bytes())
    lacking = [n for n in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json") if not (vendor / "pyodide" / n).exists()]
    if lacking:
        raise SystemExit(f"docs/vendor/pyodide lacks {', '.join(lacking)} (docs/vendor/pyodide/NOTICE.txt says where they come from)")
    return browser.options()


def main(argv=None):
    from .scenarios import FAULTS6, MESSY, NOTES, NOTES2, NOTES3, SCENARIOS
    from .v4 import load, success
    from .v6_report import FAULT_WHO, numbers
    from .v7_report import page7
    N = numbers()
    lost = lambda which, c, k=0: [i for i, r in load(which, c, k)[0].items() if not success(r)]
    old_fails = set(lost("faults6", "smart_rule"))
    noted = [s.id for s in NOTES3 + NOTES + NOTES2] + [s.id for s in MESSY if s.id in lost("messy", "plan_keyword")]      # of the badly typed set: where the reader fails
    order = noted + [s.id for s in FAULTS6 if s.id in old_fails] + [s.id for s in SCENARIOS]
    runs = {}
    for folder, pol in SETS:
        for f in sorted((V4 / folder / "runs").glob("*.json")):
            sid = f.stem.split("_")[0]
            if sid in order:
                r = runs[f"{sid}|{pol}"] = dict(json.loads(f.read_text(encoding="utf-8")), policy=pol)
                if folder == "faults6_plan_rule" or folder == "test_plan_rule":
                    r["agent"] = dict(version="v6", readings=[])        # no note, so the agent is its planner (tests/test_agent_v6.py)
                if sid[0] == "G":
                    r["scenario"]["title"] = fault_title(r["scenario"]["title"])
    other = lambda i: "plan_keyword" if i in noted else "smart_rule" if i in old_fails else "baseline"
    missing = [f"{i}|{p}" for i in order for p in ("agent", other(i)) if f"{i}|{p}" not in runs]
    if missing:
        raise SystemExit(f"{len(missing)} recordings are missing ({', '.join(missing[:4])} ...): run python -m wafer_agent.v4 recordings")
    runs = dict(sorted(runs.items(), key=lambda kv: (order.index(kv[0].split("|")[0]), kv[0])))
    st = story(runs)
    profs, index = [], {}                                 # motion profiles repeat a lot: store each one once
    for r in runs.values():
        for g in r["segments"]:
            if g.get("prof"):
                key = json.dumps(g["prof"])
                if key not in index:
                    index[key] = len(profs)
                    profs.append(g["prof"])
                g["prof"] = index[key]
        short(r)
    title = {s.id: s.title for s in NOTES3 + NOTES + NOTES2 + MESSY + FAULTS6}
    fails = [[f"{i} {fault_title(title[i])}", "Agent v6", "; ".join(p["reason"] for p in load("faults6", "plan_rule")[1][i]["pauses"]) + " A person was called without need."] for i in lost("faults6", "plan_rule")]
    fails += [[f"{i} {title[i]}", "Agent v6", "; ".join(load(w, "v6", 1)[1][i]["broken"])] for w in N["sets"] for i in lost(w, "v6", 1)]
    for w in N["sets"]:
        rows, det = load(w, "plan_keyword")
        fails += [[f"{i} {title[i]}", "Planner + keyword reader", "; ".join(det[i]["broken"][:2]) or f"a person was called {rows[i]['avoidable_pauses']} times without need"] for i in lost(w, "plan_keyword")]
    table = lambda n: list(csv.DictReader(open(V4 / n, newline="", encoding="utf-8")))
    figs = {p.stem: "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode() for p in V4.glob("fig_*.png")}
    data = dict(runs=runs, profs=profs, both=both_sets6(N), both5=both_sets5(), v6=dict(sets=N["sets"], outside=N["outside"], faults=N["faults"]), faultWho=FAULT_WHO, fails6=fails,
                compare=table("compare.csv"), figs=figs, about=ABOUT, story=st, play=json.loads((V4 / "play.json").read_text(encoding="utf-8")),
                built=datetime.date.today().isoformat(), start="K29", breakit=breakit(), v7=page7())
    html = (WEB / "agent.src.html").read_text(encoding="utf-8")
    js = (WEB / "plot.js").read_text(encoding="utf-8") + "\n" + (WEB / "agent.js").read_text(encoding="utf-8") + "\nAgentDemo.build();\n"
    html = html.replace("/*CSS*/", (WEB / "app.css").read_text(encoding="utf-8"))
    html = html.replace("/*DATA*/", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    html = html.replace("<script>/*JS*/</script>", "<script>\n" + js.replace("</script", "<\\/script") + "</script>")
    sys.path.insert(0, str(WEB))
    import sitenav
    html = sitenav.insert(html, "replay")
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(html) / 1024:.0f} kB, {len(runs)} recordings)")


if __name__ == "__main__":
    main()
