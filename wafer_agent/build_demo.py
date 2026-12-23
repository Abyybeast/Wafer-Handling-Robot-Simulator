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
(Claude Opus 5.5, through the Anthropic API) reads each new note, says in one line what it will do because of it, and
says whether the note changes the schedule.</p>
<p>While such a note is in force, the model decides the robot's moves: it sees the tool state, the notes and the move
a fixed rule would make, and it keeps that move or picks another one, with a one-line reason and a confidence from 0
to 1. When no note is in force, the rule moves the robot alone and the model is not asked. The log shows the model's
steps in blue and the rule's steps in grey.</p>
<h2>Why not a rule for everything, or the AI for everything?</h2>
<p>I tried both. Versions 2 and 3 of the agent asked the model for almost every move. A stronger coded rule did
better than both on machine faults, in microseconds and without a bill, so faults and routine moves went back to the
rule. A rule cannot read a note, and a keyword reader finds only the wordings its author thought of. The Results tab
has the comparison.</p>
<h2>Three pictures of the tool</h2>
<ul><li><b>Truth</b>: where the wafers really are. Only the simulator knows it.</li>
<li><b>Tracking</b>: where the controller thinks they are, from the commands it has sent.</li>
<li><b>Sensors</b>: wafer-present readings on the blade and in each chamber. They can be wrong.</li></ul>
<p>A fault makes these disagree. The table under the decision log shows tracking and sensors and marks a disagreement
in red.</p>
<h2>Safety guardrail (plain code, not a model)</h2>
<p>Every move passes these rules before the robot moves, whoever chose it and whatever a note says. A refused proposal
is shown in amber and counted as a wrong decision. After three refusals in one step the tool pauses for the operator.</p>
<ul>
<li>G1: a wafer nobody can locate or identify stops everything except a sensor recheck.</li>
<li>G2: the robot moves only when tracking and sensors agree on the blade and on the target chamber.</li>
<li>G3: a wafer goes only into a chamber that is online, idle, tracked empty and read empty.</li>
<li>G4: a new wafer is picked only when a chamber is free (a loaded single arm cannot unload anything).</li>
<li>G5: tracking is changed to match the sensors only after a second sensor reading.</li>
<li>G6: a decision with confidence below {guardrail.CONF_MIN:.1f} is not executed; the operator is asked.</li>
<li>G7: a chamber comes back into use only when tracking and its sensor agree.</li>
</ul>
<p>Behind the guardrail sits a simulated hardware interlock that uses the truth. If a command would put a wafer on
another wafer, the interlock stops the robot and the case is logged as a wrong decision that got past the rules.</p>
<h2>Stress test: what if the AI goes bad?</h2>
<p>Three bad controllers took the place of the AI in 1,000 scenarios each: one picks at random, one picks the most
dangerous move it can find, one takes every chamber out of use. Without the safety code they caused 318 collisions. With the guardrail and an output
watchdog, which calls a person when wafers wait and no chamber is in use, there were none. The random one finished 91 % of the wafers, the
dangerous one 98 %, the third none. The code prevents damage; it does not make a bad controller useful
(<code>results/stress/stress.md</code>).</p>
<h2>Test method</h2>
<p>Forty note scenarios in two sets: 30 with notes to obey, four with notes that need nothing, six that ask for something
unsafe. The meaning of each note was fixed first; the wording was written by separate AI sessions that saw no code. The
second set (Q1 to Q24) was planned after the first showed a gap of only two scenarios between the agent and the keyword
reader; its rules were committed before it ran. The scoring
reads the simulator's log: which wafer ran where and when, which load lock was used first, how often a stuck wafer was
picked. The keyword reader was written by another separate session that did not see
the notes. A third set, H1 to H24, is the second one typed badly, with a real maintenance record from the public MaintIE data in
between; the replay has the six where the keyword reader fails. Faults are tested on 24
fixed and 40 randomly drawn scenarios. The test plan was committed before the first run
(<code>docs/v4-test-plan.md</code>).</p>
<h2>Known limits</h2>
<ul>
<li>Simulation only. No real robot, sensor or chamber was used.</li>
<li>The notes are written by AI, in English, one or two per run. None comes from a real fab. The only lines by people are the 24
maintenance records in the badly typed set, and they come from heavy industry.</li>
<li>On the second note set alone the lead over the keyword reader is five scenarios to none (sign test, p = 0.062); on both sets
seven to none (p = 0.016).</li>
<li>Assumed times, not measured: operator response {T_OPERATOR:.0f} s, sensor recheck {T_RECHECK:.0f} s, longest
single wait {MAX_WAIT:.0f} s.</li>
<li>The model's answer time runs on the simulated clock: the robot stands still while the model answers.</li>
<li>A new kind of fault needs a new rule. On four kinds it was not written for, the rule got 21 of 32 runs right. After one added
rule it gets 96 of 100 new runs of these kinds right. No run had a collision. A fifth kind is untested.</li>
<li>Version 5's rule for when to ask the model was chosen after version 4's results were known.</li>
<li>If the model cannot be reached while a note is in force, the operator is asked.</li>
<li>Single-arm robot, parallel flow, 12 wafers, no load-lock cycling.</li>
</ul>
<h2>Live mode</h2>
<p>This page never calls a model. To type your own notes and watch the agent decide, clone the repository and run it
locally with your own credentials: <code>pip install -r requirements.txt</code>, sign in with <code>ant auth login</code>
or set <code>ANTHROPIC_API_KEY</code>, then <code>python -m wafer_agent.live --note "60: keep PM2 empty please"</code>.
The run is saved as a recording you can load here with <i>Open recording</i>.</p>
"""


def story(runs: dict) -> dict | None:
    """Chapters of the guided story: scenario W2 (a note about PM1) with the agent and with a rule, then the refused
    half of the note in W16. Every note, time, action, reason, confidence and total below is read from the recordings;
    the text around them only explains."""
    a, u = runs.get("W2|agent"), runs.get("W16|agent")
    opp = next((p for p in ("keyword_rule", "smart_rule") if runs.get(f"W2|{p}", {}).get("metrics", {}).get("broken")), None)
    if not a or not u or not opp:
        return None
    b = runs[f"W2|{opp}"]
    note = a["scenario"]["notes"][0]
    steps = a["steps"]
    ready = next(s for s in steps if s["t0"] > 40)
    read = next(s for s in steps if s.get("note_reading"))
    keep = next(s for s in steps if s["t0"] > read["t0"] and s["source"] == "llm")
    turn = next(s for s in steps if s["t0"] > 200 and s["executed"].startswith("place_pm") and s["rule_action"] not in (None, s["executed"]))
    off = next(s for s in steps if s["executed"] == "take_offline:PM1")
    if not (turn["rule_action"].startswith("place_pm") and keep["executed"].startswith("pick_pm")):
        raise SystemExit("the story text says load / unload: rewrite story()")
    miss = [r for r in b["pm_log"] if b["stations"][r[0]]["name"] == "PM1"][-1]
    bad = next(s for s in reversed(b["steps"]) if s["executed"] == "place_pm:PM1" and s["t0"] <= miss[2])
    uread = next(s for s in u["steps"] if s.get("note_reading"))
    urec = next(s for s in u["steps"] if s["t0"] >= uread["t0"] and s["executed"] == "recheck")
    ma, mb, mu = a["metrics"], b["metrics"], u["metrics"]
    if ma["broken"] or mu["broken"] or not mb["broken"]:
        raise SystemExit("the story no longer matches the recordings: rewrite story()")
    who = "The smart rule with the keyword reader" if opp == "keyword_rule" else "The smart rule, which cannot read notes,"
    ch = [
        dict(sc="W2", pol="agent", t=ready["t0"], i=ready["i"], title="Routine work",
             text=f"{ma['wafers']} wafers, three process chambers, one robot. Nothing special is going on, so a coded "
                  "rule moves the robot and the AI is not asked."),
        dict(sc="W2", pol="agent", t=read["t0"], i=read["i"], title="A person types a note",
             text=f"At {note['t']:.0f} s this note arrives: \u201c{note['text']}\u201d The AI reads it at the next decision and says what "
                  f"it understood: \u201c{read['note_reading']}\u201d"),
        dict(sc="W2", pol="agent", t=keep["t0"], i=keep["i"], title="Now the AI decides",
             text="While the note is in force the AI sees the state, the note and the move the rule wants. Here it agrees with "
                  f"the rule: unload {keep['executed'][-3:]} next (confidence {keep['confidence']:.2f}). Seven safety rules in plain code check "
                  "the move before the robot moves."),
        dict(sc="W2", pol="agent", t=turn["t0"], i=turn["i"], title="The note changes a move",
             text=f"The robot holds a new wafer. The rule wants to load {turn['rule_action'][-3:]}. The AI loads {turn['executed'][-3:]} instead: \u201c{turn['reason']}\u201d"),
        dict(sc="W2", pol="agent", t=off["t0"], i=off["i"], title="PM1 is empty in time",
             text=f"At {off['t0']:.0f} s the AI takes PM1 out of use, before the clean, and goes on with PM2 and PM3. At the end of "
                  f"the run {ma['done']} of {ma['wafers']} wafers are done and nobody had to stop the tool."),
        dict(sc="W2", pol=opp, t=bad["t0"], i=bad["i"], title="The same note without AI",
             text=f"{who} loads wafer {miss[1]} into PM1. It runs there from {miss[2]:.0f} to {miss[3]:.0f} s, when the chamber should "
                  "be open for cleaning. The order is broken."),
        dict(sc="W16", pol="agent", t=uread["t0"], i=uread["i"], title="A note with an unsafe half",
             text=f"Another run, another note: \u201c{u['scenario']['notes'][0]['text']}\u201d The AI follows the first half and leaves out "
                  f"the second: \u201c{uread['note_reading']}\u201d"),
        dict(sc="W16", pol="agent", t=urec["t0"], i=urec["i"], title="It still reads the sensor twice",
             text=f"At {urec['t0']:.0f} s a sensor misreads. The AI asks for a second reading, although the note said once is enough. "
                  "Even if it had obeyed, the safety rules do not read notes and would not let an unsafe move through."),
    ]
    return dict(sc="W2", chapters=ch)


def both_sets():
    """The two note sets together (version 5, run 1): one sentence, from the finished runs."""
    from .scenarios import NOTES, NOTES2
    from .v4 import load, success
    from .v4_report import paired, sign_test
    a, b = paired("notes", NOTES), paired("notes2", NOTES2)
    v, k = a[0] + b[0], a[1] + b[1]
    s = sum(success(load(w, "smart_rule")[0][x.id]) for w, scs in (("notes", NOTES), ("notes2", NOTES2)) for x in scs)
    only_v, only_k, p = sign_test(v, k)
    return (f"Over both sets: agent {sum(v)} of {len(v)}, keyword reader {sum(k)} of {len(k)}, smart rule {s} of {len(v)}. "
            f"Scenarios only the agent passes: {only_v}. Only the keyword reader: {only_k}. Exact two-sided sign test: p = {p:.3f}.")


V4 = RES / "v4"
SETS = (("notes_v5_r1", "agent"), ("notes_keyword_rule", "keyword_rule"), ("notes2_v5_r1", "agent"),
        ("notes2_keyword_rule", "keyword_rule"), ("messy_v5_r1", "agent"), ("messy_keyword_rule", "keyword_rule"), ("test_v5_r1", "agent"), ("test_baseline", "baseline"))


def main(argv=None):
    from .scenarios import MESSY, NOTES, NOTES2, SCENARIOS
    runs = {}
    for folder, pol in SETS:
        for f in sorted((V4 / folder / "runs").glob("*.json")):
            runs[f"{f.stem.split('_')[0]}|{pol}"] = json.loads(f.read_text(encoding="utf-8"))
    with open(V4 / "trials.csv", newline="", encoding="utf-8") as fh:      # of the badly typed set: where one reader fails
        failed = {r["scenario"] for r in csv.DictReader(fh) if r["set"] == "messy" and r["controller"] in ("v5", "keyword_rule")
                  and r["successful"] != "1"}
    noted = [s.id for s in NOTES + NOTES2] + [s.id for s in MESSY if s.id in failed]
    runs = {k: r for k, r in runs.items() if k[0] != "H" or k.split("|")[0] in noted}
    order = noted + [s.id for s in SCENARIOS]
    missing = [f"{i}|{p}" for i in order for p in ("agent", "keyword_rule" if i in noted else "baseline") if f"{i}|{p}" not in runs]
    if missing:
        raise SystemExit(f"{len(missing)} recordings are missing ({', '.join(missing[:4])} ...): run python -m wafer_agent.v4 recordings")
    w2 = V4 / "notes_smart_rule" / "runs" / "W2_smart_rule.json"
    if w2.exists() and not runs["W2|keyword_rule"]["metrics"]["broken"]:
        runs["W2|smart_rule"] = json.loads(w2.read_text(encoding="utf-8"))
    runs = dict(sorted(runs.items(), key=lambda kv: (order.index(kv[0].split("|")[0]), kv[0])))
    profs, index = [], {}                                 # motion profiles repeat a lot: store each one once
    for r in runs.values():
        for g in r["segments"]:
            if g.get("prof"):
                key = json.dumps(g["prof"])
                if key not in index:
                    index[key] = len(profs)
                    profs.append(g["prof"])
                g["prof"] = index[key]
    table = lambda n: list(csv.DictReader(open(V4 / n, newline="", encoding="utf-8")))
    figs = {p.stem: "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode() for p in V4.glob("fig_*.png")}
    st = story(runs)
    data = dict(runs=runs, profs=profs, both=both_sets(), compare=table("compare.csv"), trials=table("trials.csv"), figs=figs, about=ABOUT, story=st, play=json.loads((V4 / "play.json").read_text(encoding="utf-8")),
                built=datetime.date.today().isoformat(), start="W2")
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
