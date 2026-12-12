"""Record the operator tour of the host console for the project video, in two passes.

Pass 1, capture. The equipment emulator and the host run in this process over a localhost HSMS link, and a storyboard
plays one shift at the tool, the way an operator lives it, with the console in operator view: start a lot and follow
it to the end, meet a fault in the next lot, read the alarms and the diagnosis, stop the lot, look at the evidence on
the Lots page, the alarm page and the SECS log, then run a clean lot after the repair. The tool runs with its own
constants (slip-aware planner on). Time-lapse, the fault and its repair are set on the virtual tool itself, not from
the host, and every time-lapse is labelled in the video. Time in the emulator, the host
poller and the console runs SLOW times slower than the wall clock, so the capture keeps up with the 3D view; every
frame is the real window (QWidget.grab) stamped with video time. The storyboard records where the pointer goes, what
is clicked, what is highlighted, where the camera zooms and which caption is on screen.

Pass 2, compose. Each 120 fps video frame puts the captured window in a desktop-app frame on a dark stage, with the
camera zoom, the highlight around the widget being explained and the mouse pointer. Captions are not drawn here: they
go to story.json and the video assembly burns them in, so every caption in the video has one style and sits outside
the app window.

    python tools/record_console_demo.py D:/video/WaferRobot/app_tour            # both passes
    python tools/record_console_demo.py D:/video/WaferRobot/app_tour --compose  # pass 2 only
    python tools/record_console_demo.py D:/video/WaferRobot/app_tour --probe    # capture speed and one frame
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

AUTHOR = "Afif Cahya Kautsar"
WIN_W, WIN_H = 1536, 800          # console client area in logical px: a 1920 x 1080 laptop at 125 % scaling
# wall-clock seconds per video second during the capture (47 ms per frame measured). WHR_REC_SLOW=1 is a dry run of
# the storyboard: every caption check runs, in a third of the time, with too few frames for a video
SLOW = float(os.environ.get("WHR_REC_SLOW", "3.0"))
CAP_FPS = 30                      # capture frames per video second
OUT_FPS = 120                     # pointer, zoom and highlight move at 120 fps, like the explainer
# playback pace of the composed tour (the capture keeps its storyboard timing): while a caption is on, the video
# plays as fast as the caption can still be read (READ_CPS characters per second, the adult reading speed of the
# Netflix English timed-text style guide, plus READ_PAD s, at most CAP_SPEED x); between captions it plays
# GAP_SPEED x. A time-lapse keeps one pace from start to end, so its label stays constant.
READ_CPS, READ_PAD = 20.0, 0.4
CAP_SPEED, GAP_SPEED = 2.0, 3.0
FONT = "C:/Windows/Fonts/arial.ttf"          # window title bar: the app's own chrome
FONT_VIDEO = "C:/Windows/Fonts/times.ttf"   # video text (chapter label): Times New Roman, like every caption
ACCENT = (242, 106, 27)

# stage layout of the composed frame (1920 x 1080): the app window sits between a top band (chapter label, author
# name) and a bottom band (captions), so no text ever lies over the app or the tool in it
CW, CH = 1920, 1080
APP_W, APP_H = 1620, 844          # app area in the frame; the capture is scaled into it (1920 x 1000 -> 0.844)
TITLE_H = 30
WIN_X, WIN_Y = (CW - APP_W) // 2, 80
APP_X, APP_Y = WIN_X, WIN_Y + TITLE_H


class SlowClock:
    """Stand-in for the time module whose clock runs k times slower than the wall clock; sleep lasts k times longer."""

    def __init__(self, k: float):
        self.k = k
        self.r0 = time.perf_counter()
        self.w0 = time.time()

    def perf_counter(self):
        return self.r0 + (time.perf_counter() - self.r0) / self.k

    def monotonic(self):
        return self.perf_counter()

    def time(self):
        return self.w0 + (time.perf_counter() - self.r0) / self.k

    def sleep(self, s):
        time.sleep(max(0.0, s) * self.k)

    def __getattr__(self, name):
        return getattr(time, name)


# ======================================================================================================== pass 1
class Director:
    """Runs the storyboard generator in video time and logs everything pass 2 and the audio need."""

    def __init__(self, w, clock):
        self.w = w
        self.clock = clock
        self.vt0 = None
        self.log = dict(captions=[], highlights=[], cams=[], cursor=[], clicks=[], keys=[], alarms=[], marks=[],
                        speed=[])
        self.eq = None                    # the in-process virtual tool, for what happens on the tool itself
        self.cur = None
        self.gen = None
        self.wake = 0.0
        self.pred = None
        self.deadline = None
        self.orbit = False
        self.done = False
        self._seen_alarms: set = set()

    # ---- the tool itself
    def timelapse(self, k):
        """Run the virtual tool's clock k times faster (1 = real time). Set on the tool directly, not from the host,
        and logged so the video labels every stretch that runs faster than real time."""
        self.eq.equipment_constants[2004].value = float(k)
        self.log["speed"].append(dict(t=self.now(), k=float(k)))

    # ---- time and geometry
    def now(self):
        return self.clock.perf_counter() - self.vt0

    def rect(self, target, pad=6):
        """Window-pixel rectangle [x, y, w, h] of a widget, a list of widgets (their union) or a literal rect."""
        from PySide6.QtCore import QPoint
        if target is None:
            return None
        if isinstance(target, (tuple, list)) and target and isinstance(target[0], (int, float)):
            return list(target)
        ws = target if isinstance(target, (tuple, list)) else [target]
        dpr = self.w.devicePixelRatioF()
        xs, ys, xe, ye = [], [], [], []
        for wd in ws:
            p = wd.mapTo(self.w, QPoint(0, 0))
            xs.append(p.x()); ys.append(p.y()); xe.append(p.x() + wd.width()); ye.append(p.y() + wd.height())
        x0, y0, x1, y1 = min(xs) - pad, min(ys) - pad, max(xe) + pad, max(ye) + pad
        return [x0 * dpr, y0 * dpr, (x1 - x0) * dpr, (y1 - y0) * dpr]

    def centre(self, target):
        x, y, w, h = self.rect(target, 0)
        return [x + w / 2, y + h / 2]

    # ---- storyboard verbs (non-blocking ones log, blocking ones are generators)
    def say(self, text, dur):
        t = self.now()
        caps = self.log["captions"]
        if caps and caps[-1]["t1"] > t - 0.1:
            caps[-1]["t1"] = t - 0.1
        caps.append(dict(t0=t, t1=t + dur, text=text))

    def hl(self, target, dur, pad=8):
        t = self.now()
        hs = self.log["highlights"]
        if hs and hs[-1]["t1"] > t:
            hs[-1]["t1"] = t
        hs.append(dict(t0=t, t1=t + dur, rect=self.rect(target, pad)))

    def cam(self, target=None, dur=0.9, margin=40):
        self.log["cams"].append(dict(t=self.now(), dur=dur, rect=self.rect(target, margin) if target is not None else None))

    def mark(self, name):
        self.log["marks"].append(dict(t=self.now(), name=name))

    def wait(self, s):
        yield ("dt", s)

    def until(self, pred, timeout=60.0):
        yield ("until", pred, timeout)

    def move(self, target, dur=0.7):
        p1 = self.centre(target) if not (isinstance(target, list) and len(target) == 2) else target
        self.log["cursor"].append(dict(t=self.now(), dur=dur, to=p1, frm=self.cur))
        self.cur = p1
        yield ("dt", dur)

    def click(self, target, action, dur=0.6, settle=0.35):
        yield from self.move(target, dur)
        self.log["clicks"].append(dict(t=self.now(), at=self.cur))
        action()
        yield ("dt", settle)

    def type_text(self, edit, text, cps=11.0):
        edit.setFocus()
        edit.selectAll()
        edit.setText("")
        for i in range(len(text)):
            edit.setText(text[: i + 1])
            self.log["keys"].append(dict(t=self.now()))
            yield ("dt", 1.0 / cps)

    # ---- driver, called by the capture tick
    def step(self):
        if self.done:
            return
        t = self.now()
        self._watch_alarms(t)
        if self.pred is not None:
            if not (self.pred() or t > self.deadline):
                return
            if t > self.deadline:
                print(f"  storyboard: wait timed out at {t:.1f} s")
            self.pred = None
        elif t < self.wake:
            return
        while True:
            try:
                cmd = next(self.gen)
            except StopIteration:
                self.done = True
                return
            if cmd[0] == "dt":
                self.wake = self.now() + cmd[1]
                return
            if cmd[0] == "until":
                if cmd[1]():
                    continue
                self.pred, self.deadline = cmd[1], self.now() + cmd[2]
                return

    def _watch_alarms(self, t):
        for alid in list(self.w.lot["active"]):
            key = (self.w.lot["id"], alid)
            if key not in self._seen_alarms:
                self._seen_alarms.add(key)
                self.log["alarms"].append(dict(t=t, alid=alid, lot=self.w.lot["id"]))


def storyboard(d):
    """One shift at the tool, as the operator lives it. The console runs in operator view (no emulator controls).
    Three things happen on the virtual tool itself, not from the host, the way they would on a real one: time passes
    (a time-lapse, labelled in the video whenever it is on), in the second lot the arm's angle sensor starts to
    drift, and before the third lot the robot is re-homed. Captions are plain; every number in them is read from
    the console at run time, and a caption whose claim does not hold on the screen stops the recording."""
    from wafer_gem.console.widgets import Card
    w = d.w

    def card_of(wd):
        p = wd
        while p is not None and not isinstance(p, Card):
            p = p.parentWidget()
        return p

    def cards_on(page_index):
        return [c for c in w.pages.widget(page_index).widget().findChildren(Card)]

    def card_titled(page_index, start):
        return next(c for c in cards_on(page_index) if getattr(c, "title", None) and c.title.text().startswith(start))

    def done(lot):
        return lambda: w.lot["id"] == lot and w.lot["done"]

    def start_batch(name):
        yield from d.click(w.e_lot, lambda: None, dur=0.8)
        yield from d.type_text(w.e_lot, name)
        yield from d.click(w.e_n, lambda: w.e_n.setValue(25), dur=0.5)
        yield from d.wait(0.3)
        yield from d.click(w.b_start, w._start, dur=0.6)

    hero, kpis, mods = card_of(w.view), [w.k_wph, w.k_err, w.k_fm], card_of(w.tiles["PM1"])
    ctl, prog, evc, act = card_of(w.b_start), card_of(w.gauge), card_of(w.events), card_of(w.wmap)
    right = [ctl, prog, evc]
    d.cur = [d.rect(w.view)[0] + d.rect(w.view)[2] * 0.62, d.rect(w.view)[1] + d.rect(w.view)[3] * 0.72]
    d.log["cursor"].append(dict(t=0.0, dur=0.0, to=d.cur, frm=d.cur))

    # --- the start of the shift: what the screen shows
    d.cam(None)
    d.say("The tool is online, in remote mode, and runs from this app.", 4.3)
    yield from d.wait(1.0)
    d.hl(w.link_pill, 3.2, pad=10)
    yield from d.wait(3.4)
    d.say("The 3D model in the middle moves as the robot reports each step.", 4.4)
    d.hl(hero, 4.3)
    yield from d.wait(4.5)
    d.say("Under it: each load lock, chamber and the robot, live.", 4.2)
    d.hl(mods, 4.1)
    yield from d.wait(4.3)
    d.say("Then: wafers per hour, placement accuracy and grip margin.", 4.2)
    d.hl(kpis, 4.1)
    yield from d.wait(4.3)
    d.say("On the right: start a lot, follow it, see the alarms.", 3.9)
    d.hl(right, 3.8)
    yield from d.wait(4.0)

    def check(ok, what):
        if not ok:
            raise RuntimeError(f"storyboard: the screen does not show what the caption says: {what}")

    def mmss(t):
        return f"{int(t // 60)}:{int(t % 60):02d}"

    ll_a = w.tiles[next(k for k in w.tiles if k.startswith("LL"))]
    pm_tiles = [w.tiles[k] for k in w.tiles if k.startswith("PM")]

    # --- lot 1: a normal lot, first in real time, then in time-lapse
    d.cam(ctl, margin=70)
    d.say("A FOUP (a box of 25 wafers) arrives. Enter its lot ID, press Start.", 4.6)
    d.hl(ctl, 4.5)
    yield from start_batch("LOT-0412")
    d.mark("lot1_start")
    d.cam([hero, kpis[0]], margin=30)
    d.say("The robot takes each wafer from a load lock to a chamber, and back.", 4.6)
    yield from d.until(lambda: len(w.lot["places"]) >= 1, 30)
    yield from d.wait(1.2)
    d.cam(None)
    check(w.e10_state()[0] == "Productive", "E10 Productive")
    d.say("The state turns to Productive: the tool is running a lot.", 3.8)
    d.hl(w.e10_pill, 3.7, pad=8)
    yield from d.wait(4.0)
    yield from d.until(lambda: w._fm_min() is not None, 20)
    fm = w._fm_min()
    check(abs(fm - 20.0) < 0.05 and not w.lot["active"], "grip margin 20.0 %, no alarm")
    d.say(f"Grip margin {fm:.1f} %: no move uses more than {100 - fm:.0f} % of the wafer's grip.", 4.8)
    d.hl(w.k_fm, 4.7)
    yield from d.wait(5.0)
    d.timelapse(40)
    d.say("Time-lapse: 60 s in each chamber; 25 wafers take about 11 minutes.", 4.0)
    yield from d.wait(4.1)
    d.say("Each chamber shows its wafer and the seconds left.", 3.7)
    d.hl(mods, 3.6)
    yield from d.wait(3.8)
    d.say("Each dot is one wafer of the box: waiting, moving, done.", 3.7)
    d.hl(act, 3.6)
    yield from d.wait(3.8)
    yield from d.until(lambda: int(w.sv.get("WaferCount") or 0) >= 15 and w._wph() > 0, 30)
    wph = w._wph()
    d.say(f"The rate settles at {wph:.1f} wafers per hour: the chambers set the pace.", 4.4)
    d.hl(w.k_wph, 4.3)
    yield from d.until(done("LOT-0412"), 40)
    check(abs(w._wph() - wph) < 0.05, "the rate did not move after the caption")
    d.timelapse(1)
    yield from d.wait(1.0)
    t1 = float(w.sv.get("SimTime") or 0)
    check(len(w.lot["back"]) == 25 and not w.lot["alarms"] and ll_a.state == "Lot complete",
          "25 wafers back, no alarm, load lock complete")
    d.say(f"Lot done in {mmss(t1)}: 25 of 25 wafers back, and no alarm.", 4.6)
    d.hl([prog, evc], 4.5)
    yield from d.wait(4.8)

    # --- lot 2: the arm's angle sensor drifts (set on the tool, the host is not told)
    d.eq.fault = "DRIFT"
    d.cam(ctl, margin=70)
    d.say("Later in the shift, the next box of wafers starts as usual.", 4.2)
    yield from start_batch("LOT-0413")
    d.mark("lot2_start")
    d.timelapse(30)
    d.cam([hero, evc], margin=24)
    yield from d.until(lambda: 5003 in w.lot["active"], 30)
    yield from d.wait(0.3)
    e1 = w.lot["places"][-1][2]
    check(e1 > w.tol, "a wafer over the 0.1 mm tolerance")
    d.say(f"Alarm: a wafer landed {e1:.2f} mm off target. The limit is {w.tol:.1f} mm.", 4.2)
    d.hl(evc, 4.1)
    yield from d.until(lambda: 5004 in w.lot["active"], 20)
    d.timelapse(1)
    yield from d.wait(3.6)
    d.say("Second alarm: every chamber shows the same sideways shift.", 4.6)
    d.hl(evc, 4.5)
    yield from d.wait(4.8)
    d.cam(None)
    check(w.rows["diag"].value.text() == "Theta encoder drift", "diagnosis Theta encoder drift")
    d.say("The app names the likely cause: the arm's angle sensor is drifting.", 4.4)
    d.hl(w.rows["diag"], 4.3, pad=10)
    yield from d.wait(4.6)
    d.cam(ctl, margin=70)
    d.say("The operator stops the lot, so no more wafers land off target.", 4.4)
    d.hl(w.b_stop, 4.3, pad=6)
    yield from d.wait(0.8)
    yield from d.click(w.b_stop, w.b_stop.click, dur=0.7)
    yield from d.until(done("LOT-0413"), 15)
    yield from d.wait(1.6)
    d.cam(None)
    held = [t for t in pm_tiles if t.state == "Stopped"]
    off = [t for t in held if t.foot_bad]
    words = {1: "One wafer stays", 2: "Two wafers stay", 3: "Three wafers stay"}
    check(len(held) in words and len(off) == len(held), "every wafer left in a chamber is marked off target")
    d.say(f"{words[len(held)]} in the chambers, {'all ' if len(held) > 1 else ''}marked off target.", 4.2)
    d.hl(mods, 4.1)
    yield from d.wait(4.4)
    check(w.e10_state()[0] == "Unscheduled down", "E10 Unscheduled down")
    d.say("The tool is marked down until it is fixed.", 3.6)
    d.hl(w.e10_pill, 3.5, pad=8)
    yield from d.wait(3.8)

    # --- the evidence, the cause and the record
    yield from d.click(w.nav[1], w.nav[1].click, dur=0.8)
    yield from d.wait(0.6)
    errs = [e for _, _, e, _ in w.lot["places"]]
    tang = [a[2] for a in w.lot["awc"]]
    check(len(errs) >= 4 and all(b > a for a, b in zip(errs, errs[1:])), "placement error grows wafer by wafer")
    check(all(b < a for a, b in zip(tang[1:], tang[2:])), "AWC tangential offset moves one way")
    d.say("The Lots page shows the proof: each wafer landed further off.", 4.4)
    d.hl(card_of(w.ch_err), 4.3)
    yield from d.wait(4.6)
    d.say("The centering sensors saw it too: the offset grows with every wafer.", 4.4)
    d.hl(card_of(w.ch_awc), 4.3)
    yield from d.wait(4.6)
    yield from d.click(w.nav[2], w.nav[2].click, dur=0.8)
    yield from d.wait(0.5)
    diag = card_of(w.diag_title)
    defs = card_titled(2, "Alarm definitions")
    d.cam([diag, defs], margin=30)
    check("re-home the robot" in w.diag_text.text(), "the alarm page says re-home the robot")
    d.say("The Alarms page gives the cause and the fix: re-home the robot.", 4.4)
    d.hl(diag, 2.2)
    yield from d.wait(2.3)
    d.hl(defs, 2.1)
    yield from d.wait(2.3)
    yield from d.click(w.nav[3], w.nav[3].click, dur=0.8)
    yield from d.wait(0.5)
    d.cam(None)
    d.say("Every message with the tool is saved, for the engineers to check.", 4.4)
    exports = [b for b in w.pages.widget(3).widget().findChildren(type(w.b_start)) if b.text().startswith("Export")]
    d.hl(w.t_log, 2.2)
    yield from d.wait(2.3)
    d.hl(exports, 2.1, pad=6)
    yield from d.move(exports[0], 0.8)
    yield from d.wait(1.5)

    # --- lot 3: after the repair at the tool (re-home: the drift is gone), a clean lot
    d.eq.fault = "NONE"
    yield from d.click(w.nav[0], w.nav[0].click, dur=0.8)
    yield from d.wait(0.4)
    d.cam(ctl, margin=70)
    d.say("The robot is re-homed at the tool. The next lot can start.", 4.4)
    yield from start_batch("LOT-0414")
    d.mark("lot3_start")
    yield from d.until(lambda: w.lot["id"] == "LOT-0414" and not w.lot["active"], 10)
    d.timelapse(120)
    d.cam(None)
    yield from d.wait(0.5)
    check(w.e10_state()[0] == "Productive" and not w.lot["active"], "alarms cleared, E10 Productive")
    d.say("The alarms clear, and the tool is Productive again.", 4.0)
    d.hl([w.e10_pill, w.link_pill], 3.9, pad=8)
    yield from d.wait(4.2)
    yield from d.until(done("LOT-0414"), 30)
    d.timelapse(1)
    yield from d.wait(1.0)
    wph3 = w._wph()
    check(len(w.lot["back"]) == 25 and not w.lot["alarms"] and abs(wph3 - wph) < 0.05,
          "clean lot after the repair, same rate")
    d.say(f"25 of 25 wafers back, no alarm, {wph3:.1f} wafers per hour.", 5.0)
    d.hl([w.k_wph, w.k_err, w.k_fm], 4.9)
    yield from d.wait(5.2)

    # --- back to the tool
    d.cam(hero, margin=20, dur=1.6)
    d.orbit = True
    d.say("One robot model, from the simulator to the control screen.", 4.4)
    yield from d.move([d.cur[0] + 260, d.cur[1] - 120], 1.2)
    yield from d.wait(3.8)


def capture(out: Path, probe=False):
    from PySide6.QtCore import QLocale, QTimer
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    import wafer_gem.adapter as adapter_mod
    import wafer_gem.console.app as app_mod
    import wafer_gem.host as host_mod
    from wafer_gem.adapter import WhrEquipment
    from wafer_gem.console import theme as T
    from wafer_gem.host import HostService

    logging.basicConfig(level=logging.WARNING)
    for n in ("secsgem", "hsms_communication", "communication", "hsms", "wafer_gem.adapter.WhrEquipment",
              "wafer_gem.adapter.WhrHost"):
        logging.getLogger(n).setLevel(logging.ERROR)
    import threading
    hook = threading.excepthook

    def quiet(a):                          # secsgem closes its sockets with WinError 10057/10054 on Windows
        if isinstance(a.exc_value, OSError) and getattr(a.exc_value, "winerror", None) in (10057, 10054):
            return
        hook(a)
    threading.excepthook = quiet
    clock = SlowClock(SLOW)
    for m in (adapter_mod, host_mod, app_mod):
        m.time = clock

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    eq = WhrEquipment("127.0.0.1", port)
    eq.enable()
    out.mkdir(parents=True, exist_ok=True)
    db = out / "tour.sqlite"
    db.unlink(missing_ok=True)
    svc = HostService(db, "127.0.0.1", port)
    svc.start()

    QLocale.setDefault(QLocale.c())
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(T.QSS)
    app.setFont(T.font(9.5))
    w = app_mod.Console(svc, operator_view=True)
    w.setFixedSize(WIN_W, WIN_H)
    w.show()
    real_render = w.view.render
    w.view.render = lambda: None          # the console timer must not render; the capture tick renders before a grab

    d = Director(w, clock)
    d.eq = eq
    st = dict(phase="warm", frames=[], ff=None, n=0, t_cost=[], t_warm=time.perf_counter(), size=None)

    def grab_frame():
        t_a = time.perf_counter()
        if d.orbit:
            w.plotter.camera.Azimuth(0.30)
            w.view.dirty = True
        if w.pages.currentIndex() == 0 and w.view.dirty:
            w._update_callouts()
            real_render()
        img = w.grab().toImage().convertToFormat(QImage.Format_RGB888)
        W, H = img.width(), img.height()
        if img.bytesPerLine() == W * 3:
            buf = bytes(img.constBits())[: W * H * 3]
        else:
            buf = b"".join(bytes(img.constScanLine(y))[: W * 3] for y in range(H))
        st["t_cost"].append(time.perf_counter() - t_a)
        return img, W, H, buf

    def tick():
        if st["phase"] == "warm":
            ok = w.link == "ONLINE-REMOTE" and 2004 in w.ec and 2003 in w.ec
            if ok and not st.get("ec_sent"):
                st["ec_sent"] = True
                w._set_ec(2004, 1.0)
                w._rcmd("INJECT_FAULT", {"FAULT": "NONE"})
            if ok and st.get("ec_sent") and float(w.ec.get(2004, 0)) == 1.0 and float(w.ec.get(2003, 0)) == 1.0:
                w.l_cmd.setText("")
                w._refresh_all()
                w.view.need_fit = True
                w.view.dirty = True
                grab_frame()
                if probe:
                    st["t_cost"].clear()
                    for _ in range(12):
                        w.view.dirty = True
                        img, W, H, _b = grab_frame()
                    img.save(str(out / "probe.png"))
                    c = sorted(st["t_cost"])
                    print(f"probe: dpr {w.devicePixelRatioF()}, grab {W} x {H}, render+grab median {1e3 * c[len(c) // 2]:.0f} ms,"
                          f" max {1e3 * c[-1]:.0f} ms")
                    app.quit()
                    return
                st["phase"] = "run"
                d.vt0 = clock.perf_counter()
                d.gen = storyboard(d)
                print(f"capture: warm-up {time.perf_counter() - st['t_warm']:.1f} s, recording")
            elif time.perf_counter() - st["t_warm"] > 90:
                print("capture: link did not come up")
                app.quit()
            return
        vt = d.now()
        d.step()
        img, W, H, buf = grab_frame()
        if st["ff"] is None:
            st["size"] = (W, H)
            st["ff"] = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r",
                 str(CAP_FPS), "-i", "-", "-c:v", "libx264rgb", "-preset", "ultrafast", "-qp", "0", str(out / "raw.mkv")],
                stdin=subprocess.PIPE)
        st["ff"].stdin.write(buf)
        st["frames"].append(round(vt, 4))
        if d.done:
            st["phase"] = "end"
            app.quit()

    timer = QTimer()
    timer.timeout.connect(tick)
    timer.start(int(SLOW * 1000 / CAP_FPS))
    app.exec()
    timer.stop()
    if st["ff"] is not None:
        st["ff"].stdin.close()
        st["ff"].wait()
    svc.stop()
    eq.disable()
    if probe:
        return
    d.log.update(frames=st["frames"], size=st["size"], dpr=w.devicePixelRatioF(), slow=SLOW,
                 duration=st["frames"][-1] if st["frames"] else 0)
    (out / "story.json").write_text(json.dumps(d.log, indent=1))
    c = sorted(st["t_cost"])
    print(f"capture: {len(st['frames'])} frames, {d.log['duration']:.1f} s of video, render+grab median "
          f"{1e3 * c[len(c) // 2]:.0f} ms; captions {len(d.log['captions'])}, clicks {len(d.log['clicks'])}, "
          f"alarms {[a['alid'] for a in d.log['alarms']]}")


# ======================================================================================================== pass 2
def _ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _cam_track(cams, full):
    """Camera rectangle (capture px) as a function of video time: eases from the current view to each keyframe."""
    keys = []
    cur = list(full)
    for c in cams:
        keys.append((c["t"], c["dur"], c["rect"]))

    def fit(r):
        if r is None:
            return list(full)
        x, y, w, h = r
        a = full[2] / full[3]
        if w / h < a:
            w2, h2 = h * a, h
        else:
            w2, h2 = w, w / a
        w2 = max(w2, full[2] / 1.9)
        h2 = w2 / a
        w2, h2 = min(w2, full[2]), min(h2, full[3])
        cx, cy = x + w / 2, y + h / 2
        x2 = min(max(cx - w2 / 2, 0), full[2] - w2)
        y2 = min(max(cy - h2 / 2, 0), full[3] - h2)
        return [x2, y2, w2, h2]

    segs = []
    for t, dur, r in keys:
        segs.append((t, dur, fit(r)))

    def at(t):
        c = list(full)
        for t0, dur, tgt in segs:
            if t < t0:
                break
            k = _ease((t - t0) / dur) if dur > 0 else 1.0
            c = [a + (b - a) * k for a, b in zip(c, tgt)]
        return c

    del cur
    return at


def _cursor_track(moves):
    def at(t):
        p = moves[0]["to"]
        for m in moves:
            if t < m["t"]:
                break
            frm = m["frm"] or m["to"]
            k = _ease((t - m["t"]) / m["dur"]) if m["dur"] > 0 else 1.0
            p = [a + (b - a) * k for a, b in zip(frm, m["to"])]
        return p
    return at


def _pointer_sprite(scale=1.0):
    """Arrow pointer, white with a dark outline, drawn at 4x and reduced for clean edges. Hotspot at (0, 0)."""
    from PIL import Image, ImageDraw, ImageFilter
    s = 4
    pts = [(0, 0), (0, 17), (4.2, 13.2), (7.2, 19.6), (9.8, 18.4), (6.9, 12.2), (12.4, 12.2)]
    k = 1.45 * scale
    W, H = int(16 * k * s), int(24 * k * s)
    big = Image.new("RGBA", (W + 8 * s, H + 8 * s), (0, 0, 0, 0))
    off = 3 * s
    poly = [(off + x * k * s, off + y * k * s) for x, y in pts]
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + 1.5 * s, y + 2.5 * s) for x, y in poly], fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(2.2 * s))
    big = Image.alpha_composite(big, sh)
    dr = ImageDraw.Draw(big)
    dr.polygon(poly, fill=(255, 255, 255, 255), outline=(20, 20, 20, 255), width=int(1.3 * s))
    sm = big.resize((big.width // s, big.height // s), Image.LANCZOS)
    return sm, (off // s, off // s)


def _stage(frame_title: str, chapter: str):
    """Static parts of the frame: dark stage, window shadow, title bar, chapter label. Returns (RGB image, app mask)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    yy = np.linspace(0, 1, CH)[:, None]
    xx = np.linspace(-1, 1, CW)[None, :]
    top, bot = np.array([38, 35, 32]), np.array([17, 16, 15])
    g = top[None, None, :] * (1 - yy[..., None]) + bot[None, None, :] * yy[..., None]
    glow = np.exp(-((xx * 0.9) ** 2 + ((yy - 0.45) * 1.6) ** 2) * 1.6)[..., None] * 16
    bg = Image.fromarray(np.clip(g + glow, 0, 255).astype("uint8"), "RGB")
    sh = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(sh).rounded_rectangle([WIN_X, WIN_Y + 14, WIN_X + APP_W, APP_Y + APP_H + 18], 14, fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(26))
    bg = Image.composite(Image.new("RGB", (CW, CH), (0, 0, 0)), bg, sh)
    dr = ImageDraw.Draw(bg)
    dr.rounded_rectangle([WIN_X - 1, WIN_Y - 1, WIN_X + APP_W, APP_Y + APP_H], 11, fill=(92, 88, 84))
    dr.rounded_rectangle([WIN_X, WIN_Y, WIN_X + APP_W - 1, APP_Y + 20], 10, fill=(251, 250, 248))
    dr.rectangle([WIN_X, WIN_Y + 12, WIN_X + APP_W - 1, APP_Y - 1], fill=(251, 250, 248))
    dr.line([WIN_X, APP_Y - 1, WIN_X + APP_W - 1, APP_Y - 1], fill=(230, 225, 218))
    f = ImageFont.truetype(FONT, 14)
    # app icon: the console's logo, drawn small
    ix, iy = WIN_X + 12, WIN_Y + 7
    dr.rounded_rectangle([ix, iy, ix + 16, iy + 16], 4, fill=ACCENT)
    dr.ellipse([ix + 3.5, iy + 3.5, ix + 12.5, iy + 12.5], fill=(255, 255, 255))
    dr.ellipse([ix + 6, iy + 6, ix + 10, iy + 10], fill=ACCENT)
    dr.text((ix + 26, WIN_Y + 15), frame_title, font=f, fill=(29, 29, 31), anchor="lm")
    bx = WIN_X + APP_W - 46 * 3
    col = (80, 80, 82)
    cy = WIN_Y + 15
    dr.line([bx + 17, cy, bx + 29, cy], fill=col, width=1)
    dr.rectangle([bx + 46 + 17, cy - 6, bx + 46 + 29, cy + 6], outline=col, width=1)
    dr.line([bx + 92 + 17, cy - 6, bx + 92 + 29, cy + 6], fill=col, width=1)
    dr.line([bx + 92 + 17, cy + 6, bx + 92 + 29, cy - 6], fill=col, width=1)
    fc = ImageFont.truetype(FONT_VIDEO, 36)
    dr.text((WIN_X, 42), chapter, font=fc, fill=(215, 210, 204), anchor="lm")
    mask = Image.new("L", (APP_W, APP_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, -12, APP_W - 1, APP_H - 1], 10, fill=255)
    return bg, mask


def _pace(log):
    """Playback rate (capture s per video s) as segments [(t0, t1, rate)] over the capture, and the time map
    (capture time knots T, video time knots U) that make_story.py also uses for captions, clicks and alarms."""
    dur = log["duration"]
    cuts = {0.0, dur}
    caps = []
    for c in log["captions"]:
        a, b = max(0.0, c["t0"] - 0.25), min(dur, c["t1"] + 0.25)
        need = READ_PAD + len(c["text"]) / READ_CPS
        caps.append((a, b, min(CAP_SPEED, max(1.0, (c["t1"] - c["t0"]) / need))))
        cuts |= {a, b}
    sp = sorted((s["t"], s["k"]) for s in log.get("speed", []))
    laps = [(t, sp[i + 1][0] if i + 1 < len(sp) else dur) for i, (t, k) in enumerate(sp) if k > 1.0]
    for a, b in laps:
        cuts |= {a, b}
    cuts = sorted(t for t in cuts if 0.0 <= t <= dur)
    segs = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1e-6:
            continue
        m = 0.5 * (a + b)
        r = min([rc for ca, cb, rc in caps if ca <= m < cb] or [GAP_SPEED])
        segs.append([a, b, r])
    for a, b in laps:                                        # one pace for the whole time-lapse: the slowest inside it
        inside = [s for s in segs if a <= 0.5 * (s[0] + s[1]) < b]
        r = min(s[2] for s in inside)
        for s in inside:
            s[2] = r
    T, U = [0.0], [0.0]
    for a, b, r in segs:
        T.append(b)
        U.append(U[-1] + (b - a) / r)
    return segs, T, U


def compose(out: Path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    log = json.loads((out / "story.json").read_text())
    Wc, Hc = log["size"]
    full = [0.0, 0.0, float(Wc), float(Hc)]
    frames = log["frames"]
    segs, T, U = _pace(log)
    log["timemap"] = dict(t=T, u=U, read_cps=READ_CPS, read_pad=READ_PAD, cap_speed=CAP_SPEED, gap_speed=GAP_SPEED)
    (out / "story.json").write_text(json.dumps(log, indent=1))

    def rate_at(t):
        for a, b, r in segs:
            if a <= t < b:
                return r
        return segs[-1][2]
    dur = U[-1]
    cam_at = _cam_track(log["cams"], full)
    cur_at = _cursor_track(log["cursor"])
    chapter = "3   Control it from an app"
    bg, mask = _stage("WHR Control \u2014 host console", chapter)
    sprite, hot = _pointer_sprite()
    badge_x = WIN_X + ImageFont.truetype(FONT_VIDEO, 36).getlength(chapter) + 40
    speeds = sorted((s_["t"], s_["k"]) for s_ in log.get("speed", []))

    def speed_at(t):
        k, t_on = 1.0, 0.0
        for ts, ks in speeds:
            if ts <= t:
                k, t_on = ks, ts
        return k, t_on
    n_out = int(dur * OUT_FPS)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(out / "raw.mkv"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{CW}x{CH}", "-r",
         str(OUT_FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-metadata", f"artist={AUTHOR}", "-metadata", f"author={AUTHOR}",
         "-metadata", f"copyright={AUTHOR}", str(out / "app_tour.mp4")], stdin=subprocess.PIPE)
    nbytes = Wc * Hc * 3
    j, cur_img = -1, None
    for i in range(n_out):
        t = float(np.interp(i / OUT_FPS, U, T))             # capture time shown at this video frame
        while j + 1 < len(frames) and frames[j + 1] <= t:
            raw = dec.stdout.read(nbytes)
            if len(raw) < nbytes:
                break
            j += 1
            cur_img = Image.frombuffer("RGB", (Wc, Hc), raw, "raw", "RGB", 0, 1)
        if cur_img is None:
            raw = dec.stdout.read(nbytes)
            j = 0
            cur_img = Image.frombuffer("RGB", (Wc, Hc), raw, "raw", "RGB", 0, 1)
        cx, cy, cw, chh = cam_at(t)
        view = cur_img.resize((APP_W, APP_H), Image.LANCZOS, box=(cx, cy, cx + cw, cy + chh))
        sx, sy = APP_W / cw, APP_H / chh

        def to_app(x, y):
            return (x - cx) * sx, (y - cy) * sy

        # highlight: dim around the widget being explained and ring it in the accent colour
        a_hl, rect = 0.0, None
        for h in log["highlights"]:
            if h["t0"] - 0.25 <= t <= h["t1"] + 0.25:
                a = min(_ease((t - h["t0"] + 0.25) / 0.35), _ease((h["t1"] + 0.25 - t) / 0.35))
                if a > a_hl:
                    a_hl, rect = a, h["rect"]
        if rect is not None and a_hl > 0.01:
            x0, y0 = to_app(rect[0], rect[1])
            x1, y1 = to_app(rect[0] + rect[2], rect[1] + rect[3])
            m = Image.new("L", (APP_W, APP_H), 0)
            ImageDraw.Draw(m).rounded_rectangle([x0, y0, x1, y1], 14, fill=255)
            arr = np.asarray(view).astype(np.float32)
            mm = np.asarray(m).astype(np.float32)[..., None] / 255.0
            k = 1.0 - 0.38 * a_hl * (1.0 - mm)
            view = Image.fromarray((arr * k).astype(np.uint8), "RGB")
            ring = Image.new("RGBA", (APP_W, APP_H), (0, 0, 0, 0))
            ImageDraw.Draw(ring).rounded_rectangle([x0, y0, x1, y1], 14, outline=ACCENT + (int(255 * a_hl),), width=3)
            view = Image.alpha_composite(view.convert("RGBA"), ring).convert("RGB")
        frame = bg.copy()
        frame.paste(view, (APP_X, APP_Y), mask)
        # click ripples and the pointer (inside the app area only)
        px, py = to_app(*cur_at(t))
        ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)
        press = 1.0
        for c in log["clicks"]:
            u = t - c["t"]
            if 0 <= u <= 0.5:
                qx, qy = to_app(*c["at"])
                r = 7 + 26 * _ease(u / 0.5)
                al = int(230 * (1 - u / 0.5))
                dr.ellipse([APP_X + qx - r, APP_Y + qy - r, APP_X + qx + r, APP_Y + qy + r], outline=ACCENT + (al,), width=3)
            if -0.05 <= u <= 0.12:
                press = 0.88
        # time-lapse label on the stage, next to the chapter label, whenever the tool runs faster than real time
        k, t_on = speed_at(t)
        a_b = 0.0
        if k > 1.0:                                            # fade in over 0.3 s
            a_b = _ease((t - t_on) / 0.3)
        else:                                                  # fade out over 0.3 s after the return to real time
            prev = [(ts, ks) for ts, ks in speeds if ts <= t]
            if len(prev) >= 2 and prev[-2][1] > 1.0 and t - prev[-1][0] < 0.3:
                k, a_b = prev[-2][1], 1.0 - _ease((t - prev[-1][0]) / 0.3)
        if a_b > 0.01:
            fb = ImageFont.truetype(FONT_VIDEO, 30)
            txt = f"Time-lapse  \u00d7{k * rate_at(max(t_on, t - 0.3)):.0f}"   # tool s per video s
            tw = fb.getlength(txt)
            x0, y0, x1, y1 = badge_x, 42 - 22, badge_x + 46 + tw + 18, 42 + 22
            dr.rounded_rectangle([x0, y0, x1, y1], 22, fill=(0, 0, 0, int(150 * a_b)))
            dr.ellipse([x0 + 18, 42 - 7, x0 + 32, 42 + 7], fill=ACCENT + (int(255 * a_b),))
            dr.text((x0 + 46, 42), txt, font=fb, fill=(255, 255, 255, int(255 * a_b)), anchor="lm")
        frame = Image.alpha_composite(frame.convert("RGBA"), ov)
        if 0 <= px <= APP_W and 0 <= py <= APP_H:
            sp = sprite if press == 1.0 else sprite.resize((int(sprite.width * press), int(sprite.height * press)),
                                                          Image.LANCZOS)
            frame.alpha_composite(sp, (int(APP_X + px - hot[0] * press), int(APP_Y + py - hot[1] * press)))
        enc.stdin.write(frame.convert("RGB").tobytes())
        if i % 600 == 0:
            print(f"  compose {i / OUT_FPS:5.1f} / {dur:.1f} s")
    enc.stdin.close()
    enc.wait()
    dec.stdout.close()
    dec.wait()
    print(f"compose: wrote {out / 'app_tour.mp4'}, {n_out} frames, {n_out / OUT_FPS:.1f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path, nargs="?", default=Path("app_tour"))
    ap.add_argument("--compose", action="store_true", help="pass 2 only, from an earlier capture")
    ap.add_argument("--probe", action="store_true", help="measure the capture speed and save one frame")
    a = ap.parse_args()
    if a.probe:
        capture(a.out, probe=True)
    else:
        if not a.compose:
            capture(a.out)
        compose(a.out)
