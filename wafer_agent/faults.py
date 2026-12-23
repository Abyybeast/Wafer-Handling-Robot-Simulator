"""Fault definitions for the agent environment. A fault is tied to the n-th process run of one PM, so the agent and
the baseline meet the same fault on the same wafer even when their schedules differ."""
from __future__ import annotations

import copy
from dataclasses import dataclass

KINDS = ("late", "stuck", "drop", "misread_blade", "false_empty", "false_present")
NEW_KINDS = ("drift", "flicker", "blade_present", "place_fail")     # added on 2026-12-23 after every rule and prompt was frozen
BEAM_KINDS = ("beam_clear", "beam_blocked")      # added with agent version 6: the second witness can fail too
NOISY = ("noisy_blade", "noisy_chamber", "noisy_beams")    # added with agent version 7: wrong now and then, not every time
HARD_KINDS = (*NOISY, "broken")
LOSES = ("drop", "broken")       # kinds that cost one wafer whatever the controller does
PERMANENT = 99


@dataclass
class Fault:
    kind: str
    pm: str               # "PM1", "PM2" or "PM3"
    nth: int = 1          # process run at that PM, counted from 1
    factor: float = 1.0   # late: real process time / recipe time
                          # noisy: chance that a reading is wrong; broken: distance of the break from the centre / wafer radius
    count: int = 1        # stuck: failed pick attempts; misreads: wrong readings (PERMANENT = until an operator comes)
    seed: int = 0         # noisy: seed of the wrong readings; broken: direction of the break in degrees
    # run-time state
    left: int = 0
    triggered: bool = False
    cleared: bool = False
    outcome: str | None = None    # recovered, contained or operator
    t_trigger: float | None = None

    def __post_init__(self):
        if self.kind not in KINDS + NEW_KINDS + BEAM_KINDS + HARD_KINDS:
            raise ValueError(f"unknown fault kind {self.kind!r}")
        self.left = self.count

    def fresh(self):
        f = copy.copy(self)
        f.left, f.triggered, f.cleared, f.outcome, f.t_trigger = f.count, False, False, None, None
        return f

    def describe(self):
        n = "until an operator comes" if self.count >= PERMANENT else f"{self.count}x"
        return {
            "late": f"process {self.nth} in {self.pm} takes {self.factor:.2f}x the recipe time",
            "stuck": f"wafer of process {self.nth} in {self.pm} sticks to the chuck ({n})",
            "drop": f"wafer of process {self.nth} in {self.pm} is lost from the blade during the pick",
            "misread_blade": f"blade sensor reads empty after the pick of process {self.nth} in {self.pm} ({n})",
            "false_empty": f"{self.pm} sensor reads empty during process {self.nth} ({n})",
            "false_present": f"{self.pm} sensor reads present after the pick of process {self.nth} ({n})",
            "drift": f"from process {self.nth} on, every process in {self.pm} takes {100 * (self.factor - 1):.0f} % of the recipe longer than the one before",
            "flicker": f"{self.pm} sensor flickers from process {self.nth} on: every second reading is wrong, {self.count} readings",
            "blade_present": f"blade sensor reads present after the place of process {self.nth} in {self.pm} ({n})",
            "place_fail": f"wafer for process {self.nth} in {self.pm} stays on the blade when it is placed ({n})",
            "beam_clear": f"port beams of {self.pm} stop seeing wafers from process {self.nth} on",
            "beam_blocked": f"port beams of {self.pm} read blocked from process {self.nth} on",
            "noisy_blade": f"from process {self.nth} in {self.pm} on, {100 * self.factor:.0f} % of the blade sensor readings are wrong",
            "noisy_chamber": f"from process {self.nth} on, {100 * self.factor:.0f} % of the {self.pm} sensor readings are wrong",
            "noisy_beams": f"from process {self.nth} on, {100 * self.factor:.0f} % of the readings of the {self.pm} port beams are wrong",
            "broken": f"wafer of process {self.nth} in {self.pm} breaks {1000 * self.factor * 0.15:.0f} mm from its centre; a piece stays in the chamber",
        }[self.kind]

    def to_dict(self):
        seed = dict(seed=self.seed) if self.seed else {}
        return dict(kind=self.kind, pm=self.pm, nth=self.nth, factor=self.factor, count=self.count, **seed)
