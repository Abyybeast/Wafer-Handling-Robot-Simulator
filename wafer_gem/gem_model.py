"""GEM model of the wafer handling robot (WHR) and the lot runner that feeds it.

This module does not import secsgem. It defines the GEM identifiers (status variables, equipment constants,
data values, collection events, alarms, remote commands) and runs one lot of the Python cluster-tool model
(``wafer_sim.cluster.ClusterTool``), turning what happens in the model into a time-ordered list of GEM
events: collection events with their data, alarms set and cleared, and the status-variable snapshot.

What the equipment can know. A real tool does not know the true placement error or the pad friction; it
knows its own commands, its encoders and its sensors. The detectors below use:
  * the AWC through-beam readings at each PM port (sensor),
  * the planned peak wafer acceleration of each loaded move and the pad friction the tool is configured
    with (PadMuStatic, an equipment constant), giving the friction margin it believes it has,
  * the wafer offset on the blade after a move from the slip model, standing in for a wafer-presence /
    position sensor on the end effector (proposed for WRH-E01 rev B, not fitted),
  * the placement error from the model, standing in for a centre-finding check in the process module.
The last two are model truth used in place of sensors the tool does not have yet; the docs say so.
"""
from __future__ import annotations

import math
import heapq
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from wafer_sim import cluster, motion, params

# -- identifiers ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Var:
    id: int
    name: str
    unit: str
    kind: str          # "A" (ASCII), "U4", "F8", "B" (binary)
    desc: str


# SVIDs 1001 to 1005 are taken by secsgem's built-in variables (clock, control state, events and alarms
# enabled, alarms set), so the robot's own variables start at 1101.
STATUS_VARIABLES = [
    Var(1101, "ProcessState", "", "A", "IDLE, RUNNING, PAUSED, ALARM, STOPPED"),
    Var(1102, "WaferCount", "", "U4", "wafers returned to their load-lock slot in this lot"),
    Var(1103, "LastPlaceError", "mm", "F8", "placement error of the last wafer put in a PM"),
    Var(1104, "ArmMode", "", "A", "SINGLE or DUAL"),
    Var(1105, "Throughput", "1/h", "F8", "wafers per hour: the rate over 10 completed wafers, averaged over the "
                                        "last 3 completions (one per PM); 0 until 12 wafers are back"),
    Var(1106, "FrictionMargin", "%", "F8", "100 (1 - a_wafer / (mu_s g)) of the last loaded move, mu_s = PadMuStatic"),
    Var(1107, "SimTime", "s", "F8", "model time since LotStarted"),
    Var(1108, "LastAwcRadial", "mm", "F8", "radial wafer offset read by AWC at the last PM put"),
    Var(1109, "LastAwcTangential", "mm", "F8", "tangential wafer offset read by AWC at the last PM put"),
    Var(1110, "LotID", "", "A", "lot being run"),
    Var(1111, "FrictionMarginMin", "%", "F8", "lowest FrictionMargin of the loaded moves of this lot (100 before any)"),
]

REPORT_SVIDS = tuple(v.id for v in STATUS_VARIABLES if v.id != 1104)     # status sent with every event report

DATA_VALUES = [
    Var(3001, "LotID", "", "A", "lot identifier from START"),
    Var(3002, "Slot", "", "U4", "load-lock slot of the wafer, 1 to 25"),
    Var(3003, "Station", "", "A", "LL-A, LL-B, PM1, PM2, PM3"),
    Var(3004, "PositionError", "mm", "F8", "placement error at the station"),
    Var(3005, "WaferID", "", "U4", "wafer number in the lot, 1 to n"),
    Var(3006, "AwcRadial", "mm", "F8", "AWC radial reading at this put"),
    Var(3007, "AwcTangential", "mm", "F8", "AWC tangential reading at this put"),
    Var(3008, "SlipDistance", "mm", "F8", "wafer movement on the pads during the move"),
    Var(3009, "AlarmID", "", "U4", "alarm that was set or cleared"),
    Var(3010, "ControlState", "", "A", "new control state"),
    Var(3011, "LotSize", "", "U4", "wafers in the lot"),
    Var(3012, "ProcessTime", "s", "F8", "process time of the step that started (params.json t_proc of the PM)"),
]


@dataclass(frozen=True)
class Const:
    id: int
    name: str
    unit: str
    lo: float
    hi: float
    default: float
    param: str | None   # wafer_sim parameter it overrides, None for emulator settings
    desc: str


def _row(key):
    return next(r for r in params.rows() if r["key"] == key)


EQUIPMENT_CONSTANTS = [
    Const(2001, "AccelMax", "m/s2", *_row("a_max")["phys"], _row("a_max")["value"], "a_max",
          "loaded wafer acceleration limit of the planner (params.json a_max, design 2.0 m/s2)"),
    Const(2002, "PadMuStatic", "", *_row("mu_s")["phys"], _row("mu_s")["value"], "mu_s",
          "pad friction the tool is configured with; literature 0.30 until the rig measures it"),
    # The tool ships with the planner on. Off (the simulator baseline in params.json) limits r phi'' and phi'
    # separately, so their vector sum on the wafer reaches 2.437 m/s2 = 82.8 % of mu_s g in a loaded turn of
    # 108 deg or more: above the 80 % that slip_margin 1.25 allows. On costs 0.1 WPH (139.7 to 139.6, README).
    Const(2003, "SlipAwarePlanner", "", 0, 1, 1, "slip_aware",
          "1 = time-scale loaded moves to a_wafer <= mu_s g / slip_margin (tool default); 0 = simulator baseline"),
    Const(2004, "SimSpeed", "", 1, 10000, 20, None, "emulator: model seconds per wall-clock second"),
]

LOT_STARTED, WAFER_PICKED, WAFER_PLACED, LOT_COMPLETED, SLIP_RISK_HIGH, CONTROL_STATE_CHANGED = 201, 202, 203, 204, 205, 206
ALARM_SET_CE, ALARM_CLEARED_CE, RCMD_DONE = 207, 208, 209
PROCESS_STARTED, PROCESS_COMPLETED = 210, 211

COLLECTION_EVENTS = {
    LOT_STARTED: ("LotStarted", [3001, 3011, 3003]),         # 3003: the load lock that holds the lot
    WAFER_PICKED: ("WaferPicked", [3005, 3002, 3003]),
    WAFER_PLACED: ("WaferPlaced", [3005, 3002, 3003, 3004, 3006, 3007]),
    LOT_COMPLETED: ("LotCompleted", [3001, 1102, 1105]),
    SLIP_RISK_HIGH: ("SlipRiskHigh", [1106, 3003]),
    CONTROL_STATE_CHANGED: ("ControlStateChanged", [3010]),
    ALARM_SET_CE: ("AlarmSet", [3009, 3003]),
    ALARM_CLEARED_CE: ("AlarmCleared", [3009]),
    RCMD_DONE: ("RemoteCommandDone", []),
    PROCESS_STARTED: ("ProcessStarted", [3005, 3002, 3003, 3012]),     # PM slit valve closed behind the wafer
    PROCESS_COMPLETED: ("ProcessCompleted", [3005, 3002, 3003]),       # PM step done, wafer waits for the robot
}


@dataclass(frozen=True)
class AlarmDef:
    id: int
    name: str
    text: str
    scenario: str
    threshold: str


ALARMS = [
    AlarmDef(5001, "WaferOffCenter", "AWC corrected a wafer more than 0.3 mm off centre", "offcenter",
             "AWC radial reading > 3 tol_place = 0.3 mm (design: three times the placement tolerance)"),
    AlarmDef(5002, "WaferSlipDetected", "wafer moved on the pads during a loaded move", "padwear",
             "wafer offset on the blade > tol_place = 0.1 mm after a move, or wafer off the pads"),
    AlarmDef(5003, "PositionError", "wafer placed outside the 0.1 mm tolerance", "teach",
             "placement error > tol_place = 0.1 mm (params.json, Rorze RR493L180 +/-0.1 mm)"),
    AlarmDef(5004, "ThetaDriftSuspected", "AWC sees the same tangential offset at every PM", "drift",
             "last 3 PM puts at 2 or more PMs: |AWC tangential| > tol_place / 2, same sign, |AWC radial| < tol_place / 2"),
    AlarmDef(5005, "FrictionMarginLow", "planned wafer acceleration above 80 % of mu_s g", "",
             "FrictionMargin < 100 (1 - 1 / slip_margin) = 20 % (params.json slip_margin 1.25)"),
]
ALARM_BY_ID = {a.id: a for a in ALARMS}
DIAGNOSTIC_ALARMS = {5001, 5002, 5003, 5004}

REMOTE_COMMANDS = {
    "START": ["LOTID", "NWAFERS"],
    "STOP": [],
    "PAUSE": [],
    "RESUME": [],
    "ABORT": [],
    "SET_ARM_MODE": ["MODE"],
    "INJECT_FAULT": ["FAULT"],      # emulator only: selects one of the four fault scenarios for the next lot
}

# The note link (wafer_gem/agent_link.py): an operator note goes to the host as a collection event, and the orders that the
# host's reader makes of it come back as remote commands. SECS-II text items are ASCII and a command parameter has no
# floating-point format (SEMI E5, CPVAL), so a note in any language and the JSON of the tool state travel as binary items
# holding UTF-8, and a number with a fraction travels as decimal text.
NOTE_DATA_VALUES = [
    Var(3013, "NoteID", "", "U4", "number of the operator note in this lot, from 0"),
    Var(3014, "NoteTime", "s", "F8", "model time at which the note was written"),
    Var(3015, "NoteText", "", "B", "the note as written, UTF-8"),
    Var(3016, "ToolState", "", "B", "what the tool tracks (robot, chambers, load locks, wafer counts) as JSON, UTF-8"),
    Var(3017, "OrdersInForce", "", "U4", "orders of this note that the planner keeps from now on"),
]
OPERATOR_NOTE, NOTE_CLOSED = 212, 213
NOTE_EVENTS = {
    OPERATOR_NOTE: ("OperatorNote", [3001, 3013, 3014, 3015, 3016]),
    NOTE_CLOSED: ("NoteClosed", [3001, 3013, 3017]),            # completion of NOTE_ORDER (HCACK 4) and NOTE_CLOSE
}
NOTE_COMMANDS = {
    "NOTE_ORDER": ["NOTEID", "KIND", "PM", "LL", "WAFER", "IN_S", "PICKS", "CHAMBERS"],    # one order of agent version 7
    "NOTE_CLOSE": ["NOTEID", "CONFIDENCE", "ANSWER_S", "UNDERSTOOD", "REPLY"],             # ANSWER_S: emulator clock only
}

# Fault scenarios: the four of the project (web/studies.js), starting at the beginning of the lot so a short
# demo lot shows them. Values are the ones used in the web simulator's fault studies.
FAULTS = {
    "NONE": {},
    "TEACH": dict(f_teach_dr=0.30, f_teach_dt=-0.15, f_teach_dr_start=0, f_teach_dt_start=0),
    "OFFCENTER": dict(f_offcenter=0.5, f_offcenter_start=0),
    "PADWEAR": dict(f_mu_drop=0.08, f_mu_drop_start=0),
    "DRIFT": dict(f_drift=20, f_drift_start=0),
}
FAULT_ALARM = {"TEACH": 5003, "OFFCENTER": 5001, "PADWEAR": 5002, "DRIFT": 5004}

PROCESS_STATES = ("IDLE", "RUNNING", "PAUSED", "ALARM", "STOPPED")
# Throughput (SV 1105). One rate is taken over 10 completed wafers: 9 intervals, 3 returns of each PM. Such a
# window starts and ends on wafers of the same PM, so it reads that PM alone: 141.6 WPH on PM1 (cycle 76.28 s),
# 140.7 on PM2 and PM3 (76.75 s). The mean of the rates at the last 3 completions, one per PM, is the tool:
# 141.0 WPH. It needs 10 + 3 - 1 = 12 wafers.
THROUGHPUT_WINDOW = 10
N_PM = sum(1 for _s in params.load()["stations"] if _s["kind"] == "PM")
THROUGHPUT_WAFERS = THROUGHPUT_WINDOW + N_PM - 1


# -- lot runner -----------------------------------------------------------------------------------------------


@dataclass
class GemEvent:
    t: float                     # model time, s
    kind: str                    # "ce", "alarm_set", "alarm_clear"
    id: int
    ctx: dict = field(default_factory=dict)
    sv: dict = field(default_factory=dict)   # status variables as they are when this event happens


def lot_params(ec: dict, arm_mode: str, fault: str, n_wafers: int) -> dict:
    """wafer_sim parameters for one lot: equipment constants, arm mode, fault scenario, lot size."""
    over = {}
    for c in EQUIPMENT_CONSTANTS:
        if c.param is None:
            continue
        v = ec.get(c.id, c.default)
        over[c.param] = ("On" if v >= 0.5 else "Off") if c.param == "slip_aware" else float(v)
    over["robot"] = "Dual-arm" if arm_mode == "DUAL" else "Single-arm"
    over["n_wafers"] = int(n_wafers)
    over.update(FAULTS[fault])
    return params.load(**over)


class LotRun:
    """Runs one lot of the cluster-tool model and yields GEM events in model-time order."""

    def __init__(self, P: dict, lot_id: str, first_ll: int = 0):
        self.P = P
        self.lot_id = lot_id
        self.ct = cluster.ClusterTool(P, physics=True, first_ll=first_ll)
        self.n = len(self.ct.wafers)
        g = P["g"]
        self.mu_cfg = P["mu_s"]          # what the tool believes (PadMuStatic)
        self.g = g
        self.tol = P["tol_place"]
        self.util_max = 1.0 / P["slip_margin"]
        self.ext_peak = motion.plan_extend(P, P["r_st"] - P["r_ret"], True)[1]
        self.sv = dict(ProcessState="RUNNING", WaferCount=0, LastPlaceError=0.0,
                       ArmMode="DUAL" if self.ct.nb == 2 else "SINGLE", Throughput=0.0, FrictionMargin=100.0,
                       FrictionMarginMin=100.0,
                       SimTime=0.0, LastAwcRadial=0.0, LastAwcTangential=0.0, LotID=lot_id)
        self.alarms_set: set[int] = set()
        self._done_times: list[float] = []
        self._pm_awc = deque(maxlen=3)
        self._idx = dict(picks=0, places=0, slips=0, segments=0, pm=0)
        self._ahead: list = []           # heap of (t, rank, seq, fn): what the model listed, run in time order
        self._seq = 0

    def _ev(self, t, kind, id_, ctx=None):
        """An event with the status variables as they are at its time t (see _at: items run in time order)."""
        self.sv["SimTime"] = max(float(self.sv["SimTime"]), float(t))
        return GemEvent(t, kind, id_, ctx or {}, dict(self.sv))

    def _at(self, t, rank, fn):
        """Schedule fn at model time t. fn updates the status variables and returns the events of that moment.

        One model step yields its moves, hand-offs and PM steps in lists, not in time order, and a PM step ends
        60 s after the robot has gone on. Running every item when the clock reaches it keeps each event's status
        snapshot true for its time: a snapshot taken when the item was listed would carry the placement error or
        the wafer count of an earlier moment and write it back over the newer value. rank orders items of the
        same instant: hand-off, move, slip, PM step."""
        self._seq += 1
        heapq.heappush(self._ahead, (float(t), rank, self._seq, fn))

    # stations and wafers ---------------------------------------------------------------------------------
    def _wafer_ctx(self, wid, station):
        w = self.ct.wafers[wid]
        return {3005: wid + 1, 3002: w["slot"] + 1, 3003: station}

    def _set(self, t, alid, station=""):
        if alid in self.alarms_set:
            return []
        self.alarms_set.add(alid)
        return [self._ev(t, "alarm_set", alid, {3009: alid, 3003: station})]

    # the main generator ---------------------------------------------------------------------------------
    def events(self):
        ct = self.ct
        ll = next((l["name"] for l in ct.lls if l["lot"] is not None), "")
        yield self._ev(0.0, "ce", LOT_STARTED, {3001: self.lot_id, 3011: self.n, 3003: ll})
        while True:
            more = ct.step()
            for pm_idx, wid, t0, t1 in ct.pm_log[self._idx["pm"]:]:
                ctx = self._wafer_ctx(wid, self.P["stations"][pm_idx]["name"])
                self._at(t0, 3, lambda ctx=ctx, t0=t0, t1=t1:
                         [self._ev(t0, "ce", PROCESS_STARTED, {**ctx, 3012: round(t1 - t0, 3)})])
                self._at(t1, 3, lambda ctx=ctx, t1=t1: [self._ev(t1, "ce", PROCESS_COMPLETED, ctx)])
            self._idx["pm"] = len(ct.pm_log)
            for seg in ct.segments[self._idx["segments"]:]:
                self._at(seg["t0"], 1, lambda seg=seg: self._from_segment(seg))
            self._idx["segments"] = len(ct.segments)
            for sl in ct.slips[self._idx["slips"]:]:
                self._at(sl["t"], 2, lambda sl=sl: self._from_slip(sl))
            self._idx["slips"] = len(ct.slips)
            for pk in ct.picks[self._idx["picks"]:]:
                self._at(pk["t"], 0, lambda pk=pk: [self._ev(pk["t"], "ce", WAFER_PICKED,
                                                             self._wafer_ctx(pk["wafer"], pk["station"]))])
            self._idx["picks"] = len(ct.picks)
            for pl in ct.places[self._idx["places"]:]:
                self._at(pl["t"], 0, lambda pl=pl: self._from_place(pl))
            self._idx["places"] = len(ct.places)
            # run what the model clock has passed; later steps only add items at or after ct.t. What is left
            # when the run ends is a PM step the lot stopped before (alarm): it never ends.
            while self._ahead and self._ahead[0][0] <= ct.t + 1e-9:
                yield from heapq.heappop(self._ahead)[3]()
            if not more:
                break
        t_end = ct.t
        if ct.alarm is not None:
            for e in self._set(ct.alarm["t"], 5002, "blade"):
                yield e
            self.sv["ProcessState"] = "ALARM"
        else:
            self.sv["ProcessState"] = "IDLE"
        self.sv["SimTime"] = t_end
        yield self._ev(t_end, "ce", LOT_COMPLETED, {3001: self.lot_id})

    # detectors ----------------------------------------------------------------------------------------------
    def _from_segment(self, seg):
        loaded = False
        peak = 0.0
        if seg["kind"] == "rot" and any(w is not None for w in seg.get("wafers", [])):
            loaded, peak = True, seg["peak"]
        elif seg["kind"] == "ext" and seg.get("wafer") is not None:
            loaded, peak = True, self.ext_peak
        if not loaded:
            return []
        util = peak / (self.mu_cfg * self.g)
        self.sv["FrictionMargin"] = 100.0 * (1.0 - util)
        self.sv["FrictionMarginMin"] = min(self.sv["FrictionMarginMin"], self.sv["FrictionMargin"])
        out = []
        if util > self.util_max + 1e-6 and 5005 not in self.alarms_set:
            st = seg.get("note") or seg.get("station") or ""
            out.append(self._ev(seg["t0"], "ce", SLIP_RISK_HIGH, {3003: st}))
            out += self._set(seg["t0"], 5005, st)
        return out

    def _from_slip(self, s):
        d = float(math.hypot(*s["dp"]))
        if d > self.tol:
            return self._set(s["t"], 5002, s["move"])
        return []

    def _from_place(self, pl):
        out = []
        st = pl["station"]
        ctx = self._wafer_ctx(pl["wafer"], st)
        err = float(np.hypot(*pl["err"]))
        awc = pl["awc"]
        ctx[3004] = err * 1e3
        ctx[3006] = 0.0 if awc is None else float(awc[0]) * 1e3
        ctx[3007] = 0.0 if awc is None else float(awc[1]) * 1e3
        if pl["is_pm"]:
            self.sv["LastPlaceError"] = err * 1e3
            self.sv["LastAwcRadial"] = ctx[3006]
            self.sv["LastAwcTangential"] = ctx[3007]
            if awc is not None:
                self._pm_awc.append((st, float(awc[0]), float(awc[1])))
                if abs(awc[0]) > 3 * self.tol:
                    out += self._set(pl["t"], 5001, st)
                if self._drift_pattern():
                    out += self._set(pl["t"], 5004, st)
            if err > self.tol:
                out += self._set(pl["t"], 5003, st)
        else:
            self._done_times.append(pl["t"])
            self.sv["WaferCount"] = len(self._done_times)
            # A rate over fewer wafers is not the tool's rate: the 3 PMs hand back their first wafers in a
            # burst (3 wafers in 23 s reads 312 WPH), so the value starts with the first full set of windows.
            k, d = THROUGHPUT_WINDOW, self._done_times
            if len(d) >= THROUGHPUT_WAFERS:
                self.sv["Throughput"] = sum(3600.0 * (k - 1) / (d[-1 - j] - d[-k - j]) for j in range(N_PM)) / N_PM
        out.insert(0, self._ev(pl["t"], "ce", WAFER_PLACED, ctx))
        return out

    def _drift_pattern(self):
        if len(self._pm_awc) < 3 or len({s for s, _, _ in self._pm_awc}) < 2:
            return False
        half = 0.5 * self.tol
        tang = [t for _, _, t in self._pm_awc]
        rad = [r for _, r, _ in self._pm_awc]
        same = all(t > half for t in tang) or all(t < -half for t in tang)
        return same and all(abs(r) < half for r in rad)


def diagnose(alarm_events: list[tuple[int, str]]) -> tuple[str, str]:
    """Root cause from the alarms of a lot, as (fault, reason). alarm_events: (ALID, station) in set order.

    Root-cause alarms win over symptom alarms: a slipped wafer also arrives off centre (5001 follows 5002),
    and an encoder drift also misplaces wafers (5003 comes with 5004). A teaching error is the one fault the
    AWC cannot see, so it shows as PositionError at one PM only, with no other diagnostic alarm.
    """
    ids = {a for a, _ in alarm_events}
    pos_stations = {s for a, s in alarm_events if a == 5003}
    if 5002 in ids:
        return "PADWEAR", "wafer moved on the pads: pad friction is below PadMuStatic (worn or contaminated pad)"
    if 5004 in ids:
        return "DRIFT", "same tangential AWC offset at every PM: theta encoder drift, re-home the robot"
    if 5001 in ids:
        return "OFFCENTER", "AWC corrects large offsets: wafers leave the load lock off centre, check upstream"
    if 5003 in ids and len(pos_stations) == 1:
        st = next(iter(pos_stations))
        return "TEACH", f"error at {st} only and invisible to AWC: {st} station is mis-taught, re-teach it"
    if 5003 in ids:
        return "UNKNOWN", "placement error at several PMs without an AWC signature (is AWC off?)"
    return "NONE", "no diagnostic alarm"


def run_lot(ec=None, arm_mode="SINGLE", fault="NONE", n_wafers=25, lot_id="LOT"):
    """Run a lot without any communication. Returns (events, final status variables)."""
    run = LotRun(lot_params(ec or {}, arm_mode, fault, n_wafers), lot_id)      # ec omitted: the tool defaults
    evs = list(run.events())
    return evs, run.sv
