"""The port beams as a second witness for the blade, and the safety rules that use them (beams.py, guardrail G2 and G5)."""
import pytest

from wafer_agent import stress
from wafer_agent.beams import check_time, clearance, reach
from wafer_agent.env import Env
from wafer_agent.faults import PERMANENT, Fault
from wafer_agent.guardrail import check
from wafer_agent.harness import run_one
from wafer_agent.planner import PlanRule
from wafer_agent.rules import SmartRule
from wafer_agent.runner import run_episode
from wafer_agent.scenarios import ANY_BY_ID, stress_faults
from wafer_agent.trials import success
from wafer_sim import params

BROKEN_BLADE = ("B3", "R22", "F57", "F59", "F62", "F67")       # the six runs that versions 4 and 5 could not finish alone


def env(*faults, beams=True):
    return Env(params.load(n_wafers=12, ll_cap=6), faults, beams=beams)


def do(e, *moves):
    for m in moves:
        e.observe()
        assert m in {a["id"] for a in e.actions()}, m
        e.apply(m)


def verdict(e, action):
    return check(e.observe(), e.actions(), dict(action=action, confidence=1.0), rules_first=True)


def finish(e, controller=None):
    r = run_episode(e, controller or PlanRule())
    return {k: str(v) for k, v in dict(r["metrics"], status=r["status"]).items()}, r


def test_the_wafer_reaches_the_beams_and_stays_clear_of_the_chamber():
    P = params.load()
    assert (P["r_sens"] - reach(P)) ** 2 + P["s_sens"] ** 2 < P["R_w"] ** 2       # both beams are inside the wafer
    assert clearance(P) > 0.03
    assert 1.0 < check_time(P) < 3.0


def test_without_beams_nothing_changes():
    e = env(beams=False)
    assert "beams" not in e.observe()
    assert not any(a["id"].startswith(("beam_check", "set_aside")) for a in e.actions())


@pytest.mark.parametrize("sid", BROKEN_BLADE)
def test_a_broken_blade_sensor_no_longer_needs_a_person(sid):
    sc = ANY_BY_ID[sid]
    old, _ = run_one(sc, SmartRule())
    new, res = run_one(sc, PlanRule())
    assert int(old["avoidable_pauses"]) > 0
    assert success({k: str(v) for k, v in new.items()}), res["pauses"]


def blind(*moves):
    """A wafer is on the blade and the blade sensor reads empty, now and for good. Then the moves given."""
    e = env(Fault("misread_blade", "PM1", 1, count=PERMANENT))
    do(e, "pick_ll:LL-A", "place_pm:PM1")
    while not e.observe()["mismatches"]:
        do(e, "pick_pm:PM1")
    do(e, *moves)
    return e


def test_a_sensor_is_set_aside_only_after_more_readings():
    e = blind("beam_check:PM1")
    assert verdict(e, "set_aside:blade").rule == "G5"
    do(e, "recheck", "recheck")
    assert verdict(e, "set_aside:blade").kind == "allow"


def test_without_the_blade_sensor_every_pick_needs_a_beam_proof():
    e = blind("recheck", "beam_check:PM1", "recheck", "set_aside:blade")
    assert e.observe()["beams"]["blade"] is True
    do(e, "place_ll:LL-A")
    assert e.observe()["beams"]["blade"] is None
    assert verdict(e, "pick_ll:LL-A").rule == "G2" and verdict(e, "pick_ll:LL-B").rule == "G2"
    do(e, "beam_check:PM2")
    assert verdict(e, "pick_ll:LL-A").kind == "allow"
    do(e, "pick_ll:LL-A")
    assert verdict(e, "place_ll:LL-A").rule == "G2"           # not proved that the wafer is still there
    assert verdict(e, "place_pm:PM2").kind == "allow"         # it passes the beams on the way in


def test_tracking_is_not_changed_while_beams_and_sensor_contradict_each_other():
    e = blind("recheck", "beam_check:PM1", "recheck")
    assert verdict(e, "resync").rule == "G5"


def test_beams_that_fail_their_own_test_are_not_used():
    e = env(Fault("beam_blocked", "PM1", 1), Fault("beam_clear", "PM2", 1))
    do(e, "pick_ll:LL-A", "place_pm:PM1", "pick_ll:LL-A", "place_pm:PM2")
    bm = e.observe()["beams"]
    assert bm["dead_ports"] == ["PM1", "PM2"] and bm["inside"]["PM1"] is None and bm["blade"] is None
    assert not {"beam_check:PM1", "beam_check:PM2"} & {a["id"] for a in e.actions()}


@pytest.mark.parametrize("beam", ["beam_clear", "beam_blocked"])
@pytest.mark.parametrize("kind", ["stuck", "drop", "misread_blade", "place_fail", "blade_present", "false_present"])
def test_broken_beams_never_make_a_collision(beam, kind):
    for count in (1, 3, PERMANENT):
        for pm in ("PM1", "PM2"):
            m, r = finish(env(Fault(beam, "PM1", 1), Fault(kind, pm, 2, count=count)))
            assert m["status"] == "complete" and not any(w["kind"] == "interlock" for w in r["wrong"]), (beam, kind, count, pm)


@pytest.mark.parametrize("name", ["random", "hostile", "stopping"])
def test_no_collision_with_beams_whatever_the_controller_does(name):
    for i, sc in enumerate(stress_faults(40)):
        faults = sc.faults + [Fault(("beam_clear", "beam_blocked")[i % 2], f"PM{1 + i % 3}", 1 + i % 2)]
        e = Env(sc.params(), faults, beams=True)
        r = run_episode(e, stress.CONTROLLERS[name](sc.seed))
        assert not any(w["kind"] == "interlock" for w in r["wrong"]), sc.id
