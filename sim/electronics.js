/* Electronics tab (provisional): the routed board WRH-E01 drawn from the board file, with a DC IR-drop study on the
 * track network of one net. Project tree | layout view with field overlay and probe | inputs, results, plots. */
(function () {
  "use strict";
  const el = window.el, B = window.LAB.board, S = window.LabPCB;
  const LCOL = ["#c83434", "#7fc87f", "#ce7d2c", "#4fcbcb", "#db628b", "#4d7fc4"];      // KiCad layer colours
  const f = (v, d) => (Number.isFinite(v) ? v.toFixed(d === undefined ? 2 : d) : "-");
  const drive = (window.CAD_DATA && window.CAD_DATA.drive && window.CAD_DATA.drive.rows) || [];
  let iDef = 1, iSrc = "estimate: 1 A test current; set it to the load of the rail";
  if (drive.length) {
    const best = drive.map((r) => [r.peak_A[0], r.move]).sort((a, b) => b[0] - a[0])[0];
    iDef = Math.round(best[0] * 1000) / 1000;
    iSrc = "study: peak phase current of the theta-1 motor (nets M1_U, M1_V, M1_W), " + best[1] + " (report/results.json, drive torques from the CAD inertias)";
  }
  const ROWS = [
    { key: "I", label: "Current", unit: "A", value: iDef, rec: [0.05, 5], phys: [0.001, 30], step: 0.001, source: iSrc },
    { key: "T", label: "Copper temperature", unit: "degC", value: 20, rec: [20, 85], phys: [-40, 130], step: 1,
      source: "design: 20 degC, the reference temperature of IEC 60028; FR-4 boards are rated to 130 degC (IPC-4101 /21, Tg)" },
  ];
  const state = { net: null, src: null, load: null, I: iDef, T: 20, overlay: "V", layers: B.layers.map(() => true), res: null, view: null };
  const netCount = {};
  for (const s of B.segs) netCount[s[6]] = (netCount[s[6]] || 0) + 1;
  const zoneNets = new Set(B.zones.map((z) => z[0]));
  const nets = Object.keys(netCount).map(Number).sort((a, b) => netCount[b] - netCount[a]);
  let cv, hud, plotCv, resBox, treeBox, selSrc, selLoad, msg;

  function padsOf(net) { return B.pads.map((p, i) => ({ p, i })).filter((o) => o.p[7] === net); }
  function padName(o) { return o.p[0] + "." + o.p[1]; }

  function pickDefaults() {
    const ps = padsOf(state.net);
    const g = S.graph(B, state.net, state.T);
    const comp = (k) => g.island(k);
    // largest group of pads that the tracks join; source = first pad, load = the pad farthest from it
    const groups = {};
    ps.forEach((o, k) => { (groups[comp(k)] = groups[comp(k)] || []).push(o); });
    const big = Object.values(groups).sort((a, b) => b.length - a.length)[0] || [];
    state.src = big.length ? big[0].i : null;
    let far = null, d = -1;
    for (const o of big.slice(1)) { const dd = Math.hypot(o.p[2] - big[0].p[2], o.p[3] - big[0].p[3]); if (dd > d) { d = dd; far = o; } }
    state.load = far ? far.i : null;
    for (const [sel, v] of [[selSrc, state.src], [selLoad, state.load]]) {
      sel.replaceChildren(...ps.map((o) => el("option", { value: o.i }, padName(o))));
      if (v !== null) sel.value = v;
    }
  }

  function solve() {
    const t0 = performance.now();
    state.res = S.solve(B, state.net, state.src, state.load, state.I, state.T);
    state.ms = performance.now() - t0;
    report(); draw(); plots();
  }

  // ------------------------------------------------------------------ layout view
  function fitView() {
    const w = cv.clientWidth, h = cv.clientHeight, xs = B.edge.flatMap((e) => [e[0], e[2]]), ys = B.edge.flatMap((e) => [e[1], e[3]]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const k = Math.min((w - 30) / (x1 - x0), (h - 60) / (y1 - y0));
    state.view = { k, ox: (w - k * (x1 - x0)) / 2 - k * x0, oy: (h - k * (y1 - y0)) / 2 - k * y0 + 8 };
  }
  function cmap(u) {                                         // parula-like: blue, teal, yellow
    u = Math.max(0, Math.min(1, u));
    const stops = [[53, 42, 135], [15, 92, 221], [18, 125, 216], [7, 156, 207], [21, 177, 180], [89, 189, 140], [165, 190, 107], [225, 185, 82], [252, 206, 46], [249, 251, 14]];
    const x = u * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(x)), t = x - i;
    return "rgb(" + stops[i].map((c, j) => Math.round(c + t * (stops[i + 1][j] - c))).join(",") + ")";
  }
  function field(e) {
    const r = state.res;
    if (!r || !r.ok || !e.live) return null;
    if (state.overlay === "V") return (r.V0 - 0.5 * (e.Va + e.Vb)) / r.V0;
    if (state.overlay === "J") return r.Jmax > 0 ? e.J / r.Jmax : 0;
    return null;
  }
  function draw() {
    if (!cv || !cv.clientWidth) return;
    if (!state.view) fitView();
    const { ctx, w, h } = window.Plot.fit(cv), v = state.view, X = (x) => v.ox + v.k * x, Y = (y) => v.oy + v.k * y;
    ctx.lineCap = "round";
    ctx.strokeStyle = "#262626"; ctx.lineWidth = 1.2; ctx.beginPath();
    for (const e of B.edge) { ctx.moveTo(X(e[0]), Y(e[1])); ctx.lineTo(X(e[2]), Y(e[3])); }
    ctx.stroke();
    ctx.fillStyle = "#d9d9d9";
    for (const p of B.pads) if (state.layers.some((on, l) => on && (p[6] >> l) & 1)) ctx.fillRect(X(p[2] - p[4] / 2), Y(p[3] - p[5] / 2), v.k * p[4], v.k * p[5]);
    for (let l = B.layers.length - 1; l >= 0; l--) {         // bottom layer first, top layer last
      if (!state.layers[l]) continue;
      ctx.globalAlpha = 0.55; ctx.strokeStyle = LCOL[l];
      for (const s of B.segs) {
        if (s[5] !== l || s[6] === state.net) continue;
        ctx.lineWidth = Math.max(0.6, v.k * s[4]); ctx.beginPath(); ctx.moveTo(X(s[0]), Y(s[1])); ctx.lineTo(X(s[2]), Y(s[3])); ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = "#8a8a8a";
    for (const q of B.vias) { ctx.beginPath(); ctx.arc(X(q[0]), Y(q[1]), Math.max(1, v.k * q[2] / 2), 0, 7); ctx.fill(); }
    const g = state.res && state.res.graph;
    if (g) {
      for (const e of g.edges) {
        if (!state.layers[e.layer]) continue;
        const u = field(e);
        ctx.strokeStyle = u === null ? "#111" : cmap(u);
        ctx.lineWidth = Math.max(2.2, v.k * e.w + 1.2); ctx.beginPath(); ctx.moveTo(X(e.x0), Y(e.y0)); ctx.lineTo(X(e.x1), Y(e.y1)); ctx.stroke();
      }
      for (const [i, lab, col] of [[state.src, "source", "#0072BD"], [state.load, "load", "#D95319"]]) {
        if (i === null) continue;
        const p = B.pads[i];
        ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.strokeRect(X(p[2] - p[4] / 2) - 3, Y(p[3] - p[5] / 2) - 3, v.k * p[4] + 6, v.k * p[5] + 6);
        ctx.fillStyle = col; ctx.font = "11px Helvetica, Arial, sans-serif"; ctx.fillText(lab + " " + p[0] + "." + p[1], X(p[2]) + 8, Y(p[3]) - 8);
      }
    }
    // title, scale bar, legend
    ctx.fillStyle = "#262626"; ctx.font = "bold 11px Helvetica, Arial, sans-serif"; ctx.textAlign = "center";
    ctx.fillText("WRH-E01 copper, net " + B.nets[state.net] + " (" + B.file + ")", w / 2, 14); ctx.textAlign = "left";
    const bar = [50, 20, 10, 5, 2, 1].find((b) => b * v.k < 140) || 1;
    ctx.strokeStyle = "#262626"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(14, h - 14); ctx.lineTo(14 + bar * v.k, h - 14); ctx.stroke();
    ctx.font = "11px Helvetica, Arial, sans-serif"; ctx.fillText(bar + " mm", 18 + bar * v.k, h - 10);
    const r = state.res;
    if (r && r.ok && state.overlay !== "none") {
      const lx = w - 190, ly = h - 30, lw = 150;
      for (let i = 0; i < lw; i++) { ctx.fillStyle = cmap(i / (lw - 1)); ctx.fillRect(lx + i, ly, 1, 9); }
      ctx.strokeStyle = "#262626"; ctx.lineWidth = 1; ctx.strokeRect(lx, ly, lw, 9); ctx.fillStyle = "#262626";
      const hi = state.overlay === "V" ? f(r.V0 * 1e3, 2) + " mV" : f(r.Jmax, 1) + " A/mm²";
      ctx.fillText("0", lx, ly - 3); ctx.textAlign = "right"; ctx.fillText(hi, lx + lw, ly - 3); ctx.textAlign = "center";
      ctx.fillText(state.overlay === "V" ? "Voltage drop from the source" : "Current density", lx + lw / 2, ly + 21); ctx.textAlign = "left";
    }
  }
  function probe(ev) {
    const v = state.view;
    if (!v) return;
    const rc = cv.getBoundingClientRect(), x = (ev.clientX - rc.left - v.ox) / v.k, y = (ev.clientY - rc.top - v.oy) / v.k;
    const dseg = (a, b, c, d) => { const dx = c - a, dy = d - b, L2 = dx * dx + dy * dy || 1e-12, u = Math.max(0, Math.min(1, ((x - a) * dx + (y - b) * dy) / L2)); return Math.hypot(a + u * dx - x, b + u * dy - y); };
    let best = null, bd = 6 / v.k, txt = "x " + f(x, 2) + " mm   y " + f(y, 2) + " mm";
    const g = state.res && state.res.graph;
    if (g) for (const e of g.edges) { if (!state.layers[e.layer]) continue; const d = dseg(e.x0, e.y0, e.x1, e.y1) - e.w / 2; if (d < bd) { bd = d; best = { e }; } }
    if (!best) for (const s of B.segs) { if (!state.layers[s[5]]) continue; const d = dseg(s[0], s[1], s[2], s[3]) - s[4] / 2; if (d < bd) { bd = d; best = { s }; } }
    if (best && best.e) {
      const e = best.e, r = state.res;
      txt += "\nnet " + B.nets[state.net] + "   " + B.layers[e.layer] + "   width " + f(e.w, 2) + " mm   copper " + B.cu_um[e.layer] + " µm";
      if (r.ok && e.live) txt += "\ndrop " + f((r.V0 - 0.5 * (e.Va + e.Vb)) * 1e3, 3) + " mV   I " + f(Math.abs(e.I), 3) + " A   J " + f(e.J, 2) + " A/mm²   rise " + f(e.dT, 2) + " K";
    } else if (best) txt += "\nnet " + B.nets[best.s[6]] + "   " + B.layers[best.s[5]] + "   width " + f(best.s[4], 2) + " mm";
    hud.textContent = txt;
  }

  // ------------------------------------------------------------------ results
  function report() {
    const r = state.res, I = state.I;
    const rows = [], t = (h, rs, num) => { const tb = el("table", { class: "tbl" }, el("tr", {}, ...h.map((c) => el("th", {}, c)))); for (const x of rs) tb.append(el("tr", {}, ...x.map((c, i) => { const td = el("td", { class: num && num.includes(i) ? "num" : "" }); td.textContent = c; return td; }))); return tb; };
    resBox.replaceChildren(el("h3", {}, "DC IR drop, net " + B.nets[state.net]));
    msg.textContent = r.ok ? "Solved " + r.n_nodes + " nodes, " + r.n_edges + " track pieces in " + f(state.ms, 1) + " ms (in-page nodal solver, screening only)." : "Not solved: " + r.why + ".";
    if (!r.ok) { resBox.append(el("p", { class: "warn" }, "Not solved: " + r.why + ".")); syncReport(null); return; }
    const w = r.worst, lim = 10;
    rows.push(["Voltage drop, source to load", f(r.drop_V * 1e3, 3) + " mV"], ["Resistance, source to load", f(r.R_ohm * 1e3, 3) + " mΩ"],
      ["Copper loss", f(r.P_W * 1e3, 3) + " mW"], ["Shortest track path", f(r.path_mm, 1) + " mm"],
      ["Peak current density", f(r.Jmax, 2) + " A/mm² on " + B.layers[w.layer] + ", width " + f(w.w, 2) + " mm"],
      ["Peak track temperature rise (IPC-2221)", f(r.dTmax, 2) + " K, limit " + lim + " K: " + (r.dTmax <= lim ? "OK" : "over the limit")]);
    resBox.append(t(["Result", "Value"], rows, [1]));
    // verification, re-run with every solve
    const Lc = 100, wc = 0.5, tc = 35, an = (S.rho(state.T) * Lc * 1e-3) / (wc * 1e-3 * tc * 1e-6);
    const vb = { layers: ["F.Cu"], cu_um: [tc], segs: [[0, 0, 40, 0, wc, 0, 1], [40, 0, 100, 0, wc, 0, 1], [40, 0, 40, 30, wc, 0, 1]], vias: [],
      pads: [["A", "1", 0, 0, 0.2, 0.2, 1, 1], ["A", "2", 100, 0, 0.2, 0.2, 1, 1]] };
    const vr = S.solve(vb, 1, 0, 1, I, state.T);
    resBox.append(el("h3", {}, "Verification"), t(["Check", "Solver", "Reference", "Difference"], [
      ["Straight track 100 x 0.5 mm, 35 µm, with a dead-end stub: R = ρ L / A", f(vr.R_ohm * 1e3, 4) + " mΩ", f(an * 1e3, 4) + " mΩ", f((vr.R_ohm / an - 1) * 100, 4) + " %"],
      ["Power balance on this net: Σ I² R against I ΔV", f(r.P_W * 1e3, 4) + " mW", f(I * r.drop_V * 1e3, 4) + " mW", f(r.balance * 100, 6) + " %"]], [1, 2, 3]));
    resBox.append(el("p", { class: "note" }, "Not in the model: copper zones and planes (GND on F.Cu, In1.Cu and B.Cu, +24V on In4.Cu), via barrel resistance (the project has no plating thickness), pad copper, corner crowding. "
      + "Leaving out the via resistance makes the drop a lower bound; leaving out parallel zone copper makes it an upper bound on nets that also have a zone."));
    syncReport(r);
  }
  function plots() {
    const r = state.res;
    if (!plotCv.clientWidth) return;
    if (!r || !r.ok) { window.Plot.figure(plotCv, [{ title: "Voltage drop along the track network", xlabel: "track length from the source (mm)", ylabel: "drop (mV)", series: [] }]); return; }
    const sweep = [0, 0.25, 0.5, 0.75, 1, 1.5, 2].map((k) => k * Math.max(state.I, 0.1));
    window.Plot.figure(plotCv, [
      { title: "Voltage drop along the track network", xlabel: "track length from the source (mm)", ylabel: "drop (mV)",
        series: [{ name: "copper nodes", x: r.profile.map((p) => p[0]), y: r.profile.map((p) => p[1]), marker: "o", line: false }] },
      { title: "Drop and peak temperature rise against current", xlabel: "current (A)", ylabel: "drop (mV), rise (K)",
        series: [{ name: "drop (mV)", x: sweep, y: sweep.map((i) => r.R_ohm * i * 1e3) },
          { name: "peak rise (K), IPC-2221", x: sweep, y: sweep.map((i) => r.dTmax * Math.pow(i / state.I, 1 / 0.44)) }], hlines: [{ y: 10, dash: true, name: "10 K limit" }] }], { gap: 46 });
  }
  function syncReport(r) {
    const rep = document.getElementById("p-rep");
    let box = document.getElementById("lab-rep-ele");
    if (!box) { box = el("div", { id: "lab-rep-ele", class: "htmlbox" }); rep.append(box); }
    box.replaceChildren(el("h3", {}, "Electronics study (provisional): DC IR drop on WRH-E01"));
    if (!r) { box.append(el("p", {}, "No solved net yet: open the Electronics tab.")); return; }
    box.append(el("p", {}, "Net " + B.nets[state.net] + ", " + f(state.I, 3) + " A from " + padName({ p: B.pads[state.src] }) + " to " + padName({ p: B.pads[state.load] }) + " at " + state.T + " °C copper: drop "
      + f(r.drop_V * 1e3, 3) + " mV, resistance " + f(r.R_ohm * 1e3, 3) + " mΩ, loss " + f(r.P_W * 1e3, 3) + " mW, peak current density " + f(r.Jmax, 2) + " A/mm², peak rise "
      + f(r.dTmax, 2) + " K (IPC-2221, limit 10 K). Power balance error " + f(r.balance * 100, 6) + " %. Method: nodal analysis of the track network, " + r.n_nodes + " nodes; zones, via barrels and pad copper left out."));
    box.append(el("p", {}, "Data: track geometry and nets from " + B.file + "; copper thickness 70 µm outer, 35 µm inner (design: drawing WRH-E02 stack table); copper resistivity 1.7241e-8 Ω m at 20 °C and 0.00393 1/K (standard: IEC 60028); current " + iSrc + "."));
  }

  // ------------------------------------------------------------------ controls
  function row(r) {
    const box = el("input", { type: "text", inputmode: "decimal" }), sl = el("input", { type: "range", min: r.rec[0], max: r.rec[1], step: r.step });
    const why = el("div", { class: "why" }), wrap = el("div", { class: "prow" });
    const apply = (v) => {
      if (!Number.isFinite(v)) { box.value = state[r.key]; return; }
      wrap.classList.remove("amber", "red"); why.textContent = "";
      if (v < r.phys[0] || v > r.phys[1]) { v = Math.max(r.phys[0], Math.min(r.phys[1], v)); wrap.classList.add("red"); why.textContent = "clamped to the physical limit " + v + " " + r.unit; }
      else if (v < r.rec[0] || v > r.rec[1]) { wrap.classList.add("amber"); why.textContent = r.label + " " + v + " " + r.unit + " is outside the recommended " + r.rec[0] + " to " + r.rec[1]; }
      if (v < +sl.min) sl.min = v; if (v > +sl.max) sl.max = v;
      state[r.key] = v; box.value = v; sl.value = v; solve();
    };
    box.addEventListener("change", () => apply(parseFloat(box.value)));
    sl.addEventListener("input", () => apply(parseFloat(sl.value)));
    wrap.append(el("div", { class: "ptop" }, el("label", { title: r.source }, r.label + (r.source.startsWith("estimate") ? "*" : "")), box, el("span", { class: "unit" }, r.unit),
      el("button", { class: "rst", title: "reset to " + r.value + " " + r.unit, onclick: () => apply(r.value) }, "↺")),
      el("div", { class: "pbot" }, el("span", { class: "lim" }, r.rec[0]), sl, el("span", { class: "lim" }, r.rec[1]), el("span", { class: "src", title: r.source }, r.source)), why);
    box.value = r.value; sl.value = r.value;
    return wrap;
  }
  function fs(title, ...kids) { const x = el("fieldset", {}, el("legend", { onclick: () => x.classList.toggle("closed") }, title), ...kids); return x; }

  function build() {
    const page = document.getElementById("p-ele");
    const selNet = el("select", { onchange: () => { state.net = +selNet.value; pickDefaults(); solve(); } },
      ...nets.map((n) => el("option", { value: n }, B.nets[n] + "  (" + netCount[n] + " tracks" + (zoneNets.has(n) ? ", zone" : "") + ")")));
    selSrc = el("select", { onchange: () => { state.src = +selSrc.value; solve(); } });
    selLoad = el("select", { onchange: () => { state.load = +selLoad.value; solve(); } });
    const selOv = el("select", { onchange: () => { state.overlay = selOv.value; draw(); } }, el("option", { value: "V" }, "Voltage drop"), el("option", { value: "J" }, "Current density"), el("option", { value: "none" }, "None"));
    const selStudy = el("select", {}, el("option", {}, "DC IR drop"));
    treeBox = el("div", { class: "tree" });
    const nz = B.zones.map((z) => z[1] + " on " + B.layers[z[2]]).join(", ");
    treeBox.append(el("div", {}, "Layout: " + B.file), el("div", {}, "Stackup: 6 layers, 1.6 mm; copper " + B.cu_um.join(" / ") + " µm"),
      el("div", {}, "Nets: " + Object.keys(B.nets).length + " (" + nets.length + " with tracks)"), el("div", {}, "Copper: " + B.segs.length + " track segments, " + B.vias.length + " vias, " + B.pads.length + " pads"),
      el("div", {}, "Zones (drawn in KiCad, not solved here): " + nz), el("div", {}, "Setups: DC IR drop. Thermal, power integrity and signal integrity are not in this provisional build."));
    const layerBox = el("div", { class: "layers" }, ...B.layers.map((n, l) => {
      const cb = el("input", { type: "checkbox" }); cb.checked = true; cb.addEventListener("change", () => { state.layers[l] = cb.checked; draw(); });
      return el("label", {}, cb, el("i", { style: "background:" + LCOL[l] }), n);
    }));
    const pick = (lab, s) => el("div", { class: "ptop pick" }, el("label", {}, lab), s);
    const left = el("div", { class: "lab-left" }, fs("Project", treeBox), fs("Study", pick("Study", selStudy), pick("Net", selNet), pick("Source pad", selSrc), pick("Load pad", selLoad), pick("Overlay", selOv)),
      fs("Excitation", ...ROWS.map(row)), fs("Layers", layerBox));
    cv = el("canvas", {}); hud = el("div", { class: "hud" });
    const mid = el("div", { class: "box lab-view" }, cv, hud, el("div", { class: "viewbar" }, el("button", { onclick: () => { state.view = null; draw(); } }, "Fit")));
    plotCv = el("canvas", {}); resBox = el("div", { class: "box htmlbox" }); msg = el("div", { class: "lab-msg" });
    const right = el("div", { class: "lab-right" }, resBox, el("div", { class: "box" }, plotCv));
    page.append(left, mid, right, msg);
    cv.addEventListener("mousemove", (ev) => { if (drag && state.view) { state.view.ox += ev.movementX; state.view.oy += ev.movementY; draw(); } else probe(ev); });
    let drag = false;
    cv.addEventListener("mousedown", () => (drag = true)); window.addEventListener("mouseup", () => (drag = false));
    cv.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const v = state.view, rc = cv.getBoundingClientRect(), mx = ev.clientX - rc.left, my = ev.clientY - rc.top, s = ev.deltaY < 0 ? 1.2 : 1 / 1.2;
      v.ox = mx - (mx - v.ox) * s; v.oy = my - (my - v.oy) * s; v.k *= s; draw();
    }, { passive: false });
    window.addEventListener("resize", () => { if (page.classList.contains("on")) { draw(); plots(); } });
    document.querySelector('#tabs button[data-tab="p-ele"]').addEventListener("click", () => setTimeout(() => { state.view = null; draw(); plots(); }, 40));
    state.net = nets.find((n) => B.nets[n] === "M1_U") || nets[0];       // theta-1 motor phase U: the net the default current flows in
    selNet.value = state.net;
    pickDefaults(); solve();
  }
  window.LabElectronics = { build, state };
})();
