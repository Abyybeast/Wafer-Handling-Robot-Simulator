/* MATLAB-style 2D axes on a canvas: white axes, dark box, light grid, ticks on 1/2/5 x 10^k, title with units,
 * legend inside the box at the north-east corner, ColorOrder colours.
 *   Plot.figure(canvas, specs)   specs = [axes spec, ...] stacked vertically, or with spec.pos = [col, row, ncol, nrow]
 * axes spec: { title, xlabel, ylabel, xlim, ylim, min, logx, series: [...], hlines, vlines, bars, ycats, legend, notes } */
(function (root) {
  "use strict";
  const COLORS = ["#0072BD", "#D95319", "#EDB120", "#7E2F8E", "#77AC30", "#4DBEEE", "#A2142F"];
  const FONT = "10px Helvetica, Arial, sans-serif";
  const INK = "#262626", GRID = "#e6e6e6";

  function niceTicks(lo, hi, n) {
    if (!(hi > lo)) { hi = lo + 1; }
    const span = hi - lo, raw = span / Math.max(1, n || 5);
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const f = raw / mag, step = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * mag;
    const ticks = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) ticks.push(Math.abs(v) < step * 1e-9 ? 0 : v);
    return { ticks, step };
  }
  function fmt(v, step) {
    const d = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
    const s = v.toFixed(Math.min(d, 6));
    return s === "-0" || /^-0\.0*$/.test(s) ? s.replace("-", "") : s;
  }
  function fit(canvas) {
    const dpr = root.devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight, ctx = canvas.getContext("2d");
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h);
    return { ctx, w, h };
  }
  function autoLim(spec, axis) {
    let lo = Infinity, hi = -Infinity;
    const take = (v) => { if (Number.isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } };
    for (const s of spec.series || []) for (const v of (axis === "x" ? s.x : s.y) || []) take(v);
    if (axis === "y") { for (const h of spec.hlines || []) take(h.y); for (const b of spec.bars || []) { take(b.y0); take(b.y1); } }
    if (axis === "x") { for (const v of spec.vlines || []) take(v.x); for (const b of spec.bars || []) { take(b.x0); take(b.x1); } }
    if (!Number.isFinite(lo)) { lo = 0; hi = 1; }
    const m = axis === "y" ? spec.min : spec.xmin;
    if (m) { lo = Math.min(lo, m[0]); hi = Math.max(hi, m[1]); }
    if (hi - lo < 1e-12) { lo -= 1; hi += 1; }
    if (axis === "y" || spec.snapx) {
      const t = niceTicks(lo, hi, 4);
      lo = Math.floor(lo / t.step + 1e-9) * t.step; hi = Math.ceil(hi / t.step - 1e-9) * t.step;
    }
    return [lo, hi];
  }

  function drawAxes(ctx, r, spec) {
    const logx = !!spec.logx;
    const xl = spec.xlim || autoLim(spec, "x"), yl = spec.ylim || autoLim(spec, "y");
    const tx = logx ? (v) => Math.log10(v) : (v) => v;
    const X = (v) => r.x + ((tx(v) - tx(xl[0])) / (tx(xl[1]) - tx(xl[0]))) * r.w;
    const Y = (v) => r.y + r.h - ((v - yl[0]) / (yl[1] - yl[0])) * r.h;
    ctx.font = FONT; ctx.lineWidth = 1; ctx.setLineDash([]);
    let xt;
    if (logx) { xt = []; for (let e = Math.floor(Math.log10(xl[0])); e <= Math.ceil(Math.log10(xl[1])); e++) { const v = Math.pow(10, e); if (v >= xl[0] * 0.999 && v <= xl[1] * 1.001) xt.push(v); } xt = { ticks: xt, step: 1 }; }
    else xt = niceTicks(xl[0], xl[1], spec.nxt || Math.max(2, Math.floor(r.w / 70)));
    const yt = spec.ycats ? { ticks: spec.ycats.map((_, i) => i), step: 1 } : niceTicks(yl[0], yl[1], spec.nyt || Math.max(2, Math.min(6, Math.floor(r.h / 28))));
    ctx.strokeStyle = GRID; ctx.beginPath();
    for (const v of xt.ticks) { const px = Math.round(X(v)) + 0.5; ctx.moveTo(px, r.y); ctx.lineTo(px, r.y + r.h); }
    for (const v of yt.ticks) { const py = Math.round(Y(v)) + 0.5; ctx.moveTo(r.x, py); ctx.lineTo(r.x + r.w, py); }
    ctx.stroke();
    ctx.fillStyle = INK; ctx.textAlign = "right"; ctx.textBaseline = "middle";
    for (const v of yt.ticks) ctx.fillText(spec.ycats ? spec.ycats[v] : fmt(v, yt.step), r.x - 4, Y(v));
    if (spec.xticks !== false) {
      ctx.textAlign = "center"; ctx.textBaseline = "top";
      for (const v of xt.ticks) ctx.fillText(logx ? String(v) : fmt(v, xt.step), X(v), r.y + r.h + 3);
      if (spec.xlabel) ctx.fillText(spec.xlabel, r.x + r.w / 2, r.y + r.h + 15);
    }
    if (spec.ylabel) { ctx.save(); ctx.translate(r.x - (spec.ycats ? 44 : 36), r.y + r.h / 2); ctx.rotate(-Math.PI / 2); ctx.textAlign = "center"; ctx.textBaseline = "bottom"; ctx.fillText(spec.ylabel, 0, 0); ctx.restore(); }
    if (spec.title) { ctx.font = "bold " + FONT; ctx.textAlign = "left"; ctx.textBaseline = "bottom"; ctx.fillText(spec.title, r.x, r.y - 3); ctx.font = FONT; }
    ctx.save(); ctx.beginPath(); ctx.rect(r.x, r.y, r.w, r.h); ctx.clip();
    for (const b of spec.bars || []) {
      ctx.fillStyle = b.color || COLORS[0]; ctx.globalAlpha = b.alpha === undefined ? 1 : b.alpha;
      const x0 = X(b.x0), x1 = X(b.x1), y0 = Y(b.y1), y1 = Y(b.y0);
      ctx.fillRect(x0, y0, Math.max(1, x1 - x0), y1 - y0);
      ctx.globalAlpha = 1;
      if (b.edge) { ctx.strokeStyle = b.edge; ctx.strokeRect(x0 + 0.5, y0 + 0.5, Math.max(1, x1 - x0) - 1, y1 - y0 - 1); }
      if (b.label && x1 - x0 > 18) { ctx.fillStyle = b.ink || "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(b.label, (x0 + x1) / 2, (y0 + y1) / 2); }
    }
    for (const h of spec.hlines || []) { ctx.strokeStyle = h.color || INK; ctx.setLineDash(h.dash === false ? [] : [5, 3]); ctx.lineWidth = h.width || 1.2; ctx.beginPath(); ctx.moveTo(r.x, Y(h.y)); ctx.lineTo(r.x + r.w, Y(h.y)); ctx.stroke(); }
    for (const v of spec.vlines || []) { ctx.strokeStyle = v.color || INK; ctx.setLineDash(v.dash === false ? [] : [5, 3]); ctx.lineWidth = v.width || 1.2; ctx.beginPath(); ctx.moveTo(X(v.x), r.y); ctx.lineTo(X(v.x), r.y + r.h); ctx.stroke(); }
    ctx.setLineDash([]);
    (spec.series || []).forEach((s, i) => {
      const col = s.color || COLORS[i % COLORS.length];
      ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = s.width || 1.4; ctx.setLineDash(s.dash ? [5, 3] : []);
      if (s.line !== false) {
        ctx.beginPath(); let pen = false, py = 0;
        for (let k = 0; k < s.x.length; k++) {
          const xv = s.x[k], yv = s.y[k];
          if (!Number.isFinite(xv) || !Number.isFinite(yv)) { pen = false; continue; }
          const px = X(xv), pyy = Y(yv);
          if (pen) { if (s.step) ctx.lineTo(px, py); ctx.lineTo(px, pyy); } else { ctx.moveTo(px, pyy); pen = true; }
          py = pyy;
        }
        ctx.stroke();
      }
      ctx.setLineDash([]);
      if (s.stem) { ctx.lineWidth = 1; ctx.beginPath(); for (let k = 0; k < s.x.length; k++) { if (!Number.isFinite(s.y[k])) continue; ctx.moveTo(X(s.x[k]), Y(0)); ctx.lineTo(X(s.x[k]), Y(s.y[k])); } ctx.stroke(); }
      if (s.marker) {
        const m = s.msize || 3;
        for (let k = 0; k < s.x.length; k++) {
          if (!Number.isFinite(s.x[k]) || !Number.isFinite(s.y[k])) continue;
          const px = X(s.x[k]), pyy = Y(s.y[k]);
          ctx.beginPath();
          if (s.marker === "s") ctx.rect(px - m, pyy - m, 2 * m, 2 * m);
          else if (s.marker === "x") { ctx.moveTo(px - m, pyy - m); ctx.lineTo(px + m, pyy + m); ctx.moveTo(px + m, pyy - m); ctx.lineTo(px - m, pyy + m); }
          else if (s.marker === "d") { ctx.moveTo(px, pyy - m - 1); ctx.lineTo(px + m + 1, pyy); ctx.lineTo(px, pyy + m + 1); ctx.lineTo(px - m - 1, pyy); ctx.closePath(); }
          else ctx.arc(px, pyy, m, 0, 2 * Math.PI);
          if (s.fill === false || s.marker === "x") { ctx.lineWidth = 1.2; ctx.stroke(); } else ctx.fill();
        }
      }
    });
    for (const n of spec.notes || []) {
      ctx.font = n.bold ? "bold " + FONT : FONT; ctx.fillStyle = n.color || INK; ctx.textAlign = n.align || "left"; ctx.textBaseline = n.base || "bottom";
      ctx.fillText(n.text, X(n.x) + (n.dx || 0), Y(n.y) + (n.dy || 0));
    }
    ctx.restore();
    ctx.strokeStyle = INK; ctx.lineWidth = 1; ctx.strokeRect(Math.round(r.x) + 0.5, Math.round(r.y) + 0.5, Math.round(r.w), Math.round(r.h));
    const leg = (spec.series || []).map((s, i) => ({ name: s.name, color: s.color || COLORS[i % COLORS.length], dash: s.dash, marker: s.marker, line: s.line !== false }))
      .concat((spec.hlines || []).map((h) => ({ name: h.name, color: h.color || INK, dash: h.dash !== false, line: true })))
      .concat(spec.extraLegend || []).filter((s) => s.name);
    if (leg.length && spec.legend !== false) legend(ctx, r, leg, spec.legendLoc);
    return { X, Y, xl, yl };
  }

  function legend(ctx, r, items, loc) {
    ctx.font = FONT;
    const wmax = Math.max(...items.map((s) => ctx.measureText(s.name).width));
    const bw = wmax + 30, bh = items.length * 13 + 5;
    const bx = loc === "nw" ? r.x + 5 : r.x + r.w - bw - 5, by = loc === "sw" || loc === "se" ? r.y + r.h - bh - 5 : r.y + 5;
    const bx2 = loc === "se" ? r.x + r.w - bw - 5 : loc === "sw" ? r.x + 5 : bx;
    ctx.fillStyle = "rgba(255,255,255,0.92)"; ctx.fillRect(bx2, by, bw, bh);
    ctx.strokeStyle = "#7f7f7f"; ctx.lineWidth = 0.8; ctx.strokeRect(bx2 + 0.5, by + 0.5, bw, bh);
    items.forEach((s, i) => {
      const y = by + 9 + i * 13;
      ctx.strokeStyle = s.color; ctx.fillStyle = s.color; ctx.lineWidth = 1.4; ctx.setLineDash(s.dash ? [4, 2] : []);
      if (s.line) { ctx.beginPath(); ctx.moveTo(bx2 + 5, y); ctx.lineTo(bx2 + 22, y); ctx.stroke(); }
      ctx.setLineDash([]);
      if (s.marker) { ctx.beginPath(); ctx.arc(bx2 + 13.5, y, 2.5, 0, 2 * Math.PI); ctx.fill(); }
      if (s.patch) { ctx.fillRect(bx2 + 6, y - 4, 15, 8); }
      ctx.fillStyle = INK; ctx.textAlign = "left"; ctx.textBaseline = "middle"; ctx.fillText(s.name, bx2 + 26, y);
    });
  }

  /** Draw axes specs into a canvas. Without pos, axes are stacked vertically with a shared left margin. */
  function figure(canvas, specs, opts) {
    opts = opts || {};
    const { ctx, w, h } = fit(canvas);
    const L = opts.L || 54, R = opts.R || 12, T = opts.T || 20, B = opts.B || 32, GAP = opts.gap || 30, HG = opts.hgap || 62;
    const cols = opts.cols || 1, rows = opts.rows || specs.length / cols;
    const aw = (w - L - R - HG * (cols - 1)) / cols, ah = (h - T - B - GAP * (rows - 1)) / rows;
    const out = [];
    specs.forEach((s, i) => {
      const pos = s.pos || [i % cols, Math.floor(i / cols), 1, 1];
      const r = { x: L + pos[0] * (aw + HG), y: T + pos[1] * (ah + GAP), w: aw * pos[2] + HG * (pos[2] - 1), h: ah * pos[3] + GAP * (pos[3] - 1) };
      if (r.w > 20 && r.h > 10) out.push(drawAxes(ctx, r, s));
    });
    return { ctx, out, w, h };
  }

  root.Plot = { COLORS, niceTicks, fit, drawAxes, figure, legend, fmt };
})(typeof self !== "undefined" ? self : globalThis);
