"""WHR host console: desktop operator console for the virtual wafer handling robot over SECS/GEM.

Pages: Overview (3D tool, KPIs, lot control, alarms), Lots (history and placement charts), Alarms (diagnosis,
active and past alarms, definitions), SECS log (every message, filter, CSV), Equipment (constants, status
variables, GEM model). The HostService runs in background threads; this window reads its updates from a queue on a
GUI timer, and sends commands from worker threads so the window never waits on the link.
"""
from __future__ import annotations

import math
import queue
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import pyvista as pv
from PySide6.QtCore import QLocale, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from wafer_sim import cluster, params

from .. import gem_model as gm
from . import theme as T
from .scene import ISO, ToolScene, style_plotter
from .widgets import (Card, Chart, EventList, Gauge, InfoRow, KpiCard, ModuleTile, Segmented, View3D, WaferMap, muted,
                      shadow)

AUTHOR = "Afif Cahya Kautsar"
FAULT_TEXT = {"NONE": "None", "TEACH": "Mis-taught PM2 (+0.30, -0.15 mm)", "OFFCENTER": "Off-centre wafers (0.5 mm)",
              "PADWEAR": "Pad wear (mu 0.30 to 0.22)", "DRIFT": "Theta encoder drift (20 mdeg/min)"}
DIAG_TEXT = {"NONE": "No diagnostic alarm", "TEACH": "Mis-taught station", "OFFCENTER": "Wafers arrive off centre",
             "PADWEAR": "Pad friction too low", "DRIFT": "Theta encoder drift", "UNKNOWN": "Placement error, cause unclear"}
HCACK = {0: "accepted", 1: "invalid command", 2: "cannot perform now", 3: "parameter invalid", 4: "accepted",
         5: "already in that state", 6: "no such object", -1: "no answer"}


class Bridge(QObject):
    done = Signal(str, object)


def logo_pixmap(size=30) -> QPixmap:
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(T.ACCENT))
    p.drawRoundedRect(0, 0, size, size, 8, 8)
    p.setBrush(QColor("white"))
    p.drawEllipse(size * 0.22, size * 0.22, size * 0.56, size * 0.56)
    p.setBrush(QColor(T.ACCENT))
    p.drawEllipse(size * 0.38, size * 0.38, size * 0.24, size * 0.24)
    p.end()
    return pm


def table(headers, stretch_last=True) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.setFocusPolicy(Qt.NoFocus)
    h = t.horizontalHeader()
    h.setSectionResizeMode(QHeaderView.ResizeToContents)
    h.setStretchLastSection(stretch_last)
    h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    return t


def cell(text, align=Qt.AlignLeft, colour=None) -> QTableWidgetItem:
    it = QTableWidgetItem(str(text))
    it.setTextAlignment(align | Qt.AlignVCenter)
    if colour:
        it.setForeground(QColor(colour))
    return it


# Equipment constants that only the virtual tool has: SimSpeed paces the emulator's model clock. A real tool has no
# such constant, so the operator view leaves its row out.
EMULATOR_ONLY_EC = {2004}
# The robot in the CAD is single-arm. The GEM model keeps a dual-arm mode for the throughput study
# (python -m wafer_gem lot --arm DUAL), but the console monitors the tool that exists, so it hides that mode.
MODEL_ONLY_SV = {1104}                     # ArmMode
MODEL_ONLY_RCMD = {"SET_ARM_MODE"}


class Console(QMainWindow):
    def __init__(self, svc, operator_view: bool = False):
        super().__init__()
        self.svc = svc
        # operator_view: the console as it would run a real tool. The emulator-only controls (simulation speed, fault
        # injection, the SimSpeed constant) are hidden and model time is shown as lot time.
        self.operator_view = operator_view
        self.q = svc.subscribe()
        self.bridge = Bridge()
        self.bridge.done.connect(self._on_done)
        self.P = params.load()
        self.stations = [dict(name=s["name"], kind=s["kind"], angle=s["angle_deg"]) for s in params.stations()]
        self.tol = self.P["tol_place"] * 1e3
        self.margin_lim = 100.0 * (1.0 - 1.0 / self.P["slip_margin"])
        self.ec_defs = {c.id: c for c in gm.EQUIPMENT_CONSTANTS}
        self._reset_lot("", 0)
        self.lots: list[dict] = []
        self.sv: dict = {}
        self.ec: dict = {}
        self.link = "DISCONNECTED"
        self.arm_mode = "SINGLE"
        self.n_msg = 0
        self.msgs: list[dict] = []
        self.alarm_rows: list[dict] = []
        self.setWindowTitle("WHR Control — host console")
        self.setWindowIcon(QIcon(logo_pixmap(64)))
        self.resize(1680, 1000)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(16, 10, 16, 4)
        lay.setSpacing(10)
        lay.addWidget(self._topbar())
        self.pages = QStackedWidget()
        lay.addWidget(self.pages, 1)
        for build in (self._page_overview, self._page_lots, self._page_alarms, self._page_log, self._page_equipment):
            # each page keeps a minimum layout size; a smaller window scrolls instead of squeezing or cutting it
            page = build()
            page.setMinimumSize(1180, 640)
            sc = QScrollArea()
            sc.setWidget(page)
            sc.setWidgetResizable(True)
            sc.setFrameShape(QFrame.NoFrame)
            sc.setStyleSheet("QScrollArea { background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }")
            self.pages.addWidget(sc)
        self._statusbar()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._pump)
        self.timer.start(33)
        self._last_tick = time.perf_counter()
        self._last_refresh = 0.0
        self._force_refresh = False
        self._last_event = None
        self._sv_names = {v.name for v in gm.STATUS_VARIABLES}
        self._refresh_all()

    # ------------------------------------------------------------------ layout
    def _topbar(self):
        bar = QFrame()
        bar.setObjectName("topbar")
        shadow(bar, 20, 3, 14)
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 7, 14, 7)
        h.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(30))
        brand = QLabel("WHR Control")
        brand.setObjectName("brand")
        h.addWidget(logo)
        h.addWidget(brand)
        h.addSpacing(30)
        self.nav = []
        for i, name in enumerate(("Overview", "Lots", "Alarms", "SECS log", "Equipment")):
            b = QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.clicked.connect(lambda _=False, k=i: self._go(k))
            b.setMinimumWidth(QFontMetrics(T.font(10, 600)).horizontalAdvance(name + ("  (00)" if name == "Alarms" else ""))
                              + 34)
            h.addWidget(b)
            self.nav.append(b)
        self.nav_alarm_badge = self.nav[2]
        h.addStretch(1)
        self.e10_pill = QLabel()
        self.e10_pill.setFont(T.font(9))
        self.e10_pill.setToolTip("SEMI E10 equipment state, from the process state and the active fault alarms:\n"
                                 "Productive = running a lot; Standby = idle or paused, no fault alarm;\n"
                                 "Unscheduled down = not running with a fault alarm (5001 to 5004) standing;\n"
                                 "the tool clears its alarms when the next lot starts")
        h.addWidget(self.e10_pill)
        h.addSpacing(14)
        self.link_pill = QLabel()
        self.link_pill.setFont(T.font(9))
        h.addWidget(self.link_pill)
        h.addSpacing(8)
        av = QLabel("AK")
        av.setAlignment(Qt.AlignCenter)
        av.setFixedSize(30, 30)
        av.setStyleSheet(f"background:{T.INK}; color:white; border-radius:15px; font-weight:600; font-size:8.5pt;")
        h.addWidget(av)
        who = QLabel(AUTHOR)
        who.setFont(T.font(9.5))
        h.addWidget(who)
        return bar

    def _go(self, k):
        for i, b in enumerate(self.nav):
            b.setChecked(i == k)
        self.pages.setCurrentIndex(k)
        self._refresh_all()

    def _page_overview(self):
        page = QWidget()
        g = QGridLayout(page)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(10)
        # header
        head = QVBoxLayout()
        head.setSpacing(2)
        crumbs = muted(("" if self.operator_view else "Virtual tool   /   ")
                       + "Cluster tool, 3 PM + 2 LL   /   Transfer robot", 9)
        title = QLabel("Tool Overview")
        title.setFont(T.font(19, 500))
        head.addWidget(crumbs)
        head.addWidget(title)
        hrow = QHBoxLayout()
        hrow.addLayout(head)
        hrow.addStretch(1)
        self.chip_lot = QLabel()
        self.chip_lot.setStyleSheet(f"background:white; border:1px solid {T.LINE}; border-radius:10px; padding:6px 12px;")
        self.chip_lot.setFont(T.font(9.5))
        hrow.addWidget(self.chip_lot, 0, Qt.AlignBottom)
        g.addLayout(hrow, 0, 0)
        # hero: 3D view
        hero = Card(pad=10)
        shadow(hero)
        self.plotter = pv.Plotter(off_screen=True, window_size=(1000, 620))
        style_plotter(self.plotter)
        self.scene = ToolScene(self.plotter, self.stations, self.P["r_ret"], self.P["r_st"])
        self.view = View3D(self.plotter)
        hl = QHBoxLayout()
        hl.setSpacing(10)
        side = QVBoxLayout()
        side.setSpacing(8)
        self.view_btns = {}
        for key, text in (("iso", "3D"), ("top", "Top"), ("front", "Front")):
            b = QPushButton(text)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setChecked(key == "iso")
            b.setFixedSize(54, 40)
            b.clicked.connect(lambda _=False, k=key: self._set_view(k))
            side.addWidget(b)
            self.view_btns[key] = b
        side.addStretch(1)
        side.addWidget(muted("drag to\nrotate", 7.5))
        hl.addLayout(side)
        hl.addWidget(self.view, 1)
        hero.body.addLayout(hl)
        g.addWidget(hero, 1, 0)
        # module row: each load lock, process module and the transfer robot, as the tool reports them
        mods = Card(pad=9)
        shadow(mods, 18, 3, 12)
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        self.tiles = {}
        for st in [s_ for s_ in self.stations if s_["kind"] == "LL"] + [s_ for s_ in self.stations if s_["kind"] == "PM"]:
            self.tiles[st["name"]] = ModuleTile(st["name"])
        self.tiles["TM"] = ModuleTile("TM robot")
        for name, t in self.tiles.items():
            if name.startswith("LL"):
                t.setToolTip(f"{name} takes a lot's 25 wafers in and out: each wafer leaves its slot, goes to a chamber\n"
                             "and comes back to the same slot, so the box goes home in its order. The two load locks\n"
                             "take turns lot by lot: one serves the robot at vacuum while the other is emptied and\n"
                             "takes the next box.")
        for t in self.tiles.values():
            mrow.addWidget(t)
        mods.body.addLayout(mrow)
        mods.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        g.addWidget(mods, 2, 0)
        # bottom row: KPIs + slot map
        # one row, so the 3D view gets the height (the per-wafer charts are on the Lots page)
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.k_wph = KpiCard("Throughput", "wafers/h", f"last {gm.THROUGHPUT_WAFERS} wafers")
        self.k_err = KpiCard("Placement error", "mm", "last wafer at a PM", "ok")
        self.k_fm = KpiCard("Friction margin", "%", "last loaded move", "grad")
        for k in (self.k_wph, self.k_err, self.k_fm):
            shadow(k, 18, 3, 12)
            bottom.addWidget(k, 10)
        self.act_sub = muted("no lot yet", 9)
        act = Card("Slot map", right=self.act_sub)
        shadow(act, 18, 3, 12)
        self.wmap = WaferMap()
        self.wmap.setFixedHeight(32)
        act.body.addWidget(self.wmap)
        leg = QHBoxLayout()
        leg.setSpacing(10)
        for name, col in (("Waiting", "#e9e4dd"), ("On blade", "#f6c4a5"), ("In PM", T.ACCENT), ("Done", T.OK),
                          ("Alarm", T.BAD)):
            lb = QLabel(f"<span style='color:{col}'>●</span> <span style='color:{T.MUTED}'>{name}</span>")
            lb.setFont(T.font(8.5))
            leg.addWidget(lb)
        leg.addStretch(1)
        act.body.addLayout(leg)
        bottom.addWidget(act, 17)
        g.addLayout(bottom, 3, 0)
        # right column
        right = QVBoxLayout()
        right.setSpacing(10)
        ctl = self._control_card()
        ctl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        right.addWidget(ctl)
        prog = Card("Lot progress")
        shadow(prog, 18, 3, 12)
        self.gauge = Gauge()
        self.gauge.setFixedHeight(96)
        prog.body.addWidget(self.gauge)
        self.rows = {}
        for key, label, glyph in (("state", "Process state", "◉"), ("wafers", "Wafers back in load lock", "◎"),
                                  ("time", "Lot time" if self.operator_view else "Model time", "◷"),
                                  ("diag", "Diagnosis", "⚑")):
            r = InfoRow(label, glyph)
            prog.body.addWidget(r)
            self.rows[key] = r
        prog.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        right.addWidget(prog)
        ev = Card("Alarms & events")
        shadow(ev, 18, 3, 12)
        self.events = EventList()
        ev.body.addWidget(self.events, 1)
        right.addWidget(ev, 1)
        rw = QWidget()
        rw.setLayout(right)
        rw.setFixedWidth(390)
        g.addWidget(rw, 0, 1, 4, 1)
        g.setRowStretch(1, 1)
        g.setRowStretch(2, 0)
        g.setRowStretch(3, 0)
        g.setColumnStretch(0, 1)
        return page

    def _control_card(self):
        c = Card("Lot control")
        shadow(c, 18, 3, 12)
        r1 = QHBoxLayout()
        self.e_lot = QLineEdit("LOT-001")
        self.e_n = QSpinBox()
        self.e_n.setRange(1, 50)
        self.e_n.setValue(25)
        self.e_n.setSuffix(" wafers")
        r1.addWidget(self.e_lot, 3)
        r1.addWidget(self.e_n, 2)
        c.body.addLayout(r1)
        self.b_start = QPushButton("Start lot")
        self.b_start.setObjectName("primary")
        self.b_start.setMinimumHeight(34)
        self.b_start.setToolTip("S2F41 START with LOTID and NWAFERS")
        self.b_start.clicked.connect(self._start)
        c.body.addWidget(self.b_start)
        r2 = QHBoxLayout()
        self.b_pause = QPushButton("Pause")
        self.b_resume = QPushButton("Resume")
        self.b_stop = QPushButton("Stop")
        self.b_abort = QPushButton("Abort")
        self.b_abort.setObjectName("danger")
        for b, cmd in ((self.b_pause, "PAUSE"), (self.b_resume, "RESUME"), (self.b_stop, "STOP")):
            b.clicked.connect(lambda _=False, k=cmd: self._rcmd(k))
            b.setToolTip(f"S2F41 {cmd}")
            r2.addWidget(b)
        self.b_abort.clicked.connect(self._abort)
        r2.addWidget(self.b_abort)
        c.body.addLayout(r2)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        lab_speed = muted("Speed", 9)
        grid.addWidget(lab_speed, 0, 0)
        self.seg_speed = Segmented([("1", "1×"), ("20", "20×"), ("60", "60×"), ("200", "200×")], "20")
        self.seg_speed.changed.connect(lambda k: self._set_ec(2004, float(k)))
        grid.addWidget(self.seg_speed, 0, 1)
        lab_fault = muted("Fault", 9)
        grid.addWidget(lab_fault, 1, 0)
        self.c_fault = QComboBox()
        for k in gm.FAULTS:
            self.c_fault.addItem(FAULT_TEXT[k], k)
        self.c_fault.setToolTip("Emulator only: S2F41 INJECT_FAULT, applies to the next lot")
        self.c_fault.activated.connect(lambda _i: self._rcmd("INJECT_FAULT", {"FAULT": self.c_fault.currentData()}))
        grid.addWidget(self.c_fault, 1, 1)
        if self.operator_view:                               # emulator-only: a real tool has neither
            for wd in (lab_speed, self.seg_speed, lab_fault, self.c_fault):
                wd.hide()
        grid.setColumnStretch(1, 1)
        c.body.addLayout(grid)
        self.l_cmd = muted("", 8.5)
        c.body.addWidget(self.l_cmd)
        return c

    def _page_lots(self):
        page = QWidget()
        g = QGridLayout(page)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(14)
        title = QLabel("Lots")
        title.setFont(T.font(22, 500))
        g.addWidget(title, 0, 0, 1, 2)
        c1 = Card("Placement error per wafer, current lot")
        self.ch_err = Chart("wafer number in the lot", "placement error (mm)")
        c1.body.addWidget(self.ch_err)
        c2 = Card("AWC reading at each PM put, current lot")
        self.ch_awc = Chart(("lot" if self.operator_view else "model") + " time (s)", "AWC offset (mm)")
        c2.body.addWidget(self.ch_awc)
        c3 = Card("Lot history")
        self.t_lots = table(["Lot", "Started", "Result", "Wafers back", "Throughput (1/h)",
                             ("Lot" if self.operator_view else "Model") + " time (s)", "Alarms",
                             "Diagnosis"])
        c3.body.addWidget(self.t_lots)
        for c in (c1, c2, c3):
            shadow(c, 18, 3, 12)
        g.addWidget(c1, 1, 0)
        g.addWidget(c2, 1, 1)
        g.addWidget(c3, 2, 0, 1, 2)
        g.setRowStretch(1, 3)
        g.setRowStretch(2, 2)
        return page

    def _page_alarms(self):
        page = QWidget()
        g = QGridLayout(page)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(14)
        title = QLabel("Alarms")
        title.setFont(T.font(22, 500))
        g.addWidget(title, 0, 0, 1, 2)
        d = Card("Diagnosis for the current lot")
        self.diag_title = QLabel("No diagnostic alarm")
        self.diag_title.setFont(T.font(17, 600))
        self.diag_text = QLabel("The root cause is read from the pattern of a lot's alarms, root-cause alarms first: "
                                "a slipped wafer also arrives off centre, and encoder drift also misplaces wafers.")
        self.diag_text.setWordWrap(True)
        self.diag_text.setObjectName("muted")
        d.body.addWidget(self.diag_title)
        d.body.addWidget(self.diag_text)
        d.body.addStretch(1)
        a = Card("Alarm history")
        self.t_alarms = table(["Time", "Lot", ("Lot" if self.operator_view else "Model") + " t (s)", "ALID", "Name",
                               "State"])
        a.body.addWidget(self.t_alarms)
        defs = Card("Alarm definitions (S5F1, enabled by S5F3)")
        t = table(["ALID", "Name", "Raised when", "Fault it points to"])
        for al in gm.ALARMS:
            r = t.rowCount()
            t.insertRow(r)
            for k, v in enumerate((al.id, al.name, al.threshold, al.scenario.capitalize())):
                t.setItem(r, k, cell(v))
        t.setWordWrap(True)
        t.horizontalHeader().setStretchLastSection(False)
        t.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        t.resizeRowsToContents()
        defs.body.addWidget(t)
        for c in (d, a, defs):
            shadow(c, 18, 3, 12)
        g.addWidget(d, 1, 0)
        g.addWidget(defs, 1, 1)
        g.addWidget(a, 2, 0, 1, 2)
        g.setColumnStretch(0, 2)
        g.setColumnStretch(1, 3)
        g.setRowStretch(1, 2)
        g.setRowStretch(2, 3)
        return page

    def _page_log(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)
        row = QHBoxLayout()
        title = QLabel("SECS message log")
        title.setFont(T.font(22, 500))
        row.addWidget(title)
        row.addStretch(1)
        self.e_filter = QLineEdit()
        self.e_filter.setPlaceholderText("Filter: S6F11, S5F1, WaferPlaced …")
        self.e_filter.setFixedWidth(320)
        self.e_filter.textChanged.connect(lambda _t: self._refresh_log(force=True))
        row.addWidget(self.e_filter)
        self.seg_polls = Segmented([("hide", "Hide S1F3 polls"), ("show", "Show all")], "hide", obj="chip")
        self.seg_polls.changed.connect(lambda _k: self._refresh_log(force=True))
        row.addWidget(self.seg_polls)
        for name in ("messages", "events", "alarms", "sv", "commands"):
            b = QPushButton(f"Export {name}")
            b.clicked.connect(lambda _=False, k=name: self._export(k))
            row.addWidget(b)
        v.addLayout(row)
        c = Card()
        self.t_log = table(["Time", "", "Message", "Content"])
        self.t_log.setWordWrap(False)
        self.t_log.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        c.body.addWidget(self.t_log)
        shadow(c, 18, 3, 12)
        v.addWidget(c, 1)
        self._log_shown = -1
        return page

    def _page_equipment(self):
        page = QWidget()
        g = QGridLayout(page)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(14)
        title = QLabel("Equipment")
        title.setFont(T.font(22, 500))
        g.addWidget(title, 0, 0, 1, 2)
        ec = Card("Equipment constants (S2F13 read, S2F15 write)")
        self.ec_edit = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        for i, h in enumerate(("ECID", "Name", "Value", "Range", "")):
            lab = muted(h, 8.5)
            grid.addWidget(lab, 0, i)
        shown = [c for c in gm.EQUIPMENT_CONSTANTS if not (self.operator_view and c.id in EMULATOR_ONLY_EC)]
        for r, cdef in enumerate(shown, start=1):
            grid.addWidget(QLabel(str(cdef.id)), r, 0)
            nm = QLabel(f"{cdef.name}  <span style='color:{T.MUTED}'>{cdef.unit}</span>")
            nm.setToolTip(cdef.desc)
            grid.addWidget(nm, r, 1)
            sp = QDoubleSpinBox()
            sp.setLocale(QLocale.c())
            sp.setDecimals(2)
            sp.setRange(cdef.lo, cdef.hi)
            sp.setValue(cdef.default)
            sp.setFixedWidth(110)
            grid.addWidget(sp, r, 2)
            grid.addWidget(muted(f"{cdef.lo:g} to {cdef.hi:g}", 8.5), r, 3)
            b = QPushButton("Write")
            b.clicked.connect(lambda _=False, k=cdef.id, s=sp: self._set_ec(k, s.value()))
            grid.addWidget(b, r, 4)
            self.ec_edit[cdef.id] = sp
        grid.setColumnStretch(1, 1)
        ec.body.addLayout(grid)
        ec.body.addStretch(1)
        sv = Card("Status variables (S1F3, polled 4 times a second)")
        self.t_sv = table(["SVID", "Name", "Value", "Unit"])
        self.sv_shown = [v for v in gm.STATUS_VARIABLES if v.id not in MODEL_ONLY_SV]
        for v in self.sv_shown:
            r = self.t_sv.rowCount()
            self.t_sv.insertRow(r)
            self.t_sv.setItem(r, 0, cell(v.id))
            it = cell(v.name)
            it.setToolTip(v.desc)
            self.t_sv.setItem(r, 1, it)
            self.t_sv.setItem(r, 2, cell("–", Qt.AlignRight))
            self.t_sv.setItem(r, 3, cell(v.unit, colour=T.MUTED))
        sv.body.addWidget(self.t_sv)
        ce = Card("Collection events (S6F11; reports set up by S2F33, S2F35, S2F37)")
        tce = table(["CEID", "Event", "Report data"])
        names = {v.id: v.name for v in gm.STATUS_VARIABLES + gm.DATA_VALUES}
        for ceid, (nm, dvs) in gm.COLLECTION_EVENTS.items():
            r = tce.rowCount()
            tce.insertRow(r)
            for k, val in enumerate((ceid, nm, ", ".join(names[i] for i in dvs) or "–")):
                tce.setItem(r, k, cell(val))
        ce.body.addWidget(tce)
        rc = Card("Remote commands (S2F41, ONLINE-REMOTE only)")
        trc = table(["RCMD", "Parameters"])
        hidden = MODEL_ONLY_RCMD | ({"INJECT_FAULT"} if self.operator_view else set())
        for nm, prm in ((n, p) for n, p in gm.REMOTE_COMMANDS.items() if n not in hidden):
            r = trc.rowCount()
            trc.insertRow(r)
            trc.setItem(r, 0, cell(nm))
            trc.setItem(r, 1, cell(", ".join(prm) or "–"))
        rc.body.addWidget(trc)
        for c in (ec, sv, ce, rc):
            shadow(c, 18, 3, 12)
        g.addWidget(ec, 1, 0)
        g.addWidget(sv, 1, 1)
        g.addWidget(ce, 2, 0)
        g.addWidget(rc, 2, 1)
        g.setRowStretch(1, 1)
        g.setRowStretch(2, 1)
        return page

    def _statusbar(self):
        sb = self.statusBar()
        self.st_left = QLabel("")
        self.st_right = QLabel(f"{AUTHOR}  ·  secsgem 0.3.0  ·  HSMS {self.svc.host.settings.address}:"
                               f"{self.svc.host.settings.port}")
        sb.addWidget(self.st_left, 1)
        sb.addPermanentWidget(self.st_right)

    # ------------------------------------------------------------------ commands
    def _async(self, label, fn):
        def run():
            try:
                res = fn()
            except Exception as exc:                          # noqa: BLE001
                res = exc
            self.bridge.done.emit(label, res)
        threading.Thread(target=run, daemon=True).start()

    def _rcmd(self, name, prm=None):
        self._async(name, lambda: self.svc.command(name, {k: str(v) for k, v in (prm or {}).items()}))

    def _set_ec(self, ecid, value):
        self._async(f"EC {ecid}", lambda: self.svc.set_ec(ecid, value))

    def _start(self):
        lot = self.e_lot.text().strip() or "LOT"
        self._rcmd("START", {"LOTID": lot, "NWAFERS": self.e_n.value()})
        import re
        m = re.match(r"^(.*?)(\d+)$", lot)
        if m:
            self.e_lot.setText(m.group(1) + str(int(m.group(2)) + 1).zfill(len(m.group(2))))

    def _abort(self):
        if QMessageBox.question(self, "Abort lot", f"Abort lot {self.lot['id']}? Wafers stay where they are.") \
                == QMessageBox.Yes:
            self._rcmd("ABORT")

    def _on_done(self, label, res):
        if isinstance(res, Exception):
            self.l_cmd.setText(f"{label}: failed, {res}")
            return
        if label.startswith("EC"):
            self.l_cmd.setText(f"{label} written: EAC {res} ({'accepted' if res == 0 else 'rejected'})")
        else:
            self.l_cmd.setText(f"{label}: HCACK {res}, {HCACK.get(res, '?')}")

    def _export(self, table_name):
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", f"whr_{table_name}.csv", "CSV (*.csv)")
        if path:
            self.svc.export(table_name, path)
            self.st_left.setText(f"wrote {path}")

    def _set_view(self, key):
        for k, b in self.view_btns.items():
            b.setChecked(k == key)
        cam = {"iso": ISO,
               "top": [(0.0, 0.0, 4.6), (0.0, 0.0, -0.2), (0, 1, 0)],
               "front": [(0.0, -4.2, 0.35), (0.0, 0.0, -0.25), (0, 0, 1)]}[key]
        self.plotter.camera_position = cam
        self.plotter.camera.view_angle = 30
        self.view.need_fit = True
        self.view.dirty = True

    # ------------------------------------------------------------------ model of what the host knows
    def _reset_lot(self, lot_id, size):
        self.lot = dict(id=lot_id, size=size, waf={}, places=[], awc=[], alarms=[], diag=["NONE", "no diagnostic alarm"],
                        back=set(), t0=time.time(), arm=getattr(self, "arm_mode", "SINGLE"), done=False, active={},
                        ll="", out=0, blade=[], last="", stopped=False, moves=0,
                        pm={s["name"]: dict(state="idle", wafer=None, t0=0.0, T=0.0, n=0, err=None, alarm=None)
                            for s in self.stations if s["kind"] == "PM"})

    def _pump(self):
        n = 0
        changed = False
        while n < 400:
            try:
                m = self.q.get_nowait()
            except queue.Empty:
                break
            n += 1
            changed = True
            k = m["kind"]
            if k == "sv":
                self.sv = m["sv"]
            elif k == "event":
                self._on_event(m)
            elif k == "alarm":
                self._on_alarm(m)
            elif k == "message":
                self.n_msg += 1
                self.msgs.append(m)
                del self.msgs[:-3000]
            elif k == "link":
                self.link = m["link"]
            elif k == "ec":
                self.ec = {int(a): b for a, b in m["ec"].items()}
        now = time.perf_counter()
        dt, self._last_tick = now - self._last_tick, now
        if self.scene.tick(min(dt, 0.1)):
            self.view.dirty = True
        if self.pages.currentIndex() == 0 and self.view.dirty:
            self._update_callouts()
            self.view.render()
        if changed and (self._force_refresh or now - self._last_refresh > 0.25):   # widgets at 4 Hz, 3D at 30 Hz
            self._last_refresh = now
            self._force_refresh = False
            self._refresh_all()

    def _on_event(self, e):
        d, name, t = e["data"], e["name"], float(e.get("t_sim") or 0)
        # each report carries the status variables as they were at the event: newer than the last 4 Hz poll
        self.sv = dict(self.sv, **{k: v for k, v in d.items() if k in self._sv_names})
        if name in ("LotStarted", "LotCompleted", "AlarmSet", "AlarmCleared"):
            self._force_refresh = True             # a state change is shown at once, never half old, half new
        L = self.lot
        if name == "LotStarted":
            self._reset_lot(d.get("LotID", ""), int(d.get("LotSize") or 0))
            L = self.lot
            L["arm"] = d.get("ArmMode", self.arm_mode)
            L["ll"] = d.get("Station") or next((s["name"] for s in self.stations if s["kind"] == "LL"), "")
            self.scene.reset()
            self.scene.set_dual(L["arm"] == "DUAL")
            for i in range(1, L["size"] + 1):
                L["waf"][i] = "wait"
            self.lots.append(dict(id=L["id"], start=datetime.now().strftime("%H:%M:%S"), arm=L["arm"], size=L["size"],
                                  wph=None, t=None, alarms=[], diag="–", result="running", back=0))
            self.events.push("info", f"Lot {L['id']} started", f"{L['size']} wafers in {L['ll'] or 'the load lock'}",
                             datetime.now().strftime("%H:%M:%S"))
        elif name == "WaferPicked":
            w, st = int(d.get("WaferID") or 0), d.get("Station", "")
            L["waf"][w] = "out" if L["waf"].get(w) != "alarm" else "alarm"
            L["blade"].append(w)
            L["moves"] += 1
            L["last"] = f"got W{w:02d} from {st} at {self._mmss(t)}"
            if st in L["pm"]:
                L["pm"][st].update(state="idle", wafer=None)
            else:
                L["out"] += 1
            self.scene.pick(st, w)
        elif name == "WaferPlaced":
            w, st = int(d.get("WaferID") or 0), d.get("Station", "")
            if w in L["blade"]:
                L["blade"].remove(w)
            L["moves"] += 1
            L["last"] = f"put W{w:02d} in {st} at {self._mmss(t)}"
            err = float(d.get("PositionError") or 0)
            if st in L["pm"]:
                L["pm"][st].update(state="loading", wafer=w, err=err)
            if st.startswith("PM"):
                # The tool sends alarm 5003 once per lot; every later wafer that lands outside the tolerance is
                # found here, from the error the tool reports with the hand-off.
                if err > self.tol:
                    L["waf"][w] = "alarm"
                    self.scene.set_ring(st, "alarm")
                elif L["waf"].get(w) != "alarm":
                    L["waf"][w] = "pm"
                L["places"].append((w, st, err, t))
                L["awc"].append((t, float(d.get("AwcRadial") or 0), float(d.get("AwcTangential") or 0)))
            else:
                L["back"].add(w)
                if L["waf"].get(w) != "alarm":
                    L["waf"][w] = "done"
            self.scene.place(st, w)
        elif name == "ProcessStarted":
            st = d.get("Station", "")
            if st in L["pm"]:
                L["pm"][st].update(state="proc", wafer=int(d.get("WaferID") or 0), t0=t, T=float(d.get("ProcessTime") or 0))
        elif name == "ProcessCompleted":
            st = d.get("Station", "")
            if st in L["pm"]:
                m = L["pm"][st]
                m.update(state="done", n=m["n"] + 1)
                if m["alarm"] is None:
                    self.scene.set_ring(st, "done")
                    self.view.dirty = True
        elif name == "AlarmSet":
            alid, st = int(d.get("AlarmID") or 0), d.get("Station", "")
            L["alarms"].append((alid, st))
            if alid != 5005:                   # 5005 is a warning about a move, not a fault of a module or a wafer
                if st in L["pm"]:
                    L["pm"][st]["alarm"] = alid
                if alid == 5002:               # a slip happens on the blade, between two stations
                    for w in L["blade"]:
                        L["waf"][w] = "alarm"
                elif L["places"] and L["places"][-1][1] == st:
                    L["waf"][L["places"][-1][0]] = "alarm"
                if st.startswith("PM"):
                    self.scene.set_ring(st, "alarm")
                    self.view.dirty = True
        elif name == "LotCompleted":
            L["done"] = True
            L["stopped"] = len(L["back"]) < L["size"]
            for m in L["pm"].values():                     # a stopped lot leaves wafers where they are
                if L["stopped"] and m["state"] in ("loading", "proc"):
                    m["state"] = "held"
            if self.lots:
                lo = self.lots[-1]
                lo.update(wph=self._wph() or None, t=self.sv.get("SimTime"), alarms=sorted({a for a, _ in L["alarms"]}),
                          diag=DIAG_TEXT.get(L["diag"][0], L["diag"][0]), back=len(L["back"]),
                          result="stopped" if L["stopped"] else "completed")
            n_back = len(L["back"])
            if L["stopped"]:
                head, note = f"Lot {L['id']} stopped", f"{n_back} of {L['size']} wafers back in {L['ll'] or 'the load lock'}"
            else:
                head = f"Lot {L['id']} completed"
                note = f"{n_back} wafers" + (f", {self._wph():.1f} wafers/h" if self._wph() else "")
            self.events.push("ok" if not L["alarms"] else "warn", head, note, datetime.now().strftime("%H:%M:%S"))
        if e.get("diagnosis"):
            L["diag"] = e["diagnosis"]
        self._last_event = (name, t)             # shown by the next refresh, with the widgets it belongs to

    def _on_alarm(self, a):
        L = self.lot
        if a["state"] == "SET":
            L["active"][a["alid"]] = a
            kind = "warn" if a["alid"] == 5005 else "alarm"
            self.events.push(kind, f"{a['alid']} {a['name']}", a["text"], datetime.now().strftime("%H:%M:%S"))
        else:
            L["active"].pop(a["alid"], None)
        self.alarm_rows.append(dict(a, wall=datetime.now().strftime("%H:%M:%S"), lot=L["id"]))
        if self.lots and a["state"] == "SET":
            self.lots[-1]["alarms"] = sorted(set(self.lots[-1]["alarms"]) | {a["alid"]})

    # ------------------------------------------------------------------ refresh
    def _refresh_all(self):
        self._refresh_header()
        i = self.pages.currentIndex()
        if i == 0:
            self._refresh_overview()
        elif i == 1:
            self._refresh_lots()
        elif i == 2:
            self._refresh_alarms()
        elif i == 3:
            self._refresh_log()
        elif i == 4:
            self._refresh_equipment()

    def _wph(self):
        """Throughput SV: 0 (shown as a dash) until 12 wafers are back (gm.THROUGHPUT_WAFERS)."""
        return float(self.sv.get("Throughput") or 0)

    def _fm_min(self):
        """Lowest friction margin of the loaded moves of this lot, or None before the first loaded move. The
        margin of the last move alone hides the worst one: an extension (68 % of mu_s g) follows every turn."""
        v = self.sv.get("FrictionMarginMin")
        return float(v) if self.lot["id"] and isinstance(v, (int, float)) and v < 100.0 else None

    def _bound(self):
        """(name, WPH) of the throughput bound for the tool's present constants, from the planned move times."""
        key = tuple(self.ec.get(k) for k in (2001, 2002, 2003))
        if key != getattr(self, "_bound_key", None):
            P = gm.lot_params({k: v for k, v in self.ec.items() if v is not None}, "SINGLE", "NONE", 25)
            pm, rb = cluster.bounds(P)[:2]
            self._bound_key, self._bound_val = key, (("PM-bound", pm) if pm <= rb else ("robot-bound", rb))
        return self._bound_val

    @staticmethod
    def _mmss(t):
        return f"{int(t // 60)}:{int(t % 60):02d}"

    def e10_state(self):
        """SEMI E10 state from what the host knows: the process state and the fault alarms standing (5005 is a
        warning, not a fault). Returns (state, colour)."""
        if self.link != "ONLINE-REMOTE":
            return "–", T.MUTED                       # no link: the host cannot know the state
        st = self.sv.get("ProcessState", "IDLE") or "IDLE"
        fault = any(a in (5001, 5002, 5003, 5004) for a in self.lot["active"])
        if st == "RUNNING":
            return "Productive", T.ACCENT
        if st == "ALARM" or fault:
            return "Unscheduled down", T.BAD
        return "Standby", T.OK

    def _refresh_header(self):
        e10, ecol = self.e10_state()
        self.e10_pill.setText(f"<span style='color:{T.MUTED}'>E10</span>&nbsp;&nbsp;"
                              f"<span style='color:{ecol}'>●</span>&nbsp;{e10}")
        ok = self.link == "ONLINE-REMOTE"
        col = T.OK if ok else (T.BAD if self.link == "DISCONNECTED" else T.WARN)
        txt = "HSMS communicating · ONLINE-REMOTE" if ok else f"HSMS {self.link.lower()}"
        self.link_pill.setText(f"<span style='color:{col}'>●</span>&nbsp; {txt}")
        n = len(self.lot["active"])
        self.nav[2].setText(f"Alarms  ({n})" if n else "Alarms")
        st = self.sv.get("ProcessState", "IDLE") or "IDLE"
        running = st in ("RUNNING", "PAUSED")
        self.b_start.setEnabled(ok and not running)
        self.b_pause.setEnabled(ok and st == "RUNNING")
        self.b_resume.setEnabled(ok and st == "PAUSED")
        self.b_stop.setEnabled(ok and running)
        self.b_abort.setEnabled(ok and running)
        self.c_fault.setEnabled(ok and not running)
        if self._last_event is not None:
            name, t = self._last_event
            self.st_left.setText(f"messages {self.n_msg}   ·   last event {name} at t = {t:.1f} s")
            self._last_event = None

    def _update_callouts(self):
        sv = self.sv
        fm = self._fm_min()
        err = float(sv.get("LastPlaceError") or 0)
        last_pm = self.lot["places"][-1][1] if self.lot["places"] else "PM2"
        s = next(x for x in self.stations if x["name"] == last_pm)
        a = math.radians(s["angle"])
        pm_xyz = (self.P["r_st"] * math.cos(a), self.P["r_st"] * math.sin(a), 0.33)
        wph = self._wph()
        self.view.callouts = [
            dict(title="Throughput", sub=f"last {gm.THROUGHPUT_WAFERS} wafers" if wph else f"after {gm.THROUGHPUT_WAFERS} wafers",
                 value=f"{wph:.1f}" if wph else "–",
                 unit="wafers/h",
                 anchor=(0.0, 0.0, 0.16), side="l", dy=0),
            dict(title="Friction margin", sub=f"lowest this lot, limit {self.margin_lim:.0f} %",
                 value="–" if fm is None else f"{fm:.1f}", unit="%", bad=fm is not None and fm < self.margin_lim - 1e-3,
                 anchor=(-0.15, -0.25, 0.12), side="l", dy=0),
            dict(title=f"Placement error, {last_pm}", sub=f"tolerance {self.tol:.2f} mm",
                 value=f"{err:.3f}" if self.lot["places"] else "–", unit="mm", bad=err > self.tol, anchor=pm_xyz, side="auto",
                 dy=0),
        ]

    def _refresh_overview(self):
        sv, L = self.sv, self.lot
        st = sv.get("ProcessState", "IDLE") or "IDLE"
        self.chip_lot.setText(f"Lot&nbsp;&nbsp;<b>{L['id'] or 'none'}</b>"
                              + (f"&nbsp;&nbsp;<span style='color:{T.MUTED}'>in {L['ll']}</span>" if L["ll"] else ""))
        wph = self._wph()
        bname, bound = self._bound()
        self.k_wph.set(f"{wph:.1f}" if wph else "–",
                       f"last {gm.THROUGHPUT_WAFERS} wafers" if wph else f"after {gm.THROUGHPUT_WAFERS} wafers",
                       f"{bname} {bound:.1f}", frac=0.85 * wph / bound, mark=0.85)
        err = float(sv.get("LastPlaceError") or 0)
        self.k_err.set(f"{err:.3f}" if L["places"] else "–", "last wafer at a PM", f"tolerance {self.tol:.2f}",
                       frac=err / (3 * self.tol), mark=1 / 3, bad=err > self.tol)
        fm = self._fm_min()
        self.k_fm.set("–" if fm is None else f"{fm:.1f}", "lowest loaded move, this lot", f"limit {self.margin_lim:.0f} %",
                      frac=(fm or 0) / 100, mark=self.margin_lim / 100, bad=fm is not None and fm < self.margin_lim - 1e-3)
        t = float(sv.get("SimTime") or 0)
        spd = self.ec.get(2004)
        tt = f"{int(t // 60)}:{int(t % 60):02d}" if L["id"] else "–"
        if L["id"] and not self.operator_view and spd:
            tt += f"  ({spd:g}× real time)"
        self.rows["time"].set(tt)
        n_done = len(L["back"])
        self.act_sub.setText(f"{L['ll'] or 'load lock'} · {n_done} of {L['size']} back" if L["size"] else "no lot yet")
        self._refresh_modules(t)
        self.wmap.set([L["waf"].get(i, "wait") for i in range(1, L["size"] + 1)])
        frac = n_done / L["size"] if L["size"] else 0
        self.gauge.set(frac, f"{100 * frac:.0f} %", f"lot {L['id']}" if L["id"] else "no lot yet")
        col = {"RUNNING": T.ACCENT, "PAUSED": T.WARN, "ALARM": T.BAD, "STOPPED": T.WARN}.get(st)
        self.rows["state"].set(st.capitalize(), col)
        self.rows["wafers"].set(f"{n_done} / {L['size']}" if L["size"] else "–")
        code = L["diag"][0]
        self.rows["diag"].set(DIAG_TEXT.get(code, code), T.BAD if code not in ("NONE",) else T.OK)
        sp = self.ec.get(2004)
        if sp:
            self.seg_speed.set(str(int(sp)))
        self.view.dirty = True

    def _refresh_modules(self, t_now):
        """Module tiles from the tool's events: what each load lock, PM and the robot holds and does."""
        L = self.lot
        for name, tile in self.tiles.items():
            if name == "TM":
                held = ", ".join(f"W{w:02d}" for w in L["blade"])
                arm = f"{L['moves']} hand-offs" if L["id"] else ""
                if not L["id"]:
                    tile.set("Idle", T.MUTED, "–", arm, None, foot="no lot yet")
                elif held:
                    tile.set("Carrying", T.ACCENT, held, arm, None, foot=L["last"])
                else:
                    tile.set("Blade empty", T.MUTED, "–", arm, None, foot=L["last"] or "waiting for the first move")
            elif name in L["pm"]:
                m = L["pm"][name]
                err = "–" if m["err"] is None else f"{m['err']:.3f} mm"
                foot = f"{m['n']} done · last {err}"
                bad = m["alarm"] is not None or (m["err"] is not None and m["err"] > self.tol)
                if m["alarm"] is not None:
                    foot = f"alarm {m['alarm']} · last {err}"
                elif bad:
                    foot = f"off target · last {err}"
                w = f"W{m['wafer']:02d}" if m["wafer"] else "–"
                if m["state"] == "proc":
                    left = max(0.0, m["t0"] + m["T"] - t_now)
                    tile.set("Processing", T.ACCENT, w, f"{left:.0f} s left", 1.0 - left / m["T"] if m["T"] else 0,
                             foot=foot, foot_bad=bad)
                elif m["state"] == "loading":
                    tile.set("Loading", T.ACCENT, w, "wafer placed", 0.0, foot=foot, foot_bad=bad)
                elif m["state"] == "done":
                    tile.set("Done", T.OK, w, "waits for robot", 1.0, T.OK, foot=foot, foot_bad=bad)
                elif m["state"] == "held":
                    tile.set("Stopped", T.WARN, w, "wafer inside", None, foot=foot, foot_bad=bad)
                else:
                    tile.set("Idle", T.MUTED, "–", "", None, foot=foot if L["id"] else "no lot yet", foot_bad=bad)
            else:                                              # load lock
                if L["id"] and name == L["ll"]:
                    inside = L["size"] - L["out"] + len(L["back"])
                    frac = len(L["back"]) / L["size"] if L["size"] else 0
                    if not L["done"]:              # the robot only reaches into a load lock that is at vacuum
                        tile.set("At vacuum", T.OK, f"{inside} / {L['size']}", "wafers in slots", frac, T.OK,
                                 foot=f"lot {L['id']}")
                    elif L["stopped"]:
                        tile.set("Lot stopped", T.WARN, f"{inside} / {L['size']}", "wafers in slots", frac, T.WARN,
                                 foot=f"lot {L['id']} · {L['size'] - inside} not back")
                    else:                          # the tool vents it next for the EFEM; the host is not told when
                        tile.set("Lot complete", T.OK, f"{inside} / {L['size']}", "wafers in slots", frac, T.OK,
                                 foot=f"lot {L['id']} · ready to unload")
                else:
                    tile.set("Empty", T.MUTED, "–", "", None, foot="no lot loaded")

    def _refresh_lots(self):
        L = self.lot
        cols = {"PM1": "#3b82c4", "PM2": T.ACCENT, "PM3": "#7e57c2"}
        ser = [(pm, c, [(w, e) for w, s, e, _ in L["places"] if s == pm], "dot") for pm, c in cols.items()]
        ymax = max([self.tol * 2.5] + [e * 1.15 for _, _, e, _ in L["places"]])
        self.ch_err.set(ser, hlines=[(self.tol, T.BAD)], bands=[(self.tol, 1e9, T.BAD)],
                        xr=(0, max(L["size"], 5) + 1), yr=(0, ymax))
        m = max([self.tol * 1.2] + [max(abs(r), abs(tg)) * 1.15 for _, r, tg in L["awc"]])
        self.ch_awc.set([("radial", "#3b82c4", [(t, r) for t, r, _ in L["awc"]], "line"),
                         ("tangential", T.ACCENT, [(t, tg) for t, _, tg in L["awc"]], "line")],
                        hlines=[(3 * self.tol, T.BAD), (-3 * self.tol, T.BAD), (0, "#bdb6ad")],
                        bands=[(-self.tol / 2, self.tol / 2, "#9a9a9a")],
                        xr=(0, max([60] + [t for t, _, _ in L["awc"]]) * 1.03), yr=(-m, m))
        t = self.t_lots
        t.setRowCount(0)
        for lo in reversed(self.lots):
            r = t.rowCount()
            t.insertRow(r)
            vals = (lo["id"], lo["start"], lo["result"].capitalize(), f"{lo['back']} / {lo['size']}",
                    f"{lo['wph']:.1f}" if lo["wph"] else "–", f"{lo['t']:.0f}" if lo["t"] else "–",
                    ", ".join(map(str, lo["alarms"])) or "none", lo["diag"])
            for k, v in enumerate(vals):
                t.setItem(r, k, cell(v, Qt.AlignRight if k in (3, 4, 5) else Qt.AlignLeft,
                                     T.BAD if (k == 7 and v not in ("No diagnostic alarm", "–")) else
                                     T.WARN if (k == 2 and v == "Stopped") else None))

    def _refresh_alarms(self):
        code, reason = self.lot["diag"]
        self.diag_title.setText(DIAG_TEXT.get(code, code))
        self.diag_title.setStyleSheet(f"color: {T.BAD};" if code != "NONE" else "")
        if code != "NONE":
            self.diag_text.setText(reason[0].upper() + reason[1:] + ".")
        t = self.t_alarms
        t.setRowCount(0)
        for a in reversed(self.alarm_rows[-300:]):
            r = t.rowCount()
            t.insertRow(r)
            vals = (a["wall"], a["lot"], f"{float(a['t_sim']):.1f}", a["alid"], a["name"], a["state"])
            for k, v in enumerate(vals):
                t.setItem(r, k, cell(v, Qt.AlignRight if k in (2, 3) else Qt.AlignLeft,
                                     (T.BAD if v == "SET" else T.OK) if k == 5 else None))

    def _refresh_log(self, force=False):
        f = self.e_filter.text().strip().upper()
        polls = self.seg_polls.btn["show"].isChecked()
        rows = [m for m in self.msgs if (polls or m["sf"] not in ("S1F3", "S1F4"))
                and (not f or f in m["sf"] or f in (m["text"] or "").upper())][-500:]
        key = (len(rows), id(rows[-1]) if rows else 0)
        if not force and self._log_shown == key:
            return
        self._log_shown = key
        t = self.t_log
        t.setUpdatesEnabled(False)
        t.setRowCount(len(rows))
        for r, m in enumerate(reversed(rows)):
            tx = m["dir"] == "tx"
            t.setItem(r, 0, cell(datetime.fromtimestamp(m["t_wall"]).strftime("%H:%M:%S.%f")[:-3], colour=T.MUTED))
            t.setItem(r, 1, cell("→" if tx else "←", colour=T.INFO if tx else T.ACCENT))
            t.setItem(r, 2, cell(m["sf"], colour=T.INFO if tx else T.ACCENT))
            it = cell(" ".join((m["text"] or "").split())[:400])
            it.setToolTip(m["text"][:2000])
            t.setItem(r, 3, it)
        t.setUpdatesEnabled(True)

    def _refresh_equipment(self):
        for i, v in enumerate(self.sv_shown):
            x = self.sv.get(v.name, "–")
            s = (f"{x}" if isinstance(x, int) else f"{x:.4f}") if isinstance(x, (int, float)) else (x or "–")
            self.t_sv.item(i, 2).setText(str(s))
        for k, sp in self.ec_edit.items():
            if k in self.ec and not sp.hasFocus():
                sp.blockSignals(True)
                sp.setValue(self.ec[k])
                sp.blockSignals(False)

    def closeEvent(self, e):
        self.timer.stop()
        self.plotter.close()
        super().closeEvent(e)


def run(svc, eq=None, screenshot: Path | None = None, operator_view: bool = False):
    QLocale.setDefault(QLocale.c())                          # decimal point, not the system's comma
    if sys.platform == "win32":                               # own taskbar group and icon, not python.exe's
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WaferHandling.WHRControl")
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(T.QSS)
    app.setFont(T.font(9.5))
    w = Console(svc, operator_view)
    w.showMaximized()
    if screenshot:
        QTimer.singleShot(4000, lambda: (w.grab().save(str(screenshot)), app.quit()))
    try:
        return app.exec()
    finally:
        svc.stop()
        if eq is not None:
            eq.disable()
