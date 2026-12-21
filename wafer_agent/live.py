"""Live mode: run the agent on one scenario with your own credentials and watch it decide.

  python -m wafer_agent.live S2            agent, live API calls, operator pauses wait for you in the terminal
  python -m wafer_agent.live S2 --auto     do not wait at pauses
  python -m wafer_agent.live S2 --policy baseline
  python -m wafer_agent.live X1 --version v3 agent version 3 (docs/v3-test-plan.md); v2 is the default

Credentials: `ant auth login`, or ANTHROPIC_API_KEY in the environment. Nothing is written into the repo or the
web page. The recording goes to results/live/<scenario>_<policy>.json; load it in docs/agent.html with
"Open recording".
"""
from __future__ import annotations

import argparse
import json
import sys

from .baseline import FcfsBaseline
from .env import Env
from .harness import OUT, record
from .runner import run_episode
from .scenarios import ANY_BY_ID


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", choices=sorted(ANY_BY_ID))
    ap.add_argument("--policy", choices=["agent", "baseline"], default="agent")
    ap.add_argument("--version", choices=["v2", "v3"], default="v2")
    ap.add_argument("--auto", action="store_true")
    a = ap.parse_args(argv)
    sc = ANY_BY_ID[a.scenario]
    env = Env(sc.params(), sc.faults)
    if a.policy == "agent":
        from .agent import LlmAgent
        policy = LlmAgent(version=a.version)
        print(f"Model: {policy.model}, effort {policy.effort}, agent {a.version}")
    else:
        policy = FcfsBaseline()
    print(f"{sc.id}: {sc.title}")
    for f in sc.faults:
        print(f"  injected: {f.describe()}")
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
