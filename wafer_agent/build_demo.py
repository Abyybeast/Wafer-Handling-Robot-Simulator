"""Build the one-file replay page docs/agent.html from web/agent.src.html, web/agent.js, web/plot.js, web/app.css
and the harness output in results/. The page holds recordings only: no API key, no network request.

Usage: python -m wafer_agent.build_demo [--runs S2,S4,...]   (default: every recording in results/runs)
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
chambers (PM1 to PM3) and two load locks. Every time the robot is free, a language model (Claude, through the
Anthropic API) reads the tool state and picks the next action from a list: pick or place a wafer, wait, read the
sensors again, accept the sensor readings, take a chamber out of use, or ask the operator. It returns the action, a
one-line reason and a confidence from 0 to 1. The reason is the line you see in the decision log.</p>
<p>The model is told what each action does and what the safety rules check. It is not given a recipe for each
fault. One move is made without the model: a processed wafer on the blade goes back to its load lock, because no
other move exists. The log shows those steps in grey.</p>
<h2>Three pictures of the tool</h2>
<ul><li><b>Truth</b>: where the wafers really are. Only the simulator knows it.</li>
<li><b>Tracking</b>: where the controller thinks they are, from the commands it has sent.</li>
<li><b>Sensors</b>: wafer-present readings on the blade and in each chamber. They can be wrong.</li></ul>
<p>A fault makes these disagree. The agent sees tracking and sensors and has to work out whether a wafer stuck to
the chuck, a wafer was lost, or a sensor misread. The table under the decision log shows both columns and marks a
disagreement in red.</p>
<h2>Safety guardrail (plain code, not a model)</h2>
<p>Every proposed action passes these rules before the robot moves. A refused proposal is shown in amber and
counted as a wrong decision. After three refusals in one step the tool pauses for the operator.</p>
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
another wafer, the interlock stops the robot and the case is logged as a wrong decision that got past the rules.
Every pause is logged with its reason and its source (policy, guardrail, watchdog or interlock).</p>
<h2>Test method</h2>
<p>24 scenarios with fixed seeds: 4 without faults and 20 with late processes, stuck wafers, lost wafers and sensor
misreads. The agent and a fixed-rule baseline (first come, first served; one pick retry; alarm on any other
disagreement) run the same scenarios through the same guardrail. A fault is tied to the n-th process of a chamber,
so both controllers meet it on the same wafer.</p>
<h2>Known limits</h2>
<ul>
<li>Simulation only. No real robot, sensor or chamber was used.</li>
<li>Assumed times, not measured: operator response {T_OPERATOR:.0f} s, sensor recheck {T_RECHECK:.0f} s, longest
single wait {MAX_WAIT:.0f} s. Throughput with pauses depends directly on the first.</li>
<li>The time the model needs to answer is not added to the simulated clock. It is recorded per run and reported
in the documents; on a real tool it would cost throughput.</li>
<li>Single-arm robot, parallel flow, 12 wafers, no load-lock cycling. The dual-arm robot and serial flow of the
simulator are not covered.</li>
<li>One run per scenario. A language model can answer differently on another run; the recorded answers are cached
so the published run can be replayed exactly.</li>
<li>The baseline is simple on purpose. A better rule set could recover some faults without a model.</li>
<li>Faults are single events with a clear signature. Real tools show slow drifts and several weak signals at once.</li>
</ul>
<h2>Live mode</h2>
<p>This page never calls a model. To watch the agent decide live, clone the repository and run it locally with
your own credentials: <code>pip install -r requirements.txt</code>, sign in with <code>ant auth login</code> or set
<code>ANTHROPIC_API_KEY</code>, then <code>python -m wafer_agent.live S2</code>. Each decision is printed as it is
made, and an operator pause waits for you to confirm in the terminal. The run is saved as a recording you can load
here with <i>Open recording</i>.</p>
"""


def story(runs: dict) -> dict | None:
    """Chapters of the guided story: scenario S3, where a wafer sticks to the PM3 chuck. Every time, action,
    confidence and total below is read from the two recordings; the text only explains them."""
    a, b = runs.get("S3|agent"), runs.get("S3|baseline")
    if not a or not b:
        return None
    steps = a["steps"]
    first = next(s for s in steps if s["source"] == "llm" and s["executed"].startswith("place_pm"))
    sense = next(s for s in steps if s["mismatches"] and s["executed"] == "recheck")
    retry = next(s for s in steps if s["t0"] >= sense["t0"] and s["executed"].startswith("pick_pm"))
    off = next(s for s in steps if s["executed"].startswith("take_offline"))
    alarm = next(s for s in b["steps"] if s["executed"] == "ask_operator")
    pm = off["executed"].split(":")[1]
    ma, mb = a["metrics"], b["metrics"]
    conf = guardrail.CONF_MIN
    ch = [
        dict(pol="agent", t=0.0, title="The setup",
             text=f"Scenario S3: {ma['wafers']} wafers, three process chambers. A fault is planted: "
                  f"{a['faults'][0]['text']}. The language model chooses every robot move. Seven rules in plain code "
                  "(G1 to G7) check each move before the robot moves."),
        dict(pol="agent", t=first["t0"], i=first["i"], title="One turn of the loop",
             text=f"Sense: tracking and sensors agree. Decide: the model proposes {first['proposed']} with a one-line "
                  f"reason and a confidence of {first['confidence']:.2f}. Check: the rules pass. Act: the robot places "
                  "the wafer. The panel on the right shows these four parts for every step."),
        dict(pol="agent", t=sense["t0"], i=sense["i"], title="The sensors disagree",
             text="After the pick the blade reads empty, but the chamber still reads a wafer (red cells in the table). "
                  "The model does not guess. It asks for a second sensor reading first."),
        dict(pol="agent", t=retry["t0"], i=retry["i"], title="Second reading, then one retry",
             text="Rule G5 lets tracking change only after a second reading. The reading confirms the wafer is still "
                  f"in {pm}, so tracking is corrected and the model retries the pick (confidence {retry['confidence']:.2f})."),
        dict(pol="agent", t=off["t0"], i=off["i"], title=f"{pm} out of use, the line keeps running",
             text=f"The retry fails too. The model takes {pm} out of use (confidence {off['confidence']:.2f}, above the "
                  f"{conf:.1f} floor of rule G6) and goes on with the other two chambers. The stuck wafer waits in {pm} "
                  "for the operator after the run."),
        dict(pol="baseline", t=alarm["t0"], i=alarm["i"], title="The fixed rule meets the same fault",
             text=f"Same scenario, same wafer, fixed-rule scheduler. It retries once, then raises an alarm at "
                  f"t = {alarm['t0']:.1f} s and the whole tool waits for the operator (assumed {T_OPERATOR:.0f} s)."),
        dict(pol="agent", t=a["t_end"], title="Result for S3",
             text=f"Agent: {ma['done']} of {ma['wafers']} wafers out, {ma['wph']:.1f} wafers/h, "
                  f"{ma['operator_pauses']} operator pauses, one wafer left in {pm}. Fixed rule: {mb['done']} of "
                  f"{mb['wafers']}, {mb['wph']:.1f} wafers/h, {mb['operator_pauses']} pause. All from the simulator. "
                  "Pick any other scenario above, or open the Results tab for all 24."),
    ]
    for c in ch:
        c["sc"] = "S3"
    return dict(sc="S3", chapters=ch)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = None
    if "--runs" in argv:
        only = set(argv[argv.index("--runs") + 1].split(","))
    runs = {}
    for p in sorted((RES / "runs").glob("*.json")):
        sc, pol = p.stem.split("_")
        if only is None or sc in only:
            runs[f"{sc}|{pol}"] = json.loads(p.read_text(encoding="utf-8"))
    order = [r["scenario"] for r in csv.DictReader(open(RES / "results.csv", newline="", encoding="utf-8"))]
    runs = dict(sorted(runs.items(), key=lambda kv: (order.index(kv[0].split("|")[0]), kv[0])))
    with open(RES / "results.csv", newline="", encoding="utf-8") as fh:
        results = list(csv.DictReader(fh))
    with open(RES / "summary.csv", newline="", encoding="utf-8") as fh:
        summary = list(csv.DictReader(fh))
    figs = {p.stem: "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode() for p in RES.glob("fig_*.png")}
    wrong = json.loads((RES / "wrong_decisions.json").read_text(encoding="utf-8"))
    st = story(runs)
    data = dict(runs=runs, results=results, summary=summary, wrong=wrong, figs=figs, about=ABOUT, story=st,
                built=datetime.date.today().isoformat(), start="S3" if st else next(iter(runs)).split("|")[0])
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
