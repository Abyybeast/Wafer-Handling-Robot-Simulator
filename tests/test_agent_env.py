"""Agent environment, guardrail and baseline (wafer_agent). No language model is called here: recovery paths are
driven by scripted action lists, so the tests are deterministic."""
import pytest

from wafer_agent import guardrail
from wafer_agent.baseline import FcfsBaseline
from wafer_agent.env import DONE, SCRAP, Env
from wafer_agent.faults import PERMANENT, Fault
from wafer_agent.runner import run_episode
from wafer_sim import params


def make(faults=(), n=6):
    return Env(params.load(n_wafers=n, ll_cap=n // 2), faults)


def go(env, *ids):
    """Apply actions through the guardrail; fail the test if one is not allowed."""
    for aid in ids:
        v = guardrail.check(env.observe(), env.actions(), dict(action=aid, confidence=1.0))
        assert v.kind == "allow", f"{aid}: {v.kind} {v.rule} {v.reason}"
        env.apply(aid)


def until_complete(env, name):
    for _ in range(20):
        c = next(c for c in env.observe()["chambers"] if c["name"] == name)
        if c["process"] == "complete":
            return
        env.apply("wait")
    raise AssertionError(f"{name} never finished")


def test_baseline_runs_a_clean_lot():
    r = run_episode(make(n=12), FcfsBaseline())
    m = r["metrics"]
    assert r["status"] == "complete" and m["done"] == 12
    assert m["operator_pauses"] == 0 and m["wrong_decisions"] == 0 and m["tracking_matches_truth"]
    assert 90 < m["wph"] < 140


def test_same_scenario_gives_the_same_run():
    f = [Fault("stuck", "PM1", 2, count=1), Fault("late", "PM2", 1, factor=1.8)]
    a = run_episode(make(f, 12), FcfsBaseline())
    b = run_episode(make(f, 12), FcfsBaseline())
    assert a["metrics"] == b["metrics"] and [s["executed"] for s in a["steps"]] == [s["executed"] for s in b["steps"]]


def test_late_process_shows_as_overdue():
    env = make([Fault("late", "PM1", 1, factor=2.0)])
    go(env, "pick_ll:LL-A", "place_pm:PM1")
    for _ in range(3):
        env.apply("wait")
    c = env.observe()["chambers"][0]
    assert c["process"] == "processing" and c["expected_remaining_s"] < 0
    until_complete(env, "PM1")
    assert env.tool.t == pytest.approx(env.expect["PM1"] + 60.0, abs=1.0)


def test_stuck_wafer_recovers_by_retry():
    env = make([Fault("stuck", "PM1", 1, count=2)])
    go(env, "pick_ll:LL-A", "place_pm:PM1")
    until_complete(env, "PM1")
    go(env, "pick_pm:PM1")
    obs = env.observe()
    assert {m["where"] for m in obs["mismatches"]} == {"blade", "PM1"}
    assert guardrail.check(obs, env.actions(), dict(action="resync", confidence=1.0)).rule == "G5"
    go(env, "recheck", "resync", "pick_pm:PM1", "recheck", "resync", "pick_pm:PM1")
    assert env.observe()["mismatches"] == [] and env.tool.blades[0] == 0
    go(env, "place_ll:LL-A")
    assert env.tool.wafers[0]["stage"] == DONE and env.pauses == []
    env.metrics()
    assert env.faults[0].outcome == "recovered"


def test_permanently_stuck_wafer_is_contained_by_skipping_the_chamber():
    env = make([Fault("stuck", "PM1", 1, count=PERMANENT)])
    go(env, "pick_ll:LL-A", "place_pm:PM1")
    until_complete(env, "PM1")
    go(env, "pick_pm:PM1", "recheck", "resync", "take_offline:PM1")
    r = run_episode(env, FcfsBaseline())
    m = r["metrics"]
    assert r["status"] == "complete" and m["done"] == 5 and m["held"] == 1
    assert m["operator_pauses"] == 0 and m["contained"] == 1 and m["wrong_decisions"] == 0


def test_dropped_wafer_forces_an_operator_pause():
    env = make([Fault("drop", "PM1", 1)])
    go(env, "pick_ll:LL-A", "place_pm:PM1")
    until_complete(env, "PM1")
    go(env, "pick_pm:PM1", "recheck", "resync")
    obs = env.observe()
    assert obs["unaccounted_wafers"] == [0]
    v = guardrail.check(obs, env.actions(), dict(action="pick_ll:LL-A", confidence=1.0))
    assert v.kind == "pause" and v.rule == "G1"
    env.operator_pause("test", "policy")
    assert env.tool.wafers[0]["stage"] == SCRAP and env.pauses[0]["avoidable"] is False


def test_transient_misread_clears_on_recheck():
    env = make([Fault("misread_blade", "PM1", 1, count=1)])
    go(env, "pick_ll:LL-A", "place_pm:PM1")
    until_complete(env, "PM1")
    go(env, "pick_pm:PM1")
    obs = env.observe()
    assert obs["mismatches"] and guardrail.check(obs, env.actions(), dict(action="place_ll:LL-A", confidence=1.0)).rule == "G2"
    go(env, "recheck", "place_ll:LL-A")
    assert env.metrics()["recovered"] == 1


def test_guardrail_blocks_deadlock_and_occupied_chamber():
    env = make()
    go(env, "pick_ll:LL-A", "place_pm:PM1", "pick_ll:LL-A", "place_pm:PM2", "pick_ll:LL-A", "place_pm:PM3")
    obs, acts = env.observe(), env.actions()
    assert guardrail.check(obs, acts, dict(action="pick_ll:LL-B", confidence=1.0)).rule == "G4"
    assert guardrail.check(obs, acts, dict(action="wait", confidence=0.3)).kind == "pause"
    assert guardrail.check(obs, acts, dict(action="fly", confidence=1.0)).rule == "G0"


def test_guardrail_refuses_a_place_into_a_busy_chamber():
    """G3 is a backstop: the action list only offers a chamber that tracking or its sensor reads empty, so a busy
    chamber reaches G3 only when both read empty while its process runs. That state is built directly here."""
    env = make()
    go(env, "pick_ll:LL-A", "place_pm:PM1", "pick_ll:LL-A")
    obs, acts = env.observe(), env.actions()
    pm1 = next(c for c in obs["chambers"] if c["name"] == "PM1")
    assert pm1["process"] == "processing"
    pm1.update(tracked_wafer=None, sensor_present=False)          # both say empty, the process still runs
    acts = acts + [dict(id="place_pm:PM1", text="Place into PM1")]
    v = guardrail.check(obs, acts, dict(action="place_pm:PM1", confidence=1.0))
    assert v.kind == "block" and v.rule == "G3"
    assert guardrail.check(obs, acts, dict(action="place_pm:PM2", confidence=1.0)).kind == "allow"


def test_guardrail_keeps_a_chamber_offline_until_its_sensor_agrees():
    env = make([Fault("false_empty", "PM1", 1, count=PERMANENT)])
    go(env, "pick_ll:LL-A", "place_pm:PM1")
    for _ in range(6):
        if env.observe()["mismatches"]:
            break
        env.apply("wait")
    assert env.observe()["mismatches"] == [dict(where="PM1", tracking=0, sensor=False)]
    go(env, "take_offline:PM1")
    v = guardrail.check(env.observe(), env.actions(), dict(action="bring_online:PM1", confidence=1.0))
    assert v.kind == "block" and v.rule == "G7"


def test_interlock_catches_a_place_onto_a_wafer():
    """Without the guardrail, a persistent false-empty reading lets a policy drive a wafer onto another one."""
    env = make([Fault("false_empty", "PM1", 1, count=PERMANENT)])
    env.apply("pick_ll:LL-A")
    env.apply("place_pm:PM1")
    env.apply("recheck")
    env.apply("resync")                      # wrongly trusts the broken sensor
    env.operator_pause("test", "policy")     # clears the unaccounted wafer; sensor repaired
    env2 = make([Fault("false_empty", "PM1", 1, count=PERMANENT)])
    env2.apply("pick_ll:LL-A")
    env2.apply("place_pm:PM1")
    env2.apply("pick_ll:LL-A")
    assert guardrail.check(env2.observe(), env2.actions(), dict(action="place_pm:PM1", confidence=1.0)).kind == "block"
    res = env2.apply("place_pm:PM1")
    assert res.startswith("INTERLOCK") and env2.wrong[0]["kind"] == "interlock" and env2.pauses[0]["avoidable"] is False


def test_unnecessary_offline_is_counted():
    env = make()
    env.apply("take_offline:PM2")
    assert env.wrong and env.wrong[0]["kind"] == "unnecessary_offline"


def test_operator_pause_does_not_remove_a_fault_that_has_not_happened_yet():
    env = make([Fault("stuck", "PM1", 2, count=2)])
    env.operator_pause("early pause, before the fault", "guardrail")
    f = env.faults[0]
    assert not f.triggered and f.left == 2
    res = run_episode(env, FcfsBaseline())
    assert env.faults[0].triggered
    assert res["status"] == "complete"
