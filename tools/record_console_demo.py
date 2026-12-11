"""Record the SECS/GEM demo video from the host console (desktop app), 30 fps, with ffmpeg.

The equipment and the host run in this process over a localhost HSMS link; a script drives the console the way an
operator would: a clean lot, then a lot with theta encoder drift injected, then the Alarms, Lots, SECS log and
Equipment pages. Every frame is the real window (QWidget.grab); a frame is repeated when rendering falls behind, so
the video runs in real time.

    python tools/record_console_demo.py D:/video/WaferRobot/WaferRobot_secsgem_demo.mp4
"""
from __future__ import annotations

import logging
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QLocale, QTimer  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from wafer_gem.adapter import WhrEquipment  # noqa: E402
from wafer_gem.console import theme as T  # noqa: E402
from wafer_gem.console.app import AUTHOR, Console  # noqa: E402
from wafer_gem.host import HostService  # noqa: E402

W, H, FPS = 1920, 1080, 30


def main(out: Path):
    logging.basicConfig(level=logging.WARNING)
    for n in ("secsgem", "hsms_communication", "communication", "hsms"):
        logging.getLogger(n).setLevel(logging.ERROR)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    eq = WhrEquipment("127.0.0.1", port)
    eq.enable()
    db = out.with_suffix(".sqlite")
    db.unlink(missing_ok=True)
    svc = HostService(db, "127.0.0.1", port)
    svc.start()

    QLocale.setDefault(QLocale.c())
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(T.QSS)
    app.setFont(T.font(9.5))
    w = Console(svc)
    w.setFixedSize(W, H)
    w.show()

    out.parent.mkdir(parents=True, exist_ok=True)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         "-metadata", f"artist={AUTHOR}", "-metadata", f"author={AUTHOR}", "-metadata", f"copyright={AUTHOR}",
         "-metadata", "title=Wafer handling robot: SECS/GEM host console", str(out)], stdin=subprocess.PIPE)
    state = {"t0": None, "frames": 0, "orbit": False}

    def grab():
        if state["t0"] is None:
            return
        if state["orbit"]:
            w.plotter.camera.Azimuth(0.6)
            w.view.dirty = True
        img = w.grab().toImage().convertToFormat(QImage.Format_RGB888).scaled(W, H)
        buf = bytes(img.constBits())[: W * H * 3] if img.bytesPerLine() == W * 3 else \
            b"".join(bytes(img.constScanLine(y))[: W * 3] for y in range(H))
        due = int((time.perf_counter() - state["t0"]) * FPS) + 1
        while state["frames"] < due:
            ff.stdin.write(buf)
            state["frames"] += 1

    def at(sec, fn):
        QTimer.singleShot(int(sec * 1000), fn)

    def start(lot, n, fault):
        w.c_fault.setCurrentIndex(w.c_fault.findData(fault))
        w._rcmd("INJECT_FAULT", {"FAULT": fault})
        QTimer.singleShot(300, lambda: (w.e_lot.setText(lot), w.e_n.setValue(n), w._start()))

    # warm-up: link up, reports defined, first render; then the clock starts
    at(0.5, lambda: w._set_ec(2004, 60.0))
    at(3.0, lambda: state.update(t0=time.perf_counter()))
    tl = 3.0
    at(tl + 2.0, lambda: start("LOT-001", 12, "NONE"))                    # clean lot, about 5 s at 60x
    at(tl + 10.0, lambda: w._go(1))                                         # Lots: errors under tolerance
    at(tl + 13.5, lambda: w._go(0))
    at(tl + 14.5, lambda: start("LOT-002", 25, "DRIFT"))                   # drift lot, about 11 s at 60x
    at(tl + 28.0, lambda: w._go(2))                                         # Alarms: diagnosis
    at(tl + 32.5, lambda: w._go(1))                                         # Lots: AWC tangential ramp
    at(tl + 36.5, lambda: w._go(3))                                         # SECS log
    at(tl + 39.5, lambda: w._go(4))                                         # Equipment
    at(tl + 42.5, lambda: (w._go(0), state.update(orbit=True)))            # back to the tool, slow orbit
    at(tl + 48.5, app.quit)

    tick = QTimer()
    tick.timeout.connect(grab)
    tick.start(1000 // FPS)
    app.exec()
    ff.stdin.close()
    ff.wait()
    svc.stop()
    eq.disable()
    print(f"wrote {out}, {state['frames']} frames, {state['frames'] / FPS:.1f} s")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("WaferRobot_secsgem_demo.mp4"))
