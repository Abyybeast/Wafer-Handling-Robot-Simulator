/* Cluster-tool views: top view (axes in mm, axis equal) and a 3D view (orthographic, MATLAB view(3) default,
 * drag to rotate, wheel to zoom), both drawn from the same scene state built from a ClusterTool and a time. */
(function (root) {
  "use strict";
  const PI = Math.PI;
  const C = { tc: "#e9edf2", wall: "#9aa5b1", pm: "#dfe6ee", ll: "#e6e1d6", chuck: "#b8c2cc", armA: "#0072BD", armB: "#D95319",
    blade: "#6e7b88", new: "#c7d3e0", proc: "#f3b26b", done: "#9fcf86", mid: "#9dc3e6", lost: "#c00000", sensor: "#c00000" };
  // dimensions of the FreeCAD model (cad/design.py), m
  const GEOM = { tcApothem: 0.38, tcWall: 0.03, valveT: 0.05, valveW: 0.46, pmIn: 0.46, pmOut: 0.94, pmW: 0.52, llIn: 0.46, llOut: 0.90, llW: 0.48,
    baseR: 0.09, link1W: 0.09, link2W: 0.07, zPlane: 0.20, slitW: 0.336 };

  // ------------------------------------------------------------ scene state at time t
  function scene(tool, t, mag) {
    const P = tool.P, pose = tool.poseAt(t);
    const st = {};
    st.pose = pose; st.t = t; st.P = P; st.tool = tool;
    st.arms = [];
    const dw = P.d_w || 0;
    for (let b = 0; b < tool.nb; b++) {
      const dir = pose.phi + b * PI;
      const rw = Math.max(Math.abs(P.L1 - P.L2) + 1e-6, Math.min(P.L1 + P.L2 - 1e-6, pose.r[b] - dw));   // wrist radius (CAD)
      const s = WaferSim.ikPolar(rw, dir, P.L1, P.L2, b === 0 ? 1 : -1) || [dir, 0];
      const el = [P.L1 * Math.cos(s[0]), P.L1 * Math.sin(s[0])];
      st.arms.push({ b, dir, r: pose.r[b], th: s, elbow: el, wristPt: [rw * Math.cos(dir), rw * Math.sin(dir)],
        wrist: [pose.r[b] * Math.cos(dir), pose.r[b] * Math.sin(dir)], z: pose.z[b] });
    }
    // wafers
    st.wafers = [];
    const stations = P.stations;
    for (const w of tool.wafers) {
      const loc = tool.waferLoc(w.id, t);
      if (!loc) continue;
      let processed = 0, inproc = false;
      for (const [, a, e] of w.pmlog) { if (e <= t) processed++; else if (a <= t) inproc = true; }
      const lastStage = tool.serial ? 3 : 1;
      const color = inproc ? C.proc : processed >= lastStage ? C.done : processed > 0 ? C.mid : C.new;
      let off = [0, 0];
      for (const [tt, p] of w.plog) { if (tt <= t) off = p; else break; }
      let x, y, z, ang;
      if (loc[0] === "blade") {
        const a = st.arms[loc[1]];
        ang = a.dir;
        const o = off;
        x = a.wrist[0] + mag * (o[0] * Math.cos(ang) - o[1] * Math.sin(ang));
        y = a.wrist[1] + mag * (o[0] * Math.sin(ang) + o[1] * Math.cos(ang));
        z = GEOM.zPlane + a.z;
      } else {
        const s = stations[loc[1]];
        ang = s.angle;
        const o = loc[0] === "PM" ? off : [0, 0];
        x = P.r_st * Math.cos(ang) + mag * (o[0] * Math.cos(ang) - o[1] * Math.sin(ang));
        y = P.r_st * Math.sin(ang) + mag * (o[0] * Math.sin(ang) + o[1] * Math.cos(ang));
        z = loc[0] === "PM" ? GEOM.zPlane : GEOM.zPlane - 0.06 + 0.01 * (loc[2] % 25) * 0.5;
      }
      const lost = tool.alarm && tool.alarm.wafers.includes(w.id) && t >= tool.alarm.t;
      st.wafers.push({ id: w.id, loc, x, y, z, color: lost ? C.lost : color, inproc, processed });
    }
    // stations
    st.pms = tool.pms.map((pm) => {
      const run = tool.pm_log.filter((r) => r[0] === pm.idx && r[2] <= t && t < r[3])[0];
      return { name: pm.name, angle: pm.angle, idx: pm.idx, run, left: run ? run[3] - t : 0 };
    });
    st.lls = tool.lls.map((ll) => {
      const cyc = tool.ll_log.filter((r) => r[0] === ll.idx && r[1] <= t && t < r[2])[0];
      let phase = "vacuum";
      if (cyc) {
        const dt = t - cyc[1];
        phase = dt < P.t_vent ? "venting" : dt < P.t_vent + P.t_atm ? "exchange" : "pumping";
      }
      const n = st.wafers.filter((w) => w.loc[0] === "LL" && w.loc[1] === ll.idx).length;
      return { name: ll.name, angle: ll.angle, idx: ll.idx, phase, n };
    });
    st.valves = {};
    for (const [idx, a, b, tv] of tool.valve_log) if (t >= a && t <= b) st.valves[idx] = Math.min(1, (t - a) / tv, (b - t) / tv);
    return st;
  }

  // ------------------------------------------------------------ top view
  function rotPts(pts, ang) { const c = Math.cos(ang), s = Math.sin(ang); return pts.map(([u, v]) => [u * c - v * s, u * s + v * c]); }
  function rectStation(r0, r1, w, ang) { return rotPts([[r0, -w / 2], [r1, -w / 2], [r1, w / 2], [r0, w / 2]], ang); }

  function drawTop(canvas, st, opts) {
    opts = opts || {};
    const P = st.P, lim = 1.2;
    const { ctx, w, h } = Plot.fit(canvas);
    const L = 50, R = 12, T = 20, B = 34;
    const pw = w - L - R, ph = h - T - B;
    let x0 = -lim * 1000, x1 = lim * 1000, y0 = -lim * 1000, y1 = lim * 1000;
    const s = Math.min(pw / (x1 - x0), ph / (y1 - y0));
    const ex = (pw / s - (x1 - x0)) / 2, ey = (ph / s - (y1 - y0)) / 2;
    x0 -= ex; x1 += ex; y0 -= ey; y1 += ey;
    const ax = Plot.drawAxes(ctx, { x: L, y: T, w: pw, h: ph }, { xlim: [x0, x1], ylim: [y0, y1], xlabel: "x (mm)", ylabel: "y (mm)",
      title: "Top view, " + P.robot.toLowerCase() + " robot", nxt: 8, nyt: 8, legend: false });
    const X = (m) => ax.X(m * 1000), Y = (m) => ax.Y(m * 1000);
    ctx.save(); ctx.beginPath(); ctx.rect(L, T, pw, ph); ctx.clip();
    const poly = (pts, fill, stroke, lw) => { ctx.beginPath(); pts.forEach(([u, v], i) => (i ? ctx.lineTo(X(u), Y(v)) : ctx.moveTo(X(u), Y(v)))); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 1; ctx.stroke(); } };
    const circ = (x, y, r, fill, stroke, lw) => { ctx.beginPath(); ctx.arc(X(x), Y(y), r * 1000 * (ax.X(1) - ax.X(0)), 0, 2 * PI); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 1; ctx.stroke(); } };
    const text = (str, x, y, col, align, bold) => { ctx.font = (bold ? "bold " : "") + "10px Helvetica, Arial"; ctx.fillStyle = col || "#262626"; ctx.textAlign = align || "center"; ctx.textBaseline = "middle"; ctx.fillText(str, X(x), Y(y)); };
    // transfer chamber (regular pentagon whose facets face the stations)
    const angs = P.stations.map((q) => q.angle);
    const pent = (ap) => { const Rv = ap / Math.cos(PI / 5); return angs.slice().sort((a, b) => a - b).map((a) => [Rv * Math.cos(a + PI / 5), Rv * Math.sin(a + PI / 5)]); };
    poly(pent(GEOM.tcApothem + GEOM.tcWall), "#c9d1da", C.wall, 1.5);
    poly(pent(GEOM.tcApothem), C.tc, C.wall, 1);
    // stations
    for (const pm of st.pms) {
      poly(rectStation(GEOM.pmIn, GEOM.pmOut, GEOM.pmW, pm.angle), C.pm, C.wall, 1.5);
      circ(P.r_st * Math.cos(pm.angle), P.r_st * Math.sin(pm.angle), 0.20, "#eef2f6", "#8c99a6");
      circ(P.r_st * Math.cos(pm.angle), P.r_st * Math.sin(pm.angle), 0.149, C.chuck, "#8c99a6");
    }
    for (const ll of st.lls) {
      poly(rectStation(GEOM.llIn, GEOM.llOut, GEOM.llW, ll.angle), ll.phase === "vacuum" ? C.ll : "#f1e6c8", C.wall, 1.5);
      circ(P.r_st * Math.cos(ll.angle), P.r_st * Math.sin(ll.angle), 0.155, null, "#a89f8a");
      const lp = [(GEOM.llOut + 0.07) * Math.cos(ll.angle), (GEOM.llOut + 0.07) * Math.sin(ll.angle)];
      text(ll.name + "  " + ll.n + " wafers", lp[0], lp[1], "#262626", "center", true);
      if (ll.phase !== "vacuum") text(ll.phase, lp[0], lp[1] - 0.045, "#b35c00");
    }
    // slit valves
    P.stations.forEach((q, i) => {
      const open = st.valves[i] || 0;
      const pts = rectStation(GEOM.tcApothem + GEOM.tcWall, GEOM.tcApothem + GEOM.tcWall + GEOM.valveT, GEOM.slitW, q.angle);
      poly(pts, open > 0.99 ? null : "rgba(90,100,110," + (0.85 - 0.75 * open).toFixed(2) + ")", "#5a646e", 1);
    });
    // AWC sensors
    if (P.awc === "On") for (const pm of st.pms) for (const sj of [P.s_sens, -P.s_sens]) {
      const c = Math.cos(pm.angle), s2 = Math.sin(pm.angle);
      circ(P.r_sens * c - sj * s2, P.r_sens * s2 + sj * c, 0.008, C.sensor);
    }
    // wafers not on a blade
    for (const wf of st.wafers) if (wf.loc[0] !== "blade") {
      if (wf.loc[0] === "LL") continue;
      circ(wf.x, wf.y, P.R_w, wf.color, "#5f6b77", 1);
      text("W" + (wf.id + 1), wf.x, wf.y, "#262626");
    }
    for (const ll of st.lls) {
      const top = st.wafers.filter((w) => w.loc[0] === "LL" && w.loc[1] === ll.idx);
      if (top.length) { const wf = top[top.length - 1]; circ(wf.x, wf.y, P.R_w, wf.color, "#5f6b77", 1); }
    }
    // robot: swing envelope of the retracted wafer (WRH-001), hub
    ctx.setLineDash([6, 4]); circ(0, 0, P.r_ret + P.R_w, null, "#0072BD", 0.8); ctx.setLineDash([]);
    circ(0, 0, GEOM.baseR, "#cfd6dd", "#7d8894", 1.2);
    st.arms.forEach((a, k) => {
      const col = k === 0 ? C.armA : C.armB;
      ctx.lineCap = "round";
      ctx.strokeStyle = col; ctx.lineWidth = GEOM.link1W * 1000 * (ax.X(1) - ax.X(0));
      ctx.beginPath(); ctx.moveTo(X(0), Y(0)); ctx.lineTo(X(a.elbow[0]), Y(a.elbow[1])); ctx.stroke();
      ctx.strokeStyle = k === 0 ? "#4DA3DB" : "#E8915F"; ctx.lineWidth = GEOM.link2W * 1000 * (ax.X(1) - ax.X(0));
      ctx.beginPath(); ctx.moveTo(X(a.elbow[0]), Y(a.elbow[1])); ctx.lineTo(X(a.wristPt[0]), Y(a.wristPt[1])); ctx.stroke();
      ctx.lineCap = "butt";
      // blade outline from the CAD (WRH-002), wrist frame: palm -40..55 mm, tines to 240 mm, width 256, gap 194
      const bl = rotPts([[-0.040, -0.128], [0.240, -0.128], [0.240, -0.097], [0.055, -0.097], [0.055, 0.097], [0.240, 0.097], [0.240, 0.128], [-0.040, 0.128]], a.dir)
        .map(([u, v]) => [u + a.wristPt[0], v + a.wristPt[1]]);
      poly(bl, C.blade, "#3b4650", 1);
      circ(a.wristPt[0], a.wristPt[1], 0.025, "#cfd6dd", "#3b4650", 1);
      circ(a.elbow[0], a.elbow[1], 0.03, "#fff", col, 2);
      text(k === 0 ? "A" : "B", a.elbow[0], a.elbow[1], col, "center", true);
    });
    for (const wf of st.wafers) if (wf.loc[0] === "blade") {
      ctx.globalAlpha = 0.9; circ(wf.x, wf.y, P.R_w, wf.color, "#33414f", 1.2); ctx.globalAlpha = 1;
      text("W" + (wf.id + 1), wf.x, wf.y, "#262626");
    }
    for (const pm of st.pms) {
      const lp = [(GEOM.pmOut + 0.05) * Math.cos(pm.angle), (GEOM.pmOut + 0.05) * Math.sin(pm.angle)];
      text(pm.name + (pm.run ? "  " + pm.left.toFixed(0) + " s left" : "  idle"), lp[0], lp[1], pm.run ? "#a0522d" : "#262626", "center", true);
    }
    ctx.restore();
    return ax;
  }

  // ------------------------------------------------------------ 3D view (orthographic, painter's algorithm)
  const cam = { az: -37.5, el: 30, zoom: 1, panx: 0, pany: 0 };
  function basis() {
    const az = (cam.az * PI) / 180, el = (cam.el * PI) / 180;
    const Rv = [Math.cos(az), Math.sin(az), 0];
    const U = [-Math.sin(az) * Math.sin(el), Math.cos(az) * Math.sin(el), Math.cos(el)];
    const D = [Math.sin(az) * Math.cos(el), -Math.cos(az) * Math.cos(el), Math.sin(el)];
    return { R: Rv, U, D };
  }
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  function nrm(p) {
    const a = [p[1][0] - p[0][0], p[1][1] - p[0][1], p[1][2] - p[0][2]], b = [p[2][0] - p[0][0], p[2][1] - p[0][1], p[2][2] - p[0][2]];
    const n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], l = Math.hypot(n[0], n[1], n[2]) || 1;
    return [n[0] / l, n[1] / l, n[2] / l];
  }
  function shade(hex, f) {
    const v = parseInt(hex.slice(1), 16), r = (v >> 16) & 255, g = (v >> 8) & 255, b = v & 255;
    return "rgb(" + Math.round(r * f) + "," + Math.round(g * f) + "," + Math.round(b * f) + ")";
  }
  function box(out, cx, cy, ang, r0, r1, w, z0, z1, col, alpha, skipTop) {
    const base = rotPts([[r0, -w / 2], [r1, -w / 2], [r1, w / 2], [r0, w / 2]], ang).map(([u, v]) => [u + cx, v + cy]);
    const lo = base.map(([u, v]) => [u, v, z0]), hi = base.map(([u, v]) => [u, v, z1]);
    out.push({ p: lo.slice().reverse(), col, alpha });
    if (!skipTop) out.push({ p: hi, col, alpha });
    for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; out.push({ p: [lo[i], lo[j], hi[j], hi[i]], col, alpha }); }
  }
  function disc(out, x, y, z, r, col, n, alpha, edge) {
    const pts = []; n = n || 28;
    for (let k = 0; k < n; k++) pts.push([x + r * Math.cos((2 * PI * k) / n), y + r * Math.sin((2 * PI * k) / n), z]);
    out.push({ p: pts, col, alpha, edge });
  }
  function cyl(out, x, y, z0, z1, r, col, n) {
    n = n || 20;
    const ring = (z) => { const a = []; for (let k = 0; k < n; k++) a.push([x + r * Math.cos((2 * PI * k) / n), y + r * Math.sin((2 * PI * k) / n), z]); return a; };
    const lo = ring(z0), hi = ring(z1);
    out.push({ p: hi, col });
    for (let k = 0; k < n; k++) { const j = (k + 1) % n; out.push({ p: [lo[k], lo[j], hi[j], hi[k]], col, flat: true }); }
  }
  function bar(out, a, b, wd, z0, z1, col) {
    const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1e-9, ang = Math.atan2(dy, dx);
    box(out, a[0], a[1], ang, -wd / 2, L + wd / 2, wd, z0, z1, col);
  }

  function draw3d(canvas, st) {
    const P = st.P;
    const { ctx, w, h } = Plot.fit(canvas);
    const polys = [];
    // floor of the transfer chamber
    const angs = P.stations.map((q) => q.angle).sort((a, b) => a - b);
    const Rv = GEOM.tcApothem / Math.cos(PI / 5);
    const tc = angs.map((a) => [Rv * Math.cos(a + PI / 5), Rv * Math.sin(a + PI / 5), 0]);
    polys.push({ p: tc.slice().reverse(), col: "#dfe5ec" });
    for (let i = 0; i < 5; i++) { const j = (i + 1) % 5; polys.push({ p: [tc[i], tc[j], [tc[j][0], tc[j][1], 0.32], [tc[i][0], tc[i][1], 0.32]], col: "#c9d3dd", alpha: 0.18, edge: "#7d8894" }); }
    for (const pm of st.pms) {
      box(polys, 0, 0, pm.angle, GEOM.pmIn, GEOM.pmOut, GEOM.pmW, 0, 0.42, "#d5dde6", 0.22, true);
      const c = [P.r_st * Math.cos(pm.angle), P.r_st * Math.sin(pm.angle)];
      cyl(polys, c[0], c[1], 0, GEOM.zPlane - 0.012, 0.16, pm.run ? "#e9b27a" : "#b8c2cc", 24);
    }
    for (const ll of st.lls) {
      box(polys, 0, 0, ll.angle, GEOM.llIn, GEOM.llOut, GEOM.llW, 0, 0.5, ll.phase === "vacuum" ? "#e3dccb" : "#f3d89a", 0.22, true);
    }
    // robot
    cyl(polys, 0, 0, 0, 0.15, GEOM.baseR, "#aeb8c2", 24);
    st.arms.forEach((a, k) => {
      const col = k === 0 ? "#0072BD" : "#D95319", zb = 0.15 + 0.03 * k;
      bar(polys, [0, 0], a.elbow, GEOM.link1W, zb, zb + 0.025, col);
      bar(polys, a.elbow, [a.wrist[0] - 0.1 * Math.cos(a.dir), a.wrist[1] - 0.1 * Math.sin(a.dir)], GEOM.link2W, zb + 0.025, zb + 0.045, col);
      box(polys, a.wrist[0], a.wrist[1], a.dir, -0.12, 0.13, 0.16, GEOM.zPlane + a.z - 0.006, GEOM.zPlane + a.z - 0.002, "#6e7b88");
    });
    for (const wf of st.wafers) {
      if (wf.loc[0] === "LL") { disc(polys, wf.x, wf.y, wf.z, P.R_w, wf.color, 28, 1, "#6b7682"); continue; }
      disc(polys, wf.x, wf.y, wf.z, P.R_w, wf.color, 36, 1, "#33414f");
    }
    // camera
    const B = basis(), Lt = [0.35, -0.5, 0.8];
    const ll = Math.hypot(...Lt), Ln = Lt.map((v) => v / ll);
    const scale = (Math.min(w, h) / 2.4) * cam.zoom, cx = w / 2 + cam.panx, cy = h / 2 + 40 + cam.pany;
    const proj = (q) => [cx + scale * dot(q, B.R), cy - scale * dot(q, B.U)];
    // grid on the floor plane and on the two back walls (MATLAB box)
    ctx.lineWidth = 1;
    const G = 1.0, step = 0.2;
    const backX = B.D[0] > 0 ? -G : G, backY = B.D[1] > 0 ? -G : G, zTop = 0.6;
    ctx.strokeStyle = "#e6e6e6"; ctx.beginPath();
    for (let v = -G; v <= G + 1e-9; v += step) {
      for (const [a, b] of [[[v, -G, 0], [v, G, 0]], [[-G, v, 0], [G, v, 0]], [[backX, v, 0], [backX, v, zTop]], [[v, backY, 0], [v, backY, zTop]]]) {
        const p1 = proj(a), p2 = proj(b); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]);
      }
    }
    for (let z = 0; z <= zTop + 1e-9; z += 0.2) for (const [a, b] of [[[backX, -G, z], [backX, G, z]], [[-G, backY, z], [G, backY, z]]]) { const p1 = proj(a), p2 = proj(b); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); }
    ctx.stroke();
    ctx.strokeStyle = "#262626"; ctx.beginPath();
    for (const [a, b] of [[[-G, -G, 0], [G, -G, 0]], [[G, -G, 0], [G, G, 0]], [[G, G, 0], [-G, G, 0]], [[-G, G, 0], [-G, -G, 0]], [[backX, backY, 0], [backX, backY, zTop]]]) { const p1 = proj(a), p2 = proj(b); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); }
    ctx.stroke();
    ctx.font = "10px Helvetica, Arial"; ctx.fillStyle = "#262626"; ctx.textAlign = "center"; ctx.textBaseline = "top";
    const frontY = -backY, frontX = -backX;
    for (let v = -G; v <= G + 1e-9; v += 0.4) {
      const px = proj([v, frontY * 1.06, 0]); ctx.fillText(String(Math.round(v * 1000)), px[0], px[1]);
      const py = proj([frontX * 1.06, v, 0]); ctx.fillText(String(Math.round(v * 1000)), py[0], py[1]);
    }
    const xl = proj([0, frontY * 1.2, 0]), yl = proj([frontX * 1.22, 0, 0]);
    ctx.fillText("x (mm)", xl[0], xl[1]); ctx.fillText("y (mm)", yl[0], yl[1]);
    // polygons far to near
    for (const q of polys) { let d = 0; for (const p of q.p) d += dot(p, B.D); q.depth = d / q.p.length; }
    polys.sort((a, b) => a.depth - b.depth);
    for (const q of polys) {
      const n = nrm(q.p), f = 0.55 + 0.45 * Math.abs(dot(n, Ln));
      ctx.beginPath();
      q.p.forEach((p, i) => { const s = proj(p); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); });
      ctx.closePath();
      ctx.globalAlpha = q.alpha === undefined ? 1 : q.alpha;
      ctx.fillStyle = shade(q.col.startsWith("#") ? q.col : "#888888", f); ctx.fill();
      ctx.globalAlpha = 1;
      if (q.edge) { ctx.strokeStyle = q.edge; ctx.lineWidth = 0.8; ctx.stroke(); }
      else if (!q.flat) { ctx.strokeStyle = "rgba(40,50,60,0.35)"; ctx.lineWidth = 0.6; ctx.stroke(); }
    }
    // labels
    ctx.font = "bold 10px Helvetica, Arial"; ctx.textBaseline = "middle";
    for (const s of st.pms.concat(st.lls)) {
      const p = proj([1.0 * Math.cos(s.angle), 1.0 * Math.sin(s.angle), 0.5]);
      ctx.fillStyle = "#262626"; ctx.fillText(s.name, p[0], p[1]);
    }
    ctx.font = "bold 10px Helvetica, Arial"; ctx.textAlign = "left"; ctx.textBaseline = "top"; ctx.fillStyle = "#262626";
    ctx.fillText("3D view (orthographic), az = " + cam.az.toFixed(1) + " deg, el = " + cam.el.toFixed(1) + " deg", 8, 6);
  }

  function attach3d(canvas, redraw) {
    let drag = null;
    canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, az: cam.az, el: cam.el, shift: e.shiftKey, px: cam.panx, py: cam.pany }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", (e) => {
      if (!drag) return;
      if (drag.shift) { cam.panx = drag.px + e.clientX - drag.x; cam.pany = drag.py + e.clientY - drag.y; }
      else { cam.az = drag.az - (e.clientX - drag.x) * 0.4; cam.el = Math.max(-5, Math.min(90, drag.el + (e.clientY - drag.y) * 0.4)); }
      redraw();
    });
    canvas.addEventListener("pointerup", () => (drag = null));
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); cam.zoom = Math.max(0.4, Math.min(4, cam.zoom * Math.exp(-e.deltaY * 0.001))); redraw(); }, { passive: false });
  }
  function setView(name) {
    if (name === "iso") Object.assign(cam, { az: -37.5, el: 30, zoom: 1, panx: 0, pany: 0 });
    if (name === "top") Object.assign(cam, { az: 0, el: 90, zoom: 1, panx: 0, pany: -40 });
    if (name === "side") Object.assign(cam, { az: 0, el: 0, zoom: 1.2, panx: 0, pany: 0 });
  }

  root.View = { scene, drawTop, draw3d, attach3d, setView, cam, COLORS: C, GEOM };
})(typeof self !== "undefined" ? self : globalThis);
