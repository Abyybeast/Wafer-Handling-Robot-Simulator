/* Wafer handling robot simulator: physics and discrete-event model for the web page.
 * Line-by-line port of the Python reference package wafer_sim/ (trajectory.py, motion.py, slip.py,
 * cluster.py, kinematics.py, rng.py). check.mjs compares both on golden cases.
 * Units: SI inside (m, s, rad, kg); the parameter table holds display units with a scale to SI. */
(function (root) {
  "use strict";
  const PI = Math.PI;
  const DONE = 99;

  // ---------------------------------------------------------------- parameters
  function load(table, overrides) {
    overrides = Object.assign({}, overrides || {});
    const P = {};
    for (const r of table.params) {
      let v = r.key in overrides ? overrides[r.key] : r.value;
      delete overrides[r.key];
      if (r.kind === "select") {
        if (!r.options.includes(v)) throw new Error(r.key + ": " + v + " not in options");
        P[r.key] = v;
      } else {
        v = Number(v);
        if (!(v >= r.phys[0] && v <= r.phys[1])) throw new Error(r.key + " outside physical range");
        P[r.key] = v * r.scale;
      }
      if ("start" in r) {
        const k = r.key + "_start";
        P[k] = k in overrides ? Number(overrides[k]) : r.start;
        delete overrides[k];
      }
    }
    if (Object.keys(overrides).length) throw new Error("unknown parameters: " + Object.keys(overrides).join(", "));
    P.g = table.constants.g.value;
    P.stations_def = table.stations;
    return derive(P);
  }

  function derive(P) {
    P.R_w = P.wafer_d / 2;
    P.m_w = P.si_rho * PI * P.R_w * P.R_w * P.wafer_t;
    P.I_w = 0.5 * P.m_w * P.R_w * P.R_w;
    P.mu_k = P.mu_s * P.mu_k_ratio;
    P.stations = P.stations_def.map((s) => Object.assign({}, s, { angle: (s.angle_deg * PI) / 180 }));
    return P;
  }

  // ---------------------------------------------------------------- random numbers (mulberry32 + Box-Muller)
  class Rng {
    constructor(seed) { this.s = seed >>> 0; this.spare = null; }
    uniform() {
      this.s = (this.s + 0x6d2b79f5) >>> 0;
      let t = this.s;
      t = Math.imul(t ^ (t >>> 15), t | 1) >>> 0;
      t = (t ^ ((t + (Math.imul(t ^ (t >>> 7), t | 61) >>> 0)) >>> 0)) >>> 0;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }
    normal() {
      if (this.spare !== null) { const z = this.spare; this.spare = null; return z; }
      const u1 = Math.max(this.uniform(), 1e-12), u2 = this.uniform();
      const rad = Math.sqrt(-2 * Math.log(u1));
      this.spare = rad * Math.sin(2 * PI * u2);
      return rad * Math.cos(2 * PI * u2);
    }
  }

  // ---------------------------------------------------------------- kinematics (2-link, slaved wrist)
  function fk(t1, t2, L1, L2) {
    return [L1 * Math.cos(t1) + L2 * Math.cos(t1 + t2), L1 * Math.sin(t1) + L2 * Math.sin(t1 + t2)];
  }
  function ik(x, y, L1, L2, elbow) {
    elbow = elbow === undefined ? 1 : elbow;
    let c2 = (x * x + y * y - L1 * L1 - L2 * L2) / (2 * L1 * L2);
    if (c2 > 1 + 1e-12 || c2 < -1 - 1e-12) return null;
    c2 = Math.min(1, Math.max(-1, c2));
    const t2 = -elbow * Math.acos(c2);
    const t1 = Math.atan2(y, x) - Math.atan2(L2 * Math.sin(t2), L1 + L2 * Math.cos(t2));
    return [t1, t2];
  }
  function ikPolar(r, phi, L1, L2, elbow) { return ik(r * Math.cos(phi), r * Math.sin(phi), L1, L2, elbow); }
  /** IK for a wafer centre at radius r on the ray phi with the wrist dw behind it (FreeCAD model). */
  function ikWafer(r, phi, L1, L2, dw, elbow) { return ikPolar(r - (dw || 0), phi, L1, L2, elbow); }
  function fkWafer(t1, t2, L1, L2, dw) {
    const w = fk(t1, t2, L1, L2), a = Math.atan2(w[1], w[0]);
    return [w[0] + (dw || 0) * Math.cos(a), w[1] + (dw || 0) * Math.sin(a)];
  }
  function stationError(r, phi, L1, L2, bits, dw) {
    const s = ikWafer(r, phi, L1, L2, dw);
    const q = (2 * PI) / Math.pow(2, Math.round(bits));
    const x0 = r * Math.cos(phi), y0 = r * Math.sin(phi);
    let worst = 0;
    for (const d1 of [-0.5 * q, 0.5 * q]) for (const d2 of [-0.5 * q, 0.5 * q]) {
      const p = fkWafer(s[0] + d1, s[1] + d2, L1, L2, dw);
      worst = Math.max(worst, Math.hypot(p[0] - x0, p[1] - y0));
    }
    return worst;
  }

  // ---------------------------------------------------------------- profiles
  class Profile {
    constructor(segs, sign) {
      this.segs = segs.filter((s) => s[0] > 0).map((s) => [+s[0], +s[1], +s[2]]);
      this.sign = sign >= 0 ? 1 : -1;
      let t = 0, s = 0, v = 0;
      this.t0 = []; this.s0 = []; this.v0 = [];
      for (const [T, a0, j] of this.segs) {
        this.t0.push(t); this.s0.push(s); this.v0.push(v);
        s += v * T + (a0 * T * T) / 2 + (j * T * T * T) / 6;
        v += a0 * T + (j * T * T) / 2;
        t += T;
      }
      this.T = t;
      this.h = s * this.sign;
      this.t0.push(t);
    }
    /** [s, v, a, j] at time t (clipped to [0, T]). */
    at(t) {
      if (!this.segs.length) return [0, 0, 0, 0];
      const tc = Math.min(Math.max(t, 0), this.T);
      let lo = 0, hi = this.segs.length - 1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (this.t0[m] <= tc) lo = m; else hi = m - 1; }
      const i = lo, [, a0, j] = this.segs[i], tau = tc - this.t0[i];
      const s = this.s0[i] + this.v0[i] * tau + (a0 * tau * tau) / 2 + (j * tau * tau * tau) / 6;
      if (t >= this.T) return [this.sign * s, 0, 0, 0];
      const v = this.v0[i] + a0 * tau + (j * tau * tau) / 2;
      return [this.sign * s, this.sign * v, this.sign * (a0 + j * tau), this.sign * j];
    }
    scaled(k) { return new Profile(this.segs.map(([T, a0, j]) => [T * k, a0 / (k * k), j / (k * k * k)]), this.sign); }
    peaks() {
      if (!this.segs.length) return [0, 0];
      let a = 0, v = 0;
      this.segs.forEach(([T, a0, j], i) => {
        a = Math.max(a, Math.abs(a0), Math.abs(a0 + j * T));
        v = Math.max(v, Math.abs(this.v0[i] + a0 * T + (j * T * T) / 2));
      });
      return [v, a];
    }
    /** n points from 0 to T inclusive, like numpy.linspace in Profile.sample(dt). */
    sampleTimes(dt) {
      const n = Math.max(2, Math.ceil(this.T / dt) + 1);
      const out = new Float64Array(n);
      for (let k = 0; k < n; k++) out[k] = n === 1 ? 0 : (this.T * k) / (n - 1);
      return out;
    }
  }

  function accelPhase(vp, a, j) {
    if (vp * j >= a * a) { const Tj = a / j; return [Tj, Tj + vp / a, a]; }
    const Tj = Math.sqrt(vp / j);
    return [Tj, 2 * Tj, j * Tj];
  }
  function doubleS(h, vmax, amax, jmax) {
    const sign = h >= 0 ? 1 : -1;
    h = Math.abs(h);
    if (h < 1e-15) return new Profile([], sign);
    let [Tj, Ta, ap] = accelPhase(vmax, amax, jmax), vp, Tv;
    if (h >= vmax * Ta) { vp = vmax; Tv = h / vmax - Ta; }
    else {
      Tv = 0;
      vp = 0.5 * amax * (-amax / jmax + Math.sqrt((amax / jmax) ** 2 + (4 * h) / amax));
      if (vp * jmax < amax * amax) vp = Math.pow((h * Math.sqrt(jmax)) / 2, 2 / 3);
      [Tj, Ta, ap] = accelPhase(vp, amax, jmax);
    }
    const Tc = Ta - 2 * Tj;
    return new Profile([[Tj, 0, jmax], [Tc, ap, 0], [Tj, ap, -jmax], [Tv, 0, 0], [Tj, 0, -jmax], [Tc, -ap, 0], [Tj, -ap, jmax]], sign);
  }
  function trapezoid(h, vmax, amax) {
    const sign = h >= 0 ? 1 : -1;
    h = Math.abs(h);
    if (h < 1e-15) return new Profile([], sign);
    let Ta, Tv;
    if (h >= (vmax * vmax) / amax) { Ta = vmax / amax; Tv = h / vmax - vmax / amax; }
    else { Ta = Math.sqrt(h * amax) / amax; Tv = 0; }
    return new Profile([[Ta, amax, 0], [Tv, 0, 0], [Ta, -amax, 0]], sign);
  }
  function makeProfile(kind, h, v, a, j) { return kind === "S-curve" ? doubleS(h, v, a, j) : trapezoid(h, v, a); }

  // ---------------------------------------------------------------- motion planning
  function wrap(a) { return ((((a + PI) % (2 * PI)) + 2 * PI) % (2 * PI)) - PI; }
  function limits(P, loaded) { const f = loaded ? 1 : P.empty_factor; return [P.a_max * f, P.j_max * f]; }
  function aSafe(P) { return (P.mu_s * P.g) / P.slip_margin; }
  function waferAccelRot(prof, r) {
    const ts = prof.sampleTimes(1e-3);
    let pk = 0;
    for (const t of ts) { const [, w, al] = prof.at(t); pk = Math.max(pk, Math.hypot(r * al, r * w * w)); }
    return pk;
  }
  function planRotate(P, dphi, loaded, r) {
    r = r === undefined ? P.r_ret : r;
    const [a, j] = limits(P, loaded);
    let prof = makeProfile(P.profile, dphi, P.w_max, a / r, j / r);
    let peak = waferAccelRot(prof, r);
    if (loaded && P.slip_aware === "On" && peak > aSafe(P)) {
      const k = Math.sqrt(peak / aSafe(P));
      prof = prof.scaled(k); peak /= k * k;
    }
    return [prof, peak];
  }
  function planExtend(P, dr, loaded) {
    const [a, j] = limits(P, loaded);
    let prof = makeProfile(P.profile, dr, P.v_max, a, j);
    let peak = prof.peaks()[1];
    if (loaded && P.slip_aware === "On" && peak > aSafe(P)) {
      const k = Math.sqrt(peak / aSafe(P));
      prof = prof.scaled(k); peak /= k * k;
    }
    return [prof, peak];
  }
  function planZ(P, dz) { return makeProfile(P.profile, dz, P.v_z, P.a_z, P.j_z); }

  // ---------------------------------------------------------------- slip (Coulomb stick-slip, see slip.py)
  const SLIP_DT = 2e-4;
  function sdofResponse(ar, at, dt, fn, zeta) {
    const w = 2 * PI * fn, n = ar.length;
    const q = [new Float64Array(n), new Float64Array(n)], qd = [new Float64Array(n), new Float64Array(n)], qdd = [new Float64Array(n), new Float64Array(n)];
    const u = [ar, at];
    for (let ax = 0; ax < 2; ax++) {
      let x = 0, xd = 0;
      const f = (xx, vv, uu) => -2 * zeta * w * vv - w * w * xx - uu;
      qdd[ax][0] = -u[ax][0];
      for (let k = 0; k < n - 1; k++) {
        const u0 = u[ax][k], u1 = u[ax][k + 1], um = 0.5 * (u0 + u1);
        const k1x = xd, k1v = f(x, xd, u0);
        const k2x = xd + 0.5 * dt * k1v, k2v = f(x + 0.5 * dt * k1x, xd + 0.5 * dt * k1v, um);
        const k3x = xd + 0.5 * dt * k2v, k3v = f(x + 0.5 * dt * k2x, xd + 0.5 * dt * k2v, um);
        const k4x = xd + dt * k3v, k4v = f(x + dt * k3x, xd + dt * k3v, u1);
        x = x + (dt / 6) * (k1x + 2 * k2x + 2 * k3x + k4x);
        xd = xd + (dt / 6) * (k1v + 2 * k2v + 2 * k3v + k4v);
        q[ax][k + 1] = x; qd[ax][k + 1] = xd; qdd[ax][k + 1] = f(x, xd, u1);
      }
    }
    return [q, qd, qdd];
  }

  function kinematicsRot(prof, phi0, r, dt, tail) {
    dt = dt || SLIP_DT; tail = tail || 0;
    const n = Math.ceil((prof.T + tail + dt / 2) / dt);
    const K = { t: new Float64Array(n), r: new Float64Array(n), rd: new Float64Array(n), rdd: new Float64Array(n),
      phi: new Float64Array(n), phid: new Float64Array(n), phidd: new Float64Array(n) };
    for (let k = 0; k < n; k++) {
      const t = k * dt, [s, v, a] = prof.at(t);
      K.t[k] = t; K.r[k] = r; K.phi[k] = phi0 + s; K.phid[k] = v; K.phidd[k] = a;
    }
    return K;
  }
  function kinematicsExt(prof, r0, phi, dt, tail) {
    dt = dt || SLIP_DT; tail = tail || 0;
    const n = Math.ceil((prof.T + tail + dt / 2) / dt);
    const K = { t: new Float64Array(n), r: new Float64Array(n), rd: new Float64Array(n), rdd: new Float64Array(n),
      phi: new Float64Array(n), phid: new Float64Array(n), phidd: new Float64Array(n) };
    for (let k = 0; k < n; k++) {
      const t = k * dt, [s, v, a] = prof.at(t);
      K.t[k] = t; K.r[k] = r0 + s; K.rd[k] = v; K.rdd[k] = a; K.phi[k] = phi;
    }
    return K;
  }

  function simulateSlip(K, P, opt) {
    opt = opt || {};
    const g = P.g;
    const mu_s = opt.mu_s === undefined ? P.mu_s : opt.mu_s;
    const mu_k = opt.mu_k === undefined ? mu_s * P.mu_k_ratio : opt.mu_k;
    const n = K.t.length, dt = K.t[1] - K.t[0];
    const compliance = opt.compliance === undefined ? P.compliance === "On" : opt.compliance;
    let q = null, qd = null, qdd = null;
    if (compliance) {
      const ar = new Float64Array(n), at = new Float64Array(n);
      for (let k = 0; k < n; k++) {
        ar[k] = K.rdd[k] - K.r[k] * K.phid[k] * K.phid[k];
        at[k] = K.r[k] * K.phidd[k] + 2 * K.rd[k] * K.phid[k];
      }
      [q, qd, qdd] = sdofResponse(ar, at, dt, P.f_n, P.zeta);
    }
    const B = (k) => compliance
      ? [K.r[k] + q[0][k], q[1][k], K.rd[k] + qd[0][k], qd[1][k], K.rdd[k] + qdd[0][k], qdd[1][k]]
      : [K.r[k], 0, K.rd[k], 0, K.rdd[k], 0];
    const rot = (phi, x, y) => { const c = Math.cos(phi), s = Math.sin(phi); return [c * x - s * y, s * x + c * y]; };
    function blade(k, p) {
      const [b0, b1, bd0, bd1, bdd0, bdd1] = B(k);
      const c0 = b0 + p[0], c1 = b1 + p[1], w = K.phid[k], al = K.phidd[k];
      const V = rot(K.phi[k], bd0 - w * c1, bd1 + w * c0);
      const A = rot(K.phi[k], bdd0 + 2 * w * -bd1 + al * -c1 - w * w * c0, bdd1 + 2 * w * bd0 + al * c0 - w * w * c1);
      const X = rot(K.phi[k], c0, c1);
      return [X, V, A];
    }
    let p = opt.p0 ? [opt.p0[0], opt.p0[1]] : [0, 0];
    const pr = new Float64Array(n), pt = new Float64Array(n), Ah = new Float64Array(n);
    const sl = new Uint8Array(n);
    const pLost = P.r_pad / 2;
    let lost = false, stuck = true, Xw = null, Vw = null, onset = null;
    const fric = mu_k * g;
    for (let k = 0; k < n; k++) {
      const [X, V, A] = blade(k, p);
      const Am = Math.hypot(A[0], A[1]);
      Ah[k] = Am;
      if (stuck && Am > mu_s * g) {
        stuck = false;
        Xw = [X[0], X[1]]; Vw = [V[0], V[1]];
        onset = [A[0] / Am, A[1] / Am];
      }
      if (!stuck) {
        if (k === n - 1) break;
        const vr0 = Vw[0] - V[0], vr1 = Vw[1] - V[1], sp = Math.hypot(vr0, vr1);
        let aw, dref;
        if (sp < 1e-12) { aw = [fric * onset[0], fric * onset[1]]; dref = [-onset[0], -onset[1]]; }
        else { aw = [(-fric * vr0) / sp, (-fric * vr1) / sp]; dref = [vr0 / sp, vr1 / sp]; }
        Vw = [Vw[0] + aw[0] * dt, Vw[1] + aw[1] * dt];
        Xw = [Xw[0] + Vw[0] * dt, Xw[1] + Vw[1] * dt];
        const bn = B(k + 1);
        const loc = rot(-K.phi[k + 1], Xw[0], Xw[1]);
        p = [loc[0] - bn[0], loc[1] - bn[1]];
        const [, V1, A1] = blade(k + 1, p);
        const v1 = [Vw[0] - V1[0], Vw[1] - V1[1]];
        if (v1[0] * dref[0] + v1[1] * dref[1] <= 0 && Math.hypot(A1[0], A1[1]) <= mu_s * g) stuck = true;
      }
      pr[k] = p[0]; pt[k] = p[1]; sl[k] = stuck ? 0 : 1;
      if (Math.hypot(p[0], p[1]) > pLost) {
        lost = true;
        for (let m = k; m < n; m++) { pr[m] = p[0]; pt[m] = p[1]; sl[m] = 1; Ah[m] = Am; }
        stuck = true;
        break;
      }
    }
    let extra = 0;
    if (!stuck) {
      let vrel = [Vw[0], Vw[1]];
      while (extra < 200000) {
        const sp = Math.hypot(vrel[0], vrel[1]);
        if (sp < 1e-12) break;
        if (fric * dt >= sp) { Xw = [Xw[0] + (vrel[0] * (sp / fric)) / 2, Xw[1] + (vrel[1] * (sp / fric)) / 2]; break; }
        vrel = [vrel[0] - (fric * dt * vrel[0]) / sp, vrel[1] - (fric * dt * vrel[1]) / sp];
        Xw = [Xw[0] + vrel[0] * dt, Xw[1] + vrel[1] * dt];
        extra++;
      }
      const bn = B(n - 1), loc = rot(-K.phi[n - 1], Xw[0], Xw[1]);
      p = [loc[0] - bn[0], loc[1] - bn[1]];
      pr[n - 1] = p[0]; pt[n - 1] = p[1];
      lost = lost || Math.hypot(p[0], p[1]) > pLost;
    }
    const util = new Float64Array(n), utilSpin = new Float64Array(n);
    for (let k = 0; k < n; k++) {
      util[k] = Ah[k] / (mu_s * g);
      utilSpin[k] = (Ah[k] + (P.I_w * Math.abs(K.phidd[k])) / (P.m_w * P.r_pad)) / (mu_s * g);
    }
    return { t: K.t, pr, pt, A: Ah, util, utilSpin, sliding: sl, q, pEnd: p, lost, settleSteps: extra };
  }
  function moveRot(P, dphi, opt) {
    opt = opt || {};
    const [prof] = planRotate(P, dphi, opt.loaded === undefined ? true : opt.loaded, opt.r);
    const res = simulateSlip(kinematicsRot(prof, 0, opt.r === undefined ? P.r_ret : opt.r, SLIP_DT, opt.tail), P, opt);
    res.profile = prof;
    return res;
  }
  function moveExt(P, dr, opt) {
    opt = opt || {};
    const [prof] = planExtend(P, dr, opt.loaded === undefined ? true : opt.loaded);
    const res = simulateSlip(kinematicsExt(prof, opt.r0 === undefined ? P.r_ret : opt.r0, 0, SLIP_DT, opt.tail), P, opt);
    res.profile = prof;
    return res;
  }

  // ---------------------------------------------------------------- cluster tool (see cluster.py)
  class ClusterTool {
    constructor(P, physics) {
      this.P = P;
      this.physics = physics === undefined ? true : physics;
      this.t = 0;
      this.nb = P.robot === "Dual-arm" ? 2 : 1;
      this.blades = [null, null].slice(0, this.nb);
      this.z = [0, 0].slice(0, this.nb);
      this.r = [P.r_ret, P.r_ret].slice(0, this.nb);
      this.lls = []; this.pms = [];
      P.stations.forEach((s, i) => {
        if (s.kind === "LL") this.lls.push({ name: s.name, angle: s.angle, idx: i, lot: null, wafers: [], phase: "ready", t_ready: 0, valve_free: 0, isPM: false });
        else this.pms.push({ name: s.name, angle: s.angle, idx: i, wafer: null, state: "empty", t_done: 0, t_start: 0, reserved: null, valve_free: 0, busy: 0, isPM: true });
      });
      this.phi = this.lls[0].angle;
      this.rng = new Rng(Math.round(P.seed));
      const n = Math.round(P.n_wafers), cap = Math.round(P.ll_cap);
      this.wafers = []; this.lots = [];
      for (let k = 0; k < n; k += cap) {
        const ids = [];
        for (let i = k; i < Math.min(n, k + cap); i++) ids.push(i);
        this.lots.push(ids);
        for (const i of ids) this.wafers.push({ id: i, lot: this.lots.length - 1, ll: null, slot: i - k, stage: 0, W: [0, 0], p: [0, 0], t_start: null, t_end: null, init: false, ev: [], plog: [], pmlog: [] });
      }
      this.next_lot = 0;
      this.segments = []; this.events = []; this.places = []; this.picks = []; this.slips = [];
      this.pm_log = []; this.ll_log = []; this.valve_log = [];
      this.busy = 0; this.done = 0;
      this.actions = { rehome: 0, replace_pad: null, reteach: {} };
      this.alarm = null;
      this.slipCache = new Map();
      for (const ll of this.lls) this.loadLot(ll, 0);
      for (const w of this.wafers) if (w.ll !== null) this.addEvent(0, w.id, ["LL", w.ll, w.slot]);
    }
    addEvent(t, wid, loc) {
      this.events.push([t, wid, loc]);
      const ev = this.wafers[wid].ev;
      ev.push([t, loc]);
      for (let i = ev.length - 1; i > 0 && ev[i][0] < ev[i - 1][0]; i--) { const x = ev[i]; ev[i] = ev[i - 1]; ev[i - 1] = x; }
    }
    loadLot(ll, t) {
      if (this.next_lot >= this.lots.length) { ll.lot = null; ll.wafers = []; return; }
      const ids = this.lots[this.next_lot++];
      ll.lot = ids; ll.wafers = ids.slice();
      for (const i of ids) {
        this.wafers[i].ll = ll.idx;
        if (t > 0) this.addEvent(t, i, ["LL", ll.idx, this.wafers[i].slot]);
      }
    }
    llOf(idx) { return this.lls.find((l) => l.idx === idx); }
    newWaferLL(t) {
      let best = null;
      for (const ll of this.lls) {
        if (ll.phase === "ready" && ll.t_ready <= t + 1e-9 && ll.wafers.some((i) => this.wafers[i].stage === 0 && this.wafers[i].t_start === null)) {
          if (best === null || ll.lot[0] < best.lot[0]) best = ll;
        }
      }
      return best;
    }
    nextNew(ll) { return ll.wafers.find((i) => this.wafers[i].stage === 0 && this.wafers[i].t_start === null); }
    get serial() { return this.P.flow === "Serial"; }
    lastStage() { return this.serial ? 3 : 1; }
    procTime(pm) { return this.P["t_proc" + pm.name.slice(-1)]; }
    pmFree(pm) { return pm.state === "empty" && pm.reserved === null; }
    // PMs in the order a wafer from load lock ll fills them: nearest in rotation first; at a tie, the side away from
    // the other load lock (LL-A: PM1, PM2, PM3; LL-B: PM3, PM2, PM1). Same rule as cluster.py pm_order.
    pmOrder(ll) {
      if (!ll) return this.pms.slice();
      const o = this.lls.find((l) => l !== ll);
      const side = o ? (wrap(o.angle - ll.angle) < 0 ? -1 : 1) : 1;
      const key = (pm) => { const d = wrap(pm.angle - ll.angle); return [Math.round(Math.abs(d) * 1e9) / 1e9, (d < 0 ? -1 : 1) !== side ? 0 : 1, pm.idx]; };
      return this.pms.slice().sort((a, b) => { const ka = key(a), kb = key(b); for (let i = 0; i < 3; i++) if (ka[i] !== kb[i]) return ka[i] - kb[i]; return 0; });
    }
    firstStageFree(ll = null) { const c = this.serial ? this.pms.slice(0, 1) : this.pmOrder(ll); return c.find((pm) => this.pmFree(pm)) || null; }
    nextDestOk(w) { const s = w.stage + 1; return s >= this.lastStage() ? true : this.pmFree(this.pms[s]); }

    // faults
    muNow(t) {
      const P = this.P;
      const worn = P.f_mu_drop > 0 && t >= P.f_mu_drop_start;
      const rp = this.actions.replace_pad;
      if (worn && (rp === null || rp < P.f_mu_drop_start || t < rp)) return Math.max(0.01, P.mu_s - P.f_mu_drop);
      return P.mu_s;
    }
    drift(t) {
      const rh = this.actions.rehome, t0 = Math.max(this.P.f_drift_start, rh <= t ? rh : -1e30);
      return this.P.f_drift * Math.max(0, t - t0);
    }
    teachErr(name, t) {
      const P = this.P;
      if (name !== "PM2" || t < Math.min(P.f_teach_dr_start, P.f_teach_dt_start)) return [0, 0];
      const rt = this.actions.reteach[name];
      if (rt !== undefined && rt !== null && t >= rt) return [0, 0];
      return [t >= P.f_teach_dr_start ? P.f_teach_dr : 0, t >= P.f_teach_dt_start ? P.f_teach_dt : 0];
    }

    // motion primitives
    seg(kind, T, extra) {
      const s = Object.assign({ kind, t0: this.t, T, phi: this.phi, r: this.r.slice(), z: this.z.slice(), blades: this.blades.slice() }, extra);
      this.segments.push(s);
      return s;
    }
    loadedBlades() { const o = []; for (let b = 0; b < this.nb; b++) if (this.blades[b] !== null) o.push(b); return o; }
    rotateTo(target, note) {
      let d = wrap(target - this.phi);
      if (Math.abs(d) < 1e-9) return;
      if (Math.abs(Math.abs(d) - PI) < 1e-9) d = PI;
      const loaded = this.loadedBlades().length > 0;
      const [prof, peak] = planRotate(this.P, d, loaded);
      this.seg("rot", prof.T, { d, prof, peak, note });
      if (this.physics && loaded) this.slip("rot", d, prof, this.loadedBlades().map((b) => this.blades[b]));
      this.phi += d; this.t += prof.T; this.busy += prof.T;
    }
    slip(kind, d, prof, wids) {
      const mu = this.muNow(this.t);
      const key = kind + "|" + d.toFixed(9) + "|" + mu.toFixed(9) + "|" + prof.T.toFixed(9) + "|" + this.P.compliance;
      let c = this.slipCache.get(key);
      if (!c) {
        const K = kind === "rot" ? kinematicsRot(prof, 0, this.P.r_ret) : kinematicsExt(prof, d > 0 ? this.P.r_ret : this.P.r_st, 0);
        const res = simulateSlip(K, this.P, { mu_s: mu });
        let um = 0, pm = 0;
        for (let k = 0; k < res.util.length; k++) { um = Math.max(um, res.util[k]); pm = Math.max(pm, Math.hypot(res.pr[k], res.pt[k])); }
        c = { dp: res.pEnd.slice(), umax: um, pmax: pm, lost: res.lost };
        this.slipCache.set(key, c);
      }
      if (c.lost && this.alarm === null) this.alarm = { t: this.t, text: "wafer off the pads during " + (kind === "rot" ? "rotation" : "extension") + " (mu = " + mu.toFixed(2) + "); robot stopped", wafers: wids.slice() };
      for (const wid of wids) {
        const w = this.wafers[wid];
        w.p = [w.p[0] + c.dp[0], w.p[1] + c.dp[1]];
        w.plog.push([this.t + prof.T, w.p.slice(), "blade"]);
        if (Math.hypot(c.dp[0], c.dp[1]) > 1e-6 || c.pmax > 1e-6) this.slips.push({ t: this.t, wafer: wid, move: kind, d, dp: c.dp.slice(), pmax: c.pmax, util: c.umax, mu });
      }
    }
    waitUntil(t1, why) { if (t1 > this.t + 1e-9) { this.seg("wait", t1 - this.t, { why }); this.t = t1; } }
    present(st, blade) { this.rotateTo(st.angle - blade * PI, st.name); }

    handoff(st, kind, blade, isPM, wid) {
      const P = this.P, stroke = P.r_st - P.r_ret, name = st.name;
      const [ext] = planExtend(P, stroke, kind === "put");
      const teach = this.teachErr(name, this.t), dphi = this.drift(this.t);
      let awc = null, corr = [0, 0];
      if (this.physics && kind === "put") {
        this.slip("ext", stroke, ext, [wid]);
        if (isPM && P.awc === "On") { awc = this.awcMeasure(ext, this.wafers[wid].p, dphi); corr = [-awc[0], -awc[1]]; }
      }
      this.seg("ext", ext.T, { blade, d: stroke, prof: ext, wafer: kind === "put" ? wid : null, station: name });
      this.t += ext.T; this.busy += ext.T; this.r[blade] = P.r_st;
      const zp = planZ(P, P.z_stroke), dz = kind === "get" ? P.z_stroke : -P.z_stroke;
      this.seg("z", zp.T, { blade, d: dz, prof: zp, station: name, wafer: wid });
      this.t += zp.T; this.busy += zp.T; this.z[blade] += dz;
      const bp = [teach[0] + corr[0], teach[1] + P.r_st * dphi + corr[1]];
      const w = this.wafers[wid];
      if (kind === "get") {
        if (this.physics) {
          if (!w.init) {
            w.init = true;
            const s = this.t >= P.f_offcenter_start ? P.f_offcenter : 0;
            if (s > 0) { const a = s * this.rng.normal(), b = s * this.rng.normal(); w.W = [a, b]; }
          }
          w.p = [w.W[0] - bp[0], w.W[1] - bp[1]];
          w.plog.push([this.t, w.p.slice(), "blade"]);
          this.picks.push({ t: this.t, wafer: wid, station: name, p: w.p.slice() });
        }
        this.blades[blade] = wid;
        this.addEvent(this.t, wid, ["blade", blade]);
      } else {
        if (this.physics) {
          w.W = [bp[0] + w.p[0], bp[1] + w.p[1]];
          w.plog.push([this.t, w.W.slice(), "station"]);
          this.places.push({ t: this.t, wafer: wid, station: name, is_pm: isPM, err: w.W.slice(), p: w.p.slice(), awc: awc ? awc.slice() : null, drift: dphi, teach: teach.slice(), mu: this.muNow(this.t) });
          w.p = [0, 0];
        }
        this.blades[blade] = null;
        this.addEvent(this.t, wid, isPM ? ["PM", st.idx] : ["LL", w.ll, w.slot]);
      }
      const [ret] = planExtend(P, -stroke, kind === "get");
      if (this.physics && kind === "get") this.slip("ext", -stroke, ret, [wid]);
      this.seg("ext", ret.T, { blade, d: -stroke, prof: ret, wafer: kind === "get" ? wid : null, station: name });
      this.t += ret.T; this.busy += ret.T; this.r[blade] = P.r_ret;
    }

    awcMeasure(ext, p, dphi) {
      const P = this.P, R = P.R_w, rs = P.r_sens, s = P.s_sens, tau = P.tau_s, r0 = P.r_ret;
      const yc = p[1] + rs * dphi;
      const ex = [], ey = [];
      for (const sj of [s, -s]) {
        const dy = sj - yc;
        if (Math.abs(dy) >= R) continue;
        const h = Math.sqrt(R * R - dy * dy), edges = [];
        for (const target of [rs - h - p[0], rs + h - p[0]]) {
          const te = timeAt(ext, target - r0);
          const lat = tau + P.jit_s * this.rng.normal();
          const se = ext.at(te + lat)[0], vc = ext.at(te + tau)[1];
          edges.push(r0 + se - vc * tau);
        }
        const [rin, rout] = edges;
        ex.push(rs - 0.5 * (rin + rout));
        const hm = 0.5 * (rout - rin), root2 = Math.sqrt(Math.max(R * R - hm * hm, 0));
        ey.push(sj > 0 ? sj - root2 : sj + root2);
      }
      const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
      return [mean(ex), mean(ey)];
    }

    visit(st, ops, isPM) {
      const P = this.P, tVis = this.t;
      let need = tVis;
      if (isPM && ops[0][0] === "get" && st.state === "proc") need = Math.max(need, st.t_done);
      const openStart = Math.max(need, st.valve_free);
      this.present(st, ops[0][1]);
      this.waitUntil(openStart + P.t_valve, need > tVis + 1e-9 ? "PM" : "valve");
      ops.forEach(([kind, blade], i) => {
        if (i > 0 && blade !== ops[i - 1][1]) this.present(st, blade);
        const wid = kind === "get" ? (isPM ? st.wafer : this.nextNew(st)) : this.blades[blade];
        this.handoff(st, kind, blade, isPM, wid);
        const w = this.wafers[wid];
        if (isPM && kind === "get") { st.wafer = null; st.state = "empty"; w.stage += 1; }
        else if (isPM) { st.wafer = wid; st.state = "loaded"; st.reserved = null; }
        else if (kind === "get") w.t_start = this.t;
        else { w.t_end = this.t; w.stage = DONE; this.done += 1; }
      });
      const tClose = this.t + P.t_valve;
      st.valve_free = tClose;
      this.valve_log.push([st.idx, openStart, tClose, P.t_valve]);
      if (isPM && st.state === "loaded") {
        const T = this.procTime(st);
        st.state = "proc"; st.t_start = tClose; st.t_done = tClose + T; st.busy += T;
        this.pm_log.push([st.idx, st.wafer, tClose, tClose + T]);
        this.wafers[st.wafer].pmlog.push([st.idx, tClose, tClose + T]);
      }
      if (!isPM && st.lot !== null && st.lot.every((i) => this.wafers[i].stage === DONE)) {
        const tr = tClose + P.t_vent + P.t_door_open + P.t_atm + P.t_door_close + P.t_pump;   // vent, EFEM door, exchange, door, pump
        this.ll_log.push([st.idx, tClose, tr]);
        st.phase = "cycling"; st.t_ready = tr; st.t_cycle = tClose;
        this.loadLot(st, tr);
      }
    }

    update() {
      for (const pm of this.pms) if (pm.state === "proc" && pm.t_done <= this.t + 1e-9) pm.state = "done";
      for (const ll of this.lls) if (ll.phase === "cycling" && ll.t_ready <= this.t + 1e-9) ll.phase = ll.lot !== null ? "ready" : "empty";
    }
    finished() { return this.done >= this.wafers.length || this.alarm !== null; }
    step() {
      if (this.finished()) return false;
      this.update();
      if (this.nb === 1) this.stepSingle(); else this.stepDual();
      this.update();
      return true;
    }
    heldDest(wid) {
      const w = this.wafers[wid];
      if (w.stage >= this.lastStage()) return ["LL", this.llOf(w.ll)];
      if (this.serial) return ["PM", this.pms[w.stage]];
      return ["PM", this.pms.find((pm) => pm.reserved === wid) || null];
    }
    unloadCandidates(includeRunning) {
      const states = includeRunning ? ["proc", "done"] : ["done"];
      const c = this.pms.filter((pm) => states.includes(pm.state) && this.nextDestOk(this.wafers[pm.wafer]));
      c.sort((a, b) => {
        const ka = this.serial ? -this.wafers[a.wafer].stage : 0, kb = this.serial ? -this.wafers[b.wafer].stage : 0;
        return ka !== kb ? ka - kb : a.t_done - b.t_done;
      });
      return c;
    }
    getFromPM(pm, blade) {
      const w = this.wafers[pm.wafer];
      if (this.serial && w.stage + 1 < this.lastStage()) this.pms[w.stage + 1].reserved = w.id;
      this.visit(pm, [["get", blade]], true);
    }
    stepSingle() {
      const wid = this.blades[0];
      if (wid !== null) { const [k, st] = this.heldDest(wid); this.visit(st, [["put", 0]], k === "PM"); return; }
      const c = this.unloadCandidates(false);
      if (c.length) { this.getFromPM(c[0], 0); return; }
      const ll = this.newWaferLL(this.t), pm = this.firstStageFree(ll);
      if (ll !== null && pm !== null) { pm.reserved = this.nextNew(ll); this.visit(ll, [["get", 0]], false); return; }
      this.idle();
    }
    stepDual() {
      const held = [0, 1].filter((b) => this.blades[b] !== null);
      if (held.length) {
        const b = held[0], wid = this.blades[b];
        const [k, st] = this.heldDest(wid);
        if (k === "LL") {
          const ops = [["put", b]];
          if (this.newWaferLL(this.t) === st) ops.push(["get", b]);
          this.visit(st, ops, false);
          return;
        }
        let pm = st;
        if (pm === null) {
          const src = this.wafers[wid].ll;
          const empty = this.pmOrder(src !== null && src !== undefined ? this.llOf(src) : null).filter((p) => p.state === "empty" && (p.reserved === null || p.reserved === wid));
          if (empty.length) pm = empty[0];
          else {
            const busy = this.pms.filter((p) => p.state === "proc" || p.state === "done");
            pm = busy.reduce((a, x) => (x.t_done < a.t_done ? x : a), busy[0]);
          }
        }
        pm.reserved = wid;
        if (pm.state === "empty") this.visit(pm, [["put", b]], true);
        else this.visit(pm, [["get", 1 - b], ["put", b]], true);
        return;
      }
      const ll = this.newWaferLL(this.t);
      if (ll !== null) { this.visit(ll, [["get", 0]], false); return; }
      const c = this.unloadCandidates(true);
      if (c.length) { this.getFromPM(c[0], 0); return; }
      this.idle();
    }
    idle() {
      let cand = this.pms.filter((pm) => pm.state === "proc").map((pm) => [pm.t_done, pm]);
      cand = cand.concat(this.lls.filter((ll) => ll.phase === "cycling").map((ll) => [ll.t_ready, ll]));
      cand = cand.filter(([tt]) => tt > this.t + 1e-9);
      if (!cand.length) throw new Error("deadlock at t = " + this.t.toFixed(2) + " s");
      let best = cand[0];
      for (const c of cand) if (c[0] < best[0]) best = c;
      const [t1, st] = best;
      if (this.P.prepos === "On" && this.pms.includes(st)) {
        let blade = this.nb === 2 && this.blades[0] !== null ? 1 : 0;
        if (this.nb === 2 && this.blades[0] === null && this.blades[1] === null) blade = 0;
        this.present(st, blade);
      }
      this.waitUntil(t1, "idle");
    }
    run(tMax) {
      tMax = tMax === undefined ? 1e7 : tMax;
      let guard = 0;
      while (this.t < tMax && this.step()) if (++guard > 200000) throw new Error("step limit");
      return this;
    }
    waits() { const o = {}; for (const s of this.segments) if (s.kind === "wait") o[s.why] = (o[s.why] || 0) + s.T; return o; }
    metrics() {
      const ends = this.wafers.filter((w) => w.t_end !== null).map((w) => w.t_end).sort((a, b) => a - b);
      const n = ends.length;
      const k0 = n > 2 ? Math.min(Math.max(1, Math.floor(n / 10)), n - 2) : 0;
      const wph = n > 2 && ends[n - 1] > ends[k0] ? (3600 * (n - 1 - k0)) / (ends[n - 1] - ends[k0]) : NaN;
      const T = n ? ends[n - 1] : this.t;
      const pmUtil = this.pms.map((pm) => pm.busy / T);
      return { wph, makespan: T, n, robot_util: this.busy / T, pm_util: pmUtil, pm_util_mean: pmUtil.reduce((a, b) => a + b, 0) / pmUtil.length, wph_overall: (3600 * n) / T, waits: this.waits() };
    }

    // ---- animation helpers
    segAt(t) {
      const S = this.segments;
      let lo = 0, hi = S.length - 1;
      if (hi < 0 || t < S[0].t0) return -1;
      while (lo < hi) { const m = (lo + hi + 1) >> 1; if (S[m].t0 <= t) lo = m; else hi = m - 1; }
      return lo;
    }
    /** Robot pose at time t: phi, r[], z[], wafer acceleration magnitude, loaded flag. */
    poseAt(t) {
      const i = this.segAt(t);
      const P = this.P;
      if (i < 0) return { phi: this.lls[0].angle, r: [P.r_ret, P.r_ret].slice(0, this.nb), z: [0, 0].slice(0, this.nb), acc: 0, loaded: false, seg: null };
      const s = this.segments[i], tau = t - s.t0;
      const pose = { phi: s.phi, r: s.r.slice(), z: s.z.slice(), acc: 0, loaded: s.blades.some((b) => b !== null), seg: s, vel: 0 };
      if (tau > s.T && i === this.segments.length - 1) {
        // after the last segment: final state
        if (s.kind === "rot") pose.phi = s.phi + s.d;
        if (s.kind === "ext") pose.r[s.blade] += s.d;
        if (s.kind === "z") pose.z[s.blade] += s.d;
        return pose;
      }
      if (s.kind === "rot") {
        const [q, w, a] = s.prof.at(tau);
        pose.phi = s.phi + q; pose.vel = w;
        if (pose.loaded) pose.acc = Math.hypot(P.r_ret * a, P.r_ret * w * w);
      } else if (s.kind === "ext") {
        const [q, v, a] = s.prof.at(tau);
        pose.r[s.blade] += q; pose.vel = v;
        if (s.wafer !== null && s.wafer !== undefined) pose.acc = Math.abs(a);
      } else if (s.kind === "z") {
        pose.z[s.blade] += s.prof.at(tau)[0];
      }
      return pose;
    }
    /** Location of wafer wid at time t: ["LL", ll, slot] | ["PM", idx] | ["blade", b] */
    waferLoc(wid, t) {
      const ev = this.wafers[wid].ev;
      let loc = null;
      for (const e of ev) { if (e[0] <= t + 1e-12) loc = e[1]; else break; }
      return loc;
    }
  }

  function timeAt(prof, sTarget) {
    let lo = 0, hi = prof.T;
    for (let i = 0; i < 60; i++) { const m = 0.5 * (lo + hi); if (prof.at(m)[0] < sTarget) lo = m; else hi = m; }
    return 0.5 * (lo + hi);
  }

  const api = { load, derive, Rng, fk, ik, ikPolar, ikWafer, fkWafer, stationError, Profile, doubleS, trapezoid, makeProfile, wrap,
    planRotate, planExtend, planZ, waferAccelRot, aSafe, simulateSlip, kinematicsRot, kinematicsExt, sdofResponse,
    moveRot, moveExt, ClusterTool, SLIP_DT };
  root.WaferSim = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
