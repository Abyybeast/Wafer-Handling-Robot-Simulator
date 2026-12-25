/* Start page: one recorded lot played twice side by side, with a keyword reader and with the AI agent (scenario K29).
 * window.LIVE is made by tools/build_start.py from the two recordings: the robot pose every LIVE.dt seconds, where each
 * wafer is, and the chamber processes. Nothing is computed here but the drawing. */
(function () {
  "use strict";
  const L = window.LIVE, $ = (id) => document.getElementById(id), box = $("live");
  if (!L || !box) return;
  const C = { tc: "#eceae6", wall: "#a9a39a", pm: "#f6f4f1", ll: "#e6dfd3", arm: "#4a5058", blade: "#8a9098", neu: "#c7d3e0", proc: "#f7b27e", done: "#9fcf9f", ink: "#1d1d1f", acc: "#b84a0c", bad: "#b3261e", ok: "#1f7342" };
  const sides = L.runs.map((run, i) => ({ run, cv: $("lv" + i), say: $("ls" + i), last: null }));
  const T0 = L.t0, T1 = L.t1, G = L.geom, still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let t = T0, playing = false, hold = 0, prev = 0, cue = 0, seen = false;

  function pose(run, tt) {
    const k = Math.max(0, Math.min(run.arm.length - 1, (tt - T0) / L.dt)), i = Math.floor(k), f = k - i, a = run.arm[i], b = run.arm[Math.min(i + 1, run.arm.length - 1)];
    return [(a[0] + (b[0] - a[0]) * f) / 1000, (a[1] + (b[1] - a[1]) * f) / 1000];
  }
  function draw(side) {
    const { run, cv } = side, w = cv.clientWidth, h = cv.clientHeight, dpr = Math.min(3, window.devicePixelRatio || 1);
    if (!w) return;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    const c = cv.getContext("2d"), s = Math.min(w / 1.9, h / 1.82), X = (x) => w / 2 + x * s, Y = (y) => h / 2 + 0.02 * s - y * s, fs = Math.max(11, Math.min(15, s * 0.058));
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, w, h); c.textAlign = "center"; c.textBaseline = "middle"; c.lineJoin = "round";
    const poly = (pts, fill, stroke, wd, dash) => { c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(X(x), Y(y)) : c.moveTo(X(x), Y(y)))); c.closePath(); c.fillStyle = fill; c.fill(); c.strokeStyle = stroke; c.lineWidth = wd || 1; c.setLineDash(dash || []); c.stroke(); c.setLineDash([]); };
    const disc = (x, y, r, fill, stroke, txt) => { c.beginPath(); c.arc(X(x), Y(y), r * s, 0, 2 * Math.PI); c.fillStyle = fill; c.fill(); if (stroke) { c.strokeStyle = stroke; c.lineWidth = 1; c.stroke(); } if (txt != null) { c.fillStyle = C.ink; c.font = "600 " + fs + "px Helvetica,Arial,sans-serif"; c.fillText(txt, X(x), Y(y)); } };
    const where = {}; for (const [tt, wid, loc] of run.moves) if (tt <= t) where[wid] = loc;
    const state = (wid) => { let v = "neu"; for (const [, q, a, b] of run.proc) if (q === wid && a <= t) v = t < b ? "proc" : "done"; return C[v]; };
    const asked = t >= L.notes[1].t, broken = !run.ok && t >= L.bad.t;
    L.stations.forEach((st) => {
      const ca = Math.cos(st.a), sa = Math.sin(st.a), pt = (u, v) => [u * ca - v * sa, u * sa + v * ca], hot = asked && st.name === L.keep;
      poly([pt(0.46, -0.22), pt(0.89, -0.22), pt(0.89, 0.22), pt(0.46, 0.22)], hot && broken ? "#fbe3e0" : st.pm ? C.pm : C.ll, hot ? (broken ? C.bad : C.acc) : C.wall, hot ? 2.5 : 1, hot && !broken ? [6, 4] : null);
    });
    const pent = []; for (let i = 0; i < 5; i++) { const a = (54 + 72 * i) * Math.PI / 180; pent.push([0.47 * Math.cos(a), 0.47 * Math.sin(a)]); }
    poly(pent, C.tc, C.wall);
    let held = null; const lots = {};
    for (const [wid, loc] of Object.entries(where)) {
      if (loc === "blade") held = +wid;
      else { const st = L.stations.find((q) => q.name === loc); if (st.pm) disc(G.r_st * Math.cos(st.a), G.r_st * Math.sin(st.a), G.R_w, state(+wid), C.ink, wid); else { const n = lots[loc] = lots[loc] || [0, 0]; n[state(+wid) === C.done ? 1 : 0]++; } }
    }
    for (const st of L.stations) if (!st.pm) { const n = lots[st.name] || [0, 0]; const x = G.r_st * Math.cos(st.a), y = G.r_st * Math.sin(st.a), sum = n[0] + n[1];
      if (G.R_w * s < 24) { disc(x, y, G.R_w, n[0] ? C.neu : n[1] ? C.done : "#fff", C.wall, sum); continue; }
      disc(x, y, G.R_w, n[0] ? C.neu : n[1] ? C.done : "#fff", C.wall);                                     // a count, not the number of a wafer: say so
      c.fillStyle = C.ink; c.font = "600 " + fs + "px Helvetica,Arial,sans-serif"; c.fillText(sum, X(x), Y(y) - 0.42 * fs); c.font = Math.max(10, 0.72 * fs) + "px Helvetica,Arial,sans-serif"; c.fillText(sum === 1 ? "wafer" : "wafers", X(x), Y(y) + 0.62 * fs); }
    c.font = "600 " + fs + "px Helvetica,Arial,sans-serif";
    for (const st of L.stations) {              // names stand beside the boxes, on the side that faces away from the wafers' paths
      const hot = asked && st.name === L.keep, off = 0.22 + 21 / s, v = Math.cos(st.a) < -0.1 ? -off : off;
      c.fillStyle = hot ? (broken ? C.bad : C.acc) : C.ink;
      if (st.name === "PM2" && s < 130) { c.fillText(st.name, X(0), Y(0.895) - 0.75 * fs); continue; }      // phone: beside the box it would sit on the name of PM3
      const half = c.measureText(st.name).width / 2 + 3, x = X(G.r_st * Math.cos(st.a) - v * Math.sin(st.a) + (st.name === "PM2" ? 2 * off : 0));
      c.fillText(st.name, Math.max(half, Math.min(w - half, x)), Y(G.r_st * Math.sin(st.a) + v * Math.cos(st.a)));
    }
    const [phi, r] = pose(run, t), rw = Math.max(0.02, Math.min(G.L1 + G.L2 - 1e-6, r - G.d_w)), a1 = phi + Math.acos(Math.min(1, rw / (G.L1 + G.L2)));
    const el = [G.L1 * Math.cos(a1), G.L1 * Math.sin(a1)], wr = [rw * Math.cos(phi), rw * Math.sin(phi)], tip = [r * Math.cos(phi), r * Math.sin(phi)];
    const line = (a, b, wd, col) => { c.strokeStyle = col; c.lineWidth = wd * s; c.lineCap = "round"; c.beginPath(); c.moveTo(X(a[0]), Y(a[1])); c.lineTo(X(b[0]), Y(b[1])); c.stroke(); };
    line(wr, tip, 0.05, C.blade); line([0, 0], el, 0.085, C.arm); line(el, wr, 0.065, C.arm); disc(0, 0, 0.07, "#fff", C.ink);
    if (held !== null) disc(tip[0], tip[1], G.R_w, state(held), C.ink, held);
  }
  function words() {
    L.notes.forEach((n, i) => $("ln" + i).classList.toggle("on", t >= n.t));
    $("ln0").classList.toggle("old", t >= L.notes[1].t);
    for (const sd of sides) {
      let s = sd.run.say[0]; for (const x of sd.run.say) if (x[0] <= t + 1e-6) s = x;
      if (s !== sd.last) { sd.last = s; sd.say.textContent = s[1]; sd.say.className = "say1 " + (s[2] || ""); }
    }
    $("lbar").style.width = 100 * (t - T0) / (T1 - T0) + "%"; $("lclk").textContent = "Clock " + Math.round(t) + " s";
  }
  function render() { sides.forEach(draw); words(); }
  function button() { $("lplay").textContent = playing ? "Pause" : t >= T1 ? "Play again" : "Play"; }
  function frame(now) {
    if (!playing) return;
    const dt = Math.min(0.05, (now - prev) / 1000); prev = now;
    if (hold > 0) hold -= dt;
    else {
      t = Math.min(T1, t + dt * L.speed);
      if (cue < L.holds.length && t >= L.holds[cue][0]) { t = L.holds[cue][0]; hold = L.holds[cue][1]; cue++; }
      render();
      if (t >= T1) { playing = false; button(); return; }
    }
    requestAnimationFrame(frame);
  }
  function play(on) { if (on && t >= T1) { t = T0; cue = 0; hold = 0; } playing = on; button(); if (on) { prev = performance.now(); requestAnimationFrame(frame); } }
  $("lplay").onclick = () => { seen = true; play(!playing); };
  window.addEventListener("resize", render);
  if (still) { t = T1; cue = L.holds.length; }               // reduced motion: show the end, let the visitor press Play
  render(); button();
  if (!still && "IntersectionObserver" in window) new IntersectionObserver((es, ob) => { if (es[0].isIntersecting && !seen) { seen = true; ob.disconnect(); play(true); } }, { threshold: 0.45 }).observe(box);
  const video = () => { if (location.hash === "#video") $("video").open = true; };      // the link next to the buttons opens the video
  window.addEventListener("hashchange", video); video();
  window.StartDemo = { at(x) { playing = false; t = x; render(); button(); }, get t() { return t; } };   // for screenshots
})();
