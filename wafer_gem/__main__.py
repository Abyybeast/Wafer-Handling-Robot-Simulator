"""python -m wafer_gem demo | equipment | host | lot | agent

demo       equipment and the host console (desktop app) in one process
equipment  the virtual robot only, passive HSMS on --port (default 5000)
host       the host console only, connects to --address:--port
lot        run one lot without communication and print the alarms and the diagnosis
agent      operator notes and the AI's orders over the link (agent_link.py): --lot T12 for one lot, --all for the report
"""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m wafer_gem", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("demo", "equipment", "host", "lot", "agent"))
    ap.add_argument("--address", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000, help="HSMS port")
    ap.add_argument("--db", type=Path, default=ROOT / "wafer_gem" / "runs" / "whr_log.sqlite")
    ap.add_argument("--screenshot", type=Path, help="save a window screenshot after 4 s and quit (checks)")
    ap.add_argument("--operator-view", action="store_true",
                    help="console as for a real tool: the virtual tool runs in real time (SimSpeed 1), and simulation speed "
                         "and fault injection are hidden")
    ap.add_argument("--fault", default="NONE", help="lot mode: NONE, TEACH, OFFCENTER, PADWEAR, DRIFT")
    ap.add_argument("--arm", default="SINGLE", help="lot mode: SINGLE or DUAL")
    ap.add_argument("--wafers", type=int, default=25, help="lot mode: wafers in the lot")
    ap.add_argument("--lot", help="agent mode: a counted note scenario of agent version 7, T12 by default")
    ap.add_argument("--all", action="store_true", help="agent mode: every counted note scenario, written to results/gem_link/")
    a = ap.parse_args(argv)
    fmt = "%(asctime)s %(name)s %(levelname)s %(message)s"
    if sys.stderr is None:                     # started with pythonw (launcher): no console, log to a file
        a.db.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(level=logging.INFO, format=fmt, filename=a.db.parent / "console.log", encoding="utf-8")
    else:
        logging.basicConfig(level=logging.INFO, format=fmt)
    for noisy in ("secsgem", "hsms_communication", "communication", "hsms"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    for quiet in ("wafer_gem.adapter.WhrEquipment", "wafer_gem.adapter.WhrHost", "wafer_gem.adapter.NoteEquipment",
                  "wafer_gem.adapter.NoteHost"):
        logging.getLogger(quiet).setLevel(logging.ERROR)     # secsgem prints every subscribe step at INFO

    class _ClosedLink(logging.Filter):
        # the peer closing the HSMS socket on exit is logged by secsgem as an ERROR with WinError 10054
        def filter(self, rec):
            return not (rec.exc_info and isinstance(rec.exc_info[1], ConnectionResetError))
    for h in logging.getLogger().handlers:
        h.addFilter(_ClosedLink())

    default_hook = threading.excepthook

    def hook(args):
        # secsgem 0.3.0 on Windows: the server thread calls shutdown() on an unconnected socket when the link
        # closes and dies with WinError 10057; the link itself is fine, so do not print it
        if isinstance(args.exc_value, OSError) and getattr(args.exc_value, "winerror", None) in (10057, 10054) \
                and "secsgem" in (args.thread.name if args.thread else ""):
            return
        default_hook(args)
    threading.excepthook = hook

    if a.mode == "agent":
        from .agent_link import main as agent_main
        return agent_main(a.lot, a.all)

    if a.mode == "lot":
        from . import gem_model as gm
        evs, sv = gm.run_lot(arm_mode=a.arm.upper(), fault=a.fault.upper(), n_wafers=a.wafers, lot_id="CLI")
        al = [(e.id, e.ctx.get(3003, "")) for e in evs if e.kind == "alarm_set"]
        for e in evs:
            if e.kind == "alarm_set":
                print(f"t = {e.t:8.1f} s  ALID {e.id} {gm.ALARM_BY_ID[e.id].name:20s} at {e.ctx.get(3003, '')}")
        print(f"wafers {sv['WaferCount']}, throughput {sv['Throughput']:.1f} wafers/h, state {sv['ProcessState']}")
        print("diagnosis: %s, %s" % gm.diagnose(al))
        return

    eq = None
    if a.mode in ("demo", "equipment"):
        from .adapter import WhrEquipment
        eq = WhrEquipment(a.address, a.port)
        if a.operator_view:     # a real tool runs in real time: the console hides SimSpeed, so it must not be above 1
            eq.equipment_constants[2004].value = 1.0
        eq.enable()
        logging.info("equipment listening on %s:%d (HSMS passive)", a.address, a.port)
    if a.mode in ("demo", "host"):
        from .console.app import run
        from .host import HostService
        svc = HostService(a.db, a.address, a.port)
        svc.start()
        raise SystemExit(run(svc, eq, a.screenshot, a.operator_view))
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        eq.disable()


if __name__ == "__main__":
    main()
