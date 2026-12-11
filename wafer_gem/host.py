"""Host service: SECS/GEM host and SQLite log of every message, event, alarm, status poll and command.

The desktop console (wafer_gem.console) runs one HostService and listens to it through subscribe(); the tests
use it headless. Tables: messages, events, alarms, sv, commands (export(table, path) writes one as CSV).
"""
from __future__ import annotations

import csv
import io
import json
import logging
import queue
import sqlite3
import threading
import time
from pathlib import Path

from wafer_sim import params

from . import gem_model as gm
from .adapter import WhrHost

HERE = Path(__file__).parent
log = logging.getLogger("wafer_gem.host")

SCHEMA = """
create table if not exists messages(id integer primary key, t_wall real, dir text, sf text, text text);
create table if not exists events(id integer primary key, t_wall real, t_sim real, lot text, ceid integer,
                                  name text, data text);
create table if not exists alarms(id integer primary key, t_wall real, t_sim real, lot text, alid integer,
                                  name text, state text, text text);
create table if not exists sv(id integer primary key, t_wall real, data text);
create table if not exists commands(id integer primary key, t_wall real, kind text, name text, params text,
                                    result integer);
"""
CE_NAME = {k: v[0] for k, v in gm.COLLECTION_EVENTS.items()}
VAR_NAME = {v.id: v.name for v in gm.STATUS_VARIABLES + gm.DATA_VALUES}
SVIDS = [v.id for v in gm.STATUS_VARIABLES]


def _plain(v):
    v = v.get() if hasattr(v, "get") else v
    if isinstance(v, list):
        return [_plain(x) for x in v]
    if isinstance(v, bytes):
        return v.decode("latin-1")
    return v


class HostService:
    def __init__(self, db_path: Path, address="127.0.0.1", port=5000):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.db_lock = threading.Lock()
        self.t0 = time.time()
        self.session_from = {t: self._max_id(t) for t in ("messages", "events", "alarms", "commands")}
        self.subscribers: list[queue.Queue] = []
        self.sub_lock = threading.Lock()
        self.state = {"sv": {}, "ec": {}, "link": "DISCONNECTED", "lot": "", "alarms_active": {},
                      "lot_alarms": [], "diagnosis": ["NONE", "no diagnostic alarm"]}
        self.host = WhrHost(address, port, on_message=self._on_message)
        self.host.events.collection_event_received += self._on_event
        self.host.events.alarm_received += self._on_alarm
        self.host.events.communicating += lambda _d: threading.Thread(target=self._setup, daemon=True).start()
        self.host.events.disconnected += lambda _d: self._link("DISCONNECTED")

    # lifecycle -------------------------------------------------------------------------------------------
    def start(self):
        self.host.enable()
        threading.Thread(target=self._poll, daemon=True, name="host-poll").start()

    def stop(self):
        self.host.disable()

    def subscribe(self) -> queue.Queue:
        """Queue that receives every published update as a dict with a 'kind' key."""
        q: queue.Queue = queue.Queue()
        with self.sub_lock:
            self.subscribers.append(q)
        return q

    def _setup(self):
        try:
            self._link("SETTING UP")
            self.host.setup()
            self._read_ecs()
            self._link("ONLINE-REMOTE")
        except Exception:                                        # noqa: BLE001
            log.exception("host set-up failed")
            self._link("SET-UP FAILED")

    def _link(self, s):
        self.state["link"] = s
        self._publish("link", {"link": s})

    # storage and fan-out ------------------------------------------------------------------------------------
    def _max_id(self, table):
        return self.db.execute(f"select coalesce(max(id), 0) from {table}").fetchone()[0]

    def _insert(self, table, cols, vals):
        with self.db_lock:
            cur = self.db.execute(f"insert into {table}({','.join(cols)}) values({','.join('?' * len(vals))})", vals)
            self.db.commit()
            return cur.lastrowid

    def _publish(self, kind, data):
        msg = {"kind": kind, **data}
        with self.sub_lock:
            for q in list(self.subscribers):
                q.put(msg)

    def _on_message(self, direction, stream, function, text):
        t = time.time()
        sf = f"S{stream}F{function}"
        rid = self._insert("messages", ("t_wall", "dir", "sf", "text"), (t, direction, sf, text))
        self._publish("message", {"id": rid, "t_wall": t, "dir": direction, "sf": sf, "text": text[:600]})

    def _on_event(self, data):
        ceid = int(_plain(data["ceid"]))
        vals = {int(_plain(v["dvid"])): _plain(v["value"]) for v in data["values"]}
        named = {VAR_NAME.get(k, str(k)): v for k, v in vals.items()}
        t_sim = float(vals.get(1107, 0.0) or 0.0)
        if ceid == gm.LOT_STARTED:
            self.state["lot"] = named.get("LotID", "")
            self.state["lot_alarms"] = []
            self.state["alarms_active"] = {}
            self.state["diagnosis"] = ["NONE", "no diagnostic alarm"]
        if ceid == gm.ALARM_SET_CE:
            self.state["lot_alarms"].append([int(named.get("AlarmID", 0)), named.get("Station", "")])
            self.state["diagnosis"] = list(gm.diagnose([tuple(a) for a in self.state["lot_alarms"]]))
        for k, v in vals.items():
            if k in SVIDS:
                self.state["sv"][VAR_NAME[k]] = v
        rid = self._insert("events", ("t_wall", "t_sim", "lot", "ceid", "name", "data"),
                           (time.time(), t_sim, self.state["lot"], ceid, CE_NAME.get(ceid, str(ceid)),
                            json.dumps(named, default=str)))
        self._publish("event", {"id": rid, "t_sim": t_sim, "lot": self.state["lot"], "ceid": ceid,
                                "name": CE_NAME.get(ceid, str(ceid)), "data": named,
                                "diagnosis": self.state["diagnosis"]})

    def _on_alarm(self, data):
        alid = int(_plain(data["alid"]))
        code = int(_plain(data["code"]))
        on = bool(code & 0x80)
        a = gm.ALARM_BY_ID.get(alid)
        t_sim = float(self.state["sv"].get("SimTime", 0.0) or 0.0)
        if on:
            self.state["alarms_active"][alid] = t_sim
        else:
            self.state["alarms_active"].pop(alid, None)
        rid = self._insert("alarms", ("t_wall", "t_sim", "lot", "alid", "name", "state", "text"),
                           (time.time(), t_sim, self.state["lot"], alid, a.name if a else str(alid),
                            "SET" if on else "CLEAR", str(_plain(data["text"]))))
        self._publish("alarm", {"id": rid, "t_sim": t_sim, "alid": alid, "name": a.name if a else str(alid),
                                "state": "SET" if on else "CLEAR", "text": str(_plain(data["text"])),
                                "category": code & 0x7F})

    # polling --------------------------------------------------------------------------------------------------
    def _poll(self):
        last_store = 0.0
        while True:
            time.sleep(0.25)
            if self.state["link"] != "ONLINE-REMOTE":
                continue
            try:
                vals = self.host.read_svs(SVIDS)
            except Exception:                                    # noqa: BLE001
                continue
            if not vals or len(vals) != len(SVIDS):
                continue
            sv = {VAR_NAME[i]: _plain(v) for i, v in zip(SVIDS, vals)}
            self.state["sv"] = sv
            self._publish("sv", {"sv": sv})
            if time.time() - last_store > 1.0:
                last_store = time.time()
                self._insert("sv", ("t_wall", "data"), (last_store, json.dumps(sv, default=str)))

    def _read_ecs(self):
        ids = [c.id for c in gm.EQUIPMENT_CONSTANTS]
        vals = self.host.read_ecs(ids)
        self.state["ec"] = {i: float(_plain(v)) for i, v in zip(ids, vals)}
        self._publish("ec", {"ec": self.state["ec"]})

    # commands -------------------------------------------------------------------------------------------------
    def command(self, rcmd, prm):
        res = self.host.command(rcmd, prm)
        rid = self._insert("commands", ("t_wall", "kind", "name", "params", "result"),
                           (time.time(), "RCMD", rcmd, json.dumps(prm), int(_plain(res))))
        self._publish("command", {"id": rid, "kind": "RCMD", "name": rcmd, "params": prm, "result": _plain(res)})
        return _plain(res)

    def set_ec(self, ecid, value):
        res = self.host.set_ec(int(ecid), float(value))
        self._insert("commands", ("t_wall", "kind", "name", "params", "result"),
                     (time.time(), "EC", str(ecid), json.dumps({"value": value}), int(_plain(res))))
        self._read_ecs()
        return _plain(res)

    # snapshot -----------------------------------------------------------------------------------------------
    def snapshot(self):
        P = params.load()
        rows = {}
        with self.db_lock:
            for table, cols in (("events", "id,t_sim,lot,ceid,name,data"), ("alarms", "id,t_sim,lot,alid,name,state,text"),
                                ("messages", "id,t_wall,dir,sf,text"), ("commands", "id,t_wall,kind,name,params,result")):
                cur = self.db.execute(f"select {cols} from {table} where id > ? order by id desc limit 1500",
                                      (self.session_from[table],))
                names = cols.split(",")
                rows[table] = [dict(zip(names, r)) for r in reversed(cur.fetchall())]
        for e in rows["events"]:
            e["data"] = json.loads(e["data"])
        for m in rows["messages"]:
            m["text"] = m["text"][:600]
        meta = {
            "stations": [dict(name=s["name"], kind=s["kind"], angle=s["angle_deg"]) for s in params.stations()],
            "t_proc": {f"PM{i}": P[f"t_proc{i}"] for i in (1, 2, 3)},
            "tol_place_mm": P["tol_place"] * 1e3,
            "margin_limit_pct": 100.0 * (1.0 - 1.0 / P["slip_margin"]),
            "sv": [v.__dict__ for v in gm.STATUS_VARIABLES],
            "dv": [v.__dict__ for v in gm.DATA_VALUES],
            "ec": [c.__dict__ for c in gm.EQUIPMENT_CONSTANTS],
            "ce": [{"id": k, "name": v[0], "dv": v[1]} for k, v in gm.COLLECTION_EVENTS.items()],
            "alarms": [a.__dict__ for a in gm.ALARMS],
            "rcmd": gm.REMOTE_COMMANDS,
            "faults": list(gm.FAULTS),
        }
        return {"meta": meta, "state": self.state, **rows}

    def export(self, table, path=None):
        if table not in ("messages", "events", "alarms", "sv", "commands"):
            raise KeyError(table)
        with self.db_lock:
            cur = self.db.execute(f"select * from {table} order by id")
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow([d[0] for d in cur.description])
            w.writerows(cur.fetchall())
        if path is not None:
            Path(path).write_text(out.getvalue(), encoding="utf-8")
        return out.getvalue()
