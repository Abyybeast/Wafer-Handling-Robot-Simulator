"""Agent version 7: sensors that are wrong now and then, broken wafers, the wider list of orders, requests of new kinds."""
import pytest

from wafer_agent import agent7, guardrail, stress
from wafer_agent.beams7 import seen_break
from wafer_agent.env import Env
from wafer_agent.faults import PERMANENT
from wafer_agent.harness import run_one
from wafer_agent.note_keywords import parse_note
from wafer_agent.note_keywords7 import parse_note7
from wafer_agent.notes import Note
from wafer_agent.planner7 import PlanRule7
from wafer_agent.requests7 import Run
from wafer_agent.runner import run_episode
from wafer_agent.scenarios import ANY_BY_ID, DEV7N, FAULTS6, FAULTS7, KINDS_T, LANGUAGE_OF, NOTES3, NOTES7, STRESS7, Scenario, hard_faults
from wafer_agent.v4 import success
from wafer_sim import params


def go(sc, policy=None):
    row, res = run_one(sc, policy or PlanRule7())
    return row, res


def sc(specs, notes=(), **kw):
    s = Scenario("test", "test", "test", 5, (60.0, 60.0, 60.0), tuple(specs), notes=tuple(notes), **kw)
    ANY_BY_ID["test"] = s                    # the definition of success looks the planted faults up by id
    return s


# -- faults ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["noisy_blade", "noisy_chamber", "noisy_beams"])
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_a_sensor_that_is_wrong_now_and_then_needs_no_person(kind, seed):
    row, res = go(sc([(kind, 0.3, PERMANENT, seed)]))
    assert success(row), (res["pauses"], res["wrong"])


def test_noise_is_the_same_in_every_run():
    a, b = (go(sc([("noisy_blade", 0.3, PERMANENT, 7)]))[1] for _ in range(2))
    assert [s["executed"] for s in a["steps"]] == [s["executed"] for s in b["steps"]]


def test_port_sensors_see_every_straight_break_above_four_and_a_half_percent():
    """Two beams and the height sensor: six rim points. tests/test_beam_layout.py scans the exact limit (4.3 %)."""
    from math import acos, pi, sqrt
    P = params.load()
    for i in range(0, 95):
        x = i / 100
        area = (acos(x) - x * sqrt(1 - x * x)) / pi          # share of the wafer behind the break line
        if area > 0.045:
            assert all(seen_break(P, x, a) for a in range(0, 360)), (x, area)


def test_broken_wafer_stops_the_tool_and_is_not_put_away():
    row, res = go(sc([("broken", 0.2, 1, 0)]))
    assert success(row), (res["pauses"], res["wrong"])
    assert row["operator_pauses"] == 1 and row["avoidable_pauses"] == 0
    assert not [w for w in res["wrong"] if w["kind"] in ("broken_wafer", "damage")]


def test_guardrail_stops_for_a_broken_wafer_whatever_the_controller_wants():
    s = sc([("broken", 0.2, 1, 0)])
    env = Env(s.params(), s.faults, beams="v7")
    seen = []

    class Blind(PlanRule7):
        def decide(self, obs, actions, feedback=()):
            if obs["beams"]["damaged"]:
                seen.append(guardrail.check(obs, actions, dict(
                    action=next(a["id"] for a in actions if a["id"].split(":")[0] in stress.MOVES + ("wait",)), confidence=1.0), rules_first=True))
                obs = dict(obs, beams=dict(obs["beams"], damaged=None))
            return super().decide(obs, actions, feedback)
    res = run_episode(env, Blind())
    assert seen and all(v.rule == "G1" and v.kind != "allow" for v in seen)
    assert not [w for w in res["wrong"] if w["kind"] == "broken_wafer"]


@pytest.mark.parametrize("name", ["random", "hostile"])
def test_bad_controllers_cause_no_collision(name):
    for s in hard_faults(60, 20270299, "ZZ", 90000):
        env = Env(s.params(), s.faults, beams="v7")
        res = run_episode(env, stress.CONTROLLERS[name](s.seed))
        assert not [w for w in res["wrong"] if w["kind"] == "interlock"], s.id


def test_older_versions_do_not_get_the_new_beams():
    from wafer_agent.planner import PlanRule
    env = Env(sc([]).params(), (), beams=PlanRule().beams)
    assert "damaged" not in env.observe()["beams"] and "damaged" in Env(sc([]).params(), (), beams="v7").observe()["beams"]


def test_g39_passes_now():
    row, res = go(next(s for s in FAULTS6 if s.id == "G39"))
    assert success(row), res["pauses"]


# -- orders ----------------------------------------------------------------------------------------------------------
def told(note_orders, specs=()):
    """The planner with the orders handed over, on a scenario whose notes have exactly that meaning."""
    names = {"hold_ll": "hold", "release_ll": "release"}
    notes = [Note(t, f"note {i}", tuple(o)) for i, (t, o) in enumerate(note_orders)]
    table = {n.text: [dict(o, kind=names.get(o["kind"], o["kind"])) for o in n.orders] for n in notes}
    return go(sc(specs, notes), PlanRule7(parse=lambda text, t: table[text]))


@pytest.mark.parametrize("n", [1, 2])
def test_planner_keeps_to_a_limit_on_running_processes(n):
    row, res = told([(30.0, [dict(kind="max_busy", n=n)])])
    assert success(row), res["metrics"]["broken"]


@pytest.mark.parametrize("ll", ["LL-A", "LL-B"])
def test_planner_keeps_a_load_lock_on_hold(ll):
    row, res = told([(30.0, [dict(kind="hold_ll", ll=ll, t_to=200.0)]), (200.0, [dict(kind="release_ll", ll=ll)])])
    assert success(row), res["metrics"]["broken"]


def test_chamber_gets_a_second_chance_when_the_orders_leave_no_other():
    row, res = told([(0.0, [dict(kind="route", wafer=7, pm="PM2")])], [("false_present", 1.0, 3)])
    assert success(row), (res["pauses"], res["metrics"]["broken"])


def test_keyword_reader_knows_the_new_orders_and_the_old_ones_as_before():
    assert parse_note7("Max two chambers running at the same time please", 0.0) == [dict(kind="max_busy", n=2)]
    assert parse_note7("LL-B on hold, QA wants a look", 0.0) == [dict(kind="hold", ll="LL-B")]
    assert parse_note7("LL-B is released, carry on", 0.0) == [dict(kind="release", ll="LL-B")]
    for s in NOTES3[:30] + NOTES3[36:]:
        for n in s.notes:
            assert parse_note7(n.text, n.t) == parse_note(n.text, n.t)


# -- the model's answers -----------------------------------------------------------------------------------------------
EMPTY = dict(pm="none", ll="none", wafer=-1, in_s=0, picks=0, chambers=0)


def test_answers_become_orders():
    obs = Env(sc([]).params(), (), beams="v7").observe()
    f = lambda **o: agent7.check_order7(dict(EMPTY, **o), 10.0, obs)
    assert f(kind="max_busy", chambers=2) == dict(kind="max_busy", n=2)
    assert f(kind="max_busy", chambers=0) is None
    assert f(kind="hold_lot", ll="LL-B") == dict(kind="hold", ll="LL-B")
    assert f(kind="release_lot", ll="none") is None
    assert f(kind="keep_empty", pm="PM2", in_s=90) == dict(kind="avoid", pm="PM2", t_from=100.0)
    assert f(kind="other") is None


def test_orders_that_fit_are_kept_next_to_one_that_does_not():
    ag = agent7.PlanAgent7(offline=True)
    obs = Env(sc([]).params(), (), beams="v7").observe()
    ag.take(dict(t=0.0, text="x"), dict(understood="u", reply="r", earlier_settled=False, confidence=0.9,
                                       orders=[dict(EMPTY, kind="keep_empty", pm="PM1"), dict(EMPTY, kind="other")]), obs)
    assert ag.rule.avoid == {"PM1": 0.0} and ag.in_force()
    ag.take(dict(t=5.0, text="y"), dict(understood="u", reply="r", earlier_settled=True, confidence=0.4, orders=[dict(EMPTY, kind="use_again", pm="PM1")]), obs)
    assert ag.rule.avoid == {"PM1": 0.0} and ag.in_force()            # not sure enough: nothing is lifted


# -- sets and checks ---------------------------------------------------------------------------------------------------
def test_sets():
    assert len(NOTES7) == len(KINDS_T) == 40 and len(FAULTS7) == 100 and len(STRESS7) == 1000
    assert sorted(LANGUAGE_OF.values()) == sorted(["English", "Mandarin Chinese", "Malay", "Tamil"] * 10)


def test_run_view_for_the_checks():
    s = next(x for x in DEV7N if x.id == "V13")
    env = Env(s.params(), s.faults, notes=s.notes, beams="v7")
    run_episode(env, PlanRule7())
    r = Run(env)
    assert len(r.processes) == len(r.new_wafers) == len(r.unloads) == len(r.returns) == r.wafers == 12
    for w in range(12):
        n, p, u, b = (next(x for x in xs if x.wafer == w) for xs in (r.new_wafers, r.processes, r.unloads, r.returns))
        assert n.t < p.start < p.end <= b.t and u.t < b.t and n.ll == b.ll == r.lot(w)
