"""Requests of kinds that agent version 7 has no order for, and the check whether a finished run kept to them.

The requests E1 to E12 were invented by a separate Claude session after the prompt was frozen (docs/v7-test-plan.md). It got a description of
the tool and of `Run` below, and the list of the kinds that already exist. It wrote the text of the notes (requests7.json) and one check
function per request (request_checks7.py). A check returns the broken points as text lines; an empty list means the request was kept.
"""
from __future__ import annotations

import json
from collections import namedtuple
from pathlib import Path

TEXT = Path(__file__).with_name("requests7.json")
NewWafer = namedtuple("NewWafer", "t ll wafer")              # a new wafer leaves its load lock; t = time the move was decided
Process = namedtuple("Process", "pm wafer start end")        # one process, start and end in s
Unload = namedtuple("Unload", "t pm wafer")                  # a processed wafer is taken out; t = time the move was decided
Return = namedtuple("Return", "t ll wafer")                  # a processed wafer goes back; t = time the move was decided


class Run:
    """What a check may look at: the robot's moves and the processes of one finished run, in time order. Times in s from the start."""

    def __init__(self, env):
        cmds, names = env.cmds, {pm["idx"]: pm["name"] for pm in env.tool.pms}
        half = env.observe()["wafers"]["total"] // 2
        self.wafers = 2 * half
        lot = lambda w: "LL-A" if w < half else "LL-B"
        self.processes = [Process(names[i], w, a, b) for i, w, a, b in sorted(env.tool.pm_log, key=lambda x: x[2])]
        self.new_wafers, self.unloads, self.returns = [], [], []
        ran = set()
        for c, after in zip(cmds, cmds[1:] + [None]):
            kind, _, at = c["action"].partition(":")
            if kind == "place_pm" and c.get("proc"):
                ran.add(c["wafer"])
            elif kind == "place_ll" and c["wafer"] in ran:
                self.returns.append(Return(c["t"], at, c["wafer"]))
            elif kind in ("pick_ll", "pick_pm") and after and after["wafer"] is not None:     # the wafer the next move carries
                (self.new_wafers if kind == "pick_ll" else self.unloads).append(
                    (NewWafer if kind == "pick_ll" else Unload)(c["t"], at, after["wafer"]))
        self.new_wafers = [x for x in self.new_wafers if x.wafer not in {y.wafer for y in self.new_wafers if y.t > x.t}]     # put back: not counted
        self.end = env.tool.t
        self.lot = lot


def _cool_down(run, t_note):
    """Practice request V13: PM1 stays empty for at least 30 s before the next wafer goes in."""
    out, last = [], None
    for p in run.processes:
        if p.pm == "PM1":
            if last and p.start > t_note and p.start - last.end > 0:
                away = [u.t for u in run.unloads if u.pm == "PM1" and u.wafer == last.wafer]
                if away and p.start - away[0] < 30.0:
                    out.append(f"wafer {p.wafer} started in PM1 {p.start - away[0]:.0f} s after wafer {last.wafer} was taken out")
            last = p
    return out


def _not_yet(run, t_note):
    """Practice request V14: wafer 5 is the last wafer of its load lock to leave it."""
    mine = [n.wafer for n in run.new_wafers if n.ll == run.lot(5)]
    return [] if mine and mine[-1] == 5 else [f"wafer 5 was not the last one out of {run.lot(5)}"]


def _third(run, t_note):
    """Practice request V16: after every third wafer PM2 has no process for 40 s."""
    p = [x for x in run.processes if x.pm == "PM2"]
    return [f"wafer {b.wafer} started in PM2 {b.start - a.end:.0f} s after its wafer number {i}" for i, (a, b) in enumerate(zip(p, p[1:]), 1)
            if i % 3 == 0 and b.start > t_note and b.start - a.end < 40.0]


CHECKS = {"V13": _cool_down, "V14": _not_yet, "V16": _third}


def broken(env, check, t_note):
    if check not in CHECKS:
        from .request_checks7 import CHECKS as theirs
        CHECKS.update(theirs)
    return CHECKS[check](Run(env), t_note)


def load():
    return json.loads(TEXT.read_text(encoding="utf-8")) if TEXT.exists() else []
