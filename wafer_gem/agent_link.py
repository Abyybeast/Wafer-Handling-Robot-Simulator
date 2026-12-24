"""Operator notes and the AI's orders over SECS/GEM, on this project's emulator (localhost; no real tool is connected).

What crosses the link, each as a standard message:

  tool -> host   S6F11  collection event OperatorNote (212): lot, note number, time, the note, the state of the tool
  host -> tool   S2F41  remote command NOTE_ORDER: one order of agent version 7, field by field
  tool -> host   S2F42  HCACK 4 (accepted, in force once the note is closed) or 3 with the parameters at fault (CPACK)
  host -> tool   S2F41  remote command NOTE_CLOSE: how sure the reader is, what it understood, the line for the writer
  tool -> host   S6F11  collection event NoteClosed (213): how many orders of the note the planner keeps

The note is read at the host. The planner, the light beams and the seven rules stay inside the tool, and the tool checks
every order again before it takes it (agent7.check_order7), so a wrong or forged order is refused there.

Two things of agent version 7 are not offered over the link: the model choosing single moves for a request outside the
order list (step-by-step mode), and the model being asked when a rule refuses the planner's move. For the first the note
is closed with no order in force and the planner goes on; for the second the fallback of agent4 decides.

This module does not import secsgem; the two handlers are in adapter.py.

  python -m wafer_gem agent --lot T12        one lot over the link, with the messages
  python -m wafer_gem agent --all            every counted note scenario, written to results/gem_link/
"""
from __future__ import annotations

import json
import math
import socket
import threading
import time
from pathlib import Path

from wafer_agent.agent import Cache, compact
from wafer_agent.agent6 import MAX_PICKS
from wafer_agent.agent7 import KINDS7, READ_SCHEMA7, PlanAgent7, check_order7
from wafer_agent.guardrail import CONF_MIN
from wafer_agent.harness import run_one

from . import gem_model as gm

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "gem_link"
ACK, CANT_NOW, PARAMETER_INVALID, FINISH_LATER, NO_OBJECT = 0, 2, 3, 4, 6          # HCACK (SEMI E5)
NAME_UNKNOWN, ILLEGAL_VALUE, ILLEGAL_FORMAT = 1, 2, 3                              # CPACK
HCACK_TEXT = {0: "done", 1: "no such command", 2: "cannot perform now", 3: "parameter invalid", 4: "accepted, finishes later",
              5: "already in that condition", 6: "no such object", -1: "no answer"}
INT, NUM, TEXT, UTF8 = "I4", "decimal text", "A", "UTF-8 in B"
FIELDS = {"NOTE_ORDER": dict(NOTEID=INT, KIND=TEXT, PM=TEXT, LL=TEXT, WAFER=INT, IN_S=NUM, PICKS=INT, CHAMBERS=INT),
          "NOTE_CLOSE": dict(NOTEID=INT, CONFIDENCE=NUM, ANSWER_S=NUM, UNDERSTOOD=UTF8, REPLY=UTF8)}
assert {k: list(v) for k, v in FIELDS.items()} == gm.NOTE_COMMANDS
STATE_KEYS = ("t", "robot", "chambers", "load_locks", "wafers")
SETS = {"T": "notes7", "E": "requests7", "K": "notes3", "W": "notes"}              # scenario letter -> counted run of version 7


def state_of(obs):
    """The part of the observation that the reader of a note is shown (agent7.read_prompt)."""
    return {k: v for k, v in compact(obs).items() if k in STATE_KEYS}


def parse(got, fields):
    """Command parameters as Python values: ({name: value}, [(name, CPACK), ...]). A missing parameter counts as an
    illegal value, because CPACK has no code of its own for it."""
    out, bad = {}, [(k, NAME_UNKNOWN) for k in got if k not in fields]
    for k, kind in fields.items():
        v = got.get(k)
        if k not in got:
            bad.append((k, ILLEGAL_VALUE))
        elif kind == INT:
            if isinstance(v, int) and not isinstance(v, bool):
                out[k] = v
            else:
                bad.append((k, ILLEGAL_FORMAT))
        elif kind == TEXT:
            if isinstance(v, str):
                out[k] = v
            else:
                bad.append((k, ILLEGAL_FORMAT))
        elif kind == NUM:
            try:
                out[k] = float(v) if isinstance(v, str) else math.nan
            except ValueError:
                out[k] = math.nan
            if not isinstance(v, str):
                bad.append((k, ILLEGAL_FORMAT))
            elif not math.isfinite(out[k]):
                bad.append((k, ILLEGAL_VALUE))
        else:
            try:
                out[k] = bytes(v).decode("utf-8")
            except (TypeError, ValueError):
                bad.append((k, ILLEGAL_FORMAT))
    return out, bad


def why_not(o, t, obs):
    """The parameters that keep order `o` from being one the planner can keep; [] exactly when check_order7 takes it."""
    k = o["kind"]
    if k not in KINDS7 or k == "other":
        return ["KIND"]
    if k == "max_busy":
        return [] if 1 <= o["chambers"] <= len(obs["chambers"]) else ["CHAMBERS"]
    if k in ("lot_first", "hold_lot", "release_lot"):
        return [] if o["ll"] in {l["name"] for l in obs["load_locks"]} else ["LL"]
    bad = [] if o["pm"] in {c["name"] for c in obs["chambers"]} else ["PM"]
    if k == "keep_empty" and not o["in_s"] >= 0:
        bad.append("IN_S")
    if k == "wafer_only" and not 0 <= o["wafer"] < obs["wafers"]["total"]:
        bad.append("WAFER")
    if k == "more_picks" and not 1 <= o["picks"] <= MAX_PICKS:
        bad.append("PICKS")
    return bad


class Tool:
    """The tool's end of the link: holds the note that is open and checks every command that arrives for it."""
    TIMEOUT_S = 30.0            # wall clock; a host that stays silent this long leaves the note unread and the lot goes on

    def __init__(self, equipment):
        self.eq = equipment
        equipment.on_note_command = self.command
        self.box, self.lock = None, threading.Lock()
        self.log = []           # one entry per remote command: dict(rcmd, note, hcack, bad)

    def ask(self, lot, i, n, obs):
        """Report note i of the lot and wait for the host to close it. Returns dict(orders, confidence, answer_s,
        understood, reply), or None when no host is listening or it does not answer in time."""
        if not self.eq.listening():
            return None
        box = dict(id=i, t=n["t"], obs=obs, orders=[], close=None, done=threading.Event())
        with self.lock:
            self.box = box
        state = json.dumps(state_of(obs), separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.eq.emit(gm.OPERATOR_NOTE, {3001: lot, 3013: i, 3014: float(n["t"]), 3015: n["text"].encode("utf-8"), 3016: state})
        ok = box["done"].wait(self.TIMEOUT_S)
        with self.lock:
            self.box = None
        return dict(box["close"], orders=box["orders"]) if ok else None

    def closed(self, lot, i, in_force):
        self.eq.emit(gm.NOTE_CLOSED, {3001: lot, 3013: i, 3017: in_force})

    def command(self, rcmd, got):
        """One NOTE_ORDER or NOTE_CLOSE as it came in. Returns (HCACK, [(CPNAME, CPACK), ...])."""
        with self.lock:
            code, bad = self._command(rcmd, got)
            self.log.append(dict(rcmd=rcmd, note=got.get("NOTEID"), hcack=code, bad=bad))
            return code, bad

    def _command(self, rcmd, got):
        v, bad = parse(got, FIELDS[rcmd])
        if bad:
            return PARAMETER_INVALID, bad
        box = self.box
        if box is None or box["id"] != v["NOTEID"] or box["close"] is not None:
            return NO_OBJECT, []
        if rcmd == "NOTE_ORDER":
            o = dict(kind=v["KIND"], pm=v["PM"], ll=v["LL"], wafer=v["WAFER"], in_s=v["IN_S"], picks=v["PICKS"], chambers=v["CHAMBERS"])
            bad = [(p, ILLEGAL_VALUE) for p in why_not(o, box["t"], box["obs"])]
            if bad or check_order7(o, box["t"], box["obs"]) is None:
                return PARAMETER_INVALID, bad
            box["orders"].append(o)
            return FINISH_LATER, []
        bad = [(k, ILLEGAL_VALUE) for k, ok in (("CONFIDENCE", 0.0 <= v["CONFIDENCE"] <= 1.0), ("ANSWER_S", v["ANSWER_S"] >= 0.0)) if not ok]
        if bad:
            return PARAMETER_INVALID, bad
        box["close"] = dict(confidence=v["CONFIDENCE"], answer_s=v["ANSWER_S"], understood=v["UNDERSTOOD"], reply=v["REPLY"])
        box["done"].set()
        return ACK, []


class LinkAgent(PlanAgent7):
    """Agent version 7 as it sits in the tool when notes are read at the host: planner, beams and rules of agent7.py.
    A new note goes out over the link and the orders come back. No model is called from here."""

    def __init__(self, tool, lot):
        super().__init__(offline=True, salt=lot)
        self.tool, self.lot, self.unanswered = tool, lot, 0

    def in_force(self):
        return False                        # the model does not choose single moves over the link

    def _call(self, prompt, schema):
        return None                         # no model at the tool: where agent4 would ask it, its fallback decides

    def _read_notes(self, obs):
        new = obs.get("operator_notes", [])[len(self.readings):]
        for n in new:
            i = len(self.readings)
            got = self.tool.ask(self.lot, i, n, obs)
            if got is None:
                self.unanswered += 1
                got = dict(understood="No host answered; the note is not read.", reply="", orders=[], confidence=0.0, answer_s=0.0)
            self._think += got["answer_s"]  # emulator: the answer time the host reports runs on the model clock
            self.take(n, dict(understood=got["understood"], reply=got["reply"], orders=got["orders"], earlier_settled=False,
                              confidence=got["confidence"]), obs)
            self.tool.closed(self.lot, i, len(got["orders"]) if got["confidence"] >= CONF_MIN else 0)
        return "; ".join(r["understood"] for r in self.readings[-len(new):]) if new else None


class RecordedReader:
    """The host's reader in replay. The prompt of agent version 7 is built from what came over the link, and the answer is
    the one the model gave to exactly that prompt in the counted run (results/v4/<set>_v7_r<k>/llm_cache.json). A prompt
    that differs in one character finds no answer, so a lot that reads its notes here got the whole state across the link.
    No API call is made."""

    def __init__(self, cache, k=1):
        self.cache = cache if isinstance(cache, Cache) else Cache(cache)
        self.k, self.agents = k, {}

    def __call__(self, lot, i, t, text, state):
        if i == 0 or lot not in self.agents:
            self.agents[lot] = PlanAgent7(cache=self.cache, offline=True, strict=True, salt=f"{lot}#v7r{self.k}")
        ag, n = self.agents[lot], dict(t=t, text=text)
        obs = dict(json.loads(state), mismatches=[], unaccounted_wafers=[], unidentified_at=[])
        ag._think = 0.0
        a = ag._call(ag.read_prompt(n, obs), READ_SCHEMA7)          # KeyError: not the prompt of the counted run
        if a is None:
            return None
        ag.readings.append(dict(n, understood=a["understood"], step_by_step=False))
        return dict(a, answer_s=ag._think)


class Desk:
    """The host's end: every note that arrives is read, and what the reader made of it goes back as commands."""

    def __init__(self, host, reader):
        self.host, self.reader = host, reader
        self.notes, self.closed = [], []    # what was sent for each note; (lot, note, orders in force) as the tool reported
        host.on_note, host.on_closed = self.note, lambda lot, i, k: self.closed.append((lot, i, k))

    def note(self, lot, i, t, text, state):
        try:
            a = self.reader(lot, i, t, text, state)
        except KeyError:
            a = None
        sent = []
        if a is None:
            a = dict(orders=[], confidence=0.0, answer_s=0.0, understood="The reader has no answer for this note.", reply="")
        if a["confidence"] >= CONF_MIN:     # below the floor nothing is ordered; the tool checks the floor again
            for o in a["orders"]:
                if o["kind"] == "other":    # not an order: the request stays with the people at the tool
                    sent.append(dict(order=o, hcack=None, bad=[]))
                    continue
                try:
                    code, bad = self.host.note_command("NOTE_ORDER", [
                        ("NOTEID", i), ("KIND", o["kind"]), ("PM", o["pm"]), ("LL", o["ll"]), ("WAFER", o["wafer"]),
                        ("IN_S", repr(float(o["in_s"]))), ("PICKS", o["picks"]), ("CHAMBERS", o["chambers"])])
                except Exception as e:      # noqa: BLE001 - a value that does not fit its SECS item is not sent
                    code, bad = None, [(type(e).__name__, 0)]
                sent.append(dict(order=o, hcack=code, bad=bad))
        close, _ = self.host.note_command("NOTE_CLOSE", [
            ("NOTEID", i), ("CONFIDENCE", repr(float(a["confidence"]))), ("ANSWER_S", repr(float(a["answer_s"]))),
            ("UNDERSTOOD", a["understood"].encode("utf-8")), ("REPLY", a.get("reply", "").encode("utf-8"))])
        self.notes.append(dict(lot=lot, note=i, t=t, text=text, confidence=a["confidence"], reply=a.get("reply", ""),
                               understood=a["understood"], orders=sent, close=close))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Link:
    """Tool and host in one process, joined by HSMS over localhost. Use as a context manager."""

    def __init__(self, reader, port=None):
        from .adapter import NoteEquipment, NoteHost
        port = port or free_port()
        self.messages = []                  # (direction at the host, "SxFy", text) for every message
        self.eq = NoteEquipment("127.0.0.1", port)
        self.tool = Tool(self.eq)
        self.host = NoteHost("127.0.0.1", port, on_message=lambda d, s, f, text: self.messages.append((d, f"S{s}F{f}", text)))
        self.desk = Desk(self.host, reader)

    def __enter__(self):
        self.eq.enable()
        self.host.enable()
        if not self.host.waitfor_communicating(20):
            raise TimeoutError("no HSMS connection on localhost")
        self.host.setup()
        t0 = time.time()
        while not self.eq.listening():
            if time.time() - t0 > 20:
                raise TimeoutError("the tool did not reach ONLINE-REMOTE with the note event enabled")
            time.sleep(0.05)
        return self

    def __exit__(self, *exc):
        self.host.disable()
        self.eq.disable()

    def run(self, sc):
        """One lot of scenario `sc` with the notes read over the link: (row of results, run, the agent at the tool)."""
        pol = LinkAgent(self.tool, sc.id)
        row, res = run_one(sc, pol)
        return row, res, pol

    def settle(self, n_closed, timeout=5.0):
        """Wait until the host has the NoteClosed reports of n_closed notes."""
        t0 = time.time()
        while len(self.desk.closed) < n_closed and time.time() - t0 < timeout:
            time.sleep(0.02)
        return len(self.desk.closed) >= n_closed


def moves(res):
    return [(s["t0"], s["executed"]) for s in res["steps"]]


def counted(sc, cache, k=1):
    """The same lot without the link, from the same recorded answers: the counted run of version 7."""
    return run_one(sc, PlanAgent7(cache=cache, offline=True, strict=True, salt=f"{sc.id}#v7r{k}"))


# -- the report -------------------------------------------------------------------------------------------------------


def lot_over_link(link, sc, cache):
    """One row of results/gem_link/link.csv: the lot over the link beside the same lot without it."""
    from wafer_agent.v4 import success
    n0, c0, k0 = len(link.desk.notes), len(link.desk.closed), len(link.tool.log)
    row, res, pol = link.run(sc)
    link.settle(c0 + len(pol.readings))
    row0, res0 = counted(sc, cache)
    notes = link.desk.notes[n0:]
    orders = [o for n in notes for o in n["orders"]]
    return dict(lot=sc.id, notes=len(notes), orders_sent=sum(o["hcack"] is not None for o in orders),
                accepted=sum(o["hcack"] == FINISH_LATER for o in orders), refused=sum(o["hcack"] == PARAMETER_INVALID for o in orders),
                not_an_order=sum(o["hcack"] is None for o in orders), below_floor=sum(n["confidence"] < CONF_MIN for n in notes),
                in_force=sum(k for _, _, k in link.desk.closed[c0:]), unanswered=pol.unanswered,
                messages=2 * (len(notes) + len(link.tool.log) - k0 + len(link.desk.closed) - c0),     # each with its acknowledgement
                same_moves=int(moves(res) == moves(res0)), ok_link=int(success(row)), ok_counted=int(success(row0)),
                wph_link=row["wph"], wph_counted=row0["wph"], status=row["status"])


def transcript(link, lot):
    """The messages of one lot in words, in the order they crossed the link."""
    out = []
    for n in (n for n in link.desk.notes if n["lot"] == lot):
        size = len(n["text"].encode("utf-8"))
        out.append(f"tool -> host  S6F11  OperatorNote   lot {lot}, note {n['note']}, t = {n['t']:.0f} s, {size} bytes of UTF-8: {n['text']}")
        for o in n["orders"]:
            f = o["order"]
            if o["hcack"] is None:
                out.append(f"              (not sent)             {f['kind']}: not an order of the list")
                continue
            out.append(f"host -> tool  S2F41  NOTE_ORDER     KIND {f['kind']}, PM {f['pm']}, LL {f['ll']}, WAFER {f['wafer']}, IN_S {float(f['in_s'])!r}, "
                       f"PICKS {f['picks']}, CHAMBERS {f['chambers']}")
            bad = "".join(f", {k} CPACK {c}" for k, c in o["bad"])
            out.append(f"tool -> host  S2F42                 HCACK {o['hcack']} ({HCACK_TEXT[o['hcack']]}){bad}")
        out.append(f"host -> tool  S2F41  NOTE_CLOSE     CONFIDENCE {n['confidence']!r}, UNDERSTOOD {n['understood']} REPLY {n['reply']}")
        out.append(f"tool -> host  S2F42                 HCACK {n['close']} ({HCACK_TEXT[n['close']]})")
        k = next((k for l, i, k in link.desk.closed if (l, i) == (lot, n["note"])), None)
        out.append(f"tool -> host  S6F11  NoteClosed     lot {lot}, note {n['note']}, {k} order{'' if k == 1 else 's'} in force")
    return out


def run_all(letters="TKWE", only=None, show=None):
    """Every counted note scenario of version 7 over the link. Returns (rows, transcript of lot `show`)."""
    from wafer_agent.v4 import SETS as RUNS, folder
    rows, lines = [], []
    for letter in letters:
        cache = Cache(folder(SETS[letter], "v7", 1) / "llm_cache.json")
        with Link(RecordedReader(cache)) as link:
            for sc in RUNS[SETS[letter]]:
                if only and sc.id not in only:
                    continue
                rows.append(dict(set=letter, **lot_over_link(link, sc, cache)))
                if sc.id == show:
                    lines = transcript(link, show)
    return rows, lines


def write(rows, lines, show):
    import csv
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "link.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    name = dict(T="T1 to T40, notes in four languages", K="K1 to K40, third note set", W="W1 to W16, first note set",
                E="E1 to E12, requests outside the order list")
    tot = lambda rs, k: sum(r[k] for r in rs)
    md = ["# Operator notes and AI orders over SECS/GEM", "",
          "Simulation, on this project's emulator over HSMS on localhost. No real tool is connected. The reader at the host",
          "replays the model's recorded answers of the counted runs (no API call); the planner, the beams and the rules run",
          "inside the tool. Written by `python -m wafer_gem agent --all`; the messages are described in `wafer_gem/agent_link.py`.", "",
          "| Set | Lots | Notes sent | Orders sent | Accepted | Refused | In force | Same moves as the counted run | Passed over the link | Passed in the counted run |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for letter in dict.fromkeys(r["set"] for r in rows):
        rs = [r for r in rows if r["set"] == letter]
        md.append(f"| {name[letter]} | {len(rs)} | {tot(rs, 'notes')} | {tot(rs, 'orders_sent')} | {tot(rs, 'accepted')} | {tot(rs, 'refused')} | "
                  f"{tot(rs, 'in_force')} | {tot(rs, 'same_moves')} of {len(rs)} | {tot(rs, 'ok_link')} of {len(rs)} | {tot(rs, 'ok_counted')} of {len(rs)} |")
    md += ["", f"All sets: {len(rows)} lots, {tot(rows, 'notes')} notes, {tot(rows, 'orders_sent')} orders, {tot(rows, 'messages')} SECS messages of the link (each report and command with its acknowledgement), "
               f"{tot(rows, 'unanswered')} notes without an answer from the host.", "",
           "The counted run is the same lot in one process, from the same recorded answers (docs/v7-test-plan.md). \"Same moves\" compares",
           "every move and its start time.", "",
           "The link carries orders, not single moves. Where version 7 let the model choose move by move (a request outside the order",
           "list, or a reading it was not sure of), the note is closed over the link with no order in force and the planner goes on alone:"]
    for letter in dict.fromkeys(r["set"] for r in rows):
        rs = [r for r in rows if r["set"] == letter]
        diff = [r for r in rs if not r["same_moves"]]
        if diff:
            who = f"all {len(rs)} lots of {name[letter].split(',')[0]}" if len(diff) == len(rs) else ", ".join(r["lot"] for r in diff)
            md.append(f"- {who}: {tot(diff, 'ok_link')} of {len(diff)} pass over the link, {tot(diff, 'ok_counted')} of {len(diff)} passed in the counted run.")
    md.append("")
    if lines:
        md += [f"## The messages of lot {show}", "", "```text", *lines, "```", ""]
    (OUT / "link.md").write_text("\n".join(md), encoding="utf-8", newline="\n")


def main(lot=None, everything=False):
    if everything:
        show = lot or "T12"
        rows, lines = run_all(show=show)
        write(rows, lines, show)
        print((OUT / "link.md").read_text(encoding="utf-8"))
        return
    lot = lot or "T12"
    rows, lines = run_all(letters=lot[0], only={lot}, show=lot)
    if not rows:
        raise SystemExit(f"no counted note scenario is called {lot}")
    print("\n".join(lines))
    r = rows[0]
    print(f"\nlot {lot}: {r['status']}, {r['wph_link']} wafers per hour, {r['messages']} SECS messages, "
          f"{'the same moves as' if r['same_moves'] else 'other moves than'} without the link")
