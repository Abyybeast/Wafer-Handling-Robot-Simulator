"""Discrete-event model of a vacuum cluster tool served by one transfer robot.

Layout: one transfer chamber with the robot at the origin, three process modules (PM) and two load locks (LL)
on a circle of radius r_st (station angles in params.json). The robot is single-arm (one blade) or dual-arm
(two opposed blades, A at phi and B at phi + pi, common rotation, independent extension).

Each robot action is a *visit* to one station: rotate (shortest way) to present a blade, wait for the slit
valve, then one or two handoffs (extend, Z, retract). A dual-arm *swap* at a PM is get with one blade, rotate
pi, put with the other blade, all behind one valve opening. Decisions are taken when the robot is free:

  single-arm: backward rule. Unload a finished PM whose next destination has room (last stage first, then
      earliest finished); else fetch a new wafer if a first-stage PM is free (and reserve it); else wait.
  dual-arm:   hold at most one wafer between visits; a held wafer goes to its PM (put if empty, swap when the
      PM finishes); processed wafers go back to their load-lock slot and a new wafer is fetched in the same
      visit.

Physics per handoff (when physics=True): wafer offset on the blade from the slip model during every loaded
rotation and extension, auto wafer centering (AWC) with two through-beam sensors at each PM port, teach
errors, encoder drift of the theta axis and incoming wafer offsets. All offsets are in the station frame
(radial, tangential), in m.
"""
from __future__ import annotations

import math

import numpy as np

from . import motion, slip
from .rng import Rng

PI = math.pi


class ClusterTool:
    def __init__(self, P, physics=True, first_ll=0):
        """first_ll: index (among the load locks) of the one that receives the first lot. The host console runs
        one lot per model, and the EFEM loads each new FOUP into the load lock the last lot did not use."""
        self.P = P
        self.physics = physics
        self.t = 0.0
        self.nb = 2 if P["robot"] == "Dual-arm" else 1
        self.blades = [None] * self.nb
        self.z = [0.0] * self.nb
        st = P["stations"]
        self.lls = [dict(name=s["name"], angle=s["angle"], idx=i, lot=None, wafers=[], phase="ready", t_ready=0.0,
                         valve_free=0.0) for i, s in enumerate(st) if s["kind"] == "LL"]
        self.pms = [dict(name=s["name"], angle=s["angle"], idx=i, wafer=None, state="empty", t_done=0.0,
                         reserved=None, valve_free=0.0, busy=0.0) for i, s in enumerate(st) if s["kind"] == "PM"]
        order = self.lls[first_ll % len(self.lls):] + self.lls[:first_ll % len(self.lls)]
        self.phi = order[0]["angle"]
        self.rng = Rng(int(P["seed"]))
        n = int(round(P["n_wafers"])); cap = int(round(P["ll_cap"]))
        self.wafers = []
        self.lots = []
        for k in range(0, n, cap):
            ids = list(range(k, min(n, k + cap)))
            self.lots.append(ids)
            for i in ids:
                self.wafers.append(dict(id=i, lot=len(self.lots) - 1, ll=None, slot=i - k, stage=0, pm=None,
                                        W=np.zeros(2), p=np.zeros(2), t_start=None, t_end=None, init=False))
        self.next_lot = 0
        for ll in order:
            self._load_lot(ll, 0.0)
        self.segments = []      # robot motion timeline for animation
        self.events = []        # (t, wafer, location) handoffs
        self.places, self.picks, self.slips, self.log = [], [], [], []
        self.pm_log = []        # (pm idx, wafer, t_start, t_end)
        self.ll_log = []        # (ll idx, t_start, t_ready)
        self.busy = 0.0
        self.done = 0
        self.actions = {"rehome": 0.0, "replace_pad": None, "reteach": {}}
        self.alarm = None
        self._slip_cache = {}
        for w in self.wafers:
            if w["ll"] is not None:
                self.events.append((0.0, w["id"], ("LL", w["ll"], w["slot"])))

    # -- load locks ------------------------------------------------------------------------------------------
    def _load_lot(self, ll, t):
        if self.next_lot >= len(self.lots):
            ll["lot"] = None; ll["wafers"] = []
            return
        ids = self.lots[self.next_lot]
        self.next_lot += 1
        ll["lot"] = ids; ll["wafers"] = list(ids)
        for i in ids:
            self.wafers[i]["ll"] = ll["idx"]
            if t > 0:
                self.events.append((t, i, ("LL", ll["idx"], self.wafers[i]["slot"])))

    def _ll_of(self, idx):
        return next(l for l in self.lls if l["idx"] == idx)

    def new_wafer_ll(self, t):
        """Load lock with the oldest lot that is pumped down and still has unprocessed wafers."""
        best = None
        for ll in self.lls:
            if ll["phase"] == "ready" and ll["t_ready"] <= t + 1e-9:
                if any(self.wafers[i]["stage"] == 0 and self.wafers[i]["t_start"] is None for i in ll["wafers"]):
                    if best is None or ll["lot"][0] < best["lot"][0]:
                        best = ll
        return best

    def _next_new(self, ll):
        return next(i for i in ll["wafers"] if self.wafers[i]["stage"] == 0 and self.wafers[i]["t_start"] is None)

    # -- routing -----------------------------------------------------------------------------------------------
    @property
    def serial(self):
        return self.P["flow"] == "Serial"

    def last_stage(self):
        return 3 if self.serial else 1

    def proc_time(self, pm):
        return self.P["t_proc" + pm["name"][-1]]

    def pm_free(self, pm):
        return pm["state"] == "empty" and pm["reserved"] is None

    def pm_order(self, ll):
        """PMs in the order a wafer from load lock ll should fill them: the nearest in rotation first; at a tie, the
        one on the side away from the other load lock, so the arm does not swing across the load locks. LL-A gives
        PM1, PM2, PM3 and LL-B the mirror, PM3, PM2, PM1 (the cell is symmetric about the load-lock axis)."""
        if ll is None:
            return list(self.pms)
        others = [l for l in self.lls if l is not ll]
        side = math.copysign(1.0, motion.wrap(others[0]["angle"] - ll["angle"])) if others else 1.0

        def key(pm):
            d = motion.wrap(pm["angle"] - ll["angle"])
            return (round(abs(d), 9), 0 if math.copysign(1.0, d) != side else 1, pm["idx"])
        return sorted(self.pms, key=key)

    def first_stage_free(self, ll=None):
        cands = self.pms[:1] if self.serial else self.pm_order(ll)
        free = [pm for pm in cands if self.pm_free(pm)]
        return free[0] if free else None

    def next_dest_ok(self, w):
        """True if a processed wafer in a PM has somewhere to go."""
        nxt_stage = w["stage"] + 1                        # stage = number of PMs completed
        if nxt_stage >= self.last_stage():
            return True                                   # back to its LL slot
        return self.pm_free(self.pms[nxt_stage])          # serial only

    # -- faults -------------------------------------------------------------------------------------------------
    def mu_now(self, t):
        """Pad friction coefficient at time t: mu_s minus the wear drop, until the pad is replaced."""
        P = self.P
        worn = P["f_mu_drop"] > 0 and t >= P["f_mu_drop_start"]
        rp = self.actions["replace_pad"]
        if worn and (rp is None or rp < P["f_mu_drop_start"] or t < rp):
            return max(0.01, P["mu_s"] - P["f_mu_drop"])
        return P["mu_s"]

    def drift(self, t):
        """Theta encoder error (rad): grows from the start time, cleared by a re-home that has happened."""
        P = self.P
        rh = self.actions["rehome"]
        t0 = max(P["f_drift_start"], rh if rh <= t else -1e30)
        return P["f_drift"] * max(0.0, t - t0)

    def teach_err(self, st_name, t):
        P = self.P
        if st_name != "PM2" or t < min(P["f_teach_dr_start"], P["f_teach_dt_start"]):
            return np.zeros(2)
        rt = self.actions["reteach"].get(st_name)
        if rt is not None and t >= rt:
            return np.zeros(2)
        e = np.zeros(2)
        if t >= P["f_teach_dr_start"]:
            e[0] = P["f_teach_dr"]
        if t >= P["f_teach_dt_start"]:
            e[1] = P["f_teach_dt"]
        return e

    # -- motion primitives -------------------------------------------------------------------------------------
    def _seg(self, kind, T, **kw):
        seg = dict(kind=kind, t0=self.t, T=T, phi=self.phi, **kw)
        self.segments.append(seg)
        return seg

    def _loaded_blades(self):
        return [b for b in range(self.nb) if self.blades[b] is not None]

    def rotate_to(self, target, note=""):
        d = motion.wrap(target - self.phi)
        if abs(d) < 1e-9:
            return
        if abs(abs(d) - PI) < 1e-9:
            d = PI
        loaded = bool(self._loaded_blades())
        prof, peak = motion.plan_rotate(self.P, d, loaded)
        self._seg("rot", prof.T, d=d, prof=prof.segs, sign=prof.sign, peak=peak,
                  wafers=[self.blades[b] for b in range(self.nb)], note=note)
        if self.physics and loaded:
            self._slip("rot", d, prof, [self.blades[b] for b in self._loaded_blades()])
        self.phi = self.phi + d
        self.t += prof.T
        self.busy += prof.T

    def _slip(self, kind, d, prof, wids):
        mu = self.mu_now(self.t)
        key = (kind, round(d, 9), round(mu, 9), round(prof.T, 9))
        if key not in self._slip_cache:
            if kind == "rot":
                res = slip.simulate(*slip.kinematics_rot(prof, 0.0, self.P["r_ret"]), self.P, mu_s=mu)
            else:
                res = slip.simulate(*slip.kinematics_ext(prof, self.P["r_ret"] if d > 0 else self.P["r_st"], 0.0),
                                    self.P, mu_s=mu)
            self._slip_cache[key] = (res["p_end"].copy(), float(np.max(res["util"])),
                                     float(np.max(np.hypot(res["p"][:, 0], res["p"][:, 1]))), res["lost"])
        dp, umax, pmax, lost = self._slip_cache[key]
        if lost and self.alarm is None:
            self.alarm = dict(t=self.t, text=f"wafer off the pads during {kind} (mu = {mu:.2f}); robot stopped",
                              wafers=list(wids))
        for wid in wids:
            w = self.wafers[wid]
            w["p"] = w["p"] + dp
            if math.hypot(*dp) > 1e-6 or pmax > 1e-6:
                self.slips.append(dict(t=self.t, wafer=wid, move=kind, d=d, dp=dp.copy(), pmax=pmax, util=umax, mu=mu))

    def wait_until(self, t1, why):
        if t1 > self.t + 1e-9:
            self._seg("wait", t1 - self.t, why=why)
            self.t = t1

    def present(self, st, blade):
        self.rotate_to(st["angle"] - blade * PI, note=st["name"])

    # -- one handoff -------------------------------------------------------------------------------------------
    def handoff(self, st, kind, blade, is_pm, wid):
        """Extend, Z, retract at station st. kind 'get' moves wafer wid onto the blade, 'put' leaves it."""
        P = self.P
        stroke = P["r_st"] - P["r_ret"]
        name = st["name"]
        ext, _ = motion.plan_extend(P, stroke, kind == "put")
        teach = self.teach_err(name, self.t)
        dphi = self.drift(self.t)
        awc, corr = None, np.zeros(2)
        if self.physics and kind == "put":
            self._slip("ext", stroke, ext, [wid])
            if is_pm and P["awc"] == "On":
                awc = self.awc_measure(ext, self.wafers[wid]["p"], dphi)
                corr = -awc
        self._seg("ext", ext.T, blade=blade, d=stroke, prof=ext.segs, sign=ext.sign,
                  wafer=wid if kind == "put" else None, station=name)
        self.t += ext.T; self.busy += ext.T
        zp = motion.plan_z(P, P["z_stroke"])
        dz = P["z_stroke"] if kind == "get" else -P["z_stroke"]
        self._seg("z", zp.T, blade=blade, d=dz, prof=zp.segs, sign=1.0 if dz > 0 else -1.0, station=name,
                  wafer=wid)
        self.t += zp.T; self.busy += zp.T
        self.z[blade] += dz
        # handoff at the end of the Z move; blade position relative to the chuck (or slot) centre
        blade_pos = np.array([teach[0], teach[1] + P["r_st"] * dphi]) + corr
        w = self.wafers[wid]
        if kind == "get":
            if self.physics:
                if not w["init"]:
                    w["init"] = True
                    s = P["f_offcenter"] if self.t >= P["f_offcenter_start"] else 0.0
                    if s > 0:
                        w["W"] = np.array([s * self.rng.normal(), s * self.rng.normal()])
                w["p"] = w["W"] - blade_pos
                self.picks.append(dict(t=self.t, wafer=wid, station=name, p=w["p"].copy()))
            self.blades[blade] = wid
            self.events.append((self.t, wid, ("blade", blade)))
        else:
            if self.physics:
                w["W"] = blade_pos + w["p"]
                self.places.append(dict(t=self.t, wafer=wid, station=name, is_pm=is_pm, err=w["W"].copy(),
                                        p=w["p"].copy(), awc=None if awc is None else awc.copy(),
                                        drift=dphi, teach=teach.copy(), mu=self.mu_now(self.t)))
                w["p"] = np.zeros(2)
            self.blades[blade] = None
            loc = ("PM", st["idx"]) if is_pm else ("LL", w["ll"], w["slot"])
            self.events.append((self.t, wid, loc))
        ret, _ = motion.plan_extend(P, -stroke, kind == "get")
        if self.physics and kind == "get":
            self._slip("ext", -stroke, ret, [wid])
        self._seg("ext", ret.T, blade=blade, d=-stroke, prof=ret.segs, sign=ret.sign,
                  wafer=wid if kind == "get" else None, station=name)
        self.t += ret.T; self.busy += ret.T

    def awc_measure(self, ext, p, dphi):
        """Wafer-centre offset seen by two through-beam sensors at the port while the blade extends.

        Beams at (r_sens, +s) and (r_sens, -s) in the station frame. The wafer centre moves along
        x_c = r(t) + p_r, y_c = p_t + r_sens dphi. Each beam is blocked while
        (r_sens - x_c)^2 + (s_j - y_c)^2 < R^2. The controller latches the encoder r at each edge after the
        sensor response time tau (+ jitter), subtracts v tau, and solves the two chords for the centre:
        p_r = r_sens - (r_in + r_out) / 2,  |s_j - y_c| = sqrt(R^2 - ((r_out - r_in) / 2)^2).
        """
        P = self.P
        R, rs, s, tau = P["R_w"], P["r_sens"], P["s_sens"], P["tau_s"]
        r0 = P["r_ret"]
        yc = p[1] + rs * dphi
        est_x, est_y = [], []
        for sj in (s, -s):
            dy = sj - yc
            if abs(dy) >= R:
                continue
            h = math.sqrt(R * R - dy * dy)
            r_edges = []
            for target in (rs - h - p[0], rs + h - p[0]):          # commanded r when the edge crosses the beam
                t_e = self._time_at(ext, target - r0)
                lat = tau + P["jit_s"] * self.rng.normal()
                s_e = float(ext.eval(t_e + lat)[0][0])
                v_c = float(ext.eval(t_e + tau)[1][0])
                r_edges.append(r0 + s_e - v_c * tau)                   # latency compensation with nominal tau
            r_in, r_out = r_edges
            est_x.append(rs - 0.5 * (r_in + r_out))
            h_m = 0.5 * (r_out - r_in)
            root = math.sqrt(max(R * R - h_m * h_m, 0.0))
            est_y.append(sj - root if sj > 0 else sj + root)
        meas = np.array([sum(est_x) / len(est_x), sum(est_y) / len(est_y)])
        meas[1] -= 0.0                                                  # robot predicts y = 0 along its own ray
        return meas

    @staticmethod
    def _time_at(prof, s_target):
        lo, hi = 0.0, prof.T
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if prof.eval(mid)[0][0] < s_target:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    # -- visits --------------------------------------------------------------------------------------------------
    def visit(self, st, ops, is_pm):
        """ops: list of (kind, blade). One slit-valve opening covers all of them."""
        P = self.P
        t_vis = self.t
        need = t_vis
        if is_pm and ops[0][0] == "get" and st["state"] == "proc":
            need = max(need, st["t_done"])
        open_start = max(need, st["valve_free"])
        self.present(st, ops[0][1])
        self.wait_until(open_start + P["t_valve"], "PM" if need > t_vis + 1e-9 else "valve")
        for i, (kind, blade) in enumerate(ops):
            if i > 0 and blade != ops[i - 1][1]:
                self.present(st, blade)                   # swap: rotate pi to present the other blade
            if kind == "get":
                wid = st["wafer"] if is_pm else self._next_new(st)
            else:
                wid = self.blades[blade]
            self.handoff(st, kind, blade, is_pm, wid)
            w = self.wafers[wid]
            if is_pm and kind == "get":
                st["wafer"] = None; st["state"] = "empty"
                w["stage"] += 1
            elif is_pm:
                st["wafer"] = wid; st["state"] = "loaded"; st["reserved"] = None
            elif kind == "get":
                w["t_start"] = self.t
            else:
                w["t_end"] = self.t; w["stage"] = DONE
                self.done += 1
        t_close = self.t + P["t_valve"]
        st["valve_free"] = t_close
        if is_pm and st["state"] == "loaded":
            T = self.proc_time(st)
            st["state"] = "proc"; st["t_done"] = t_close + T
            st["busy"] += T
            self.pm_log.append((st["idx"], st["wafer"], t_close, t_close + T))
        if not is_pm and st["lot"] is not None and all(self.wafers[i]["stage"] == DONE for i in st["lot"]):
            t_ready = t_close + P["t_vent"] + P["t_door_open"] + P["t_atm"] + P["t_door_close"] + P["t_pump"]   # vent, EFEM door, exchange, door, pump
            self.ll_log.append((st["idx"], t_close, t_ready))
            st["phase"] = "cycling"; st["t_ready"] = t_ready
            self._load_lot(st, t_ready)

    # -- decisions -----------------------------------------------------------------------------------------------
    def _update(self):
        for pm in self.pms:
            if pm["state"] == "proc" and pm["t_done"] <= self.t + 1e-9:
                pm["state"] = "done"
        for ll in self.lls:
            if ll["phase"] == "cycling" and ll["t_ready"] <= self.t + 1e-9:
                ll["phase"] = "ready" if ll["lot"] is not None else "empty"

    def step(self):
        """Take one decision and execute it. Returns False when the run is complete."""
        if self.done >= len(self.wafers) or self.alarm is not None:
            return False
        self._update()
        if self.nb == 1:
            self._step_single()
        else:
            self._step_dual()
        self._update()
        return True

    def _held_dest(self, wid):
        """Where a held wafer goes next: ('LL', ll) or ('PM', pm); pm may be None (dual-arm parallel)."""
        w = self.wafers[wid]
        if w["stage"] >= self.last_stage():
            return "LL", self._ll_of(w["ll"])
        if self.serial:
            return "PM", self.pms[w["stage"]]
        return "PM", next((pm for pm in self.pms if pm["reserved"] == wid), None)

    def _unload_candidates(self, include_running):
        states = ("proc", "done") if include_running else ("done",)
        c = [pm for pm in self.pms if pm["state"] in states and self.next_dest_ok(self.wafers[pm["wafer"]])]
        c.sort(key=lambda pm: (-self.wafers[pm["wafer"]]["stage"] if self.serial else 0, pm["t_done"]))
        return c

    def _get_from_pm(self, pm, blade):
        w = self.wafers[pm["wafer"]]
        if self.serial and w["stage"] + 1 < self.last_stage():
            self.pms[w["stage"] + 1]["reserved"] = w["id"]
        self.visit(pm, [("get", blade)], True)

    def _step_single(self):
        wid = self.blades[0]
        if wid is not None:
            kind, st = self._held_dest(wid)
            self.visit(st, [("put", 0)], kind == "PM")
            return
        cands = self._unload_candidates(False)
        if cands:
            self._get_from_pm(cands[0], 0)
            return
        ll = self.new_wafer_ll(self.t)
        pm = self.first_stage_free(ll)
        if ll is not None and pm is not None:
            pm["reserved"] = self._next_new(ll)
            self.visit(ll, [("get", 0)], False)
            return
        self._idle()

    def _step_dual(self):
        held = [b for b in range(2) if self.blades[b] is not None]
        if held:
            b = held[0]
            wid = self.blades[b]
            kind, st = self._held_dest(wid)
            if kind == "LL":
                ops = [("put", b)]
                nl = self.new_wafer_ll(self.t)
                if nl is st:
                    ops.append(("get", b))
                self.visit(st, ops, False)
                return
            pm = st
            if pm is None:                                 # parallel: empty PM first, else the next to finish
                src = self.wafers[wid]["ll"]
                empty = [p for p in self.pm_order(self._ll_of(src) if src is not None else None)
                         if p["state"] == "empty" and p["reserved"] in (None, wid)]
                pm = empty[0] if empty else min((p for p in self.pms if p["state"] in ("proc", "done")),
                                                key=lambda p: p["t_done"])
            pm["reserved"] = wid
            if pm["state"] == "empty":
                self.visit(pm, [("put", b)], True)
            else:
                self.visit(pm, [("get", 1 - b), ("put", b)], True)
            return
        ll = self.new_wafer_ll(self.t)
        if ll is not None:
            self.visit(ll, [("get", 0)], False)
            return
        cands = self._unload_candidates(True)
        if cands:
            self._get_from_pm(cands[0], 0)
            return
        self._idle()

    def _idle(self):
        """Nothing to do now: wait for the next PM to finish or a load lock to pump down."""
        cand = [(pm["t_done"], pm) for pm in self.pms if pm["state"] == "proc"]
        cand += [(ll["t_ready"], ll) for ll in self.lls if ll["phase"] == "cycling"]
        cand = [(tt, s) for tt, s in cand if tt > self.t + 1e-9]
        if not cand:
            raise RuntimeError(f"deadlock at t = {self.t:.2f} s")
        t1, st = min(cand, key=lambda c: c[0])
        if self.P["prepos"] == "On" and st in self.pms:
            blade = 1 if (self.nb == 2 and self.blades[0] is not None) else 0
            if self.nb == 2 and self.blades[0] is None and self.blades[1] is None:
                blade = 0
            self.present(st, blade)
        self.wait_until(t1, "idle")

    # -- run and results ---------------------------------------------------------------------------------------
    def run(self, t_max=1e7):
        guard = 0
        while self.t < t_max and self.step():
            guard += 1
            if guard > 200000:
                raise RuntimeError("step limit")
        return self

    def waits(self):
        out = {}
        for s in self.segments:
            if s["kind"] == "wait":
                out[s["why"]] = out.get(s["why"], 0.0) + s["T"]
        return out

    def metrics(self):
        ends = sorted(w["t_end"] for w in self.wafers if w["t_end"] is not None)
        n = len(ends)
        k0 = min(max(1, n // 10), n - 2) if n > 2 else 0
        wph = 3600.0 * (n - 1 - k0) / (ends[-1] - ends[k0]) if n > 2 and ends[-1] > ends[k0] else float("nan")
        T = ends[-1] if ends else self.t
        pm_util = [pm["busy"] / T for pm in self.pms]
        return dict(wph=wph, makespan=T, n=n, robot_util=self.busy / T, pm_util=pm_util,
                    pm_util_mean=float(np.mean(pm_util)), wph_overall=3600.0 * n / T if T > 0 else float("nan"),
                    waits=self.waits())


DONE = 99


def run(P, physics=False):
    return ClusterTool(P, physics=physics).run()


def bounds(P):
    """Perkinson-style throughput bounds from the planned move times.

    Returns (PM-bound WPH, robot-bound WPH, PM exchange time s, robot cycle time s). PM-bound: 3 PMs, each
    needing its process time plus the time the robot takes to exchange its wafer. Robot-bound: one robot cycle
    per wafer. The tool cannot exceed the smaller of the two.
    """
    stroke = P["r_st"] - P["r_ret"]
    tL = motion.plan_extend(P, stroke, True)[0].T; tE = motion.plan_extend(P, stroke, False)[0].T
    tZ = motion.plan_z(P, P["z_stroke"]).T
    get, put = tE + tZ + tL, tL + tZ + tE
    pm = [s["angle"] for s in P["stations"] if s["kind"] == "PM"]; ll = [s["angle"] for s in P["stations"] if s["kind"] == "LL"]
    rot = float(np.mean([motion.plan_rotate(P, abs(motion.wrap(a - b)), True)[0].T for a in pm for b in ll]))
    r180 = motion.plan_rotate(P, math.pi, True)[0].T
    tv = P["t_valve"]; vo = max(0.0, tv - rot)
    if P["robot"] == "Single-arm":
        tex = tv + get + rot + vo + put + get + rot + vo + put + tv
        trc = get + rot + vo + put + get + rot + vo + put
    else:
        tex = tv + get + r180 + put + tv
        trc = get + r180 + put + rot + vo + put + get + rot + vo
    tp = (P["t_proc1"] + P["t_proc2"] + P["t_proc3"]) / 3
    return 3600 * 3 / (tp + tex), 3600 / trc, tex, trc
