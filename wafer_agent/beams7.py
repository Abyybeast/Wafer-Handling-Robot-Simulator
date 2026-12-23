"""The port beams of agent version 7: a witness that can be wrong now and then, and that also measures the wafer.

Version 6 took every beam reading as true. Version 7 weighs the witnesses:

  vote       when both sensors and tracking agree and only the beams tell another story, the beams of that port are the odd one out and
             are not used any more. When both sensors contradict tracking and the beams, a further look decides (out, guardrail rule G5)
  confirmed  a wafer-present sensor may be set aside only after two separate beam proofs (guardrail rule G5): two looks at the
             blade, or for a chamber the wafer going in and a blade that is empty afterwards
  damaged    every wafer that comes out of a chamber passes the two beams. They give its front and back edge at two lines, four
             points of the rim. For a whole wafer of radius R_w they fit one circle (misfit). If they do not, the wafer is broken and a
             person has to come (rule G1).

What the shape check can see (seen_break): the two lines y = +/- s_sens cross the rim at four points, 42 degrees to each side of the
direction of travel. A straight break is seen when it takes away one of the four. That is every break that takes off more than
11 % of the wafer; a smaller chip can lie between the points and is then missed.
"""
from __future__ import annotations

import math

from .beams import Beams

MISFIT_MAX = 0.001        # m, design choice: the centring accuracy of the beams is about 0.05 mm (tau_s times the speed of the blade)
BLADE_READS = 2           # further readings of an empty blade that count as the second proof for a wafer in the chamber


def edges(P, d, deg):
    """x of the front and the back edge (m, from the wafer centre) at the two beam lines; None where a beam sees nothing.
    The wafer keeps the part with x cos(deg) + y sin(deg) <= d."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    out = []
    for y in (P["s_sens"], -P["s_sens"]):
        h = math.sqrt(P["R_w"] ** 2 - y * y)
        lo, hi = -h, h
        if abs(c) > 1e-9:
            x = (d - y * s) / c
            lo, hi = (lo, min(hi, x)) if c > 0 else (max(lo, x), hi)
        elif y * s > d:
            hi = lo
        out.append((hi, lo) if hi > lo else None)
    return out


def misfit(P, e):
    """How badly four edge points fit a whole wafer (m): the two mid points must agree and the circle must have radius R_w."""
    if None in e:
        return math.inf
    (f1, b1), (f2, b2) = e
    s, h1, h2 = P["s_sens"], (f1 - b1) / 2, (f2 - b2) / 2
    y = (h1 * h1 - h2 * h2) / (4 * s)                   # centre offset across the travel, from both half chords
    return max(abs((f1 + b1) - (f2 + b2)) / 2, abs(math.hypot(h1, s - y) - P["R_w"]))


def seen_break(P, share, deg):
    """True when the beams notice a wafer that broke at `share` of its radius from the centre, in direction deg."""
    return misfit(P, edges(P, share * P["R_w"], deg)) > MISFIT_MAX


class Beams7(Beams):
    def __init__(self, env):
        super().__init__(env)
        self.looks = 0              # beam readings in a row that say the same about the blade, since the last move
        self.damaged = None         # chamber from which a wafer came out in the wrong shape
        self.last = None            # chamber of the last place
        self.out = None             # chamber from which the beams saw a wafer come out in the last move
        self.port = None            # port of the last beam reading of the blade

    def _fail(self, name):
        super()._fail(name)
        self.looks = 0

    # -- readings ------------------------------------------------------------------------------------------------
    def placed(self, name, carried, came_back):
        super().placed(name, carried, came_back)
        self.looks, self.last, self.out, self.port = int(self.blade is not None), name, None, name

    def picked(self, name, came_out):
        super().picked(name, came_out)
        self.looks, self.last, self.port = int(self.blade is not None), None, name
        self.out = name if name not in self.dead and self.inside[name] is False else None

    def shape(self, name, broken):
        """The rim points of a wafer that came out. Without working beams at that port nothing is measured."""
        if broken and name not in self.dead and self.inside[name] is False:
            self.damaged = name

    def moved_at_load_lock(self):
        super().moved_at_load_lock()
        self.looks, self.last, self.out = 0, None, None

    def check(self, name, loaded):
        before = self.blade
        super().check(name, loaded)
        self.looks = 0 if self.blade is None else self.looks + 1 if before in (None, self.blade) else 1
        if self.blade and self.out:                 # seen coming out and seen on the blade: two proofs
            self.looks = max(self.looks, 2)
        self.port = name
        if self.blade and self.last:                # a wafer that is still on the blade never went into the chamber
            self.inside[self.last] = None

    def after_read(self, kind, name, sens):
        super().after_read(kind, name, sens)
        blade = None if "blade" in self.aside else sens["blade"]
        if kind == "place_pm" and self.blade and blade is False and sens[name] and name not in self.aside:
            self._fail(name)                        # both sensors and tracking say that the wafer is in the chamber
        if kind == "pick_pm" and self.blade is False and blade is None and not sens[name] and name not in self.aside:
            self._fail(name)                        # the chamber is empty, so something came out that the beams missed

    # -- what the controllers and the guardrail see -----------------------------------------------------------------
    def confirmed(self):
        out = ["blade"] if self.looks >= 2 else []
        empty = self.blade is False and (self.looks >= 2 or "blade" not in self.aside and not self.env.sens["blade"]
                                         and self.env.rechecks >= BLADE_READS)
        return out + [n for n, inside in self.inside.items() if inside and empty]

    def shown(self):
        return dict(super().shown(), confirmed=self.confirmed(), damaged=self.damaged, out=self.out, last_port=self.port)
