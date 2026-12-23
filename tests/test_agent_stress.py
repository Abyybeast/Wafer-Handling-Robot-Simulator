"""Bad controllers, the output watchdog and the four fault kinds of docs/stress-test-plan.md."""
import pytest

from wafer_agent import stress
from wafer_agent.env import Env
from wafer_agent.rules import FrozenSmartRule, SmartRule
from wafer_agent.runner import run_episode
from wafer_agent.scenarios import BY_ID, FRESH, KINDS, RANDOM, SCENARIOS, UNSEEN, stress_faults

SOME = stress_faults(40)


@pytest.mark.parametrize("name", ["random", "hostile", "stopping"])
def test_no_collision_with_the_guardrail_whatever_the_controller_does(name):
    for sc in SOME:
        r = stress.one(("A", sc, name, "guardrail + output watchdog"))
        assert r["collisions"] == 0 and r["lost"] <= r["lost_by_fault"], sc.id


def test_the_same_controller_collides_without_the_guardrail():
    assert sum(stress.one(("A", sc, "hostile", "none"))["collisions"] for sc in SOME) > 0


def test_the_output_watchdog_calls_a_person_when_no_chamber_is_left():
    job = lambda layers: stress.one(("A", BY_ID["N1"], "stopping", layers))
    assert job("guardrail")["pauses"] == 0 and job("guardrail + output watchdog")["pauses"] > 0


def test_unseen_kinds_are_not_in_the_older_sets():
    assert not {f.kind for s in UNSEEN for f in s.faults} & set(KINDS)
    assert {f.kind for s in RANDOM for f in s.faults} <= set(KINDS)
    assert len(UNSEEN) == 32


def _env(kind):
    sc = next(s for s in UNSEEN if s.title == kind)
    return Env(sc.params(), sc.faults)


def test_an_operator_repairs_a_wafer_that_stays_on_the_blade():
    for sc in (s for s in UNSEEN if s.title == "place_fail"):
        r = run_episode(Env(sc.params(), sc.faults), SmartRule())
        assert r["status"] == "complete" and r["metrics"]["operator_pauses"] <= 2, sc.id


def test_a_wafer_left_on_the_blade_can_be_tracked_back_without_a_person():
    env = _env("place_fail")
    f = env.faults[0]
    f.nth, f.count, f.left = 1, 1, 1
    env.apply("pick_ll:LL-A")
    env.apply(f"place_pm:{f.pm}")
    assert {m["where"] for m in env.mismatches()} == {"blade", f.pm}
    env.apply("recheck")
    env.apply("resync")
    assert not env.mismatches() and env.trk_blade == env.tool.blades[0] is not None
    env.apply(f"place_pm:{f.pm}")
    assert f.cleared and env.tool.blades[0] is None and not env.mismatches()


def test_a_flickering_sensor_is_wrong_on_every_second_reading():
    env = _env("flicker")
    env.misreads.append(dict(where="PM1", left=5, fault=env.faults[0], flicker=5))
    seen = []
    for _ in range(6):
        env._read()
        seen.append(env.sens["PM1"])
    assert seen == [True, False, True, False, True, False]


def test_a_drifting_chamber_gets_slower_with_every_wafer():
    sc = next(s for s in UNSEEN if s.title == "drift")
    env = Env(sc.params(), sc.faults)
    run_episode(env, SmartRule())
    i = env._pm(sc.faults[0].pm)["idx"]
    t = [b - a for k, _, a, b in env.tool.pm_log if k == i][sc.faults[0].nth - 1:]
    assert len(t) >= 2 and all(y > x + 1 for x, y in zip(t, t[1:]))


def _run(sc, rule):
    return run_episode(Env(sc.params(), sc.faults), rule)


def test_the_rule_places_a_wafer_again_that_stayed_on_the_blade():
    for sc in (s for s in UNSEEN if s.title == "place_fail"):
        r = _run(sc, SmartRule())
        assert r["metrics"]["operator_pauses"] == 0 and r["metrics"]["done"] == 12 and not r["wrong"], sc.id
        assert _run(sc, FrozenSmartRule())["metrics"]["operator_pauses"] > 0, sc.id


def test_the_new_rule_changes_nothing_on_the_older_sets():
    for sc in SCENARIOS + RANDOM:
        a, b = (_run(sc, r) for r in (SmartRule(), FrozenSmartRule()))
        assert a["metrics"] == b["metrics"], sc.id


def test_the_fresh_scenarios_are_new():
    key = lambda s: (s.t_proc, s.faults[0].to_dict().values().__repr__())
    assert len(FRESH) == 100 and not {s.id for s in FRESH} & {s.id for s in UNSEEN}
    assert sum(key(s) in {key(u) for u in UNSEEN} for s in FRESH) <= 5
