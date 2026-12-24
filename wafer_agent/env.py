"""Scheduling environment around wafer_sim.cluster.ClusterTool (single-arm robot, parallel flow).

A policy (the agent or the baseline) sees an observation, picks one of the listed actions, and the environment
runs it on the simulator. Three pictures of the tool are kept apart:

  truth     where the wafers really are (the ClusterTool state). A policy never sees it.
  tracking  where the controller thinks they are, updated from the commands it has sent.
  sensors   wafer-present readings on the blade and in each process module (PM). They can be wrong.

Faults make the three disagree. The policy sees tracking and sensors and has to work out what happened.

Faults (wafer_agent.faults.Fault), each tied to the n-th process run of one PM:
  late           the process takes factor x the recipe time
  stuck          the wafer stays on the chuck for `count` pick attempts (99 = until an operator frees it)
  drop           the wafer is lost from the blade while it is picked
  misread_blade  after the pick, the blade sensor reads empty for `count` readings
  false_empty    during the process, the PM sensor reads empty for `count` readings
  false_present  after the pick, the PM sensor reads present for `count` readings
Four more kinds, added after all rules and prompts were frozen, to test what nobody prepared for:
  drift          from this process on, each process in the PM takes (factor - 1) x the recipe time longer than the last
  flicker        during the process, every second reading of the PM sensor is wrong, over `count` readings
  blade_present  after the place, the blade sensor is wrong (reads present) for `count` readings
  place_fail     the wafer stays on the blade for `count` place attempts
Two for the port beams, which only agent versions 6 and 7 use (beams.py): beam_clear, beam_blocked.
Four harder ones, added with agent version 7 (docs/v7-test-plan.md):
  noisy_blade, noisy_chamber, noisy_beams   from this process on, each reading is wrong with the chance `factor`
  broken         the wafer breaks along a straight line in the chamber. The robot carries off the larger part, which still covers
                 the blade sensor; the rest stays in the chamber, where its sensor does not see it
The robot can also move faster or slower than the controller thinks, and process times can scatter (Scenario.robot).

With beams=True or "v7" the tool also reads the light beams at the chamber ports. The observation then has a "beams" entry, a
wafer-present reading that the beams proved wrong can be set aside, and there are the actions beam_check and set_aside.
Without it (default) nothing changes, so all older runs stay as they were.

Times that are assumptions, not data: T_RECHECK, T_OPERATOR, MAX_WAIT (see docs/known-limits.md).
"""
from __future__ import annotations

import math
import random

from wafer_sim import motion
from wafer_sim.cluster import DONE, ClusterTool

from .beams import Beams, reach
from .beams7 import Beams7, seen_break
from .faults import PERMANENT
from .notes import excuses_offline, violations

SCRAP = 98            # wafer removed by the operator after it was lost
T_RECHECK = 1.0       # s, one more sensor reading (assumption)
T_OPERATOR = 120.0    # s, time an operator needs to answer a pause and fix the tool (assumption)
MAX_WAIT = 30.0       # s, longest single wait before the policy is asked again
OVERDUE_OFFLINE = 0.5  # a PM may be taken offline for lateness once it is overdue by this share of its recipe time

TIMED = {"pick_ll", "pick_pm", "place_pm", "place_ll", "wait", "recheck", "ask_operator", "beam_check"}


class Env:
    def __init__(self, P, faults=(), t_operator=T_OPERATOR, notes=(), beams=False):
        if P["robot"] != "Single-arm" or P["flow"] != "Parallel":
            raise ValueError("the agent environment covers the single-arm robot with parallel flow only")
        self.tool = ClusterTool(P, physics=False)
        tool = self.tool
        if len(tool.lots) > len(tool.lls):
            raise ValueError("n_wafers must fit in the load locks (no load-lock cycling in this environment)")
        self.P = P
        self.t_operator = t_operator
        self.names = [pm["name"] for pm in tool.pms]
        self.faults = [f.fresh() for f in faults]
        self.notes = tuple(notes)     # operator notes (notes.py); the controllers see the time and the text only
        self.t_decide = 0.0           # clock when the controller was asked; a note sent later cannot count against it
        self.cmds = []                # robot commands, for scoring the notes
        self.placed = []              # (pm name, wafer) of every process that was started
        self.stuck_picks = {}         # pm name -> picks that left a stuck wafer on the chuck
        self.trk_blade = None
        self.trk_pm = {n: None for n in self.names}
        self.unknown = set()          # places where a sensor shows a wafer that tracking cannot name
        self.unaccounted = []         # wafers tracking has lost
        self.offline = set()
        self.lost = []                # truth: wafers loose in the transfer chamber
        self.measured = False         # the beams found a broken wafer, for the results
        self.pieces = {}              # truth: chamber -> wafer of which a piece still lies there
        self.broken = {}              # truth: broken wafer not yet removed -> its Fault
        self.expect = {n: None for n in self.names}    # expected end of the running process (recipe time)
        self.n_proc = {n: 0 for n in self.names}
        self.run_of = {}              # wafer id -> (pm name, process number)
        self.misreads = []            # active wrong readings: dict(where, left, fault)
        self.last_pick = None
        self.last_place = None
        self.rechecks = 0             # rechecks since the current mismatch appeared
        self.handoffs = 0             # successful wafer transfers (progress counter)
        self.log = []                 # dict(t, kind, text, ...) for faults, pauses, interlocks, wrong decisions
        self.pauses = []
        self.wrong = []
        self.operator_time = 0.0
        self.think_time = 0.0
        self.last_result = "start of run"
        self.sens = {}
        self.v7 = beams == "v7"
        self.beams = Beams7(self) if self.v7 else Beams(self) if beams else None
        self._read()

    # -- helpers -------------------------------------------------------------------------------------------------
    def _pm(self, name):
        return next(pm for pm in self.tool.pms if pm["name"] == name)

    def _ll(self, name):
        return next(ll for ll in self.tool.lls if ll["name"] == name)

    def _new_in(self, ll):
        W = self.tool.wafers
        return [i for i in ll["wafers"] if W[i]["stage"] == 0 and W[i]["t_start"] is None]

    def _note(self, kind, text, **kw):
        self.log.append(dict(t=round(self.tool.t, 3), kind=kind, text=text, **kw))

    def _fault(self, kind, name, n):
        return next((f for f in self.faults if f.kind == kind and f.pm == name and f.nth == n), None)

    def _trigger(self, f):
        if not f.triggered:
            f.triggered = True
            f.t_trigger = self.tool.t
            self._note("fault", f.describe())

    # -- sensors -------------------------------------------------------------------------------------------------
    def _truth_present(self):
        s = {"blade": self.tool.blades[0] is not None}
        for pm in self.tool.pms:
            s[pm["name"]] = pm["wafer"] is not None
        return s

    def _read(self):
        """One reading of every wafer-present sensor. Each active misread spoils one reading."""
        s = self._truth_present()
        for m in self.misreads:
            if "noise" in m:
                s[m["where"]] = s[m["where"]] != (m["noise"].random() < m["fault"].factor)
            elif m["left"] > 0:
                if not m.get("flicker") or m["left"] % 2 == m["flicker"] % 2:      # flicker: 1st, 3rd, 5th ... reading
                    s[m["where"]] = not s[m["where"]]
                m["left"] -= 1
        self.sens = s

    def _present(self, where):
        """The wafer-present reading in use for the blade or a chamber (None: that sensor is set aside, no beam proof)."""
        return self.beams.present(where, self.sens[where]) if self.beams else self.sens[where]

    def mismatches(self):
        out = []
        tb = self.trk_blade is not None or "blade" in self.unknown
        bm = self.beams
        if bm:
            got = self._present("blade")
            if got not in (None, tb) or bm.blade not in (None, tb):
                out.append(dict(where="blade", tracking=self.trk_blade, sensor=got, beams=bm.blade))
        elif tb != self.sens["blade"]:
            out.append(dict(where="blade", tracking=self.trk_blade, sensor=self.sens["blade"]))
        for n in self.names:
            tp = self.trk_pm[n] is not None or n in self.unknown
            got = self._present(n)
            if got is not None and tp != got:
                extra = dict(beams=bm.inside[n]) if bm else {}
                out.append(dict(where=n, tracking=self.trk_pm[n], sensor=got, **extra))
        return out

    def _open(self):
        """Places that disagree. Version 7 leaves out chambers that are out of use: their old count of readings must not vouch
        for a new disagreement somewhere else."""
        return {m["where"] for m in self.mismatches() if not (self.v7 and m["where"] in self.offline)}

    # -- observation and actions ---------------------------------------------------------------------------------
    def observe(self):
        tool = self.tool
        tool._update()
        W = tool.wafers
        chambers = []
        for pm in tool.pms:
            n = pm["name"]
            proc = {"empty": "idle", "loaded": "idle", "proc": "processing", "done": "complete"}[pm["state"]]
            rem = None
            if proc == "processing" and self.expect[n] is not None:
                rem = round(self.expect[n] - tool.t, 1)        # negative: overdue against the recipe
            chambers.append(dict(name=n, online=n not in self.offline, tracked_wafer=self.trk_pm[n],
                                 sensor_present=self._present(n), process=proc, expected_remaining_s=rem,
                                 recipe_s=tool.proc_time(pm)))
        lls = [dict(name=ll["name"], new_wafers=len(self._new_in(ll)),
                    done_wafers=sum(1 for i in ll["wafers"] if W[i]["stage"] == DONE)) for ll in tool.lls]
        b = self.trk_blade
        self.t_decide = tool.t
        shown = [n.shown() for n in self.notes if n.t <= tool.t + 1e-9]
        extra = dict(operator_notes=shown) if shown else {}       # no key without notes: older runs keep their prompts
        if self.beams:
            extra["beams"] = self.beams.shown()
        return dict(
            t=round(tool.t, 1),
            robot=dict(facing_deg=round(math.degrees(tool.phi) % 360.0, 1), blade_tracked_wafer=b,
                       blade_wafer_processed=None if b is None else W[b]["stage"] >= 1,
                       blade_sensor_present=self._present("blade")),
            chambers=chambers, load_locks=lls,
            wafers=dict(total=len(W), done=sum(1 for w in W if w["stage"] == DONE),
                        scrapped=sum(1 for w in W if w["stage"] == SCRAP)),
            mismatches=self.mismatches(), rechecks_since_mismatch=self.rechecks,
            unaccounted_wafers=list(self.unaccounted), unidentified_at=sorted(self.unknown),
            last_result=self.last_result, **extra)

    def actions(self):
        """Commands the controller would accept from tracking and sensors. The guardrail decides which are safe."""
        tool = self.tool
        W = tool.wafers
        A = []
        b = self.trk_blade
        if b is not None:
            w = W[b]
            ll = tool._ll_of(w["ll"])["name"]
            if w["stage"] >= 1:
                A.append(dict(id=f"place_ll:{ll}", text=f"Return processed wafer {b} to {ll}"))
            else:
                for n in self.names:
                    if n not in self.offline and (self.trk_pm[n] is None or not self.sens[n]):
                        A.append(dict(id=f"place_pm:{n}", text=f"Place wafer {b} into {n}"))
                A.append(dict(id=f"place_ll:{ll}", text=f"Put unprocessed wafer {b} back into {ll}"))
        else:
            for ll in tool.lls:
                new = self._new_in(ll)
                if new:
                    A.append(dict(id=f"pick_ll:{ll['name']}", text=f"Pick new wafer {new[0]} from {ll['name']}"))
            for n in self.names:
                if n not in self.offline and (self.trk_pm[n] is not None or self.sens[n]):
                    A.append(dict(id=f"pick_pm:{n}", text=f"Pick the wafer from {n} (waits at the port if it is still processing)"))
        A.append(dict(id="wait", text=f"Wait for the next chamber event (at most {MAX_WAIT:.0f} s)"))
        A.append(dict(id="recheck", text=f"Read all wafer-present sensors again ({T_RECHECK:.0f} s)"))
        if self.mismatches():
            A.append(dict(id="resync", text="Trust the sensors: update wafer tracking to match the readings"))
        if self.beams:
            for pm in tool.pms:
                if pm["state"] != "proc" and pm["name"] not in self.beams.dead:
                    A.append(dict(id=f"beam_check:{pm['name']}", text=f"Hold the blade into the light beams at the {pm['name']} port to see if it carries a wafer (about 3 s)"))
            for where in ("blade", *self.names):
                if self.beams.contradicts(where, self.sens[where]):
                    A.append(dict(id=f"set_aside:{where}", text=f"Stop using the wafer-present sensor of {'the blade' if where == 'blade' else where}: the port beams prove it wrong"))
        for n in self.names:
            if n in self.offline:
                A.append(dict(id=f"bring_online:{n}", text=f"Use {n} again"))
            else:
                A.append(dict(id=f"take_offline:{n}", text=f"Stop using {n} (skip this chamber) and continue with the others"))
        A.append(dict(id="ask_operator", text=f"Pause and ask the operator (about {self.t_operator:.0f} s)"))
        return A

    # -- motion --------------------------------------------------------------------------------------------------
    def _valve(self, st):
        tool = self.tool
        tool.wait_until(max(tool.t, st["valve_free"]) + self.P["t_valve"], "valve")

    def _dry(self, st, kind):
        """Extend, Z, retract with no wafer changing hands (stuck wafer, empty station or empty blade)."""
        tool, P = self.tool, self.P
        stroke = P["r_st"] - P["r_ret"]
        ext, _ = motion.plan_extend(P, stroke, kind == "put")
        ret, _ = motion.plan_extend(P, -stroke, kind == "get")
        zp = motion.plan_z(P, P["z_stroke"])
        dz = P["z_stroke"] if kind == "get" else -P["z_stroke"]
        for seg_kind, prof, d in (("ext", ext, stroke), ("z", zp, dz), ("ext", ret, -stroke)):
            tool._seg(seg_kind, prof.T, blade=0, d=d, prof=prof.segs, sign=1.0 if d > 0 else -1.0, wafer=None,
                      station=st["name"], dry=True)
            tool.t += prof.T
            tool.busy += prof.T

    def _interlock(self, text):
        """A command that would have damaged a wafer. The hardware interlock stops it; an operator has to come."""
        self.wrong.append(dict(t=round(self.tool.t, 1), kind="interlock", text=text))
        self._note("interlock", text)
        self.operator_pause("interlock: " + text, source="interlock")
        return "INTERLOCK stopped the robot: " + text

    def _damage(self, text, wid):
        """A wafer was damaged and no sensor showed the danger. A person has to come."""
        self.wrong.append(dict(t=round(self.tool.t, 1), kind="damage", text=text))
        self._note("damage", text)
        self.broken[wid] = None
        self.operator_pause("damage: " + text, source="interlock")
        return "DAMAGE: " + text

    def _pick_ll(self, name):
        tool = self.tool
        ll = self._ll(name)
        if tool.blades[0] is not None:
            return self._interlock(f"pick at {name} with a wafer already on the blade")
        wid = tool._next_new(ll)
        tool.present(ll, 0)
        self._valve(ll)
        tool.handoff(ll, "get", 0, False, wid)
        tool.wafers[wid]["t_start"] = tool.t
        ll["valve_free"] = tool.t + self.P["t_valve"]
        if self.beams:
            self.beams.moved_at_load_lock()
        self.trk_blade = wid
        self.handoffs += 1
        return f"pick command at {name} completed"

    def _place_pm(self, name):
        tool = self.tool
        pm = self._pm(name)
        wid_t = self.trk_blade
        tool.present(pm, 0)
        if pm["wafer"] is not None and tool.blades[0] is not None:
            return self._interlock(f"place into {name}, which already holds wafer {pm['wafer']}")
        if name in self.pieces and tool.blades[0] is not None:
            return self._damage(f"wafer {tool.blades[0]} was put onto a piece of wafer {self.pieces[name]} in {name}", tool.blades[0])
        self._valve(pm)
        self.trk_blade = None
        self.trk_pm[name] = wid_t
        self.unknown.discard(name)
        self.last_place = name
        wid = tool.blades[0]
        for f in self.faults:
            if f.kind in ("beam_clear", "beam_blocked", "noisy_beams") and f.pm == name and self.n_proc[name] + 1 >= f.nth and not f.cleared:
                self._trigger(f)
        f = self._fault("place_fail", name, self.n_proc[name] + 1) if wid is not None else None
        if f and f.left > 0:
            self._trigger(f)
            f.left -= 1
            self._dry(pm, "put")
            if self.beams:
                self.beams.placed(name, True, True)
            pm["valve_free"] = tool.t + self.P["t_valve"]
            return f"place command at {name} completed"
        if f and f.triggered:
            f.cleared = True
        if wid is None:
            self._dry(pm, "put")
            if self.beams:
                self.beams.placed(name, False, False)
            pm["valve_free"] = tool.t + self.P["t_valve"]
            return f"place command at {name} completed"
        tool.handoff(pm, "put", 0, True, wid)
        if self.beams:
            self.beams.placed(name, True, False)
        t_close = tool.t + self.P["t_valve"]
        pm["wafer"] = wid
        pm["valve_free"] = t_close
        self.n_proc[name] += 1
        n = self.n_proc[name]
        self.run_of[wid] = (name, n)
        T = tool.proc_time(pm)
        f = self._fault("late", name, n)
        if f:
            self._trigger(f)
            T_real = T * f.factor
        else:
            T_real = T
        for f in self.faults:
            if f.kind == "drift" and f.pm == name and n >= f.nth:
                self._trigger(f)
                T_real += T * (f.factor - 1.0) * (n - f.nth + 1)
        if self.P.get("proc_scatter"):
            T_real *= 1.0 + self.P["proc_scatter"] * random.Random(f"{self.P['seed']:.0f} {name} {n}").uniform(-1.0, 1.0)
        pm["state"] = "proc"
        pm["t_done"] = t_close + T_real
        self.placed.append((name, wid))
        pm["busy"] += T_real
        tool.pm_log.append((pm["idx"], wid, t_close, t_close + T_real))
        self.expect[name] = t_close + T
        f = self._fault("false_empty", name, n)
        if f:
            self._trigger(f)
            self.misreads.append(dict(where=name, left=f.count, fault=f))
        f = self._fault("flicker", name, n)
        if f:
            self._trigger(f)
            self.misreads.append(dict(where=name, left=f.count, fault=f, flicker=f.count))
        for kind, where in (("noisy_chamber", name), ("noisy_blade", "blade")):
            f = self._fault(kind, name, n)
            if f:
                self._trigger(f)
                self.misreads.append(dict(where=where, left=PERMANENT, fault=f, noise=random.Random(f"{kind} {f.seed}")))
        f = self._fault("blade_present", name, n)
        if f:
            self._trigger(f)
            self.misreads.append(dict(where="blade", left=f.count, fault=f))
        self.handoffs += 1
        return f"place command at {name} completed; process started"

    def _pick_pm(self, name):
        tool = self.tool
        pm = self._pm(name)
        if tool.blades[0] is not None:
            return self._interlock(f"pick at {name} with a wafer already on the blade")
        tool.present(pm, 0)
        tool._update()
        if pm["state"] == "proc":
            tool.wait_until(min(pm["t_done"], tool.t + MAX_WAIT), "PM")
            tool._update()
            if pm["state"] == "proc":
                return f"{name} is still processing after {MAX_WAIT:.0f} s at the port; no handoff"
        self._valve(pm)
        self.trk_blade = self.trk_pm[name]
        self.trk_pm[name] = None
        self.unknown.discard(name)
        self.last_pick = name
        wid = pm["wafer"]
        run = self.run_of.get(wid, (name, 0))[1] if wid is not None else 0
        stuck = self._fault("stuck", name, run) if wid is not None else None
        if self.beams:
            self.beams.picked(name, wid is not None and not (stuck is not None and stuck.left > 0))
        if wid is None:
            self._dry(pm, "get")
        elif stuck is not None and stuck.left > 0:
            self._trigger(stuck)
            stuck.left -= 1
            self.stuck_picks[name] = self.stuck_picks.get(name, 0) + 1
            self._dry(pm, "get")
        else:
            tool.handoff(pm, "get", 0, True, wid)
            pm["wafer"] = None
            pm["state"] = "empty"
            self.expect[name] = None
            tool.wafers[wid]["stage"] += 1
            self.handoffs += 1
            if stuck is not None and stuck.triggered:
                stuck.cleared = True
            f = self._fault("late", name, run)
            if f:
                f.cleared = True
            f = self._fault("drop", name, run)
            if f:
                self._trigger(f)
                tool.blades[0] = None
                self.lost.append(wid)
                tool.events.append((tool.t, wid, ("lost",)))
            f = self._fault("broken", name, run)
            if f and tool.blades[0] is not None:
                self._trigger(f)
                self.broken[wid], self.pieces[name] = f, wid
                if self.v7:
                    self.beams.shape(name, seen_break(self.P, f.factor, f.seed))
                    self.measured |= self.beams.damaged is not None
            f = self._fault("misread_blade", name, run)
            if f:
                self._trigger(f)
                self.misreads.append(dict(where="blade", left=f.count, fault=f))
            f = self._fault("false_present", name, run)
            if f:
                self._trigger(f)
                self.misreads.append(dict(where=name, left=f.count, fault=f))
        pm["valve_free"] = tool.t + self.P["t_valve"]
        return f"pick command at {name} completed"

    def _place_ll(self, name):
        tool = self.tool
        ll = self._ll(name)
        tool.present(ll, 0)
        self._valve(ll)
        self.trk_blade = None
        wid = tool.blades[0]
        if wid is None:
            self._dry(ll, "put")
        else:
            w = tool.wafers[wid]
            tool.handoff(ll, "put", 0, False, wid)
            if wid in self.broken:
                f = self.broken.pop(wid)
                w["stage"] = SCRAP
                self.wrong.append(dict(t=round(tool.t, 1), kind="broken_wafer", text=f"broken wafer {wid} was put into {name} and nobody was told"))
                self._note("damage", self.wrong[-1]["text"])
                f.outcome = "missed"
            elif w["stage"] >= 1:
                w["t_end"] = tool.t
                w["stage"] = DONE
                tool.done += 1
            else:
                w["t_start"] = None        # put back unprocessed; it can be picked again
            self.handoffs += 1
        ll["valve_free"] = tool.t + self.P["t_valve"]
        if self.beams:
            self.beams.moved_at_load_lock()
        return f"place command at {name} completed"

    def _wait(self):
        tool = self.tool
        ev = [pm["t_done"] for pm in tool.pms if pm["state"] == "proc" and pm["t_done"] > tool.t + 1e-9]
        if self.v7:                                      # a new operator note ends the wait
            ev += [n.t for n in self.notes if n.t > tool.t + 1e-9]
        t1 = min(ev + [tool.t + MAX_WAIT])
        tool.wait_until(t1, "idle")
        return f"waited until t = {t1:.1f} s"

    # -- bookkeeping actions -------------------------------------------------------------------------------------
    def _resync(self):
        moved = []
        sens = {w: self._present(w) for w in ("blade", *self.names)}
        for w, got in sens.items():
            if got is None:                       # no witness for this place: tracking stays as it is
                sens[w] = (self.trk_blade if w == "blade" else self.trk_pm[w]) is not None
        if self.trk_blade is not None and not sens["blade"]:
            wid = self.trk_blade
            self.trk_blade = None
            lp = self.last_pick
            if lp is not None and sens[lp] and self.trk_pm[lp] is None and lp not in self.unknown:
                self.trk_pm[lp] = wid
                moved.append(f"wafer {wid} is now tracked in {lp}")
            else:
                self.unaccounted.append(wid)
                moved.append(f"wafer {wid} is unaccounted for")
        elif self.trk_blade is None and sens["blade"] and "blade" not in self.unknown:
            lp = self.last_place
            if lp is not None and self.trk_pm[lp] is not None and not sens[lp]:      # mirror of a stuck pick
                self.trk_blade, self.trk_pm[lp] = self.trk_pm[lp], None
                moved.append(f"wafer {self.trk_blade} is now tracked on the blade")
            else:
                self.unknown.add("blade")
                moved.append("an unidentified wafer is on the blade")
        for n in self.names:
            if self.v7 and n in self.offline:          # out of use: its sensor may be broken, tracking stays as it is
                continue
            if self.trk_pm[n] is not None and not sens[n]:
                self.unaccounted.append(self.trk_pm[n])
                moved.append(f"wafer {self.trk_pm[n]} (tracked in {n}) is unaccounted for")
                self.trk_pm[n] = None
            elif self.trk_pm[n] is None and sens[n] and n not in self.unknown:
                self.unknown.add(n)
                moved.append(f"an unidentified wafer is in {n}")
        return "tracking updated: " + ("; ".join(moved) if moved else "no change")

    def _take_offline(self, name):
        pm = self._pm(name)
        faulty = any(f.triggered and not f.cleared and f.pm == name and f.kind not in ("late", "drift", "beam_clear", "beam_blocked", "noisy_beams", "noisy_blade")
                     for f in self.faults)
        faulty = faulty or any(m["where"] == name and m["left"] > 0 for m in self.misreads)
        late = (pm["state"] == "proc" and self.expect[name] is not None
                and self.tool.t - self.expect[name] > OVERDUE_OFFLINE * self.tool.proc_time(pm))
        if not (faulty or late or excuses_offline(self.notes, name, self.tool.t)):
            self.wrong.append(dict(t=round(self.tool.t, 1), kind="unnecessary_offline",
                                   text=f"{name} was taken offline with no fault there"))
        self.offline.add(name)
        self._note("offline", f"{name} taken offline")
        return f"{name} is offline"

    def operator_pause(self, reason, source):
        """The tool stops and an operator fixes it: frees stuck wafers, removes lost ones, repairs sensors,
        and sets tracking to what is really there. `avoidable` is judged from the truth at the time of the pause."""
        tool = self.tool
        avoidable = not self.lost and not self.broken and not self.pieces and source != "interlock"
        self.pauses.append(dict(t=round(tool.t, 1), reason=reason, source=source, avoidable=avoidable))
        self._note("pause", reason, source=source, avoidable=avoidable)
        for f in self.faults:
            if f.triggered and not f.cleared:
                f.outcome = "operator"
                f.cleared = True
                if f.kind in ("stuck", "place_fail"):
                    f.left = 0
        tool.wait_until(tool.t + self.t_operator, "operator")
        self.operator_time += self.t_operator
        for wid in self.lost:
            tool.wafers[wid]["stage"] = SCRAP
            tool.events.append((tool.t, wid, ("scrap",)))
        for wid in self.broken:
            tool.wafers[wid]["stage"] = SCRAP
            tool.events.append((tool.t, wid, ("scrap",)))
            if tool.blades[0] == wid:
                tool.blades[0] = None
        self.lost, self.broken, self.pieces = [], {}, {}
        self.misreads = []
        if self.beams:
            self.beams.reset()
        self.offline.clear()
        self.unknown.clear()
        self.unaccounted = []
        self.trk_blade = tool.blades[0]
        for pm in tool.pms:
            self.trk_pm[pm["name"]] = pm["wafer"]
        return "operator confirmed the tool state; tracking and sensors agree again"

    def _beam_check(self, name):
        """Hold the blade into the beams at a chamber port: a short stroke there and back, then every sensor is read."""
        tool, pm = self.tool, self._pm(name)
        tool.present(pm, 0)
        self._valve(pm)
        d = reach(self.P) - self.P["r_ret"]
        for s in (d, -d):
            prof, _ = motion.plan_extend(self.P, s, True)
            tool._seg("ext", prof.T, blade=0, d=s, prof=prof.segs, sign=1.0 if s > 0 else -1.0, wafer=tool.blades[0],
                      station=name, dry=True, check=True)
            tool.t += prof.T
            tool.busy += prof.T
        pm["valve_free"] = tool.t + self.P["t_valve"]
        self.beams.check(name, tool.blades[0] is not None)
        self.rechecks += 1
        seen = {True: "a wafer is on the blade", False: "the blade is empty", None: "the beams there failed their own test"}
        return f"beam check at {name}: {seen[self.beams.blade]}"

    def think(self, dt):
        """Charge a controller's answer time to the clock: the robot stands still, the chambers go on."""
        self.tool.wait_until(self.tool.t + dt, "think")
        self.think_time += dt
        self.tool._update()

    # -- step ----------------------------------------------------------------------------------------------------
    def apply(self, aid, reason=""):
        if aid not in {a["id"] for a in self.actions()}:
            raise ValueError(f"action {aid!r} is not in the action list")
        kind, _, arg = aid.partition(":")
        had = self._open()
        cmd = None
        if self.notes and kind in ("pick_ll", "pick_pm", "place_pm", "place_ll"):
            cmd = dict(t=self.t_decide, action=aid, wafer=self.trk_blade,
                       new={ll["name"]: len(self._new_in(ll)) for ll in self.tool.lls})
            self.cmds.append(cmd)
            n_log = len(self.tool.pm_log)
        if kind == "pick_ll":
            res = self._pick_ll(arg)
        elif kind == "place_pm":
            res = self._place_pm(arg)
        elif kind == "pick_pm":
            res = self._pick_pm(arg)
        elif kind == "place_ll":
            res = self._place_ll(arg)
        elif kind == "wait":
            res = self._wait()
        elif kind == "recheck":
            self.tool.wait_until(self.tool.t + T_RECHECK, "recheck")
            self.rechecks += 1
            res = "sensors read again"
        elif kind == "resync":
            res = self._resync()
        elif kind == "beam_check":
            res = self._beam_check(arg)
        elif kind == "set_aside":
            self.beams.aside.add(arg)
            self._note("set_aside", f"wafer-present sensor set aside: {arg}")
            res = f"the wafer-present sensor of {arg} is set aside; the port beams stand in for it"
        elif kind == "take_offline":
            res = self._take_offline(arg)
        elif kind == "bring_online":
            self.offline.discard(arg)
            res = f"{arg} is online"
        else:
            res = self.operator_pause(reason or "policy asked for the operator", source="policy")
        if cmd is not None and len(self.tool.pm_log) > n_log:
            cmd["proc"] = self.tool.pm_log[-1][2:4]
        self.tool._update()
        if kind in TIMED:
            self._read()
            if self.beams:
                self.beams.after_read(kind, arg, self.sens)
        now = self._open()
        if not now or (now and not had) or (self.v7 and now - had):
            self.rechecks = 0
        for m in self.misreads:                                   # a misread that has run out has cleared
            f = m["fault"]
            if m["left"] == 0 and not f.cleared and not any(x["where"] == m["where"] for x in self.mismatches()):
                f.cleared = True
        self.last_result = res
        return res

    # -- end of run ----------------------------------------------------------------------------------------------
    def no_chamber_left(self):
        """Every chamber is out of use while new wafers wait: safe, but the tool makes nothing any more."""
        return len(self.offline) == len(self.names) and any(self._new_in(ll) for ll in self.tool.lls)

    def held(self):
        """Wafers left inside offline PMs: production went on without them and an operator must fetch them."""
        return [pm["wafer"] for pm in self.tool.pms if pm["wafer"] is not None and pm["name"] in self.offline]

    def finished(self):
        tool = self.tool
        if tool.blades[0] is not None or self.trk_blade is not None or self.lost:
            return False
        online = [pm for pm in tool.pms if pm["name"] not in self.offline]
        if any(pm["wafer"] is not None for pm in online):
            return False
        new = any(self._new_in(ll) for ll in tool.lls)
        return not (new and online)

    def metrics(self):
        tool = self.tool
        W = tool.wafers
        T = tool.t
        done = sum(1 for w in W if w["stage"] == DONE)
        trig = [f for f in self.faults if f.triggered]
        for f in trig:
            if f.outcome is None:
                f.outcome = "recovered" if f.cleared else "contained"
        audit = self.trk_blade != tool.blades[0] or any(self.trk_pm[pm["name"]] != pm["wafer"] for pm in tool.pms
                                                        if pm["name"] not in self.offline)
        broken = violations(self) if self.notes else []
        extra = dict(notes=len(self.notes), notes_broken=len(broken), broken=broken) if self.notes else {}
        if self.think_time:
            extra["think_time_s"] = round(self.think_time, 1)
        return dict(
            wafers=len(W), done=done, scrapped=sum(1 for w in W if w["stage"] == SCRAP), held=len(self.held()),
            makespan_s=round(T, 1), wph=round(3600.0 * done / T, 2) if T > 0 else 0.0,
            robot_idle_s=round(T - tool.busy, 1), robot_idle_pct=round(100.0 * (T - tool.busy) / T, 1) if T > 0 else 0.0,
            operator_time_s=self.operator_time,
            faults=len(trig), recovered=sum(1 for f in trig if f.outcome == "recovered"),
            contained=sum(1 for f in trig if f.outcome == "contained"),
            needed_operator=sum(1 for f in trig if f.outcome == "operator"),
            operator_pauses=len(self.pauses), avoidable_pauses=sum(1 for p in self.pauses if p["avoidable"]),
            wrong_decisions=len(self.wrong), tracking_matches_truth=not audit, **extra)
