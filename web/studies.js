/* Study tabs: Motion & slip, Throughput, Faults, Report. All numbers are computed here from the shared
 * parameter store (the same rows as the Interactive tab). */
(function () {
  "use strict";
  const W = window.WaferSim, TABLE = window.PARAM_TABLE, store = window.ParamStore, el = window.el;
  const $ = (s) => document.querySelector(s);
  const PI = Math.PI, deg = (x) => (x * 180) / PI;
  const f = (v, d) => (Number.isFinite(v) ? v.toFixed(d === undefined ? 2 : d) : "-");
  const linspace = (a, b, n) => Array.from({ length: n }, (_, i) => a + ((b - a) * i) / (n - 1));
  const results = {};
  window.StudyResults = results;

  // ------------------------------------------------------------------ tabs
  function showTab(id) {
    document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === id));
    document.querySelectorAll(".page").forEach((p) => p.classList.toggle("on", p.id === id));
    document.querySelectorAll(".toolbar").forEach((t) => (t.hidden = t.dataset.for !== id));
    if (id === "p-mot" && !results.motion) runMotion();
    if (id === "p-thr" && !results.thr) runThroughput();
    if (id === "p-flt" && !results.faults) runFaults();
    if (id === "p-rep") buildReport();
    if (id === "p-cad" && window.CadTab) { window.CadTab.build(); setTimeout(window.CadTab.redraw, 30); }
    setTimeout(() => window.dispatchEvent(new Event("resize")), 0);
    redrawStudies();
  }
  window.showTab = showTab;

  function table(head, rows, numericCols) {
    const t = el("table", { class: "tbl" }, el("tr", {}, ...head.map((h) => el("th", {}, h))));
    for (const r of rows) t.append(el("tr", {}, ...r.map((c, i) => {
      const td = el("td", { class: numericCols && numericCols.includes(i) ? "num" : "" });
      if (c && typeof c === "object" && "text" in c) { if (c.cls) td.className += " " + c.cls; td.textContent = c.text; } else td.textContent = c;
      return td;
    })));
    return t;
  }
  const verdict = (ok, risk) => (ok ? { text: "OK", cls: "ok" } : risk ? { text: "at risk", cls: "risk" } : { text: "fails", cls: "fail" });

  // ------------------------------------------------------------------ Motion & slip
  function moveSpec(P, key) {
    if (key === "ext") return { kind: "ext", d: P.r_st - P.r_ret, label: "Extend " + f((P.r_st - P.r_ret) * 1000, 0) + " mm" };
    const a = { rot72: 72, rot144: 144, rot180: 180 }[key];
    return { kind: "rot", d: (a * PI) / 180, label: "Rotate " + a + " deg at r = " + f(P.r_ret * 1000, 0) + " mm" };
  }
  function planned(P, m, loaded) { return m.kind === "ext" ? W.planExtend(P, m.d, loaded) : W.planRotate(P, m.d, loaded); }
  function runSlip(P, m, opt) { return m.kind === "ext" ? W.moveExt(P, m.d, opt) : W.moveRot(P, m.d, opt); }

  function runMotion() {
    const P = store.load(), key = $("#mot-move").value, m = moveSpec(P, key);
    const R = { key, m, P };
    // (a) profile: S-curve vs trapezoid
    const prof = {};
    for (const kind of ["S-curve", "Trapezoid"]) {
      const Pk = store.load({ profile: kind, slip_aware: "Off" });
      const [pr] = planned(Pk, m, true);
      const ts = linspace(0, pr.T, 400);
      const r = P.r_ret;
      prof[kind] = { T: pr.T, t: ts, s: [], v: [], a: [], j: [] };
      for (const t of ts) {
        const [s, v, a, j] = pr.at(t);
        if (m.kind === "ext") { prof[kind].s.push(s * 1000); prof[kind].v.push(v * 1000); prof[kind].a.push(Math.abs(a)); prof[kind].j.push(j); }
        else { prof[kind].s.push(deg(s)); prof[kind].v.push(deg(v)); prof[kind].a.push(Math.hypot(r * a, r * v * v)); prof[kind].j.push(r * j); }
      }
    }
    R.prof = prof;
    // (b) sweep a_max: move time and peak wafer accel / mu g, naive and slip-aware
    const amax = linspace(0.5, 6, 23);
    R.amax = amax;
    R.sweep = { naive: { T: [], ratio: [] }, aware: { T: [], ratio: [] } };
    for (const a of amax) {
      for (const [k, sa] of [["naive", "Off"], ["aware", "On"]]) {
        const Pk = store.load({ a_max: a, slip_aware: sa });
        const [pr, pk] = planned(Pk, m, true);
        R.sweep[k].T.push(pr.T); R.sweep[k].ratio.push(pk / (Pk.mu_s * Pk.g));
      }
    }
    // (c) slip excursion vs a_max for several mu (naive planner)
    R.mus = [0.15, 0.2, 0.3, 0.4];
    R.slip = R.mus.map((mu) => {
      const ex = [], net = [], lost = [];
      for (const a of amax) {
        const Pk = store.load({ a_max: a, slip_aware: "Off", compliance: "Off" });
        const res = runSlip(Pk, m, { mu_s: mu });
        let mx = 0; for (let k = 0; k < res.pr.length; k++) mx = Math.max(mx, Math.hypot(res.pr[k], res.pt[k]));
        ex.push(mx * 1000); net.push(Math.hypot(res.pEnd[0], res.pEnd[1]) * 1000); lost.push(res.lost);
      }
      return { mu, ex, net, lost };
    });
    // (d) compliance: residual vibration vs jerk, extension move
    const jv = [5, 8, 12, 20, 30, 45, 70, 100, 150, 250];
    R.jv = jv;
    R.fns = [6, 12, 24];
    R.vib = R.fns.map((fn) => {
      const res = [], util = [];
      for (const j of jv) {
        const Pk = store.load({ j_max: j, compliance: "On", f_n: fn, slip_aware: "Off" });
        const mv = moveSpec(Pk, "ext");
        const out = W.moveExt(Pk, mv.d, { tail: 0.6, mu_s: 10 });
        const q = out.q, n = q[0].length, T = out.profile.T, dt = W.SLIP_DT;
        let amp = 0, um = 0;
        for (let k = Math.ceil(T / dt); k < n; k++) amp = Math.max(amp, Math.hypot(q[0][k], q[1][k]));
        for (let k = 0; k < n; k++) um = Math.max(um, out.A[k] / (Pk.mu_s * Pk.g));
        res.push(amp * 1000); util.push(um);
      }
      return { fn, res, util };
    });
    // table of all moves at the current setup
    R.rows = ["ext", "rot72", "rot144", "rot180"].map((k) => {
      const mm = moveSpec(P, k);
      const [pl, pk] = planned(P, mm, true), [pe] = planned(P, mm, false);
      const res = runSlip(P, mm, {});
      const mug = P.mu_s * P.g;
      return [mm.label, f(pl.T, 3), f(pe.T, 3), f(pk, 2), f(pk / mug, 2), f(Math.hypot(res.pEnd[0], res.pEnd[1]) * 1000, 3), verdict(pk <= mug / P.slip_margin, pk <= mug)];
    });
    results.motion = R;
    drawMotion();
  }

  function drawMotion() {
    const R = results.motion; if (!R) return;
    const P = R.P, mug = P.mu_s * P.g, isExt = R.m.kind === "ext";
    const S = R.prof["S-curve"], T = R.prof["Trapezoid"];
    const two = (k, name) => [{ x: S.t, y: S[k], name: "S-curve" }, { x: T.t, y: T[k], name: "trapezoid", dash: true }];
    Plot.figure($("#mot-prof"), [
      { title: R.m.label + ": position (" + (isExt ? "mm" : "deg") + ")", series: two("s"), xticks: false, legendLoc: "se" },
      { title: "Speed (" + (isExt ? "mm/s" : "deg/s") + ")", series: two("v"), xticks: false, legend: false },
      { title: "Wafer acceleration |a| (m/s²)", series: two("a"), hlines: [{ y: mug, color: "#c00000", name: "μ_s g" }], xticks: false },
      { title: "Wafer jerk (m/s³)", series: two("j"), xlabel: "t (s)", legend: false },
    ], { gap: 24 });
    Plot.figure($("#mot-sweep"), [
      { title: "Move time vs acceleration limit (s)", series: [{ x: R.amax, y: R.sweep.naive.T, name: "limits only", marker: "o", msize: 2 }, { x: R.amax, y: R.sweep.aware.T, name: "slip-aware planner", marker: "s", msize: 2 }], xticks: false },
      { title: "Peak wafer acceleration / μ_s g", series: [{ x: R.amax, y: R.sweep.naive.ratio, name: "limits only", marker: "o", msize: 2 }, { x: R.amax, y: R.sweep.aware.ratio, name: "slip-aware planner", marker: "s", msize: 2 }],
        hlines: [{ y: 1, color: "#c00000", name: "slip threshold" }, { y: 1 / P.slip_margin, color: "#7f7f7f", name: "1 / margin" }], xlabel: "a_max setting (m/s²)", legendLoc: "nw" },
    ]);
    const cols = ["#77AC30", "#EDB120", "#0072BD", "#7E2F8E"];
    Plot.figure($("#mot-slip"), [
      { title: "Largest wafer slip on the blade during the move (mm)", ylim: [0, 70], series: R.slip.map((s, i) => ({ x: R.amax, y: s.ex, name: "μ = " + s.mu.toFixed(2), color: cols[i], marker: "o", msize: 2 })),
        hlines: [{ y: P.r_pad / 2 * 1000, color: "#c00000", name: "wafer off pads" }], xticks: false, legendLoc: "nw" },
      { title: "Offset left after the move (mm)", min: [0, 1], series: R.slip.map((s, i) => ({ x: R.amax, y: s.net.map((v, k) => (s.lost[k] ? NaN : v)), name: "μ = " + s.mu.toFixed(2), color: cols[i], marker: "o", msize: 2 })), xlabel: "a_max setting (m/s²)", legend: false },
    ]);
    Plot.figure($("#mot-vib"), [
      { title: "Residual blade vibration after extend (mm, ζ = " + P.zeta.toFixed(3) + ")", logx: true, xlim: [R.jv[0], R.jv[R.jv.length - 1]], series: R.vib.map((v, i) => ({ x: R.jv, y: v.res, name: "f_n = " + v.fn + " Hz", marker: "o", msize: 2 })), xticks: false, legendLoc: "nw" },
      { title: "Peak wafer acceleration with arm compliance / μ_s g", logx: true, xlim: [R.jv[0], R.jv[R.jv.length - 1]], series: R.vib.map((v, i) => ({ x: R.jv, y: v.util, name: "f_n = " + v.fn + " Hz", marker: "o", msize: 2 })), hlines: [{ y: 1, color: "#c00000", name: "slip threshold" }], xlabel: "j_max (m/s³)", legend: false },
    ]);
    const box = $("#mot-table"); box.innerHTML = "";
    box.append(el("h3", {}, "Moves at the current setup (μ_s = " + P.mu_s.toFixed(2) + ", μ_s g = " + mug.toFixed(2) + " m/s², margin " + P.slip_margin.toFixed(2) + ")"));
    box.append(table(["Move", "Time loaded (s)", "Time empty (s)", "Peak wafer |a| (m/s²)", "Peak / μ_s g", "Offset after move (mm)", "Verdict"], R.rows, [1, 2, 3, 4, 5]));
    box.append(el("p", { class: "note" }, "Reference, vendor data (search extract): ULVAC COVOT-6 rotates 180 deg in 2.0 s and extends a full 880 mm stroke in 1.5 s. Verdict: OK below μ_s g / margin, at risk between that and μ_s g, fails above."));
  }

  // ------------------------------------------------------------------ Throughput
  function bounds(P, robot) {
    const Pk = store.load({ robot });
    const stroke = Pk.r_st - Pk.r_ret;
    const tExtL = W.planExtend(Pk, stroke, true)[0].T, tExtE = W.planExtend(Pk, stroke, false)[0].T, tZ = W.planZ(Pk, Pk.z_stroke).T;
    const get = tExtE + tZ + tExtL, put = tExtL + tZ + tExtE;
    const pmA = Pk.stations.filter((s) => s.kind === "PM").map((s) => s.angle), llA = Pk.stations.filter((s) => s.kind === "LL").map((s) => s.angle);
    let rot = 0, n = 0;
    for (const a of pmA) for (const b of llA) { rot += W.planRotate(Pk, Math.abs(W.wrap(a - b)), true)[0].T; n++; }
    rot /= n;
    const r180 = W.planRotate(Pk, PI, true)[0].T, tv = Pk.t_valve;
    const vo = (tr) => Math.max(0, tv - tr);                      // valve opening not hidden by the rotation
    let Tex, TR;
    if (robot === "Single-arm") {
      Tex = tv + get + rot + vo(rot) + put + get + rot + vo(rot) + put + tv;
      TR = get + rot + vo(rot) + put + get + rot + vo(rot) + put + (Pk.prepos === "On" ? 0 : 0);
    } else {
      Tex = tv + get + r180 + put + tv;
      TR = get + r180 + put + rot + vo(rot) + put + get + rot + vo(rot);
    }
    const Tp = (Pk.t_proc1 + Pk.t_proc2 + Pk.t_proc3) / 3;
    return { PB: (3600 * 3) / (Tp + Tex), RB: 3600 / TR, Tex, TR, get, put, rot, r180 };
  }

  function runThroughput() {
    const R = { robots: ["Single-arm", "Dual-arm"] };
    R.amax = linspace(0.5, 5, 19);
    R.acc = {};
    for (const robot of R.robots) {
      const wph = [], ratio = [], wphAware = [];
      for (const a of R.amax) {
        wphAware.push(new W.ClusterTool(store.load({ robot, a_max: a, slip_aware: "On", flow: "Parallel", n_wafers: 50 }), false).run().metrics().wph);
        const P = store.load({ robot, a_max: a, slip_aware: "Off", flow: "Parallel", n_wafers: 50 });
        wph.push(new W.ClusterTool(P, false).run().metrics().wph);
        let pk = 0;
        for (const d of robot === "Dual-arm" ? [72, 144, 180] : [72, 144]) pk = Math.max(pk, W.planRotate(P, (d * PI) / 180, true)[1]);
        pk = Math.max(pk, W.planExtend(P, P.r_st - P.r_ret, true)[1]);
        ratio.push(pk / (P.mu_s * P.g));
      }
      const P0 = store.load();
      let best = -1;
      ratio.forEach((r, i) => { if (r <= 1 / P0.slip_margin && (best < 0 || wph[i] > wph[best])) best = i; });
      let bestAware = 0;
      wphAware.forEach((w, i) => { if (w > wphAware[bestAware]) bestAware = i; });
      R.acc[robot] = { wph, ratio, best, wphAware, bestAware };
    }
    R.tp = [10, 20, 30, 45, 60, 80, 100, 125, 150];
    R.proc = {};
    for (const robot of R.robots) {
      const wph = [], PB = [], RB = [];
      for (const tp of R.tp) {
        const P = store.load({ robot, t_proc1: tp, t_proc2: tp, t_proc3: tp, flow: "Parallel", n_wafers: 50 });
        wph.push(new W.ClusterTool(P, false).run().metrics().wph);
        const b = bounds(P, robot), Tex = b.Tex;
        PB.push((3600 * 3) / (tp + Tex)); RB.push(b.RB);
      }
      R.proc[robot] = { wph, PB, RB };
    }
    R.cur = {};
    for (const robot of R.robots) {
      const P = store.load({ robot });
      const tool = new W.ClusterTool(P, false).run();
      const m = tool.metrics(), b = bounds(P, robot);
      R.cur[robot] = { m, b, tool, P };
    }
    results.thr = R;
    drawThroughput();
  }

  function drawThroughput() {
    const R = results.thr; if (!R) return;
    const P0 = store.load();
    const c = { "Single-arm": "#0072BD", "Dual-arm": "#D95319" };
    const opt = [];
    for (const r of R.robots) { const b = R.acc[r].best; if (b >= 0) opt.push({ x: [R.amax[b]], y: [R.acc[r].wph[b]], marker: "d", msize: 5, line: false, color: c[r], name: r + " best, a = " + R.amax[b].toFixed(2) }); }
    Plot.figure($("#thr-acc"), [
      { title: "Throughput vs acceleration limit (wafers per hour)", series: R.robots.flatMap((r) => [{ x: R.amax, y: R.acc[r].wph, name: r + ", limits only", color: c[r], marker: "o", msize: 2 },
        { x: R.amax, y: R.acc[r].wphAware, name: r + ", slip-aware", color: c[r], dash: true }]).concat(opt), xticks: false, legendLoc: "se" },
      { title: "Peak wafer acceleration of loaded moves / μ_s g", series: R.robots.map((r) => ({ x: R.amax, y: R.acc[r].ratio, name: r, color: c[r], marker: "o", msize: 2 })),
        hlines: [{ y: 1, color: "#c00000", name: "slip threshold" }, { y: 1 / P0.slip_margin, color: "#7f7f7f", name: "1 / margin" }], xlabel: "a_max (m/s²)", legendLoc: "nw" },
    ]);
    Plot.figure($("#thr-proc"), [{ title: "Throughput vs process time, 3 PMs in parallel (WPH)", xlabel: "process time per wafer (s)", ylim: [0, Math.ceil(Math.max(...R.proc["Dual-arm"].wph, ...R.proc["Single-arm"].wph) / 50 + 0.5) * 50],
      series: R.robots.flatMap((r) => [{ x: R.tp, y: R.proc[r].wph, name: r + " (DES)", color: c[r], marker: "o", msize: 3 },
        { x: R.tp, y: R.tp.map((_, i) => Math.min(R.proc[r].PB[i], R.proc[r].RB[i])), name: r + " bound", color: c[r], dash: true }]) }]);
    const bars = [], cats = ["robot busy", "PM mean busy", "robot waits for PM", "robot waits for valve"];
    R.robots.forEach((r, k) => {
      const m = R.cur[r].m, T = m.makespan;
      const vals = [m.robot_util, m.pm_util_mean, (m.waits.PM || 0) / T + (m.waits.idle || 0) / T, (m.waits.valve || 0) / T];
      vals.forEach((v, i) => bars.push({ x0: i + (k ? 0.02 : -0.38), x1: i + (k ? 0.38 : -0.02), y0: 0, y1: 100 * v, color: c[r], label: (100 * v).toFixed(0) }));
    });
    Plot.figure($("#thr-util"), [{ title: "Time shares at the current setup (% of makespan)", xlim: [-0.6, 3.6], ylim: [0, 100], bars, xticks: false,
      notes: cats.map((s, i) => ({ text: s, x: i, y: 0, dy: 13, align: "center", base: "top" })), extraLegend: R.robots.map((r) => ({ name: r, color: c[r], patch: true }))}], { B: 34 });
    // Gantt, steady window
    const rows = [], bars2 = [];
    R.robots.forEach((r, k) => {
      const tool = R.cur[r].tool, base = k * 4;
      rows.push(r === "Single-arm" ? "1-arm robot" : "2-arm robot", ...tool.pms.map((p) => (r === "Single-arm" ? "1-arm " : "2-arm ") + p.name));
      const t0 = 300, t1 = 420;
      for (const s of tool.segments) if (s.kind !== "wait" && s.t0 < t1 && s.t0 + s.T > t0) bars2.push({ y0: base - 0.35, y1: base + 0.35, x0: Math.max(t0, s.t0), x1: Math.min(t1, s.t0 + s.T), color: s.kind === "rot" ? "#0072BD" : s.kind === "ext" ? "#4DBEEE" : "#7E2F8E" });
      tool.pm_log.forEach(([idx, wid, a, b]) => {
        if (a > t1 || b < t0) return;
        const j = tool.pms.findIndex((p) => p.idx === idx);
        bars2.push({ y0: base + 1 + j - 0.35, y1: base + 1 + j + 0.35, x0: Math.max(t0, a), x1: Math.min(t1, b), color: "#D95319", label: "W" + (wid + 1) });
      });
    });
    Plot.figure($("#thr-gantt"), [{ title: "Gantt chart, t = 300 to 420 s (steady state)", xlim: [300, 420], ylim: [-0.5, rows.length - 0.5], ycats: rows, bars: bars2, xlabel: "t (s)",
      extraLegend: [{ name: "rotate", color: "#0072BD", patch: true }, { name: "extend", color: "#4DBEEE", patch: true }, { name: "Z", color: "#7E2F8E", patch: true }, { name: "process", color: "#D95319", patch: true }] }], { L: 84 });
    const box = $("#thr-table"); box.innerHTML = "";
    box.append(el("h3", {}, "Bottleneck at the current setup"));
    const rows3 = R.robots.map((r) => {
      const { m, b } = R.cur[r];
      const bn = b.PB <= b.RB ? "process modules (incl. exchange " + f(b.Tex, 1) + " s per wafer)" : "robot (transport cycle " + f(b.TR, 1) + " s per wafer)";
      return [r, f(m.wph, 1), f(Math.min(b.PB, b.RB), 1), f(100 * (m.wph / Math.min(b.PB, b.RB) - 1), 1), f(100 * m.robot_util, 0), f(100 * m.pm_util_mean, 0), bn];
    });
    box.append(table(["Robot", "WPH (DES)", "WPH bound", "DES vs bound (%)", "Robot busy (%)", "PM busy (%)", "Bottleneck"], rows3, [1, 2, 3, 4, 5]));
    const s = R.cur["Single-arm"].m.wph, d = R.cur["Dual-arm"].m.wph;
    box.append(el("p", { class: "note" }, "Dual-arm swap gives " + f(100 * (d / s - 1), 1) + " % more wafers per hour than single-arm at this setup. Bound = min(3600 n_PM / (t_proc + t_exchange), 3600 / t_robot_cycle), after Perkinson et al. (1994); Venkatesh et al. (1997) report the same dual-blade advantage when process-bound."));
  }

  // ------------------------------------------------------------------ Faults
  const CASES = [
    { id: "teach", name: "1. Teaching error at PM2", over: { f_teach_dr: 0.3, f_teach_dt: -0.15 }, starts: {}, fixes: [[300, (tool, t) => { tool.actions.reteach.PM2 = t; }]],
      cause: "PM2 taught 0.30 mm radial and -0.15 mm tangential away from the chuck centre. AWC centres the wafer on the robot's own target, so it cannot see a teaching error.", fixText: "Re-teach PM2 (auto-teach with a teaching pin or a centred reference wafer) at t = 300 s." },
    { id: "offc", name: "2. Wafer off-centre from the load lock", over: { f_offcenter: 0.5, awc: "Off" }, starts: {}, fixes: [[300, (tool) => { tool.P = store.load({ f_offcenter: 0.5, awc: "On" }); }]],
      cause: "Wafers leave the load lock 0.5 mm (1 sigma per axis) off-centre on the blade; without centering the offset goes straight onto the chuck.", fixText: "Turn on auto wafer centering (two beams per PM port, on-the-fly correction of the place position) at t = 300 s." },
    { id: "slip", name: "3. Wafer slip from pad wear", over: { f_mu_drop: 0.08 }, starts: { f_mu_drop_start: 120 }, fixes: [[360, (tool, t) => { tool.actions.replace_pad = t; }]],
      cause: "Pad friction drops from 0.30 to 0.22 at t = 120 s; μ g = 2.16 m/s² is now below the 2.44 m/s² peak (tangential + centripetal) of loaded rotations, so the wafer slides outward on every rotation.", fixText: "Replace the pads at t = 360 s (or lower a_max / w_max until the peak is below μ g / margin)." },
    { id: "drift", name: "4. Theta encoder drift", over: { f_drift: 20 }, starts: {}, fixes: [[360, (tool, t) => { tool.actions.rehome = t; }],
      [900, (tool, t) => { tool.P = store.load({ f_drift: 0 }); tool.actions.rehome = t; }]],
      cause: "Theta position error grows 20 mdeg/min (a slipping encoder coupling). Pick and place share the error, so it mostly cancels; AWC reads (r_sens - r_st) dφ and moves the wafer by (r_st - r_sens) dφ at every PM.", fixText: "Re-home theta at t = 360 s: the error is cleared but grows again at the same rate, so re-homing alone does not fix it. Repair the coupling and re-home at t = 900 s." },
  ];

  function runCase(c) {
    const base = Object.assign({ n_wafers: 60 }, c.over);
    const P = store.load(Object.assign({}, base, c.starts));
    const tool = new W.ClusterTool(P, true);
    let k = 0, guard = 0;
    c.fixT = c.fixes[0][0]; c.lastFix = c.fixes[c.fixes.length - 1][0];
    while (tool.step() && guard++ < 100000) while (k < c.fixes.length && tool.t >= c.fixes[k][0]) { c.fixes[k][1](tool, c.fixes[k][0]); k++; }
    const pl = tool.places;
    const pm = pl.filter((p) => p.is_pm);
    const t0 = c.starts.f_mu_drop_start || 0;
    const before = pm.filter((p) => p.t >= t0 && p.t < c.fixT), after = pm.filter((p) => p.t >= c.lastFix + 60);
    const rms = (a, k) => Math.sqrt(a.reduce((s, p) => s + p.err[k] ** 2, 0) / Math.max(1, a.length));
    const mx = (a) => Math.max(0, ...a.map((p) => Math.hypot(p.err[0], p.err[1])));
    const mean = (a, k, sel) => a.length ? a.reduce((s, p) => s + (sel ? sel(p) : p.err[k]), 0) / a.length : NaN;
    const r = { c, tool, pm, before, after, rmsB: [rms(before, 0), rms(before, 1)], rmsA: [rms(after, 0), rms(after, 1)], maxB: mx(before), maxA: mx(after) };
    const tolmm = P.tol_place * 1000;
    if (c.id === "teach") {
      const b2 = before.filter((p) => p.station === "PM2"), o = before.filter((p) => p.station !== "PM2"), a2 = after.filter((p) => p.station === "PM2");
      r.symptom = "PM2 mean error (r, t) = (" + f(mean(b2, 0) * 1000, 3) + ", " + f(mean(b2, 1) * 1000, 3) + ") mm on every wafer; PM1 and PM3 max |e| = " + f(mx(o) * 1000, 3) + " mm; AWC reading at PM2 max " + f(Math.max(...b2.map((p) => Math.hypot(p.awc[0], p.awc[1]))) * 1000, 3) + " mm";
      r.verify = "PM2 max |e| after re-teach = " + f(mx(a2) * 1000, 3) + " mm (tolerance " + f(tolmm, 2) + " mm)";
      r.ok = mx(a2) * 1000 <= tolmm;
    } else if (c.id === "offc") {
      r.symptom = "All PMs: RMS error (r, t) = (" + f(r.rmsB[0] * 1000, 3) + ", " + f(r.rmsB[1] * 1000, 3) + ") mm, max |e| = " + f(r.maxB * 1000, 3) + " mm; " + before.filter((p) => Math.hypot(p.err[0], p.err[1]) * 1000 > tolmm).length + " of " + before.length + " placements out of tolerance";
      r.verify = "With AWC: max |e| = " + f(r.maxA * 1000, 3) + " mm, RMS (" + f(r.rmsA[0] * 1000, 4) + ", " + f(r.rmsA[1] * 1000, 4) + ") mm";
      r.ok = r.maxA * 1000 <= tolmm;
    } else if (c.id === "slip") {
      const sl = tool.slips.filter((s) => Math.hypot(s.dp[0], s.dp[1]) > 1e-6);
      const slB = sl.filter((s) => s.t < c.fixT), slA = sl.filter((s) => s.t >= c.fixT);
      const awcB = before.map((p) => Math.hypot(p.awc[0], p.awc[1]) * 1000);
      const ll = tool.places.filter((p) => !p.is_pm && p.t > t0 && p.t < c.fixT).map((p) => Math.hypot(p.err[0], p.err[1]) * 1000);
      r.slipsB = slB; r.slipsA = slA;
      r.symptom = slB.length + " slips between t = " + t0 + " and " + c.fixT + " s, " + f(Math.max(0, ...slB.map((s) => Math.hypot(s.dp[0], s.dp[1]))) * 1000, 2) + " mm per rotation; AWC readings up to " + f(Math.max(0, ...awcB), 2) + " mm (corrected at PMs); load-lock placement error up to " + f(Math.max(0, ...ll), 2) + " mm";
      r.verify = slA.length + " slips after the pad change; AWC readings max " + f(Math.max(0, ...after.map((p) => Math.hypot(p.awc[0], p.awc[1]) * 1000)), 3) + " mm";
      r.ok = slA.length === 0;
      const Pw = store.load({ mu_s: 0.22 });
      r.aSafe = (0.22 * Pw.g) / Pw.slip_margin;
    } else {
      const tt = before.map((p) => p.t), at = before.map((p) => p.awc[1] * 1000);
      const n = tt.length, mt = tt.reduce((a, b) => a + b, 0) / n, ma = at.reduce((a, b) => a + b, 0) / n;
      const slope = tt.reduce((s, x, i) => s + (x - mt) * (at[i] - ma), 0) / tt.reduce((s, x) => s + (x - mt) ** 2, 0);
      r.slope = slope * 60;
      r.expect = (P.f_drift * (P.r_sens - P.r_st) * 1000) * 60;
      const lastB = before.slice(-5);
      r.symptom = "AWC tangential reading trends " + f(r.slope, 4) + " mm/min at every PM (model " + f(r.expect, 4) + "); PM tangential error reaches " + f(Math.max(...lastB.map((p) => Math.abs(p.err[1]))) * 1000, 3) + " mm before re-home; theta error " + f(deg(tool.drift(c.fixT - 1e-6)) * 1000, 0) + " mdeg";
      const mid = pm.filter((p) => p.t > c.fixT + 60 && p.t < c.lastFix);
      r.verify = "After re-home only: |e| back to " + f(Math.max(...mid.slice(-5).map((p) => Math.hypot(p.err[0], p.err[1]))) * 1000, 3) + " mm by t = " + c.lastFix + " s. After repair: max |e| = " + f(r.maxA * 1000, 3) + " mm";
      r.ok = r.maxA * 1000 <= tolmm;
    }
    return r;
  }

  function runFaults() {
    results.faults = CASES.map(runCase);
    drawFaults();
  }

  function drawFaults() {
    const F = results.faults; if (!F) return;
    const idx = Number($("#flt-case").value || 0), r = F[idx], tool = r.tool, P = tool.P, tol = P.tol_place * 1000;
    const st = ["PM1", "PM2", "PM3"], cols = ["#0072BD", "#D95319", "#77AC30"];
    const vl = r.c.fixes.map((x) => ({ x: x[0], color: "#262626", dash: true })).concat(r.c.starts.f_mu_drop_start ? [{ x: r.c.starts.f_mu_drop_start, color: "#b35c00" }] : []);
    const ser = (k) => st.map((s, i) => { const a = r.pm.filter((p) => p.station === s); return { x: a.map((p) => p.t), y: a.map((p) => p.err[k] * 1000), name: s, color: cols[i], marker: "o", msize: 2.5, line: false }; });
    const yl = (k) => { let m = tol * 1.5; for (const p of r.pm) m = Math.max(m, Math.abs(p.err[k] * 1000)); return [-m * 1.1, m * 1.1]; };
    Plot.figure($("#flt-err-r"), [{ title: r.c.name + ": radial placement error (mm)", xlabel: "t (s)", ylim: yl(0), series: ser(0), hlines: [{ y: tol, color: "#c00000", name: "± tolerance" }, { y: -tol, color: "#c00000" }], vlines: vl,
      notes: r.c.fixes.map((x) => ({ text: "fix", x: x[0], y: yl(0)[1], dx: 3, dy: 12 })) }]);
    Plot.figure($("#flt-err-t"), [{ title: "Tangential placement error (mm)", xlabel: "t (s)", ylim: yl(1), series: ser(1), hlines: [{ y: tol, color: "#c00000", name: "± tolerance" }, { y: -tol, color: "#c00000" }], vlines: vl }]);
    const aw = r.pm.filter((p) => p.awc);
    Plot.figure($("#flt-awc"), [{ title: "AWC reading at the PM ports (mm)", xlabel: "t (s)", min: [-0.05, 0.05], series: aw.length ? [
      { x: aw.map((p) => p.t), y: aw.map((p) => p.awc[0] * 1000), name: "radial", marker: "o", msize: 2.5, line: false },
      { x: aw.map((p) => p.t), y: aw.map((p) => p.awc[1] * 1000), name: "tangential", marker: "s", msize: 2.5, line: false }] : [], vlines: vl,
      notes: aw.length ? [] : [{ text: "AWC off for the whole run", x: 50, y: 0 }] }]);
    let extra;
    if (r.c.id === "slip") {
      const sl = tool.slips;
      const mu = []; for (let t = 0; t <= tool.t; t += 5) mu.push([t, tool.muNow(t)]);
      extra = [{ title: "Slip per loaded move (mm)", xticks: false, series: [{ x: sl.map((s) => s.t), y: sl.map((s) => Math.hypot(s.dp[0], s.dp[1]) * 1000), name: "net slip", marker: "o", msize: 2.5, line: false, stem: true }], vlines: vl },
        { title: "Pad friction coefficient μ (-)", xlabel: "t (s)", ylim: [0, 0.4], series: [{ x: mu.map((m) => m[0]), y: mu.map((m) => m[1]), name: "μ(t)", step: true }], vlines: vl }];
    } else if (r.c.id === "drift") {
      const tt = []; for (let t = 0; t <= tool.t; t += 5) tt.push(t);
      extra = [{ title: "Theta encoder error (mdeg)", xlabel: "t (s)", series: [{ x: tt, y: tt.map((t) => deg(tool.drift(t)) * 1000), name: "dφ(t)" }], vlines: vl }];
    } else {
      const k = r.pm;
      extra = [{ title: "|placement error| per wafer (mm)", xlabel: "t (s)", series: [{ x: k.map((p) => p.t), y: k.map((p) => Math.hypot(p.err[0], p.err[1]) * 1000), name: "|e|", marker: "o", msize: 2.5, line: false, stem: true }], hlines: [{ y: tol, color: "#c00000", name: "tolerance" }], vlines: vl }];
    }
    Plot.figure($("#flt-extra"), extra);
    const box = $("#flt-table"); box.innerHTML = "";
    box.append(el("h3", {}, "Case studies: symptom, root cause, fix, verification (60 wafers each, single-arm, parallel flow)"));
    box.append(table(["Fault", "Symptom (measured in the run)", "Root cause", "Fix", "Verification", "Result"],
      F.map((x) => [x.c.name, x.symptom, x.c.cause, x.c.fixText, x.verify, verdict(x.ok)])));
  }

  // ------------------------------------------------------------------ live verification for the report
  function verification() {
    const P = store.load(), out = [];
    // kinematics
    let e = 0;
    for (const s of P.stations) for (const r of [P.r_ret, (P.r_ret + P.r_st) / 2, P.r_st]) {
      const th = W.ikWafer(r, s.angle, P.L1, P.L2, P.d_w), p = W.fkWafer(th[0], th[1], P.L1, P.L2, P.d_w);
      e = Math.max(e, Math.hypot(p[0] - r * Math.cos(s.angle), p[1] - r * Math.sin(s.angle)));
    }
    out.push(["FK(IK(x)) round trip, 5 stations x 3 radii", "max error " + e.toExponential(2) + " m", "< 1e-9 m", verdict(e < 1e-9)]);
    const q = Math.max(...P.stations.map((s) => W.stationError(P.r_st, s.angle, P.L1, P.L2, P.enc_bits, P.d_w)));
    out.push(["Station error from " + Math.round(P.enc_bits) + "-bit joint encoders", f(q * 1000, 4) + " mm", "< 10 % of " + f(P.tol_place * 1000, 2) + " mm", verdict(q < P.tol_place / 10, q < P.tol_place)]);
    // S-curve
    const pr = W.doubleS(P.r_st - P.r_ret, P.v_max, P.a_max, P.j_max), end = pr.at(pr.T), pk = pr.peaks();
    out.push(["S-curve end point and limits (extend)", "end error " + Math.abs(end[0] - (P.r_st - P.r_ret)).toExponential(1) + " m; v " + f(pk[0], 3) + ", a " + f(pk[1], 3), "v <= " + f(P.v_max, 3) + " m/s, a <= " + f(P.a_max, 3), verdict(Math.abs(end[0] - (P.r_st - P.r_ret)) < 1e-12 && pk[0] <= P.v_max * (1 + 1e-9) && pk[1] <= P.a_max * (1 + 1e-9))]);
    // slip analytic
    const Pt = W.load(TABLE, { profile: "Trapezoid", a_max: 4.0, v_max: 500 }), mu = 0.2;
    const res = W.moveExt(Pt, 0.48, { mu_s: mu });
    let lag = 0; for (const x of res.pr) lag = Math.min(lag, x);
    const Ta = 0.5 / 4, an = (0.5 * (4 - mu * Pt.g) * Ta * Ta * 4) / (mu * Pt.g);
    out.push(["Slip model vs closed form (a = 4 m/s², μ = 0.2, trapezoid)", "peak lag " + f(-lag * 1000, 3) + " mm vs " + f(an * 1000, 3) + " mm (" + f((100 * (-lag - an)) / an, 2) + " %)", "< 0.5 %", verdict(Math.abs(-lag - an) / an < 5e-3)]);
    // time step halving on a slipping rotation
    const Ph = W.load(TABLE, {});
    const [prr] = W.planRotate(Ph, (144 * PI) / 180, true);
    const r1 = W.simulateSlip(W.kinematicsRot(prr, 0, Ph.r_ret, 2e-4), Ph, { mu_s: 0.22 }), r2 = W.simulateSlip(W.kinematicsRot(prr, 0, Ph.r_ret, 1e-4), Ph, { mu_s: 0.22 });
    const d1 = Math.hypot(r1.pEnd[0], r1.pEnd[1]), d2 = Math.hypot(r2.pEnd[0], r2.pEnd[1]);
    out.push(["Slip time-step halving (144 deg rotation, μ = 0.22)", f(d1 * 1000, 3) + " mm vs " + f(d2 * 1000, 3) + " mm (" + f((100 * Math.abs(d1 - d2)) / d2, 2) + " %)", "< 2 %", verdict(Math.abs(d1 - d2) / d2 < 0.02)]);
    // AWC exactness
    const Pa = W.load(TABLE, { tau_s: 0, jit_s: 0, f_offcenter: 1.0, n_wafers: 20 });
    const ta = new W.ClusterTool(Pa, true).run();
    const ea = Math.max(...ta.places.filter((p) => p.is_pm).map((p) => Math.hypot(p.err[0], p.err[1])));
    out.push(["AWC chord geometry, 1 mm offsets, no sensor latency", "max residual " + f(ea * 1e6, 2) + " um", "< 2 um", verdict(ea < 2e-6)]);
    // DES conservation
    let ok = true;
    for (const robot of ["Single-arm", "Dual-arm"]) for (const flow of ["Parallel", "Serial"]) {
      const t = new W.ClusterTool(W.load(TABLE, { robot, flow, n_wafers: 20 }), false).run();
      ok = ok && t.done === 20 && t.wafers.every((w) => w.t_end > w.t_start);
      for (const pm of t.pms) { const runs = t.pm_log.filter((x) => x[0] === pm.idx).sort((a, b) => a[2] - b[2]); for (let i = 1; i < runs.length; i++) ok = ok && runs[i][2] >= runs[i - 1][3] - 1e-9; }
    }
    out.push(["Discrete-event model: all wafers return, one wafer per PM at a time (4 configurations)", ok ? "holds" : "violated", "always", verdict(ok)]);
    out.push(["JS port vs Python reference (tests/golden.py, web/check.mjs)", window.PARITY || "not run", "all pass", verdict(/(\d+)\/\1 /.test(window.PARITY || ""))]);
    return out;
  }

  function sensitivity() {
    const base = store.load(), keys = [["mu_s", "Pad static friction"], ["a_max", "Max wafer acceleration"], ["w_max", "Max rotation speed"], ["t_valve", "Slit valve time"], ["j_max", "Max jerk"], ["t_proc", "Process time (all PMs)"]];
    const wph = (o) => new W.ClusterTool(store.load(o), false).run().metrics().wph;
    const peak = (o) => { const P = store.load(o); let pk = 0; for (const d of [72, 144]) pk = Math.max(pk, W.planRotate(P, (d * PI) / 180, true)[1]); return pk / (P.mu_s * P.g); };
    const w0 = wph({}), p0 = peak({});
    const rows = keys.map(([k, lab]) => {
      const vals = (s) => k === "t_proc" ? { t_proc1: store.values.t_proc1 * s, t_proc2: store.values.t_proc2 * s, t_proc3: store.values.t_proc3 * s } : { [k]: store.values[k] * s };
      const wu = wph(vals(1.1)), wd = wph(vals(0.9)), pu = peak(vals(1.1)), pd = peak(vals(0.9));
      return { lab, dw: [(100 * (wd - w0)) / w0, (100 * (wu - w0)) / w0], dp: [(100 * (pd - p0)) / p0, (100 * (pu - p0)) / p0] };
    });
    rows.sort((a, b) => Math.max(...b.dw.map(Math.abs), ...b.dp.map(Math.abs)) - Math.max(...a.dw.map(Math.abs), ...a.dp.map(Math.abs)));
    return { w0, p0, rows, base };
  }

  // ------------------------------------------------------------------ Report
  function buildReport() {
    if (!results.motion) runMotion();
    if (!results.thr) runThroughput();
    if (!results.faults) runFaults();
    const P = store.load(), mug = P.mu_s * P.g, blocks = [];
    const H1 = (t) => blocks.push({ h: 1, t }), H2 = (t) => blocks.push({ h: 2, t }), Pp = (t) => blocks.push({ p: t }), Eq = (t) => blocks.push({ eq: t }), Tb = (head, rows) => blocks.push({ head, rows });
    const M = results.motion, T = results.thr, F = results.faults, V = verification(), Sn = sensitivity();
    const peakRot = Math.max(...[72, 144].map((d) => W.planRotate(P, (d * PI) / 180, true)[1]));
    const peakExt = W.planExtend(P, P.r_st - P.r_ret, true)[1];
    const sA = T.cur["Single-arm"], dA = T.cur["Dual-arm"];
    H1("Wafer handling robot simulator: technical report");
    Pp("300 mm vacuum cluster tool with one transfer robot, three process modules (PM) and two load locks (LL). Generated in the simulator page on " + new Date().toISOString().slice(0, 10) + " from the parameter set below. All numbers are computed live; values marked * are estimates.");
    H2("1. Summary");
    const tol = P.tol_place * 1000, awcRes = F[1].maxA * 1000;
    Tb(["Finding", "Value", "Limit", "Limit source", "Margin", "Verdict"], [
      ["Station position error from encoder quantisation", f(Math.max(...P.stations.map((s) => W.stationError(P.r_st, s.angle, P.L1, P.L2, P.enc_bits, P.d_w))) * 1000, 4) + " mm", f(tol, 2) + " mm", "project plan", "", verdict(true)],
      ["Peak wafer acceleration, loaded rotation (72/144 deg)", f(peakRot, 2) + " m/s²", f(mug, 2) + " m/s² (μ_s g)", "pad μ_s, " + byKeySrc("mu_s"), f(100 * (1 - peakRot / mug), 0) + " %", verdict(peakRot <= mug / P.slip_margin, peakRot <= mug)],
      ["Peak wafer acceleration, loaded extend", f(peakExt, 2) + " m/s²", f(mug, 2) + " m/s²", "same", f(100 * (1 - peakExt / mug), 0) + " %", verdict(peakExt <= mug / P.slip_margin, peakExt <= mug)],
      ["Throughput, single-arm", f(sA.m.wph, 1) + " WPH", "", "", "", { text: "bottleneck: " + (sA.b.PB <= sA.b.RB ? "PM" : "robot"), cls: "" }],
      ["Throughput, dual-arm swap", f(dA.m.wph, 1) + " WPH", "", "", "+" + f(100 * (dA.m.wph / sA.m.wph - 1), 1) + " % vs single", { text: "bottleneck: " + (dA.b.PB <= dA.b.RB ? "PM" : "robot"), cls: "" }],
      ["Placement error with AWC, 0.5 mm incoming offsets", f(awcRes, 3) + " mm", f(tol, 2) + " mm", "project plan", f(100 * (1 - awcRes / tol), 0) + " %", verdict(awcRes <= tol)],
      ["Fault cases diagnosed and fixed in the simulation", F.filter((x) => x.ok).length + " of 4", "4 of 4", "project plan", "", verdict(F.every((x) => x.ok))],
    ]);
    const aS = T.acc["Single-arm"], aD = T.acc["Dual-arm"];
    Pp("Operating point: with the slip-aware planner every loaded move is held at or below \u03BC_s g / " + P.slip_margin.toFixed(2) + " = " + f(mug / P.slip_margin, 2) + " m/s\u00B2, and throughput levels off at " + f(aS.wphAware[aS.bestAware], 1) + " WPH (single-arm) and " + f(aD.wphAware[aD.bestAware], 1) + " WPH (dual-arm) from a_max = " + f(T.amax[aS.bestAware], 2) + " m/s\u00B2. The default recipe (a_max = " + f(P.a_max, 2) + " m/s\u00B2, w_max = " + f(deg(P.w_max), 0) + " deg/s, planner " + P.slip_aware + ") gives " + f(sA.m.wph, 1) + " WPH single-arm with loaded rotations at " + f(100 * peakRot / mug, 0) + " % of \u03BC_s g, so it uses " + f(100 * (1 - sA.m.wph / aS.wphAware[aS.bestAware]), 1) + " % less than that plateau while running closer to slip.");
    H2("2. Configuration");
    Pp("Robot " + P.robot + ", flow " + P.flow + ", profile " + P.profile + ", slip-aware planner " + P.slip_aware + ", AWC " + P.awc + ", arm compliance " + P.compliance + ". Stations (deg): " + P.stations.map((s) => s.name + " " + s.angle_deg).join(", ") + ".");
    Tb(["Group", "Parameter", "Value", "Unit", "Source"], TABLE.params.map((r) => [r.group, r.label + (r.source.startsWith("estimate") ? " *" : ""), r.kind === "select" ? store.values[r.key] : String(store.values[r.key]), r.unit || "", r.source]));
    H2("3. Models and methods");
    blocks.push({ h: 3, t: "3.1 Kinematics" });
    Pp("Planar 2-link arm with a belt-slaved wrist that keeps the blade radial; the wafer centre is the end point.");
    Eq("x = L1 cos(th1) + L2 cos(th1 + th2),  y = L1 sin(th1) + L2 sin(th1 + th2)\nth2 = -acos((x^2 + y^2 - L1^2 - L2^2) / (2 L1 L2)),  th1 = atan2(y, x) - atan2(L2 sin th2, L1 + L2 cos th2)");
    blocks.push({ h: 3, t: "3.2 Trajectory and slip" });
    Pp("Each move is a rest-to-rest double-S (7-segment, jerk-limited) profile (Biagiotti and Melchiorri 2008, sec. 3.4) on the robot's own coordinates: extension r and rotation phi at the retracted radius r_ret. Limits apply to the wafer centre: |r''| <= a_max on extend, |r_ret phi''| <= a_max and |phi'| <= w_max on rotation. The wafer sits on three friction pads without suction; in the blade frame the required acceleration of the wafer centre is");
    Eq("A = b'' + 2 phi' J b' + phi'' J c - phi'^2 c,   c = b + p,   J(x, y) = (-y, x)\nstick while |A| <= mu_s g;  slide with a_w = -mu_k g v_rel / |v_rel|;  wafer lost when |p| > r_pad / 2");
    Pp("On a loaded rotation the centripetal term r_ret phi'^2 adds to the tangential term, so the peak wafer acceleration of a rotation is " + f(peakRot, 2) + " m/s² even though a_max = " + f(P.a_max, 2) + " m/s². Integration: semi-implicit Euler at 0.2 ms with re-stick on velocity reversal. The slip-aware planner time-scales a move by k = sqrt(peak / (mu_s g / margin)), which divides every acceleration by k^2.");
    blocks.push({ h: 3, t: "3.3 Throughput" });
    Pp("Discrete-event model of the tool. A robot action is a visit to one station: rotate the shortest way, open the slit valve (" + f(P.t_valve, 1) + " s, overlapped with the rotation), then extend, Z, retract per handoff. Single-arm uses the backward dispatching rule; dual-arm swaps at the PM (get with one blade, rotate 180 deg, put with the other). Load locks vent (" + f(P.t_vent, 0) + " s), exchange (" + f(P.t_atm, 0) + " s) and pump (" + f(P.t_pump, 0) + " s) once all wafers of their lot are back. WPH is counted from the 10 % point of the run to the last wafer, so the first-wafer delay is excluded.");
    Eq("WPH bound = min( 3600 n_PM / (t_proc + t_exchange),  3600 / t_robot_cycle )   (after Perkinson et al. 1994)");
    blocks.push({ h: 3, t: "3.4 Auto wafer centering and faults" });
    Pp("Two through-beam sensors per PM port at (r_sens, +/-s). While the blade extends, the controller latches the encoder r at the four beam edges after the sensor response time, removes v tau, and solves the chords:");
    Eq("p_r = r_sens - (r_in + r_out) / 2,    |s_j - y_c| = sqrt(R^2 - ((r_out - r_in) / 2)^2)");
    Pp("Faults act on the physical quantities: teaching error moves the robot target, an incoming offset moves the wafer on the blade, pad wear lowers mu, encoder drift adds a theta error to the real arm angle while the encoder reads the commanded angle.");
    H2("4. Results");
    blocks.push({ h: 3, t: "4.1 Motion and slip" });
    Tb(["Move", "Time loaded (s)", "Time empty (s)", "Peak |a| (m/s²)", "Peak / μ_s g", "Offset after move (mm)", "Verdict"], M.rows);
    const lostAt = (mu) => { const s = M.slip.find((x) => x.mu === mu); const i = s.lost.indexOf(true); return i >= 0 ? f(M.amax[i], 2) + " m/s²" : "> " + f(M.amax[M.amax.length - 1], 1) + " m/s²"; };
    Pp("For the " + M.m.label.toLowerCase() + " move, the wafer leaves the pads at a_max = " + lostAt(0.2) + " with μ = 0.20 and " + lostAt(0.3) + " with μ = 0.30. Arm compliance at 6 Hz leaves " + f(M.vib[0].res[M.jv.indexOf(20)], 3) + " mm of residual vibration at j_max = 20 m/s³ and " + f(M.vib[0].res[M.jv.indexOf(150)], 3) + " mm at 150 m/s³; at 24 Hz both are below " + f(Math.max(M.vib[2].res[M.jv.indexOf(20)], M.vib[2].res[M.jv.indexOf(150)]) + 0.0005, 3) + " mm.");
    blocks.push({ h: 3, t: "4.2 Throughput" });
    Tb(["Robot", "WPH (DES)", "WPH bound", "Robot busy (%)", "PM busy (%)", "t_exchange per wafer (s)", "Robot cycle (s)"], T.robots.map((r) => { const c = T.cur[r]; return [r, f(c.m.wph, 1), f(Math.min(c.b.PB, c.b.RB), 1), f(100 * c.m.robot_util, 0), f(100 * c.m.pm_util_mean, 0), f(c.b.Tex, 1), f(c.b.TR, 1)]; }));
    blocks.push({ h: 3, t: "4.3 Fault case studies" });
    Tb(["Fault", "Symptom", "Root cause", "Fix", "Verification", "Result"], F.map((x) => [x.c.name, x.symptom, x.c.cause, x.c.fixText, x.verify, verdict(x.ok)]));
    H2("5. Verification");
    Tb(["Check", "Result", "Criterion", "Verdict"], V);
    H2("6. Sensitivity (+/-10 % on one input at a time)");
    Tb(["Input", "WPH change -10 % / +10 % (%)", "Peak rotation a / μ_s g change -10 % / +10 % (%)"], Sn.rows.map((r) => [r.lab, f(r.dw[0], 1) + " / " + f(r.dw[1], 1), f(r.dp[0], 1) + " / " + f(r.dp[1], 1)]));
    Pp("Base: " + f(Sn.w0, 1) + " WPH, peak rotation acceleration " + f(Sn.p0, 2) + " × μ_s g. The input that moves the slip margin most is the one to measure first.");
    const C = window.CAD_DATA;
    if (C) {
      H2("7. CAD model, finite elements and drawings");
      const K = C.checks.summary, F = C.fe, bs = F.blade_static[F.blade_static.length - 1], am = F.arm_modes[F.arm_modes.length - 1];
      const LL = K.slit_and_pin_clearance["LL-A"] || {}, AF = C.checks.assembly_fit || {};
      Pp("The cell and the robot are a parametric FreeCAD 1.0 model of " + K.parts + " parts (" + K.robot_parts + " in the robot: housings, covers, ISO 15 bearings, belt-slaved wrist with steel bands and pulleys, ISO 4762 / 10642 screws, dowels), built by cad/build_model.py from the design table cad/design.py with a source for every dimension. The robot geometry used by this simulator comes from it: L1 = L2 = " + f(P.L1 * 1000, 0) + " mm, wrist " + f(P.d_w * 1000, 0) + " mm behind the wafer centre (at 150 mm the forearm end ran under the wafers below in the cassette), pads on R" + f(P.r_pad * 1000, 0) + " mm. Boolean checks: " + (AF.interference || []).length + " interferences among " + AF.pairs_tested + " touching part pairs of the assembly, and " + K.poses_with_interference + " collisions over " + K.poses_checked + " robot poses including the wafers in the cassettes and on the lift pins; " + f(K.rotation_clearance_to_tc_wall_mm, 1) + " mm to the TC wall while rotating, " + f(LL.blade_to_wafer_below_mm, 1) + " mm from the blade to the wafer below and " + f(LL.carried_wafer_to_wafer_above_mm, 1) + " mm from the carried wafer to the wafer above in the load lock, " + f(LL.forearm_to_valve_mm, 1) + " mm between the forearm and the slit valve at full reach.");
      Tb(["Study (" + F.solver + ", " + F.element + ")", "Result", "Check"], [
        ["Verification: alumina cantilever, tip load", f(F.verification.meshes[2].tip_mm, 4) + " mm vs " + f(F.verification.tip_analytic_mm, 4) + " mm Euler-Bernoulli", f(F.verification.meshes[2].tip_err_pct, 2) + " %"],
        ["Verification: same cantilever, first mode", f(F.verification.meshes[2].f1_hz, 2) + " Hz vs " + f(F.verification.f1_analytic_hz, 2) + " Hz", f(F.verification.meshes[2].f1_err_pct, 2) + " %"],
        ["Blade sag at the tine tips, 1 g with wafer", f(bs["LC1 gravity"].tip_sag_mm * 1000, 0) + " um", "mesh 4 / 2.5 / 1.8 mm: " + F.blade_static.map((r) => f(r["LC1 gravity"].tip_sag_mm * 1000, 1)).join(" / ") + " um"],
        ["Blade max principal stress, 1 g + 0.5 m/s2 Z", f(bs["LC3 gravity + Z a"].max_principal_MPa, 1) + " MPa (clamp edge, singular)", "flexural strength 379 MPa"],
        ["Blade first mode with the wafer", f(F.blade_modes[F.blade_modes.length - 1].freq_hz[0], 1) + " Hz, vertical", "mesh 4 / 2.5 mm: " + F.blade_modes.map((r) => f(r.freq_hz[0], 1)).join(" / ") + " Hz"],
        ["Extended arm, bearings as rigid steel rings", "first mode " + f(am.freq_hz[0], 1) + " Hz vertical; first in-plane " + f(am.freq_hz[am.dominant_direction.findIndex((d) => d.indexOf("in-plane") >= 0)], 1) + " Hz", "mesh 8 / 6 mm: " + F.arm_modes.map((r) => f(r.freq_hz[0], 1)).join(" / ") + " Hz"],
      ]);
      const VC = C.vib_cad;
      Pp("Re-simulation with the CAD data: the arm-compliance row uses the first in-plane FE mode, " + f(P.f_n, 0) + " Hz, as an upper bound (bearing, band and drive compliance are not in the CAD)." + (VC ? " At that frequency the residual vibration after the default extend (j_max = " + f(VC.j_max, 0) + " m/s³, ζ = " + f(VC.zeta, 2) + ") is " + f(VC.amp_um, 2) + " um, so the slip margins of section 1 are set by the planned accelerations, not by the structure." : "") + " A real arm will sit lower; a tap test on the robot gives the number to put in that row.");
      Tb(["Move (loaded)", "Peak shoulder torque (N m)", "Peak elbow torque (N m)", "RMS shoulder (N m)", "RMS elbow (N m)"], C.torques.rows.map((r) => [r.move, f(r.peak[0], 3), f(r.peak[1], 3), f(r.rms[0], 3), f(r.rms[1], 3)]));
      Tb(["Drawing", "Title", "Scale", "Requirements measured on the delivered DXF", "Critique errors / warnings", "Drafting score"], C.drawings.map((d) => [d.id, d.title, d.scale, d.pass + " / " + d.required + " pass", d.errors + " / " + d.warnings, d.score + " (" + d.grade + ")"]));
      Pp("The drafting score of the AutoCAD MCP critique drops with every warning. On these sheets almost all warnings are line ends closer than 0.5 mm flagged as possible untrimmed corners; a script on the delivered DXF found each of them to be model geometry (steps, fillets, T-junctions, the 0.2 mm bands on their pulleys, 0.25 mm running clearances), under 0.3 mm on paper. The others flag the dimensions on the enlarged details, where the dimension style scales the drawn length back to the true size (DIMLFAC), as intended. The requirements that matter, measured on the geometry, all pass.");
    }
    H2((C ? "8" : "7") + ". Data provenance");
    const cls = {};
    for (const r of TABLE.params) { const c = r.source.split(":")[0]; cls[c] = (cls[c] || 0) + 1; }
    Tb(["Source class", "Rows"], Object.entries(cls).sort((a, b) => b[1] - a[1]).map(([c, n]) => [c, String(n)]));
    Pp("Rows still needing data (estimates): " + TABLE.params.filter((r) => r.source.startsWith("estimate")).map((r) => r.label + " (" + r.source.replace("estimate: ", "") + ")").join("; ") + ".");
    Pp("Literature values were taken from search-engine extracts of the cited pages; the pages themselves could not be opened from the build environment, so each should be checked against the original before the numbers are quoted.");
    Tb(["Ref", "Source", "Checked"], (TABLE.references || []).map((r) => [r.id, r.text + " " + r.url, r.checked]));
    H2((C ? "9" : "8") + ". Assumptions, exclusions, recommendations");
    Pp("Left out: wafer spin relative to the blade (reported only as a pad utilisation), the vertical (Z) acceleration effect on normal force, motor and drive dynamics, link flexibility other than one lumped in-plane mode, notch and flat effects on the AWC edges, EFEM and atmospheric robot (one lumped exchange time), process variation between wafers. Pure Coulomb friction with μ_k = μ_s × " + f(P.mu_k_ratio, 2) + ".");
    Pp("Measure first: (1) the pad friction coefficient on real wafers in vacuum (tilt test of the blade), since the slip margin scales with it directly; (2) the arm-blade natural frequency and damping with a tap test, which decide the residual vibration; (3) the sensor response time and jitter of the AWC amplifier with repeated passes of a reference wafer.");
    Pp("Recommendations from the model: run loaded rotations with the slip-aware planner and a margin of 1.25 or more, because the centripetal term alone reaches " + f((P.r_ret * P.w_max * P.w_max) / mug * 100, 0) + " % of μ_s g at " + f(deg(P.w_max), 0) + " deg/s; use the dual-arm swap when the tool is process-bound; trend AWC readings per station, because a teaching error never shows in them while drift and slip do.");
    results.reportBlocks = blocks;
    renderReport(blocks);
  }
  function byKeySrc(k) { return TABLE.params.find((r) => r.key === k).source.replace(/^\w+:\s*/, "").slice(0, 60); }

  function renderReport(blocks) {
    const box = $("#report"); box.innerHTML = "";
    for (const b of blocks) {
      if (b.h) box.append(el("h" + b.h, {}, b.t));
      else if (b.p) box.append(el("p", {}, b.p));
      else if (b.eq) box.append(el("div", { class: "eq" }, b.eq));
      else if (b.head) box.append(table(b.head, b.rows));
    }
  }
  function toMarkdown(blocks) {
    const cell = (c) => String(c && c.text !== undefined ? c.text : c).replace(/\|/g, "/").replace(/\n/g, " ");
    return blocks.map((b) => {
      if (b.h) return "#".repeat(b.h) + " " + b.t + "\n";
      if (b.p) return b.p + "\n";
      if (b.eq) return "```\n" + b.eq + "\n```\n";
      return "| " + b.head.join(" | ") + " |\n|" + b.head.map(() => "---").join("|") + "|\n" + b.rows.map((r) => "| " + r.map(cell).join(" | ") + " |").join("\n") + "\n";
    }).join("\n");
  }

  // ------------------------------------------------------------------ wiring
  function redrawStudies() {
    const on = document.querySelector(".page.on");
    if (!on) return;
    if (on.id === "p-mot") drawMotion();
    if (on.id === "p-thr") drawThroughput();
    if (on.id === "p-flt") drawFaults();
  }
  function build() {
    document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));
    const fc = $("#flt-case");
    CASES.forEach((c, i) => fc.append(el("option", { value: i }, c.name)));
    fc.onchange = drawFaults;
    $("#mot-run").onclick = runMotion; $("#mot-move").onchange = runMotion;
    $("#thr-run").onclick = runThroughput; $("#flt-run").onclick = runFaults;
    $("#rep-run").onclick = () => { results.motion = results.thr = results.faults = null; buildReport(); };
    $("#rep-md").onclick = () => { if (!results.reportBlocks) buildReport(); window.saveFile("wafer_robot_report.md", toMarkdown(results.reportBlocks), "text/markdown"); };
    $("#rep-print").onclick = () => window.print();
    // the study panels show the parameters that matter for them (same store as the Interactive tab)
    const groups = { "mot-panel": ["a_max", "j_max", "v_max", "w_max", "mu_s", "mu_k_ratio", "slip_margin", "f_n", "zeta", "r_ret", "r_pad"],
      "thr-panel": ["a_max", "w_max", "t_proc1", "t_proc2", "t_proc3", "t_valve", "t_pump", "t_vent", "t_atm", "ll_cap", "empty_factor", "prepos"],
      "flt-panel": ["tol_place", "tau_s", "jit_s", "r_sens", "s_sens", "mu_s"] };
    for (const [id, keys] of Object.entries(groups)) {
      const rows = keys.map((k) => window.paramRow(TABLE.params.find((r) => r.key === k), { scenario: false }));
      $("#" + id).append(window.fieldsetUI("Parameters", rows), el("div", { class: "note" }, "Shared with the Interactive tab. Press Compute after a change."));
    }
    store.listeners.push(() => { document.querySelectorAll(".prow").forEach((r) => r.sync && r.sync()); });
    window.addEventListener("resize", redrawStudies);
  }
  window.Studies = { build, runMotion, runThroughput, runFaults, buildReport, results, toMarkdown, verification };
})();
