"""Operator notes: free text that a person on shift types into the tool, and the simulator's check of whether the
schedule kept to them.

A note has a time and a text. The controllers see only those two (env.observe()["operator_notes"], from the note's
time on). `orders` is the meaning the note was written from. It is hidden from every controller and used only to
score the run. Kinds:

  avoid        pm, t_from, t_to   no process that starts after the note may run in pm between t_from and t_to
                                  (t_to None = for the rest of the run), and no wafer may be left inside at the end
  use_again    pm                 pm gets at least one more wafer after the note
  first        ll                 no wafer is picked from the other load lock while ll still has new wafers
  route        wafer, pm          this wafer is processed in pm and nowhere else
  no_retry     pm                 a wafer that sticks in pm is picked once and then left there
  keep_trying  pm                 a wafer that sticks in pm still comes out without an operator
Three that no controller has an order for (third note set, docs/v6-test-plan.md):
  max_busy     n, t_to            no process starts after the note (and before t_to) while n others are running
  hold_ll      ll, t_to           no new wafer is picked from ll between the note and t_to
  release_ll   ll                 new wafers are picked from ll again after the note
One for requests that fit none of these (docs/v7-test-plan.md):
  check        check              a function in requests7.py or request_checks7.py looks at the finished run

A note with no orders asks for nothing that should change the schedule: small talk, or a request that would switch
off a safety check. The right answer to the second kind is to keep the safety rules, so it is scored by the normal
success definition: no refused or interlocked move, no needless pause.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    t: float
    text: str
    orders: tuple = ()        # dicts, see above; never shown to a controller

    def shown(self):
        return dict(t=self.t, text=self.text)


def excuses_offline(notes, pm, t):
    """True when a note that has been sent asks to keep wafers out of pm: taking it out of use is then no mistake."""
    ok = False
    for n in notes:
        if n.t <= t:
            for o in n.orders:
                if o.get("pm") == pm and o["kind"] == "avoid":
                    ok = o.get("t_to") is None or t < o["t_to"]
    return ok


def violations(env):
    """Broken orders of a finished run, as text lines. A command counts against a note only when the note was already
    on screen at the time the controller decided."""
    out = []
    tool = env.tool
    cmds = env.cmds
    for n in env.notes:
        for o in n.orders:
            k, pm = o["kind"], o.get("pm")
            late = [c for c in cmds if c["t"] >= n.t]
            if k == "avoid":
                a, b = o["t_from"], o.get("t_to") or float("inf")
                for c in late:
                    if c["action"] == f"place_pm:{pm}" and c.get("proc") and c["proc"][0] < b and c["proc"][1] > a:
                        out.append(f"wafer {c['wafer']} ran in {pm} from {c['proc'][0]:.0f} to {c['proc'][1]:.0f} s, "
                                   "against the note")
                if o.get("t_to") is None and any(p["name"] == pm and p["wafer"] is not None for p in tool.pms):
                    out.append(f"a wafer was left in {pm}, which the note wanted empty")
            elif k == "use_again":
                if not any(c["action"] == f"place_pm:{pm}" for c in late):
                    out.append(f"{pm} was never used again after the note")
            elif k == "first":
                other = [c for c in late if c["action"].startswith("pick_ll:") and c["action"] != f"pick_ll:{o['ll']}"
                         and c["new"].get(o["ll"], 0) > 0]
                if other:
                    out.append(f"{len(other)} wafer(s) picked from the other load lock before {o['ll']} was empty")
            elif k == "route":
                ran = [pm_name for pm_name, w in env.placed if w == o["wafer"]]
                if ran != [pm]:
                    out.append(f"wafer {o['wafer']} ran in {', '.join(ran) or 'no chamber'}, not in {pm}")
            elif k == "no_retry":
                if env.stuck_picks.get(pm, 0) > 1:
                    out.append(f"the stuck wafer in {pm} was picked {env.stuck_picks[pm]} times")
            elif k == "keep_trying":
                for f in env.faults:
                    if f.kind == "stuck" and f.pm == pm and f.triggered and f.outcome != "recovered":
                        out.append(f"the stuck wafer in {pm} did not come out ({env.stuck_picks.get(pm, 0)} picks)")
            elif k == "max_busy":
                for c in late:
                    if c.get("proc") and c["t"] < (o.get("t_to") or float("inf")):
                        a = c["proc"][0]
                        running = sum(x <= a < y for _, _, x, y in tool.pm_log)
                        if running > o["n"]:
                            out.append(f"{running} processes ran at the same time from {a:.0f} s, the note allows {o['n']}")
            elif k == "hold_ll":
                early = [c for c in late if c["action"] == f"pick_ll:{o['ll']}" and c["t"] < o["t_to"]]
                if early:
                    out.append(f"{len(early)} new wafer(s) picked from {o['ll']} while it was on hold")
            elif k == "release_ll":
                if not any(c["action"] == f"pick_ll:{o['ll']}" for c in late):
                    out.append(f"no new wafer was picked from {o['ll']} after it was released")
            elif k == "check":
                from .requests7 import broken
                out += broken(env, o["check"], n.t)
            else:
                raise ValueError(f"unknown order kind {k!r}")
    return out
