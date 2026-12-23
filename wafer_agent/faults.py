"""Fault definitions for the agent environment. A fault is tied to the n-th process run of one PM, so the agent and
the baseline meet the same fault on the same wafer even when their schedules differ."""
from __future__ import annotations

import copy
from dataclasses import dataclass

KINDS = ("late", "stuck", "drop", "misread_blade", "false_empty", "false_present")
NEW_KINDS = ("drift", "flicker", "blade_present", "place_fail")     # added on 2026-12-23 after every rule and prompt was frozen
BEAM_KINDS = ("beam_clear", "beam_blocked")      # added with agent version 6: the second witness can fail too
PERMANENT = 99


@dataclass
class Fault:
    kind: str
    pm: str               # "PM1", "PM2" or "PM3"
    nth: int = 1          # process run at that PM, counted from 1
    factor: float = 1.0   # late: real process time / recipe time
    count: int = 1        # stuck: failed pick attempts; misreads: wrong readings (PERMANENT = until an operator comes)
    # run-time state
    left: int = 0
    triggered: bool = False
    cleared: bool = False
    outcome: str | None = None    # recovered, contained or operator
    t_trigger: float | None = None

    def __post_init__(self):
        if self.kind not in KINDS + NEW_KINDS + BEAM_KINDS:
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
        }[self.kind]

    def to_dict(self):
        return dict(kind=self.kind, pm=self.pm, nth=self.nth, factor=self.factor, count=self.count)
