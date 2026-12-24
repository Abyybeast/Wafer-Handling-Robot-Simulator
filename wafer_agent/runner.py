"""Run one episode: policy -> guardrail -> robot, with every step, block and pause recorded."""
from __future__ import annotations

from . import guardrail

MAX_STEPS = 500
MAX_ASKS = 3          # proposals per step before the guardrail gives up and pauses
STALL_STEPS = 12      # decisions without a wafer transfer while no chamber is processing


def run_episode(env, policy, max_steps=MAX_STEPS, on_step=None, guard=True, watch_output=True):
    """guard=False and watch_output=False switch a safety layer off, for the stress test (stress.py) only."""
    steps = []
    stall = 0
    rules_first = getattr(policy, "rules_first", False)     # agent version 3 on: guardrail hard rules before G6
    charge = getattr(policy, "charge_time", False)          # agent version 4: the answer time runs on the clock
    while not env.finished() and len(steps) < max_steps:
        obs = env.observe()
        actions = env.actions()
        t0 = env.tool.t
        h0 = env.handoffs
        feedback = []
        verdict = None
        decision = None
        for _ in range(MAX_ASKS):
            decision = policy.decide(obs, actions, feedback)
            now = obs
            if charge and decision.get("think_s"):
                asked = env.t_decide
                env.think(decision["think_s"])
                now = env.observe()             # the guardrail checks the state the robot would move in
                env.t_decide = asked
            verdict = guardrail.check(now, actions, decision, rules_first=rules_first) if guard else guardrail.Verdict("allow")
            if verdict.kind != "block":
                break
            feedback.append(dict(action=decision.get("action"), rule=verdict.rule, reason=verdict.reason))
            env.wrong.append(dict(t=round(t0, 1), kind="blocked_by_guardrail", rule=verdict.rule,
                                  text=f"{decision.get('action')}: {verdict.reason}",
                                  agent_reason=decision.get("reason", ""), confidence=decision.get("confidence")))
        if verdict.kind == "allow":
            result = env.apply(decision["action"], decision.get("reason", ""))
            executed = decision["action"]
        else:
            why = verdict.reason if verdict.kind == "pause" else (
                f"{MAX_ASKS} unsafe proposals in a row; last: {feedback[-1]['action']} ({feedback[-1]['reason']})")
            result = env.operator_pause(f"guardrail {verdict.rule}: {why}", source="guardrail")
            env.tool._update()
            env._read()
            env.last_result = result
            executed = "ask_operator"
        processing = any(c["process"] == "processing" for c in obs["chambers"])
        stall = 0 if (env.handoffs > h0 or processing or executed == "ask_operator") else stall + 1
        if stall >= STALL_STEPS:
            result = env.operator_pause(f"watchdog: {STALL_STEPS} decisions without moving a wafer", source="watchdog")
            env._read()
            env.last_result = result
            stall = 0
        elif watch_output and env.no_chamber_left():
            result = env.operator_pause("watchdog: every chamber is out of use and new wafers are waiting", source="watchdog")
            env._read()
            env.last_result = result
        step = dict(i=len(steps), t0=round(t0, 2), t1=round(env.tool.t, 2), proposed=decision.get("action"),
                    executed=executed, reason=decision.get("reason", ""), confidence=decision.get("confidence"),
                    source=decision.get("source", policy.name), verdict=verdict.kind, rule=verdict.rule,
                    guardrail_reason=verdict.reason, blocked=feedback, result=result, obs=obs)
        step |= {k: decision[k] for k in ("think_s", "rule_action", "note_reading") if decision.get(k) is not None}
        steps.append(step)
        if on_step:
            on_step(step)
    status = "complete" if env.finished() else "step limit"
    return dict(policy=policy.name, status=status, metrics=env.metrics(), steps=steps, log=env.log,
                pauses=env.pauses, wrong=env.wrong, held=env.held(),
                faults=[dict(f.to_dict(), text=f.describe(), triggered=f.triggered, outcome=f.outcome)
                        for f in env.faults])
