"""A scheduler that plans the whole lot, and the coded rule built on it (agent version 6 uses it as its rule).

SmartRule looks one move ahead: unload what ended first, load the first free chamber. PlanRule asks the robot's own timing
model what each order of moves would cost up to the last wafer and takes the best one it finds.

  Timing   seconds of every rotation, pick and place, from the motion planner the robot uses (wafer_sim.motion).
  search   beam search over two moves, "load wafer x into chamber y" and "unload chamber y". Every state is judged by
           finishing the lot from there with the simple rule; at every depth the WIDTH best states are kept. So a plan
           is never worse than the simple rule in the model, but it is not a proof of the best schedule.
  PlanRule faults are handled by SmartRule plus the port beams (beams.py). A plan is followed until the clock, the
           chambers in use or the orders differ from it; then a new one is made.

It uses only what a controller may see: the observation and the robot's own motion table. It also learns from what it sees:
  - a process that is late is expected to take LATE times as long again as it is late already, at least LATE_MIN. That is
    on the careful side: the robot serves the other chambers first and comes back as soon as the process is seen to end;
  - a chamber that overran twice in a row is expected to overrun again, and by more if the overrun grows.

Operator notes come in as orders (kinds in ORDERS): from the keyword reader, or from the model in agent version 6.
"""
from __future__ import annotations

import math
import time

from wafer_sim import motion, params

from .beams import check_time
from .rules import RETRIES, SmartRule

WIDTH = 12
EARLY = 0.1            # weight of the mean time a wafer comes home, next to the end of the lot (see Search)
MARGIN = 1.0           # s, a process ends at least this long before a chamber has to be empty
LATE_MIN, LATE = 5.0, 2.0         # s and factor, see above
OVERRUN = 1.0          # s, below this a process counts as on time
SAME = 0.35            # s, a plan is followed while the clock is this close to it (the observation rounds to 0.1 s)
READS = 3              # sensor readings before a sensor that the beams contradict is set aside
ORDERS = ("avoid", "use_again", "first", "route", "no_retry", "keep_trying")
INF = float("inf")


class Timing:
    def __init__(self, P=None):
        self.P = P = P or params.load()
        self.angle = {s["name"]: s["angle"] for s in P["stations"]}
        self.names = [s["name"] for s in P["stations"]]
        stroke = P["r_st"] - P["r_ret"]
        z = motion.plan_z(P, P["z_stroke"]).T
        loaded, empty = motion.plan_extend(P, stroke, True)[0].T, motion.plan_extend(P, stroke, False)[0].T
        self.pick = P["t_valve"] + empty + z + loaded       # valve, extend empty, lift, retract with the wafer
        self.place = P["t_valve"] + loaded + z + empty
        self.valve = P["t_valve"]
        self.check = check_time(P)
        self.rot = {}
        for a in self.names:
            for b in self.names:
                d = motion.wrap(self.angle[b] - self.angle[a])
                for w in (False, True):
                    self.rot[a, b, w] = 0.0 if a == b else motion.plan_rotate(P, d, w)[0].T

    def facing(self, deg):
        return min(self.names, key=lambda n: abs(motion.wrap(self.angle[n] - math.radians(deg))))


class Search:
    """One planning problem: chambers with their recipe times, the wafers left and the orders in force.

    Stations are numbers here: chambers 0 .. C-1, then the load locks. A state is
    (t, station, valve times, process ends (None: empty), load lock of the wafer inside, wafers taken per load lock,
    sum of the times wafers came home, path).

    Many plans end the lot at the same time, and some of them leave a chamber empty early on. That costs nothing until a
    fault or a note comes. So a plan is judged by the end of the lot plus EARLY times the mean time a wafer comes home."""

    def __init__(self, tm, recipe, new, usable, avoid, route, first, checks=0.0, width=WIDTH):
        self.pms, self.lls = list(recipe), list(new)
        self.C, self.width, self.checks = len(self.pms), width, checks       # checks: s per look at the blade
        st = self.pms + self.lls
        self.full = [[tm.rot[a, b, True] for b in st] for a in st]           # rotation with a wafer, and without
        self.bare = [[tm.rot[a, b, False] for b in st] for a in st]
        self.pick, self.put, self.shut = tm.pick, tm.place, tm.valve
        self.recipe = [recipe[n] for n in self.pms]
        self.usable = [usable[n] for n in self.pms]
        self.limit = [avoid.get(n, INF) - MARGIN for n in self.pms]
        self.new = [new[l] for l in self.lls]
        self.first = self.lls.index(first) if first in self.lls else None
        self.route = {w: self.pms.index(n) for w, n in route.items()}
        self.total = sum(map(len, self.new))
        self.wafers = 1

    def chambers(self, w):
        """Chambers wafer w may go into, by the orders and the chambers in use."""
        r = self.route.get(w)
        return [n for n in range(self.C) if self.usable[n] and r in (None, n)]

    def locks(self, k):
        rest = [i for i, x in enumerate(self.new) if k[i] < len(x)]
        return [self.first] if self.first in rest else rest

    def place(self, t, at, valve, n):
        """(end of the place, closing time, end of the process) for a wafer carried from `at` into chamber n, or None."""
        t = max(t + self.full[at][n], valve[n]) + self.put
        end = t + self.shut + self.recipe[n]
        return (t, t + self.shut, end) if end <= self.limit[n] else None

    def load(self, s, i, n):
        t, at, valve, ends, lots, k, home, path = s
        l = self.C + i
        mid = max(t + self.bare[at][l], valve[l]) + self.pick
        v = list(valve)
        v[l] = mid + self.shut
        a = self.place(mid, l, v, n)
        if a is None:
            return None
        v[n] = a[1]
        return (a[0], n, v, ends[:n] + [a[2]] + ends[n + 1:], lots[:n] + [i] + lots[n + 1:],
                k[:i] + (k[i] + 1,) + k[i + 1:], home, path + (("load", i, n, t, mid),))

    def unload(self, s, n):
        t, at, valve, ends, lots, k, home, path = s
        i = lots[n]
        l = self.C + i
        mid = max(t + self.bare[at][n], ends[n], valve[n]) + self.pick
        v = list(valve)
        v[n] = mid + self.shut
        out = max(mid + self.checks + self.full[n][l], v[l]) + self.put
        v[l] = out + self.shut
        return (out + self.checks, l, v, ends[:n] + [None] + ends[n + 1:], lots, k, home + out,
                path + (("unload", i, n, t, mid),))

    def rollout(self, s):
        """Finish the lot from state s with the simple rule: fill a free chamber, else unload what ends first."""
        while True:
            t, at, valve, ends, lots, k, home, path = s
            nxt = None
            free = [n for n in range(self.C) if ends[n] is None]
            if free:
                best = INF
                for i in self.locks(k):
                    go = self.chambers(self.new[i][k[i]])
                    for n in free:
                        if n in go:
                            c = self.bare[at][self.C + i] + self.full[self.C + i][n] - 1e-3 * (len(self.new[i]) - k[i])
                            if c < best:
                                x = self.load(s, i, n)
                                if x:
                                    best, nxt = c, x
            if nxt is None:
                busy = [n for n in range(self.C) if ends[n] is not None]
                if not busy:
                    return self.total - sum(k), t + EARLY * home / self.wafers, path, t
                nxt = self.unload(s, min(busy, key=lambda n: max(ends[n], t + self.bare[at][n])))
            s = nxt

    def run(self, t, at, valve, pm, blade):
        """Best plan found: (end, wafers left behind, [(kind, load lock, chamber, start, middle)]). pm: chamber -> (end,
        load lock) or None. blade: None or (wafer, load lock) for a new wafer in hand. kind is "load" or "unload"."""
        st = self.pms + self.lls
        ends = [pm[n] and pm[n][0] for n in self.pms]
        lots = [self.lls.index(pm[n][1]) if pm[n] else 0 for n in self.pms]
        s0 = (t, st.index(at), [valve.get(x, 0.0) for x in st], ends, lots, (0,) * len(self.lls), 0.0, ())
        self.wafers = max(1, self.total + sum(e is not None for e in ends) + (blade is not None))
        states = [s0]
        if blade is not None:
            states, i = [], self.lls.index(blade[1])
            for n in self.chambers(blade[0]):
                a = self.place(t, s0[1], s0[2], n) if ends[n] is None else None
                if a:
                    v = list(s0[2])
                    v[n] = a[1]
                    states.append((a[0], n, v, ends[:n] + [a[2]] + ends[n + 1:], lots[:n] + [i] + lots[n + 1:], s0[5], 0.0,
                                   (("load", i, n, t, t),)))
        best = min(map(self.rollout, states), default=None, key=lambda r: r[:2])
        while states:
            ranked, seen = [], set()
            for s in states:
                more = [self.unload(s, n) for n in range(self.C) if s[3][n] is not None]
                for i in self.locks(s[5]):
                    more += [self.load(s, i, n) for n in self.chambers(self.new[i][s[5][i]]) if s[3][n] is None]
                for x in more:
                    if x:
                        key = (x[5], x[1], round(x[0], 1), *(e and round(e, 1) for e in x[3]), *x[4])
                        if key not in seen:
                            seen.add(key)
                            r = self.rollout(x)
                            ranked.append((r[0], r[1], x[0], len(ranked), x))
                            if r[:2] < best[:2]:
                                best = r
            ranked.sort(key=lambda r: r[:4])
            states = [r[4] for r in ranked[:self.width]]
        if best is None:
            return None
        return best[3], best[0], [(kd, self.lls[i], self.pms[n], a, b) for kd, i, n, a, b in best[2]]


class PlanRule(SmartRule):
    """SmartRule with the port beams and the look-ahead plan. parse: a note reader that returns orders, or None."""
    name = "plan_rule"
    search = Search               # agent version 7 plans with more orders (planner7.py)

    def __init__(self, parse=None, beams=True, plan=True, width=WIDTH):
        super().__init__()
        self.beams, self.plan, self.width, self.parse = beams, plan, width, parse
        self.tm = Timing()
        self.avoid, self.route, self.limit, self.first = {}, {}, {}, None      # orders in force
        self.read = 0
        self.valve = {}               # station -> time its valve is closed again
        self.last = None              # station of the last handover
        self.went = {}                # chamber -> earliest time the pick there could begin
        self.path, self.basis = [], None
        self.seen = {}                # chamber -> (wafer, end by recipe, last time seen processing)
        self.over = {}                # chamber -> overruns (s) of its finished processes
        self.move, self.end = None, 0.0
        self.plans, self.slowest = 0, 0.0

    # -- orders --------------------------------------------------------------------------------------------------
    def order(self, o):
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
        else:
            raise ValueError(f"unknown order {k!r}")
        self.path = []

    def max_picks(self, pm):
        return self.limit.get(pm, super().max_picks(pm))

    def _read_notes(self, obs):
        if self.parse is None:
            return None
        from .rules import describe
        notes, found = obs.get("operator_notes", []), []
        for n in notes[self.read:]:
            orders = self.parse(n["text"], n["t"])
            found.append("Found: " + ", ".join(describe(o) for o in orders) if orders else "Found no order in the note.")
            for o in orders:
                self.order(o)
        self.read = len(notes)
        return " ".join(found) or None

    # -- what the tool shows over time -----------------------------------------------------------------------------
    def _watch(self, obs):
        """Closing times of the valves, and how long each process really took."""
        t = obs["t"]
        if self.last:
            self.valve[self.last] = t + self.tm.valve
            self.last = None
        for c in obs["chambers"]:
            n = c["name"]
            old = self.seen.get(n)
            if c["process"] == "processing" and c["expected_remaining_s"] is not None:
                self.seen[n] = (c["tracked_wafer"], t + c["expected_remaining_s"], t)
            elif old:
                wafer, due, last = old
                del self.seen[n]
                start = t - self.tm.pick
                if c["process"] != "complete" and start > self.went.get(n, INF) + SAME:
                    late = start - due                      # the robot stood at the port until the process ended
                else:
                    late = last - due                       # at least this much: it was still running then
                self.over.setdefault(n, []).append(late if late > OVERRUN else 0.0)

    def extra(self, n):
        """Seconds the next process in chamber n is expected to overrun its recipe."""
        o = self.over.get(n, [])[-2:]
        if len(o) < 2 or min(o) <= OVERRUN:
            return 0.0
        return o[1] + max(0.0, o[1] - o[0]) if o[1] <= 3.0 * o[0] else o[0]       # one very late run is no trend

    def slower(self):
        """Chambers that get slower with every wafer: due for a look before they fail."""
        return [n for n, o in self.over.items() if len(o) >= 2 and o[-1] > o[-2] + OVERRUN and o[-2] > OVERRUN]

    # -- faults, with the beams as a witness -------------------------------------------------------------------------
    def _mismatch(self, obs, mm, ch):
        d = self._settle(obs, mm, ch)
        self._fault = d is not None
        return d

    def _settle(self, obs, mm, ch):
        bm = obs.get("beams")
        if not bm:
            return super()._mismatch(obs, mm, ch)
        n = obs["rechecks_since_mismatch"]
        ids = self._ids
        blade = next((m for m in mm if m["where"] == "blade"), None)
        for m in mm:                                       # the beams prove a sensor wrong: read on, then set it aside
            if f"set_aside:{m['where']}" in ids:
                what = "The blade sensor" if m["where"] == "blade" else f"The {m['where']} sensor"
                if n < READS:
                    return self._d("recheck", f"{what} and the port beams disagree: read again.")
                return self._d(f"set_aside:{m['where']}", f"{what} is wrong {n + 1} times, the port beams prove it: go on without it.")
        if blade and bm["blade"] is None and "blade" not in bm["set_aside"]:       # only the blade sensor speaks
            other = [m for m in mm if m["where"] != "blade" and (m["tracking"] is None) == (blade["tracking"] is not None)
                     and m["sensor"] != blade["sensor"]]           # a chamber sensor tells the same story: stuck, or never placed
            if not (len(other) == 1 and len(mm) == 2):
                if n < 1:
                    return self._d("recheck", "Tracking and the blade sensor disagree: read again.")
                d = self._look(obs, "Is there a wafer on the blade? Look with the port beams.")
                if d:
                    return d
        if blade and blade["tracking"] is not None and not blade["sensor"] and bm["blade"] is False and len(mm) == 1:
            return self._alarm(f"Wafer {blade['tracking']} is not on the blade, by the sensor and by the beams: alarm.")
        return super()._mismatch(obs, mm, ch)

    def _look(self, obs, reason, then=None):
        """A beam check at the port that costs the least time; wait if every chamber is processing."""
        ports = sorted(i.split(":")[1] for i in self._ids if i.startswith("beam_check:"))     # sorted: equal costs, same choice every run
        at = self.tm.facing(obs["robot"]["facing_deg"])
        if ports:
            cost = lambda p: self.tm.rot[at, p, True] + (self.tm.rot[p, then, False] if then else 0.0)
            return self._d(f"beam_check:{min(ports, key=cost)}", reason)
        if any(c["process"] == "processing" and c["name"] not in obs["beams"]["dead_ports"] for c in obs["chambers"]):
            return self._d("wait", "Every port is behind a running process: wait to look at the blade.")
        return None

    # -- one step ------------------------------------------------------------------------------------------------
    def decide(self, obs, actions, feedback=()):
        self._ids = ids = {a["id"] for a in actions}
        self._fault = False
        found = self._read_notes(obs)
        self._watch(obs)
        d = super().decide(obs, actions, feedback)
        kind = d["action"].split(":")[0]
        if self._fault:
            self.path = []
        elif kind in ("pick_ll", "pick_pm", "place_pm", "place_ll", "wait"):
            if self.plan and kind != "place_ll" or self._keep(obs):
                d = self._planned(obs, ids, d)
            d = self._prove(obs, d)
        else:
            self.path = []
        self.move = d["action"]
        self.follow(obs, d["action"])
        return dict(d, note_reading=found) if found else d

    def follow(self, obs, action):
        """The move that is really made. When another controller chose a different one, the plan no longer fits."""
        if action != self.move:
            self.path = []
        kind, _, arg = action.partition(":")
        self.last = arg if kind in ("pick_ll", "pick_pm", "place_pm", "place_ll", "beam_check") else None
        if kind == "pick_pm":
            at = self.tm.facing(obs["robot"]["facing_deg"])
            self.went[arg] = max(obs["t"] + self.tm.rot[at, arg, False], self.valve.get(arg, 0.0))

    def _keep(self, obs):
        """True when SmartRule would put an unprocessed wafer back, but the plan may know a chamber for it."""
        rb = obs["robot"]
        return self.plan and rb["blade_tracked_wafer"] is not None and not rb["blade_wafer_processed"]

    def _prove(self, obs, d):
        """With the blade sensor set aside, look at the blade with the beams before a move that needs to know."""
        bm = obs.get("beams")
        kind, _, arg = d["action"].partition(":")
        if not bm or "blade" not in bm["set_aside"] or bm["blade"] is not None or kind not in ("pick_ll", "pick_pm", "place_ll"):
            return d
        return self._look(obs, "The blade sensor is out of use: look at the blade with the port beams.", arg) or \
            self._alarm("The blade sensor is out of use and no port beams are left to look with: alarm.")

    def _planned(self, obs, ids, base):
        t, rb = obs["t"], obs["robot"]
        ch = {c["name"]: c for c in obs["chambers"]}
        w = rb["blade_tracked_wafer"]
        half = obs["wafers"]["total"] // 2
        lls = [l["name"] for l in obs["load_locks"]]
        lot = lambda wafer: lls[0] if wafer < half else lls[1]
        usable = {n: c["online"] and (c["tracked_wafer"] is not None or c["sensor_present"] is False) for n, c in ch.items()}
        late = [n for n, c in ch.items() if c["process"] == "processing" and c["expected_remaining_s"] + self.extra(n) < -OVERRUN]
        basis = (tuple(usable.items()), tuple(late), len(obs.get("beams", {}).get("set_aside", ())))
        if basis != self.basis:
            self.path, self.basis = [], basis
        step = self.path[0] if self.path else None
        due = step and (step[3] if w is None else step[4])
        if not step or abs(due - t) > SAME or (w is not None and step[0] != "load"):
            step = self._replan(obs, ch, usable, lot, w, lls, half)
        if step is None:
            if w is not None:
                back = next(i for i in ids if i.startswith("place_ll:"))
                return self._d(back, f"No allowed chamber for wafer {w}: put it back.")
            full = [c for c in ch.values() if c["online"] and f"pick_pm:{c['name']}" in ids]
            if full:
                c = min(full, key=lambda c: c["expected_remaining_s"] or 0.0)
                return self._d(f"pick_pm:{c['name']}", f"Nothing may be loaded now: unload {c['name']}.")
            return self._d("wait", "The orders in force allow no move now.")
        kind, ll, n, _, _ = step
        end = f"lot ends at about {self.end:.0f} s"
        if kind == "load" and w is None:
            a, why = f"pick_ll:{ll}", f"Next wafer from {ll} for {n}; {end}."
        elif kind == "load":
            a, why = f"place_pm:{n}", f"{n} is the best chamber for wafer {w}; {end}."
            self.path.pop(0)
        else:
            a, why = f"pick_pm:{n}", f"Unload {n} next; {end}."
            self.path.pop(0)
        if a not in ids:
            self.path = []
            return base
        slow = [x for x in self.slower() if x == n]
        return self._d(a, why + (f" {n} gets slower with every wafer: have it checked." if slow else ""))

    def _replan(self, obs, ch, usable, lot, w, lls, half):
        t0, t = time.perf_counter(), obs["t"]
        new = {}
        for i, l in enumerate(obs["load_locks"]):
            last = half * (i + 1)
            new[l["name"]] = list(range(last - l["new_wafers"], last))
        pm = {}
        for n, c in ch.items():
            pm[n] = None
            if c["tracked_wafer"] is not None and c["online"]:
                left = c["expected_remaining_s"] or 0.0
                if c["process"] == "processing":
                    left += self.extra(n)
                    if left < 0:
                        left = max(LATE_MIN, -LATE * left)
                pm[n] = (t + max(left, 0.0), lot(c["tracked_wafer"]))
        s = self.search(self.tm, {n: c["recipe_s"] + self.extra(n) for n, c in ch.items()}, new, usable, self.avoid, self.route,
                        self.first, self.tm.check + 1.0 if "blade" in obs.get("beams", {}).get("set_aside", ()) else 0.0, self.width)
        r = s.run(t, self.tm.facing(obs["robot"]["facing_deg"]), dict(self.valve), pm, None if w is None else (w, lot(w)))
        self.plans += 1
        self.slowest = max(self.slowest, time.perf_counter() - t0)
        self.end, _, self.path = r if r else (t, 0, [])
        return self.path[0] if self.path else None
