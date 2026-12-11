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


def test_default_design_raises_friction_margin_low():
    # README: loaded rotation uses 83 % of mu g with the planner off, margin limit 20 %
    al, _ = _alarms("NONE", ec={})
    assert [a for a, _ in al] == [5005]


def test_teach_error_shows_at_one_pm_only():
    al, _ = _alarms("TEACH")
    assert {s for a, s in al if a == 5003} == {"PM2"}


def test_events_are_time_ordered():
    evs, _ = gm.run_lot(PLANNER_ON, "DUAL", "DRIFT", 10, "T")
    t = [e.t for e in evs]
    assert t == sorted(t)
    assert evs[0].id == gm.LOT_STARTED and evs[-1].id == gm.LOT_COMPLETED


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
