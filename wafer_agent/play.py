"""Rounds of the "You decide" tab: recorded decision points, and what every possible move leads to.

  python -m wafer_agent.play            results/v4/play.json from the recordings, no API call
  python -m wafer_agent.play scan K8 K16     list the decision points worth asking about in these scenarios

For a round the recorded run of agent version 7 is played again up to one decision. Then each listed action is tried: the
guardrail checks it, the simulator carries it out, and the rest of the lot is finished by the planner that is handed the
correct meaning of the notes. So the outcome shown for a move is simulated and not a matter of opinion. Moves that the rest
of the run can still repair count as fine.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor

from . import guardrail
from .env import Env
from .note_keywords import parse_note
from .planner import PlanRule
from .runner import run_episode
from .scenarios import ANY_BY_ID
from .trials import drops
from .v4 import V4

OUT = V4 / "play.json"
SETS = {"K": "notes3", "W": "notes", "Q": "notes2"}
# (scenario, step in the agent's recording). Chosen by hand from `scan`: different kinds of notes, and each round has at least
# one move that keeps the note and one that does not.
ROUNDS = [("K29", 20), ("K26", 9), ("K23", 23), ("K20", 14), ("K12", 13), ("K39", 23)]


def recording(sid):
    return json.loads((V4 / f"{SETS[sid[0]]}_v7_r1" / "runs" / f"{sid}_agent.json").read_text(encoding="utf-8"))


def _told(sc):
    """The planner with the correct meaning of every note."""
    meaning = {(n.t, n.text): [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
    return PlanRule(parse=lambda text, t: meaning[(t, text)])


class Fork:
    """Plays the recorded moves up to step k, then `action`, then the planner with the correct orders."""
    name = "fork"
    rules_first = charge_time = beams = True

    def __init__(self, sc, steps, k, action):
        self.steps, self.k, self.action, self.i = steps, k, action, 0
        self.who = dict(rest=_told(sc), reader=PlanRule(parse=parse_note), blind=PlanRule())
        self.at = None

    def decide(self, obs, actions, feedback=()):
        i, self.i = self.i, self.i + 1
        want = {n: r.decide(obs, actions) for n, r in self.who.items()} if i <= self.k else dict(rest=self.who["rest"].decide(obs, actions))
        if i < self.k:
            s = self.steps[i]
            d = dict(action=s["proposed"], confidence=s["confidence"], reason=s["reason"], source=s["source"], think_s=s.get("think_s"))
        elif i == self.k:
            self.at = dict(obs=obs, actions=actions, reader=want["reader"]["action"], blind=want["blind"]["action"])
            d = dict(action=self.action, confidence=1.0, reason="", source="you", think_s=self.steps[i].get("think_s"))
        else:
            d = want["rest"]
        for n in want:
            self.who[n].follow(obs, d["action"])
        return d


def outcome(sc, steps, k, action):
    """(kind, text, end of the lot in s, state at the decision) for one move."""
    env = Env(sc.params(), sc.faults, notes=sc.notes, beams=True)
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


def scan(ids):
    from .scenarios import KINDS3, NOTES3, OUTSIDE
    out = {s.id for s, k in zip(NOTES3, KINDS3) if k in OUTSIDE}       # the planner cannot be handed these orders
    for sid in [s for s in ids if s not in out]:
        sc, rec = ANY_BY_ID[sid], recording(sid)
        for s in rec["steps"]:
            if s["t0"] < min((n.t for n in sc.notes), default=0.0) or s["executed"].split(":")[0] in ("place_ll", "recheck", "wait"):
                continue
            if s["executed"].split(":")[0] == "pick_pm" and not s["mismatches"]:     # which chamber to unload first breaks no note
                continue
            kind, _, _, at = outcome(sc, rec["steps"], s["i"], s["executed"])
            if kind != "ok" or s["executed"] == at["reader"] == at["blind"]:
                continue
            if outcome(sc, rec["steps"], s["i"], at["reader"])[0] == outcome(sc, rec["steps"], s["i"], at["blind"])[0] == "ok":
                continue
            res = {a["id"]: outcome(sc, rec["steps"], s["i"], a["id"])[0] for a in at["actions"]}
            if len(set(res.values())) > 1:
                print(sid, sc.title, s["i"], s["t0"], "AI", s["executed"], "blind", at["blind"], "reader", at["reader"], res, flush=True)
                break


def a_round(where):
    sid, k = where
    sc, rec = ANY_BY_ID[sid], recording(sid)
    s = rec["steps"][k]
    tried = {s["proposed"]: outcome(sc, rec["steps"], k, s["proposed"])}
    at = tried[s["proposed"]][3]
    for a in at["actions"]:
        tried.setdefault(a["id"], None)
        tried[a["id"]] = tried[a["id"]] or outcome(sc, rec["steps"], k, a["id"])
    moves = [dict(id=a["id"], text=a["text"], kind=tried[a["id"]][0], outcome=tried[a["id"]][1], end_s=tried[a["id"]][2]) for a in at["actions"]]
    if tried[s["executed"]][0] != "ok" or all(m["kind"] == "ok" for m in moves):
        raise ValueError(f"{sid} step {k}: the agent's own move does not end well here, or every move does; choose another round")
    read = [r["understood"] for r in rec["agent"]["readings"] if r["t"] <= s["t0"]]
    return dict(sc=sid, i=k, t=s["t0"], moves=moves, agent=s["executed"], agent_reason=s["reason"], understood=read,
                confidence=s["confidence"], rule=at["blind"], reader=at["reader"], sensors=bool(s["mismatches"]))


def main():
    with ProcessPoolExecutor(6) as pool:
        rounds = list(pool.map(a_round, ROUNDS))
    for r in rounds:
        by = {m["id"]: m["kind"] for m in r["moves"]}
        print(r["sc"], r["i"], "agent", r["agent"], "| planner", r["rule"], by[r["rule"]], "| reader", r["reader"], by[r["reader"]])
    OUT.write_text(json.dumps(rounds, indent=1), encoding="utf-8")
    print(f"{len(rounds)} rounds written to {OUT.name}")


if __name__ == "__main__":
    scan(sys.argv[2:]) if sys.argv[1:2] == ["scan"] else main()
