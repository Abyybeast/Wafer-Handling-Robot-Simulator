// Headless checks of the DC track-network solver (sim/pcbsolve.js) on analytic cases and on the routed board.
// Usage: python sim/build.py && node sim/check.mjs
import { createRequire } from "module";
import { readFileSync } from "fs";
import { fileURLToPath } from "url";
import path from "path";
const require = createRequire(import.meta.url);
const here = path.dirname(fileURLToPath(import.meta.url));
const S = require("./pcbsolve.js");
let fail = 0;
const check = (name, got, ref, tol) => { const e = Math.abs(got / ref - 1); if (!(e <= tol)) fail++; console.log((e <= tol ? "ok   " : "FAIL ") + name + ": " + got.toPrecision(7) + " vs " + ref.toPrecision(7) + " (" + (e * 100).toExponential(2) + " %)"); };
const pad = (ref, x, y, net) => [ref, "1", x, y, 0.2, 0.2, 1, net];
// 1. straight track, R = rho L / A
let b = { layers: ["F.Cu"], cu_um: [35], segs: [[0, 0, 100, 0, 0.5, 0, 1]], vias: [], pads: [pad("A", 0, 0, 1), pad("B", 100, 0, 1)] };
check("straight track 100 x 0.5 mm, 35 um", S.solve(b, 1, 0, 1, 2, 20).R_ohm, 1.7241e-8 * 0.1 / (0.5e-3 * 35e-6), 1e-9);
// 2. two unequal branches in parallel, joined by T-junctions that are not track ends of the main line
b = { layers: ["F.Cu"], cu_um: [35], vias: [], pads: [pad("A", 0, 0, 1), pad("B", 60, 0, 1)],
  segs: [[0, 0, 60, 0, 0.3, 0, 1], [10, 0, 10, 10, 0.3, 0, 1], [10, 10, 50, 10, 0.3, 0, 1], [50, 10, 50, 0, 0.3, 0, 1]] };
const r1 = (L) => 1.7241e-8 * L * 1e-3 / (0.3e-3 * 35e-6);
check("parallel branches through T-junctions", S.solve(b, 1, 0, 1, 1, 20).R_ohm, r1(10) + 1 / (1 / r1(40) + 1 / r1(60)) + r1(10), 1e-9);
// 3. two layers through a via (ideal barrel), outer 70 um and inner 35 um
b = { layers: ["F.Cu", "In1.Cu"], cu_um: [70, 35], vias: [[30, 0, 0.6, 0.3, 0, 1, 1]], pads: [pad("A", 0, 0, 1), ["B", "1", 80, 0, 0.2, 0.2, 2, 1]],
  segs: [[0, 0, 30, 0, 0.4, 0, 1], [30, 0, 80, 0, 0.4, 1, 1]] };
check("two layers through a via", S.solve(b, 1, 0, 1, 1, 20).R_ohm, 1.7241e-8 * (0.03 / (0.4e-3 * 70e-6) + 0.05 / (0.4e-3 * 35e-6)), 1e-9);
// 4. temperature coefficient
check("copper at 85 degC", S.rho(85), 1.7241e-8 * (1 + 0.00393 * 65), 1e-12);
// 5. IPC-2221: 1 A on 0.5 mm x 35 um outer -> dT from I = 0.048 dT^0.44 A^0.725
check("IPC-2221 rise inverts the chart fit", 0.048 * Math.pow(S.ipcRise(1, 0.5, 35, true), 0.44) * Math.pow(0.5 * 0.035 * 1550.0031, 0.725), 1, 1e-9);
// 6. the routed board: every net with two or more track-joined pads solves and balances power
const m = readFileSync(path.join(here, "lab.html"), "utf8").match(/window\.LAB = (\{.*?\})\n<\/script>|window\.LAB = (\{.*\})/);
const B = JSON.parse((m[1] || m[2]).replace(/;?\s*$/, "")).board;
let solved = 0, worst = 0, skipped = 0;
for (const n of new Set(B.segs.map((s) => s[6]))) {
  const g = S.graph(B, n, 20), groups = {};
  g.pads.forEach((o, k) => { const c = g.island(k); (groups[c] = groups[c] || []).push(o.i); });
  const big = Object.values(groups).sort((a, c) => c.length - a.length)[0];
  if (!big || big.length < 2) { skipped++; continue; }
  const r = S.solve(B, n, big[0], big[big.length - 1], 1, 20);
  if (!r.ok || !(r.R_ohm > 0)) { fail++; console.log("FAIL net " + B.nets[n] + ": " + r.why); continue; }
  solved++; worst = Math.max(worst, Math.abs(r.balance));
}
console.log("board: " + solved + " nets solved, " + skipped + " without two track-joined pads, worst power-balance error " + worst.toExponential(2));
if (!(worst < 1e-9) || solved < 50) fail++;
console.log(fail ? fail + " check(s) FAILED" : "all checks passed");
process.exit(fail ? 1 : 0);
