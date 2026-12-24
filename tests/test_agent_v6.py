"""Agent version 6 with a stub in place of the API: one reading per note, orders checked by code, step by step only when needed."""
import pytest

from tests.test_agent_v4 import Stub, api_down
from wafer_agent.agent6 import MAX_PICKS, READ_ASK, PlanAgent, check_order, later
from wafer_agent.env import Env
from wafer_agent.harness import run_one
from wafer_agent.notes import Note
from wafer_agent.scenarios import ANY_BY_ID, NOTES, Scenario
from wafer_agent.v4 import success

BLANK = dict(pm="none", ll="none", wafer=-1, in_s=-1, picks=0)
BACK = dict(avoid="keep_empty", use_again="use_again", first="lot_first", route="wafer_only", no_retry="one_pick", keep_trying="more_picks")


def order(kind, **kw):
    return dict(BLANK, kind=kind, **kw)


def as_model(o, t):
    """An order of a note the way the model is asked to write it."""
    kw = {k: v for k, v in o.items() if k in ("pm", "ll", "wafer")}
    if o["kind"] == "avoid":
        kw["in_s"] = o["t_from"] - t
    if o["kind"] == "keep_trying":
        kw["picks"] = MAX_PICKS
    return order(BACK[o["kind"]], **kw)


def brain(notes, orders=None, confidence=0.9, settled=False):
    """Reads every note as meant (or answers `orders`) and keeps the planner's move when asked for a step."""
    def f(prompt):
        if prompt.startswith(READ_ASK):
            n = next(n for n in notes if f"sent at t={n.t:.0f} s" in prompt)
            return dict(understood="noted", confidence=confidence, earlier_settled=settled,
                        orders=orders if orders is not None else [as_model(o, n.t) for o in n.orders])
        aid = prompt.rsplit("The rule-based scheduler would choose: ", 1)[1].split(" (")[0]
        return dict(reason="as planned", action=aid, confidence=0.9)
    return f


def run(sc, f, **kw):
    stub = Stub(f)
    agent = PlanAgent(client=stub, salt=sc.id, **kw)
    row, res = run_one(sc, agent)
    return row, res, agent, stub


@pytest.mark.parametrize("sc", NOTES, ids=lambda s: s.id)
def test_one_reading_per_note_is_enough(sc):
    row, res, agent, stub = run(sc, brain(sc.notes), strict=True)
    assert success(row), res["metrics"].get("broken")
    assert len(stub.prompts) == len(sc.notes) and row["llm_calls"] == 0
    assert not agent.in_force()


def note_run(orders, confidence=0.9):
    sc = Scenario("N1", "test", "one note", 1, notes=(Note(60.0, "please"),))
    return run(sc, brain(sc.notes, orders, confidence), strict=True)


@pytest.mark.parametrize("orders, confidence", [([order("other")], 0.9), ([order("use_again", pm="PM2")], 0.4),
                                                ([order("wafer_only", pm="PM1", wafer=40)], 0.9),
                                                ([order("lot_first")], 0.9), ([order("keep_empty", pm="PM1", in_s=-5)], 0.9)])
def test_the_model_decides_step_by_step_when_the_orders_do_not_hold_the_note(orders, confidence):
    row, res, agent, stub = note_run(orders, confidence)
    assert agent.in_force() and row["llm_calls"] > 5 and success(row)


def test_a_note_that_asks_for_nothing_costs_one_call():
    row, res, agent, stub = note_run([])
    assert len(stub.prompts) == 1 and success(row) and not agent.readings[0]["changes_schedule"]


def test_the_reading_shows_the_tool_and_the_earlier_notes():
    sc = Scenario("N1", "test", "two notes", 1, notes=(Note(60.0, "first text"), Note(120.0, "second text")))
    _, _, _, stub = run(sc, brain(sc.notes, []))
    assert len(stub.prompts) == 2
    assert "first text" in stub.prompts[1] and "Earlier notes:" in stub.prompts[1] and '"load_locks"' in stub.prompts[0]


@pytest.mark.parametrize("settled", [True, False])
def test_a_later_note_can_end_the_step_by_step_mode(settled):
    sc = Scenario("N1", "test", "hold and release", 1, notes=(Note(60.0, "hold"), Note(150.0, "go on")))
    read = brain(sc.notes, [order("other")])
    release = brain(sc.notes, [], settled=settled)
    row, res, agent, stub = run(sc, lambda p: (release if "sent at t=150 s" in p else read)(p), strict=True)
    late = [s for s in res["steps"] if s["t0"] > 160 and s["source"] == "llm"]
    assert success(row) and bool(late) is not settled
    assert [r["stepped"] for r in agent.readings] == [True, False]
    assert "t=60 s, step by step" in next(p for p in stub.prompts if "sent at t=150 s" in p)


def test_no_answer_means_a_person_is_asked():
    sc = Scenario("N1", "test", "one note", 1, notes=(Note(60.0, "keep PM2 empty"),))
    row, res, agent, _ = run(sc, lambda prompt: api_down())
    assert agent.fallbacks > 0 and any(s["executed"] == "ask_operator" for s in res["steps"])


def test_orders_are_checked_and_turned_into_planner_orders():
    obs = Env(ANY_BY_ID["N1"].params(), beams=True).observe()
    c = lambda o: check_order(o, 100.0, obs)
    assert c(order("keep_empty", pm="PM2", in_s=0)) == dict(kind="avoid", pm="PM2", t_from=100.0)
    assert c(order("keep_empty", pm="PM2", in_s=90)) == dict(kind="avoid", pm="PM2", t_from=190.0)
    assert c(order("wafer_only", pm="PM3", wafer=11)) == dict(kind="route", wafer=11, pm="PM3")
    assert c(order("one_pick", pm="PM3")) == dict(kind="no_retry", pm="PM3")
    assert c(order("more_picks", pm="PM1", picks=4)) == dict(kind="keep_trying", pm="PM1", picks=4)
    assert c(order("more_picks", pm="PM1", picks=99)) is None and c(order("keep_empty", in_s=0)) is None
    assert c(order("other", pm="PM1")) is None and c(order("wafer_only", pm="PM1", wafer=12)) is None


def test_a_move_is_planned_for_the_time_after_the_answer():
    obs = dict(t=10.0, chambers=[dict(expected_remaining_s=5.0), dict(expected_remaining_s=1.0), dict(expected_remaining_s=None),
                                 dict(expected_remaining_s=-3.0)])
    o = later(obs, 2.0)
    assert o["t"] == 12.0 and [c["expected_remaining_s"] for c in o["chambers"]] == [3.0, 0.0, None, -3.0]


@pytest.mark.parametrize("sid", ["G8", "G39", "G89", "B3", "S2"])
def test_without_a_note_it_is_the_planner(sid):
    """The fault scenarios of the replay page are played by the planner: the agent makes the same moves and asks no model."""
    from wafer_agent.harness import run_one
    from wafer_agent.planner import PlanRule
    agent = PlanAgent(client=object())                     # any call to the model would fail
    a, b = run_one(ANY_BY_ID[sid], agent)[1], run_one(ANY_BY_ID[sid], PlanRule())[1]
    assert [s["executed"] for s in a["steps"]] == [s["executed"] for s in b["steps"]]
    assert agent.stats()["api_calls"] == 0
