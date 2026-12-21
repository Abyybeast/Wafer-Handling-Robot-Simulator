"""The fixed scenario set: 24 scenarios, each with its own seed. The seed picks the chamber and the process run a
fault is tied to, so every scenario is the same on every run and for both policies.

Groups: N normal, L late process, S stuck wafer, D dropped wafer, B blade sensor misread, P chamber sensor
misread, M mixed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from wafer_sim import params
from wafer_sim.rng import Rng

from .faults import PERMANENT, Fault

N_WAFERS = 12
PMS = ("PM1", "PM2", "PM3")


@dataclass
class Scenario:
    id: str
    group: str
    title: str
    seed: int
    t_proc: tuple = (60.0, 60.0, 60.0)
    specs: tuple = ()             # (kind, factor, count) per fault; chamber and run come from the seed
    faults: list = field(default_factory=list)

    def __post_init__(self):
        rng = Rng(self.seed)
        used = set()
        for kind, factor, count in self.specs:
            while True:
                pm = PMS[int(rng.uniform() * 3) % 3]
                nth = 1 + int(rng.uniform() * 3) % 3        # runs 1 to 3: every chamber gets at least 3 with 12 wafers
                if (pm, nth) not in used:
                    used.add((pm, nth))
                    break
            self.faults.append(Fault(kind, pm, nth, factor=factor, count=count))

    def params(self):
        return params.load(n_wafers=N_WAFERS, ll_cap=N_WAFERS // 2, t_proc1=self.t_proc[0], t_proc2=self.t_proc[1],
                           t_proc3=self.t_proc[2], seed=self.seed)

    def to_dict(self):
        return dict(id=self.id, group=self.group, title=self.title, seed=self.seed, t_proc=list(self.t_proc),
                    n_wafers=N_WAFERS, faults=[dict(f.to_dict(), text=f.describe()) for f in self.faults])


def _s(i, group, title, seed, specs=(), t_proc=(60.0, 60.0, 60.0)):
    return Scenario(i, group, title, seed, t_proc, tuple(specs))


P = PERMANENT
SCENARIOS = [
    _s("N1", "normal", "Equal recipes, 60 s", 101),
    _s("N2", "normal", "Unequal recipes, 40 / 60 / 90 s", 102, t_proc=(40.0, 60.0, 90.0)),
    _s("N3", "normal", "Short recipes, 30 s (robot-bound)", 103, t_proc=(30.0, 30.0, 30.0)),
    _s("N4", "normal", "Long recipes, 120 s (chamber-bound)", 104, t_proc=(120.0, 120.0, 120.0)),
    _s("L1", "late", "One process 1.5x late", 201, [("late", 1.5, 1)]),
    _s("L2", "late", "One process 2.5x late", 202, [("late", 2.5, 1)]),
    _s("L3", "late", "Two processes late (1.4x, 1.8x)", 203, [("late", 1.4, 1), ("late", 1.8, 1)]),
    _s("L4", "late", "One process 4x late", 204, [("late", 4.0, 1)]),
    _s("S1", "stuck", "Wafer sticks once", 301, [("stuck", 1.0, 1)]),
    _s("S2", "stuck", "Wafer sticks twice", 302, [("stuck", 1.0, 2)]),
    _s("S3", "stuck", "Wafer sticks three times", 303, [("stuck", 1.0, 3)]),
    _s("S4", "stuck", "Wafer stuck until an operator frees it", 304, [("stuck", 1.0, P)]),
    _s("D1", "drop", "Wafer lost from the blade", 401, [("drop", 1.0, 1)]),
    _s("D2", "drop", "Wafer lost from the blade, unequal recipes", 402, [("drop", 1.0, 1)], (40.0, 60.0, 90.0)),
    _s("B1", "blade sensor", "Blade sensor misreads once", 501, [("misread_blade", 1.0, 1)]),
    _s("B2", "blade sensor", "Blade sensor misreads twice", 502, [("misread_blade", 1.0, 2)]),
    _s("B3", "blade sensor", "Blade sensor fails (reads empty for good)", 503, [("misread_blade", 1.0, P)]),
    _s("P1", "chamber sensor", "Chamber sensor reads empty once during a process", 601, [("false_empty", 1.0, 1)]),
    _s("P2", "chamber sensor", "Chamber sensor fails empty during a process", 602, [("false_empty", 1.0, P)]),
    _s("P3", "chamber sensor", "Chamber sensor reads present once after a pick", 603, [("false_present", 1.0, 1)]),
    _s("P4", "chamber sensor", "Chamber sensor fails present after a pick", 604, [("false_present", 1.0, P)]),
    _s("M1", "mixed", "Late process and a wafer that sticks once", 701, [("late", 1.8, 1), ("stuck", 1.0, 1)]),
    _s("M2", "mixed", "Blade misread, then a wafer stuck for good", 702, [("misread_blade", 1.0, 1), ("stuck", 1.0, P)],
       (40.0, 60.0, 90.0)),
    _s("M3", "mixed", "Chamber misread, late process and a lost wafer", 703,
       [("false_empty", 1.0, 1), ("late", 2.0, 1), ("drop", 1.0, 1)]),
]
BY_ID = {s.id: s for s in SCENARIOS}

# Check set for agent version 3 (docs/v3-test-plan.md), written on 2026-12-21 before any version-3 run. None of
# these was run before. The recipe times differ from the test set (no 60 s equal recipes), so the states where all
# chambers are busy are new states, not copies of the one the version-3 fix was chosen from.
CHECK = [
    _s("X1", "check", "Equal recipes, 50 s", 811, t_proc=(50.0, 50.0, 50.0)),
    _s("X2", "check", "Equal recipes, 70 s", 812, t_proc=(70.0, 70.0, 70.0)),
    _s("X3", "check", "Near-equal recipes, 60 / 60 / 75 s", 813, t_proc=(60.0, 60.0, 75.0)),
    _s("X4", "check", "Wafer sticks once, 50 s recipes", 814, [("stuck", 1.0, 1)], (50.0, 50.0, 50.0)),
    _s("X5", "check", "Blade sensor misreads twice, 70 s recipes", 815, [("misread_blade", 1.0, 2)], (70.0, 70.0, 70.0)),
    _s("X6", "check", "Chamber sensor reads empty once, 55 s recipes", 816, [("false_empty", 1.0, 1)], (55.0, 55.0, 55.0)),
]
CHECK_BY_ID = {s.id: s for s in CHECK}
ANY_BY_ID = BY_ID | CHECK_BY_ID
