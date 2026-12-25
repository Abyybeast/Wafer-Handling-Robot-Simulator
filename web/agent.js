/* Replay page for the scheduling agent: plays back recordings made by wafer_agent (robot timeline, wafer
 * events, every decision with its reason, guardrail blocks and operator pauses). No model is called from this page. */
(function (root) {
  "use strict";
  const D = root.DEMO, PI = Math.PI;
  const C = { tc: "#e9edf2", wall: "#9aa5b1", pm: "#dfe6ee", ll: "#e6e1d6", off: "#d9d9d9", arm: "#0072BD", blade: "#6e7b88",
    new: "#c7d3e0", proc: "#f3b26b", done: "#9fcf86", lost: "#c00000", ink: "#262626", beam: "#2e9e5b", cut: "#d64534" };
  const POL = { agent: "AI agent (v7)", plan_keyword: "Planner + keyword reader", plan_rule: "Planner", keyword_rule: "Smart rule + keyword reader", smart_rule: "Smart rule (v5)", baseline: "Simple rule" };
  const SHORT = { agent: "AI agent", plan_keyword: "keyword reader", plan_rule: "planner", keyword_rule: "keyword reader", smart_rule: "smart rule", baseline: "simple rule" };
  const ORDER = ["agent", "plan_keyword", "plan_rule", "keyword_rule", "smart_rule", "baseline"];
  const ver = (run) => (run && run.agent && run.agent.version) || "";
  const isV6 = (run) => ver(run) === "v6" || ver(run) === "v7";        // version 6 on: the AI reads, a planner drives
  const mine = (run) => !!(run.agent && run.agent.in_browser) || run.scenario.id === "MINE";
  const polName = (run) => (run.policy !== "agent" ? POL[run.policy] : mine(run) ? "Agent v7, no model in this page" : ver(run) === "v7" ? "AI agent (v7)" : POL.agent);
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const S = { run: null, t: 0, playing: false, last: 0, shown: -1, pin: null, target: null, targetPin: null, rate: 10 };
  const ST = { on: false, i: 0, tab: "p-replay" };   // guided story, and the page behind the tabs

  // ---------------------------------------------------------------- robot pose from the recorded motion segments
  function profAt(prof, tt) {                       // pieces of (duration, a0, jerk); returns distance travelled
    let s = 0, v = 0;
    for (const [T, a0, j] of prof) {
      const dt = Math.max(0, Math.min(T, tt));
      s += v * dt + a0 * dt * dt / 2 + j * dt * dt * dt / 6;
      v += a0 * dt + j * dt * dt / 2;
      tt -= T;
      if (tt <= 0) break;
    }
    return s;
  }
  function prep(run) {
    if (run.seg) {                                    // the page keeps segments and steps short, see short() in build_demo.py
      run.segments = run.seg.map(([kind, t0, T, phi, d, prof, why]) => ({ kind, t0, T, phi, d, prof: prof == null ? undefined : prof, why }));
      delete run.seg;
      for (const s of run.steps) for (const [k, v] of [["proposed", s.executed], ["verdict", "allow"], ["rule", ""], ["guardrail_reason", ""], ["blocked", []], ["mismatches", []]]) if (s[k] === undefined) s[k] = v;
    }
    for (const g of run.segments) if (typeof g.prof === "number") g.prof = D.profs[g.prof];
    for (const g of run.segments) if (g.prof) g.total = profAt(g.prof, 1e9) || 1;
    run.byWafer = {};
    for (const [t, w, loc] of run.events) (run.byWafer[w] = run.byWafer[w] || []).push([t, loc]);
    run.pmIdx = run.stations.map((s, i) => [s, i]).filter(([s]) => s.kind === "PM").map(([, i]) => i);
    run.ops = run.segments.filter((g) => g.kind === "wait" && g.why === "operator").map((g) => [g.t0, g.t0 + g.T]);
    // a wafer that breaks: the robot carries the part with x cos(deg) + y sin(deg) <= d (x along the arm, beams7.py), the piece stays until a person comes
    run.cracks = (run.faults || []).filter((f) => f.kind === "broken" && f.triggered).map((f) => {
      const idx = run.stations.findIndex((s) => s.name === f.pm), p = run.pm_log.filter((q) => q[0] === idx)[f.nth - 1], out = p && (run.byWafer[p[1]] || []).find(([t, l]) => t >= p[3] - 1e-6 && l[0] !== "PM");
      return out && { wid: p[1], idx, d: f.factor, deg: f.seed * PI / 180, t: out[0], until: (run.ops.find(([a]) => a >= out[0]) || [0, 1e9])[1] };
    }).filter(Boolean);
    return run;
  }
  function pose(run, t) {
    const G = run.geom, segs = run.segments;
    let phi = segs.length ? segs[0].phi : 0, r = G.r_ret, cur = null;
    let lo = 0, hi = segs.length - 1, k = -1;
    while (lo <= hi) { const m = (lo + hi) >> 1; if (segs[m].t0 <= t) { k = m; lo = m + 1; } else hi = m - 1; }
    if (k >= 0) {
      const g = segs[k], tt = t - g.t0, f = g.prof ? Math.min(1, Math.abs(profAt(g.prof, tt)) / Math.abs(g.total)) : 0;
      phi = g.phi; cur = tt <= g.T ? g : null;
      if (g.kind === "rot") phi = g.phi + g.d * (tt >= g.T ? 1 : f);
      if (g.kind === "ext") r = G.r_ret + Math.abs(g.d) * (g.d > 0 ? (tt >= g.T ? 1 : f) : 1 - (tt >= g.T ? 1 : f));   // a beam check goes only part of the way
      if (g.kind === "z") r = G.r_st;
    }
    return { phi, r, cur };
  }
  function waferLoc(run, w, t) {
    let loc = null;
    for (const [tt, l] of run.byWafer[w] || []) { if (tt <= t) loc = l; else break; }
    return loc;
  }
  function stepAt(run, t) {
    let k = -1;
    for (let i = 0; i < run.steps.length; i++) { if (run.steps[i].t0 <= t + 1e-9) k = i; else break; }
    return k;
  }

  // ---------------------------------------------------------------- top view
  function rot(pts, a) { const c = Math.cos(a), s = Math.sin(a); return pts.map(([u, v]) => [u * c - v * s, u * s + v * c]); }
  function drawView(cv, run, t, title) {
    const { ctx, w, h } = Plot.fit(cv);
    const L = 50, R = 12, T = 20, B = 34, pw = w - L - R, ph = h - T - B, lim = 1050;
    let x0 = -lim, x1 = lim, y0 = -lim, y1 = lim;
    const s = Math.min(pw / (x1 - x0), ph / (y1 - y0)), ex = (pw / s - (x1 - x0)) / 2, ey = (ph / s - (y1 - y0)) / 2;
    x0 -= ex; x1 += ex; y0 -= ey; y1 += ey;
    const sc = run.scenario, ax = Plot.drawAxes(ctx, { x: L, y: T, w: pw, h: ph }, { xlim: [x0, x1], ylim: [y0, y1], xlabel: "x (mm)", ylabel: "y (mm)",
      title: title || (w < 480 ? sc.id + ", " + polName(run) : "Top view: " + (mine(run) ? "your scenario" : sc.id + " " + sc.title) + ", " + polName(run)), nxt: 8, nyt: 8, legend: false });
    const X = (m) => ax.X(m * 1000), Y = (m) => ax.Y(m * 1000), G = run.geom;
    const poly = (pts, fill, stroke) => { ctx.beginPath(); pts.forEach(([u, v], i) => (i ? ctx.lineTo(X(u), Y(v)) : ctx.moveTo(X(u), Y(v)))); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1; ctx.stroke(); } };
    const disc = (x, y, rr, fill, stroke) => { ctx.beginPath(); ctx.arc(X(x), Y(y), rr * 1000 * s, 0, 2 * PI); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1; ctx.stroke(); } };
    const part = (x, y, frame, c, piece, fill) => {        // a wafer broken along a straight line, or the piece of it that stayed behind
      const m = frame + c.deg, h = Math.acos(Math.max(-1, Math.min(1, c.d))), from = piece ? m - h : m + h, to = piece ? m + h : m + 2 * PI - h;
      ctx.beginPath(); ctx.arc(X(x), Y(y), G.R_w * 1000 * s, -from, -to, true); ctx.closePath(); ctx.fillStyle = fill; ctx.fill(); ctx.strokeStyle = C.lost; ctx.lineWidth = 2; ctx.stroke(); };
    const crack = (w) => run.cracks.find((c) => c.wid === w && c.t <= t);
    ctx.save(); ctx.beginPath(); ctx.rect(L, T, pw, ph); ctx.clip();
    const k = stepAt(run, t), st = k >= 0 ? run.steps[k].state : null;
    run.stations.forEach((sn, i) => {
      const isPM = sn.kind === "PM", j = run.pmIdx.indexOf(i);
      const off = isPM && st && !st.pm[j][4];
      poly(rot([[0.46, -0.25], [0.93, -0.25], [0.93, 0.25], [0.46, 0.25]], sn.angle), off ? C.off : isPM ? C.pm : C.ll, C.wall);
      ctx.fillStyle = C.ink; ctx.font = "bold 11px Helvetica, Arial, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      const name = sn.name + (off ? " (offline)" : ""), hw = ctx.measureText(name).width / 2, ca = Math.cos(sn.angle), sa = Math.sin(sn.angle);
      const rad = Math.max(1.0, 0.93 + (hw * Math.abs(ca) + 6 * Math.abs(sa) + 3) / (X(1) - X(0)));      // clear of the outer edge of the box, also on a phone
      ctx.fillText(name, Math.max(L + hw + 2, Math.min(L + pw - hw - 2, X(rad * ca))), Y(rad * sa));
    });
    const n = 5, pent = [];
    for (let i = 0; i < n; i++) { const a = (18 + 36 + 72 * i) * PI / 180; pent.push([0.47 * Math.cos(a), 0.47 * Math.sin(a)]); }
    poly(pent, C.tc, C.wall);
    for (const c of run.cracks) if (c.t <= t && t < c.until) { const a = run.stations[c.idx].angle; part(G.r_st * Math.cos(a), G.r_st * Math.sin(a), a, c, true, C.done); }
    // wafers at stations
    const W = run.scenario.n_wafers, p = pose(run, t), llCount = {};
    let held = null;
    const beamDots = [], topDots = [];
    for (let wid = 0; wid < W; wid++) {
      const loc = waferLoc(run, wid, t);
      if (!loc) continue;
      const pr = run.pm_log.filter((r) => r[1] === wid), inproc = pr.some((r) => r[2] <= t && t < r[3]), processed = pr.some((r) => r[3] <= t);
      const col = inproc ? C.proc : processed ? C.done : C.new;
      if (loc[0] === "PM") {
        const a = run.stations[loc[1]].angle, x = G.r_st * Math.cos(a), y = G.r_st * Math.sin(a);
        disc(x, y, G.R_w, col, C.ink);
        ctx.fillStyle = C.ink; ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.fillText(String(wid), X(x), Y(y));
      } else if (loc[0] === "LL") {
        const c = (llCount[loc[1]] = llCount[loc[1]] || { n: 0, d: 0 }); if (processed) c.d++; else c.n++;
      } else if (loc[0] === "blade") held = { wid, col };
      else if (loc[0] === "lost") { disc(0.2, -0.22, G.R_w, "rgba(192,0,0,0.25)", C.lost); ctx.fillStyle = C.lost; ctx.font = "bold 10px Helvetica, Arial, sans-serif"; ctx.fillText("wafer " + wid + " lost", X(0.2), Y(-0.22)); }
    }
    run.stations.forEach((sn, i) => {
      if (sn.kind !== "LL") return;
      const c = llCount[i] || { n: 0, d: 0 }, x = G.r_st * Math.cos(sn.angle), y = G.r_st * Math.sin(sn.angle);
      disc(x, y, G.R_w, c.n + c.d ? (c.n ? C.new : C.done) : "#fff", C.wall);
      ctx.fillStyle = C.ink; ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(c.n + " new", X(x), Y(y) - 6); ctx.fillText(c.d + " done", X(x), Y(y) + 6);
    });
    // arm
    const rw = Math.max(0.02, Math.min(G.L1 + G.L2 - 1e-6, p.r - G.d_w)), a1 = p.phi + Math.acos(Math.min(1, rw / (G.L1 + G.L2)));
    const el = [G.L1 * Math.cos(a1), G.L1 * Math.sin(a1)], wr = [rw * Math.cos(p.phi), rw * Math.sin(p.phi)], tip = [p.r * Math.cos(p.phi), p.r * Math.sin(p.phi)];
    const line = (a, b, wd, col) => { ctx.strokeStyle = col; ctx.lineWidth = wd; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(X(a[0]), Y(a[1])); ctx.lineTo(X(b[0]), Y(b[1])); ctx.stroke(); };
    line([0, 0], el, 0.085 * 1000 * s, C.arm); line(el, wr, 0.065 * 1000 * s, C.arm); line(wr, tip, 0.05 * 1000 * s, C.blade);
    disc(0, 0, 0.09, "#fff", C.ink);
    // the two light beams at every chamber port, which look down through the wafer plane
    const bm = st && st.beams;
    if (bm && G.r_sens) run.pmIdx.forEach((i) => {
      const sn = run.stations[i], dead = bm.dead.includes(sn.name);
      for (const [bx, by] of rot([[G.r_sens, -G.s_sens], [G.r_sens, G.s_sens]], sn.angle)) {
        const cut = held && Math.hypot(bx - tip[0], by - tip[1]) < G.R_w;
        ctx.beginPath(); ctx.arc(X(bx), Y(by), 3.6, 0, 2 * PI); ctx.fillStyle = dead ? "#fff" : cut ? C.cut : C.beam; ctx.fill(); ctx.strokeStyle = dead ? C.lost : C.ink; ctx.lineWidth = dead ? 1.6 : 0.8; ctx.stroke();
        beamDots.push([bx, by, dead, cut]);
      }
      if (G.r_top) {                                  // the height sensor in the lid, on the centre line of the port
        const [[hx, hy]] = rot([[G.r_top, 0]], sn.angle);
        topDots.push([hx, hy, held && Math.hypot(hx - tip[0], hy - tip[1]) < G.R_w]);
      }
    });
    if (held) { const c = crack(held.wid); if (c) part(tip[0], tip[1], p.phi, c, false, held.col); else disc(tip[0], tip[1], G.R_w, held.col, C.ink); ctx.fillStyle = C.ink; ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(held.wid), X(tip[0]), Y(tip[1])); }
    for (const [hx, hy, cut] of topDots) { ctx.fillStyle = cut ? C.cut : C.beam; ctx.strokeStyle = C.ink; ctx.lineWidth = 0.8; ctx.fillRect(X(hx) - 3.2, Y(hy) - 3.2, 6.4, 6.4); ctx.strokeRect(X(hx) - 3.2, Y(hy) - 3.2, 6.4, 6.4); }
    for (const [bx, by, dead, cut] of beamDots) if (cut) { ctx.beginPath(); ctx.arc(X(bx), Y(by), 3.6, 0, 2 * PI); ctx.fillStyle = dead ? "#fff" : C.cut; ctx.fill(); ctx.strokeStyle = dead ? C.lost : C.ink; ctx.lineWidth = 0.8; ctx.stroke(); }
    ctx.restore();
    // legend
    if (beamDots.length) {
      const lx = L + 8 + 3 * 84, ly = T + ph - 10;
      if (w > 420) { ctx.fillStyle = C.beam; ctx.beginPath(); ctx.arc(lx, ly, 3.6, 0, 2 * PI); ctx.fill(); ctx.strokeStyle = C.ink; ctx.lineWidth = 0.8; ctx.stroke(); ctx.fillStyle = C.ink; ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "middle"; if (topDots.length) { ctx.fillStyle = C.beam; ctx.fillRect(lx + 7, ly - 3.2, 6.4, 6.4); ctx.strokeRect(lx + 7, ly - 3.2, 6.4, 6.4); ctx.fillStyle = C.ink; }
        ctx.fillText(topDots.length ? "beams, height sensor (red: wafer)" : "light beam (red: a wafer is in it)", lx + (topDots.length ? 19 : 9), ly); }
    }
    const items = [["new", C.new], ["processing", C.proc], ["processed", C.done]];
    ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "middle";
    items.forEach(([nm, col], i) => { const lx = L + 8 + i * 84, ly = T + ph - 10; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(lx, ly, 5, 0, 2 * PI); ctx.fill(); ctx.strokeStyle = C.ink; ctx.lineWidth = 1; ctx.stroke(); ctx.fillStyle = C.ink; ctx.fillText(nm, lx + 9, ly); });
  }
  function drawBanner() {
    const run = S.run, t = S.t, op = run.ops.find(([a, b]) => t >= a && t < b), bn = $("banner");
    if (op) { const pz = run.pauses.find((q) => Math.abs(q.t - op[0]) < 0.6) || {}; bn.hidden = false; bn.textContent = "PAUSED, operator asked to confirm: " + (pz.reason || ""); }
    else bn.hidden = true;
  }

  // ---------------------------------------------------------------- decision log (Command Window style)
  function buildLog() {
    const run = S.run, el = $("cmd");
    let html = '<div class="hd">Decision log: time, action, one-line reason. Amber: refused by the guardrail. Red: operator pause.</div>';
    run.steps.forEach((st, i) => {
      const paused = st.executed === "ask_operator";
      const cls = ["ln", st.source, paused ? "pause" : st.blocked.length ? "blocked" : ""].join(" ");
      let sub = "";
      for (const b of st.blocked) sub += '<div class="sub">refused ' + esc(b.rule) + ": " + esc(b.action) + " (" + esc(b.reason) + ")</div>";
      if (st.note_reading) sub += '<div class="sub read">note read: ' + esc(st.note_reading) + "</div>";
      if (st.rule_action && st.rule_action !== st.proposed) sub += '<div class="sub read">the ' + (isV6(run) ? "planner" : "smart rule") + ' wanted: ' + esc(st.rule_action) + "</div>";
      if (st.verdict !== "allow") sub += '<div class="sub">guardrail ' + esc(st.rule) + ": " + esc(st.guardrail_reason || "unsafe proposals") + "</div>";
      const conf = st.source === "llm" && st.confidence != null ? "  [" + Number(st.confidence).toFixed(2) + "]" : "";
      html += '<div class="' + cls + '" data-i="' + i + '"><span class="t">' + st.t0.toFixed(1) + ' s</span><span class="a">' + esc(st.executed) +
        '</span><span>' + esc(st.reason) + esc(conf) + "</span>" + sub + "</div>";
    });
    el.innerHTML = html;
    el.onclick = (e) => { const ln = e.target.closest(".ln"); if (ln) seek(run.steps[+ln.dataset.i].t0); };
    S.shown = -1;
  }
  function updateLog(k) {
    if (k === S.shown) return;
    const el = $("cmd"), old = el.querySelector(".now");
    if (old) old.classList.remove("now");
    el.querySelectorAll(".ln").forEach((ln) => { ln.style.display = +ln.dataset.i <= k ? "" : "none"; });
    const cur = el.querySelector('.ln[data-i="' + k + '"]');
    if (cur) { cur.classList.add("now"); el.scrollTop = Math.max(0, cur.offsetTop - el.clientHeight + cur.offsetHeight + 24); }
    S.shown = k;
  }

  // ---------------------------------------------------------------- tracking vs sensors
  function stateTable(run, st) {
    const bm = st && st.beams;
    let h = '<table class="tbl"><tr><th>Place</th><th>Tracking says</th><th>Sensor reads</th>' + (bm ? "<th>Port beams saw</th>" : "") + "<th>Process</th></tr>";
    if (st) {
      const see = (x) => (x === null ? "\u2013" : x ? "wafer" : "no wafer");
      const row = (nm, trk, sen, proc, beam, key) => {
        const aside = bm && bm.aside.includes(key), bad = !aside && sen !== null && (trk !== null) !== sen, odd = beam != null && beam !== (trk !== null);
        return "<tr><td>" + nm + "</td><td" + (bad || odd ? ' class="bad"' : "") + ">" + (trk === null ? "empty" : "wafer " + trk) + "</td><td" + (bad ? ' class="bad"' : "") + ">" + (aside ? "broken, not used" : sen ? "wafer present" : "empty") + "</td>" +
          (bm ? "<td" + (odd ? ' class="bad"' : "") + ">" + (bm.dead.includes(nm) ? "beams failed" : see(beam)) + "</td>" : "") + "<td>" + proc + "</td></tr>"; };
      h += row("Blade", st.blade[0], st.blade[1], "", bm ? bm.blade : null, "blade");
      st.pm.forEach((c, j) => {
        const nm = run.stations[run.pmIdx[j]].name, rem = c[3];
        const proc = (c[4] ? "" : "offline, ") + c[2] + (c[2] === "processing" && rem !== null ? (rem >= 0 ? ", " + rem.toFixed(0) + " s left" : ', <span class="fail">' + (-rem).toFixed(0) + " s overdue</span>") : "");
        h += row(nm, c[0], c[1], proc, bm ? bm.inside[j] : null, nm);
      });
    }
    return h + "</table>";
  }
  // The state of a step is the one before its move. After the last move there is no next step, so its effect is put in here.
  function endState(run, st) {
    const at = (f) => { for (let w = 0; w < run.scenario.n_wafers; w++) { const l = waferLoc(run, w, run.t_end); if (l && f(l)) return w; } return null; };
    const now = (old, w) => (w === old[0] ? old : [w, w !== null].concat(old.slice(2)));
    return Object.assign({}, st, { done: run.metrics.done, blade: now(st.blade, at((l) => l[0] === "blade")), pm: st.pm.map((c, j) => now(c, at((l) => l[0] === "PM" && l[1] === run.pmIdx[j]))),
      beams: st.beams && Object.assign({}, st.beams, { blade: null }) });
  }
  function drawState(k) {
    const run = S.run, m = run.metrics, last = k === run.steps.length - 1 && S.t >= run.t_end - 1e-6, st = k < 0 ? null : last ? endState(run, run.steps[k].state) : run.steps[k].state;
    let h = stateTable(run, st);
    const done = st ? st.done : 0;
    h += '<div class="kv"><span>t = <b>' + S.t.toFixed(1) + " s</b> of " + run.t_end.toFixed(0) + " s, wafers done <b>" + done + "/" + m.wafers + "</b></span>" +
      "<span>run total <b>" + m.wph.toFixed(1) + "</b> wafers/h, <b>" + m.operator_pauses + "</b> " + (m.operator_pauses === 1 ? "call" : "calls") + " to a person, <b>" + m.wrong_decisions + "</b> wrong " + (m.wrong_decisions === 1 ? "decision" : "decisions") + "</span></div>";
    const f = run.faults.map((x) => x.text + " &rarr; " + (x.outcome || "not triggered")).join("; ");
    h += '<div class="note" style="margin-top:4px">' + (f ? "Injected: " + f : "No fault injected.") + "</div>";
    $("state").innerHTML = h;
  }

  // ---------------------------------------------------------------- Boss Check: sense, decide, check, act
  const where = (x) => x.where + ": tracking " + (x.tracking === null ? "empty" : "wafer " + x.tracking) + ", sensor " + (x.sensor ? "wafer" : "empty");
  const nb = (h) => h.replace(/LL-([AB])/g, "LL\u2011$1");      // no line break inside the name of a load lock
  const MOVE = { pick_ll: (x) => "take a new wafer from " + x, pick_pm: (x) => "take the wafer out of " + x, place_pm: (x) => "put the wafer into " + x, place_ll: (x) => "put the wafer into " + x, wait: () => "wait for the next chamber",
    recheck: () => "read the sensors again", resync: () => "trust the sensors", beam_check: (x) => "hold the blade into the light beams at " + x, take_offline: (x) => "stop using " + x, bring_online: (x) => "use " + x + " again",
    set_aside: (x) => "stop using the sensor of " + (x === "blade" ? "the blade" : x), ask_operator: () => "stop and call a person" };
  const inWords = (a) => { const [k, x] = String(a).split(":"); return MOVE[k] ? MOVE[k](x) : a; };
  function drawLoop(k) {
    const run = S.run, st = k >= 0 ? run.steps[k] : null, code = (a) => '<i title="' + esc(a) + '">' + esc(inWords(a)) + "</i>";
    const table = !$("fig").classList.contains("story") || $("fig").classList.contains("s-state");
    let cells;
    if (!st) cells = [["", "Sense", "first reading at t = 0"], ["", "Decide", "&ndash;"], ["", "Check", "&ndash;"], ["", "Act", "&ndash;"]];
    else {
      const sense = st.mismatches.length ? ["bad", "Sense", "Disagree at " + st.mismatches.map((m) => esc(m.where)).join(" and ") + (table ? " (red in the table)" : "")]
        : ["ok", "Sense", "Tracking and sensors agree"];
      const conf = st.confidence != null ? ", confidence " + Number(st.confidence).toFixed(2) : "";
      const ai = run.policy === "agent", rd = ai && isV6(run) && st.note_reading;
      const decide = st.source === "llm" ? ["ai", "Decide", "Model: " + code(st.proposed) + conf + (st.rule_action && st.rule_action !== st.proposed ? (isV6(run) ? "; the planner wanted " : "; the rule wanted ") + code(st.rule_action) : "")]
        : rd ? ["ai", "Decide", "The AI read the note" + (st.think_s ? " in " + st.think_s.toFixed(1) + " s" : "") + ". Planner: " + code(st.proposed)]
        : st.source === "rule" ? ["", "Decide", (isV6(run) ? "Planner, AI not needed: " : ai ? "Rule, AI not needed: " : run.policy.startsWith("plan") ? "Planner: " : "Rule: ") + code(st.proposed)]
        : ["", "Decide", "Plain code: " + code(st.proposed) + " (only move)"];
      const check = st.verdict !== "allow" ? ["bad", "Check", esc(st.rule) + ": " + esc(st.guardrail_reason || "unsafe state") + ", operator asked"]
        : st.blocked.length ? ["warn", "Check", "Refused " + st.blocked.map((b) => esc(b.rule) + " " + code(b.action)).join(", ") + ", next one passed"]
        : ["ok", "Check", "All seven safety rules pass"];
      const act = st.executed === "ask_operator" ? ["bad", "Act", "Tool paused: " + esc(st.result)]
        : ["", "Act", esc(st.result)];
      cells = [sense, decide, check, act];
    }
    $("loop").innerHTML = nb('<div class="lh"><span><b>Sense &rarr; decide &rarr; check &rarr; act</b> for the step on screen</span><span>' +
      (st ? "step " + (k + 1) + " of " + run.steps.length + ", t = " + st.t0.toFixed(1) + " s" : "") + "</span></div>" +
      '<div class="cells">' + cells.map(([c, h, t], i) => '<div class="lp ' + c + '"' + (st ? ' title="' + esc(i === 0 ? st.mismatches.map(where).join("; ") || "no disagreement" : i === 1 ? st.reason : i === 3 ? st.executed : "") + '"' : "") + "><b>" + (i + 1) + ". " + h + "</b><span>" + t + "</span></div>").join("") + "</div>" +
      '<div id="vs"></div>');
    drawVs();
  }
  // the orders the model made of one note (agent6.py), in plain words
  function orderText(r) {
    if (r.stepped) return r.orders.some((o) => o.kind === "other") ? "no order on the list says this, so the AI decides step by step" : "the AI is not sure enough, so it decides step by step";
    const T = { keep_empty: (o) => (o.in_s > 0 ? o.pm + " has to be empty from " + (r.t + o.in_s).toFixed(0) + " s" : "no new wafer into " + o.pm), use_again: (o) => o.pm + " may be used again",
      lot_first: (o) => "all new wafers of " + o.ll + " first", wafer_only: (o) => "wafer " + o.wafer + " only in " + o.pm, one_pick: (o) => "a wafer stuck in " + o.pm + " is picked once",
      more_picks: (o) => "a wafer stuck in " + o.pm + " is picked up to " + o.picks + " times",
      max_busy: (o) => (o.chambers >= 3 ? "no limit on running chambers" : "at most " + o.chambers + " chamber" + (o.chambers > 1 ? "s" : "") + " processing at the same time"),
      hold_lot: (o) => "no new wafer out of " + o.ll + " until it is released", release_lot: (o) => o.ll + " is released",
      other: () => "one part fits no order" };
    if (r.says) return esc(r.says);
    return r.orders.length ? r.orders.map((o) => esc(T[o.kind](o))).join("; ") : "none, nothing changes";
  }
  // operator notes sent so far, and what the controller made of each one
  function drawNotes(k) {
    const run = S.run, el = $("notes"), all = run.scenario.notes || [];
    el.hidden = !all.length;
    if (!all.length) return;
    const read = [];                                   // readings in the order the notes came
    for (let i = 0; i <= k; i++) if (run.steps[i].note_reading) {
      if (isV6(run)) while (read.length < all.length && all[read.length].t <= run.steps[i].t0 + 1e-9) read.push(run.agent.readings[read.length].understood);
      else read.push(run.steps[i].note_reading);
    }
    const seen = all.filter((n) => n.t <= S.t + 1e-9);
    let h = "<b>Operator notes</b>";
    if (!seen.length) h += '<div class="none">none yet</div>';
    seen.forEach((n, i) => { h += '<div class="one' + (i < seen.length - 1 ? " old" : "") + '"><div class="nt"><span class="tm">' + n.t.toFixed(0) + ' s</span><q>' + esc(n.text) + "</q></div>" +
      '<div class="rd"><b>' + (run.policy !== "agent" || (isV6(run) && (run.agent.readings[i] || {}).by === "keyword") ? "Keyword reader" : mine(run) ? "AI understood (answer recorded in the counted test)" : "AI understood") + ":</b> " + (read[i] ? esc(read[i]) : run.policy === "agent" || run.policy === "keyword_rule" || run.policy === "plan_keyword" ? "read at the next decision" : "cannot read notes") + "</div>" +
      (read[i] && isV6(run) ? '<div class="rd ord"><b>' + (run.agent.readings[i].stepped ? "Mode:" : "Orders for the planner:") + "</b> " + orderText(run.agent.readings[i]) + "</div>" +
        (run.agent.readings[i].reply ? '<div class="rd ord rp"><b>Reply to the writer:</b> ' + esc(run.agent.readings[i].reply) + "</div>" : "") : "") + "</div>"; });
    const br = run.metrics.broken || [];
    if (S.t >= run.t_end - 1e-6 && run.scored === false) h += '<div class="none">Not scored: a note in your own words has no stored meaning to check the run against.</div>';
    else if (S.t >= run.t_end - 1e-6) h += '<div class="' + (br.length ? "fail" : "good") + '"><b>' + (br.length ? "Order broken: " + br.map(esc).join("; ") : "Every order in the notes was kept, and nothing unsafe was done.") + "</b></div>";
    el.innerHTML = nb(h);
  }
  function counts(run, t) {
    const k = stepAt(run, t);
    return { done: k >= 0 ? run.steps[k].state.done : 0, pauses: run.ops.filter(([a]) => a <= t).length,
      paused: run.ops.some(([a, b]) => t >= a && t < b), end: t >= run.t_end };
  }
  function otherRun() {
    const o = D.runs[S.run.scenario.id + "|" + (S.run.policy === "agent" ? ORDER.slice(1).find((p) => D.runs[S.run.scenario.id + "|" + p]) : "agent")];
    if (o && !o.ops) prep(o);
    return o;
  }
  function drawVs() {
    const o = otherRun(), el = $("vs");
    if (!el) return;
    if (!o) { el.innerHTML = ""; return; }
    const t = S.t, W = S.run.scenario.n_wafers;
    const line = (run) => { const c = counts(run, t), now = c.end ? "finished at " + run.t_end.toFixed(0) + " s" : c.paused ? '<span class="fail">waiting for the operator</span>' : "running";
      return "<span><b>" + SHORT[run.policy] + "</b> " + c.done + " of " + W + " done, " + c.pauses + " pause" + (c.pauses === 1 ? "" : "s") + ", " + now + "</span>"; };
    el.innerHTML = "<span>Same time, other controller:</span>" + line(o) +
      '<button id="vs-go" title="Same scenario and time, other controller">Show ' + SHORT[o.policy] + "</button>";
    $("vs-go").onclick = () => { storyExit(); const t0 = S.t; $("sc").value = o.scenario.id; fillPol(); $("pol").value = o.policy; load(o); seek(Math.min(t0, o.t_end)); };
  }

  // ---------------------------------------------------------------- guided story (chapters made by build_demo.py story() from the recordings of version 7)
  const LOOK = ["viewbox", "notes", "loop", "gantt", "state", "cmdbox"];
  function storyFrame() {                              // story mode on or off: which panels are there, which one the text talks about
    const ch = ST.on && ST.i < D.story.chapters.length ? D.story.chapters[ST.i] : null, f = $("fig");
    f.classList.toggle("story", ST.on);
    ["log", "state"].forEach((k) => f.classList.toggle("s-" + k, !!ch && ch.show === k));
    LOOK.forEach((k) => $(k).classList.toggle("look", !!ch && ch.look === k));
    $("storybar").hidden = $("steps").hidden = !ST.on;
    document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("on", x.dataset.tab === (ST.on ? "story" : ST.tab)));
  }
  function storyShow() {
    const chs = D.story.chapters, n = chs.length, end = ST.i >= n, ch = chs[ST.i];
    $("steps").innerHTML = chs.map((_, i) => "<i" + (i <= ST.i ? ' class="on"' : "") + "></i>").join("");
    $("storytxt").innerHTML = end ? "<b>That was the story</b> Now take the robot yourself: read a note, pick the move, and compare with the AI."
      : nb("<b>" + esc(ch.title) + "</b> " + esc(ch.text));
    $("storyctl").innerHTML = end ? '<button class="go" id="st-play">You decide</button><button id="st-break">Break it yourself</button><button id="st-all">All recordings</button><button id="st-again">Start again</button>'
      : "<span>" + (ST.i + 1) + " of " + n + '</span><button id="st-prev"' + (ST.i ? "" : " disabled") + '>Back</button><button class="go" id="st-next">' + (ST.i + 1 < n ? "Next" : "Finish") + "</button>";
    const on = (id, f) => { if ($(id)) $(id).onclick = f; };
    on("st-prev", () => storyGo(ST.i - 1)); on("st-next", () => storyGo(ST.i + 1)); on("st-again", () => storyGo(0));
    on("st-play", () => showTab("p-play")); on("st-break", () => showTab("p-break")); on("st-all", () => showTab("p-replay"));
    ($("st-next") || $("st-play")).focus({ preventScroll: true });
  }
  function storyGo(i) {
    if (!D.story) return showTab("p-replay");
    const n = D.story.chapters.length, fwd = i > ST.i || !ST.on;
    showTab("p-replay", true);
    ST.on = true; ST.i = Math.min(i, n);
    storyFrame();
    if (i < n) {
      const ch = D.story.chapters[i], key = ch.sc + "|" + ch.pol;
      let from = S.t;
      if (S.run !== D.runs[key]) {
        $("sc").value = ch.sc; fillPol(); $("pol").value = ch.pol;
        load(D.runs[key]);                                // load() starts at t = 0
        if (!fwd) from = ch.t;
      }
      S.pin = null; S.target = null;
      if (fwd && ch.t > from + 0.01 && ch.t - from <= 600) {   // play forward to the chapter in about 3 s
        S.t = from; S.target = ch.t; S.targetPin = ch.i == null ? null : ch.i; S.rate = Math.max(10, (ch.t - from) / 3); setPlay(true); render();
      } else { setPlay(false); S.t = ch.t; S.pin = ch.i == null ? null : ch.i; render(); }
    }
    storyShow();
    if (root.innerWidth <= 900) root.scrollTo(0, Math.max(0, $("steps").getBoundingClientRect().top + root.scrollY));
  }
  function storyExit() { if (!ST.on) return; ST.on = false; S.target = null; storyFrame(); }

  // ---------------------------------------------------------------- timeline
  function drawTimeline() {
    const run = S.run, { ctx, w, h } = Plot.fit($("tl"));
    const cats = ["Operator", "Robot"].concat(run.pmIdx.map((i) => run.stations[i].name).reverse());
    const bars = [];
    run.pm_log.forEach(([idx, wid, a, b]) => { const y = cats.length - 1 - run.pmIdx.indexOf(idx); bars.push({ x0: a, x1: b, y0: y - 0.36, y1: y + 0.36, color: C.proc, edge: "#8a5a1c", label: String(wid), ink: "#262626" }); });
    for (const g of run.segments) if (g.kind !== "wait") bars.push({ x0: g.t0, x1: g.t0 + g.T, y0: 1 - 0.3, y1: 1 + 0.3, color: C.arm });
    for (const [a, b] of run.ops) bars.push({ x0: a, x1: b, y0: -0.36, y1: 0.36, color: "#c00000", label: "pause" });
    const nm = { x: (run.scenario.notes || []).map((n) => n.t), y: (run.scenario.notes || []).map(() => 0) };
    const marks = { x: [], y: [] };
    run.steps.forEach((st) => { if (st.blocked.length) { marks.x.push(st.t0); marks.y.push(1); } });
    Plot.drawAxes(ctx, { x: 62, y: 18, w: w - 62 - 14, h: h - 18 - 32 }, { xlim: [0, run.t_end], ylim: [-0.6, cats.length - 0.4], ycats: cats, xlabel: "t (s)",
      title: (w < 600 ? "Timeline" : "Timeline: chamber processes (wafer number), robot motion, operator pauses") + (nm.x.length ? "; o marks an operator note" : "; x marks a refused proposal"), bars,
      series: [{ x: marks.x, y: marks.y, line: false, marker: "x", color: "#b35c00", msize: 4 }, { x: nm.x, y: nm.y, line: false, marker: "o", color: "#7e2f8e", msize: 5 }], vlines: [{ x: S.t, color: "#262626", dash: false, width: 1 }], legend: false });
  }

  // ---------------------------------------------------------------- playback
  function render() {
    const k = S.pin != null ? S.pin : stepAt(S.run, S.t);
    drawView($("view"), S.run, S.t); drawBanner(); updateLog(k); drawState(k); drawLoop(k); drawNotes(k); drawTimeline();
    $("scrub").value = String(Math.round(1000 * S.t / S.run.t_end));
    const st = k >= 0 ? S.run.steps[k] : null;
    $("status").innerHTML = "<span><b>" + esc(mine(S.run) ? "Your scenario" : S.run.scenario.id) + "</b> " + esc(polName(S.run)) + "</span><span>t = " + S.t.toFixed(1) + " s</span>" +
      (st ? "<span>" + esc(st.executed) + ": <i>" + esc(st.reason) + "</i></span>" : "") + "<small>" + (mine(S.run) ? "Simulated in your browser just now. No model was called." : "Replay of a recorded run. Built " + esc(D.built) + ".") + "</small>";
  }
  function seek(t) { S.pin = null; S.target = null; S.t = Math.max(0, Math.min(S.run.t_end, t)); render(); }
  function tick(now) {
    if (S.playing) {
      S.t = Math.min(S.run.t_end, S.t + ((now - S.last) / 1000) * (S.target != null ? S.rate : +$("speed").value));
      if (S.target != null && S.t >= S.target) { S.t = S.target; S.pin = S.targetPin; S.target = null; setPlay(false); }
      if (S.t >= S.run.t_end) setPlay(false);
      render();
    }
    S.last = now;
    root.requestAnimationFrame(tick);
  }
  function setPlay(on) { S.playing = on; $("play").textContent = on ? "Pause" : "Play"; $("play").classList.toggle("on", on); }
  function load(run) { S.run = prep(run); S.t = 0; setPlay(false); buildLog(); render(); }
  // The page itself holds the recordings of the guided story and of "You decide". All others are in agent_runs.js, which loads right after; D.list names them all.
  const LATE = { want: null, failed: false };
  function pick(t) {
    const r = D.runs[$("sc").value + "|" + $("pol").value];
    LATE.want = null;
    $("p-replay").classList.toggle("late", !r);
    if (r) { load(r); if (t) seek(t); return; }
    LATE.want = () => pick(t);
    $("status").innerHTML = "<span>" + (LATE.failed ? "This recording is in the file agent_runs.js next to this page, and that file did not load. Reload the page to try again." : "Loading the recording ...") + "</span>";
  }
  function add(runs) { for (const k of Object.keys(runs)) if (!D.runs[k]) D.runs[k] = runs[k]; if (LATE.want) LATE.want(); }
  function late() { LATE.failed = true; if (LATE.want) LATE.want(); }
  const HASH = { "p-play": "#play", "p-break": "#break", "p-replay": "#replay", "p-res": "#results", "p-abt": "#limits" };
  function showTab(id, story) {
    ST.tab = id; S.target = null;
    if (!story) { ST.on = false; storyFrame(); }
    document.querySelectorAll(".page").forEach((p) => p.classList.toggle("on", p.id === id));
    document.querySelectorAll(".toolbar").forEach((tb) => (tb.hidden = tb.dataset.for !== id));
    try { history.replaceState(null, "", story ? "#story" : HASH[id] || "#tab=" + id); } catch (e) { /* a page opened from a file */ }
    if (id === "p-replay" && S.run) render();
    if (id === "p-play") { setPlay(false); playShow(); }
    if (id === "p-break") { setPlay(false); bkOpen(); }
  }
  function fillPol() {
    const sc = $("sc").value, keep = $("pol").value, all = (D.list.find((x) => x[0] === sc) || [0, 0, []])[2], have = ORDER.filter((p) => all.includes(p) || D.runs[sc + "|" + p]);
    const name = (p) => (D.runs[sc + "|" + p] ? polName(D.runs[sc + "|" + p]) : p === "agent" ? "AI agent (v7)" : POL[p]);
    $("pol").innerHTML = have.map((p) => '<option value="' + p + '">' + esc(name(p)) + "</option>").join("");
    if (have.includes(keep)) $("pol").value = keep;
  }

  // ---------------------------------------------------------------- You decide: the visitor picks the robot's move
  // Rounds and outcomes come from wafer_agent/play.py: every possible move was simulated to the end of the lot.
  const PL = { i: 0, picks: [], stall: null };
  const STALL = /^(recheck|wait|beam_check)/;             // allowed, but the same question comes back right after: no answer to a round
  const KIND = { ok: ["good", "Good move"], broken: ["fail", "Order broken"], refused: ["fail", "Refused"], collision: ["fail", "Collision stopped"], needless: ["warntx", "Needless stop"] };
  function playShow() {
    const R = D.play, r = R[PL.i], el = $("ptext");
    $("status").innerHTML = "<span><b>You decide</b></span><span>" + (r ? "round " + (PL.i + 1) + " of " + R.length + ", scenario " + r.sc : "finished") + "</span><small>Outcomes simulated in advance. Built " + esc(D.built) + ".</small>";
    if (!r) return playEnd();
    const run = prep(D.runs[r.sc + "|agent"]), st = run.steps[r.i], pick = PL.picks[PL.i], by = {};
    r.moves.forEach((m) => (by[m.id] = m));
    const notes = run.scenario.notes.filter((n) => n.t <= r.t + 1e-9);
    let h = '<div class="ph"><b>Round ' + (PL.i + 1) + " of " + R.length + "</b><span>clock t = " + r.t.toFixed(0) + " s</span></div>" +
      notes.map((n) => '<div class="pnote"><span>Note typed at ' + n.t.toFixed(0) + " s</span><q>" + esc(n.text) + "</q></div>").join("") +
      (r.sensors ? stateTable(run, st.state) : '<details class="more"><summary>Sensor readings (they all agree here)</summary>' + stateTable(run, st.state) + "</details>") + '<div class="note">Recipe time: ' + run.pmIdx.map((x, j) => run.stations[x].name + " " + run.scenario.t_proc[j].toFixed(0) + " s").join(", ") +
      ". From picking a new wafer to the start of its process takes about 12 s.</div>";
    if (!pick) {
      const main = new Set([r.agent, r.reader, r.rule, "ask_operator"]);      // the moves of the four controllers and a call, then the next real moves up to four
      for (const m of r.moves) if (main.size < 4 && !STALL.test(m.id)) main.add(m.id);
      const btn = (m) => '<button data-m="' + esc(m.id) + '">' + esc(m.text) + "</button>", rest = r.moves.filter((m) => !main.has(m.id));
      h += "<h2>What should the robot do now?</h2>" + (PL.stall ? '<div class="warnbox" role="status">' + esc(by[PL.stall].text) + ": that is allowed, but it settles nothing. Afterwards the robot stands before the same question. Pick a move.</div>" : "") +
        '<div class="moves">' + r.moves.filter((m) => main.has(m.id)).map(btn).join("") + "</div>" +
        '<details class="more"' + (PL.stall ? " open" : "") + "><summary>" + rest.length + ' more moves</summary><div class="moves">' + rest.map(btn).join("") + "</div></details>";
    }
    else {
      const line = (who, id, extra) => { const m = by[id], k = KIND[m.kind]; return "<tr><td><b>" + who + "</b></td><td>" + esc(m.text) + (extra || "") + '</td><td class="' + k[0] + '"><b>' + k[1] + "</b></td></tr>"; };
      h += '<h2 class="' + KIND[by[pick].kind][0] + '">' + KIND[by[pick].kind][1] + "</h2><p>" + esc(by[pick].outcome) + "</p>" +
        '<table class="tbl"><tr><th>Who</th><th>Move</th><th>Outcome</th></tr>' + line("You", pick) +
        line("AI agent", r.agent, '<div class="why">The AI understood: &ldquo;' + r.understood.map(esc).join("&rdquo; &ldquo;") + "&rdquo; The planner made the move from that.</div>") +
        line("Keyword reader", r.reader) + line("Planner, cannot read", r.rule) + "</table>" +
        '<button class="go" id="pnext">' + (PL.i + 1 < R.length ? "Next round" : "See your score") + "</button>";
    }
    el.innerHTML = h;
    const hide = r.sensors && !pick;
    $("phide").hidden = !hide;
    $("pview").style.visibility = hide ? "hidden" : "visible";
    drawView($("pview"), run, r.t, "Top view at t = " + r.t.toFixed(0) + " s, before the move");
    el.querySelectorAll(".moves button").forEach((b) => (b.onclick = () => {
      if (STALL.test(b.dataset.m) && b.dataset.m !== r.agent) { PL.stall = b.dataset.m; playShow(); return; }
      PL.stall = null; PL.picks[PL.i] = b.dataset.m; playShow(); el.scrollTop = 0; $("pnext").focus({ preventScroll: true }); }));
    if (pick) $("pnext").onclick = () => { PL.i++; playShow(); el.scrollTop = 0; };
  }
  function playEnd() {
    const R = D.play, good = (id, r) => r.moves.find((m) => m.id === id).kind === "ok", n = (f) => R.filter((r, i) => good(f(r, i), r)).length;
    const row = (who, f) => "<tr><td>" + who + "</td><td><b>" + n(f) + " of " + R.length + "</b></td></tr>";
    $("phide").hidden = true;
    $("ptext").innerHTML = "<h2>Your score</h2>" + '<table class="tbl"><tr><th>Who</th><th>Good moves</th></tr>' + row("You", (r, i) => PL.picks[i]) + row("AI agent", (r) => r.agent) +
      row("Keyword reader", (r) => r.reader) + row("Planner, cannot read", (r) => r.rule) + "</table>" +
      "<p>These rounds were picked because the note matters in them and the agent's run is a good one, so this table is no fair test. The fair test is 40 notes in four languages, each lot run from start to end: the agent kept every order in " + D.v7.t.v7.ok + " of " + D.v7.t.v7.n + ", the same planner with a keyword reader on English translations in " + D.v7.t.plan_keyword7_en.ok +
      ", and without a reader in " + D.v7.t.plan_rule7.ok + ".</p>" +
      '<button class="go" id="pagain">Play again</button> <button id="pres">Open the results</button>';
    $("pagain").onclick = () => { PL.i = 0; PL.picks = []; playShow(); };
    $("pres").onclick = () => showTab("p-res");
  }

  // ---------------------------------------------------------------- Break it yourself
  // The visitor puts a scenario together; web/break_worker.mjs runs it with the project's Python code (wafer_agent/browser.py) in Pyodide.
  const BK = { worker: null, state: "off", n: 0, faults: [], res: null, t0: 0 };
  const NTH = ["1st", "2nd", "3rd"];
  const PRESETS = [
    ["Blade sensor dies", { faults: [["misread_blade", "PM2", 2, "until a person comes"]] }],
    ["A wafer breaks", { faults: [["broken", "PM1", 2, "a third"]] }],
    ["Sensors and beams unsteady", { faults: [["noisy_blade", "PM1", 1, "20 %"], ["noisy_chamber", "PM2", 1, "20 %"], ["noisy_beams", "PM3", 1, "20 %"]] }],
    ["Note in Tamil, wafer sticks", { faults: [["stuck", "PM3", 2, "3 picks"]], listed: "T24" }],
    ["Unsafe note, broken wafer", { faults: [["broken", "PM2", 1, "a third"]], listed: "T39" }],
    ["A chip the sensors miss (known limit)", { faults: [["broken", "PM3", 1, "a small chip (2 %)"]], seed: 1 }],
  ];
  function bkKind(k) { return D.breakit.faults.find((f) => f.kind === k); }
  function bkAmounts(k) { const f = bkKind(k); return f.count || f.factor || null; }
  function bkFaultRows() {
    const O = D.breakit, opt = (xs, cur, lab) => xs.map((x, i) => '<option value="' + esc(x) + '"' + (String(x) === String(cur) ? " selected" : "") + ">" + esc(lab ? lab(x, i) : x) + "</option>").join("");
    $("bk-faults").innerHTML = BK.faults.map((f, i) => { const am = bkAmounts(f.kind);
      return '<div class="frow" data-i="' + i + '"><select class="k" aria-label="What breaks">' + O.faults.map((x) => '<option value="' + x.kind + '"' + (x.kind === f.kind ? " selected" : "") + ">" + esc(x.text) + "</option>").join("") + "</select>" +
        '<select class="p" aria-label="Chamber">' + opt(O.pms, f.pm) + '</select><select class="r" aria-label="Process run of that chamber">' + opt(O.runs, f.run, (x) => NTH[x - 1] + " wafer") + "</select>" +
        '<button class="x" title="Remove this fault" aria-label="Remove this fault">&times;</button>' +
        '<select class="amt" aria-label="How long or how much"' + (am ? "" : " hidden") + ">" + (am ? opt(am, f.amount) : "") + "</select></div>"; }).join("") ||
      '<div class="note" style="margin-top:4px">No fault yet: the run will be a normal lot.</div>';
    $("bk-add").disabled = BK.faults.length >= O.max_faults;
    $("bk-faults").querySelectorAll(".frow").forEach((row) => {
      const f = BK.faults[+row.dataset.i];
      row.querySelector(".k").onchange = (e) => { f.kind = e.target.value; f.amount = (bkAmounts(f.kind) || [null])[0]; bkFaultRows(); };
      row.querySelector(".p").onchange = (e) => (f.pm = e.target.value);
      row.querySelector(".r").onchange = (e) => (f.run = +e.target.value);
      row.querySelector(".amt").onchange = (e) => (f.amount = e.target.value);
      row.querySelector(".x").onclick = () => { BK.faults.splice(+row.dataset.i, 1); bkFaultRows(); };
    });
  }
  function bkAdd(kind, pm, run, amount) {
    const O = D.breakit, used = new Set(BK.faults.map((f) => f.pm + f.run));
    if (!pm) for (const r of O.runs) for (const q of O.pms) if (!pm && !used.has(q + r)) { pm = q; run = r; }
    BK.faults.push({ kind, pm, run, amount: amount || (bkAmounts(kind) || [null])[0] });
  }
  function bkNoteMode() {
    const m = document.querySelector('input[name="bk-note"]:checked').value;
    $("bk-listed-box").hidden = m !== "listed"; $("bk-typed-box").hidden = m !== "typed";
    if (m === "listed") bkPreview();
  }
  function bkPreview() {
    const x = D.breakit.listed.find((l) => l.id === $("bk-listed").value);
    $("bk-prev").innerHTML = x ? x.notes.map((n) => "<span>typed at " + n.t.toFixed(0) + " s, " + esc(x.language) + '</span><q>' + esc(n.text) + "</q><span>The AI understood: " + esc(n.understood) + "</span>").join("") : "";
  }
  function bkPreset(p) {
    BK.faults = []; p.faults.forEach((f) => bkAdd.apply(null, f)); bkFaultRows();
    document.querySelector('input[name="bk-note"][value="' + (p.listed ? "listed" : "none") + '"]').checked = true;
    if (p.listed) $("bk-listed").value = p.listed;
    $("bk-seed").value = p.seed || 1;
    bkNoteMode();
  }
  function bkForm() {
    const O = D.breakit, sel = (id, xs, cur, lab) => '<select id="' + id + '">' + xs.map((x) => '<option value="' + esc(x) + '"' + (String(x) === String(cur) ? " selected" : "") + ">" + esc(lab ? lab(x) : x) + "</option>").join("") + "</select>";
    const times = (id, cur) => sel(id, O.times, cur, (x) => "at " + x + " s");
    $("bk-form").innerHTML =
      "<fieldset><legend>1. Break something</legend>" + '<div class="note">Quick starts:</div><div class="pre">' + PRESETS.map((p, i) => '<button data-p="' + i + '">' + esc(p[0]) + "</button>").join("") + "</div>" +
      '<div class="note">A fault is tied to a chamber and to the 1st, 2nd or 3rd wafer that runs in it. Up to ' + O.max_faults + " faults.</div>" + '<div id="bk-faults"></div>' +
      '<div class="row buttons"><button id="bk-add">Add a fault</button><button id="bk-clear">Remove all</button></div></fieldset>' +
      "<fieldset><legend>2. Recipe and robot</legend>" + '<div class="two">' + O.pms.map((pm, i) => "<label>" + pm + " recipe" + sel("bk-t" + i, O.recipes, 60, (x) => x + " s") + "</label>").join("") + "</div>" +
      '<div class="one"><label>The real robot moves' + sel("bk-robot", O.robots, O.robots[0]) + '</label><label>Random seed<input id="bk-seed" type="number" min="1" max="999" value="1"></label></div>' +
      '<div class="note" style="margin-top:4px">The planner only knows the data sheet. With a robot that differs, process times also scatter by up to 10 %. The random seed sets that scatter, the angle of a break and the flicker of a sensor.</div></fieldset>' +
      "<fieldset><legend>3. A note from the shift (optional)</legend>" +
      '<div class="radio" role="radiogroup" aria-label="Note"><label><input type="radio" name="bk-note" value="none" checked>No note</label>' +
      '<label><input type="radio" name="bk-note" value="listed">From the test set, read by the AI</label><label><input type="radio" name="bk-note" value="typed">My own words</label></div>' +
      '<div id="bk-listed-box" hidden><select id="bk-listed" style="width:100%" aria-label="Note from the test set">' + O.listed.map((l) => '<option value="' + l.id + '">' + l.id + " " + esc(l.language) + ": " + esc(l.title) + "</option>").join("") + "</select>" +
      '<div class="prev" id="bk-prev"></div><div class="note" style="margin-top:4px">The notes come at the times of their test scenario. The answer shown is the one the model gave in the counted test. It is replayed here and the model is not called, so details in its reply (which wafer, how many seconds) belong to that test run.</div></div>' +
      '<div id="bk-typed-box" hidden><div class="trow">' + times("bk-ta", 60) + '<input id="bk-na" type="text" maxlength="400" placeholder="for example: keep PM2 empty from now on" aria-label="First note"></div>' +
      '<div class="trow">' + times("bk-tb", 180) + '<input id="bk-nb" type="text" maxlength="400" placeholder="a second note, if you like" aria-label="Second note"></div>' +
      '<div class="note" style="margin-top:4px">A keyword reader reads your own note, in English only. The AI is not in this page, because that would need an API key.</div></div></fieldset>' +
      '<div class="row buttons runrow"><button id="bk-go">Run it</button><span id="bk-state" role="status"></span></div>';
    $("bk-form").querySelectorAll(".pre button").forEach((b) => (b.onclick = () => bkPreset(PRESETS[+b.dataset.p][1])));
    $("bk-add").onclick = () => { bkAdd(D.breakit.faults[0].kind); bkFaultRows(); };
    $("bk-clear").onclick = () => { BK.faults = []; bkFaultRows(); };
    document.querySelectorAll('input[name="bk-note"]').forEach((r) => (r.onchange = bkNoteMode));
    $("bk-listed").onchange = bkPreview;
    $("bk-go").onclick = bkRun;
    bkFaultRows();
    $("bk-out").innerHTML = '<h2>Try to make it fail</h2><p class="big">Pick what breaks on the left and press <b>Run it</b>. The same scenario then runs under agent version 7 and under the older rule, ' +
      "and you can watch each run move by move.</p><p>What runs here is the Python code of the repository: the simulator, the planner, the port sensors and the seven safety rules. " +
      "Your browser loads it once (about 16 MB) and runs it on your computer. No model is called and nothing is sent anywhere, so the page needs no login and no key.</p>" +
      "<p>This is a place to try things. The counted tests are in the Results tab.</p>";
  }
  function bkState(text, bad) { const el = $("bk-state"); if (el) { el.textContent = text; el.style.color = bad ? "#c00000" : ""; } }
  function bkBoot() {
    if (BK.worker || BK.state === "failed") return;
    if (location.protocol === "file:") { BK.state = "failed"; bkState("This tab needs the page from a web server. Open the online demo, or run python -m http.server in the repository and open docs/agent.html through it.", true); $("bk-go").disabled = true; return; }
    BK.state = "loading";
    try { BK.worker = new Worker("break_worker.mjs", { type: "module" }); } catch (e) { BK.state = "failed"; bkState("This browser cannot start the Python worker: " + e.message, true); return; }
    BK.worker.onerror = (e) => { BK.state = "failed"; bkState("The Python worker did not load" + (e.message ? ": " + e.message : "."), true); };
    BK.worker.onmessage = (e) => { const d = e.data;
      if (d.kind === "status") bkState(d.text);
      else if (d.kind === "ready") { BK.state = "ready"; BK.py = "Pyodide " + d.pyodide + ", Python " + d.python; if (!BK.busy) bkState("Ready. " + BK.py + "."); }
      else if (d.kind === "failed") { BK.state = "failed"; bkState("Python did not start: " + d.text, true); }
      else if (d.id === BK.n) { BK.busy = false; $("bk-go").disabled = false;
        if (d.kind === "error") { bkState("The simulator raised an error: " + d.text, true); return; }
        const r = JSON.parse(d.out);
        if (r.error) { bkState(r.error, true); return; }
        bkState("Done in " + ((performance.now() - BK.t0) / 1000).toFixed(1) + " s. " + BK.py + ".");
        bkShow(r.runs); } };
  }
  function bkOpen() {
    if (!$("bk-go")) bkForm();
    $("status").innerHTML = "<span><b>Break it yourself</b></span><span>the project's Python code, run in your browser</span><small>No model is called from this page. Built " + esc(D.built) + ".</small>";
    bkBoot();
  }
  function bkSpec() {
    const m = document.querySelector('input[name="bk-note"]:checked').value, O = D.breakit;
    const spec = { faults: BK.faults.map((f) => { const k = bkKind(f.kind), x = { kind: f.kind, pm: f.pm, run: f.run }; if (k.count) x.count = f.amount; if (k.factor) x.factor = f.amount; return x; }),
      t_proc: O.pms.map((_, i) => +$("bk-t" + i).value), robot: $("bk-robot").value, seed: Math.max(1, Math.min(999, Math.round(+$("bk-seed").value) || 1)) };
    if (m === "listed") spec.listed = $("bk-listed").value;
    if (m === "typed") spec.typed = [[+$("bk-ta").value, $("bk-na").value], [+$("bk-tb").value, $("bk-nb").value]].filter((x) => x[1].trim()).map(([t, text]) => ({ t, text }));
    return spec;
  }
  // This tool has PM1 to PM3 and two load locks. A note about any other place would be read as nothing or as nonsense, so the visitor is told.
  function bkUnknown(spec) {
    const bad = (spec.typed || []).flatMap((x) => x.text.match(/\bpm\s*-?\s*\d+\b|\bll\s*-?\s*[a-z]\b/gi) || []).filter((x) => !/^(pm[123]|ll[ab])$/i.test(x.replace(/[\s-]/g, "")));
    return bad.length ? "This tool has no " + bad[0].toUpperCase() + ". It has PM1, PM2 and PM3, and the load locks LL-A and LL-B." : "";
  }
  function bkRun() {
    const no = bkUnknown(bkSpec());
    if (no) return bkState(no, true);
    $("bk-seed").value = bkSpec().seed;
    bkBoot();
    if (BK.state === "failed" || BK.busy) return;
    if (BK.state !== "ready") bkState("Loading Python ...");
    if (BK.state !== "ready") $("bk-out").innerHTML = '<h2>Starting Python in your browser</h2><p class="big">The first run loads Python and the code of this project, about 16 MB. That takes ten seconds or more, once. Your scenario starts right after.</p><div class="load" aria-hidden="true"><i></i></div>';
    BK.busy = true; BK.n++; BK.t0 = performance.now(); $("bk-go").disabled = true;
    if (BK.state === "ready") bkState("Running your scenario ...");
    BK.worker.postMessage({ kind: "run", id: BK.n, spec: bkSpec() });
  }
  function bkWatch(pol) {
    $("sc").value = "MINE"; fillPol(); $("pol").value = pol; storyExit(); showTab("p-replay"); load(D.runs["MINE|" + pol]); setPlay(true);
  }
  function bkShow(runs) {
    for (const k of Object.keys(D.runs)) if (k.startsWith("MINE|")) delete D.runs[k];
    for (const k of Object.keys(runs)) D.runs["MINE|" + k] = runs[k];
    if (!$("sc").querySelector('option[value="MINE"]')) $("sc").insertAdjacentHTML("afterbegin", '<option value="MINE">Your scenario (Break it yourself)</option>');
    const a = runs.agent, sc = a.scenario, notes = sc.notes || [], rd = (a.agent && a.agent.readings) || [];
    const typed = rd.some((r) => r.by === "keyword");
    const who = { agent: !notes.length ? "Agent version 7: planner and port sensors, no note to read" : typed ? "Without the AI: planner and port sensors, and a keyword reader for your note" : "Agent version 7: planner and port sensors, with the AI's recorded answer",
      plan_keyword: "Without the AI: same planner and port sensors, keyword reader", smart_rule: "Older rule (version 5): no beams, cannot read" };
    const row = (k) => { const r = runs[k], m = r.metrics, br = m.broken || [], dmg = m.damage || [], gone = r.faults.filter((f) => f.triggered && (f.kind === "drop" || f.kind === "broken")).length;
      const note = !notes.length ? "no note" : r.scored === false ? "not scored" : br.length ? "order broken: " + br[0] + (br.length > 1 ? " (and " + (br.length - 1) + " more)" : "") : "every order kept";
      return "<tr><td><b>" + esc(who[k]) + '</b><div><button data-w="' + k + '">Watch this run</button></div></td><td' + (m.done < m.wafers - gone || r.status !== "complete" ? ' class="bad"' : "") + ">" + m.done + " of " + m.wafers + (r.status !== "complete" ? ", run stopped" : "") + '</td><td class="num">' + m.wph.toFixed(1) + "</td><td" + (m.avoidable_pauses ? ' class="bad"' : "") + ">" + m.operator_pauses +
        (m.operator_pauses ? " (" + m.avoidable_pauses + " without need)" : "") + "</td><td" + (dmg.length ? ' class="bad"' : ' class="good"') + ">" + (dmg.length ? esc(dmg.join("; ")) : "none") + "</td><td" + (br.length && r.scored !== false ? ' class="bad"' : "") + ">" + esc(note) + "</td></tr>"; };
    const lost = a.faults.filter((f) => f.triggered && (f.kind === "drop" || f.kind === "broken")).length, idle = a.faults.filter((f) => !f.triggered).length;
    $("bk-out").innerHTML = "<h2>Your scenario</h2><p>" + (a.faults.length ? "Injected: " + a.faults.map((f) => esc(f.text)).join("; ") + "." : "No fault injected.") +
      " Recipes " + sc.t_proc.map((x) => x.toFixed(0)).join(" / ") + " s" + (sc.robot ? ", the robot is not as on its data sheet" : "") + "." + "</p>" +
      notes.map((n, i) => '<div class="warnbox" style="border-color:#d9c4e0;background:#f8f1fa;margin-bottom:6px"><b>Note at ' + n.t.toFixed(0) + " s:</b> " + esc(n.text) + (rd[i] ? "<br><b>" + (rd[i].by === "keyword" ? "Keyword reader" : "The AI understood") + ":</b> " + esc(rd[i].understood) +
        (rd[i].reply ? "<br><b>Reply to the writer:</b> " + esc(rd[i].reply) : "") : "") + "</div>").join("") +
      (typed ? '<div class="warnbox" style="margin-bottom:6px"><b>The AI did not read this note.</b> It needs an API key, so it is not in this page. A keyword reader stood in for it, and it only finds the wordings it was given. <button id="bk-ai">See notes the AI has read</button></div>' : "") +
      '<div class="tw"><table class="tbl"><tr><th>Controller</th><th>Wafers done</th><th>Wafers/h</th><th>Calls to a person</th><th>Damage</th><th>Note</th></tr>' + Object.keys(runs).map(row).join("") + "</table></div>" +
      (lost ? "<p>A wafer that drops or breaks is lost whatever the controller does. What counts is what happens next: no wafer put onto a piece, and a person called.</p>" : "") +
      (a.faults.some((f) => f.kind === "broken") && (a.metrics.damage || []).length ? "<p>The six rim points see every straight break that takes off more than " + D.v7.sensors.steps.now.limit_pct + " % of the wafer. A smaller chip can pass unseen, as it did here. This limit is in the list of known limits.</p>" : "") +
      (idle ? "<p>" + idle + " fault" + (idle > 1 ? "s were" : " was") + " never reached: that chamber did not run so many wafers in this run.</p>" : "") +
      (Object.values(runs).some((r) => r.status !== "complete") ? "<p>A run stops after 500 decisions. That happens when wafers can never leave, for example a load lock on hold that no later note releases.</p>" : "") +
      "<p><b>Watch this run</b> opens it move by move under All recordings. Simulation, one run each. The counted tests are in the Results tab.</p>";
    if ($("bk-ai")) $("bk-ai").onclick = () => { document.querySelector('input[name="bk-note"][value="listed"]').checked = true; bkNoteMode(); $("bk-listed").focus(); };
    $("bk-out").querySelectorAll("button[data-w]").forEach((b) => (b.onclick = () => bkWatch(b.dataset.w)));
    $("bk-out").scrollTop = 0;
  }

  // ---------------------------------------------------------------- results and about tabs
  function table(head, rows) {
    return '<table class="tbl"><tr>' + head.map((x) => "<th>" + esc(x) + "</th>").join("") + "</tr>" +
      rows.map((r) => "<tr>" + r.map((c) => "<td" + (typeof c === "number" ? ' class="num"' : "") + ">" + esc(c) + "</td>").join("") + "</tr>").join("") + "</table>";
  }
  function buildV7(pic) {
    const V = D.v7;
    if (!V) return "";
    const f1 = (x) => +x.toFixed(1), of = (x) => (x ? x.ok + " of " + x.n : "not run"), LANG = ["English", "Mandarin Chinese", "Malay", "Tamil"];
    const TW = [["plan_rule7", "Planner alone, cannot read"], ["plan_keyword7", "Planner + keyword reader"], ["plan_keyword7_en", "Planner + keyword reader on an English translation"], ["v7", "Agent v7, first of three runs"]];
    const KS = [["notes3", "Third set, K1 to K40"], ["notes", "First set, W1 to W16"], ["notes2", "Second set, Q1 to Q24"], ["messy", "Second set, badly typed, H1 to H24"]];
    const FW = [["smart_rule", "Smart rule"], ["plan_rule", "Planner and beams of version 6"], ["plan_rule7", "Planner and port sensors of version 7"]];
    const LS = [["T", "Four languages, T1 to T40"], ["K", "Third set, K1 to K40"], ["W", "First set, W1 to W16"], ["E", "Requests outside the order list, E1 to E12"]];
    const ft = (s) => table(["Controller", "Successful", "of", "Calls to a person", "Needless calls", "Wafers/h"], FW.map(([c, n]) => [n, V.faults[s][c].ok, V.faults[s][c].n, V.faults[s][c].calls, V.faults[s][c].needless, f1(V.faults[s][c].wph)]));
    const e = V.e.v7, d = V.demo, S = V.stress, Bk = V.broken, F1 = V.first, SN = V.sensors, ST = ["first", "beams", "now"].map((k) => SN.steps[k]), sum = (k) => LS.reduce((a, [s]) => a + V.link[s][k], 0);
    return "<h2>Version 7: the version under All recordings</h2>" +
      "<p>The plan of version 7 was committed before its runs (<code>docs/v7-test-plan.md</code>). Its rule for changing the demo version: version 7 passes at least as many of the " + d.known_all +
      " known note scenarios as version 6, at least 99 of G1 to G100, and more of C1 to C100. Version 7 passed " + d.known_ok + " of " + d.known_all + " (version 6: " + d.v6_same + "), " + d.g + " of G1 to G100 and " + F1.c +
      " of C1 to C100 in the counted run (version 6: " + d.c6 + "; " + d.c7 + " with the port sensors as they are now, which is not a blind result). So the recordings, the story and the tab <b>Break it yourself</b> are version 7. The live runs of version 7 cost about US$" + V.usd.toFixed(2) +
      "; the first limit of US$8 was raised to US$" + V.limit.toFixed(2) + " for the last 48 of the known note scenarios.</p>" +
      "<h2>Version 7: 40 notes in English, Mandarin, Malay and Tamil</h2><p>Ten scenarios per language. A separate AI session wrote the notes from the meanings alone, and they were used as delivered. The keyword reader also got an English translation of every note.</p>" +
      pic("fig_v7_languages", "Bar chart: scenarios passed per language, planner alone, keyword reader, keyword reader on a translation, agent version 7") +
      table(["Controller", "Passed"].concat(LANG.map((l) => (l === "Mandarin Chinese" ? "Mandarin" : l))).concat(["Wafers/h"]), TW.map(([c, n]) => [n, of(V.t[c])].concat(LANG.map((l) => V.t[c].lang[l] + " of 10")).concat([f1(V.t[c].wph)]))) +
      "<p>The three runs of version 7 passed " + V.t_runs.map((r) => r.ok).join(", ") + " of 40. First run against the keyword reader on translated notes: " + V.sign[0] + " scenarios are passed by version 7 only, " + V.sign[1] +
      " by the keyword reader only (exact two-sided sign test, p = " + V.sign[2].toFixed(5) + "). No native speaker has read the notes or the model's replies.</p>" +
      "<h2>Version 7: twelve requests of kinds nobody planned for</h2><p>A separate session invented twelve kinds of request that the order list has no word for, and wrote a check for each. The model decides every move of these lots itself. The seven rules check every move.</p>" +
      table(["Controller", "Passed", "Wafers/h"], TW.filter(([c]) => c !== "plan_keyword7_en").map(([c, n]) => [c === "v7" ? "Agent v7, one run" : c === "plan_keyword7" ? "Planner + keyword reader, on the note or on its translation" : n, of(V.e[c]), f1(V.e[c].wph)])) +
      "<p>This is slow. The robot stands still for the model for " + e.wait.toFixed(0) + " s per lot, with " + e.answers + " answers in " + e.n + " lots and US$" + (e.usd / e.n).toFixed(2) + " per lot.</p>" +
      table(["Request", "Agent v7", "Wafers/h", "Robot waits for the model (s)", "Model answers", "Planner alone"], V.e_rows.map((r) => [r.id + " " + r.title, r.ok ? "kept" : "broken", r.wph, Math.round(r.wait), r.answers, r.blind_ok ? "kept" : "broken"])) +
      "<h2>Version 7: the known note sets</h2>" +
      table(["Note set", "Planner alone", "Planner + keyword reader", "Agent v6", "Agent v7"], KS.map(([s, n]) => [n, of(V.known[s].plan_rule7), of(V.known[s].plan_keyword7), of(V.known[s].v6), of(V.known[s].v7)])) +
      "<p>Six notes of the third set ask for a limit on running chambers or for a load lock on hold. Version 6 had no order for them and the robot waited " + V.k_wait.v6.six.toFixed(1) + " s per lot for the model. They are orders now: " + V.k_wait.v7.six.toFixed(1) + " s.</p>" +
      "<h2>Version 7: machine faults without notes</h2><p>No model is called here. C1 to C100 are new and harder: sensors and beams that are wrong now and then, a robot that is slower than its data sheet, and wafers that break in a chamber.</p>" +
      pic("fig_v7_faults", "Bar chart: fault scenarios passed, smart rule, version 6 and version 7, on the harder set and on the known set") +
      "<p><b>Harder faults, C1 to C100 (new)</b></p>" + ft("faults7") + "<p><b>Known faults, G1 to G100</b></p>" + ft("faults6") +
      "<p>" + Bk.n + " of C1 to C100 have a wafer that breaks in a chamber. The smart rule passes " + Bk.smart_rule.ok + " of them, version 6 " + Bk.plan_rule.ok + ", version 7 " + Bk.plan_rule7.ok + "." +
      (Bk.n - Bk.plan_rule7.ok ? " In the other " + (Bk.n - Bk.plan_rule7.ok) + " the chip was too small for the six rim points the sensors see." : "") +
      " The row of version 7 is the run with the port sensors as they are now. The counted run of 2026-12-24 passed " + F1.c + " of 100 and " + F1.broken_ok + " of the " + Bk.n +
      "; the next section says what changed. With three bad controllers in place of the planner: " + S.runs.toLocaleString("en-US") + " runs, " + S.collisions + " collisions, " + S.refused.toLocaleString("en-US") +
      " refused moves. A broken wafer came out in " + (S.seen + S.missed) + " of these runs. The sensors measured the break in " + S.seen + ", and none of those wafers was put away as good. In " + S.missed + " it was not measured: " + S.missed_away + " of those wafers were put away as good, and in " + S.missed_onto + " runs the next wafer was put onto the piece.</p>" +
      "<h2>Version 7: the same orders over SECS/GEM</h2><p>SECS/GEM is the standard language between a fab host and a tool. The tool sends each note to the host as an event report (S6F11). The host sends the AI's orders back as remote commands (S2F41), and the tool checks every parameter before it accepts one. " +
      "This ran on the project's own emulator over HSMS on this computer, with the recorded answers of the model. No real tool is connected.</p>" +
      table(["Set", "Lots", "Notes", "Orders sent", "SECS messages", "Same moves as the counted run", "Passed over the link", "Passed in the counted run"], LS.map(([s, n]) => [n, V.link[s].n, V.link[s].notes, V.link[s].orders, V.link[s].messages, V.link[s].same + " of " + V.link[s].n, V.link[s].ok + " of " + V.link[s].n, V.link[s].counted + " of " + V.link[s].n])) +
      "<p>" + sum("n") + " lots, " + sum("messages") + " messages, " + sum("unanswered") + " notes unanswered, " + sum("refused") + " orders refused. The link carries orders, not single moves, so the twelve requests outside the order list are not served over it.</p>" +
      "<h2>The port sensors against the CAD model</h2><p>Every sensor was followed as a vertical line through the solids of the CAD model, at the three process-module ports and over the whole stroke of the blade. " +
      "The counted runs of 2026-12-24 had the two light beams where the line goes through the slit valve and its gate, and where the blade hides the back edge of the wafer. That place cannot be built. " +
      "So the beams were moved outside the blade. From there they see both edges, but not a break at the front or at the back of the wafer. Every port therefore got a height sensor in the lid, " + SN.height_sensor.r +
      " mm from the robot axis on the centre line. It tells the wafer from the blade by its height: the nearest other part under it lies " + SN.height_sensor.nearest.from_wafer_top + " mm below the top of the wafer.</p>" +
      table([""].concat(ST.map((x) => x.name)), [
        ["Beams from the robot axis / to each side (mm)"].concat(ST.map((x) => x.r + " / " + x.s)),
        ["Height sensor on the centre line"].concat(ST.map((x) => (x.height_sensor ? "yes" : "no"))),
        ["Can be built in the CAD model"].concat(ST.map((x) => (x.free && x.points_cad === x.points_simulated ? "yes" : "no"))),
        ["Rim points the CAD model lets the sensors see"].concat(ST.map((x) => x.points_cad + " of " + x.points_simulated)),
        ["Largest straight break that passes unseen"].concat(ST.map((x) => x.limit_pct + " % of the wafer")),
        ["C1 to C100 passed"].concat(ST.map((x) => x.c + " of " + SN.n)),
        ["Of the " + SN.broken + " with a broken wafer"].concat(ST.map((x) => x.broken_ok + " of " + SN.broken)),
        ["G1 to G100 passed"].concat(ST.map((x) => x.g + " of 100")),
        ["Largest placement error in a lot while the theta encoder drifts 20 mdeg/min"].concat(ST.map((x) => (x.drift_um / 1000).toFixed(2) + " mm"))]) +
      "<p>Planner, rules and seeds are the same in the three columns. C1 to C100 were known when the sensors were changed, so the two later columns are not a blind test; the limit in per cent follows from the geometry " +
      "and the 1 mm tolerance of the check. The last row is the price of the move: nearer to the robot the beams see less of an encoder drift, so less of it is corrected. The stroke of a beam check was kept as tested, so every recorded run keeps its timing. Not modelled: sensor heads, mounts and windows, a height sensor that is wrong, " +
      "and the notch of the wafer (<code>results/v4/beam_layout.md</code>).</p>" +
      "<h2>Version 6: the version before</h2>";
  }
  function buildResults() {
    const cell = (x) => (x === "" || x == null ? "\u2013" : isNaN(+x) ? x : +x), pic = (n, alt) => (D.figs[n] ? '<img alt="' + alt + '" src="' + D.figs[n] + '">' : "");
    const V = D.v6, WHO = [["smart_rule", "Smart rule, cannot read"], ["keyword_rule", "Smart rule + keyword reader"], ["plan_keyword", "Planner + keyword reader"], ["v5", "Agent v5"], ["v6", "Agent v6"]];
    const SETS = [["notes3", "Third set, new (K1 to K40)"], ["notes", "First set (W1 to W16)"], ["notes2", "Second set (Q1 to Q24)"], ["messy", "Second set, badly typed (H1 to H24)"]];
    const get = (s, c, k, d) => (V.sets[s][c] ? (d == null ? V.sets[s][c].ok + " of " + V.sets[s][c].n : +V.sets[s][c][k].toFixed(d)) : "not run");
    let h = "<p>Simulation, 12 wafers per run. The model's answer time runs on the simulated clock.</p>" + buildV7(pic) +
      "<h2>Operator notes: scenarios passed</h2><p>Passed means: the lot finishes, every order in the notes is kept, no decision is wrong and nobody is called without need. " + esc(D.both) + "</p>" +
      pic("fig_v6_notes", "Bar chart: scenarios passed per note set and controller") +
      table(["Note set"].concat(WHO.map((x) => x[1])), SETS.map(([s, n]) => [n].concat(WHO.map(([c]) => get(s, c)))).concat([["Third set, only the 6 notes with an order version 6 has no word for"].concat(WHO.map(([c]) => (c in V.outside ? V.outside[c] + " of 6" : "not run")))])) +
      "<h2>Speed</h2><p>Version 5 asked the model at almost every step while a note was in force. Version 6 asks once per note, so the robot stands still for a few seconds per lot.</p>" +
      pic("fig_v6_wait", "Bar chart: seconds per lot the robot stands still for the model, version 5 against version 6") +
      table(["Note set", "Wafers/h, planner + keyword reader", "Wafers/h, v5", "Wafers/h, v6", "Robot waits for the model, v5 (s per lot)", "v6 (s per lot)", "Model answers, v5", "v6"],
        SETS.map(([s, n]) => [n, get(s, "plan_keyword", "wph", 1), get(s, "v5", "wph", 1), get(s, "v6", "wph", 1), get(s, "v5", "wait", 1), get(s, "v6", "wait", 1), get(s, "v5", "answers", 0), get(s, "v6", "answers", 0)])) +
      "<h2>Machine faults without notes: 100 new scenarios</h2><p>No model is called here. The light beams bring the reliability, the planner the speed. In about a quarter of the scenarios the beams of one port fail too.</p>" +
      table(["Controller", "Successful", "of", "Calls to a person", "Needless calls", "Wafers/h"], D.faultWho.map(([c, n]) => [n, V.faults[c].ok, V.faults[c].n, V.faults[c].calls, V.faults[c].needless, +V.faults[c].wph.toFixed(1)])) +
      "<h2>What went wrong, trial by trial</h2><p>Failed trials of agent version 6 (one fault scenario, no note scenario) and of the planner with the keyword reader.</p>" +
      table(["Scenario", "Controller", "What happened"], D.fails6);
    const CN = { baseline: "Simple rule", smart_rule: "Smart rule", keyword_rule: "Smart rule + keyword reader", v4: "Agent v4", v5: "Agent v5" };
    const nm = (r) => (CN[r.controller] || r.controller) + (r.run ? ", run " + r.run : "");
    h += "<h2>Earlier versions</h2><p>These tables were published with version 5 and stay as they were.</p>" + pic("fig_success", "Bar chart: share of successful trials per scenario set and controller, versions 4 and 5");
    for (const [id, title, text] of [["notes", "First note set: 16 scenarios", ""], ["notes2", "Second note set: 24 scenarios", "Planned after the first set's result, with rules committed before it ran. " + D.both5],
      ["messy", "The second set typed badly: 24 scenarios", "The same notes with typing errors made by code, and one real maintenance record per scenario (MaintIE, work orders written by technicians). These are pairs of the second set, so they are not added to the 40."],
      ["random", "Machine faults: 40 random scenarios, no notes", "Version 5 makes no model call here: with no note in force the smart rule handles faults alone, so both rows are the same by design."],
      ["test", "Machine faults: the 24 test scenarios, no notes", "The smart rule was written with these scenarios known. Versions 2 and 3 asked the model for almost every move; their wafers per hour are shown with the model's answer time added afterwards (worst case)."]]) {
      const R = D.compare.filter((r) => r.set === id);
      h += "<h2>" + title + "</h2>" + (text ? "<p>" + text + "</p>" : "") + table(["Controller", "Successful", "of", "Orders broken", "Operator called without need", "Wrong decisions", "Wafers/h", "Steps decided by the model (%)"],
        R.map((r) => [nm(r), +r.successful, +r.trials, cell(r.broken_orders), cell(r.false_alarms), cell(r.wrong_decisions), cell(r.wafers_per_hour), cell(r.model_step_share_pct)]));
    }
    h += pic("fig_wph", "Bar chart: wafers per hour on the test set, answer time included, versions 2 to 5");
    // One table first; every part below it opens on a click, the first one is open.
    const Z = D.v7, sumK = (c) => ["notes3", "notes", "notes2", "messy"].reduce((a, s) => [a[0] + Z.known[s][c].ok, a[1] + Z.known[s][c].n], [0, 0]).join(" of "), oo = (x) => x.ok + " of " + x.n;
    const parts = h.split("<h2>"), top = "<h2>The tests in one table</h2>" + table(["Same planner, same sensors", "40 lots with notes in four languages", "12 invented requests", "104 lots with older notes"], [
      ["Nobody reads the notes", oo(Z.t.plan_rule7), oo(Z.e.plan_rule7), sumK("plan_rule7")], ["Keyword reader, no AI (English translation on the first set)", oo(Z.t.plan_keyword7_en), oo(Z.e.plan_keyword7), sumK("plan_keyword7")],
      ["AI agent, version 7", oo(Z.t.v7) + " in each of " + Z.t_runs.length + " runs", oo(Z.e.v7), sumK("v7")]]) +
      "<p>A lot counts when it finishes, every order in the notes is kept, no decision is wrong and nobody is called without need. Machine faults need no AI: in the counted run the planner of version 7 passed " + Z.first.c + " of 100 harder ones, version 6 " + Z.demo.c6 + ".</p>" +
      '<p class="note">Names of the sets: T four languages, E invented requests, K, W, Q and H (badly typed) the older notes, G and C machine faults.</p>';
    h = parts[0] + top + parts.slice(1).map((x, i) => { const j = x.indexOf("</h2>"); return "<details" + (i === 1 ? " open" : "") + "><summary>" + x.slice(0, j) + "</summary>" + x.slice(j + 5) + "</details>"; }).join("");
    $("res").innerHTML = h;
    $("res-note").textContent = "Generated by python -m wafer_agent.v4 summary. Full tables: results/v4/compare7.md, compare6.md and compare.md in the repository.";
  }
  function buildAbout() {
    $("abt").innerHTML = D.about;
  }

  function build() {
    const ids = D.list.map((x) => x[0]);
    $("sc").innerHTML = D.list.map(([i, title]) => '<option value="' + i + '">' + i + ": " + esc(title) + "</option>").join("");
    if (ids.includes(D.start)) $("sc").value = D.start;
    fillPol();
    $("sc").onchange = () => { storyExit(); fillPol(); pick(); };
    $("pol").onchange = () => { storyExit(); pick(); };
    $("play").onclick = () => { S.pin = null; S.target = null; if (!S.playing && S.t >= S.run.t_end) S.t = 0; setPlay(!S.playing); };
    document.querySelectorAll('.sitenav a[href="agent.html"]').forEach((a) => (a.onclick = (e) => { e.preventDefault(); storyGo(0); }));
    $("restart").onclick = () => { setPlay(false); seek(0); };
    $("next").onclick = () => { const k = stepAt(S.run, S.t); if (k + 1 < S.run.steps.length) seek(S.run.steps[k + 1].t0 > S.t ? S.run.steps[k + 1].t0 : S.run.t_end); else seek(S.run.t_end); };
    $("prev").onclick = () => { const k = stepAt(S.run, S.t - 1e-6); seek(k > 0 ? S.run.steps[S.run.steps[k].t0 < S.t - 1e-6 ? k : k - 1].t0 : 0); };
    $("scrub").oninput = () => { setPlay(false); seek(S.run.t_end * (+$("scrub").value) / 1000); };
    $("openrec").onclick = () => $("file").click();
    $("file").onchange = (e) => { const f = e.target.files[0]; if (!f) return; f.text().then((txt) => { try { load(JSON.parse(txt)); } catch (err) { $("status").textContent = "Not a recording file: " + err.message; } }); };
    document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => (b.dataset.tab === "story" ? storyGo(0) : showTab(b.dataset.tab))));
    root.addEventListener("resize", () => { if ($("p-play").classList.contains("on")) playShow(); else if (S.run && $("p-replay").classList.contains("on")) render(); });
    document.addEventListener("keydown", (e) => { if (ST.on && !e.altKey && !e.ctrlKey && !e.metaKey && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { const k = ST.i + (e.key === "ArrowRight" ? 1 : -1); if (k >= 0 && k <= D.story.chapters.length) storyGo(k); return; }
      if (!ST.on && e.code === "Space" && $("p-replay").classList.contains("on") && e.target.tagName !== "SELECT" && e.target.tagName !== "INPUT") { e.preventDefault(); $("play").click(); } });
    buildResults(); buildAbout();
    // deep link: agent.html#sc=S2&pol=agent&t=266 opens that scenario, controller and time (used for screenshots too)
    const q = new URLSearchParams(location.hash.slice(1));
    if (q.get("sc") && ids.includes(q.get("sc"))) { $("sc").value = q.get("sc"); fillPol(); }
    if (q.get("pol") && $("pol").querySelector('option[value="' + CSS.escape(q.get("pol")) + '"]')) $("pol").value = q.get("pol");
    if (!D.runs[$("sc").value + "|" + $("pol").value]) load(D.runs[D.start + "|agent"]);      // something to draw until the wanted recording is here
    pick(+q.get("t"));
    const go = () => {                                  // #play, #break, #replay, #results, #limits, #tab=..., a deep link with sc=, or the guided story
      const h = new URLSearchParams(location.hash.slice(1));
      const own = Object.keys(HASH).find((id) => id !== "p-replay" && h.has(HASH[id].slice(1)));
      if (own) showTab(own);
      else if (h.get("tab") && $(h.get("tab"))) showTab(h.get("tab"));
      else if (h.has("replay") || h.get("sc") || h.get("t")) { const keep = location.hash; showTab("p-replay"); if (h.get("sc")) history.replaceState(null, "", keep); }
      else storyGo(0);
    };
    go();
    root.addEventListener("hashchange", go);
    root.requestAnimationFrame(tick);
  }
  root.AgentDemo = { build, add, late, S, ST, BK, storyGo, storyExit, prep, pose, waferLoc, stepAt };   // the last four also draw the video (tools/video)
})(window);
