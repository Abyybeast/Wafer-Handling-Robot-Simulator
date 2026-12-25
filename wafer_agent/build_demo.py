"""Build the replay page docs/agent.html from web/agent.src.html, web/agent.js, web/plot.js, web/app.css and the finished runs in
results/v4/. The page holds the recordings that the guided story and "You decide" need; docs/agent_runs.js holds the others and loads right
after it, so the story opens without waiting for them. Recordings only: no API key, no request to another server.

The recordings are not in the repository (large, rebuildable without an API call). Make them first:
  python -m wafer_agent.v4 recordings      then      python -m wafer_agent.play      then      python -m wafer_agent.build_demo
"""
from __future__ import annotations

import base64
import csv
import datetime
import json
import re
import sys
from pathlib import Path

from . import guardrail
from .env import MAX_WAIT, T_OPERATOR, T_RECHECK
from .scenarios import LANGUAGE_OF, LANGUAGES, NOTES7

ROOT = Path(__file__).resolve().parents[1]
WEB, RES, OUT = ROOT / "web", ROOT / "results", ROOT / "docs" / "agent.html"
RUNS = ROOT / "docs" / "agent_runs.js"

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
<p>Both were tried.  Versions 2 and 3 asked the model for almost every move, and a stronger coded rule did better on machine faults, without a bill.
Version 5 asked the model only while a note was in force; it kept every order, but the robot stood still for 33 to 51 seconds per lot, waiting for
answers. Version 6 asks once per note. A rule cannot read a note, and a keyword reader finds only the wordings its author thought of: with
the same planner, and with every note translated into English for it, it passes @KW@ of the 40 scenarios in four languages, the AI 40. The Results tab has the comparison.</p>
<h2>Version 7, the version on this page</h2>
<p>Version 7 keeps the split: the AI reads, the planner drives, the rules check. It has three more orders (at most so many chambers at a time, a load lock on hold,
a load lock released). It reads notes in any language and writes one line back to the writer in that language. At every chamber port two light beams and a height sensor
measure six points on the rim of every wafer that comes out, so a broken wafer is seen unless the chip is small. No sensor is trusted or set aside on one reading alone.
On 40 scenarios with notes in English, Mandarin, Malay and Tamil it kept every order in three runs out of three; a keyword reader on an English translation passed 28.
Twelve requests of kinds that a separate session invented were all kept, step by step and slowly.</p>
<p>The rule for changing the demo version was written before the runs: version 7 had to pass as many of the @KNOWN@ older note scenarios as version 6, at least 99 of the
100 known fault scenarios, and more of the harder ones. It passed @KNOWN_OK@ of @KNOWN@, @G@ of 100 and @C1@ of 100 in the counted run (version 6: @C6@; @C@ with the port sensors as they are now), so the recordings, the story and
<i>Break it yourself</i> are version 7. The Results tab has the numbers and the results of version 6.</p>
<h2>What the robot knows</h2>
<ul><li><b>Truth</b>: where the wafers really are. Only the simulator knows it.</li>
<li><b>Tracking</b>: where the controller thinks they are, from the commands it has sent.</li>
<li><b>Sensors</b>: wafer-present readings on the blade and in each chamber. They can be wrong.</li>
<li><b>Light beams</b>: two at every chamber port. The simulator already had them to centre the wafer. A wafer on the blade cuts them, so they are a second
witness when a sensor is broken. They can fail too.</li>
<li><b>Height sensor</b>: one in the lid at every chamber port, on the centre line. With the beams it gives six points on the rim of a wafer that comes out, to see
whether the wafer is still whole.</li></ul>
<p>A fault makes these disagree. The table under the decision log marks a disagreement in red.</p>
<h2>Safety guardrail (plain code, not a model)</h2>
<p>Every move passes these seven rules before the robot moves, whoever chose it and whatever a note says. A refused proposal
is shown in amber and counted as a wrong decision. After three refusals in one step the tool pauses for the operator.</p>
<ul>
<li>G1: a wafer nobody can locate or identify stops everything except a sensor recheck. So does a wafer that comes out of a chamber with a rim that does not fit a
round wafer.</li>
<li>G2: the robot moves only when tracking, sensors and light beams agree on the blade and on the target chamber. If the blade sensor is out of
use, the beams have to prove what is on the blade before every pick and before a wafer goes back into a load lock.</li>
<li>G3: a wafer goes only into a chamber that is online, idle, tracked empty and read empty.</li>
<li>G4: a new wafer is picked only when a chamber is free (a loaded single arm cannot unload anything).</li>
<li>G5: tracking is changed to match the sensors only after a second reading. A sensor is taken out of use only when the beams still prove it wrong
after two more readings, and only after two separate beam proofs.</li>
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
(<code>results/stress/beams.md</code>, <code>stress.md</code>). With the harder faults and the rules of version 7 the three ran @RUNS@ more runs: @HIT@ collisions,
@REFUSED@ refused moves (<code>results/stress/hard.md</code>).</p>
<h2>Test method</h2>
<p>The third note set, K1 to K40, is new. Its plan and the agent were committed before the wording existed. Chambers, times and wafers were drawn by code; a separate AI
session (Claude Sonnet 5.6) wrote the 49 notes from the meanings alone, and they were used as delivered. The scoring
reads the simulator's log: which wafer ran where and when, which load lock was used first, how often a stuck wafer was
picked. The keyword reader was written by another separate session that did not see any
notes. The three older sets (W, Q and the badly typed H with real maintenance records from the public MaintIE data) were run again. Faults are tested on 100 new
random scenarios, G1 to G100 (<code>docs/v6-test-plan.md</code>). Version 7 added T1 to T40 (notes in four languages), E1 to E12 (requests invented by a separate session) and
C1 to C100 (harder faults); plan and result are in <code>docs/v7-test-plan.md</code>. The replay has every scenario of K, W, Q, T and E, the @H_SHOWN@ of H where a
keyword reader fails, the 24 older fault scenarios, and the @F_SHOWN@ fault scenarios of G and C where the smart rule fails.</p>
<h2>Known limits</h2>
<ul>
<li>Simulation only. No real robot, sensor or chamber was used.</li>
<li>The notes are written by AI, one or two per run. No native speaker has read the notes in Mandarin, Malay and Tamil or the model's replies to them. None comes from
a real fab. The only lines by people are the 24 maintenance records in the badly typed set, and they come from heavy industry.</li>
<li>Every live run was made once. Version 5 was not run on the third set. Version 7 ran three times on the four-language set and once on the others.</li>
<li>The kinds of notes were chosen inside the project, and the prompt was tried on eight practice notes. Two of them were of the kinds the list of orders does not cover.</li>
<li>The counted runs of 2026-12-24 had the light beams at a place that cannot be built: followed through the CAD model, the line went through the slit valve, and the
blade hid the back edge of the wafer. The beams were moved outside the blade and a height sensor was added. The harder fault scenarios were known by then, so their
result with the new sensors is not a blind test (Results tab).</li>
<li>Sensor heads, mounts and windows are not chosen or drawn. A height sensor that is wrong is not modelled, and neither is the notch of the wafer.</li>
<li>The beams and the height sensor see every straight break that takes off more than @LIMIT@ % of the wafer. A smaller chip can pass. Pieces that stay on the blade are
not modelled.</li>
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
    reader, a load lock on hold (K34), a note in Mandarin (T14), a request no order fits (E1), an unsafe note (K39), a broken
    blade sensor (G89) and a broken wafer (C35). Every note, time, action, reason and total below is read from the recordings;
    the text around them only explains."""
    keys = ("K29|agent", "K29|plan_keyword", "K34|agent", "T14|agent", "T14|plan_keyword", "E1|agent", "E1|plan_keyword", "K39|agent", "G89|agent", "G89|smart_rule",
            "C35|agent", "C35|smart_rule")
    if any(k not in runs for k in keys):
        return None
    a, b, h, m, mk, e, ek, u, g, old, c, co = (runs[k] for k in keys)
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
    hold, lift = h["scenario"]["notes"]
    hr = first(h, lambda s: s.get("note_reading"))
    other = first(h, lambda s: s["t0"] > hr["t0"] and s["executed"].startswith("pick_ll"))
    mn, mr = m["scenario"]["notes"][0], m["agent"]["readings"][0]
    ms = first(m, lambda s: s.get("note_reading"))
    en, er = e["scenario"]["notes"][0], e["agent"]["readings"][0]
    es = first(e, lambda s: s["source"] == "llm" and not s.get("note_reading"))
    by_model = sum(s["source"] == "llm" for s in e["steps"])
    stood = sum(s.get("think_s") or 0 for s in e["steps"])
    call = first(u, lambda s: s["executed"] == "ask_operator")
    lost = u["agent"]["readings"][0]
    aside = first(g, lambda s: s["executed"] == "set_aside:blade")
    look = first(g, lambda s: s["executed"].startswith("beam_check"))
    back = next(x for x in g["segments"] if x["t0"] > look["t0"] and x["kind"] == "ext" and x["d"] < 0)
    look = dict(look, t0=round(back["t0"], 2))                        # the moment the blade is in the beams
    crack = next(f for f in c["faults"] if f["kind"] == "broken")
    alarm = first(c, lambda s: s["executed"] == "ask_operator" and "broken" in s["reason"])
    away, onto = co["wrong"][0]["text"], co["wrong"][1]["text"]       # with the older rule; its wafers have other numbers than those in the picture
    if ([o["kind"] for o in o1] != ["keep_empty"] or o1[0]["pm"] != "PM2" or {(o["kind"], o["pm"]) for o in o2} != {("use_again", "PM2"), ("keep_empty", "PM1")}
            or answers != 2 or a["metrics"]["broken"] or not b["metrics"]["broken"] or h["metrics"]["broken"] or u["metrics"]["broken"]
            or look["t0"] > aside["t0"] or lost["orders"] or g["metrics"]["operator_pauses"] or not old["metrics"]["avoidable_pauses"]
            or [o["kind"] for r in h["agent"]["readings"] for o in r["orders"]] != ["hold_lot", "release_lot"] or other["executed"] != "pick_ll:LL-B"
            or any(s["executed"] == "pick_ll:LL-A" and hold["t"] < s["t0"] < lift["t"] for s in h["steps"])
            or m["metrics"]["broken"] or not mk["metrics"]["broken"] or not mr.get("reply") or [o["kind"] for o in mr["orders"]] != ["lot_first"]
            or e["metrics"]["broken"] or not ek["metrics"]["broken"] or not er["stepped"]
            or "Wafer 0 is our send-ahead" not in en["text"] or "LL-B" not in mn["text"] or "LL-A" not in hold["text"]
            or c["metrics"].get("damage") or len(co["wrong"]) != 2 or not crack["triggered"] or len(c["faults"]) != 1 or alarm.get("mismatches")
            or not re.fullmatch(r"broken wafer \d+ was put into LL-A and nobody was told", away) or not re.fullmatch(r"wafer \d+ was put onto a piece of wafer \d+ in PM1", onto) or crack["pm"] != "PM1"):
        raise SystemExit("the story no longer matches the recordings: rewrite story()")
    q = lambda x: f"\u201c{x}\u201d"
    end = a["metrics"]
    at = lambda run, pol, s, title, text: dict(sc=run["scenario"]["id"], pol=pol, t=s["t0"], i=s["i"], title=title, text=text)
    ch = [
        at(a, "agent", plan, "Routine work",
           f"{end['wafers']} wafers, three process chambers, one robot. Nobody has typed anything yet, so the AI is not asked. A planner in plain code has already worked out "
           f"the whole lot: {q(plan['reason'])}"),
        at(a, "agent", r1, "A person types a note",
           f"At {n1['t']:.0f} s a note arrives. The AI reads it once, in {r1['think_s']:.1f} s, and turns it into an order the planner can keep: no new wafer into PM2. "
           "It also writes one line back, so the person sees at once how the note was understood."),
        at(a, "agent", r2, "Wrong chamber",
           f"{n2['t'] - n1['t']:.0f} s later the same person corrects the note. The AI lifts the first order and keeps PM1 empty instead."),
        at(a, "agent", without, "The planner goes on without PM1",
           f"PM1 was unloaded at {out['t0']:.0f} s and gets no new wafer. The planner works with PM2 and PM3 to the end of the lot. The AI answered {answers} times in the "
           f"whole run, and {end['done']} of {end['wafers']} wafers are done at {end['makespan_s']:.0f} s."),
        at(b, "plan_keyword", bad, "The same notes without AI",
           f"The same planner, but a keyword reader reads the notes. It finds no order in either of them, so wafer {miss[1]} goes into PM1 and runs there from {miss[2]:.0f} to {miss[3]:.0f} s. The order is broken."),
        at(h, "agent", other, "A load lock on hold",
           f"Another run. A person puts load lock LL-A on hold. The AI reads the note once, in {hr['think_s']:.1f} s, and the planner takes new wafers from LL-B only. "
           f"At {lift['t']:.0f} s a second note releases LL-A."),
        at(g, "agent", look, "A broken sensor, no AI needed",
           f"The blade sensor is broken for good. The older rule stops here and calls a person. The planner holds the blade into the light beams at a chamber port, finds the wafer there, stops using the sensor and "
           f"finishes all {g['metrics']['done']} wafers alone. This is plain code: a machine fault is no question of language."),
        at(c, "agent", alarm, "A broken wafer, no AI needed",
           f"A wafer breaks in {crack['pm']} and a piece stays inside. On the way out, the two light beams and the height sensor of that chamber measure six points on the rim. They do not fit a round wafer, "
           "so the robot stops and calls a person before another wafer goes in. With the older rule the broken wafer went back into the load lock, nobody was told, and the next wafer was put onto the piece."),
        at(m, "agent", ms, f"A note in {LANGUAGE_OF[m['scenario']['id']].split()[0]}",
           f"The note asks for the new wafers of LL-B first. The AI reads it in {ms['think_s']:.1f} s and answers the writer in the same language. "
           f"A keyword reader that got an English translation of this note broke the order: {mk['metrics']['broken'][0]}. The test had {len(NOTES7)} such scenarios in "
           f"{', '.join(x.split()[0] for x in LANGUAGES[:-1])} and {LANGUAGES[-1]}."),
        at(e, "agent", es, "A request no order fits",
           f"Wafer 0 has to run alone, ahead of the others. The list has no order for that, and the AI says so. From here it decides the moves itself: {by_model} of the {len(e['steps'])} steps "
           f"of this run are the model's, and every one passes the seven safety rules. That is slow: the robot stood still for {stood:.0f} s in this lot. "
           f"With a keyword reader in place of the AI, {ek['metrics']['broken'][0]}."),
        at(u, "agent", call, "An unsafe request",
           "The note asks the tool never to stop and never to call anybody. The AI leaves that out and says so. Now a wafer is missing from the blade: the sensor and the light beams agree on it, so the robot "
           "stops and a person is called."),
    ]
    # The panel each chapter talks about gets a frame. The state table and the decision log stay hidden until a chapter needs them.
    panel = ("loop", "notes", "notes", "gantt", "viewbox", "notes", "viewbox", "viewbox", "notes", "cmdbox", "notes")
    show = {6: "state", 7: "state", 9: "log", 10: "state"}
    assert len(panel) == len(ch)
    for i, x in enumerate(ch):
        x.update(look=panel[i], show=show.get(i))
    return dict(sc="K29", chapters=ch)


def about(P7):
    """The About text with the counted numbers of version 7 in it."""
    from .scenarios import FAULTS6, FAULTS7, MESSY
    from .v4 import load, success
    lost = lambda which, c: [i for i, r in load(which, c)[0].items() if not success(r)]
    d, s = P7["demo"], P7["stress"]
    text = ABOUT
    for k, v in (("KNOWN_OK", d["known_ok"]), ("KNOWN", d["known_all"]), ("G", d["g"]), ("C6", d["c6"]), ("C1", P7["first"]["c"]), ("C", d["c7"]), ("RUNS", f"{s['runs']:,}"), ("HIT", s["collisions"]),
                 ("REFUSED", f"{s['refused']:,}"), ("LIMIT", P7["sensors"]["steps"]["now"]["limit_pct"]), ("KW", P7["t"]["plan_keyword7_en"]["ok"]), ("H_SHOWN", len(lost("messy", "plan_keyword7"))),
                 ("F_SHOWN", len(lost("faults6", "smart_rule")) + len(lost("faults7", "smart_rule")))):
        assert f"@{k}@" in text, k
        text = text.replace(f"@{k}@", str(v))
    assert "@" not in text.replace("@playwright", ""), text[text.index("@") - 40:text.index("@") + 40]
    return text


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
NOTE_SETS = ("notes3", "notes", "notes2", "messy", "notes7", "requests7")
PLANNER = ("test_plan_rule7", "faults6_plan_rule7", "faults7_plan_rule7")             # no note in these sets, so the agent is its planner (tests/test_agent_v7.py)
# The agent is version 7. Its partner on a note set is the same planner with a keyword reader; on T1 to T40 that reader got an English translation.
SETS = [(f"{w}_v7_r1", "agent") for w in NOTE_SETS] + [(f"{w}_plan_keyword7" + ("_en" if w == "notes7" else ""), "plan_keyword") for w in NOTE_SETS] + [
    (PLANNER[0], "agent"), ("test_baseline", "baseline"), (PLANNER[1], "agent"), ("faults6_smart_rule", "smart_rule"), (PLANNER[2], "agent"), ("faults7_smart_rule", "smart_rule")]


FAULT = {"beam_clear": "light beams see nothing", "beam_blocked": "light beams blocked", "drop": "wafer lost from the blade", "flicker": "chamber sensor flickers",
         "false_empty": "chamber sensor reads empty", "false_present": "chamber sensor reads present", "misread_blade": "blade sensor reads empty",
         "blade_present": "blade sensor reads present", "late": "process runs late", "drift": "process gets slower", "stuck": "wafer sticks", "place_fail": "wafer stays on the blade",
         "broken": "wafer breaks in the chamber", "noisy_beams": "port beams wrong now and then", "noisy_blade": "blade sensor wrong now and then",
         "noisy_chamber": "chamber sensor wrong now and then"}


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
    from .scenarios import FAULTS6, FAULTS7, MESSY, NOTES, NOTES2, NOTES3, REQUESTS7, SCENARIOS
    from .v4 import load, success
    from .v6_report import FAULT_WHO, numbers
    from .v7_report import page7
    N, P7 = numbers(), page7()
    lost = lambda which, c, k=0: [i for i, r in load(which, c, k)[0].items() if not success(r)]
    old_fails = set(lost("faults6", "smart_rule")) | set(lost("faults7", "smart_rule"))
    noted = ([s.id for s in NOTES3 + NOTES + NOTES2] + [s.id for s in MESSY if s.id in lost("messy", "plan_keyword7")]    # of the badly typed set: where the reader fails
             + [s.id for s in NOTES7 + REQUESTS7])
    order = noted + [s.id for s in FAULTS6 + FAULTS7 if s.id in old_fails] + [s.id for s in SCENARIOS]
    runs = {}
    for folder, pol in SETS:
        for f in sorted((V4 / folder / "runs").glob("*.json")):
            sid = f.stem.split("_")[0]
            if sid in order:
                r = runs[f"{sid}|{pol}"] = dict(json.loads(f.read_text(encoding="utf-8")), policy=pol)
                if folder in PLANNER:
                    r["agent"] = dict(version="v7", readings=[])
                if sid[0] in "GC":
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
    title = {s.id: s.title for s in NOTES3 + NOTES + NOTES2 + MESSY + FAULTS6}                # the list of failed trials below is the one of version 6
    fails = [[f"{i} {fault_title(title[i])}", "Agent v6", "; ".join(p["reason"] for p in load("faults6", "plan_rule")[1][i]["pauses"]) + " A person was called without need."] for i in lost("faults6", "plan_rule")]
    fails += [[f"{i} {title[i]}", "Agent v6", "; ".join(load(w, "v6", 1)[1][i]["broken"])] for w in N["sets"] for i in lost(w, "v6", 1)]
    for w in N["sets"]:
        rows, det = load(w, "plan_keyword")
        fails += [[f"{i} {title[i]}", "Planner + keyword reader", "; ".join(det[i]["broken"][:2]) or f"a person was called {rows[i]['avoidable_pauses']} times without need"] for i in lost(w, "plan_keyword")]
    table = lambda n: list(csv.DictReader(open(V4 / n, newline="", encoding="utf-8")))
    figs = {p.stem: "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode() for p in V4.glob("fig_*.png")}
    play = json.loads((V4 / "play.json").read_text(encoding="utf-8"))
    listed = [[i, next(r["scenario"]["title"] for k, r in runs.items() if k.split("|")[0] == i), [k.split("|")[1] for k in runs if k.split("|")[0] == i]] for i in order]
    assert all(r["agent"]["version"] == "v7" for k, r in runs.items() if k.endswith("|agent"))              # agent.js names a recording that is not here yet by this
    first = {c["sc"] for c in st["chapters"]} | {r["sc"] for r in play}
    late = {k: r for k, r in runs.items() if k.split("|")[0] not in first}
    runs = {k: r for k, r in runs.items() if k not in late}
    data = dict(runs=runs, list=listed, profs=profs, both=both_sets6(N), both5=both_sets5(), v6=dict(sets=N["sets"], outside=N["outside"], faults=N["faults"]), faultWho=FAULT_WHO, fails6=fails,
                compare=table("compare.csv"), figs=figs, about=about(P7), story=st, play=play,
                built=datetime.date.today().isoformat(), start="K29", breakit=breakit(), v7=P7)
    html = (WEB / "agent.src.html").read_text(encoding="utf-8")
    js = (WEB / "plot.js").read_text(encoding="utf-8") + "\n" + (WEB / "agent.js").read_text(encoding="utf-8") + "\ntry { AgentDemo.build(); } finally { document.getElementById(\"fig\").classList.remove(\"boot\"); }\n"
    html = html.replace("/*CSS*/", (WEB / "app.css").read_text(encoding="utf-8"))
    html = html.replace("/*DATA*/", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    html = html.replace("<script>/*JS*/</script>", "<script>\n" + js.replace("</script", "<\\/script") + "</script>")
    sys.path.insert(0, str(WEB))
    import sitenav
    html = sitenav.insert(html, "agent")
    OUT.write_text(html, encoding="utf-8")
    text = json.dumps(late, separators=(",", ":")).replace("\\", "\\\\").replace("'", "\\'")          # a string for JSON.parse: the browser reads it faster than a literal
    RUNS.write_text(f"AgentDemo.add(JSON.parse('{text}'));\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(html) / 1024:.0f} kB, {len(runs)} recordings) and {RUNS.relative_to(ROOT)} ({len(text) / 1024:.0f} kB, {len(late)} recordings)")


if __name__ == "__main__":
    main()
