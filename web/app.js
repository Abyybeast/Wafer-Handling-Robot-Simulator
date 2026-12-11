/* Interactive tab: parameter rows, the live cluster-tool run (top view or 3D), live plots, Gantt chart,
 * test sequences, fault injection and maintenance actions, run recording and export. */
(function () {
  "use strict";
  const W = window.WaferSim, TABLE = window.PARAM_TABLE;
  const $ = (s, el) => (el || document).querySelector(s);
  const el = (tag, attrs, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") e.className = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (v !== undefined && v !== null) e.setAttribute(k, v);
    }
    for (const k of kids) if (k !== null && k !== undefined) e.append(k.nodeType ? k : document.createTextNode(String(k)));
    return e;
  };
  const RESET_KEYS = new Set(["robot", "flow", "n_wafers", "ll_cap", "seed", "L1", "L2", "d_w", "r_ret", "r_st", "wafer_d", "prepos"]);
  const ROWS = TABLE.params;
  const byKey = Object.fromEntries(ROWS.map((r) => [r.key, r]));

  // ------------------------------------------------------------------ parameter store
  const store = {
    values: Object.fromEntries(ROWS.map((r) => [r.key, r.value])),
    starts: Object.fromEntries(ROWS.filter((r) => "start" in r).map((r) => [r.key + "_start", r.start])),
    listeners: [],
    overrides() { return Object.assign({}, this.values, this.starts); },
    set(key, v, silent) { this.values[key] = v; if (!silent) this.listeners.forEach((f) => f(key)); },
    load(overrides) { return W.load(TABLE, Object.assign(this.overrides(), overrides || {})); },
  };
  window.ParamStore = store;

  function fmtNum(v, step) {
    if (!Number.isFinite(v)) return "";
    const d = step >= 1 ? 0 : Math.min(6, Math.max(0, Math.ceil(-Math.log10(step) - 1e-9)));
    return Number(v).toFixed(d + (Math.abs(v) < 0.1 && v !== 0 ? 1 : 0)).replace(/\.?0+$/, (m) => (m.startsWith(".") ? "" : m)) || "0";
  }
  const srcClass = (s) => s.split(":")[0];

  /** One parameter row: label (unit) · typed value · reset / min · slider · max · source; amber/red states. */
  function paramRow(r, opts) {
    opts = opts || {};
    const row = el("div", { class: "prow", "data-key": r.key });
    if (r.kind === "select") {
      const sel = el("select", { title: r.source, onchange: () => { store.set(r.key, sel.value); } }, ...r.options.map((o) => el("option", { value: o }, o)));
      sel.value = store.values[r.key];
      row.append(el("div", { class: "ptop" }, el("label", { title: r.source }, r.label), sel));
      row.append(el("div", { class: "pbot" }, el("span", { class: "src" + (srcClass(r.source) === "estimate" ? " est" : ""), title: r.source }, r.source)));
      if (RESET_KEYS.has(r.key)) row.append(el("div", { class: "reset-note" }, "applies at Reset"));
      row.sync = () => (sel.value = store.values[r.key]);
      return row;
    }
    const box = el("input", { type: "text", inputmode: "decimal", title: "type a value, Enter to apply" });
    const lo = r.rec[0], hi = r.rec[1];
    const slider = el("input", { type: "range", min: lo, max: hi, step: r.step || (hi - lo) / 200 });
    const why = el("div", { class: "why" });
    const est = srcClass(r.source) === "estimate" ? "*" : "";
    const lab = el("label", { title: r.source }, r.label + est);
    const rst = el("button", { class: "rst", title: "reset to " + r.value + " " + r.unit, onclick: () => apply(r.value) }, "↺");
    row.append(el("div", { class: "ptop" }, lab, box, el("span", { class: "unit" }, r.unit === "-" ? "" : r.unit), rst));
    row.append(el("div", { class: "pbot" }, el("span", { class: "lim" }, fmtNum(lo, r.step)), slider, el("span", { class: "lim" }, fmtNum(hi, r.step)),
      el("span", { class: "src" + (est ? " est" : ""), title: r.source }, r.source)));
    if ("start" in r && opts.scenario !== false) {
      const sbox = el("input", { type: "text", value: String(store.starts[r.key + "_start"]) });
      sbox.addEventListener("change", () => { const v = Number(sbox.value); if (Number.isFinite(v) && v >= 0) { store.starts[r.key + "_start"] = v; store.listeners.forEach((f) => f(r.key)); } });
      const now = el("button", { title: "start time = current simulation time", onclick: () => { opts.applyNow && opts.applyNow(r.key, sbox); } }, "Apply now");
      row.append(el("div", { class: "start" }, "start t =", sbox, "s", now));
      row.sbox = sbox;
    }
    if (RESET_KEYS.has(r.key)) row.append(el("div", { class: "reset-note" }, "applies at Reset"));
    row.append(why);
    function show(v) {
      box.value = fmtNum(v, r.step);
      const smin = Math.min(lo, v), smax = Math.max(hi, v);
      slider.min = smin; slider.max = smax; slider.value = v;
      row.classList.remove("amber", "red"); why.textContent = "";
      if (v < lo || v > hi) { row.classList.add("amber"); why.textContent = r.label + " " + fmtNum(v, r.step) + " " + r.unit + " outside recommended " + fmtNum(lo, r.step) + " to " + fmtNum(hi, r.step); }
    }
    function apply(v) {
      v = Number(v);
      if (!Number.isFinite(v)) { show(store.values[r.key]); return; }
      let clamped = null;
      if (v < r.phys[0]) clamped = r.phys[0]; else if (v > r.phys[1]) clamped = r.phys[1];
      if (clamped !== null) {
        store.set(r.key, clamped); show(clamped);
        row.classList.add("red"); why.textContent = "clamped to physical limit " + fmtNum(clamped, r.step) + " " + r.unit + " (range " + r.phys[0] + " to " + r.phys[1] + ")";
        return;
      }
      store.set(r.key, v); show(v);
    }
    box.addEventListener("keydown", (e) => { if (e.key === "Enter") apply(box.value); });
    box.addEventListener("blur", () => apply(box.value));
    slider.addEventListener("input", () => apply(slider.value));
    show(store.values[r.key]);
    row.sync = () => { show(store.values[r.key]); if (row.sbox) row.sbox.value = String(store.starts[r.key + "_start"]); };
    return row;
  }
  window.paramRow = paramRow;

  function fieldset(title, kids, closed) {
    const f = el("fieldset", { class: closed ? "closed" : "" }, el("legend", { onclick: () => f.classList.toggle("closed") }, title), ...kids);
    return f;
  }
  window.fieldsetUI = fieldset;
  window.el = el;

  // ------------------------------------------------------------------ interactive state
  const S = { tool: null, simT: 0, running: false, speed: 5, view: "top", mag: 1, lastFrame: 0, buf: [], sampleT: 0, theta1Prev: null,
    runs: [], scheduled: [], rtf: 0, ended: false };
  const WIN = 30;

  function newTool() {
    const P = store.load();
    S.tool = new W.ClusterTool(P, true);
    S.simT = 0; S.buf = []; S.sampleT = 0; S.theta1Prev = null; S.ended = false;
    S.scheduled = S.scheduled.filter((a) => a.keep);
    msg("reset: " + P.robot + ", " + P.flow.toLowerCase() + " flow, " + Math.round(P.n_wafers) + " wafers", "i");
  }
  function liveUpdate(key) {
    if (!S.tool) return;
    if (RESET_KEYS.has(key)) { msg(byKey[key].label + " applies at Reset", "i"); return; }
    try { S.tool.P = store.load(); S.tool.slipCache.clear(); }
    catch (e) { msg(String(e.message || e), "bad"); }
  }
  store.listeners.push(liveUpdate);

  function ensureScheduled() {
    const tool = S.tool;
    let guard = 0;
    while (!tool.finished() && tool.t < S.simT + 4 && guard++ < 200) {
      for (const a of S.scheduled) if (!a.done && a.t <= tool.t + 1e-9) { a.done = true; a.fn(tool); }
      try { tool.step(); } catch (e) { msg(String(e.message || e), "bad"); S.running = false; break; }
    }
  }

  // ------------------------------------------------------------------ sampling for live plots
  function sampleTo(t) {
    const tool = S.tool, P = tool.P;
    const dt = 0.02;
    let n = 0;
    while (S.sampleT <= t && n++ < 4000) {
      const ts = S.sampleT;
      const pose = tool.poseAt(ts);
      const r = Math.max(Math.abs(P.L1 - P.L2) + 1e-6, Math.min(P.L1 + P.L2 - 1e-6, pose.r[0] - P.d_w));   // wrist radius
      const th = W.ikPolar(r, pose.phi, P.L1, P.L2, 1);
      let t1 = (th[0] * 180) / Math.PI;
      if (S.theta1Prev !== null) t1 += 360 * Math.round((S.theta1Prev - t1) / 360);
      S.theta1Prev = t1;
      const mu = tool.muNow(ts);
      S.buf.push({ t: ts, acc: pose.loaded || pose.acc > 0 ? pose.acc : NaN, accEmpty: pose.acc, mug: mu * P.g, safe: (P.mu_s * P.g) / P.slip_margin, th1: t1, th2: (th[1] * 180) / Math.PI, phi: (pose.phi * 180) / Math.PI, rA: pose.r[0] * 1000, rB: (pose.r[1] || NaN) * 1000, z: pose.z[0] * 1000 });
      S.sampleT += dt;
    }
    while (S.buf.length && S.buf[0].t < t - WIN - 1) S.buf.shift();
  }

  // ------------------------------------------------------------------ drawing
  function drawPlots() {
    const t = S.simT, t1 = Math.max(WIN, t), t0 = t1 - WIN;
    const B = S.buf, x = B.map((b) => b.t);
    const tool = S.tool, P = tool.P;
    const pl = tool.places.filter((p) => p.is_pm && p.t <= t + 1e-9);
    const tolmm = P.tol_place * 1000;
    const runs = S.runs.filter((r) => r.show);
    const errSeries = [
      { x: pl.map((p) => p.t), y: pl.map((p) => p.err[0] * 1000), name: "radial", marker: "o", line: false, color: Plot.COLORS[0] },
      { x: pl.map((p) => p.t), y: pl.map((p) => p.err[1] * 1000), name: "tangential", marker: "s", line: false, color: Plot.COLORS[1], msize: 2.5 },
    ];
    runs.forEach((r, i) => errSeries.push({ x: r.places.map((p) => p.t), y: r.places.map((p) => Math.hypot(p.err[0], p.err[1]) * 1000), name: "run " + r.id + " |e|", marker: "x", line: false, color: ["#7f7f7f", "#A2142F", "#4DBEEE"][i % 3] }));
    Plot.figure($("#plots"), [
      { title: "Wafer acceleration on the blade (m/s²)", xlim: [t0, t1], min: [0, 3.2], xticks: false,
        series: [{ x, y: B.map((b) => b.acc), name: "|a| wafer" }], hlines: [{ y: B.length ? B[B.length - 1].mug : P.mu_s * P.g, color: "#c00000", name: "μ g" }].concat(P.slip_aware === "On" ? [{ y: (P.mu_s * P.g) / P.slip_margin, color: "#7f7f7f", name: "μ_s g / margin" }] : []) },
      { title: "Joint angles, arm A (deg)", xlim: [t0, t1], xlabel: "t (s)", series: [{ x, y: B.map((b) => b.th1), name: "θ₁ shoulder" }, { x, y: B.map((b) => b.th2), name: "θ₂ elbow" }] },
      { title: "Placement error at PMs, whole run (mm)", xlim: [0, Math.max(60, t)], min: [-Math.max(0.15, tolmm * 1.5), Math.max(0.15, tolmm * 1.5)], xlabel: "t (s)",
        series: errSeries, hlines: [{ y: tolmm, color: "#c00000", name: "± tolerance" }, { y: -tolmm, color: "#c00000" }] },
    ], { gap: 34, B: 30 });
  }

  function drawGantt() {
    const tool = S.tool, t = S.simT, span = 120, t1 = Math.max(span, t), t0 = t1 - span;
    const bars = [];
    const rows = ["Robot"].concat(tool.pms.map((p) => p.name), tool.lls.map((l) => l.name));
    for (const s of tool.segments) {
      if (s.t0 > t || s.t0 + s.T < t0 || s.kind === "wait") continue;
      bars.push({ y0: -0.35, y1: 0.35, x0: Math.max(s.t0, t0), x1: Math.min(s.t0 + s.T, t), color: s.kind === "rot" ? "#0072BD" : s.kind === "ext" ? "#4DBEEE" : "#7E2F8E" });
    }
    tool.pm_log.forEach(([idx, wid, a, b]) => {
      if (a > t || b < t0) return;
      const k = 1 + tool.pms.findIndex((p) => p.idx === idx);
      bars.push({ y0: k - 0.35, y1: k + 0.35, x0: Math.max(a, t0), x1: Math.min(b, t), color: "#D95319", label: "W" + (wid + 1) });
    });
    tool.ll_log.forEach(([idx, a, b]) => {
      if (a > t || b < t0) return;
      const k = 1 + tool.pms.length + tool.lls.findIndex((l) => l.idx === idx);
      const P = tool.P;
      const c1 = a + P.t_vent, c2 = c1 + P.t_door_open, c3 = c2 + P.t_atm, c4 = c3 + P.t_door_close;   // vent, door, EFEM exchange, door, pump
      [[a, c1, "#EDB120", "vent"], [c1, c2, "#A2142F", "door"], [c2, c3, "#bdbdbd", "exchange"], [c3, c4, "#A2142F", "door"], [c4, b, "#77AC30", "pump"]].forEach(([u, v, c, lab]) => {
        if (u > t) return;
        bars.push({ y0: k - 0.35, y1: k + 0.35, x0: Math.max(u, t0), x1: Math.min(v, t), color: c, label: lab, ink: "#262626" });
      });
    });
    Plot.figure($("#gantt"), [{ title: "Equipment Gantt chart, last 120 s", xlim: [t0, t1], ylim: [rows.length - 0.5, -0.5].reverse(), ycats: rows, xlabel: "t (s)", bars,
      vlines: [{ x: t, color: "#262626" }], legend: true,
      extraLegend: [{ name: "rotate", color: "#0072BD", patch: true }, { name: "extend", color: "#4DBEEE", patch: true }, { name: "Z", color: "#7E2F8E", patch: true }, { name: "process", color: "#D95319", patch: true }] }], { L: 58, T: 18, B: 30 });
  }

  function drawView() {
    const st = View.scene(S.tool, S.simT, S.mag);
    const gl3d = S.view === "3d" && S.cad3d;
    $("#view").hidden = gl3d; $("#view3d").hidden = !gl3d; $("#view3d_ov").hidden = !gl3d;
    if (gl3d) S.cad3d.draw({ items: Cad3D.items(st, window.CAD_DATA.mesh._meta), title: "3D view of the FreeCAD model (orthographic), az = " + View.cam.az.toFixed(1) + " deg, el = " + View.cam.el.toFixed(1) + " deg",
      labels: st.P.stations.map((s) => ({ p: [1.0 * Math.cos(s.angle), 1.0 * Math.sin(s.angle), 0.45], text: s.name })) });
    else if (S.view === "3d") View.draw3d($("#view"), st); else View.drawTop($("#view"), st);
    const m = liveMetrics();
    const seg = st.pose.seg;
    let act = "idle";
    if (seg && S.simT < seg.t0 + seg.T) act = seg.kind === "rot" ? "rotate" + (seg.note ? " to " + seg.note : "") : seg.kind === "ext" ? (seg.d > 0 ? "extend" : "retract") + " into " + seg.station : seg.kind === "z" ? (seg.d > 0 ? "Z up (get) " : "Z down (put) ") + seg.station : "wait (" + seg.why + ")";
    $("#hud").textContent = "t = " + S.simT.toFixed(1) + " s   wafers out " + m.done + "/" + S.tool.wafers.length + "\nWPH " + (Number.isFinite(m.wph) ? m.wph.toFixed(1) : "-") + "   robot: " + act + (S.mag > 1 ? "\noffsets drawn x" + S.mag : "");
  }

  function liveMetrics() {
    const tool = S.tool, t = S.simT;
    const ends = tool.wafers.filter((w) => w.t_end !== null && w.t_end <= t).map((w) => w.t_end).sort((a, b) => a - b);
    const n = ends.length;
    let wph = NaN;
    if (n >= 4) { const k0 = Math.min(Math.max(1, Math.floor(n / 10)), n - 2); wph = (3600 * (n - 1 - k0)) / (ends[n - 1] - ends[k0]); }
    let busy = 0;
    for (const s of tool.segments) if (s.kind !== "wait" && s.t0 < t) busy += Math.min(s.T, t - s.t0);
    return { done: n, wph, util: t > 0 ? busy / t : 0 };
  }

  // ------------------------------------------------------------------ status bar
  let msgTimer = null;
  function msg(text, cls) {
    const m = $("#msg"); if (!m) return;
    m.className = cls === "bad" ? "bad" : cls === "warn" ? "warn" : "";
    m.innerHTML = cls === "i" ? "<i></i>" : "";
    if (cls === "i") m.firstChild.textContent = text; else m.textContent = text;
    clearTimeout(msgTimer);
    if (cls === "i") msgTimer = setTimeout(() => (m.textContent = ""), 5000);
  }
  window.statusMsg = msg;
  function status() {
    const tool = S.tool, m = liveMetrics(), P = tool.P;
    const mu = tool.muNow(S.simT);
    $("#st-t").textContent = "t = " + S.simT.toFixed(1) + " s";
    $("#st-rt").textContent = "real-time ×" + S.rtf.toFixed(1);
    $("#st-wph").textContent = "WPH = " + (Number.isFinite(m.wph) ? m.wph.toFixed(1) : "-");
    $("#st-ru").textContent = "robot busy = " + (100 * m.util).toFixed(0) + " %";
    const mus = $("#st-mu");
    mus.textContent = "μ = " + mu.toFixed(2);
    mus.className = mu < P.mu_s ? "warn" : "";
    const pl = tool.places.filter((p) => p.is_pm && p.t <= S.simT);
    const last = pl[pl.length - 1];
    const e = $("#st-err");
    if (last) {
      const em = Math.hypot(last.err[0], last.err[1]) * 1000;
      e.textContent = "last PM placement |e| = " + em.toFixed(3) + " mm (" + last.station + ")";
      e.className = em > P.tol_place * 1000 ? "bad" : "";
    } else e.textContent = "";
    if (tool.alarm && S.simT >= tool.alarm.t - 1e-6) { msg("alarm at t = " + tool.alarm.t.toFixed(1) + " s: " + tool.alarm.text, "bad"); }
  }

  // ------------------------------------------------------------------ main loop
  function frame(now) {
    const dtReal = Math.min(0.1, (now - (S.lastFrame || now)) / 1000);
    S.lastFrame = now;
    if (S.running && S.tool) {
      const before = S.simT;
      S.simT += dtReal * S.speed;
      ensureScheduled();
      const tool = S.tool;
      const endT = tool.alarm ? tool.alarm.t + 0.5 : tool.finished() ? tool.t : Infinity;
      if (S.simT >= endT) {
        S.simT = endT; S.running = false; $("#run").textContent = "Run";
        if (!S.ended) { S.ended = true; recordRun(); }
        if (!tool.alarm) msg("run complete: " + tool.done + " wafers in " + tool.t.toFixed(1) + " s, WPH " + tool.metrics().wph.toFixed(1), "i");
      }
      S.rtf = dtReal > 0 ? (S.simT - before) / dtReal : 0;
    } else S.rtf = 0;
    if (S.tool && document.querySelector("#p-int.on")) {
      sampleTo(S.simT);
      drawView(); drawPlots(); drawGantt(); status();
    }
    requestAnimationFrame(frame);
  }

  // ------------------------------------------------------------------ runs
  function recordRun() {
    const tool = S.tool, m = tool.metrics();
    const pl = tool.places.filter((p) => p.is_pm);
    const id = (S.runs.length ? S.runs[S.runs.length - 1].id : 0) + 1;
    const maxe = pl.length ? Math.max(...pl.map((p) => Math.hypot(p.err[0], p.err[1]))) * 1000 : NaN;
    S.runs.push({ id, setup: store.overrides(), wph: m.wph, makespan: m.makespan, util: m.robot_util, maxe, slips: tool.slips.filter((s) => Math.hypot(s.dp[0], s.dp[1]) > 1e-6).length,
      alarm: tool.alarm ? tool.alarm.text : "", places: pl.map((p) => ({ t: p.t, err: p.err.slice() })), show: false, label: tool.P.robot + ", a_max " + tool.P.a_max.toFixed(2) });
    if (S.runs.length > 3) S.runs.shift();
    renderRuns();
    window.dispatchEvent(new CustomEvent("runs-changed"));
  }
  function renderRuns() {
    const box = $("#runs");
    if (!box) return;
    box.innerHTML = "";
    if (!S.runs.length) { box.append(el("div", { class: "note" }, "Completed runs are recorded here (last 3).")); return; }
    const t = el("table", { class: "tbl" }, el("tr", {}, el("th", {}, "run"), el("th", {}, "WPH"), el("th", {}, "max |e| (mm)"), el("th", {}, "slips"), el("th", {}, "plot")));
    for (const r of S.runs) {
      const cb = el("input", { type: "checkbox", onchange: () => (r.show = cb.checked) });
      cb.checked = r.show;
      t.append(el("tr", { title: r.label + (r.alarm ? "; " + r.alarm : "") }, el("td", {}, r.id + (r.alarm ? " (alarm)" : "")), el("td", { class: "num" }, Number.isFinite(r.wph) ? r.wph.toFixed(1) : "-"),
        el("td", { class: "num" }, Number.isFinite(r.maxe) ? r.maxe.toFixed(3) : "-"), el("td", { class: "num" }, r.slips), el("td", {}, cb)));
    }
    box.append(t);
  }
  window.SimRuns = S.runs;

  // ------------------------------------------------------------------ exports
  async function saveFile(name, data, mime) {
    try {
      if (window.claude && window.claude.use) {
        const dl = await window.claude.use("downloads");
        if (dl) { await dl.save({ filename: name, data }); msg("exported " + name, "i"); return; }
      }
    } catch (e) { /* fall back to a link */ }
    const a = el("a", { href: URL.createObjectURL(new Blob([data], { type: mime || "text/plain" })), download: name });
    document.body.append(a); a.click(); a.remove();
    msg("exported " + name, "i");
  }
  window.saveFile = saveFile;
  function exportCSV() {
    const tool = S.tool;
    const head = "t_s,phi_deg,theta1_deg,theta2_deg,rA_mm,rB_mm,zA_mm,wafer_acc_m_s2,mu_g_m_s2";
    const rows = [];
    for (let t = 0; t <= S.simT + 1e-9; t += 0.02) {
      const p = tool.poseAt(t), P = tool.P, th = W.ikPolar(Math.max(Math.abs(P.L1 - P.L2) + 1e-6, Math.min(P.L1 + P.L2 - 1e-6, p.r[0] - P.d_w)), p.phi, P.L1, P.L2, 1);
      rows.push([t.toFixed(3), ((p.phi * 180) / Math.PI).toFixed(4), ((th[0] * 180) / Math.PI).toFixed(4), ((th[1] * 180) / Math.PI).toFixed(4), (p.r[0] * 1000).toFixed(3), p.r[1] !== undefined ? (p.r[1] * 1000).toFixed(3) : "", (p.z[0] * 1000).toFixed(3), p.acc.toFixed(5), (tool.muNow(t) * P.g).toFixed(4)].join(","));
    }
    const pl = ["t_s,wafer,station,err_r_mm,err_t_mm,awc_r_mm,awc_t_mm,mu"].concat(tool.places.filter((p) => p.t <= S.simT).map((p) => [p.t.toFixed(3), p.wafer + 1, p.station, (p.err[0] * 1000).toFixed(5), (p.err[1] * 1000).toFixed(5), p.awc ? (p.awc[0] * 1000).toFixed(5) : "", p.awc ? (p.awc[1] * 1000).toFixed(5) : "", p.mu.toFixed(3)].join(",")));
    saveFile("wafer_robot_run_" + rows.length + "_rows.csv", head + "\n" + rows.join("\n") + "\n\n" + pl.join("\n") + "\n", "text/csv");
  }
  function exportSetup() { $("#setup").value = JSON.stringify(store.overrides(), null, 1); saveFile("wafer_robot_setup.json", $("#setup").value, "application/json"); }
  function importSetup() {
    try {
      const o = JSON.parse($("#setup").value);
      for (const [k, v] of Object.entries(o)) { if (k in store.values) store.values[k] = v; else if (k in store.starts) store.starts[k] = v; }
      W.load(TABLE, store.overrides());
      document.querySelectorAll(".prow").forEach((r) => r.sync && r.sync());
      newTool(); msg("setup loaded, " + Object.keys(o).length + " values", "i");
    } catch (e) { msg("setup not loaded: " + (e.message || e), "bad"); }
  }

  // ------------------------------------------------------------------ test sequences and maintenance
  const SEQUENCES = {
    "Lot run (current setup)": () => {},
    "Pad wear: mu 0.30 to 0.22 at t = 60 s, replace pad at t = 240 s": () => { setVals({ f_mu_drop: 0.08 }, { f_mu_drop_start: 60 }); S.scheduled.push({ t: 240, fn: (tool) => { tool.actions.replace_pad = 240; } }); },
    "Pad wear: mu 0.30 to 0.18, dual-arm (wafer loss)": () => { setVals({ robot: "Dual-arm", f_mu_drop: 0.12 }, { f_mu_drop_start: 30 }); },
    "Mis-teach PM2 (+0.30, -0.15 mm), re-teach at t = 200 s": () => { setVals({ f_teach_dr: 0.30, f_teach_dt: -0.15 }, { f_teach_dr_start: 0, f_teach_dt_start: 0 }); S.scheduled.push({ t: 200, fn: (tool) => { tool.actions.reteach.PM2 = 200; } }); },
    "Off-centre wafers 0.5 mm, AWC off until t = 200 s": () => { setVals({ f_offcenter: 0.5, awc: "Off" }, { f_offcenter_start: 0 }); S.scheduled.push({ t: 200, fn: () => { store.set("awc", "On"); syncRows(); } }); },
    "Encoder drift 20 mdeg/min, re-home at t = 300 s": () => { setVals({ f_drift: 20 }, { f_drift_start: 0 }); S.scheduled.push({ t: 300, fn: (tool) => { tool.actions.rehome = 300; } }); },
    "Fast recipe: a_max 3.5 m/s^2, slip-aware planner on": () => { setVals({ a_max: 3.5, w_max: 270, slip_aware: "On" }); },
  };
  function setVals(v, starts) {
    for (const [k, x] of Object.entries(v || {})) store.values[k] = x;
    for (const [k, x] of Object.entries(starts || {})) store.starts[k] = x;
    syncRows();
  }
  function syncRows() { document.querySelectorAll(".prow").forEach((r) => r.sync && r.sync()); }
  function clearScenario() {
    for (const r of ROWS) if (r.group === "Scenario" && r.key !== "seed") { store.values[r.key] = r.value; store.starts[r.key + "_start"] = r.start; }
    S.scheduled = [];
    syncRows();
  }
  function runSequence(name) {
    clearScenario();
    for (const r of ROWS) if (r.group !== "Scenario") store.values[r.key] = r.value;
    SEQUENCES[name]();
    syncRows();
    newTool();
    S.running = true; $("#run").textContent = "Pause";
    msg("sequence: " + name, "i");
  }

  // ------------------------------------------------------------------ build the tab
  function build() {
    const panel = $("#int-panel");
    const groups = {};
    for (const r of ROWS) (groups[r.group] = groups[r.group] || []).push(r);
    const applyNow = (key, sbox) => {
      const t = S.simT;
      store.starts[key + "_start"] = Number(t.toFixed(1)); sbox.value = String(Number(t.toFixed(1)));
      if (store.values[key] === byKey[key].value) msg("set a fault value first, then Apply now", "warn");
      store.listeners.forEach((f) => f(key));
      msg(byKey[key].label + " = " + store.values[key] + " " + byKey[key].unit + " from t = " + t.toFixed(1) + " s", "i");
    };
    const order = ["Motion profile", "Contact", "Process", "Wafer centering", "Scenario", "Arm compliance", "Robot geometry", "Wafer"];
    for (const g of order) {
      const kids = groups[g].map((r) => paramRow(r, { applyNow }));
      if (g === "Scenario") {
        kids.unshift(el("div", { class: "note" }, "Faults act from their start time. Type a value, then Apply now or set a start time before Run."));
        kids.push(el("div", { class: "row buttons" },
          el("button", { onclick: () => { S.tool.actions.reteach.PM2 = S.simT; msg("PM2 re-taught at t = " + S.simT.toFixed(1) + " s", "i"); } }, "Re-teach PM2"),
          el("button", { onclick: () => { S.tool.actions.replace_pad = S.simT; msg("pad replaced at t = " + S.simT.toFixed(1) + " s", "i"); } }, "Replace pad"),
          el("button", { onclick: () => { S.tool.actions.rehome = S.simT; msg("theta re-homed at t = " + S.simT.toFixed(1) + " s", "i"); } }, "Re-home theta"),
          el("button", { onclick: () => { clearScenario(); liveUpdate("seed"); msg("scenario cleared", "i"); } }, "Clear faults")));
      }
      panel.append(fieldset(g, kids, !["Motion profile", "Scenario", "Process"].includes(g)));
    }
    panel.append(fieldset("Runs", [el("div", { id: "runs" })]));
    panel.append(fieldset("Setup (JSON)", [el("textarea", { id: "setup", rows: 4, placeholder: "Export setup writes the full parameter set here; paste one and press Load." }),
      el("div", { class: "row buttons" }, el("button", { onclick: exportSetup }, "Export setup"), el("button", { onclick: importSetup }, "Load"))], true));
    renderRuns();

    const seq = $("#seq");
    for (const k of Object.keys(SEQUENCES)) seq.append(el("option", { value: k }, k));
    $("#run").onclick = () => { if (S.tool.finished() && S.simT >= S.tool.t - 1e-9) newTool(); S.running = !S.running; $("#run").textContent = S.running ? "Pause" : "Run"; };
    $("#reset").onclick = () => { newTool(); S.running = false; $("#run").textContent = "Run"; };
    $("#estop").onclick = () => { S.running = false; $("#run").textContent = "Run"; msg("operator stop at t = " + S.simT.toFixed(1) + " s", "bad"); };
    $("#speed").onchange = (e) => (S.speed = Number(e.target.value));
    $("#viewsel").onchange = (e) => { S.view = e.target.value; $("#view3dbar").hidden = S.view !== "3d"; };
    $("#mag").onchange = (e) => (S.mag = Number(e.target.value));
    $("#seqrun").onclick = () => runSequence(seq.value);
    $("#csv").onclick = exportCSV;
    for (const b of document.querySelectorAll("#view3dbar button")) b.onclick = () => View.setView(b.dataset.v);
    View.attach3d($("#view"), () => {});
    if (window.CAD_DATA && window.Cad3D) {
      try { S.cad3d = Cad3D.create($("#view3d"), $("#view3d_ov"), window.CAD_DATA.mesh); } catch (e) { S.cad3d = null; }
      if (S.cad3d) View.attach3d($("#view3d_ov"), () => {});
    }
    document.addEventListener("keydown", (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") return;
      if (e.code === "Space") { e.preventDefault(); $("#estop").click(); }
      if (e.key === "r" || e.key === "R") $("#reset").click();
      if (e.key === "p" || e.key === "P") $("#run").click();
    });
    S.speed = Number($("#speed").value);
    newTool();
    requestAnimationFrame(frame);
  }
  window.InteractiveApp = { build, state: S, store, newTool, msg };
})();
