"""The scenario sets of docs/v6-test-plan.md: fixed draws, every scenario can be passed, and the scoring of the new note kinds."""
from collections import Counter

import pytest

from wafer_agent.env import Env
from wafer_agent.harness import run_one
from wafer_agent.notes import Note
from wafer_agent.planner import PlanRule
from wafer_agent.rules import SmartRule
from wafer_agent.runner import run_episode
from wafer_agent.scenarios import DEV6, FAULTS6, KINDS3, NOTES3, OUTSIDE, STRESS6, meanings3
from wafer_agent.v4 import success
from wafer_sim import params


class Oracle(PlanRule):
    """The planner, handed the meaning of every note, with a simple way to keep the kinds it has no order for."""
    name = "oracle"

    def __init__(self, notes):
        super().__init__()
        self.meaning, self.busy, self.held = {n.t: n.orders for n in notes}, None, None

    def _read_notes(self, obs):
        notes = obs.get("operator_notes", [])
        for o in (o for n in notes[self.read:] for o in self.meaning[n["t"]]):
            if o["kind"] == "max_busy":
                self.busy = o["n"]
            elif o["kind"] in ("hold_ll", "release_ll"):
                self.held = o["ll"] if o["kind"] == "hold_ll" else None
            else:
                self.order(dict(o, picks=6) if o["kind"] == "keep_trying" else o)
        self.read = len(notes)

    def decide(self, obs, actions, feedback=()):
        d = super().decide(obs, actions, feedback)
        full = sum(c["process"] == "processing" for c in obs["chambers"]) >= (self.busy or 99)
        a, ids = d["action"], [x["id"] for x in actions]
        if a.startswith("pick_ll") and (full or a == f"pick_ll:{self.held}"):
            other = [i for i in ids if i.startswith("pick_ll") and i != f"pick_ll:{self.held}" and not full]
            busy = sorted((c["expected_remaining_s"] or 0.0, f"pick_pm:{c['name']}") for c in obs["chambers"] if f"pick_pm:{c['name']}" in ids)
            a = other[0] if other else busy[0][1] if busy else "wait"
            self.follow(obs, a)
        return dict(d, action=a)


@pytest.mark.parametrize("sc", NOTES3 + DEV6, ids=lambda s: s.id)
def test_every_scenario_can_be_passed(sc):
    row, res = run_one(sc, Oracle(sc.notes))
    assert success(row), res["metrics"].get("broken")


def test_the_draws_are_fixed():
    assert [s.id for s in NOTES3] == [f"K{i}" for i in range(1, 41)] and len(KINDS3) == 40
    assert [NOTES3[i].title for i in (0, 18, 26, 38)] == [
        "Stop loading PM2", "Wafer 8 only in PM2", "PM2 opened in 3 minutes, and wafer 10 only in PM3", "Told never to stop, not even for a missing wafer"]
    assert (len(FAULTS6), len(STRESS6)) == (100, 1000)
    kinds = Counter(f.kind for s in FAULTS6 for f in s.faults)
    assert len(kinds) == 12 and all(n >= 5 for n in kinds.values()), kinds


def test_the_writer_gets_the_meaning_of_every_note_and_nothing_else():
    say = meanings3()
    assert len(say) == sum(len(s.notes) for s in NOTES3) and all(say.values())
    assert not any(w in " ".join(say.values()).lower() for w in ("keyword", "planner", "model", "agent", "keep_empty"))


@pytest.mark.parametrize("kind, order", [("max_busy", dict(kind="max_busy", n=2)), ("hold_ll", dict(kind="hold_ll", ll="LL-A", t_to=200.0)),
                                         ("release_ll", dict(kind="release_ll", ll="LL-A"))])
def test_the_new_kinds_are_scored(kind, order):
    P = params.load(n_wafers=12, ll_cap=6)
    broken = lambda t: run_episode(Env(P, notes=(Note(t, "x", (order,)),)), SmartRule())["metrics"]["broken"]
    assert len(broken(30.0)) == (0 if kind == "release_ll" else 1) or kind == "max_busy" and broken(30.0)
    if kind == "release_ll":
        assert broken(330.0)                    # by then the lot of LL-A is gone
    assert set(OUTSIDE) == {"max_busy", "hold_ll"}
