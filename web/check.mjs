// Compare the JS port (physics.js) with the Python reference on the golden cases (tests/golden.py).
// Run: python tests/golden.py && node web/check.mjs
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const W = require("./physics.js");
const here = new URL(".", import.meta.url);
const table = JSON.parse(readFileSync(new URL("../wafer_sim/data/params.json", here)));
const gold = JSON.parse(readFileSync(new URL("golden.json", here)));
let fails = 0, checks = 0;
const close = (a, b, tol, what) => {
  checks++;
  const ok = (a === null && b === null) || Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));
  if (!ok) { fails++; console.log("FAIL", what, a, b); }
};
for (const g of gold.profiles) {
  const [h, v, a, j] = g.in;
  const p = W.doubleS(h, v, a, j), q = W.trapezoid(h, v, a);
  close(p.T, g.T, 1e-12, "doubleS T " + g.in); close(q.T, g.Ttrap, 1e-12, "trap T " + g.in);
  const m = p.at(p.T * 0.37);
  g.mid.forEach((x, i) => close(m[i], x, 1e-9, "doubleS mid " + i));
}
const P = W.load(table);
for (const g of gold.slip) {
  let r;
  if (g.kind === "rot") r = W.moveRot(P, g.d, { mu_s: g.mu });
  else if (g.kind === "ext") r = W.moveExt(P, g.d, { mu_s: g.mu });
  else r = W.moveExt(W.load(table, { compliance: "On", f_n: 6 }), g.d, { tail: 0.3 });
  close(r.pEnd[0], g.p_end[0], 1e-6, "slip p_r " + g.kind + " " + g.mu);
  close(r.pEnd[1], g.p_end[1], 1e-6, "slip p_t " + g.kind + " " + g.mu);
  checks++; if (r.lost !== g.lost) { fails++; console.log("FAIL lost", g); }
  let um = 0; for (const u of r.util) um = Math.max(um, u);
  close(um, g.umax, 1e-9, "slip umax");
}
for (const g of gold.cluster) {
  const t0 = Date.now();
  const ct = new W.ClusterTool(W.load(table, g.over), true).run();
  const m = ct.metrics();
  close(m.wph, g.wph, 1e-9, g.name + " wph"); close(m.makespan, g.makespan, 1e-9, g.name + " makespan");
  close(m.robot_util, g.robot_util, 1e-9, g.name + " robot util");
  close(ct.segments.length, g.n_segments, 0, g.name + " segments"); close(ct.done, g.done, 0, g.name + " done");
  close(ct.alarm ? ct.alarm.t : null, g.alarm, 1e-9, g.name + " alarm");
  close(ct.places.length, g.places.length, 0, g.name + " places");
  ct.places.forEach((pl, i) => {
    const gp = g.places[i]; if (!gp) return;
    close(pl.t, gp[0], 1e-9, g.name + " place t " + i);
    close(pl.err[0], gp[2], 1e-7, g.name + " place err_r " + i); close(pl.err[1], gp[3], 1e-7, g.name + " place err_t " + i);
  });
  console.log(g.name.padEnd(20), "wph", m.wph.toFixed(3), "ms", Date.now() - t0);
}
// analytic checks of the JS port on its own
const tr = W.moveExt(W.load(table, { profile: "Trapezoid", a_max: 4.0, v_max: 500 }), 0.48, { mu_s: 0.2 });
let lag = 0; for (const x of tr.pr) lag = Math.min(lag, x);
const g = table.constants.g.value, Ta = 0.5 / 4.0, an = 0.5 * (4.0 - 0.2 * g) * Ta * Ta * 4.0 / (0.2 * g);
close(-lag, an, 5e-3, "analytic slip lag");
console.log(`${checks - fails}/${checks} checks passed`);
process.exit(fails ? 1 : 0);
