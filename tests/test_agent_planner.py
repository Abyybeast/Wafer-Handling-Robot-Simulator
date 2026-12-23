"""The look-ahead planner: its timing model, its plans, and the orders it has to keep (planner.py)."""
import pytest

from wafer_agent.harness import run_one
from wafer_agent.planner import PlanRule, Search, Timing
from wafer_agent.rules import SmartRule
from wafer_agent.scenarios import ANY_BY_ID, NOTES, NOTES2, SCENARIOS
from wafer_agent.v4 import success

LOT = {"LL-A": list(range(6)), "LL-B": list(range(6, 12))}
FREE = {"PM1": True, "PM2": True, "PM3": True}
EMPTY = {"PM1": None, "PM2": None, "PM3": None}


def told(sc):
    """The planner with the orders each note was written from: this tests the planner, not a reader."""
    by_t = {n.t: [dict(o, picks=6) if o["kind"] == "keep_trying" else o for o in n.orders] for n in sc.notes}
    return PlanRule(parse=lambda text, t: by_t[t])


def search(recipe=(60.0, 60.0, 60.0), avoid=None, route=None, first=None, width=12):
    return Search(Timing(), dict(zip(FREE, recipe)), {k: list(v) for k, v in LOT.items()}, FREE, avoid or {}, route or {}, first, width=width)


@pytest.mark.parametrize("sid", ["N1", "N2", "N3", "N4"])
def test_the_first_plan_says_when_the_lot_really_ends(sid):
    p, ends = PlanRule(), []
    replan = p._replan
    p._replan = lambda *a: (replan(*a), ends.append(p.end))[0]
    row, _ = run_one(ANY_BY_ID[sid], p)
    assert abs(ends[0] - row["makespan_s"]) < 1.5


@pytest.mark.parametrize("recipe", [(60, 60, 60), (30, 30, 30), (120, 60, 90), (40, 50, 50), (200, 40, 40)])
def test_a_plan_is_never_worse_than_the_simple_rule_in_the_model(recipe):
    s = search(tuple(map(float, recipe)))
    start = (0.0, 3, [0.0] * 5, [None] * 3, [0] * 3, (0, 0), 0.0, ())
    s.wafers = 12
    simple = s.rollout(start)
    end, left, path = s.run(0.0, "LL-A", {}, EMPTY, None)
    assert left == 0 and len(path) == 24
    assert end <= simple[3] + 1e-6


def test_plans_keep_the_orders():
    end, left, path = search(avoid={"PM2": 150.0}, route={4: "PM3"}, first="LL-B").run(0.0, "LL-A", {}, EMPTY, None)
    loads = [(ll, pm, mid) for kind, ll, pm, _, mid in path if kind == "load"]
    assert left == 0 and len(loads) == 12
    assert [ll for ll, _, _ in loads] == ["LL-B"] * 6 + ["LL-A"] * 6
    assert [pm for ll, pm, _ in loads if ll == "LL-A"][4] == "PM3"
    assert all(mid + 60.0 < 150.0 for _, pm, mid in loads if pm == "PM2")


@pytest.mark.parametrize("sc", NOTES + NOTES2, ids=lambda s: s.id)
def test_every_note_is_kept_when_its_orders_are_known(sc):
    row, res = run_one(sc, told(sc))
    assert success(row), (row["wrong_decisions"], row["avoidable_pauses"], res["metrics"].get("broken"))


@pytest.mark.parametrize("part", range(4))
def test_known_faults_are_handled_and_the_robot_is_faster(part):
    a = b = 0.0
    for sc in SCENARIOS[part::4]:
        old, _ = run_one(sc, SmartRule())
        new, _ = run_one(sc, PlanRule())
        assert success(new), sc.id
        a, b = a + old["wph"], b + new["wph"]
    assert b > a


def test_a_chamber_that_gets_slower_is_named():
    p = PlanRule()
    _, res = run_one(ANY_BY_ID["U1"], p)
    assert p.slower() == ["PM3"] and any("PM3 gets slower with every wafer" in s["reason"] for s in res["steps"])
    p = PlanRule()
    run_one(ANY_BY_ID["N1"], p)
    assert p.slower() == []


def test_another_move_than_the_planned_one_drops_the_plan():
    from wafer_agent.env import Env
    sc = ANY_BY_ID["N1"]
    e, p = Env(sc.params(), beams=True), PlanRule()
    d = p.decide(e.observe(), e.actions())
    assert d["action"].startswith("pick_ll:") and p.path
    p.follow(e.observe(), "wait")
    assert p.path == [] and p.last is None


def test_same_run_whatever_the_hash_seed():
    """Actions come as a set. A tie between two ports for a beam check once went by its order, which Python changes from run to run."""
    import os
    import subprocess
    import sys
    code = ("from wafer_agent.harness import run_one; from wafer_agent.planner import PlanRule; from wafer_agent.scenarios import ANY_BY_ID; "
            "r, res = run_one(ANY_BY_ID['G8'], PlanRule()); print(r['makespan_s'], [s['executed'] for s in res['steps']])")
    out = {subprocess.run([sys.executable, "-c", code], env=dict(os.environ, PYTHONHASHSEED=h), capture_output=True, text=True, check=True).stdout
           for h in ("0", "5")}
    assert len(out) == 1
