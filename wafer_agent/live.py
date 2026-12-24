"""Live mode: run the agent on one scenario with your own credentials and watch it decide.

  python -m wafer_agent.live --note "60: keep PM2 empty please"    your own note, sent at t = 60 s, on a run without
                                           faults (N1); --note can be given more than once
  python -m wafer_agent.live W7            a recorded note scenario, with fresh answers
  python -m wafer_agent.live S2 --auto     a fault scenario; do not wait at operator pauses
  python -m wafer_agent.live W7 --policy keyword_rule      also plan_rule, smart_rule, baseline (no API call)
  python -m wafer_agent.live S2 --version v3       an older agent (v2 to v5); v6 is the default

Credentials: `ant auth login`, or ANTHROPIC_API_KEY in the environment. Nothing is written into the repo or the
web page. The recording goes to results/live/<scenario>_<policy>.json; load it in docs/agent.html with
"Open recording".
"""
from __future__ import annotations

import argparse
import json
import sys

from dataclasses import replace

from .baseline import FcfsBaseline
from .env import Env
from .harness import OUT, record
from .notes import Note
from .planner import PlanRule
from .rules import KeywordRule, SmartRule
from .runner import run_episode
from .scenarios import ANY_BY_ID

RULES = {"baseline": FcfsBaseline, "smart_rule": SmartRule, "keyword_rule": KeywordRule, "plan_rule": PlanRule}


def parse_note_arg(text):
    """'60: text' is a note sent at t = 60 s; without a time it is sent at the start."""
    head, sep, tail = text.partition(":")
    try:
        return Note(float(head), tail.strip()) if sep else Note(0.0, text.strip())
    except ValueError:
        return Note(0.0, text.strip())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", nargs="?", default="N1", choices=sorted(ANY_BY_ID), metavar="scenario")
    ap.add_argument("--note", action="append", default=[], metavar="'T: TEXT'", help="operator note sent at T seconds")
    ap.add_argument("--policy", choices=["agent", *RULES], default="agent")
    ap.add_argument("--version", choices=["v2", "v3", "v4", "v5", "v6"], default="v6")
    ap.add_argument("--auto", action="store_true")
    a = ap.parse_args(argv)
    sc = ANY_BY_ID[a.scenario]
    if a.note:
        sc = replace(sc, notes=tuple(sorted(sc.notes + tuple(parse_note_arg(n) for n in a.note), key=lambda n: n.t)))
    if a.policy == "agent":
        if a.version in ("v2", "v3"):
            from .agent import LlmAgent
            policy = LlmAgent(version=a.version)
        elif a.version == "v6":
            from .agent6 import PlanAgent
            policy = PlanAgent()
        else:
            from .agent4 import HybridAgent
            policy = HybridAgent(faults="model" if a.version == "v4" else "rule")
        print(f"Model: {policy.model}, effort {policy.effort}, agent {a.version}")
    else:
        policy = RULES[a.policy]()
    env = Env(sc.params(), sc.faults, notes=sc.notes, beams=getattr(policy, "beams", False))
    print(f"{sc.id}: {sc.title}")
    for f in sc.faults:
        print(f"  injected: {f.describe()}")
    for n in sc.notes:
        print(f"  note at t = {n.t:.0f} s: {n.text}")
    if not a.auto:
        pause = env.operator_pause

        def ask(reason, source):
            print(f"\n*** PAUSED at t = {env.tool.t:.1f} s ({source}) ***\n    Why: {reason}")
            for m in env.mismatches():
                print(f"    {m['where']}: tracking says {'wafer ' + str(m['tracking']) if m['tracking'] is not None else 'empty'}, "
                      f"sensor reads {'present' if m['sensor'] else 'empty'}")
            input("    Operator: check the tool, then press Enter to confirm and continue... ")
            return pause(reason, source)
        env.operator_pause = ask

    def show(st):
        if st.get("note_reading"):
            print(f"  t={st['t0']:7.1f}  NOTE READ: {st['note_reading']}")
        for b in st["blocked"]:
            print(f"  t={st['t0']:7.1f}  REFUSED {b['rule']}: {b['action']} ({b['reason']})")
        conf = f" [{st['confidence']:.2f}]" if st["source"] == "llm" and st["confidence"] is not None else ""
        print(f"  t={st['t0']:7.1f}  {st['executed']:18s} {st['reason']}{conf}")
    res = run_episode(env, policy, on_step=show)
    m = res["metrics"]
    print(f"\n{res['status']}: {m['done']}/{m['wafers']} wafers, {m['wph']} wafers/h, {m['operator_pauses']} operator pauses, "
          f"{m['wrong_decisions']} wrong decisions")
    extra = dict(agent=policy.stats()) if hasattr(policy, "stats") else None
    if extra:
        print(f"API calls: {extra['agent']['api_calls']}, mean answer time {extra['agent']['mean_latency_s']} s")
    out = OUT / "live"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{sc.id}_{policy.name}.json"
    path.write_text(json.dumps(record(sc, res, env, extra)), encoding="utf-8")
    print(f"recording: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
