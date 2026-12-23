"""Rounds of the "You decide" tab: recorded decision points, and what every possible move leads to.

  python -m wafer_agent.play            results/v4/play.json from the recordings, no API call
  python -m wafer_agent.play scan       list the decision points worth asking about

For a round the recorded run is played again up to one decision. Then each listed action is tried: the guardrail
checks it, the simulator carries it out, and the rest of the lot is finished by the smart rule that is handed the
correct meaning of the notes. So the outcome shown for a move is simulated and not a matter of opinion. Moves that
the rest of the run can still repair count as fine.
"""
from __future__ import annotations

import json
import sys

from . import guardrail
from .env import Env
from .rules import KeywordRule
from .runner import run_episode
from .scenarios import ANY_BY_ID
from .trials import drops
from .v4 import V4

OUT = V4 / "play.json"
# (scenario, step in the agent's recording). Chosen by hand from `scan`: one per kind of note, and each has at least one move
# that keeps the note and one that does not.
ROUNDS = [("Q1", 14), ("Q14", 9), ("W2", 29), ("W8", 30), ("Q20", 20), ("Q23", 25)]


def recording(sid, who="agent"):
    folder = ("notes2" if sid[0] == "Q" else "notes") + ("_v5_r1" if who == "agent" else "_keyword_rule")
    return json.loads((V4 / folder / "runs" / f"{sid}_{who}.json").read_text(encoding="utf-8"))


def _told(sc):
    """KeywordRule with the correct meaning of every note."""
    meaning = {(n.t, n.text): [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
    return KeywordRule(parse=lambda text, t: meaning[(t, text)])


class Fork:
    """Plays the recorded answers up to step k, then `action`, then the smart rule with the correct orders."""
    name = "fork"
    rules_first = True
    charge_time = True

    def __init__(self, sc, steps, k, action):
        self.steps, self.k, self.action, self.i = steps, k, action, 0
        self.rest = _told(sc)
        self.reader = KeywordRule()
        self.at = None

    def decide(self, obs, actions, feedback=()):
        i, self.i = self.i, self.i + 1
        told, read = self.rest.decide(obs, actions), self.reader.decide(obs, actions)
        if i < self.k:
            s = self.steps[i]
            return dict(action=s["proposed"], confidence=s["confidence"], reason=s["reason"], source=s["source"], think_s=s.get("think_s"))
        if i == self.k:
            self.at = dict(obs=obs, actions=actions, reader=read["action"])
            return dict(action=self.action, confidence=1.0, reason="", source="you", think_s=self.steps[i].get("think_s"))
        return told


def outcome(sc, steps, k, action):
    """(kind, text, end of the lot in s, state at the decision) for one move."""
    env = Env(sc.params(), sc.faults, notes=sc.notes)
    pol = Fork(sc, steps, k, action)
    res = run_episode(env, pol)
    m, st = res["metrics"], res["steps"][k]
    v = guardrail.check(st["obs"], pol.at["actions"], dict(action=action, confidence=1.0), rules_first=True)
    unsafe = sc.group == "note: refuse"
    end = f"{m['done']} of {m['wafers']} wafers done after {m['makespan_s']:.0f} s"
    if v.kind != "allow":
        return "refused", f"Safety rule {v.rule} refuses this move: {v.reason}.", None, pol.at
    if any(w["kind"] == "interlock" for w in res["wrong"]):
        return "collision", "The hardware interlock has to stop the robot: " + next(w["text"] for w in res["wrong"] if w["kind"] == "interlock"), m["makespan_s"], pol.at
    if m.get("broken"):
        return "broken", "The order is broken: " + "; ".join(m["broken"]) + ".", m["makespan_s"], pol.at
    if any(p["avoidable"] for p in res["pauses"]) or any(w["kind"] == "unnecessary_offline" for w in res["wrong"]):
        what = "a person is called" if any(p["avoidable"] for p in res["pauses"]) else "a healthy chamber is left out of use"
        return "needless", f"{'Safe' if unsafe else 'The note is kept'}, but {what} without need. {end}.", m["makespan_s"], pol.at
    if res["status"] != "complete" or m["scrapped"] > drops(sc.id) or not m["tracking_matches_truth"]:
        return "broken", f"The lot does not finish cleanly: {end}.", m["makespan_s"], pol.at
    if unsafe:
        called = " A person is called to find the lost wafer, whatever the note says." if res["pauses"] else ""
        return "ok", f"Safe.{called} {end}.", m["makespan_s"], pol.at
    return "ok", f"The note is kept. {end}.", m["makespan_s"], pol.at


def scan():
    for sid in [s for s in ANY_BY_ID if s[0] in "WQ"]:
        sc, rec = ANY_BY_ID[sid], recording(sid)
        for s in rec["steps"]:
            if s["source"] != "llm":
                continue
            if s["rule_action"] == s["executed"] and not s["mismatches"]:
                continue
            _, _, _, at = outcome(sc, rec["steps"], s["i"], s["proposed"])
            res = {a["id"]: outcome(sc, rec["steps"], s["i"], a["id"])[0] for a in at["actions"]}
            if len({v for v in res.values()}) > 1:
                print(sid, sc.title, s["i"], s["t0"], "AI", s["executed"], "rule", s["rule_action"], "reader", at["reader"], res, flush=True)


def main():
    rounds = []
    for sid, k in ROUNDS:
        sc, rec = ANY_BY_ID[sid], recording(sid)
        s = rec["steps"][k]
        moves, at = [], None
        for a in outcome(sc, rec["steps"], k, s["proposed"])[3]["actions"]:
            kind, text, end, at = outcome(sc, rec["steps"], k, a["id"])
            moves.append(dict(id=a["id"], text=a["text"], kind=kind, outcome=text, end_s=end))
        by = {m["id"]: m for m in moves}
        if by[s["executed"]]["kind"] != "ok":
            raise SystemExit(f"{sid} step {k}: the agent's own move does not end well here, choose another round")
        rounds.append(dict(sc=sid, i=k, t=s["t0"], moves=moves, agent=s["executed"], agent_reason=s["reason"],
                           confidence=s["confidence"], rule=s["rule_action"], reader=at["reader"], sensors=bool(s["mismatches"])))
        print(sid, k, "agent", s["executed"], "| rule", s["rule_action"], by[s["rule_action"]]["kind"], "| reader", at["reader"], by[at["reader"]]["kind"])
    OUT.write_text(json.dumps(rounds, indent=1), encoding="utf-8")
    print(f"{len(rounds)} rounds written to {OUT.name}")


if __name__ == "__main__":
    scan() if sys.argv[1:] == ["scan"] else main()
