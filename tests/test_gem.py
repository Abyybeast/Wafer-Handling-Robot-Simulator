"""SECS/GEM layer: fault scenarios raise the right alarm, and the host logs them over real HSMS."""
import sqlite3
import socket
import time

import pytest

from wafer_gem import gem_model as gm

PLANNER_ON = {2003: 1}      # slip-aware planner on, so FrictionMarginLow does not mask the fault alarms


def _alarms(fault, arm="SINGLE", n=25, ec=PLANNER_ON):
    evs, sv = gm.run_lot(ec, arm, fault, n, "T")
    return [(e.id, e.ctx.get(3003, "")) for e in evs if e.kind == "alarm_set"], sv


@pytest.mark.parametrize("fault", ["TEACH", "OFFCENTER", "PADWEAR", "DRIFT"])
@pytest.mark.parametrize("arm", ["SINGLE", "DUAL"])
def test_fault_raises_its_alarm_and_is_diagnosed(fault, arm):
    al, sv = _alarms(fault, arm)
    assert gm.FAULT_ALARM[fault] in {a for a, _ in al}
    assert gm.diagnose(al)[0] == fault
    assert sv["WaferCount"] == 25


def test_nominal_lot_is_clean_with_planner_on():
    al, sv = _alarms("NONE")
    assert al == []
    assert gm.diagnose(al)[0] == "NONE"
    assert 135 < sv["Throughput"] < 150          # 139.7 wafers/h single-arm in README


def test_tool_default_is_planner_on_and_holds_the_margin():
    # the tool ships with EC 2003 = 1: every loaded move is time-scaled to a_wafer <= mu_s g / 1.25
    assert next(c for c in gm.EQUIPMENT_CONSTANTS if c.id == 2003).default == 1
    al, sv = _alarms("NONE", ec={})
    assert al == []
    assert sv["FrictionMarginMin"] == pytest.approx(20.0, abs=1e-6)       # exactly at the limit, never under it
    assert sv["FrictionMargin"] >= sv["FrictionMarginMin"]


def test_planner_off_raises_friction_margin_low():
    # simulator baseline: r phi'' and phi' are limited one by one, their vector sum on the wafer is 2.437 m/s2,
    # 82.8 % of mu_s g = 2.942 m/s2 (README: 83 %), so the margin is 17.2 % against a limit of 20 %
    evs, sv = gm.run_lot({2003: 0}, "SINGLE", "NONE", 25, "T")
    al = [(e.id, e.t) for e in evs if e.kind == "alarm_set"]
    assert [a for a, _ in al] == [5005] and al[0][1] < 5.0               # on the first loaded turn of the lot
    assert sv["FrictionMarginMin"] == pytest.approx(100.0 * (1.0 - 2.437 / (0.3 * 9.80665)), abs=0.02)
    on = gm.run_lot({2003: 1}, "SINGLE", "NONE", 25, "T")[1]
    assert abs(on["Throughput"] - sv["Throughput"]) < 0.5                # the planner costs under 0.5 WPH


def test_throughput_does_not_depend_on_which_pm_closes_the_window():
    from wafer_sim import cluster
    evs, sv = gm.run_lot({}, "SINGLE", "NONE", 25, "T")
    back = [e for e in evs if e.kind == "ce" and e.id == gm.WAFER_PLACED and str(e.ctx.get(3003, "")).startswith("LL")]
    t = [e.t for e in back]
    assert len(back) == 25 and gm.THROUGHPUT_WAFERS == 12
    # 3 PMs hand their first wafers back in a burst (312 WPH over 3 wafers): no value before 12 wafers
    assert 3600 * 2 / (t[2] - t[0]) > 300
    assert all(e.sv["Throughput"] == 0.0 for e in back[:11]) and back[11].sv["Throughput"] > 0
    # one 10-wafer window reads one PM: 141.6 WPH when it closes on a PM1 wafer, 140.7 on PM2 and PM3
    one = [3600 * 9 / (t[i] - t[i - 9]) for i in range(14, 25)]
    assert max(one) - min(one) > 0.8
    # the reported rate is their mean over one wafer per PM: steady once the start-up cycle has left the windows
    rate = [e.sv["Throughput"] for e in back[14:]]
    assert max(rate) - min(rate) < 0.01 and rate[-1] == pytest.approx(141.01, abs=0.01)
    assert rate[-1] == pytest.approx(sum(one[-3:]) / 3, abs=1e-9) and sv["Throughput"] == rate[-1]
    pm_bound, robot_bound = cluster.bounds(gm.lot_params({}, "SINGLE", "NONE", 25))[:2]
    assert pm_bound < robot_bound                    # 60 s recipes: the PMs are the bottleneck
    assert 0.95 * pm_bound < rate[-1] < pm_bound     # 141.0 against a bound of 145.0


def test_teach_error_shows_at_one_pm_only():
    al, _ = _alarms("TEACH")
    assert {s for a, s in al if a == 5003} == {"PM2"}


def test_events_are_time_ordered():
    evs, _ = gm.run_lot(PLANNER_ON, "DUAL", "DRIFT", 10, "T")
    t = [e.t for e in evs]
    assert t == sorted(t)
    assert evs[0].id == gm.LOT_STARTED and evs[-1].id == gm.LOT_COMPLETED


def test_process_events_bracket_each_pm_step():
    """ProcessStarted/ProcessCompleted per wafer, t_proc apart, and in the order a PM sees them."""
    from wafer_sim import params
    evs, _ = gm.run_lot(PLANNER_ON, "SINGLE", "NONE", 25, "P")
    started = [e for e in evs if e.id == gm.PROCESS_STARTED and e.kind == "ce"]
    done = {(e.ctx[3003], e.ctx[3005]): e.t for e in evs if e.id == gm.PROCESS_COMPLETED and e.kind == "ce"}
    assert len(started) == len(done) == 25
    P = params.load()
    t_proc = {f"PM{i}": P[f"t_proc{i}"] for i in (1, 2, 3)}
    for e in started:
        assert e.ctx[3012] == pytest.approx(t_proc[e.ctx[3003]], abs=1e-3)
        assert done[(e.ctx[3003], e.ctx[3005])] - e.t == pytest.approx(t_proc[e.ctx[3003]], abs=1e-6)
    nxt = {"WaferPlaced": "ProcessStarted", "ProcessStarted": "ProcessCompleted", "ProcessCompleted": "WaferPicked",
           "WaferPicked": "WaferPlaced"}
    last = {}
    for e in evs:
        if e.kind == "ce" and str(e.ctx.get(3003, "")).startswith("PM") and e.id in gm.COLLECTION_EVENTS:
            name = gm.COLLECTION_EVENTS[e.id][0]
            if name in nxt:
                st = e.ctx[3003]
                assert last.get(st, "WaferPicked") == {v: k for k, v in nxt.items()}[name], (st, name, e.t)
                last[st] = name


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


# secsgem 0.3.0 calls shutdown() on an unconnected listening socket when it stops; Windows raises WSAENOTCONN
# in that thread. Harmless here, so only that warning is silenced.
@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
@pytest.mark.parametrize("fault", ["TEACH", "OFFCENTER", "PADWEAR", "DRIFT"])
def test_end_to_end_alarm_reaches_host_log(tmp_path, fault):
    pytest.importorskip("secsgem")
    from wafer_gem.adapter import WhrEquipment
    from wafer_gem.host import HostService

    port = _free_port()
    eq = WhrEquipment("127.0.0.1", port)
    eq.enable()
    svc = None
    try:
        db = tmp_path / "log.sqlite"
        svc = HostService(db, "127.0.0.1", port)
        svc.start()
        t0 = time.time()
        while svc.state["link"] != "ONLINE-REMOTE" and time.time() - t0 < 20:
            time.sleep(0.1)
        assert svc.state["link"] == "ONLINE-REMOTE"
        assert svc.set_ec(2003, 1) == 0
        assert svc.set_ec(2004, 10000) == 0
        assert svc.command("INJECT_FAULT", {"FAULT": fault}) in (0, 4)
        assert svc.command("START", {"LOTID": f"E2E-{fault}", "NWAFERS": "12"}) in (0, 4)
        con = sqlite3.connect(db)
        t0 = time.time()
        while time.time() - t0 < 60:
            if con.execute("select count(*) from events where ceid = ?", (gm.LOT_COMPLETED,)).fetchone()[0]:
                break
            time.sleep(0.2)
        time.sleep(0.5)
        alids = {r[0] for r in con.execute("select alid from alarms where state = 'SET'")}
        sfs = {r[0] for r in con.execute("select distinct sf from messages")}
        placed = con.execute("select count(*) from events where ceid = ?", (gm.WAFER_PLACED,)).fetchone()[0]
        con.close()
        assert gm.FAULT_ALARM[fault] in alids
        assert svc.state["diagnosis"][0] == fault
        assert {"S1F13", "S2F33", "S2F35", "S2F37", "S5F3", "S2F41", "S6F11", "S5F1", "S1F3"} <= sfs
        assert placed == 2 * 12                      # every wafer put in a PM and back in the load lock
    finally:
        if svc is not None:
            svc.stop()
        eq.disable()


def test_tilt_rig_analysis():
    import math
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rig" / "pad_friction"))
    from mu_from_tilt import analyse
    # synthetic check of the arithmetic only (not measured data): 10 trials at 16.7 deg plus/minus 0.1 deg
    rows = [{"condition": "new", "trial": i, "angle_deg": 16.7 + (0.1 if i % 2 else -0.1)} for i in range(10)]
    rows += [{"condition": "worn", "trial": i, "angle_deg": 12.0} for i in range(5)]
    r = analyse(rows)
    assert abs(r["new"]["mean"] - math.tan(math.radians(16.7))) < 1e-3
    assert r["new"]["design"] < r["new"]["mean"]
    assert "error" in r["worn"]                     # fewer than 10 trials is refused



@pytest.mark.parametrize("fault,arm", [("NONE", "SINGLE"), ("DRIFT", "SINGLE"), ("DRIFT", "DUAL"), ("PADWEAR", "SINGLE")])
def test_every_event_carries_the_status_of_its_own_moment(fault, arm):
    # a PM step ends 60 s after it was listed: its report must not carry the wafer count or the placement error
    # of the moment it started
    evs, _ = gm.run_lot({}, arm, fault, 25, "T")
    back, last, fmin = 0, 0.0, 100.0
    for e in evs:
        if e.kind == "ce" and e.id == gm.WAFER_PLACED:
            if str(e.ctx[3003]).startswith("PM"):
                last = e.ctx[3004]
            else:
                back += 1
        assert e.sv["WaferCount"] == back
        assert e.sv["LastPlaceError"] == pytest.approx(last, abs=1e-12)
        assert e.sv["SimTime"] == pytest.approx(e.t, abs=1e-9)
        assert e.sv["FrictionMarginMin"] <= fmin + 1e-12
        fmin = e.sv["FrictionMarginMin"]


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_host_log_equals_the_model_report_by_report(tmp_path):
    """What the host stores from the HSMS link is the model, value for value: every S6F11 report of a drift lot
    has the data values of the model event and the status variables of that moment."""
    pytest.importorskip("secsgem")
    import json

    from wafer_gem.adapter import WhrEquipment
    from wafer_gem.host import HostService

    port = _free_port()
    eq = WhrEquipment("127.0.0.1", port)
    eq.enable()
    svc = None
    try:
        db = tmp_path / "log.sqlite"
        svc = HostService(db, "127.0.0.1", port)
        svc.start()
        t0 = time.time()
        while svc.state["link"] != "ONLINE-REMOTE" and time.time() - t0 < 20:
            time.sleep(0.1)
        assert svc.state["link"] == "ONLINE-REMOTE"
        assert svc.set_ec(2004, 10000) == 0                       # the tool's own constants otherwise
        assert svc.command("INJECT_FAULT", {"FAULT": "DRIFT"}) in (0, 4)
        assert svc.command("START", {"LOTID": "CMP", "NWAFERS": "12"}) in (0, 4)
        con = sqlite3.connect(db)
        t0 = time.time()
        while time.time() - t0 < 60:
            if con.execute("select count(*) from events where ceid = ?", (gm.LOT_COMPLETED,)).fetchone()[0]:
                break
            time.sleep(0.2)
        time.sleep(0.5)
        ids = (gm.LOT_STARTED, gm.WAFER_PICKED, gm.WAFER_PLACED, gm.PROCESS_STARTED, gm.PROCESS_COMPLETED,
               gm.SLIP_RISK_HIGH, gm.LOT_COMPLETED)
        rows = [(c, json.loads(d)) for c, d in con.execute("select ceid, data from events order by id") if c in ids]
        alarms = [r[0] for r in con.execute("select alid from alarms where state = 'SET' order by id")]
        con.close()
    finally:
        if svc is not None:
            svc.stop()
        eq.disable()
    evs, _ = gm.run_lot({}, "SINGLE", "DRIFT", 12, "CMP")
    model = [e for e in evs if e.kind == "ce"]
    assert [c for c, _ in rows] == [e.id for e in model]
    assert alarms == [e.id for e in evs if e.kind == "alarm_set"]
    names = {v.id: v.name for v in gm.DATA_VALUES}
    for (_, got), e in zip(rows, model):
        for k, val in e.ctx.items():                              # the data values of the event
            g = got[names[k]]
            assert (g == pytest.approx(val, abs=1e-9)) if isinstance(val, float) else (g == val), (e.t, names[k])
        if e.id == gm.LOT_COMPLETED:
            continue
        assert "ArmMode" not in got
        for sv in ("WaferCount", "Throughput", "FrictionMargin", "FrictionMarginMin", "LastPlaceError",
                   "LastAwcRadial", "LastAwcTangential"):
            assert got[sv] == pytest.approx(e.sv[sv], abs=1e-9), (e.t, sv)
        assert got["SimTime"] == pytest.approx(e.t, abs=1e-6)


def test_lot_in_ll_b_mirrors_ll_a():
    """The host runs one lot per model and the EFEM alternates the load locks. A lot in LL-B fills the PMs in the
    mirrored order (PM3 first, the nearest to LL-B) and runs exactly like the same lot in LL-A: the cell is
    symmetric about the load-lock axis. Before the fix PM1 was always filled first, 144 deg from LL-B: 130.4 WPH."""
    res = []
    for ll in (0, 1):
        run = gm.LotRun(gm.lot_params({}, "SINGLE", "NONE", 25), "MIRROR", ll)
        evs = list(run.events())
        started = next(e for e in evs if e.kind == "ce" and e.id == gm.LOT_STARTED)
        picked = {e.ctx[3003] for e in evs if e.kind == "ce" and e.id == gm.WAFER_PICKED}
        order = [run.ct.P["stations"][p]["name"] for p, _, _, _ in run.ct.pm_log[:3]]
        res.append((started.ctx[3003], picked, order, run.sv["Throughput"], run.sv["SimTime"]))
    (a_ll, a_pick, a_order, a_wph, a_t), (b_ll, b_pick, b_order, b_wph, b_t) = res
    assert (a_ll, b_ll) == ("LL-A", "LL-B")
    assert "LL-B" not in a_pick and "LL-A" not in b_pick
    assert a_order == ["PM1", "PM2", "PM3"] and b_order == ["PM3", "PM2", "PM1"]
    assert abs(a_wph - b_wph) < 1e-6 and abs(a_t - b_t) < 1e-6
