"""The only module that imports secsgem (pinned to 0.3.0 in requirements.txt).

secsgem 0.3.0 is labelled work in progress by its author, so every call into it is kept here: if its API
changes, this file is the one to fix.

WhrEquipment  GemEquipmentHandler around gem_model.LotRun, passive HSMS (waits for the host).
WhrHost       GemHostHandler that sets up reports and alarms and logs every message it sends or receives.
NoteEquipment, NoteHost  the same two with the note link of agent_link.py: OperatorNote out, NOTE_ORDER and NOTE_CLOSE back.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from typing import Callable

import secsgem.common
import secsgem.gem
import secsgem.hsms
import secsgem.secs
from secsgem.gem.control_state_machine import ControlState
from secsgem.secs.variables import F8, I4, U4, Binary, String

from . import gem_model as gm

TYPES = {"A": String, "U4": U4, "F8": F8, "B": Binary}
HCACK = secsgem.secs.data_items.HCACK
ALCD = secsgem.secs.data_items.ALCD
ALARM_CATEGORY = {5001: ALCD.EQUIPMENT_STATUS_WARNING, 5002: ALCD.PARAMETER_CONTROL_ERROR,
                  5003: ALCD.PARAMETER_CONTROL_ERROR, 5004: ALCD.EQUIPMENT_STATUS_WARNING,
                  5005: ALCD.PARAMETER_CONTROL_WARNING}
log = logging.getLogger("wafer_gem")


def _plain(v):
    """secsgem variable or plain value -> plain Python value."""
    return v.get() if hasattr(v, "get") else v


def settings(role: str, address: str, port: int) -> secsgem.hsms.HsmsSettings:
    eq = role == "equipment"
    return secsgem.hsms.HsmsSettings(
        address=address, port=port, session_id=0,
        connect_mode=secsgem.hsms.HsmsConnectMode.PASSIVE if eq else secsgem.hsms.HsmsConnectMode.ACTIVE,
        device_type=secsgem.common.DeviceType.EQUIPMENT if eq else secsgem.common.DeviceType.HOST)


# -- equipment ------------------------------------------------------------------------------------------------


class WhrEquipment(secsgem.gem.GemEquipmentHandler):
    """Virtual wafer handling robot. Runs one lot at a time on the Python model, paced by SimSpeed."""

    def __init__(self, address: str = "127.0.0.1", port: int = 5000):
        super().__init__(settings("equipment", address, port))
        self.sv_values = {v.name: (0.0 if v.kind == "F8" else 0 if v.kind == "U4" else "") for v in gm.STATUS_VARIABLES}
        self.sv_values.update(ProcessState="IDLE", ArmMode="SINGLE", LotID="", FrictionMargin=100.0,
                              FrictionMarginMin=100.0)
        self.arm_mode = "SINGLE"
        self.fault = "NONE"
        self.next_ll = 0          # load lock for the next lot: the EFEM alternates LL-A and LL-B, so one lot's load
        #                           lock vents and takes the next FOUP while the other one serves the robot
        for v in gm.STATUS_VARIABLES:
            self.status_variables[v.id] = secsgem.gem.StatusVariable(v.id, v.name, v.unit, TYPES[v.kind])
        for v in gm.DATA_VALUES:
            self.data_values[v.id] = secsgem.gem.DataValue(v.id, v.name, TYPES[v.kind])
        self._dv_types = {v.id: TYPES[v.kind] for v in gm.DATA_VALUES}
        for c in gm.EQUIPMENT_CONSTANTS:
            self.equipment_constants[c.id] = secsgem.gem.EquipmentConstant(
                c.id, c.name, c.lo, c.hi, c.default, c.unit, F8, use_callback=False)
        for ceid, (name, dvs) in gm.COLLECTION_EVENTS.items():
            self.collection_events[ceid] = secsgem.gem.CollectionEvent(ceid, name, dvs)
        for a in gm.ALARMS:
            self.alarms[a.id] = secsgem.gem.Alarm(a.id, a.name, a.text, int(ALARM_CATEGORY[a.id]),
                                                  gm.ALARM_SET_CE, gm.ALARM_CLEARED_CE)
        for name, prm in gm.REMOTE_COMMANDS.items():
            self.remote_commands[name] = secsgem.gem.RemoteCommand(name, name, prm, gm.RCMD_DONE)
        self._out: queue.Queue = queue.Queue()
        self._run: threading.Thread | None = None
        self._pause = threading.Event()
        self._stop = threading.Event()
        self._control = None
        threading.Thread(target=self._sender, daemon=True, name="whr-sender").start()
        threading.Thread(target=self._watch_control_state, daemon=True, name="whr-control").start()

    # values -------------------------------------------------------------------------------------------------
    def on_sv_value_request(self, svid, status_variable):
        return status_variable.value_type(self.sv_values[status_variable.name])

    def on_dv_value_request(self, dvid, data_value):
        return data_value.value_type("" if data_value.value_type is String else 0)

    def ec(self) -> dict:
        return {c.id: float(_plain(self.equipment_constants[c.id].value)) for c in gm.EQUIPMENT_CONSTANTS}

    # ordered output: every S6F11 and S5F1 goes through one queue, so the host sees them in model order -----
    def _sender(self):
        while True:
            fn = self._out.get()
            try:
                if self.communication_state.current.name == "COMMUNICATING":
                    self.send_and_waitfor_response(fn)
            except Exception:                                    # noqa: BLE001 - a lost host must not stop the tool
                log.exception("send failed")

    def emit(self, ceid: int, ctx: dict | None = None):
        """Send S6F11 for ceid now, with data values from ctx (snapshot, not read later)."""
        ctx = ctx or {}
        link = self.registered_collection_events.get(ceid)
        if link is None or not link.enabled:
            return
        reports = []
        for rptid in link.reports:
            rep = self.registered_reports[rptid]
            vals = []
            for var in rep.vars:
                vid = _plain(var)
                if vid in ctx and vid in self._dv_types:
                    vals.append(self._dv_types[vid](ctx[vid]))
                elif vid in self.status_variables:
                    vals.append(self.on_sv_value_request(vid, self.status_variables[vid]))
                elif vid in self.data_values:
                    vals.append(self.on_dv_value_request(vid, self.data_values[vid]))
            reports.append({"RPTID": rptid, "V": vals})
        self._out.put(self.stream_function(6, 11)({"DATAID": 1, "CEID": ceid, "RPT": reports}))

    def raise_alarm(self, alid: int, ctx: dict, on: bool = True):
        a = self.alarms[alid]
        if a.set == on:
            return
        a.set = on
        if a.enabled:
            self._out.put(self.stream_function(5, 1)({"ALCD": a.code | (ALCD.ALARM_SET if on else 0),
                                                      "ALID": alid, "ALTX": a.text}))
        self.emit(gm.ALARM_SET_CE if on else gm.ALARM_CLEARED_CE, ctx)

    def _watch_control_state(self):
        while True:
            cur = self._control_state.current
            if cur != self._control:
                self._control = cur
                self.emit(gm.CONTROL_STATE_CHANGED, {3010: getattr(cur, "name", str(cur))})
            time.sleep(0.2)

    # remote commands: only in ONLINE-REMOTE -------------------------------------------------------------------
    def _on_s02f41(self, handler, message):
        if self._control_state.current != ControlState.ONLINE_REMOTE:
            return self.stream_function(2, 42)({"HCACK": secsgem.secs.data_items.HCACK.CANT_PERFORM_NOW, "PARAMS": []})
        return super()._on_s02f41(handler, message)

    def _on_rcmd_START(self, LOTID="LOT", NWAFERS="25"):  # noqa: N802, N803 - SECS names
        if self._run is not None and self._run.is_alive():
            log.warning("START ignored: lot %s still running", self.sv_values["LotID"])
            return
        self._stop.clear(); self._pause.clear()
        for alid in list(self.alarms):
            self.raise_alarm(alid, {3009: alid}, on=False)
        self._run = threading.Thread(target=self._run_lot, args=(str(LOTID), int(NWAFERS)), daemon=True,
                                     name="whr-lot")
        self._run.start()

    def _on_rcmd_STOP(self):  # noqa: N802
        self._stop.set(); self._pause.clear()

    def _on_rcmd_ABORT(self):  # noqa: N802
        self._stop.set(); self._pause.clear()

    def _on_rcmd_PAUSE(self):  # noqa: N802
        if self.sv_values["ProcessState"] == "RUNNING":
            self._pause.set(); self.sv_values["ProcessState"] = "PAUSED"

    def _on_rcmd_RESUME(self):  # noqa: N802
        if self.sv_values["ProcessState"] == "PAUSED":
            self._pause.clear(); self.sv_values["ProcessState"] = "RUNNING"

    def _on_rcmd_SET_ARM_MODE(self, MODE="SINGLE"):  # noqa: N802, N803
        if str(MODE).upper() in ("SINGLE", "DUAL"):
            self.arm_mode = str(MODE).upper()
            self.sv_values["ArmMode"] = self.arm_mode

    def _on_rcmd_INJECT_FAULT(self, FAULT="NONE"):  # noqa: N802, N803
        if str(FAULT).upper() in gm.FAULTS:
            self.fault = str(FAULT).upper()

    # the lot ------------------------------------------------------------------------------------------------
    def _run_lot(self, lot_id: str, n: int):
        ec = self.ec()
        try:
            run = gm.LotRun(gm.lot_params(ec, self.arm_mode, self.fault, n), lot_id, self.next_ll)
            self.next_ll ^= 1
        except Exception:                                        # noqa: BLE001
            log.exception("lot set-up failed")
            return
        sv = self.sv_values
        sv.update(LotID=lot_id, ProcessState="RUNNING", WaferCount=0, Throughput=0.0, SimTime=0.0,
                  ArmMode=self.arm_mode, FrictionMargin=100.0, FrictionMarginMin=100.0)
        t_model = 0.0
        stopped = False
        for e in run.events():
            # pace: model time advances at SimSpeed model-seconds per second, SimTime updated as it goes
            while t_model < e.t - 1e-9:
                if self._stop.is_set():
                    stopped = True
                    break
                if self._pause.is_set():
                    time.sleep(0.05)
                    continue
                speed = max(1.0, float(_plain(self.equipment_constants[2004].value)))
                dt = min(e.t - t_model, 0.05 * speed)
                time.sleep(dt / speed)
                t_model += dt
                sv["SimTime"] = t_model
            if stopped:
                break
            for k, v in e.sv.items():
                if k == "SimTime" or (k == "ProcessState" and sv["ProcessState"] == "PAUSED"):
                    continue
                sv[k] = v
            sv["SimTime"] = max(t_model, e.t)
            if e.kind == "ce":
                if e.id == gm.LOT_COMPLETED:
                    continue
                self.emit(e.id, e.ctx)
            elif e.kind == "alarm_set":
                self.raise_alarm(e.id, e.ctx, on=True)
        if stopped:
            sv["ProcessState"] = "STOPPED"
        sv["SimTime"] = t_model if stopped else sv["SimTime"]
        self.emit(gm.LOT_COMPLETED, {3001: lot_id})
        if sv["ProcessState"] == "STOPPED":
            time.sleep(0.2)
            sv["ProcessState"] = "IDLE"


# -- host ---------------------------------------------------------------------------------------------------


class WhrHost(secsgem.gem.GemHostHandler):
    """Host side. on_message(direction, stream, function, text) is called for every message."""

    def __init__(self, address: str = "127.0.0.1", port: int = 5000,
                 on_message: Callable[[str, int, int, str], None] | None = None):
        super().__init__(settings("host", address, port))
        self._on_message = on_message or (lambda *a: None)
        self.protocol.events.message_received += self._rx
        proto = self.protocol
        for name in ("send_and_waitfor_response", "send_response", "send_stream_function"):
            orig = getattr(proto, name)
            setattr(proto, name, self._wrap_tx(orig))

    def _describe(self, msg):
        try:
            fn = self.settings.streams_functions.decode(msg)
            return f"S{msg.header.stream}F{msg.header.function}", str(fn)
        except Exception:                                        # noqa: BLE001
            return f"S{msg.header.stream}F{msg.header.function}", ""

    def _rx(self, data):
        msg = data.get("message")
        if msg is None or not hasattr(msg.header, "stream"):
            return
        self._on_message("rx", msg.header.stream, msg.header.function, self._describe(msg)[1])

    def _wrap_tx(self, orig):
        def send(*args, **kwargs):
            fn = args[0] if args else None
            if hasattr(fn, "stream"):
                self._on_message("tx", fn.stream, fn.function, str(fn))
            rsp = orig(*args, **kwargs)
            if rsp is not None and hasattr(rsp, "header") and hasattr(rsp.header, "stream"):
                self._on_message("rx", rsp.header.stream, rsp.header.function, self._describe(rsp)[1])
            return rsp
        return send

    def setup(self):
        """S2F37/S2F33 clear, then define, link and enable one report per collection event, enable alarms."""
        self.clear_collection_events()
        for rptid, (ceid, (_, dvs)) in enumerate(gm.COLLECTION_EVENTS.items(), start=1):
            # Every report also carries the tool's status variables as they are at the event, so the host never
            # has to pair an event with a later 4 Hz poll: in a time-lapse the poll is tens of model seconds
            # behind, and a card fed by it would show another wafer than the tile fed by the event. ArmMode
            # (1104) is left out: the robot in the CAD has one arm.
            vids = list(dvs)
            for sv in gm.REPORT_SVIDS:
                if sv not in vids:
                    vids.append(sv)
            self.subscribe_collection_event(ceid, vids, rptid)
        for a in gm.ALARMS:
            self.enable_alarm(a.id)
        self.go_online()

    def read_svs(self, svids: list[int]) -> list:
        rsp = self.send_and_waitfor_response(self.stream_function(1, 3)(svids))
        return self.settings.streams_functions.decode(rsp).get() if rsp is not None else []

    def set_ec(self, ecid: int, value: float) -> int:
        rsp = self.send_and_waitfor_response(self.stream_function(2, 15)([{"ECID": ecid, "ECV": F8(value)}]))
        return self.settings.streams_functions.decode(rsp).get() if rsp is not None else -1

    def read_ecs(self, ecids: list[int]) -> list:
        rsp = self.send_and_waitfor_response(self.stream_function(2, 13)(ecids))
        return self.settings.streams_functions.decode(rsp).get() if rsp is not None else []

    def command(self, rcmd: str, params: dict | None = None):
        rsp = self.send_remote_command(rcmd, [[k, str(v)] for k, v in (params or {}).items()])
        return rsp.HCACK.get() if rsp is not None else -1


# -- the note link -------------------------------------------------------------------------------------------


class NoteEquipment(WhrEquipment):
    """The virtual tool with the note link: it reports an operator note as collection event OperatorNote and takes the
    orders back as remote commands. What an order means is decided by on_note_command, which agent_link.Tool sets:
    on_note_command(rcmd, {CPNAME: value}) -> (HCACK, [(CPNAME, CPACK), ...])."""

    def __init__(self, address: str = "127.0.0.1", port: int = 5000):
        super().__init__(address, port)
        for v in gm.NOTE_DATA_VALUES:
            self.data_values[v.id] = secsgem.gem.DataValue(v.id, v.name, TYPES[v.kind])
            self._dv_types[v.id] = TYPES[v.kind]
        for ceid, (name, dvs) in gm.NOTE_EVENTS.items():
            self.collection_events[ceid] = secsgem.gem.CollectionEvent(ceid, name, dvs)
        for name, prm in gm.NOTE_COMMANDS.items():
            self.remote_commands[name] = secsgem.gem.RemoteCommand(name, name, prm, gm.NOTE_CLOSED)
        self.on_note_command = None

    def listening(self) -> bool:
        """A host is connected, has asked for the note event and may send commands (ONLINE-REMOTE)."""
        link = self.registered_collection_events.get(gm.OPERATOR_NOTE)
        return (link is not None and link.enabled and self.communication_state.current.name == "COMMUNICATING"
                and self._control_state.current == ControlState.ONLINE_REMOTE)

    def _on_s02f41(self, handler, message):
        function = self.settings.streams_functions.decode(message)
        rcmd = function.RCMD.get()
        if rcmd not in gm.NOTE_COMMANDS:
            return super()._on_s02f41(handler, message)
        if self._control_state.current != ControlState.ONLINE_REMOTE or self.on_note_command is None:
            code, bad = HCACK.CANT_PERFORM_NOW, []
        else:
            code, bad = self.on_note_command(rcmd, {p["CPNAME"]: p["CPVAL"] for p in function.PARAMS.get()})
        return self.stream_function(2, 42)({"HCACK": code, "PARAMS": [{"CPNAME": n, "CPACK": c} for n, c in bad]})


class NoteHost(WhrHost):
    """Host side of the note link. on_note(lot, note, time, text, state) and on_closed(lot, note, orders in force) are
    called from a thread of their own, so they may send commands and wait for the answers."""

    def __init__(self, address: str = "127.0.0.1", port: int = 5000, on_message=None, on_note=None, on_closed=None):
        super().__init__(address, port, on_message)
        self.on_note = on_note or (lambda *a: None)
        self.on_closed = on_closed or (lambda *a: None)
        self._notes: queue.Queue = queue.Queue()
        self.events.collection_event_received += self._note_event
        threading.Thread(target=self._note_worker, daemon=True, name="whr-notes").start()

    def setup(self):
        super().setup()
        for rptid, (ceid, (_, dvs)) in enumerate(gm.NOTE_EVENTS.items(), start=101):
            self.subscribe_collection_event(ceid, list(dvs), rptid)

    def _note_event(self, data):
        ceid = int(_plain(data["ceid"]))
        if ceid in gm.NOTE_EVENTS:
            self._notes.put((ceid, {int(_plain(v["dvid"])): _plain(v["value"]) for v in data["values"]}))

    def _note_worker(self):
        while True:
            ceid, v = self._notes.get()
            try:
                if ceid == gm.OPERATOR_NOTE:
                    self.on_note(v[3001], v[3013], v[3014], bytes(v[3015]).decode("utf-8"), bytes(v[3016]).decode("utf-8"))
                else:
                    self.on_closed(v[3001], v[3013], v[3017])
            except Exception:                                    # noqa: BLE001 - one bad note must not stop the host
                log.exception("note handling failed")

    def note_command(self, rcmd: str, params: list[tuple]):
        """Send NOTE_ORDER or NOTE_CLOSE. A parameter value goes as I4 (int), A (str) or B (bytes).
        Returns (HCACK, [(CPNAME, CPACK), ...]); HCACK -1 when the tool did not answer."""
        typed = lambda x: Binary(x) if isinstance(x, bytes) else I4(x) if isinstance(x, int) else String(x)  # noqa: E731
        rsp = self.send_and_waitfor_response(self.stream_function(2, 41)(
            {"RCMD": rcmd, "PARAMS": [{"CPNAME": k, "CPVAL": typed(x)} for k, x in params]}))
        if rsp is None:
            return -1, []
        ans = self.settings.streams_functions.decode(rsp)
        return ans.HCACK.get(), [(p.CPNAME.get(), p.CPACK.get()) for p in ans.PARAMS]
