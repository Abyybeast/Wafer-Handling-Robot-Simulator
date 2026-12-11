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
    kind: str          # "A" (ASCII), "U4", "F8"
    desc: str


# SVIDs 1001 to 1005 are taken by secsgem's built-in variables (clock, control state, events and alarms
# enabled, alarms set), so the robot's own variables start at 1101.
STATUS_VARIABLES = [
    Var(1101, "ProcessState", "", "A", "IDLE, RUNNING, PAUSED, ALARM, STOPPED"),
    Var(1102, "WaferCount", "", "U4", "wafers returned to their load-lock slot in this lot"),
    Var(1103, "LastPlaceError", "mm", "F8", "placement error of the last wafer put in a PM"),
    Var(1104, "ArmMode", "", "A", "SINGLE or DUAL"),
    Var(1105, "Throughput", "1/h", "F8", "wafers per hour over the last 10 completed wafers"),
    Var(1106, "FrictionMargin", "%", "F8", "100 (1 - a_wafer / (mu_s g)) of the last loaded move, mu_s = PadMuStatic"),
    Var(1107, "SimTime", "s", "F8", "model time since LotStarted"),
    Var(1108, "LastAwcRadial", "mm", "F8", "radial wafer offset read by AWC at the last PM put"),
    Var(1109, "LastAwcTangential", "mm", "F8", "tangential wafer offset read by AWC at the last PM put"),
    Var(1110, "LotID", "", "A", "lot being run"),
]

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
    Const(2003, "SlipAwarePlanner", "", 0, 1, 1 if _row("slip_aware")["value"] == "On" else 0, "slip_aware",
          "1 = time-scale loaded moves to a_wafer <= mu_s g / slip_margin"),
    Const(2004, "SimSpeed", "", 1, 10000, 20, None, "emulator: model seconds per wall-clock second"),
]

LOT_STARTED, WAFER_PICKED, WAFER_PLACED, LOT_COMPLETED, SLIP_RISK_HIGH, CONTROL_STATE_CHANGED = 201, 202, 203, 204, 205, 206
ALARM_SET_CE, ALARM_CLEARED_CE, RCMD_DONE = 207, 208, 209

COLLECTION_EVENTS = {
    LOT_STARTED: ("LotStarted", [3001, 3011, 1104]),
    WAFER_PICKED: ("WaferPicked", [3005, 3002, 3003]),
    WAFER_PLACED: ("WaferPlaced", [3005, 3002, 3003, 3004, 3006, 3007]),
    LOT_COMPLETED: ("LotCompleted", [3001, 1102, 1105]),
    SLIP_RISK_HIGH: ("SlipRiskHigh", [1106, 3003]),
    CONTROL_STATE_CHANGED: ("ControlStateChanged", [3010]),
    ALARM_SET_CE: ("AlarmSet", [3009, 3003]),
    ALARM_CLEARED_CE: ("AlarmCleared", [3009]),
    RCMD_DONE: ("RemoteCommandDone", []),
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

    def __init__(self, P: dict, lot_id: str):
        self.P = P
        self.lot_id = lot_id
        self.ct = cluster.ClusterTool(P, physics=True)
        self.n = len(self.ct.wafers)
        g = P["g"]
        self.mu_cfg = P["mu_s"]          # what the tool believes (PadMuStatic)
        self.g = g
        self.tol = P["tol_place"]
        self.util_max = 1.0 / P["slip_margin"]
        self.ext_peak = motion.plan_extend(P, P["r_st"] - P["r_ret"], True)[1]
        self.sv = dict(ProcessState="RUNNING", WaferCount=0, LastPlaceError=0.0,
                       ArmMode="DUAL" if self.ct.nb == 2 else "SINGLE", Throughput=0.0, FrictionMargin=100.0,
                       SimTime=0.0, LastAwcRadial=0.0, LastAwcTangential=0.0, LotID=lot_id)
        self.alarms_set: set[int] = set()
        self._done_times: list[float] = []
        self._pm_awc = deque(maxlen=3)
        self._idx = dict(picks=0, places=0, slips=0, segments=0)

    def _ev(self, t, kind, id_, ctx=None):
        return GemEvent(t, kind, id_, ctx or {}, dict(self.sv))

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
        yield self._ev(0.0, "ce", LOT_STARTED, {3001: self.lot_id, 3011: self.n})
        while True:
            more = ct.step()
            batch = []
            for seg in ct.segments[self._idx["segments"]:]:
                batch += self._from_segment(seg)
            self._idx["segments"] = len(ct.segments)
            for s in ct.slips[self._idx["slips"]:]:
                batch += self._from_slip(s)
            self._idx["slips"] = len(ct.slips)
            for p in ct.picks[self._idx["picks"]:]:
                batch.append(self._ev(p["t"], "ce", WAFER_PICKED, self._wafer_ctx(p["wafer"], p["station"])))
            self._idx["picks"] = len(ct.picks)
            for pl in ct.places[self._idx["places"]:]:
                batch += self._from_place(pl)
            self._idx["places"] = len(ct.places)
            batch.sort(key=lambda e: e.t)
            for e in batch:
                yield e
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
            k = min(10, len(self._done_times))
            if k >= 2 and self._done_times[-1] > self._done_times[-k]:
                self.sv["Throughput"] = 3600.0 * (k - 1) / (self._done_times[-1] - self._done_times[-k])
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
    run = LotRun(lot_params(ec or {}, arm_mode, fault, n_wafers), lot_id)
    evs = list(run.events())
    return evs, run.sv
