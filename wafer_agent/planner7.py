"""The planner of agent version 7: the same search as version 6 with two more orders, and a careful way to deal with witnesses
that can all be wrong now and then.

  orders   max_busy (never more than n processes at a time) and hold / release (no new wafer from a load lock for now). The search
           plans with them, so the model does not have to decide step by step for such a note.
  faults   sensors of chambers that are out of use no longer confuse the diagnosis of the others. No witness is trusted alone: a beam
           reading that contradicts a sensor is checked with a second look, at another port when there is one, and so is a pair of
           sensors that contradicts the beams.

Tried and left out: learning the real speed of the robot from the clock. On 300 practice runs with a robot up to 25 % off its data
sheet it gave 104.85 instead of 104.89 wafers per hour. The plan is made again after nearly every move, so a wrong table costs little.
"""
from __future__ import annotations

from .planner import READS, PlanRule, Search
from .rules import SmartRule

LOOKS = 6              # looks at the blade in a row before a person is called: the beams keep contradicting each other
HOLD_MAX = 20.0        # s, a wafer waits on the blade at most this long for a process to end; otherwise it goes back
ORDERS7 = ("max_busy", "hold", "release")


class Search7(Search):
    """Search with a limit on the number of running processes and load locks on hold."""

    def __init__(self, *a, busy=None, held=(), **kw):
        super().__init__(*a, **kw)
        self.busy = busy
        self.held = {self.lls.index(l) for l in held}
        self.total -= sum(len(x) for i, x in enumerate(self.new) if i in self.held)

    def locks(self, k):
        rest = [i for i, x in enumerate(self.new) if k[i] < len(x) and i not in self.held]
        return [self.first] if self.first in rest else rest

    def load(self, s, i, n):
        """As before, but only when fewer than `busy` other processes are still running once the wafer is on the blade."""
        x = super().load(s, i, n)
        if x and self.busy is not None and sum(e is not None and e > x[7][-1][4] for m, e in enumerate(s[3]) if m != n) >= self.busy:
            return None
        return x


class PlanRule7(PlanRule):
    name = "plan_rule7"

    def __init__(self, parse=None, **kw):
        super().__init__(parse=parse, **kw)
        self.beams = "v7" if self.beams else False
        self.busy, self.held = None, set()
        self.again = set()             # chambers that got their second chance

    # -- orders --------------------------------------------------------------------------------------------------
    def order(self, o):
        k = o["kind"]
        if k == "max_busy":
            self.busy = o["n"] if o["n"] < 3 else None
        elif k == "hold":
            self.held.add(o["ll"])
        elif k == "release":
            self.held.discard(o["ll"])
        else:
            return super().order(o)
        self.path = []

    def search(self, *a):
        return Search7(*a, busy=self.busy, held=self.held)

    def _planned(self, obs, ids, base):
        w = obs["robot"]["blade_tracked_wafer"]
        if self.busy is not None and w is not None and not obs["robot"]["blade_wafer_processed"]:
            left = [c["expected_remaining_s"] for c in obs["chambers"] if c["process"] == "processing"]
            if len(left) >= self.busy:
                self.path = []
                if min(left) < HOLD_MAX:
                    return self._d("wait", f"{len(left)} processes are running and no more are allowed: wait with wafer {w} until one ends.")
                back = next(i for i in ids if i.startswith("place_ll:"))
                return self._d(back, f"{len(left)} processes are running and no more are allowed: put wafer {w} back.")
        d = super()._planned(obs, ids, base)
        kind, _, arg = d["action"].partition(":")
        if kind == "wait" and w is None and all(c["process"] == "idle" or not c["online"] for c in obs["chambers"]):
            for c in obs["chambers"]:                      # nothing runs and nothing may move: is a chamber out of use fit again?
                n = c["name"]
                if not c["online"] and n not in self.again and c["tracked_wafer"] is None and not c["sensor_present"] and self._wanted(obs, n):
                    self.again.add(n)
                    self.path = []
                    return self._d(f"bring_online:{n}", f"The orders leave only {n}, it is empty and its sensor agrees again: use it once more.")
        if kind == "pick_ll" and arg in self.held:
            return self._d("wait", f"{arg} is on hold: wait.")
        return d

    def _wanted(self, obs, n):
        """True when the orders in force allow a move once chamber n may be used again: the search finds a plan with it."""
        ch = {c["name"]: c for c in obs["chambers"]}
        half = obs["wafers"]["total"] // 2
        lls = [l["name"] for l in obs["load_locks"]]
        usable = {m: c["online"] and c["tracked_wafer"] is None and not c["sensor_present"] or m == n for m, c in ch.items()}
        return self._replan(obs, ch, usable, lambda wafer: lls[0] if wafer < half else lls[1], None, lls, half) is not None

    # -- faults --------------------------------------------------------------------------------------------------
    def decide(self, obs, actions, feedback=()):
        bm = obs.get("beams")
        if bm and bm.get("damaged"):
            self._watch(obs)
            return self._alarm(f"The wafer from {bm['damaged']} has the wrong shape at the port sensors: it is broken. Alarm.")
        return super().decide(obs, actions, feedback)

    def _settle(self, obs, mm, ch):
        bm = obs.get("beams")
        if not bm:
            return super()._settle(obs, mm, ch)
        mm = [m for m in mm if m["where"] == "blade" or ch[m["where"]]["online"]]      # out of use: no longer of interest
        if not mm:
            return None
        n = obs["rechecks_since_mismatch"]
        blade = next((m for m in mm if m["where"] == "blade"), None)
        aside = "blade" in bm["set_aside"]
        for m in mm:                                       # the beams contradict a sensor
            if f"set_aside:{m['where']}" not in self._ids:
                continue
            what = "The blade sensor" if m["where"] == "blade" else f"The {m['where']} sensor"
            if n < 1:
                return self._d("recheck", f"{what} and the port beams disagree: read again.")
            if m["where"] not in bm["confirmed"]:
                d = self._again(obs, n, f"{what} and the port beams disagree: look a second time.")
                if d:
                    return d
            elif n < READS:
                return self._d("recheck", f"{what} and the port beams disagree: read again.")
            else:
                return self._d(f"set_aside:{m['where']}", f"{what} is wrong {n + 1} times, two beam readings prove it: go on without it.")
        if blade:
            twin = [m for m in mm if m["where"] != "blade" and (m["tracking"] is None) == (blade["tracking"] is not None)
                    and m["sensor"] != blade["sensor"]]       # a chamber sensor tells the same story: stuck, or never placed
            if n < 1:
                return self._d("recheck", "Tracking and the blade sensor disagree: read again.")
            pair = len(twin) == 1 and len(mm) == 2
            if pair and bm["blade"] is None and bm["out"] == twin[0]["where"]:      # both sensors against the beams: a third look
                return self._again(obs, n, f"Both sensors say that the wafer stayed in {bm['out']}, the beams saw it come out: look.") or \
                    self._alarm("The sensors and the beams contradict each other and no beams are left to look with: alarm.")
            if not pair and (bm["blade"] is None or aside and "blade" not in bm["confirmed"]):
                d = self._again(obs, n, "Is there a wafer on the blade? Look with the port beams.")
                if d:
                    return d
            if blade["tracking"] is not None and bm["blade"] is False and not blade["sensor"] and len(mm) == 1:
                return self._alarm(f"Wafer {blade['tracking']} is not on the blade, by the sensor and by the beams: alarm.")
        return SmartRule._mismatch(self, obs, mm, ch)

    def _again(self, obs, n, reason):
        """Another look at the blade, at another port than the last one when there is a choice; None after LOOKS readings."""
        if n > LOOKS:
            return None
        last = f"beam_check:{obs['beams']['last_port']}"
        ids = self._ids
        if any(i.startswith("beam_check:") and i != last for i in ids):
            self._ids = ids - {last}
        d = self._look(obs, reason)
        self._ids = ids
        return d
