"""The two light beams at every chamber port as a second witness for where a wafer is.

The beams are the pair that centres the wafer (params.json: r_sens, s_sens; wafer_sim.cluster.awc_measure). They stand inside
the transfer chamber in front of each chamber port, at +/- s_sens beside the line of travel and outside the blade, so a wafer on the
blade breaks them and an empty blade does not (cad/beam_sight.json). Load-lock ports have none.

  passing by   every place: did a wafer go in, did one come back? Every pick: did one come out? No extra time.
  beam check   a short stroke at a port whose chamber is not processing: does the blade carry a wafer right now?
               The wafer covers both beams and stays clear of a wafer in the chamber (reach, clearance).

From that the tool software keeps, next to the wafer-present sensors:
  blade     True or False when the beams have proved it since the blade last could change, else None. A wafer that came
            out of a chamber can still fall off behind the port, so a pick proves only the empty case.
  inside    per chamber: True after a wafer went in and did not come back, False after one came out, None unknown.
  aside     wafer-present sensors no longer used because the beams proved them wrong (guardrail rule G5).
  dead      ports whose beams failed their own test: blocked with the blade drawn back, or clear although the blade
            sensor showed a wafer going in. Their readings are not used.

The beams look at the blade itself. They cannot look into a chamber: a chamber sensor that reads "present" is never
overruled, only one that reads "empty".
"""
from __future__ import annotations

import math
import random

from wafer_sim import motion

MARGIN = 0.012        # m, how far the wafer passed the beams in a beam check at the first beam place (design choice)
FIRST = dict(r_sens=0.440, s_sens=0.100, R_w=0.150)        # m, the beam place until 2026-12-24. It cannot be built (cad/beam_sight.json)
R_CHECK = FIRST["r_sens"] - math.sqrt(FIRST["R_w"] ** 2 - FIRST["s_sens"] ** 2) + MARGIN       # 340.2 mm


def reach(P):
    """Blade radius (m) of a beam check. The stroke was laid out for the first beam place and was kept when the beams moved
    (2026-12-24), so every recorded run keeps its timing. A shorter stroke would do at the new place; inside() says what this one gives."""
    return R_CHECK


def inside(P):
    """How far (m) each beam lies inside the wafer rim at a beam check, along the line of travel. It has to be above 0."""
    return reach(P) + math.sqrt(P["R_w"] ** 2 - P["s_sens"] ** 2) - P["r_sens"]


def clearance(P):
    """Distance (m) between the wafer on the blade and a wafer in the chamber during a beam check."""
    return (P["r_st"] - P["R_w"]) - (reach(P) + P["R_w"])


def check_time(P):
    """Seconds of a beam check at the port the robot already faces, with the valve closed and ready."""
    d = reach(P) - P["r_ret"]
    return P["t_valve"] + motion.plan_extend(P, d, True)[0].T + motion.plan_extend(P, -d, True)[0].T


class Beams:
    def __init__(self, env):
        self.env = env
        self.blade = None
        self.inside = {n: None for n in env.names}
        self.aside = set()
        self.dead = set()

    def reset(self):
        """After an operator has repaired the tool."""
        self.__init__(self.env)

    # -- readings ------------------------------------------------------------------------------------------------
    def _see(self, name, truth):
        for f in self.env.faults:
            if f.kind in ("beam_clear", "beam_blocked") and f.pm == name and f.triggered and not f.cleared:
                return f.kind == "beam_blocked"
            if f.kind == "noisy_beams" and f.pm == name and f.triggered and not f.cleared:
                noise = f.__dict__.setdefault("noise", random.Random(f"beams {f.seed}"))
                return truth != (noise.random() < f.factor)
        return truth

    def _rest(self, name):
        """The beams must be clear while the blade is drawn back."""
        if self._see(name, False):
            self._fail(name)
        return name not in self.dead

    def _fail(self, name):
        self.dead.add(name)
        self.inside[name] = None
        self.blade = None

    def placed(self, name, carried, came_back):
        """After a place at a chamber. carried and came_back are the truth; only the beams' view of it is used."""
        self.blade = None
        self.inside[name] = None
        if not self._rest(name):
            return
        went_in, back = self._see(name, carried), self._see(name, came_back)
        if not went_in and "blade" not in self.aside and self.env.sens["blade"]:
            return self._fail(name)              # the blade sensor and tracking both had a wafer going in
        self.blade = back                        # with the blade sensor aside, after_read() checks a missed wafer
        self.inside[name] = went_in and not back

    def picked(self, name, came_out):
        self.blade = None
        if not self._rest(name):
            return
        if self._see(name, came_out):
            self.inside[name] = False
        else:
            self.blade = False

    def moved_at_load_lock(self):
        self.blade = None

    def check(self, name, loaded):
        self.blade = self._see(name, loaded) if self._rest(name) else None

    def after_read(self, kind, name, sens):
        """The next readings of the wafer-present sensors can show that the beams missed a wafer that went through."""
        if kind == "pick_pm" and self.blade is False and "blade" not in self.aside and sens["blade"] and not sens[name]:
            self._fail(name)             # nothing seen coming out, but the blade has the wafer and the chamber has none
        if kind == "place_pm" and name not in self.dead and self.inside[name] is False and self.blade is False and sens[name]:
            self._fail(name)             # nothing seen going in, but the chamber has the wafer

    # -- what the controllers and the guardrail see -----------------------------------------------------------------
    def present(self, where, raw):
        """The reading in use for a place: the sensor, or the beams when that sensor is set aside."""
        if where not in self.aside:
            return raw
        return self.blade if where == "blade" else self.inside[where]

    def contradicts(self, where, raw):
        """The beams prove a wafer-present sensor wrong."""
        if where in self.aside:
            return False
        if where == "blade":
            return self.blade is not None and self.blade != raw
        return self.inside[where] is True and not raw

    def shown(self):
        return dict(blade=self.blade, inside=dict(self.inside), set_aside=sorted(self.aside), dead_ports=sorted(self.dead))
