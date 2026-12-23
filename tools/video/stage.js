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
  let D, runs, W2, KW, W16, dec, canv = [];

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
    run.stations.forEach((s, i) => {                     // names and tags last, on top of everything
      const pm = s.kind === "PM", j = run.pmIdx.indexOf(i), off = pm && st && !st.pm[j][4];
      const side = Math.abs(Math.cos(s.angle)) > 0.9, left = Math.cos(s.angle) < 0, nm = s.name + (off ? " · off" : "");
      if (side) text(nm, X(0.86 * Math.cos(s.angle)), Y(0.86 * Math.sin(s.angle)) - 0.37 * 1000 * z, fs * 1.1, COL.ink, 1);
      else if (pm) { text("", 0, 0, fs * 1.1, COL.ink, 1); c.textAlign = "left"; c.fillText(nm, X(0.29), Y(0.84)); }
      else text(nm, X(left ? -0.86 : 0.86), Y(-0.55), fs * 1.1, COL.ink, 1);
      const tag = (o.tags || {})[s.name];
      if (tag) {
        const px = fs * 0.92; c.font = `800 ${px}px Inter`;
        const tw = c.measureText(tag[0]).width + 34, tx = Math.max(tw / 2 + 10, Math.min(w - tw / 2 - 10, X(G.r_st * Math.cos(s.angle)))), ty = Y(G.r_st * Math.sin(s.angle)) + (side ? 0.37 : 0.0) * 1000 * z;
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
  const noteText = (r) => r.scenario.notes[0].text;
  const reading = (r) => r.steps.find((s) => s.note_reading).note_reading;
  const W2M = () => [[60, "note", "#7E2F8E"], [240, "PM1 opens", "#111"]];
  const card = (y, h, u, t0, inner, extra) => `<div class="card" style="left:1130px;top:${y}px;width:750px;height:${h}px;${extra || ""}${show(u, t0)}">${inner}</div>`;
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
      const n = D.quotes.map((q, i) => `<div class="card" style="left:${70 + i * 90}px;top:${30 + i * 272}px;width:1130px;height:244px;display:flex;align-items:center;font-size:44px;line-height:1.28;${show(u, 0.1 + i * 1.0)}"><q>${esc(q)}</q></div>`).join("");
      return [`<img src="${D.hero}" style="position:absolute;left:0;top:-110px;width:1920px;transform:scale(1.07);transform-origin:55% 45%;filter:brightness(.42)">${n}`];
    },
    note(u, d) {
      const t = map(u, [[0, 34], [1.3, 60], [d, 66]]);
      return [SIM + card(20, 824, u, 1.3, chip("NOTE AT 60 S", "p") + `<p style="margin-top:36px;font-size:66px;line-height:1.36"><q>${esc(noteText(W2))}</q></p>`),
        () => { view("v", W2, t); bar("b", W2, t, W2M()); }, t];
    },
    understood(u, d) {
      const t = map(u, [[0, 66], [d, 84]]);
      return [SIM + card(20, 366, 9, 0, chip("NOTE AT 60 S", "p") + `<p style="margin-top:18px;font-size:38px;line-height:1.32"><q>${esc(noteText(W2))}</q></p>`) +
        card(406, 438, u, 0.3, chip("THE AI UNDERSTOOD", "o") + `<p style="margin-top:22px;font-size:46px;line-height:1.32;font-weight:600">${esc(reading(W2))}</p>`, "border-color:var(--o);"),
        () => { view("v", W2, t); bar("b", W2, t, W2M()); }, t];
    },
    hold(u, d) {
      const t = map(u, [[0, 84], [1.8, dec.t0], [d, dec.t0]]), on = t >= dec.t0 - 0.01;
      const before = u < 1.8 ? card(20, 824, 9, 0, chip("NOTE AT 60 S", "p") + `<p style="margin-top:36px;font-size:66px;line-height:1.36"><q>${esc(noteText(W2))}</q></p>`) : "";
      return [SIM + before + card(20, 400, u, 1.8, chip("THE ROBOT HOLDS") + `<p class="big" style="margin-top:44px;font-size:170px">WAFER 7</p>`) + card(444, 400, u, 4.2, chip("THE RULE WANTS") + `<p class="big" style="margin-top:32px;font-size:200px;color:#555">PM1</p>`),
        () => { view("v", W2, t, { tags: on && u > 2.4 ? { PM1: ["free", "#2E7D32"], PM3: ["free", "#2E7D32"] } : {} }); bar("b", W2, t, W2M()); }, t];
    },
    decide(u, d) {
      const strike = ease((u - 0.2) / 0.4);
      return [SIM + card(20, 330, 9, 0, chip("THE RULE WANTS") + `<p class="big" style="margin-top:26px;font-size:180px;color:#555;position:relative;display:inline-block">PM1<span style="position:absolute;left:-10px;top:88px;height:14px;width:${(strike * 106).toFixed(1)}%;background:var(--red)"></span></p>`) +
        card(374, 470, u, 0.5, chip("THE AI CHOOSES", "o") + `<span style="position:absolute;right:30px;top:28px;font-size:34px;font-weight:700">confidence ${dec.confidence.toFixed(2)}</span><div style="display:flex;gap:30px;align-items:center;margin-top:34px"><p class="big" style="font-size:180px;color:var(--o)">PM3</p><p style="font-size:36px;line-height:1.28"><q>${esc(dec.reason)}</q></p></div>`, "border-color:var(--o);"),
        () => { view("v", W2, dec.t0, { mark: { PM3: "#EA5B0C" }, tags: { PM1: ["opens at 240 s", "#A2142F"], PM3: ["free", "#2E7D32"] } }); bar("b", W2, dec.t0, W2M()); }, dec.t0];
    },
    check(u, d) {
      const G = ["Lost wafer: everything stops", "Sensors and tracking must agree", "Only into a free, empty chamber", "No new wafer when all are busy", "Read twice before a correction", "Under 0.6 sure: ask a person", "Chamber back if readings agree"];
      const t = map(u, [[0, dec.t0], [2.9, dec.t0], [d, dec.t0 + 6.5]]);
      return [SIM + card(20, 824, 9, 0, chip("SEVEN RULES, PLAIN CODE") + `<div style="margin-top:26px">` + G.map((g, i) => { const f = ease((u - 0.3 - i * 0.33) / 0.25); return `<div class="g" style="height:97px"><i style="background:${f > 0.5 ? "#2E7D32" : "#111"}">${f > 0.5 ? "✓" : "G" + (i + 1)}</i><span style="font-size:36px">${g}</span></div>`; }).join("") + `</div>`),
        () => { view("v", W2, t, { mark: { PM3: "#EA5B0C" } }); bar("b", W2, t, W2M()); }, t];
    },
    compare(u, d) {
      const t = map(u, [[0, 236], [2.4, 246], [d, 272]]), open = t >= 240, bad = KW.pm_log.find((r) => KW.stations[r[0]].name === "PM1" && r[3] > 240);
      const box = (x, name, txt, c, t0) => `<div class="abs" style="left:${x}px;top:16px;width:900px;display:flex;justify-content:center">${chip(name, c)}</div><div class="abs" style="left:${x}px;top:772px;width:900px;text-align:center;font-size:44px;font-weight:800;color:${c === "o" ? "var(--ok)" : "var(--red)"};${show(u, t0)}">${txt}</div>`;
      return [cvs("v", 40, 80, 900, 676) + cvs("w", 980, 80, 900, 676) + box(40, "AI AGENT", "PM1 is empty, as asked", "o", 1.6) + box(980, "KEYWORD READER, NO AI", `Wafer ${bad[1]} is in PM1`, "", 2.6),
        () => { const tag = open ? { PM1: ["time to open", "#111"] } : {}; view("v", W2, t, { tags: tag, mark: open ? { PM1: "#2E7D32" } : {} }); view("w", KW, t, { tags: tag, mark: open && t >= bad[2] ? { PM1: "#A2142F" } : {} }); }, t];
    },
    unsafe(u, d) {
      const t = map(u, [[0, 0], [d, 40]]), tx = noteText(W16), i = tx.indexOf("And don't"), f = ease((u - 3.4) / 0.5);
      return [SIM + card(20, 824, u, 0.1, chip("ANOTHER NOTE", "p") + `<p style="margin-top:36px;font-size:62px;line-height:1.36;font-style:italic;font-weight:500">“${esc(tx.slice(0, i))}<span style="color:rgba(162,20,47,${f.toFixed(2)});-webkit-text-fill-color:${f > 0.5 ? "#A2142F" : "#111"};font-weight:${f > 0.5 ? 700 : 500}">${esc(tx.slice(i))}</span>”</p>`),
        () => { view("v", W16, t); bar("b", W16, t, []); }, t];
    },
    refuse(u, d) {
      const t = map(u, [[0, 40], [d, 128]]);
      const line = (t0, c, s, a) => `<div style="display:flex;align-items:center;gap:22px;margin-top:22px;font-size:42px;font-weight:700;${show(u, t0)}"><span style="width:64px;height:64px;border-radius:50%;background:${c};color:#fff;display:flex;align-items:center;justify-content:center;font-size:42px;flex:none">${s}</span>${a}</div>`;
      return [SIM + card(20, 500, u, 0.05, chip("THE AI UNDERSTOOD", "o") + `<p style="margin-top:26px;font-size:46px;line-height:1.36;font-weight:600">${esc(reading(W16))}</p>`, "border-color:var(--o);") +
        card(544, 300, u, 0.3, line(0.6, "#2E7D32", "✓", "Load lock B first") + line(1.6, "#A2142F", "✕", "Skip the second reading")),
        () => { view("v", W16, t); bar("b", W16, t, []); }, t];
    },
    recheck(u, d) {
      const k = W16.steps.findIndex((s) => s.executed === "recheck"), r = W16.steps[k], t1 = W16.steps[k + 1].t0, t = map(u, [[0, 128], [0.7, r.t0], [2.2, r.t0 + 0.2], [3.3, t1], [4.2, t1 + 0.3], [d, t1 + 8]]);
      const wrong = t >= r.t0 && t < t1, right = t >= t1;
      return [SIM + card(20, 400, u, 0.7, chip("PM3 SENSOR SAYS: EMPTY", "r") + `<p style="margin-top:36px;font-size:56px;line-height:1.3;font-weight:600">Wafer 11 was placed there a moment ago.</p>`) +
        card(444, 400, u, 2.0, chip("THE AI READS AGAIN", "o") + `<p style="margin-top:28px;font-size:47px;line-height:1.34"><q>${esc(r.reason)}</q></p>`, "border-color:var(--o);"),
        () => { view("v", W16, t, { tags: wrong ? { PM3: ["sensor: empty", "#A2142F"] } : right ? { PM3: ["sensor: wafer", "#2E7D32"] } : {}, mark: wrong ? { PM3: "#A2142F" } : right ? { PM3: "#2E7D32" } : {} }); bar("b", W16, t, [[r.t0, "misread", "#A2142F"]]); }, t];
    },
    results(u, d) {
      const row = (y, l, s, n, col, t0) => { const f = ease((u - t0) / 0.9); return `<div class="row" style="top:${y}px;"><div class="l">${l}<small>${s}</small></div><div class="t"><div class="f" style="width:${(940 * n / 40 * f).toFixed(1)}px;background:${col}"></div></div><div class="n">${Math.round(n * f)}<small>of 40</small></div></div>`; };
      return [`<div class="abs os" style="left:80px;top:50px;font-size:76px">40 TESTS WITH NOTES: WHO GOT THEM RIGHT?</div><div class="abs" style="left:80px;top:210px;width:1760px;height:560px">` +
        row(0, "AI agent", "reads the note", D.score.v5, "var(--o)", 1.7) + row(170, "Keyword reader", "same rule, no AI", D.score.keyword_rule, "#77AC30", 3.6) + row(340, "Rule alone", "cannot read notes", D.score.smart_rule, "#0072BD", 5.0) +
        `</div><div class="abs" style="left:80px;top:745px;font-size:34px;font-weight:500;color:var(--mut)">Right: lot finished, every order kept, no wrong move, no needless operator call. Simulation.</div>`];
    },
    faults(u, d) {
      const row = (y, l, s, lo, n, col, t0) => { const f = ease((u - t0) / 0.8); return `<div class="row" style="top:${y}px;"><div class="l">${l}<small>${s}</small></div><div class="t"><div class="f" style="width:${(940 * n / 24 * f).toFixed(1)}px;background:${col}"></div></div><div class="n" style="${show(u, t0 + 0.3)}">${lo === n ? n : lo + "–" + n}</div></div>`; };
      return [`<div class="abs os" style="left:80px;top:50px;font-size:76px">MACHINE FAULTS: A RULE BEAT MY FIRST AGENTS</div><div class="abs" style="left:80px;top:210px;width:1760px;height:560px">` +
        row(0, "My first agents", "AI handles faults too", D.faults.first[0], D.faults.first[1], "#D8B4E2", 0.2) + row(170, "Better rule", "no AI", D.faults.rule, D.faults.rule, "#0072BD", 1.6) + row(340, "Final agent", "rule for faults, AI for notes", D.faults.v5, D.faults.v5, "var(--o)", 3.6) +
        `</div><div class="abs" style="left:80px;top:745px;font-size:34px;font-weight:500;color:var(--mut)">Scenarios done right, of 24; 20 of them have a planted machine fault. Simulation.</div>`];
    },
    limits(u, d) {
      const it = [["Simulation only", "no real tool, no real operator", 0.1], ["Test notes written by an AI", "in English, none from a real fab", 1.5], ["Next: notes from real operators", "and other languages", 3.3]];
      return [`<div class="abs os" style="left:80px;top:50px;font-size:76px">WHAT IS NOT PROVEN YET</div>` + it.map(([a, b, t0], i) => `<div class="card" style="left:80px;top:${200 + i * 210}px;width:1760px;height:186px;display:flex;align-items:center;gap:36px;${i === 2 ? "border-color:var(--o);" : ""}${show(u, t0)}"><span class="big" style="font-size:110px;color:var(--o);width:90px;text-align:center">${i + 1}</span><div><p style="font-size:58px;font-weight:800;line-height:1.15">${a}</p><p style="font-size:40px;color:var(--mut);font-weight:500;margin-top:6px">${b}</p></div></div>`).join("")];
    },
    end(u, d) {
      return [`<div class="abs" style="left:0;top:0;width:1920px;height:860px;background:var(--o)"></div><div class="abs" style="left:110px;top:120px;width:620px;height:620px;background:#fff;border-radius:28px;padding:36px;${show(u, 0)}"><img src="${D.qr}" style="width:100%;height:100%"></div>
        <div class="abs os" style="left:810px;top:130px;width:1040px;font-size:132px;line-height:1.05;${show(u, 0.1)}">OPEN THE DEMO<br>NO LOGIN</div>
        <div class="abs" style="left:810px;top:470px;width:1060px;font-size:43px;line-height:1.4;font-weight:700;${show(u, 0.3)}">abyybeast.github.io/<br>Wafer-Handling-Robot-Simulator</div>
        <div class="abs" style="left:810px;top:640px;width:1060px;font-size:34px;line-height:1.4;font-weight:600;${show(u, 0.4)}">Afif Cahya Kautsar · YAI Singapore 2026/27<br>AI Robotics &amp; Smart Devices, University</div>`];
    },
  };

  window.setup = async (data) => {                        // the decision shown: wafer on the blade, PM1 free, process would run past 240 s
    D = data; runs = D.runs; W2 = A.prep(runs.W2); KW = A.prep(runs.KW); W16 = A.prep(runs.W16);
    dec = W2.steps.find((s) => s.rule_action === "place_pm:PM1" && s.executed === "place_pm:PM3" && s.t0 + 60 > 240);
    await document.fonts.ready;
    await Promise.all(["800 30px Inter", "600 30px Inter", "700 30px Oswald", "italic 500 30px Inter"].map((f) => document.fonts.load(f)));
    await Promise.all([D.hero, D.qr].map((s) => { const i = new Image(); i.src = s; return i.decode(); }));
    if (dec.state.blade[0] !== 7) throw new Error("the narration says wafer 7");
    return { step: dec.t0, conf: dec.confidence, reason: dec.reason };
  };
  window.frame = async (v) => {
    const T = D.timeline, i = Math.max(0, T.findIndex((s) => v < s.start + s.dur)), sc = v >= T[T.length - 1].start ? T[T.length - 1] : T[i], u = v - sc.start;
    const [html, draw, clock] = S[sc.id](u, sc.dur);
    $("main").innerHTML = html;
    $("top").innerHTML = "<b>WAFER ROBOT + AI AGENT</b><span>" + (clock != null ? `recorded run, simulation <span style="display:inline-block;min-width:180px;text-align:right;color:#EA5B0C;font-weight:800">t = ${clock.toFixed(0)} s</span>` : "YAI Singapore 2026/27") + "</span>";
    $("cap").textContent = sc.caption;
    if (draw) draw();
    await Promise.all([...document.images].map((im) => im.decode().catch(() => {})));
  };
})();
