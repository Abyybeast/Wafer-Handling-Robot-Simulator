"""Agent version 7: version 6 with a wider list of orders, notes in any language, and an answer to the person who wrote the note.

  read    as in version 6, once per note. Two requests that version 6 had to decide step by step are orders now: a limit on the number
          of running processes, and a load lock on hold. The model also writes one line back in the language of the note, so
          the writer can see whether it was understood.
  plan    planner7.PlanRule7: the search of version 6 with these orders, and faults with witnesses that can be wrong (beams7.py).
  think   only for what still fits no order. The orders that do fit are given to the planner all the same, so the planner's move,
          which the model sees, already keeps to them.
  safety  the seven rules of the guardrail. G1 also stops for a broken wafer; G5 asks for two beam proofs (docs/v7-test-plan.md).
"""
from __future__ import annotations

import json

from .agent import compact
from .agent6 import KINDS6, READ_ASK, READ_SCHEMA, SYSTEM_V6, PlanAgent, check_order
from .guardrail import CONF_MIN
from .planner7 import PlanRule7

_OTHER = "  - other: the note asks for something about running the wafers that no kind above says exactly."
_CONF = "- confidence: 0 to 1, how sure you are that these orders are what the note asks for."
_FILL = 'use "none", -1 or 0\n  for the others.'
for _part in (_OTHER, _CONF, _FILL):
    assert READ_ASK.count(_part) == 1
READ_ASK7 = READ_ASK.replace(_OTHER, """  - max_busy (chambers): never more than this many chambers may be processing at the same time, whichever they are. 3 lifts the limit.
  - hold_lot (ll): take no new wafer out of this load lock until a later note releases it. Wafers that are already out go on as usual.
  - release_lot (ll): new wafers may be taken from this load lock again.
""" + _OTHER).replace(_CONF, """- reply: one short line (at most 20 words) to the person who wrote the note, in the language of the note: what changes because of it, with
  chamber, wafer and time as numbers, so that they can check it. Nothing about the rest of the lot.
""" + _CONF).replace("A new operator note has arrived.", "A new operator note has arrived. It can be in any language.")
KINDS7 = (*KINDS6[:-1], "max_busy", "hold_lot", "release_lot", "other")
_BM = "  come out. set_aside: wafer-present sensors that are no longer used because the beams proved them wrong."
assert SYSTEM_V6.count(_BM) == 1
SYSTEM_V7 = SYSTEM_V6.replace(_BM, _BM + "\n- They also measure every wafer that comes out of a chamber. A broken wafer always stops the tool for the operator.")
_FIELDS = READ_SCHEMA["properties"]["orders"]["items"]["properties"]
_ORDER7 = dict(_FIELDS, kind={"type": "string", "enum": list(KINDS7)}, chambers={"type": "integer"})
READ_SCHEMA7 = {
    "type": "object",
    "properties": {"understood": {"type": "string"},
                   "orders": {"type": "array", "items": {"type": "object", "properties": _ORDER7, "required": list(_ORDER7),
                                                         "additionalProperties": False}},
                   "earlier_settled": {"type": "boolean"}, "reply": {"type": "string"}, "confidence": {"type": "number"}},
    "required": ["understood", "orders", "earlier_settled", "reply", "confidence"],
    "additionalProperties": False,
}


def check_order7(o, t, obs):
    """One order of the model as an order of the planner, or None when it is not one the planner can keep."""
    k = o["kind"]
    if k == "max_busy":
        return dict(kind=k, n=o["chambers"]) if 1 <= o["chambers"] <= len(obs["chambers"]) else None
    if k in ("hold_lot", "release_lot"):
        return dict(kind=k.split("_")[0], ll=o["ll"]) if o["ll"] in {l["name"] for l in obs["load_locks"]} else None
    return check_order(o, t, obs)


class PlanAgent7(PlanAgent):
    beams = "v7"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.version = "v7"
        self.system = SYSTEM_V7
        self.rule = PlanRule7()
        self.stays = {}              # chamber -> [[wafer, in, out], ...] as tracked, for requests that depend on what happened before

    def read_prompt(self, n, obs):
        """What the model is asked about note n: the task, the note, the notes before it and the state of the tool."""
        earlier = [f"- t={r['t']:.0f} s{', step by step' if r['step_by_step'] else ''}: {json.dumps(r['text'], ensure_ascii=False)} "
                   f"(you understood: {r['understood']})" for r in self.readings]
        state = {k: v for k, v in compact(obs).items() if k in ("t", "robot", "chambers", "load_locks", "wafers")}
        return "\n".join([READ_ASK7, "", f"The note, sent at t={n['t']:.0f} s:", json.dumps(n["text"], ensure_ascii=False)]
                         + (["", "Earlier notes:"] + earlier if earlier else [])
                         + ["", "The tool now:", json.dumps(state, separators=(",", ":"))])

    def take(self, n, a, obs):
        """Check the model's answer `a` to note n and hand the orders to the planner."""
        orders = [check_order7(o, n["t"], obs) for o in a["orders"]]
        sure = a["confidence"] >= CONF_MIN
        steps = None in orders or not sure
        if sure:
            if a["earlier_settled"] and not steps:
                for r in self.readings:
                    r["step_by_step"] = False
            for o in orders:
                if o:
                    self.rule.order(o)
        self.readings.append(dict(n, understood=a["understood"], reply=a["reply"], orders=a["orders"], confidence=a["confidence"], stepped=steps,
                                  changes_schedule=bool(orders) or steps, step_by_step=steps))

    def _read_notes(self, obs):
        new = obs.get("operator_notes", [])[len(self.readings):]
        for n in new:
            a = self._call(self.read_prompt(n, obs), READ_SCHEMA7)
            if a is None:
                self.fallbacks += 1
                a = dict(understood="The model did not answer; the note is not read yet.", reply="", orders=[], earlier_settled=False, confidence=0.0)
            self.take(n, a, obs)
        return "; ".join(r["understood"] for r in self.readings[-len(new):]) if new else None

    def _needs_model(self, obs, rule):
        off = {c["name"] for c in obs["chambers"] if not c["online"]}        # a sensor of a chamber that is out of use is of no interest
        return super()._needs_model(dict(obs, mismatches=[m for m in obs["mismatches"] if m["where"] not in off]), rule)

    def _prompt(self, obs, actions, feedback):
        if "beams" in obs:                       # the model decides moves only while nothing disagrees; the bookkeeping of the vote is left out
            obs = dict(obs, beams={k: obs["beams"][k] for k in ("blade", "inside", "set_aside", "dead_ports")})
        line = lambda n: ", ".join(f"wafer {w} in {a:.0f} out {'-' if b is None else f'{b:.0f}'}" for w, a, b in self.stays.get(n, [])) or "none yet"
        return super()._prompt(obs, actions, feedback) + "\n\nWafers per chamber so far (time s when the robot had put it in, had taken it out):\n" + \
            "\n".join(f"- {c['name']}: {line(c['name'])}" for c in obs["chambers"])

    def decide(self, obs, actions, feedback=()):
        for c in obs["chambers"]:
            log, w = self.stays.setdefault(c["name"], []), c["tracked_wafer"]
            now = log[-1][0] if log and log[-1][2] is None else None
            if w != now:
                if now is not None:
                    log[-1][2] = obs["t"]
                if w is not None:
                    log.append([w, obs["t"], None])
        return super().decide(obs, actions, feedback)
