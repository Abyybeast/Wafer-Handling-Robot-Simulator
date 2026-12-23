"""A stronger non-AI scheduler, added on 2026-12-23 as the second baseline.

The first baseline (baseline.py) stops the tool on almost any disagreement between tracking and sensors. That makes
it easy to beat. SmartRule is what a tool engineer could write by hand once the six fault kinds are known:

  1. A wafer is unaccounted for or unidentified: ask the operator.
  2. Stuck pattern (blade tracked loaded but read empty, the chamber just picked still reads present): read the
     sensors again, correct tracking, retry the pick; after RETRIES failed retries take the chamber out of use.
  3. Any other disagreement: read the sensors up to RECHECKS more times. If a chamber sensor still disagrees, take
     that chamber out of use. If the blade still disagrees, ask the operator.
  4. No disagreement: first come, first served, as the first baseline.
  5. Nothing to move: go to the chamber that ends first and wait at its port.

It was written with the fault list and the 24 test scenarios known, so its score on them is optimistic in the same
way as the agent's. It cannot read operator notes.

Rule 6 was added after the stress test had shown what the rule did not know (docs/stress-test-plan.md, part C):
  6. The blade reads present although it was just emptied. If the chamber reads empty and its process did not start, the
     wafer never left the blade: correct tracking, place it again, and after RETRIES failed retries use another chamber.
     Otherwise the blade sensor is the suspect: read it up to BLADE_RECHECKS more times before a person is called.
FrozenSmartRule is the rule without it.
"""
from __future__ import annotations

from .baseline import FcfsBaseline

RETRIES = 2
RECHECKS = 2
BLADE_RECHECKS = 5 # a reading takes 1 s, a call to a person 120 s
OVERDUE = 5.0      # s; a chamber later than this ranks behind chambers that are still on time
SETUP = 12.0       # s; from the decision to pick a new wafer to the start of its process, rounded up


class SmartRule(FcfsBaseline):
    name = "smart_rule"
    place_rule = True          # rule 6

    def __init__(self):
        super().__init__()
        self.fails = {}        # (chamber, wafer) -> picks that left the wafer on the chuck
        self.misplaced = {}    # (chamber, wafer) -> places that left the wafer on the blade

    def decide(self, obs, actions, feedback=()):
        ids = [a["id"] for a in actions]
        ch = {c["name"]: c for c in obs["chambers"]}
        if str(obs["last_result"]).startswith("operator confirmed"):
            self.fails.clear()      # the operator freed stuck wafers, whoever made the call: old pick counts are void
            self.misplaced.clear()
        if obs["unaccounted_wafers"] or obs["unidentified_at"]:
            return self._alarm("A wafer cannot be placed by tracking: alarm.")
        mm = obs["mismatches"]
        if mm:
            d = self._mismatch(obs, mm, ch)
            if d:
                return d
            obs = dict(obs, mismatches=[])         # only a chamber that is already out of use still disagrees
        for (pm, wafer), n in self.fails.items():
            if n >= self.max_picks(pm) and ch[pm]["online"] and ch[pm]["tracked_wafer"] == wafer:
                return self._d(f"take_offline:{pm}", f"Wafer {wafer} still stuck after {n} picks: stop using {pm}.")
        held = obs["robot"]["blade_tracked_wafer"]
        for (pm, wafer), n in self.misplaced.items():
            if wafer == held and n > RETRIES and ch[pm]["online"]:
                return self._d(f"take_offline:{pm}", f"Wafer {wafer} stayed on the blade {n} times: stop using {pm}.")
        d = super().decide(obs, actions, feedback)
        if d["action"] == "wait" and any(w == held for _, w in self.misplaced):    # holding it would block every unload
            back = next(i for i in ids if i.startswith("place_ll:"))
            return self._d(back, f"No free chamber for wafer {held}: put it back.")
        if d["action"] == "wait" and obs["robot"]["blade_tracked_wafer"] is None:
            run = [c for c in ch.values() if c["process"] == "processing" and f"pick_pm:{c['name']}" in ids]
            if run:
                late = lambda c: c["expected_remaining_s"] < -OVERDUE
                c = min(run, key=lambda c: (late(c), c["expected_remaining_s"]))
                return self._d(f"pick_pm:{c['name']}", f"{c['name']} ends first: wait at its port.")
        return d

    def max_picks(self, pm):
        return RETRIES + 1

    def _alarm(self, reason):
        return self._d("ask_operator", reason)

    def _mismatch(self, obs, mm, ch):
        blade = next((m for m in mm if m["where"] == "blade"), None)
        stuck = [m for m in mm if m["where"] != "blade" and m["tracking"] is None and m["sensor"]]
        n = obs["rechecks_since_mismatch"]
        if blade and blade["tracking"] is not None and not blade["sensor"] and len(stuck) == 1 and len(mm) == 2:
            key = (stuck[0]["where"], blade["tracking"])
            if n < 1:
                return self._d("recheck", f"Pick at {key[0]} left the blade empty: read the sensors again.")
            self.fails[key] = self.fails.get(key, 0) + 1
            return self._d("resync", f"Wafer {key[1]} is still in {key[0]}: correct tracking.")
        if self.place_rule and blade and blade["tracking"] is None and blade["sensor"]:
            left = [m for m in mm if m["where"] != "blade" and m["tracking"] is not None and not m["sensor"]
                    and ch[m["where"]]["process"] == "idle"]
            if len(left) == 1 and len(mm) == 2:
                key = (left[0]["where"], left[0]["tracking"])
                if n < 1:
                    return self._d("recheck", f"{key[0]} is empty after the place: read the sensors again.")
                self.misplaced[key] = self.misplaced.get(key, 0) + 1
                return self._d("resync", f"Wafer {key[1]} is still on the blade: correct tracking.")
            if n < BLADE_RECHECKS:
                return self._d("recheck", "The blade was just emptied but reads present: read again.")
        where = ", ".join(m["where"] for m in mm)
        if n < RECHECKS:
            return self._d("recheck", f"Tracking and sensors disagree at {where}: read again.")
        if blade:
            return self._alarm(f"Blade still disagrees after {n} more readings: alarm.")
        on = [m["where"] for m in mm if ch[m["where"]]["online"]]
        if on:
            return self._d(f"take_offline:{on[0]}", f"{on[0]} sensor still disagrees after {n} more readings: stop using it.")
        return None


class FrozenSmartRule(SmartRule):
    """The rule as it was when the four new fault kinds were chosen (part B of the stress test)."""
    name = "frozen_rule"
    place_rule = False


def describe(o):
    """One order of a note in words."""
    k = o["kind"]
    if k == "avoid":
        return f"no process in {o['pm']} from t = {o['t_from']:.0f} s"
    if k == "use_again":
        return f"{o['pm']} may be used again"
    if k == "first":
        return f"{o['ll']} first"
    if k == "route":
        return f"wafer {o['wafer']} only in {o['pm']}"
    if k == "max_busy":
        return f"at most {o['n']} processes at the same time" if o["n"] < 3 else "no limit on running processes"
    if k in ("hold", "release"):
        return f"{o['ll']} on hold" if k == "hold" else f"{o['ll']} released"
    return f"one pick only in {o['pm']}" if k == "no_retry" else f"up to {o['picks']} picks in {o['pm']}"


class KeywordRule(SmartRule):
    """SmartRule plus the operator notes, read with keywords and regular expressions (note_keywords.parse_note).
    The non-AI opponent of agent version 4 on the note scenarios."""

    name = "keyword_rule"

    def __init__(self, parse=None):
        super().__init__()
        if parse is None:
            from .note_keywords import parse_note as parse
        self.parse = parse
        self.read = 0            # notes read so far
        self.avoid = {}          # chamber -> clock time from which no process may run there
        self.first = None        # load lock whose new wafers go first
        self.route = {}          # wafer -> chamber
        self.limit = {}          # chamber -> picks allowed before the chamber is taken out of use

    def decide(self, obs, actions, feedback=()):
        found = self._read_notes(obs)
        d = self._decide(obs, actions, feedback)
        return dict(d, note_reading=found) if found else d

    def _read_notes(self, obs):
        """Read the notes that are new. Returns what was found, for the log, or None if there is no new note."""
        notes = obs.get("operator_notes", [])
        found = []
        for n in notes[self.read:]:
            orders = self.parse(n["text"], n["t"])
            found.append("Found: " + ", ".join(describe(o) for o in orders) if orders else "Found no order in the note.")
            for o in orders:
                k = o["kind"]
                if k == "avoid":
                    self.avoid[o["pm"]] = o["t_from"]
                elif k == "use_again":
                    self.avoid.pop(o["pm"], None)
                elif k == "first":
                    self.first = o["ll"]
                elif k == "route":
                    self.route[o["wafer"]] = o["pm"]
                elif k == "no_retry":
                    self.limit[o["pm"]] = 1
                elif k == "keep_trying":
                    self.limit[o["pm"]] = o["picks"]
        self.read = len(notes)
        return " ".join(found) or None

    def max_picks(self, pm):
        return self.limit.get(pm, super().max_picks(pm))

    def _decide(self, obs, actions, feedback):
        if not (self.avoid or self.first or self.route) or obs["mismatches"]:
            return super().decide(obs, actions, feedback)
        t = obs["t"]
        b = obs["robot"]["blade_tracked_wafer"]
        new_on_blade = b is not None and not obs["robot"]["blade_wafer_processed"]
        lls = [l for l in obs["load_locks"] if l["new_wafers"] > 0]
        lls.sort(key=lambda l: l["name"] != self.first)
        nxt = b if new_on_blade else (self._next_wafer(lls[0], obs) if lls else None)
        chambers = []
        for c in obs["chambers"]:
            closed = c["name"] in self.avoid and t + SETUP + c["recipe_s"] > self.avoid[c["name"]]
            closed = closed or (nxt in self.route and self.route[nxt] != c["name"])
            empty = c["tracked_wafer"] is None and not c["sensor_present"]
            chambers.append(dict(c, online=False) if closed and empty else c)
        seen = dict(obs, chambers=chambers)
        d = super().decide(seen, actions, feedback)
        if d["action"].startswith("pick_ll:") and lls:
            return self._d(f"pick_ll:{lls[0]['name']}", f"Next new wafer from {lls[0]['name']}.")
        if d["action"] == "wait" and new_on_blade:         # no chamber is allowed for the wafer in hand
            back = next(a["id"] for a in actions if a["id"].startswith("place_ll:"))
            return self._d(back, f"No allowed chamber for wafer {b}: put it back.")
        return d

    @staticmethod
    def _next_wafer(ll, obs):
        half = obs["wafers"]["total"] // 2
        return (half if ll["name"] == "LL-A" else 2 * half) - ll["new_wafers"]
