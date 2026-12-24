"""Host console smoke test: the window builds offscreen, every page refreshes with host data, and the 3D callout
cards stay outside the tool's projected silhouette (text never covers the product)."""
import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pyvista")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from wafer_gem.console.app import Console  # noqa: E402
from wafer_gem.host import HostService  # noqa: E402


@pytest.fixture(scope="module")
def console(tmp_path_factory):
    app = QApplication.instance() or QApplication([])
    svc = HostService(Path(tmp_path_factory.mktemp("db")) / "c.sqlite", "127.0.0.1", 1)   # never started: no link
    w = Console(svc)
    w.resize(1680, 1000)
    w.show()
    app.processEvents()
    yield w
    w.close()


def test_pages_refresh(console):
    console.sv = {"ProcessState": "RUNNING", "WaferCount": 3, "Throughput": 140.2, "SimTime": 12.0, "LotID": "A",
                  "ArmMode": "SINGLE", "LastPlaceError": 0.02, "FrictionMargin": 31.0, "LastAwcRadial": 0.0,
                  "LastAwcTangential": 0.0}
    console._on_event({"name": "LotStarted", "t_sim": 0, "data": {"LotID": "A", "LotSize": 5, "ArmMode": "SINGLE"}})
    console._on_event({"name": "WaferPicked", "t_sim": 1, "data": {"WaferID": 1, "Station": "LL-A"}})
    console._on_event({"name": "WaferPlaced", "t_sim": 2, "data": {"WaferID": 1, "Station": "PM2",
                                                                  "PositionError": 0.02, "AwcRadial": 0.01,
                                                                  "AwcTangential": 0.0}})
    for i in range(5):
        console._go(i)
    assert console.lot["places"][0][1] == "PM2"


def test_callouts_do_not_cover_the_tool(console):
    console._go(0)
    v = console.view
    console._update_callouts()
    v.render()
    v.grab()                                     # runs paintEvent, which lays the cards out
    tool = v.tool_rect()
    assert tool.width() > 100
    assert tool.height() >= 0.85 * v.height()      # the product fills the card height; cards use the gutters
    assert len(v.card_rects) == len(v.callouts) == 3
    for r in v.card_rects:
        assert not r.intersects(tool)
    for i, a in enumerate(v.card_rects):          # cards do not overlap each other either
        for b in v.card_rects[i + 1:]:
            assert not a.intersects(b)


def test_3d_view_draws_the_whole_tool(console):
    """Every part of the BOM is on screen, one by one, as in FreeCAD: the cluster, its stands, the gas box on its
    stand, the pumps, the cables and the EFEM with its load ports and FOUPs. The enclosures are see-through, so the
    robot and the wafers stay in view."""
    import collections
    import json

    from wafer_gem.console import scene as sc
    parts = sc.load_parts()
    ids = [p["id"] for p, _v, _f in parts]
    assert len(ids) == len(set(ids)) and set(console.scene.drawn) == set(ids)
    bom = collections.Counter()
    for row in json.loads((sc.ROOT / "cad" / "bom.json").read_text()):
        bom[row["group"]] += row["qty"]
    drawn = collections.Counter(p["group"] for p, _v, _f in parts)
    assert drawn == {g: n for g, n in bom.items() if g != "wafer"}        # the wafer is drawn from the events
    look = {p["id"].split("/")[-1]: console.scene.drawn[p["id"]][0] for p, _v, _f in parts}
    for name in ("efem_enclosure", "efem_ffu", "tc_body", "pm_chamber", "ll_chamber"):
        assert look[name] <= 0.2                                        # see-through enclosure
    for name in ("efem_lp1", "efem_foup1", "efem_robot", "efem_track", "gas_stand", "turbo", "stand"):
        assert look[name] == 1.0, name                                  # solid mechanism, stand, pump, FOUP


def test_turning_the_view_keeps_the_tool_upright_and_fitted(console):
    """Dragging turns the tool like a turntable: z stays up, the camera stays above the floor, no card is drawn
    while the tool is not fitted, and on release the tool is fitted between the cards again."""
    import math

    import numpy as np
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    console._go(0)
    v = console.view
    console._update_callouts()
    cam = v.pl.camera

    def elevation():
        d = np.array(cam.position) - np.array(cam.focal_point)
        return math.asin(d[2] / np.linalg.norm(d))

    console._set_view("top")                     # the top preset looks straight down with +y up on the screen
    v.render()
    v.orbit(0.0, 0.0)
    d = np.array(cam.position) - np.array(cam.focal_point)
    assert abs(d[0]) < 1e-6 and d[1] < 0 and elevation() == pytest.approx(v.EL_MAX)     # same side up, no jump
    console._set_view("iso")
    v.render()
    for d_az, d_el in ((0.9, -3.0), (-2.2, 3.0), (1.3, -0.4), (4.0, -9.0)):      # far past both tilt limits
        v.orbit(d_az, d_el)
        assert v.EL_MIN - 1e-9 <= elevation() <= v.EL_MAX + 1e-9
        assert tuple(cam.up) == (0.0, 0.0, 1.0)
    console._set_view("iso")
    v.render()
    c = v.rect().center()
    QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, c)
    for k in range(1, 9):                        # drag 240 px left and 320 px up: the old trackball rolled over here
        QTest.mouseMove(v, c + QPoint(-30 * k, -40 * k))
    v.render()
    v.grab()
    assert v._turned and v.card_rects == []      # no text over a tool that is not fitted
    QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, c + QPoint(-240, -320))
    assert v.need_fit and elevation() == pytest.approx(v.EL_MIN)
    v.render()
    v.grab()
    tool = v.tool_rect()
    assert len(v.card_rects) == 3
    for r in v.card_rects:
        assert not r.intersects(tool)
    assert tool.left() > v.cw and tool.right() < v.width() - v.cw and tool.top() >= 0 and tool.bottom() <= v.height()
    console._set_view("iso")
    v.render()


def test_operator_view_hides_emulator_controls(tmp_path):
    from wafer_gem.console.app import EMULATOR_ONLY_EC
    app = QApplication.instance() or QApplication([])
    w = Console(HostService(tmp_path / "o.sqlite", "127.0.0.1", 1), operator_view=True)
    w.show()
    app.processEvents()
    try:
        assert not w.seg_speed.isVisible() and not w.c_fault.isVisible()
        assert EMULATOR_ONLY_EC.isdisjoint(w.ec_edit)          # no SimSpeed row on the Equipment page
        assert w.rows["time"].label.text() == "Lot time"
    finally:
        w.close()


def _feed(w, evs, t_stop):
    """Feed model events to the console as the host would deliver them, up to model time t_stop."""
    from wafer_gem import gem_model as gm
    from wafer_gem.host import CE_NAME, VAR_NAME
    for e in evs:
        if e.t > t_stop:
            break
        w.sv = dict(e.sv, SimTime=e.t, ProcessState="RUNNING")
        if e.kind == "ce":
            w._on_event({"name": CE_NAME[e.id], "t_sim": e.t, "data": {VAR_NAME[k]: v for k, v in e.ctx.items()}})
        elif e.kind == "alarm_set":
            a = gm.ALARM_BY_ID[e.id]
            w._on_alarm(dict(alid=e.id, name=a.name, state="SET", text=a.text))
            w._on_event({"name": "AlarmSet", "t_sim": e.t, "data": {"AlarmID": e.id, "Station": e.ctx.get(3003, "")}})
    w.sv["SimTime"] = t_stop


def test_module_tiles_and_e10_state_follow_the_tool(tmp_path):
    from wafer_gem import gem_model as gm
    app = QApplication.instance() or QApplication([])
    w = Console(HostService(tmp_path / "m.sqlite", "127.0.0.1", 1), operator_view=True)
    w.show()
    app.processEvents()
    try:
        assert w.e10_state()[0] == "–"                         # no link yet: unknown, not a guess
        w.link = "ONLINE-REMOTE"
        assert w.e10_state()[0] == "Standby"
        evs, _ = gm.run_lot(ec={2003: 1}, lot_id="L1")
        _feed(w, evs, 95.0)              # model: W04 in PM1 since 82.3 s (process 84.4 to 144.4 s), PM2/PM3 empty
        w._refresh_all()
        tiles = {k: (t.state, t.wafer) for k, t in w.tiles.items()}
        assert tiles["PM1"] == ("Processing", "W04")
        assert tiles["PM2"][0] == tiles["PM3"][0] == "Idle"
        assert tiles["LL-A"][0] == "At vacuum" and tiles["LL-B"][0] == "Empty"
        assert w.tiles["PM1"].note == "49 s left"
        assert w.e10_state()[0] == "Productive"
        w._reset_lot("L0", 25)                   # planner off: 5005 is a warning, the PM rings stay as they are
        w.scene.reset()
        evs, _ = gm.run_lot(ec={2003: 0}, lot_id="L0")
        _feed(w, evs, 95.0)
        assert 5005 in w.lot["active"] and not w.scene.ring_alarm
        assert all(m["alarm"] is None for m in w.lot["pm"].values())
        evs, _ = gm.run_lot(ec={2003: 1}, fault="DRIFT", lot_id="L2")
        w._reset_lot("L2", 25)
        _feed(w, evs, 126.0)             # 5003 and 5004 have fired; the operator stops the lot
        w.sv["ProcessState"] = "IDLE"
        w._on_event({"name": "LotCompleted", "t_sim": 126.0, "data": {"LotID": "L2"}})
        w._refresh_all()
        assert {w.tiles[p].state for p in ("PM1", "PM2", "PM3")} == {"Stopped"}
        assert w.e10_state()[0] == "Unscheduled down"
        ll = w.tiles["LL-A"]                     # 22 back in their slots, 3 left in PM1 to PM3
        assert (ll.state, ll.wafer, ll.foot) == ("Lot stopped", "22 / 25", "lot L2 · 3 not back")
        # W04 (0.156 mm) raised 5003, W06 (0.219 mm) raised 5004; W05 landed 0.202 mm off with 5003 already
        # standing, so the tool sent no new alarm: the host still marks the wafer and its chamber.
        # Until 2026-12-24 the centring beams stood 440 mm from the robot axis and the three errors were 0.108, 0.144 and
        # 0.161 mm; at 345 mm the beams see less of an encoder drift (results/v4/beam_layout.md). The alarms come at the same wafers.
        assert [w.lot["waf"][i] for i in (4, 5, 6)] == ["alarm"] * 3
        assert w.tiles["PM2"].foot == "off target · last 0.202 mm" and "PM2" in w.scene.ring_alarm
        assert w.tiles["PM3"].foot == "alarm 5004 · last 0.219 mm"
        assert float(w.sv["LastPlaceError"]) == pytest.approx(0.219, abs=5e-4)   # the KPI shows the same wafer
        assert w.lots[-1]["result"] == "stopped"
        assert {"PM1", "PM3"} <= w.scene.ring_alarm          # 5003 at PM1, 5004 at PM3: red until the next lot
    finally:
        w.close()


def test_console_shows_no_dual_arm(console):
    """The robot in the CAD is single-arm: no arm-mode control, label, column or variable on any page."""
    from PySide6.QtWidgets import QAbstractButton, QLabel, QTableWidget
    texts = []
    for wd in console.findChildren(QLabel) + console.findChildren(QAbstractButton):
        texts.append(wd.text())
    for tb in console.findChildren(QTableWidget):
        texts += [tb.horizontalHeaderItem(c).text() for c in range(tb.columnCount()) if tb.horizontalHeaderItem(c)]
        texts += [tb.item(r, c).text() for r in range(tb.rowCount()) for c in range(tb.columnCount()) if tb.item(r, c)]
    low = " ".join(texts).lower()
    assert "dual" not in low and "armmode" not in low and "set_arm_mode" not in low and "single-arm" not in low


def test_a_lot_in_ll_b_shows_on_its_tile_and_in_the_3d_view(tmp_path):
    """The tool loads every second lot into LL-B. Its tile must show the lot and the arm must reach into LL-B."""
    from wafer_gem import gem_model as gm
    app = QApplication.instance() or QApplication([])
    w = Console(HostService(tmp_path / "b.sqlite", "127.0.0.1", 1), operator_view=True)
    w.show()
    app.processEvents()
    try:
        w.link = "ONLINE-REMOTE"
        run = gm.LotRun(gm.lot_params({}, "SINGLE", "NONE", 25), "LB", 1)
        evs = list(run.events())
        picks = []
        orig = w.scene.pick
        w.scene.pick = lambda st, wf: (picks.append(st), orig(st, wf))
        _feed(w, evs, 95.0)
        w._refresh_all()
        assert w.lot["ll"] == "LL-B"
        assert w.tiles["LL-B"].state == "At vacuum" and w.tiles["LL-A"].state == "Empty"
        assert picks and picks[0] == "LL-B"
        assert w.tiles["PM3"].state == "Processing" and w.tiles["PM3"].wafer == "W04"   # mirror of PM1 for LL-A
    finally:
        w.close()
