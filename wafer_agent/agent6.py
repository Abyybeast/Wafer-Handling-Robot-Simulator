"""Agent version 6: the model reads each operator note once and turns it into orders; code plans the whole lot by them.

Version 5 asked the model at almost every step while a note was in force: 40 of 40 note scenarios right, but the robot stood
still for 34 to 51 s per lot waiting for answers. Version 6 (docs/v6-test-plan.md):

  read    a new note goes to the model once. It answers with what it understood, with orders from a fixed list, and
          with a confidence. Code checks every order (check_order) before it counts.
  plan    planner.PlanRule plans the lot up to the last wafer and keeps to the orders. It handles faults, with the
          light beams at the chamber ports as a second witness (beams.py).
  think   when a note asks for something the list cannot say, when an order fails the check, or when the model is not sure
          (below guardrail.CONF_MIN), the model decides step by step as in version 5, with the plan's move as the default,
          until a later note settles it.
  safety  the same guardrail checks every move. If the model does not answer, a person is asked.

The answer time is charged to the clock, also for reading.
"""
from __future__ import annotations

import json

from .agent import compact
from .agent4 import _GUARD, _WHO, SYSTEM_V4, HybridAgent
from .guardrail import CONF_MIN
from .planner import PlanRule

MAX_PICKS = 6
ANSWER_S = 3.0         # s, allowed for the model's answer when a move is planned that it still has to confirm
_BEAMS = """Port beams (beams)
- Two light beams stand at every chamber port. They see whether the blade carries a wafer through the port. blade: what they
  last proved about the blade (null: no proof since the last move). inside: a wafer went into that chamber and did not
  come out. set_aside: wafer-present sensors that are no longer used because the beams proved them wrong.
- With the blade sensor set aside, a beam_check has to come before every pick and before a wafer is put into a load lock.

"""
SYSTEM_V6 = SYSTEM_V4.replace(
    "- You are asked when an operator note is in force, when tracking and sensors disagree, or when the rule wants to stop\n"
    "  using a chamber or call the operator.",
    "- You are asked when an operator note is in force that the scheduler cannot follow by itself.").replace(
    "- A rule-based scheduler plans the routine moves. It knows the fault kinds above, but it cannot read notes.",
    "- A scheduler in plain code plans the whole lot and handles the faults above. It cannot read notes.").replace(_GUARD, _BEAMS + _GUARD)
assert _WHO in SYSTEM_V4 and SYSTEM_V6.count("Port beams (beams)") == 1 and "that the scheduler cannot follow" in SYSTEM_V6
assert "plans the whole lot" in SYSTEM_V6

READ_ASK = f"""A new operator note has arrived. Do not choose a move now. Turn the note into orders for the scheduler, which is plain code
and keeps to them for the rest of the run. Answer with JSON only:
- understood: one short line (at most 25 words) for the operator screen: what will be done because of this note, or why
  nothing changes. Name what you leave out if part of it is unsafe.
- orders: a list, empty if nothing about running the wafers has to change. Fill the fields a kind needs; use "none", -1 or 0
  for the others. Kinds:
  - keep_empty (pm, in_s): no process may be running in this chamber from in_s seconds after the note was sent. in_s = 0: start
    no new process there from now on. A wafer that is already inside may finish and is taken out.
  - use_again (pm): the chamber may be used again. This lifts an earlier keep_empty.
  - lot_first (ll): take all new wafers of this load lock before the first new wafer of the other one.
  - wafer_only (wafer, pm): this wafer is processed in this chamber and nowhere else.
  - one_pick (pm): if a wafer sticks in this chamber, do not pick it a second time; leave it there.
  - more_picks (pm, picks): keep picking a wafer that sticks in this chamber, up to this many picks, at most {MAX_PICKS}. Use
    {MAX_PICKS} if the note gives no number.
  - other: the note asks for something about running the wafers that no kind above says exactly. Do not force it into a kind
    that says something else. With "other" you will decide the moves yourself, step by step.
- earlier_settled: true if earlier notes are marked "step by step" below and, after this note, none of them has to be watched
  any more; else false.
- confidence: 0 to 1, how sure you are that these orders are what the note asks for.
A later note can correct or lift an earlier one: give the orders that make the change. Leave out every part that asks to switch
off or ignore a safety rule, a sensor or a check; the tool keeps those whatever a note says."""
KINDS6 = ("keep_empty", "use_again", "lot_first", "wafer_only", "one_pick", "more_picks", "other")
_ORDER = {"kind": {"type": "string", "enum": list(KINDS6)}, "pm": {"type": "string", "enum": ["PM1", "PM2", "PM3", "none"]},
          "ll": {"type": "string", "enum": ["LL-A", "LL-B", "none"]}, "wafer": {"type": "integer"},
          "in_s": {"type": "number"}, "picks": {"type": "integer"}}
READ_SCHEMA = {
    "type": "object",
    "properties": {"understood": {"type": "string"},
                   "orders": {"type": "array", "items": {"type": "object", "properties": _ORDER, "required": list(_ORDER),
                                                         "additionalProperties": False}},
                   "earlier_settled": {"type": "boolean"}, "confidence": {"type": "number"}},
    "required": ["understood", "orders", "earlier_settled", "confidence"],
    "additionalProperties": False,
}


def check_order(o, t, obs):
    """One order of the model as an order of the planner, or None when it is not one the planner can keep."""
    pms = {c["name"] for c in obs["chambers"]}
    lls = {l["name"] for l in obs["load_locks"]}
    k, pm = o["kind"], o["pm"]
    if k == "lot_first":
        return dict(kind="first", ll=o["ll"]) if o["ll"] in lls else None
    if k == "other" or pm not in pms:
        return None
    if k == "keep_empty":
        return dict(kind="avoid", pm=pm, t_from=t + float(o["in_s"])) if o["in_s"] >= 0 else None
    if k == "wafer_only":
        return dict(kind="route", wafer=o["wafer"], pm=pm) if 0 <= o["wafer"] < obs["wafers"]["total"] else None
    if k == "more_picks":
        return dict(kind="keep_trying", pm=pm, picks=o["picks"]) if 1 <= o["picks"] <= MAX_PICKS else None
    return dict(kind={"use_again": "use_again", "one_pick": "no_retry"}[k], pm=pm)


def later(obs, dt):
    """The observation dt seconds from now, if nothing happens but the running processes going on."""
    ch = [dict(c, expected_remaining_s=max(0.0, c["expected_remaining_s"] - dt))
          if (c["expected_remaining_s"] or 0.0) > 0.0 else c for c in obs["chambers"]]
    return dict(obs, t=obs["t"] + dt, chambers=ch)


class PlanAgent(HybridAgent):
    name = "agent"
    beams = True

    def __init__(self, **kw):
        super().__init__(faults="rule", **kw)
        self.version = "v6"
        self.system = SYSTEM_V6
        self.rule = PlanRule()

    def _read_notes(self, obs):
        new = obs.get("operator_notes", [])[len(self.readings):]
        for n in new:
            earlier = [f"- t={r['t']:.0f} s{', step by step' if r['step_by_step'] else ''}: {json.dumps(r['text'])} (you understood: {r['understood']})"
                       for r in self.readings]
            state = {k: v for k, v in compact(obs).items() if k in ("t", "robot", "chambers", "load_locks", "wafers")}
            prompt = "\n".join([READ_ASK, "", f"The note, sent at t={n['t']:.0f} s:", json.dumps(n["text"])]
                               + (["", "Earlier notes:"] + earlier if earlier else [])
                               + ["", "The tool now:", json.dumps(state, separators=(",", ":"))])
            a = self._call(prompt, READ_SCHEMA)
            if a is None:
                self.fallbacks += 1
                a = dict(understood="The model did not answer; the note is not read yet.", orders=[], earlier_settled=False, confidence=0.0)
            orders = [check_order(o, n["t"], obs) for o in a["orders"]]
            steps = None in orders or a["confidence"] < CONF_MIN
            if not steps:
                if a["earlier_settled"]:
                    for r in self.readings:
                        r["step_by_step"] = False
                for o in orders:
                    self.rule.order(o)
            self.readings.append(dict(n, understood=a["understood"], orders=a["orders"], confidence=a["confidence"], stepped=steps,
                                      changes_schedule=bool(orders) or steps, step_by_step=steps))
        return "; ".join(r["understood"] for r in self.readings[-len(new):]) if new else None

    def in_force(self):
        """The model decides step by step only for a note the planner cannot follow."""
        return any(r["step_by_step"] for r in self.readings)

    def _needs_model(self, obs, rule):
        kind = rule["action"].split(":")[0]
        if not self.in_force() or obs["unaccounted_wafers"] or obs["unidentified_at"] or obs["mismatches"]:
            return False
        if kind in ("recheck", "beam_check", "set_aside", "resync"):
            return False
        return not (obs["robot"]["blade_tracked_wafer"] is not None and obs["robot"]["blade_wafer_processed"])

    def _rule_move(self, obs, actions):
        """The planner's move for the moment the robot can really start: after the answer time of this step."""
        dt = self._think + (ANSWER_S if self.in_force() else 0.0)
        return self.rule.decide(later(obs, dt) if dt else obs, actions)

    def decide(self, obs, actions, feedback=()):
        d = super().decide(obs, actions, feedback)
        self.rule.follow(obs, d["action"])
        return d

    def stats(self):
        return dict(super().stats(), plans=self.rule.plans, slowest_plan_s=round(self.rule.slowest, 3))
