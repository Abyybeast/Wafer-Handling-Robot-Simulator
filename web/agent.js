/* Replay page for the scheduling agent: plays back recordings made by wafer_agent.harness (robot timeline, wafer
 * events, every decision with its reason, guardrail blocks and operator pauses). No model is called from this page. */
(function (root) {
  "use strict";
  const D = root.DEMO, PI = Math.PI;
  const C = { tc: "#e9edf2", wall: "#9aa5b1", pm: "#dfe6ee", ll: "#e6e1d6", off: "#d9d9d9", arm: "#0072BD", blade: "#6e7b88",
    new: "#c7d3e0", proc: "#f3b26b", done: "#9fcf86", lost: "#c00000", ink: "#262626" };
  const POL = { agent: "Agent (LLM)", baseline: "Baseline (fixed rules)" };
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const S = { run: null, t: 0, playing: false, last: 0, shown: -1, pin: null, target: null, targetPin: null, rate: 10 };
  const ST = { on: false, i: 0 };                    // guided story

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
    for (const g of run.segments) if (g.prof) g.total = profAt(g.prof, 1e9) || 1;
    run.byWafer = {};
    for (const [t, w, loc] of run.events) (run.byWafer[w] = run.byWafer[w] || []).push([t, loc]);
    run.pmIdx = run.stations.map((s, i) => [s, i]).filter(([s]) => s.kind === "PM").map(([, i]) => i);
    run.ops = run.segments.filter((g) => g.kind === "wait" && g.why === "operator").map((g) => [g.t0, g.t0 + g.T]);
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
      if (g.kind === "ext") r = g.d > 0 ? G.r_ret + g.d * (tt >= g.T ? 1 : f) : G.r_st + g.d * (tt >= g.T ? 1 : f);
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
  function drawView() {
    const run = S.run, cv = $("view"), { ctx, w, h } = Plot.fit(cv);
    const L = 50, R = 12, T = 20, B = 34, pw = w - L - R, ph = h - T - B, lim = 1050;
    let x0 = -lim, x1 = lim, y0 = -lim, y1 = lim;
    const s = Math.min(pw / (x1 - x0), ph / (y1 - y0)), ex = (pw / s - (x1 - x0)) / 2, ey = (ph / s - (y1 - y0)) / 2;
    x0 -= ex; x1 += ex; y0 -= ey; y1 += ey;
    const sc = run.scenario, ax = Plot.drawAxes(ctx, { x: L, y: T, w: pw, h: ph }, { xlim: [x0, x1], ylim: [y0, y1], xlabel: "x (mm)", ylabel: "y (mm)",
      title: "Top view: " + sc.id + " " + sc.title + ", " + POL[run.policy], nxt: 8, nyt: 8, legend: false });
    const X = (m) => ax.X(m * 1000), Y = (m) => ax.Y(m * 1000), G = run.geom, t = S.t;
    const poly = (pts, fill, stroke) => { ctx.beginPath(); pts.forEach(([u, v], i) => (i ? ctx.lineTo(X(u), Y(v)) : ctx.moveTo(X(u), Y(v)))); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1; ctx.stroke(); } };
    const disc = (x, y, rr, fill, stroke) => { ctx.beginPath(); ctx.arc(X(x), Y(y), rr * 1000 * s, 0, 2 * PI); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1; ctx.stroke(); } };
    ctx.save(); ctx.beginPath(); ctx.rect(L, T, pw, ph); ctx.clip();
    const k = stepAt(run, t), st = k >= 0 ? run.steps[k].state : null;
    run.stations.forEach((sn, i) => {
      const isPM = sn.kind === "PM", j = run.pmIdx.indexOf(i);
      const off = isPM && st && !st.pm[j][4];
      poly(rot([[0.46, -0.25], [0.93, -0.25], [0.93, 0.25], [0.46, 0.25]], sn.angle), off ? C.off : isPM ? C.pm : C.ll, C.wall);
      const lx = 1.0 * Math.cos(sn.angle), ly = 1.0 * Math.sin(sn.angle);
      ctx.fillStyle = C.ink; ctx.font = "bold 11px Helvetica, Arial, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(sn.name + (off ? " (offline)" : ""), X(lx), Y(ly));
    });
    const n = 5, pent = [];
    for (let i = 0; i < n; i++) { const a = (18 + 36 + 72 * i) * PI / 180; pent.push([0.47 * Math.cos(a), 0.47 * Math.sin(a)]); }
    poly(pent, C.tc, C.wall);
    // wafers at stations
    const W = run.scenario.n_wafers, p = pose(run, t), llCount = {};
    let held = null;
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
    if (held) { disc(tip[0], tip[1], G.R_w, held.col, C.ink); ctx.fillStyle = C.ink; ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(held.wid), X(tip[0]), Y(tip[1])); }
    ctx.restore();
    // legend
    const items = [["new", C.new], ["processing", C.proc], ["processed", C.done]];
    ctx.font = "10px Helvetica, Arial, sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "middle";
    items.forEach(([nm, col], i) => { const lx = L + 8 + i * 84, ly = T + ph - 10; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(lx, ly, 5, 0, 2 * PI); ctx.fill(); ctx.strokeStyle = C.ink; ctx.lineWidth = 1; ctx.stroke(); ctx.fillStyle = C.ink; ctx.fillText(nm, lx + 9, ly); });
    const op = run.ops.find(([a, b]) => t >= a && t < b), bn = $("banner");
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
  function drawState(k) {
    const run = S.run, st = k >= 0 ? run.steps[k].state : null, m = run.metrics;
    let h = '<table class="tbl"><tr><th>Place</th><th>Tracking says</th><th>Sensor reads</th><th>Process</th></tr>';
    if (st) {
      const row = (nm, trk, sen, proc) => { const bad = (trk !== null) !== sen; return "<tr><td>" + nm + "</td><td" + (bad ? ' class="bad"' : "") + ">" + (trk === null ? "empty" : "wafer " + trk) + "</td><td" + (bad ? ' class="bad"' : "") + ">" + (sen ? "wafer present" : "empty") + "</td><td>" + proc + "</td></tr>"; };
      h += row("Blade", st.blade[0], st.blade[1], "");
      st.pm.forEach((c, j) => {
        const nm = run.stations[run.pmIdx[j]].name, rem = c[3];
        const proc = (c[4] ? "" : "offline, ") + c[2] + (c[2] === "processing" && rem !== null ? (rem >= 0 ? ", " + rem.toFixed(0) + " s left" : ', <span class="fail">' + (-rem).toFixed(0) + " s overdue</span>") : "");
        h += row(nm, c[0], c[1], proc);
      });
    }
    h += "</table>";
    const done = st ? st.done : 0;
    h += '<div class="kv"><span>t = <b>' + S.t.toFixed(1) + " s</b> of " + run.t_end.toFixed(0) + " s, wafers done <b>" + done + "/" + m.wafers + "</b></span>" +
      "<span>run total <b>" + m.wph.toFixed(1) + "</b> wafers/h, <b>" + m.operator_pauses + "</b> operator pauses, <b>" + m.wrong_decisions + "</b> wrong decisions</span></div>";
    const f = run.faults.map((x) => x.text + " &rarr; " + (x.outcome || "not triggered")).join("; ");
    h += '<div class="note" style="margin-top:4px">' + (f ? "Injected: " + f : "No fault injected.") + "</div>";
    $("state").innerHTML = h;
  }

  // ---------------------------------------------------------------- Boss Check: sense, decide, check, act
  const where = (x) => x.where + ": tracking " + (x.tracking === null ? "empty" : "wafer " + x.tracking) + ", sensor " + (x.sensor ? "wafer" : "empty");
  function drawLoop(k) {
    const run = S.run, st = k >= 0 ? run.steps[k] : null, code = (a) => "<code>" + esc(a) + "</code>";
    let cells;
    if (!st) cells = [["", "Sense", "first reading at t = 0"], ["", "Decide", "&ndash;"], ["", "Check", "&ndash;"], ["", "Act", "&ndash;"]];
    else {
      const sense = st.mismatches.length ? ["bad", "Sense", "Disagree at " + st.mismatches.map((m) => esc(m.where)).join(" and ") + " (red in the table)"]
        : ["ok", "Sense", "Tracking and sensors agree"];
      const conf = st.confidence != null ? ", confidence " + Number(st.confidence).toFixed(2) : "";
      const decide = st.source === "llm" ? ["", "Decide", "Model: " + code(st.proposed) + conf]
        : st.source === "rule" ? ["", "Decide", "Fixed rule: " + code(st.proposed)]
        : ["", "Decide", "Plain code: " + code(st.proposed) + " (only move)"];
      const check = st.verdict !== "allow" ? ["bad", "Check", esc(st.rule) + ": " + esc(st.guardrail_reason || "unsafe state") + ", operator asked"]
        : st.blocked.length ? ["warn", "Check", "Refused " + st.blocked.map((b) => esc(b.rule) + " " + code(b.action)).join(", ") + ", next one passed"]
        : ["ok", "Check", "Rules G1 to G7 pass"];
      const act = st.executed === "ask_operator" ? ["bad", "Act", "Tool paused: " + esc(st.result)]
        : ["", "Act", esc(st.result)];
      cells = [sense, decide, check, act];
    }
    $("loop").innerHTML = '<div class="lh"><span><b>Sense &rarr; decide &rarr; check &rarr; act</b> for the step on screen</span><span>' +
      (st ? "step " + (k + 1) + " of " + run.steps.length + ", t = " + st.t0.toFixed(1) + " s" : "") + "</span></div>" +
      '<div class="cells">' + cells.map(([c, h, t], i) => '<div class="lp ' + c + '"' + (st ? ' title="' + esc(i === 0 ? st.mismatches.map(where).join("; ") || "no disagreement" : i === 1 ? st.reason : i === 3 ? st.executed : "") + '"' : "") + "><b>" + (i + 1) + ". " + h + "</b><span>" + t + "</span></div>").join("") + "</div>" +
      '<div id="vs"></div>';
    drawVs();
  }
  function counts(run, t) {
    const k = stepAt(run, t);
    return { done: k >= 0 ? run.steps[k].state.done : 0, pauses: run.ops.filter(([a]) => a <= t).length,
      paused: run.ops.some(([a, b]) => t >= a && t < b), end: t >= run.t_end };
  }
  function otherRun() {
    const o = D.runs[S.run.scenario.id + "|" + (S.run.policy === "agent" ? "baseline" : "agent")];
    if (o && !o.ops) prep(o);
    return o;
  }
  function drawVs() {
    const o = otherRun(), el = $("vs");
    if (!el) return;
    if (!o) { el.innerHTML = ""; return; }
    const t = S.t, W = S.run.scenario.n_wafers;
    const line = (run) => { const c = counts(run, t), now = c.end ? "finished at " + run.t_end.toFixed(0) + " s" : c.paused ? '<span class="fail">waiting for the operator</span>' : "running";
      return "<span><b>" + (run.policy === "agent" ? "agent" : "fixed rule") + "</b> " + c.done + " of " + W + " done, " + c.pauses + " pause" + (c.pauses === 1 ? "" : "s") + ", " + now + "</span>"; };
    el.innerHTML = "<span>Same time, other controller:</span>" + line(o) +
      '<button id="vs-go" title="Same scenario and time, other controller">Show ' + (o.policy === "agent" ? "agent" : "fixed rule") + "</button>";
    $("vs-go").onclick = () => { storyExit(); const t0 = S.t; $("pol").value = o.policy; load(o); seek(Math.min(t0, o.t_end)); };
  }

  // ---------------------------------------------------------------- guided story (chapters made by build_demo.py from the S3 recordings)
  function storyIdle() {
    if (!D.story) { $("storybar").hidden = true; return; }
    $("storytxt").innerHTML = "<b>New here?</b> The guided story takes about one minute. In scenario S3 a wafer sticks in a chamber: " +
      "watch the agent check, retry and work around it, then watch the fixed rule stop the tool on the same fault.";
    $("storyctl").innerHTML = '<button class="go" id="st-go">Start the guided story</button>';
    $("st-go").onclick = () => storyGo(0);
  }
  function storyShow() {
    const chs = D.story.chapters, ch = chs[ST.i], n = chs.length;
    $("storytxt").innerHTML = "<b>" + (ST.i + 1) + ". " + esc(ch.title) + ".</b> " + esc(ch.text);
    $("storyctl").innerHTML = "<span>" + (ST.i + 1) + " / " + n + '</span><button id="st-prev"' + (ST.i ? "" : " disabled") + '>&lt; Back</button>' +
      '<button class="go" id="st-next">' + (ST.i + 1 < n ? "Next &gt;" : "Finish") + '</button><button id="st-x">Exit</button>';
    $("st-prev").onclick = () => storyGo(ST.i - 1);
    $("st-next").onclick = () => (ST.i + 1 < n ? storyGo(ST.i + 1) : storyExit());
    $("st-x").onclick = storyExit;
    $("st-next").focus({ preventScroll: true });
  }
  function storyGo(i) {
    if (!D.story) return;
    const ch = D.story.chapters[i], key = ch.sc + "|" + ch.pol, fwd = i > ST.i || !ST.on;
    showTab("p-replay");
    ST.on = true; ST.i = i;
    let from = S.t;
    if (S.run !== D.runs[key]) {
      $("sc").value = ch.sc; fillPol(); $("pol").value = ch.pol;
      load(D.runs[key]);                                  // load() starts at t = 0
      if (!fwd) from = ch.t;
    }
    S.pin = null; S.target = null;
    if (fwd && ch.t > from + 0.01 && ch.t - from <= 600) {   // play forward to the chapter in about 3 s
      S.t = from; S.target = ch.t; S.targetPin = ch.i == null ? null : ch.i; S.rate = Math.max(10, (ch.t - from) / 3); setPlay(true); render();
    } else { setPlay(false); S.t = ch.t; S.pin = ch.i == null ? null : ch.i; render(); }
    storyShow();
  }
  function storyExit() { if (!ST.on) return; ST.on = false; S.target = null; storyIdle(); }

  // ---------------------------------------------------------------- timeline
  function drawTimeline() {
    const run = S.run, { ctx, w, h } = Plot.fit($("tl"));
    const cats = ["Operator", "Robot"].concat(run.pmIdx.map((i) => run.stations[i].name).reverse());
    const bars = [];
    run.pm_log.forEach(([idx, wid, a, b]) => { const y = cats.length - 1 - run.pmIdx.indexOf(idx); bars.push({ x0: a, x1: b, y0: y - 0.36, y1: y + 0.36, color: C.proc, edge: "#8a5a1c", label: String(wid), ink: "#262626" }); });
    for (const g of run.segments) if (g.kind !== "wait") bars.push({ x0: g.t0, x1: g.t0 + g.T, y0: 1 - 0.3, y1: 1 + 0.3, color: C.arm });
    for (const [a, b] of run.ops) bars.push({ x0: a, x1: b, y0: -0.36, y1: 0.36, color: "#c00000", label: "pause" });
    const marks = { x: [], y: [] };
    run.steps.forEach((st) => { if (st.blocked.length) { marks.x.push(st.t0); marks.y.push(1); } });
    Plot.drawAxes(ctx, { x: 62, y: 18, w: w - 62 - 14, h: h - 18 - 32 }, { xlim: [0, run.t_end], ylim: [-0.6, cats.length - 0.4], ycats: cats, xlabel: "t (s)",
      title: "Timeline: chamber processes (wafer number), robot motion, operator pauses; x marks a refused proposal", bars,
      series: [{ x: marks.x, y: marks.y, line: false, marker: "x", color: "#b35c00", msize: 4 }], vlines: [{ x: S.t, color: "#262626", dash: false, width: 1 }], legend: false });
  }

  // ---------------------------------------------------------------- playback
  function render() {
    const k = S.pin != null ? S.pin : stepAt(S.run, S.t);
    drawView(); updateLog(k); drawState(k); drawLoop(k); drawTimeline();
    $("scrub").value = String(Math.round(1000 * S.t / S.run.t_end));
    const st = k >= 0 ? S.run.steps[k] : null;
    $("status").innerHTML = "<span><b>" + esc(S.run.scenario.id) + "</b> " + esc(POL[S.run.policy]) + "</span><span>t = " + S.t.toFixed(1) + " s</span>" +
      (st ? "<span>" + esc(st.executed) + ": <i>" + esc(st.reason) + "</i></span>" : "") + "<small>Replay of a recorded run. Built " + esc(D.built) + ".</small>";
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
  function pick() { const r = D.runs[$("sc").value + "|" + $("pol").value]; if (r) load(r); }
  function showTab(id) {
    document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("on", x.dataset.tab === id));
    document.querySelectorAll(".page").forEach((p) => p.classList.toggle("on", p.id === id));
    document.querySelectorAll(".toolbar").forEach((tb) => (tb.hidden = tb.dataset.for !== id));
    $("storybar").hidden = id !== "p-replay" || !D.story;
    if (id === "p-replay" && S.run) render();
  }
  function fillPol() {
    const sc = $("sc").value, keep = $("pol").value, have = ["agent", "baseline"].filter((p) => D.runs[sc + "|" + p]);
    $("pol").innerHTML = have.map((p) => '<option value="' + p + '">' + POL[p] + "</option>").join("");
    if (have.includes(keep)) $("pol").value = keep;
  }

  // ---------------------------------------------------------------- results and about tabs
  function table(head, rows) {
    return '<table class="tbl"><tr>' + head.map((x) => "<th>" + esc(x) + "</th>").join("") + "</tr>" +
      rows.map((r) => "<tr>" + r.map((c) => "<td" + (typeof c === "number" ? ' class="num"' : "") + ">" + esc(c) + "</td>").join("") + "</tr>").join("") + "</table>";
  }
  function buildResults() {
    const R = D.results, hasAgent = R.some((r) => r.policy === "agent");
    let h = "";
    if (!hasAgent) h += '<p class="warnbox"><b>Agent runs are not recorded yet.</b> This build holds the baseline only. The agent rows, the comparison and the agent\'s wrong decisions appear here after <code>python -m wafer_agent.harness</code> has been run with API credentials.</p>';
    h += "<h2>Summary over " + (D.summary[0] ? D.summary[0].scenarios : 0) + " scenarios (fixed seeds, 12 wafers each)</h2>";
    const keys = [["policy", "Controller"], ["wafers_done", "Wafers done"], ["wafers_total", "of"], ["mean_wph", "Mean wafers/h"], ["mean_wph_normal", "Mean wafers/h, no fault"], ["mean_robot_idle_pct", "Robot idle %"],
      ["faults", "Faults injected"], ["recovered", "Recovered, no operator"], ["contained", "Contained"], ["needed_operator", "Tool stopped for operator"], ["operator_pauses", "Operator pauses"], ["avoidable_pauses", "of which avoidable"], ["wrong_decisions", "Wrong decisions"]];
    h += table(keys.map((k) => k[1]), D.summary.map((s) => keys.map((k) => (k[0] === "policy" ? POL[s.policy] : s[k[0]]))));
    h += "<p>Recovered: the fault was cleared with no operator. Contained: production went on without the faulty chamber and an operator is needed after the run. A pause is avoidable when no wafer was lost and no interlock fired. Operator time is an assumed 120 s per pause and is included in wafers per hour.</p>";
    for (const [name, cap] of [["fig_throughput", "Throughput per scenario"], ["fig_pauses_wrong", "Operator pauses and wrong decisions per scenario"], ["fig_fault_outcomes", "What happened to each injected fault"]])
      if (D.figs[name]) h += "<h2>" + cap + '</h2><img alt="' + cap + '" src="' + D.figs[name] + '">';
    h += "<h2>All runs</h2>" + table(["Scenario", "Controller", "Done", "Wafers/h", "Robot idle %", "Faults", "Recovered", "Contained", "Stopped for operator", "Operator pauses", "Wrong decisions"],
      R.map((r) => [r.scenario + " " + r.title, POL[r.policy], r.done + "/" + r.wafers, +r.wph, +r.robot_idle_pct, +r.faults, +r.recovered, +r.contained, +r.needed_operator, +r.operator_pauses, +r.wrong_decisions]));
    h += "<h2>Wrong decisions and operator pauses, case by case</h2>";
    let any = false;
    for (const key of Object.keys(D.wrong)) {
      const d = D.wrong[key], [sc, pol] = key.split("|");
      if (!d.wrong.length && !d.pauses.length) continue;
      any = true;
      h += "<p><b>" + esc(sc) + " / " + esc(POL[pol]) + "</b><br>" + d.faults.map((f) => "Fault: " + esc(f.text) + " &rarr; " + esc(f.outcome || "not triggered")).join("<br>");
      for (const x of d.wrong) h += "<br>t = " + x.t + " s, <span class=\"risk\">" + esc(x.kind) + "</span>: " + esc(x.text) + (x.agent_reason ? " Reason given: &ldquo;" + esc(x.agent_reason) + "&rdquo;" : "");
      for (const q of d.pauses) h += "<br>t = " + q.t + " s, <span class=\"fail\">operator pause</span> (" + esc(q.source) + ", " + (q.avoidable ? "avoidable" : "needed") + "): " + esc(q.reason);
      h += "</p>";
    }
    if (!any) h += "<p>None.</p>";
    $("res").innerHTML = h;
    $("res-note").textContent = "Generated by python -m wafer_agent.harness. Same scenarios, same seeds, same guardrail for both controllers.";
  }
  function buildAbout() {
    $("abt").innerHTML = D.about;
  }

  function build() {
    const ids = Array.from(new Set(Object.keys(D.runs).map((k) => k.split("|")[0])));
    const title = {}; Object.values(D.runs).forEach((r) => (title[r.scenario.id] = r.scenario.title));
    $("sc").innerHTML = ids.map((i) => '<option value="' + i + '">' + i + ": " + esc(title[i]) + "</option>").join("");
    if (ids.includes(D.start)) $("sc").value = D.start;
    fillPol();
    $("sc").onchange = () => { storyExit(); fillPol(); pick(); };
    $("pol").onchange = () => { storyExit(); pick(); };
    $("play").onclick = () => { S.pin = null; S.target = null; if (!S.playing && S.t >= S.run.t_end) S.t = 0; setPlay(!S.playing); };
    $("storybtn").onclick = () => storyGo(0);
    document.querySelectorAll('.sitenav a[href="agent.html#story"]').forEach((a) => (a.onclick = (e) => { e.preventDefault(); storyGo(0); }));
    $("restart").onclick = () => { setPlay(false); seek(0); };
    $("next").onclick = () => { const k = stepAt(S.run, S.t); if (k + 1 < S.run.steps.length) seek(S.run.steps[k + 1].t0 > S.t ? S.run.steps[k + 1].t0 : S.run.t_end); else seek(S.run.t_end); };
    $("prev").onclick = () => { const k = stepAt(S.run, S.t - 1e-6); seek(k > 0 ? S.run.steps[S.run.steps[k].t0 < S.t - 1e-6 ? k : k - 1].t0 : 0); };
    $("scrub").oninput = () => { setPlay(false); seek(S.run.t_end * (+$("scrub").value) / 1000); };
    $("openrec").onclick = () => $("file").click();
    $("file").onchange = (e) => { const f = e.target.files[0]; if (!f) return; f.text().then((txt) => { try { load(JSON.parse(txt)); } catch (err) { $("status").textContent = "Not a recording file: " + err.message; } }); };
    document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));
    root.addEventListener("resize", () => S.run && render());
    document.addEventListener("keydown", (e) => { if (e.code === "Space" && e.target.tagName !== "SELECT" && e.target.tagName !== "INPUT") { e.preventDefault(); $("play").click(); } });
    buildResults(); buildAbout();
    // deep link: agent.html#sc=S2&pol=agent&t=266 opens that scenario, controller and time (used for screenshots too)
    const q = new URLSearchParams(location.hash.slice(1));
    if (q.get("sc") && ids.includes(q.get("sc"))) { $("sc").value = q.get("sc"); fillPol(); }
    if (q.get("pol") && D.runs[$("sc").value + "|" + q.get("pol")]) $("pol").value = q.get("pol");
    pick();
    storyIdle();
    if (q.get("t")) seek(+q.get("t"));
    if (q.get("tab")) { const b = document.querySelector('#tabs button[data-tab="' + q.get("tab") + '"]'); if (b) b.click(); }
    if (q.has("story")) storyGo(0);
    root.addEventListener("hashchange", () => { if (location.hash === "#story") storyGo(0); });
    root.requestAnimationFrame(tick);
  }
  root.AgentDemo = { build, S, ST, storyGo, storyExit };
})(window);
