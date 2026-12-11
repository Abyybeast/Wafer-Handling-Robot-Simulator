/* DC solve of one net's track network on the routed board (resistor graph, nodal analysis).
 *   LabPCB.solve(board, net, srcPad, loadPad, I_A, T_C) -> { ok, drop_V, R_ohm, P_W, edges, nodeV, ... }
 * Units: board coordinates mm, copper thickness um, current A, voltage V, resistance ohm, current density A/mm^2.
 * Copper: rho(T) = RHO20 (1 + ALPHA (T - 20)); RHO20 = 1.7241e-8 ohm m and ALPHA = 0.00393 1/K
 *   (standard: IEC 60028:1925, international annealed copper standard, 100 % IACS at 20 degC).
 * Track temperature rise: I = k dT^0.44 A^0.725, A in mil^2, k = 0.048 outer, 0.024 inner (standard: IPC-2221 section 6.2).
 * Left out (stated on the page): copper zones and planes, via barrel resistance (no plating thickness in the project),
 * pad copper (a pad is one node), current crowding at corners. */
(function (root) {
  "use strict";
  const RHO20 = 1.7241e-8, ALPHA = 0.00393, MIL2_PER_MM2 = 1550.0031;
  const rho = (T) => RHO20 * (1 + ALPHA * (T - 20));

  function segR(len_mm, w_mm, t_um, T) { return (rho(T) * len_mm * 1e-3) / (w_mm * 1e-3 * t_um * 1e-6); }
  function ipcRise(I, w_mm, t_um, outer) {
    const A = w_mm * t_um * 1e-3 * MIL2_PER_MM2;
    return Math.pow(Math.abs(I) / ((outer ? 0.048 : 0.024) * Math.pow(A, 0.725)), 1 / 0.44);
  }

  /** Resistor graph of a net: nodes are track ends (split at T-junctions), merged through vias and pads. */
  function graph(board, net, T) {
    const segs = board.segs.filter((s) => s[6] === net);
    const pts = [], key = new Map();
    const node = (x, y, l) => {
      const k = Math.round(x * 1000) + "," + Math.round(y * 1000) + "," + l;
      if (!key.has(k)) { key.set(k, pts.length); pts.push([x, y, l]); }
      return key.get(k);
    };
    for (const s of segs) { node(s[0], s[1], s[5]); node(s[2], s[3], s[5]); }
    const edges = [];
    for (const s of segs) {
      const dx = s[2] - s[0], dy = s[3] - s[1], L2 = dx * dx + dy * dy;
      const cut = [[0, node(s[0], s[1], s[5])], [1, node(s[2], s[3], s[5])]];
      if (L2 > 1e-12) {
        for (let i = 0; i < pts.length; i++) {             // other track ends that sit on this segment (T-junction)
          const p = pts[i];
          if (p[2] !== s[5]) continue;
          const u = ((p[0] - s[0]) * dx + (p[1] - s[1]) * dy) / L2;
          if (u <= 1e-6 || u >= 1 - 1e-6) continue;
          const ex = s[0] + u * dx - p[0], ey = s[1] + u * dy - p[1];
          if (ex * ex + ey * ey < 1e-4) cut.push([u, i]);   // within 0.01 mm of the centre line
        }
      }
      cut.sort((a, b) => a[0] - b[0]);
      const len = Math.sqrt(L2);
      for (let i = 1; i < cut.length; i++) {
        const l = (cut[i][0] - cut[i - 1][0]) * len;
        if (cut[i][1] === cut[i - 1][1] || l <= 0) continue;
        edges.push({ a: cut[i - 1][1], b: cut[i][1], len: l, w: s[4], layer: s[5], R: segR(l, s[4], board.cu_um[s[5]], T),
          x0: s[0] + cut[i - 1][0] * dx, y0: s[1] + cut[i - 1][0] * dy, x1: s[0] + cut[i][0] * dx, y1: s[1] + cut[i][0] * dy });
      }
    }
    const nTrack = pts.length;
    const pads = board.pads.map((p, i) => ({ p, i })).filter((o) => o.p[7] === net);
    const vias = board.vias.filter((v) => v[6] === net);
    const parent = Array.from({ length: nTrack + pads.length + vias.length }, (_, i) => i);
    const find = (i) => { while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; } return i; };
    const join = (a, b) => { parent[find(a)] = find(b); };
    pads.forEach((o, k) => {
      const [, , x, y, sx, sy, mask] = o.p, id = nTrack + k;
      for (let i = 0; i < nTrack; i++) {
        const q = pts[i];
        if ((mask >> q[2]) & 1 && Math.abs(q[0] - x) <= sx / 2 + 0.01 && Math.abs(q[1] - y) <= sy / 2 + 0.01) join(i, id);
      }
    });
    vias.forEach((v, k) => {
      const id = nTrack + pads.length + k, r2 = (v[2] / 2 + 0.01) ** 2, l0 = Math.min(v[4], v[5]), l1 = Math.max(v[4], v[5]);
      for (let i = 0; i < nTrack; i++) {
        const q = pts[i];
        if (q[2] >= l0 && q[2] <= l1 && (q[0] - v[0]) ** 2 + (q[1] - v[1]) ** 2 <= r2) join(i, id);
      }
      pads.forEach((o, kp) => {                              // via in pad
        const [, , x, y, sx, sy] = o.p;
        if (Math.abs(v[0] - x) <= sx / 2 && Math.abs(v[1] - y) <= sy / 2) join(id, nTrack + kp);
      });
    });
    // copper islands: nodes joined by track pieces as well (which pads the tracks connect)
    const isl = parent.map((_, i) => find(i));
    const top = (i) => { while (isl[i] !== i) { isl[i] = isl[isl[i]]; i = isl[i]; } return i; };
    for (const e of edges) isl[top(find(e.a))] = top(find(e.b));
    return { pts, edges, pads, vias, nTrack, find, island: (k) => top(find(nTrack + k)) };
  }

  function solve(board, net, srcPad, loadPad, I, T) {
    const g = graph(board, net, T);
    const ks = g.pads.findIndex((o) => o.i === srcPad), kl = g.pads.findIndex((o) => o.i === loadPad);
    const out = { ok: false, graph: g, n_edges: g.edges.length, track_mm: g.edges.reduce((s, e) => s + e.len, 0) };
    if (ks < 0 || kl < 0) return Object.assign(out, { why: "pick a source pad and a load pad on this net" });
    const rs = g.find(g.nTrack + ks), rl = g.find(g.nTrack + kl);
    if (rs === rl) return Object.assign(out, { why: "source and load are the same copper node" });
    // component of the source over the edges
    const adj = new Map();
    for (const e of g.edges) {
      const a = g.find(e.a), b = g.find(e.b);
      e.ra = a; e.rb = b;
      if (a === b) continue;
      (adj.get(a) || adj.set(a, []).get(a)).push(e); (adj.get(b) || adj.set(b, []).get(b)).push(e);
    }
    const idx = new Map([[rs, 0]]), order = [rs];
    for (let h = 0; h < order.length; h++) for (const e of adj.get(order[h]) || []) {
      const o = e.ra === order[h] ? e.rb : e.ra;
      if (!idx.has(o)) { idx.set(o, order.length); order.push(o); }
    }
    if (!idx.has(rl)) return Object.assign(out, { why: "these two pads are not joined by tracks of this net (the path runs through a copper zone or plane, which this study does not solve)" });
    const n = order.length, il = idx.get(rl);
    const A = Array.from({ length: n }, () => new Float64Array(n + 1));
    for (const e of g.edges) {
      if (e.ra === e.rb || !idx.has(e.ra)) continue;
      const a = idx.get(e.ra), b = idx.get(e.rb), c = 1 / e.R;
      A[a][a] += c; A[b][b] += c; A[a][b] -= c; A[b][a] -= c;
    }
    A[0][n] = I;                                             // current in at the source
    for (let j = 0; j <= n; j++) A[il][j] = 0;               // load node is the reference, V = 0
    A[il][il] = 1;
    for (let c = 0; c < n; c++) {                            // Gauss elimination with partial pivoting
      let p = c;
      for (let r = c + 1; r < n; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      if (Math.abs(A[p][c]) < 1e-300) continue;
      [A[c], A[p]] = [A[p], A[c]];
      for (let r = c + 1; r < n; r++) {
        const f = A[r][c] / A[c][c];
        if (f !== 0) for (let j = c; j <= n; j++) A[r][j] -= f * A[c][j];
      }
    }
    const V = new Float64Array(n);
    for (let r = n - 1; r >= 0; r--) { let s = A[r][n]; for (let j = r + 1; j < n; j++) s -= A[r][j] * V[j]; V[r] = A[r][r] ? s / A[r][r] : 0; }
    let P = 0, Jmax = 0, dTmax = 0, worst = null;
    for (const e of g.edges) {
      e.live = idx.has(e.ra) && e.ra !== e.rb;
      if (!e.live) { e.I = 0; e.J = 0; e.Va = e.Vb = NaN; e.dT = 0; continue; }
      e.Va = V[idx.get(e.ra)]; e.Vb = V[idx.get(e.rb)];
      e.I = (e.Va - e.Vb) / e.R;
      e.J = Math.abs(e.I) / (e.w * board.cu_um[e.layer] * 1e-3);
      e.dT = ipcRise(e.I, e.w, board.cu_um[e.layer], e.layer === 0 || e.layer === board.layers.length - 1);
      P += e.I * e.I * e.R;
      if (e.J > Jmax) { Jmax = e.J; worst = e; }
      if (e.dT > dTmax) dTmax = e.dT;
    }
    // track length from the source along the network (Dijkstra by length), for the drop-against-length plot
    const dist = new Map([[rs, 0]]), done = new Set();
    for (;;) {
      let u = null, du = Infinity;
      for (const [k, d] of dist) if (!done.has(k) && d < du) { u = k; du = d; }
      if (u === null) break;
      done.add(u);
      for (const e of adj.get(u) || []) { const o = e.ra === u ? e.rb : e.ra, d = du + e.len; if (!dist.has(o) || d < dist.get(o)) dist.set(o, d); }
    }
    const profile = order.map((k) => [dist.get(k), (V[0] - V[idx.get(k)]) * 1e3]).sort((a, b) => a[0] - b[0]);
    return Object.assign(out, { ok: true, drop_V: V[0], R_ohm: V[0] / I, P_W: P, balance: P / (I * V[0]) - 1, Jmax, dTmax, worst, profile,
      path_mm: dist.get(rl), n_nodes: n, V0: V[0] });
  }

  root.LabPCB = { solve, graph, segR, ipcRise, rho, RHO20, ALPHA };
  if (typeof module !== "undefined" && module.exports) module.exports = root.LabPCB;
})(typeof window !== "undefined" ? window : globalThis);
