"""Entry point of the tab "Break it yourself" (docs/agent.html). The page runs this file in the visitor's browser with Pyodide, so the
simulator, the planner, the light beams and the seven safety rules are the code of this repository and not a copy in JavaScript.

No model is called. A note comes into a run in one of two ways:
  listed  the notes of one scenario of the fourth set (T1 to T40) at their own times, each with the answer the model gave to it in the
          counted run (results/v4/notes7_v7_r1). The planner follows that answer. The run is scored against the meaning the note was written from.
  typed   one or two notes in the visitor's own words. Only the keyword reader reads them (English), and the run is not scored against them.

  run(spec) -> recordings of the same scenario under two or three controllers, in the format of the replay page (harness.record)
  options() -> what the page may offer: fault kinds with their settings, recipe times, the listed notes
"""
from __future__ import annotations

import json
from pathlib import Path

from .agent7 import PlanAgent7
from .faults import PERMANENT, Fault
from .harness import record
from .note_keywords7 import parse_note7
from .notes import Note
from .planner7 import PlanRule7
from .rules import SmartRule, describe
from .scenarios import LANGUAGE_OF, NOTES7, ROBOT, Scenario
from .env import Env
from .runner import run_episode

ANSWERS = Path(__file__).with_name("browser_answers.json")     # the model's answers of run 1, written by build_demo.py
PMS = ("PM1", "PM2", "PM3")
MAX_FAULTS = 3
RECIPES = (40, 50, 60, 75, 90)
ROBOTS = {"as on the data sheet": 1.0, "20 % slower than the data sheet": 1.2, "20 % faster than the data sheet": 0.8}
TIMES = (0, 30, 60, 120, 180, 240)
P = PERMANENT
_N = {"1": 1, "2": 2, "3": 3, "until a person comes": P}
# kind: (what the visitor reads, {label: count} or None, {label: factor} or None)
FAULTS = {
    "misread_blade": ("Blade sensor reads empty after a pick", _N, None),
    "blade_present": ("Blade sensor reads a wafer after a place", _N, None),
    "false_empty": ("Chamber sensor reads empty during a process", _N, None),
    "false_present": ("Chamber sensor reads a wafer after the pick", _N, None),
    "flicker": ("Chamber sensor flickers: every second reading is wrong", {"3 readings": 3, "6 readings": 6, "9 readings": 9}, None),
    "noisy_blade": ("Blade sensor is wrong now and then, from here on", None, {"10 % of readings": 0.1, "20 %": 0.2, "30 %": 0.3}),
    "noisy_chamber": ("Chamber sensor is wrong now and then, from here on", None, {"10 % of readings": 0.1, "20 %": 0.2, "30 %": 0.3}),
    "noisy_beams": ("Light beams of this port are wrong now and then", None, {"10 % of readings": 0.1, "20 %": 0.2, "30 %": 0.3}),
    "beam_clear": ("Light beams of this port stop seeing wafers", None, None),
    "beam_blocked": ("Light beams of this port read blocked for good", None, None),
    "stuck": ("Wafer sticks in the chamber", {"1 pick": 1, "2 picks": 2, "3 picks": 3, "until a person comes": P}, None),
    "place_fail": ("Wafer stays on the blade when it is placed", {"1 try": 1, "2 tries": 2, "3 tries": 3, "until a person comes": P}, None),
    "drop": ("Wafer is lost from the blade during the pick", None, None),
    "broken": ("Wafer breaks in the chamber, a piece stays inside", None, {"half of it breaks off": 0.05, "a third": 0.27, "a rim piece (9 %)": 0.7, "a small chip (2 %)": 0.9}),
    "late": ("Process takes longer than its recipe", None, {"1.5 times": 1.5, "2 times": 2.0, "3 times": 3.0}),
    "drift": ("Every process takes longer than the one before", None, {"10 % of the recipe": 1.1, "25 %": 1.25, "50 %": 1.5}),
}
_NOISY = ("noisy_blade", "noisy_chamber", "noisy_beams")


def listed():
    """The notes the page offers with the model's recorded answers: whole scenarios, every answer kept by the planner alone."""
    if not ANSWERS.exists():
        return []
    A = json.loads(ANSWERS.read_text(encoding="utf-8"))
    return [dict(id=s.id, title=s.title, language=LANGUAGE_OF[s.id], notes=[dict(n.shown(), **A[s.id][j]) for j, n in enumerate(s.notes)])
            for s in NOTES7 if s.id in A and len(A[s.id]) == len(s.notes) and not any(a["stepped"] for a in A[s.id])]


def options():
    opt = lambda d: list(d) if d else None
    return dict(faults=[dict(kind=k, text=t, count=opt(c), factor=opt(f)) for k, (t, c, f) in FAULTS.items()], pms=list(PMS), runs=[1, 2, 3], max_faults=MAX_FAULTS,
                recipes=list(RECIPES), robots=list(ROBOTS), times=list(TIMES), listed=listed())


class Replayed(PlanAgent7):
    """Agent version 7 with the model's answers read from a table. A note that is not in the table is read by the keyword reader."""

    def __init__(self, answers):
        super().__init__(offline=True)
        self.answers = answers

    def _read_notes(self, obs):
        new = obs.get("operator_notes", [])[len(self.readings):]
        for n in new:
            a = self.answers.get(n["text"])
            if a:
                self.take(n, dict(a, earlier_settled=False), obs)
                self.readings[-1]["by"] = "model"
                continue
            orders = parse_note7(n["text"], n["t"])
            for o in orders:
                self.rule.order(o)
            found = "; ".join(describe(o) for o in orders)
            self.readings.append(dict(n, understood=found or "No order found.", reply="", orders=[], says=found or "none, nothing changes", confidence=1.0,
                                      stepped=False, changes_schedule=bool(orders), step_by_step=False, by="keyword"))
        return "; ".join(r["understood"] for r in self.readings[-len(new):]) if new else None

    def _call(self, prompt, schema):
        raise RuntimeError("no model in the browser")


def scenario(spec):
    """The visitor's choices as a Scenario. Raises ValueError with a sentence the page can show."""
    faults, used = [], set()
    for i, f in enumerate(spec.get("faults", [])[:MAX_FAULTS]):
        kind, pm, nth = f["kind"], f["pm"], int(f["run"])
        if kind not in FAULTS or pm not in PMS or nth not in (1, 2, 3):
            raise ValueError(f"fault {i + 1} is not on the list")
        if (pm, nth) in used:
            raise ValueError(f"Two faults are tied to run {nth} of {pm}. Give one of them another chamber or run.")
        used.add((pm, nth))
        _, counts, factors = FAULTS[kind]
        count = counts[f["count"]] if counts else P if kind in _NOISY or kind.startswith("beam_") else 1
        factor = factors[f["factor"]] if factors else 1.0
        seed = (int(spec.get("seed", 1)) * 37 + 11 * i) % 360 if kind == "broken" else 1 + int(spec.get("seed", 1)) * 7919 + i if kind in _NOISY else 0
        faults.append(Fault(kind, pm, nth, factor, count, seed))
    t_proc = tuple(float(x) for x in spec.get("t_proc", (60, 60, 60)))
    if len(t_proc) != 3 or any(x not in RECIPES for x in t_proc):
        raise ValueError("recipe times are not on the list")
    k = ROBOTS[spec.get("robot", "as on the data sheet")]
    robot = tuple((key, k) for key in ROBOT) if k != 1.0 else ()
    notes, answers, scored = (), {}, True
    if spec.get("listed"):
        sc = next((s for s in NOTES7 if s.id == spec["listed"]), None)
        rows = next((x for x in listed() if x["id"] == spec["listed"]), None)
        if sc is None or rows is None:
            raise ValueError("this note is not on the list")
        notes = sc.notes
        answers = {n["text"]: {k: n[k] for k in ("understood", "reply", "orders", "confidence")} for n in rows["notes"]}
    else:
        typed = spec.get("typed") or []
        if isinstance(typed, str):
            typed = [dict(t=spec.get("typed_t", 0), text=typed)]
        rows = sorted((float(x["t"]), " ".join(str(x["text"]).split())[:400]) for x in typed[:2] if str(x.get("text", "")).strip())
        if rows:
            notes, scored = tuple(Note(t, text) for t, text in rows), False
    title = ", ".join(f.describe() for f in faults) or "No fault"
    return Scenario("MINE", "yours", title, 90000 + int(spec.get("seed", 1)) % 1000, t_proc, faults=faults, notes=notes, robot=robot,
                    scatter=0.1 if robot else 0.0), answers, scored


def run(spec):
    """spec and result as JSON text (the page talks to this function across the Pyodide boundary)."""
    spec = json.loads(spec) if isinstance(spec, str) else spec
    try:
        _, answers, scored = scenario(spec)
    except (ValueError, KeyError, TypeError) as e:
        return json.dumps(dict(error=str(e) if isinstance(e, ValueError) else f"The choice could not be read ({e!r})."))
    who = [("agent", lambda: Replayed(answers))]
    if spec.get("listed"):
        who.append(("plan_keyword", lambda: PlanRule7(parse=parse_note7)))
    who.append(("smart_rule", SmartRule))
    runs = {}
    for key, make in who:
        sc = scenario(spec)[0]                               # a fault keeps its state, so every controller gets its own
        pol = make()
        env = Env(sc.params(), sc.faults, notes=sc.notes, beams=getattr(pol, "beams", False))
        res = run_episode(env, pol)
        extra = dict(agent=dict(version="v7", readings=pol.readings, in_browser=True)) if key == "agent" else {}
        rec = record(sc, res, env, extra)
        rec["policy"], rec["scored"] = key, scored
        rec["metrics"]["damage"] = [w["text"] for w in res["wrong"] if w["kind"] in ("interlock", "damage")]
        runs[key] = rec
    return json.dumps(dict(runs=runs), separators=(",", ":"))
