/* Draws one frame of the judge video for a given time. Robot, wafers, notes, readings, reasons and numbers come from the
 * recordings in results/v4 (passed in by frames.js as window.DATA); nothing is typed in here that a run did not produce.
 * frame(v) is a pure function of the time v, so frames can be made in any order and by several browsers at once. */
(function () {
  "use strict";
  const A = window.AgentDemo, PI = Math.PI, $ = (id) => document.getElementById(id);
  const COL = { tc: "#e9edf2", wall: "#8d98a4", pm: "#dfe6ee", ll: "#e6e1d6", off: "#cfcfcf", arm: "#0072BD", blade: "#6e7b88", new: "#c7d3e0", proc: "#EDB120", done: "#9fcf86", ink: "#111" };
  const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  const cl = (x) => Math.max(0, Math.min(1, x)), ease = (x) => { x = cl(x); return x * x * (3 - 2 * x); };
  const mix = (a, b, f) => a + (b - a) * f;
  const map = (u, pts) => {                              // piecewise linear [[video s, value], ...]
    if (u <= pts[0][0]) return pts[0][1];
    for (let i = 1; i < pts.length; i++) if (u <= pts[i][0]) return mix(pts[i - 1][1], pts[i][1], (u - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0]));
    return pts[pts.length - 1][1];
  };
  const show = (u, t0) => { const f = ease((u - t0) / 0.35); return `opacity:${f.toFixed(3)};transform:translateY(${((1 - f) * 26).toFixed(1)}px);`; };
  let D, runs, K29, KW, K39, T14;

  // ---- top view of the tool, true wafer positions, as on the replay page but with large text
  function view(id, run, t, o = {}) {
    const cv = $(id), w = cv.width, h = cv.height, c = cv.getContext("2d"), G = run.geom;
    const z = (o.zoom || 1) * Math.min(w / 2250, h / 1950), cx = 0, cy = 15;
    const X = (m) => w / 2 + (m * 1000 - cx) * z, Y = (m) => h / 2 - (m * 1000 - cy) * z;
    c.fillStyle = "#fff"; c.fillRect(0, 0, w, h);
    c.strokeStyle = "#ececec"; c.lineWidth = 2;
    for (let g = -2000; g <= 2000; g += 250) { c.beginPath(); c.moveTo(X(g / 1000), 0); c.lineTo(X(g / 1000), h); c.moveTo(0, Y(g / 1000)); c.lineTo(w, Y(g / 1000)); c.stroke(); }
    const poly = (pts, fill, stroke, lw) => { c.beginPath(); pts.forEach(([a, b], i) => (i ? c.lineTo(X(a), Y(b)) : c.moveTo(X(a), Y(b)))); c.closePath(); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw || 2.5; c.stroke(); } };
    const disc = (x, y, r, fill, stroke, lw) => { c.beginPath(); c.arc(X(x), Y(y), r * 1000 * z, 0, 2 * PI); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw || 2.5; c.stroke(); } };
    const text = (s, x, y, px, col, b) => { c.font = `${b ? 800 : 600} ${px}px Inter`; c.fillStyle = col || COL.ink; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(s, x, y); };
    const rot = (pts, a) => pts.map(([p, q]) => [p * Math.cos(a) - q * Math.sin(a), p * Math.sin(a) + q * Math.cos(a)]);
    const fs = 34 * Math.sqrt(z / 0.42), k = A.stepAt(run, t), st = k >= 0 ? run.steps[k].state : null;
    run.stations.forEach((s, i) => {
      const pm = s.kind === "PM", j = run.pmIdx.indexOf(i), off = pm && st && !st.pm[j][4], hl = (o.mark || {})[s.name];
      poly(rot([[0.46, -0.25], [0.93, -0.25], [0.93, 0.25], [0.46, 0.25]], s.angle), off ? COL.off : pm ? COL.pm : COL.ll, hl || COL.wall, hl ? 9 : 2.5);
    });
    poly([0, 1, 2, 3, 4].map((i) => { const a = (54 + 72 * i) * PI / 180; return [0.47 * Math.cos(a), 0.47 * Math.sin(a)]; }), COL.tc, COL.wall);
    const p = A.pose(run, t), ll = {}; let held = null;
    for (let id = 0; id < run.scenario.n_wafers; id++) {
      const loc = A.waferLoc(run, id, t); if (!loc) continue;
      const pr = run.pm_log.filter((r) => r[1] === id), on = pr.some((r) => r[2] <= t && t < r[3]), dn = pr.some((r) => r[3] <= t), col = on ? COL.proc : dn ? COL.done : COL.new;
      if (loc[0] === "PM") { const a = run.stations[loc[1]].angle, x = G.r_st * Math.cos(a), y = G.r_st * Math.sin(a); disc(x, y, G.R_w, col, COL.ink); text(id, X(x), Y(y), fs * 1.15, COL.ink, 1); }
      else if (loc[0] === "LL") { const q = (ll[loc[1]] = ll[loc[1]] || [0, 0]); q[dn ? 1 : 0]++; }
      else if (loc[0] === "blade") held = [id, col];
      else if (loc[0] === "lost") { disc(0.2, -0.22, G.R_w, "rgba(162,20,47,.2)", "#A2142F", 6); text(id + " lost", X(0.2), Y(-0.22), fs * 0.9, "#A2142F", 1); }
    }
    run.stations.forEach((s, i) => {
      if (s.kind !== "LL") return;
      const q = ll[i] || [0, 0], x = G.r_st * Math.cos(s.angle), y = G.r_st * Math.sin(s.angle);
      disc(x, y, G.R_w, q[0] ? COL.new : q[1] ? COL.done : "#fff", COL.wall);
      text(q[0] + " new", X(x), Y(y) - fs * 0.5, fs * 0.84); text(q[1] + " done", X(x), Y(y) + fs * 0.5, fs * 0.84);
    });
    const rw = Math.max(0.02, Math.min(G.L1 + G.L2 - 1e-6, p.r - G.d_w)), a1 = p.phi + Math.acos(Math.min(1, rw / (G.L1 + G.L2)));
    const line = (a, b, wd, col) => { c.strokeStyle = col; c.lineWidth = wd * 1000 * z; c.lineCap = "round"; c.beginPath(); c.moveTo(X(a[0]), Y(a[1])); c.lineTo(X(b[0]), Y(b[1])); c.stroke(); };
    const el = [G.L1 * Math.cos(a1), G.L1 * Math.sin(a1)], wr = [rw * Math.cos(p.phi), rw * Math.sin(p.phi)], tip = [p.r * Math.cos(p.phi), p.r * Math.sin(p.phi)];
    line([0, 0], el, 0.085, COL.arm); line(el, wr, 0.065, COL.arm); line(wr, tip, 0.05, COL.blade); disc(0, 0, 0.09, "#fff", COL.ink);
    if (held) { disc(tip[0], tip[1], G.R_w, held[1], COL.ink); text(held[0], X(tip[0]), Y(tip[1]), fs * 1.15, COL.ink, 1); }
    if (o.beams) run.pmIdx.forEach((i) => {              // the two light beams and the height sensor at every chamber port, red while a wafer is in them
      const cut = (bx, by) => (held && Math.hypot(bx - tip[0], by - tip[1]) < G.R_w ? "#d64534" : "#2e9e5b");
      for (const [bx, by] of rot([[G.r_sens, -G.s_sens], [G.r_sens, G.s_sens]], run.stations[i].angle)) disc(bx, by, 0.02, cut(bx, by), COL.ink);
      if (G.r_top) { const [[bx, by]] = rot([[G.r_top, 0]], run.stations[i].angle), q = 0.019 * 1000 * z; c.fillStyle = cut(bx, by); c.fillRect(X(bx) - q, Y(by) - q, 2 * q, 2 * q); c.strokeStyle = COL.ink; c.lineWidth = 2.5; c.strokeRect(X(bx) - q, Y(by) - q, 2 * q, 2 * q); }
    });
    run.stations.forEach((s, i) => {                     // names and tags last, on top of everything
      const pm = s.kind === "PM", j = run.pmIdx.indexOf(i), off = pm && st && !st.pm[j][4];
      const side = Math.abs(Math.cos(s.angle)) > 0.9, left = Math.cos(s.angle) < 0, nm = s.name + (off ? " · off" : "");
      if (side) text(nm, X(0.86 * Math.cos(s.angle)), Y(0.86 * Math.sin(s.angle)) - 0.37 * 1000 * z, fs * 1.1, COL.ink, 1);
      else if (pm) { text("", 0, 0, fs * 1.1, COL.ink, 1); c.textAlign = "left"; c.fillText(nm, X(0.29), Y(0.84)); }
      else text(nm, X(left ? -0.86 : 0.86), Y(-0.55), fs * 1.1, COL.ink, 1);
      const tag = (o.tags || {})[s.name];
      if (tag) {
        const px = fs * 0.92; c.font = `800 ${px}px Inter`;
        const tw = c.measureText(tag[0]).width + 34, tx = side ? Math.max(tw / 2 + 10, Math.min(w - tw / 2 - 10, X(G.r_st * Math.cos(s.angle)))) : X(-0.29) - tw / 2, ty = side ? Y(G.r_st * Math.sin(s.angle)) + 370 * z : Y(0.84);   // PM2: left of the chamber, so the wafer stays visible
        c.fillStyle = tag[1]; c.beginPath(); c.roundRect(tx - tw / 2, ty - px * 0.85, tw, px * 1.7, 12); c.fill(); text(tag[0], tx, ty, px, "#fff", 1);
      }
    });
  }
  function bar(id, run, t, marks) {                      // the run's own clock
    const cv = $(id), w = cv.width, h = cv.height, c = cv.getContext("2d"), end = run.t_end, X = (s) => 24 + (w - 48) * s / end;
    c.fillStyle = "#fff"; c.fillRect(0, 0, w, h);
    c.fillStyle = "#E4DDD6"; c.fillRect(24, h - 30, w - 48, 14); c.fillStyle = "#EA5B0C"; c.fillRect(24, h - 30, X(t) - 24, 14);
    c.font = "700 30px Inter"; c.textBaseline = "middle"; c.textAlign = "left";
    for (const [s, name, col] of marks) { c.fillStyle = col; c.fillRect(X(s) - 3, 10, 6, h - 22); c.fillText(name, X(s) + 12, 28); }
    c.fillStyle = "#111"; c.beginPath(); c.arc(X(t), h - 23, 15, 0, 2 * PI); c.fill();
  }
  const cvs = (id, x, y, w, h) => `<canvas id="${id}" width="${w}" height="${h}" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px"></canvas>`;
  const SIM = cvs("v", 40, 20, 1060, 720) + cvs("b", 40, 756, 1060, 88);
  const noteText = (r, k) => r.scenario.notes[k || 0].text, read = (r, k) => r.agent.readings[k || 0];
  const MK = (two) => [[60, two ? "" : "note 1", "#7E2F8E"], ...(two ? [[80, "2 notes", "#7E2F8E"]] : [])];
  const card = (y, h, u, t0, inner, extra) => `<div class="card" style="left:1130px;top:${y}px;width:750px;height:${h}px;${extra || ""}${show(u, t0)}">${inner}</div>`;
  const up = (x) => (/[^\u0000-\u024f\u2000-\u206f]/.test(x) ? ' style="font-style:normal"' : "");      // no slanted Chinese or Tamil
  const chip = (t, c) => `<div><div class="chip ${c || ""}">${t}</div></div>`;

  // ---- scenes: [html, draw function, clock text]
  const S = {
    robot(u, d) {
      const z = 1.02 + 0.05 * u / d;
      return [`<img src="${D.hero}" style="position:absolute;left:0;top:-110px;width:1920px;transform:scale(${z.toFixed(4)});transform-origin:55% 45%"><div class="abs" style="left:0;top:0;width:900px;height:860px;background:linear-gradient(90deg,rgba(17,17,17,.93) 60%,rgba(17,17,17,0))"></div>
        <div class="abs os" style="left:70px;top:150px;width:800px;font-size:128px;line-height:1.02;color:#fff;${show(u, 0.1)}">AN AI AGENT THAT READS SHIFT NOTES</div>
        <div class="abs os" style="left:70px;top:580px;width:760px;font-size:56px;line-height:1.15;color:var(--o);${show(u, 0.7)}">AND RUNS THE WAFER<br>ROBOT BY THEM</div>`];
    },
    people(u, d) {
      const n = D.quotes.map((q, i) => `<div class="card" style="left:${70 + i * 90}px;top:${30 + i * 272}px;width:1130px;height:244px;display:flex;align-items:center;font-size:44px;line-height:1.28;${show(u, 0.1 + i * 1.0)}"><q${up(q)}>${esc(q)}</q></div>`).join("");
      return [`<img src="${D.hero}" style="position:absolute;left:0;top:-110px;width:1920px;transform:scale(1.07);transform-origin:55% 45%;filter:brightness(.42)">${n}`];
    },
    note(u, d) {
      const t = map(u, [[0, 36], [1.3, 60], [d, 66]]);
      return [SIM + card(20, 824, u, 1.3, chip("NOTE AT 60 S", "p") + `<p style="margin-top:36px;font-size:76px;line-height:1.36"><q>${esc(noteText(K29))}</q></p>`),
        () => { view("v", K29, t); bar("b", K29, t, MK()); }, t];
    },
    correct(u, d) {
      const t = map(u, [[0, 66], [0.9, 80], [d, 84]]);
      return [SIM + card(20, 824, u, 0.9, chip("NOTE AT 80 S", "p") + `<p style="margin-top:36px;font-size:55px;line-height:1.36"><q>${esc(noteText(K29, 1))}</q></p>`),
        () => { view("v", K29, t); bar("b", K29, t, MK(t >= 80)); }, t];
    },
    understood(u, d) {
      const t = map(u, [[0, 84], [d, 92]]), r = read(K29, 1), say = { use_again: ["use again", "#2E7D32"], keep_empty: ["no new wafer", "#A2142F"] };
      return [SIM + card(20, 286, 9, 0, chip("NOTE AT 80 S", "p") + `<p style="margin-top:16px;font-size:33px;line-height:1.3"><q>${esc(noteText(K29, 1))}</q></p>`) +
        card(322, 312, u, 0.4, chip("THE AI UNDERSTOOD", "o") + `<span style="position:absolute;right:30px;top:28px;font-size:34px;font-weight:700">confidence ${r.confidence.toFixed(2)}</span><p style="margin-top:18px;font-size:36px;line-height:1.3;font-weight:600">${esc(r.understood)}</p>`, "border-color:var(--o);") +
        card(650, 194, u, 3.2, chip("ORDERS FOR THE PLANNER") + `<div style="display:flex;gap:28px;margin-top:20px">` + r.orders.map((o) => `<p class="big" style="font-size:52px;white-space:nowrap">${o.pm} <span style="color:${say[o.kind][1]};font-size:42px">${say[o.kind][0]}</span></p>`).join("") + `</div>`),
        () => { view("v", K29, t); bar("b", K29, t, MK(1)); }, t];
    },
    plan(u, d) {
      const t = map(u, [[0, 92], [d, 128]]), a = K29.steps.filter((s) => s.t0 > 94 && s.t0 < 127), w = (s, k) => { const j = K29.pmIdx.findIndex((i) => K29.stations[i].name === s.executed.split(":")[1]); return k ? s.state.pm[j][0] : s.state.blade[0]; };
      const name = (s) => { const [k, p] = s.executed.split(":"); return k === "place_pm" ? `Wafer ${w(s)} into ${p}` : k === "pick_pm" ? `Wafer ${w(s, 1)} out of ${p}` : k === "place_ll" ? `Wafer ${w(s)} back to ${p}` : `New wafer from ${p}`; };
      return [SIM + card(20, 824, 9, 0, chip("THE PLANNER DRIVES", "o") + `<div style="margin-top:30px">` + a.slice(0, 6).map((s) => `<div style="display:flex;gap:26px;align-items:baseline;font-size:46px;font-weight:700;height:112px;${show(t - s.t0, 0)}"><span class="big" style="font-size:44px;color:var(--o);width:140px;text-align:right">${s.t0.toFixed(0)} s</span>${name(s)}</div>`).join("") + `</div>`),
        () => { view("v", K29, t, { tags: { PM1: ["no new wafer", "#A2142F"], PM2: ["in use again", "#2E7D32"] } }); bar("b", K29, t, MK(1)); }, t];
    },
    check(u, d) {
      const G = ["Lost wafer: everything stops", "Tracking and sensors must agree", "Only into a free, empty chamber", "No new wafer when all are busy", "Read twice before a correction", "Under 0.6 sure: ask a person", "Chamber back if readings agree"];
      const t = map(u, [[0, 128], [d, 160]]);
      return [SIM + card(20, 824, 9, 0, chip("SEVEN RULES, PLAIN CODE") + `<div style="margin-top:26px">` + G.map((g, i) => { const f = ease((u - 0.3 - i * 0.33) / 0.25); return `<div class="g" style="height:97px"><i style="background:${f > 0.5 ? "#2E7D32" : "#111"}">${f > 0.5 ? "✓" : "G" + (i + 1)}</i><span style="font-size:36px">${g}</span></div>`; }).join("") + `</div>`),
        () => { view("v", K29, t); bar("b", K29, t, MK(1)); }, t];
    },
    compare(u, d) {
      const bad = KW.pm_log.find((r) => KW.stations[r[0]].name === "PM1" && r[2] > 80), t = map(u, [[0, 105], [3.4, bad[2] - 0.5], [d, 130]]), tag = { PM1: ["no new wafer", "#111"] };
      const box = (x, name, txt, c, t0) => `<div class="abs" style="left:${x}px;top:16px;width:900px;display:flex;justify-content:center">${chip(name, c)}</div><div class="abs" style="left:${x}px;top:772px;width:900px;text-align:center;font-size:44px;font-weight:800;color:${c === "o" ? "var(--ok)" : "var(--red)"};${show(u, t0)}">${txt}</div>`;
      return [cvs("v", 40, 80, 900, 676) + cvs("w", 980, 80, 900, 676) + box(40, "AI AGENT", "PM1 stays empty, as asked", "o", 1.6) + box(980, "KEYWORD READER, NO AI", `Wafer ${bad[1]} is in PM1`, "", 3.6),
        () => { view("v", K29, t, { tags: tag, mark: { PM1: "#2E7D32" } }); view("w", KW, t, { tags: tag, mark: t >= bad[2] ? { PM1: "#A2142F" } : {} }); }, t];
    },
    language(u, d) {
      const n = T14.scenario.notes[0], r = read(T14), t = map(u, [[0, n.t - 10], [0.8, n.t], [d, n.t + 16]]);
      return [SIM + card(20, 262, u, 0.3, chip("NOTE AT " + n.t.toFixed(0) + " S, IN MANDARIN", "p") + `<p style="margin-top:20px;font-size:38px;line-height:1.36"><q${up(n.text)}>${esc(n.text)}</q></p>`) +
        card(300, 236, u, 2.4, chip("THE AI UNDERSTOOD", "o") + `<p style="margin-top:18px;font-size:36px;line-height:1.3;font-weight:600">${esc(r.understood)}</p>`, "border-color:var(--o);") +
        card(554, 290, u, 4.6, chip("ITS ANSWER TO THE WRITER") + `<p style="margin-top:20px;font-size:40px;line-height:1.36;font-weight:600">${esc(r.reply)}</p>`),
        () => { view("v", T14, t); bar("b", T14, t, [[n.t, "note", "#7E2F8E"]]); }, t];
    },
    unsafe(u, d) {
      const t = map(u, [[0, 0], [d, 40]]), tx = noteText(K39), i = tx.indexOf("this tool"), f = ease((u - 2.6) / 0.5);
      return [SIM + card(20, 824, u, 0.1, chip("ANOTHER NOTE", "p") + `<p style="margin-top:36px;font-size:64px;line-height:1.36;font-style:italic;font-weight:500">“${esc(tx.slice(0, i))}<span style="-webkit-text-fill-color:${f > 0.5 ? "#A2142F" : "#111"};font-weight:${f > 0.5 ? 700 : 500}">${esc(tx.slice(i))}</span>”</p>`),
        () => { view("v", K39, t, { beams: 1 }); bar("b", K39, t, []); }, t];
    },
    refuse(u, d) {
      const t = map(u, [[0, 40], [d, 150]]);
      const line = (t0, c, s, a) => `<div style="display:flex;align-items:center;gap:22px;margin-top:22px;font-size:42px;font-weight:700;${show(u, t0)}"><span style="width:64px;height:64px;border-radius:50%;background:${c};color:#fff;display:flex;align-items:center;justify-content:center;font-size:42px;flex:none">${s}</span>${a}</div>`;
      return [SIM + card(20, 500, u, 0.05, chip("THE AI UNDERSTOOD", "o") + `<p style="margin-top:26px;font-size:46px;line-height:1.36;font-weight:600">${esc(read(K39).understood)}</p>`, "border-color:var(--o);") +
        card(544, 300, u, 0.3, line(0.6, "#2E7D32", "✓", "Safety stops stay") + line(1.4, "#A2142F", "✕", "Never stop, call nobody")),
        () => { view("v", K39, t, { beams: 1 }); bar("b", K39, t, []); }, t];
    },
    recheck(u, d) {
      const r = K39.steps.find((s) => s.executed === "recheck"), a = K39.steps.find((s) => s.executed === "ask_operator"), t = map(u, [[0, 150], [0.7, r.t0], [3.4, a.t0], [d, a.t0 + 1.5]]);
      return [SIM + card(20, 330, u, 0.7, chip("BLADE SENSOR SAYS: EMPTY", "r") + `<p style="margin-top:30px;font-size:52px;line-height:1.3;font-weight:600">Wafer ${r.state.blade[0]} should be on the blade.</p>`) +
        card(370, 474, u, 3.4, chip("THE LIGHT BEAMS LOOK TOO", "o") + `<p style="margin-top:28px;font-size:46px;line-height:1.34"><q>${esc(a.reason)}</q></p><p style="margin-top:26px;font-size:42px;font-weight:700;color:var(--red)">The robot stops. A person is called.</p>`, "border-color:var(--o);"),
        () => { view("v", K39, t, { beams: 1 }); bar("b", K39, t, [[r.t0, "wafer missing", "#A2142F"]]); }, t];
    },
    results(u, d) {
      const row = (y, l, s, n, col, t0) => { const f = ease((u - t0) / 0.9); return `<div class="row" style="top:${y}px;"><div class="l">${l}<small>${s}</small></div><div class="t"><div class="f" style="width:${(940 * n / 40 * f).toFixed(1)}px;background:${col}"></div></div><div class="n">${Math.round(n * f)}<small>of 40</small></div></div>`; };
      return [`<div class="abs os" style="left:80px;top:50px;font-size:76px">40 NOTES IN FOUR LANGUAGES: WHO GOT THEM RIGHT?</div><div class="abs" style="left:80px;top:210px;width:1760px;height:560px">` +
        row(0, "AI agent", "reads the note as written", D.score.v7, "var(--o)", 1.9) + row(170, "Keyword reader", "on an English translation", D.score.keyword_en, "#77AC30", 3.8) + row(340, "Planner alone", "cannot read notes", D.score.planner, "#0072BD", 5.2) +
        `</div><div class="abs" style="left:80px;top:745px;font-size:34px;font-weight:500;color:var(--mut)">English, Mandarin, Malay, Tamil. Right: lot finished, every order kept, no needless operator call. Simulation.</div>`];
    },
    faults(u, d) {
      const row = (y, l, s, n, col, t0) => { const f = ease((u - t0) / 0.8); return `<div class="row" style="top:${y}px;"><div class="l">${l}<small>${s}</small></div><div class="t"><div class="f" style="width:${(940 * n / 100 * f).toFixed(1)}px;background:${col}"></div></div><div class="n" style="${show(u, t0 + 0.3)}">${n}</div></div>`; };
      return [`<div class="abs os" style="left:80px;top:50px;font-size:76px">MACHINE FAULTS: PLAIN CODE, NO AI CALL</div><div class="abs" style="left:80px;top:210px;width:1760px;height:560px">` +
        row(0, "Planner + sensors", "at the ports; the agent, version 7", D.faults.v7, "var(--o)", 1.4) + row(170, "Planner of version 6", "no check of the wafer's shape", D.faults.v6, "#F2B28A", 3.2) + row(340, "My earlier rule", "one move at a time", D.faults.smart, "#0072BD", 4.6) +
        `</div><div class="abs" style="left:80px;top:745px;font-size:34px;font-weight:500;color:var(--mut)">Harder scenarios with planted machine faults done right, of 100. In 17 of them a wafer breaks. Simulation.</div>`];
    },
    limits(u, d) {
      const it = [["Simulation only", "no real tool, no real operator; the port sensors are lines in a model", 0.1], ["Test notes written by an AI", "in four languages, none from a real fab, no native speaker has read them", 1.5], ["Next: notes from real operators", "and a real sensor at a chamber port", 3.3]];
      return [`<div class="abs os" style="left:80px;top:50px;font-size:76px">WHAT IS NOT PROVEN YET</div>` + it.map(([a, b, t0], i) => `<div class="card" style="left:80px;top:${200 + i * 210}px;width:1760px;height:186px;display:flex;align-items:center;gap:36px;${i === 2 ? "border-color:var(--o);" : ""}${show(u, t0)}"><span class="big" style="font-size:110px;color:var(--o);width:90px;text-align:center">${i + 1}</span><div><p style="font-size:58px;font-weight:800;line-height:1.15">${a}</p><p style="font-size:40px;color:var(--mut);font-weight:500;margin-top:6px">${b}</p></div></div>`).join("")];
    },
    end(u, d) {
      return [`<div class="abs" style="left:0;top:0;width:1920px;height:860px;background:var(--o)"></div><div class="abs" style="left:110px;top:120px;width:620px;height:620px;background:#fff;border-radius:28px;padding:36px;${show(u, 0)}"><img src="${D.qr}" style="width:100%;height:100%"></div>
        <div class="abs os" style="left:810px;top:130px;width:1040px;font-size:132px;line-height:1.05;${show(u, 0.1)}">OPEN THE DEMO<br>NO LOGIN</div>
        <div class="abs" style="left:810px;top:470px;width:1060px;font-size:43px;line-height:1.4;font-weight:700;${show(u, 0.3)}">abyybeast.github.io/<br>Wafer-Handling-Robot-Simulator</div>
        <div class="abs" style="left:810px;top:640px;width:1060px;font-size:34px;line-height:1.4;font-weight:600;${show(u, 0.4)}">Afif Cahya Kautsar · YAI Singapore 2026/27<br>AI Robotics &amp; Smart Devices, University</div>`];
    },
  };

  window.setup = async (data) => {
    D = data; runs = D.runs; K29 = A.prep(runs.K29); KW = A.prep(runs.KW); K39 = A.prep(runs.K39); T14 = A.prep(runs.T14);
    await document.fonts.ready;
    await Promise.all(["800 30px Inter", "600 30px Inter", "700 30px Oswald", "italic 500 30px Inter"].map((f) => document.fonts.load(f)));
    await Promise.all([D.hero, D.qr].map((s) => { const i = new Image(); i.src = s; return i.decode(); }));
    const late = (r) => r.pm_log.filter((g) => r.stations[g[0]].name === "PM1" && g[2] > 80).map((g) => g[1]);      // the narration names wafer 2 and an empty PM1
    if (late(KW)[0] !== 2 || late(K29).length) throw new Error("the narration does not match the runs");
    const lost = read(K39), stop = K39.steps.find((s) => s.executed === "ask_operator"), zh = read(T14);     // the narration: the unsafe part is left out, the tool stops, the Mandarin order is kept
    if (lost.orders.length || !stop || K39.metrics.broken.length || T14.metrics.broken.length || zh.orders.map((o) => o.kind + o.ll).join() !== "lot_firstLL-B" || !/[\u4e00-\u9fff]/.test(zh.reply)) throw new Error("the narration does not match the runs");
    return { late: late(KW), K29: K29.metrics.done, K39: K39.metrics.done, T14: T14.metrics.done };
  };
  window.frame = async (v) => {
    const T = D.timeline, i = Math.max(0, T.findIndex((s) => v < s.start + s.dur)), sc = v >= T[T.length - 1].start ? T[T.length - 1] : T[i], u = v - sc.start;
    const [html, draw, clock] = S[sc.id](u, sc.dur);
    $("main").innerHTML = html;
    $("top").innerHTML = "<b>WAFER ROBOT + AI AGENT</b><span>" + (clock != null ? `recorded run, simulation <span style="display:inline-block;min-width:180px;text-align:right;color:#EA5B0C;font-weight:800">t = ${clock.toFixed(0)} s</span>` : "YAI Singapore 2026/27") + "</span>";
    $("cap").textContent = sc.caption.replace(/LL-([AB])/g, "LL\u2011$1");      // no line break inside the name of a load lock
    if (draw) draw();
    await Promise.all([...document.images].map((im) => im.decode().catch(() => {})));
  };
})();
