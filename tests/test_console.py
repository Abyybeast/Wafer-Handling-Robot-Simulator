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
    assert len(v.card_rects) == len(v.callouts) == 3
    for r in v.card_rects:
        assert not r.intersects(tool)
    for i, a in enumerate(v.card_rects):          # cards do not overlap each other either
        for b in v.card_rects[i + 1:]:
            assert not a.intersects(b)
