{
'use strict';
/* Showcase page script. Reads the JSON block written by tools/showcase/build_showcase.py and computes nothing new:
   every number is read from the project's results files and shown with its label and source. */
const D = JSON.parse(document.getElementById('payload').textContent);
const $ = (i) => document.getElementById(i);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const NFS = {};
const nf = (dp) => NFS[dp] || (NFS[dp] = new Intl.NumberFormat('en-US', { maximumFractionDigits: dp }));
const isNum = (v) => typeof v === 'number' && isFinite(v);
const fmt = (v, dp = 1) => (v === null || v === undefined || v === '' || (typeof v === 'number' && !isFinite(v))) ? '–' : (isNum(v) ? nf(dp).format(v) : String(v));
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const PI = Math.PI;

/* ---------- source-tagged values ---------- */
const REG = [];
function tagged(text, label, source) {
  if (!source) return '–';
  REG.push({ label, source });
  return `<span data-src title="${esc(label + ': ' + source)}">${text}</span>`;
}
function val(v, unit, label, source, dp = 1) {
  const t = fmt(v, dp);
  if (t === '–') return '–';
  if (unit === '-') unit = '';
  return tagged(esc(t) + (unit ? '&#8201;' + esc(unit) : ''), label, source);
}
function rangeTxt(min, max, dp = 1) { return min === max ? fmt(min, dp) : `${fmt(min, dp)} to ${fmt(max, dp)}`; }
const lab = (l) => `<span class="lab ${esc(l)}">${esc(l)}</span>`;

/* ---------- data ---------- */
const K = D.kpis, PB = K.policies.baseline, PA = K.policies.agent, AR = K.agent_runs, AM = K.agent_model || {};
const NRUN = AR ? AR.runs : 1;
const SRC_K = K.source, SRC_AR = AR ? AR.source : K.source;
const arun = (k) => (AR && AR[k]) ? AR[k] : { min: PA[k], max: PA[k], per_run: [PA[k]] };
const EQ = Object.fromEntries(D.equipment.modules.map((m) => [m.tag, m]));
const PAR = Object.fromEntries(D.params.map((r) => [r.key, r]));
const TS = D.ts, S = TS.samples, T_END = S[S.length - 1][0];
const SRC_TS = TS.source;
const PMS = ['PM1', 'PM2', 'PM3'];
const ST = Object.fromEntries(TS.stations.map((s) => [s.name, s]));
const R_ST = PAR.r_st ? PAR.r_st.value / 1000 : null, R_RET = PAR.r_ret ? PAR.r_ret.value / 1000 : 0.2;
const POS = {};
for (const m of D.equipment.modules) if (m.position_mm) POS[m.tag] = [m.position_mm.x / 1000, m.position_mm.y / 1000];
const resRow = (sc, pol) => D.results.find((r) => r.scenario === sc && r.policy === pol);
const tOff = {};
for (const e of TS.events) if (e.kind === 'offline') { const m = /^(PM\d)/.exec(e.text); if (m) tOff[m[1]] = e.t; }
const pauses = (TS.pauses || []).map((p) => ({ t0: p.t, t1: p.t_end ?? (p.t + (TS.t_operator_s || 120)) }));
const inPause = (t) => pauses.some((p) => t >= p.t0 && t < p.t1);

/* first time each wafer is back in a load lock after a chamber */
const tDone = TS.samples[0][3].map(() => Infinity);
{
  const seen = tDone.map(() => false);
  for (const s of S) s[3].forEach((l, w) => {
    if (l.startsWith('PM')) seen[w] = true;
    else if (l.startsWith('LL') && seen[w] && tDone[w] === Infinity) tDone[w] = s[0];
  });
}

/* ---------- sample lookup ---------- */
function idxAt(t) {
  let lo = 0, hi = S.length - 1;
  if (t <= S[0][0]) return 0;
  if (t >= S[hi][0]) return hi;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (S[m][0] <= t) lo = m; else hi = m; }
  return lo;
}
function at(t) {
  const i = idxAt(t), a = S[i], b = S[Math.min(i + 1, S.length - 1)];
  const f = b[0] > a[0] ? Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0]))) : 0;
  const da = ((b[1] - a[1] + 540) % 360) - 180;
  return { s: a, ang: a[1] + da * f, rad: a[2] + (b[2] - a[2]) * f };
}
function pmState(pm, t, s) {
  if (inPause(t)) return 'pause';
  if (tOff[pm] !== undefined && t >= tOff[pm]) return 'offline';
  return s[4][PMS.indexOf(pm)];
}
const STC = { processing: '#2e9e5b', complete: '#8fcca7', idle: null, offline: '#e0a320', pause: '#d64534' };
const STN = { processing: 'processing', complete: 'done, waiting for unload', idle: 'idle', offline: 'out of use', pause: 'operator pause' };

/* ---------- robot kinematics (same as tools/presentation/render_cad.py) ---------- */
const META = D.meta, L1 = META.L1_m, L2 = META.L2_m, DW = META.d_w_m, ZT = META.z_tp_m;
function pose(angDeg, radMm) {
  const phi = angDeg * PI / 180, reach = radMm / 1000;
  const rw = Math.min(Math.max(reach - DW, 0.002), L1 + L2 - 1e-4);
  const q = Math.acos(Math.min(1, (rw * rw + L1 * L1 - L2 * L2) / (2 * L1 * rw)));
  const th1 = phi + q, el = [L1 * Math.cos(th1), L1 * Math.sin(th1)];
  const wr = [rw * Math.cos(phi), rw * Math.sin(phi)];
  const th12 = Math.atan2(wr[1] - el[1], wr[0] - el[0]);
  return { phi, reach, th1, th12, el, wr };
}

/* ---------- matrices (column major) ---------- */
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const crs = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const nrm = (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
function mul(a, b) { const o = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; }
function persp(f, asp, n, fa) { const t = 1 / Math.tan(f / 2), o = new Float32Array(16); o[0] = t / asp; o[5] = t; o[10] = (fa + n) / (n - fa); o[11] = -1; o[14] = 2 * fa * n / (n - fa); return o; }
function look(e, c, u) { const z = nrm(sub(e, c)), x = nrm(crs(u, z)), y = crs(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1]); }
function rz(a, x = 0, y = 0, z = 0) { const c = Math.cos(a), s = Math.sin(a), o = new Float32Array(16); o[0] = c; o[1] = s; o[4] = -s; o[5] = c; o[10] = 1; o[12] = x; o[13] = y; o[14] = z; o[15] = 1; return o; }
const I4 = rz(0);
const hex = (h) => [parseInt(h.slice(1, 3), 16) / 255, parseInt(h.slice(3, 5), 16) / 255, parseInt(h.slice(5, 7), 16) / 255];

/* ---------- view state ---------- */
const VIEWS = {
  overview: { tgt: [0.1, -0.4, -0.25], yaw: -0.5, pitch: 0.8, dist: 5.3, name: 'Overview' },
  top: { tgt: [0, -0.45, 0], yaw: -PI / 2, pitch: 1.53, dist: 5.4, name: 'Top' },
  front: { tgt: [0, -0.6, -0.2], yaw: -PI / 2, pitch: 0.14, dist: 6.2, name: 'Front' },
  cell: { tgt: [0, 0.05, 0], yaw: -1.2, pitch: 1.0, dist: 2.8, name: 'Cell' },
  'tc-01': { tgt: [0, 0, 0.06], yaw: -1.0, pitch: 1.0, dist: 2.0, name: 'TC-01' },
  'rb-01': { tgt: [0, 0, 0.08], yaw: -0.9, pitch: 0.9, dist: 1.35, name: 'RB-01' },
};
for (const s of TS.stations) {
  const a = s.angle_deg * PI / 180, p = POS[s.name];
  if (p) VIEWS[s.name.toLowerCase()] = { tgt: [0.62 * p[0], 0.62 * p[1], 0.05], yaw: a + 0.45, pitch: 0.95, dist: 2.3, name: s.name };
}
VIEWS.wf = { ...VIEWS['rb-01'], name: 'WF' };
const cam = { ...VIEWS.overview, tgt: [...VIEWS.overview.tgt] };
let tween = null;
const opt = { labels: true, dims: false, flows: true, cut: true };
let T = 0, playing = false, curTab = 'overview', selTag = null, dirty = true;

/* ---------- 3D scene ---------- */
let G = null;
function initGL() {
  const cv = $('gl');
  let gl = cv.getContext('webgl2', { antialias: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
  const v2 = !!gl;
  if (!gl) {
    gl = cv.getContext('webgl', { antialias: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
    if (gl && !gl.getExtension('OES_standard_derivatives')) gl = null;
  }
  if (!gl) { $('loading').textContent = 'The 3D view needs WebGL, which is off in this browser. The numbers on every tab still work.'; return; }
  const body = (o) => `void main(){ if (w.z > cut) discard; vec3 c = C;
    if (fl < 0.5) { vec3 n = normalize(cross(dFdx(w), dFdy(w))); vec3 v = normalize(E - w); if (dot(n, v) < 0.0) n = -n;
      float d = max(dot(n, Ld), 0.0); float h = pow(max(dot(n, normalize(Ld + v)), 0.0), 48.0);
      c = C * (0.34 + 0.16 * (0.5 + 0.5 * n.z) + 0.55 * d) + vec3(0.07) * h; }
    ${o} = vec4(c, A); }`;
  const vs = v2 ? `#version 300 es
in vec3 p; uniform mat4 M, VP; uniform float S; out vec3 w;
void main(){ vec4 q = M * vec4(p * S, 1.0); w = q.xyz; gl_Position = VP * q; }`
    : `attribute vec3 p; uniform mat4 M, VP; uniform float S; varying vec3 w;
void main(){ vec4 q = M * vec4(p * S, 1.0); w = q.xyz; gl_Position = VP * q; }`;
  const fs = v2 ? `#version 300 es
precision highp float; in vec3 w; uniform vec3 C, E, Ld; uniform float A, cut, fl; out vec4 o;
${body('o')}`
    : `#extension GL_OES_standard_derivatives : enable
precision highp float; varying vec3 w; uniform vec3 C, E, Ld; uniform float A, cut, fl;
${body('gl_FragColor')}`;
  const sh = (t, src) => { const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const pr = gl.createProgram();
  gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs));
  gl.bindAttribLocation(pr, 0, 'p'); gl.linkProgram(pr); gl.useProgram(pr);
  const U = {}; for (const n of ['M', 'VP', 'S', 'C', 'E', 'Ld', 'A', 'cut', 'fl']) U[n] = gl.getUniformLocation(pr, n);
  gl.enableVertexAttribArray(0);
  const up = (v, f) => { const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, v, gl.STATIC_DRAW); const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, f, gl.STATIC_DRAW); return { vb, ib, n: f.length }; };
  const b64 = (s, Ty) => { const bin = atob(s), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return new Ty(u.buffer); };
  const ROBOT = ['upper_arm', 'forearm', 'wrist', 'blade', 'pads'];
  const OVR = { upper_arm: '#3f6f9f', forearm: '#6b96c0' };
  const meshes = [], mn = [1e9, 1e9, 1e9], mx = [-1e9, -1e9, -1e9];
  let wafer = null;
  for (const [name, m] of Object.entries(D.mesh)) {
    const v = b64(m.v, Int16Array), f = b64(m.f, Uint16Array), g = up(v, f);
    g.S = 1e-4; g.group = m.group; g.name = name;
    g.col = hex(name === m.group && OVR[m.group] ? OVR[m.group] : m.color);
    g.alpha = /Glass/.test(name) ? 0.35 : 1;
    if (m.group === 'wafer') { wafer = g; continue; }
    if (!ROBOT.includes(m.group)) for (let i = 0; i < v.length; i += 3) for (let k = 0; k < 3; k++) { const x = v[i + k] * 1e-4; if (x < mn[k]) mn[k] = x; if (x > mx[k]) mx[k] = x; }
    meshes.push(g);
  }
  /* context and helper geometry, in mm steps (Int16 up to 32 m) */
  const mk = (pts, idx) => { const v = new Int16Array(pts.length); for (let i = 0; i < pts.length; i++) v[i] = Math.round(pts[i] * 1000); const g = up(v, new Uint16Array(idx)); g.S = 1e-3; return g; };
  const box = (c, s, z0) => { const [x0, x1, y0, y1, za, zb] = [c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2, z0, z0 + s[2]];
    return { p: [x0, y0, za, x1, y0, za, x1, y1, za, x0, y1, za, x0, y0, zb, x1, y0, zb, x1, y1, zb, x0, y1, zb], i: [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7] }; };
  const merge = (list) => { const p = [], i = []; for (const b of list) { const o = p.length / 3; p.push(...b.p); i.push(...b.i.map((k) => k + o)); } return mk(p, i); };
  const sc = D.scene, fz = sc.floor.z;
  const floor = mk([sc.floor.x[0], sc.floor.y[0], fz, sc.floor.x[1], sc.floor.y[0], fz, sc.floor.x[1], sc.floor.y[1], fz, sc.floor.x[0], sc.floor.y[1], fz], [0, 1, 2, 0, 2, 3]);
  const gp = [], gi = [];
  for (let x = sc.floor.x[0]; x <= sc.floor.x[1] + 1e-6; x += sc.floor.tile) { gi.push(gp.length / 3, gp.length / 3 + 1); gp.push(x, sc.floor.y[0], fz + 0.002, x, sc.floor.y[1], fz + 0.002); }
  for (let y = sc.floor.y[1]; y >= sc.floor.y[0] - 1e-6; y -= sc.floor.tile) { gi.push(gp.length / 3, gp.length / 3 + 1); gp.push(sc.floor.x[0], y, fz + 0.002, sc.floor.x[1], y, fz + 0.002); }
  const grid = mk(gp, gi);
  const walls = merge(sc.walls.map((w) => ({ p: [w.from[0], w.from[1], fz, w.to[0], w.to[1], fz, w.to[0], w.to[1], fz + w.height, w.from[0], w.from[1], fz + w.height], i: [0, 1, 2, 0, 2, 3] })));
  const boxes = merge(sc.boxes.map((b) => box(b.centre, b.size, fz)));
  const aisle = merge([box([(sc.aisle.x[0] + sc.aisle.x[1]) / 2, sc.aisle.y], [sc.aisle.x[1] - sc.aisle.x[0], 0.08, 0.004], fz)]);
  /* generic figure for scale: cylinder body and a sphere head */
  const H = sc.person.height, hr = 0.07 * H, [px, py] = sc.person.position, pp = [], pi = [], NS = 18;
  for (let k = 0; k < NS; k++) { const a = 2 * PI * k / NS; pp.push(px + 0.17 * Math.cos(a), py + 0.13 * Math.sin(a), fz, px + 0.17 * Math.cos(a), py + 0.13 * Math.sin(a), fz + H - 2.25 * hr); }
  for (let k = 0; k < NS; k++) { const a = 2 * k, b = 2 * ((k + 1) % NS); pi.push(a, b, b + 1, a, b + 1, a + 1); }
  const top0 = pp.length / 3; pp.push(px, py, fz + H - 2.25 * hr); for (let k = 0; k < NS; k++) pi.push(top0, 2 * k + 1, 2 * ((k + 1) % NS) + 1);
  const hz = fz + H - hr, h0 = pp.length / 3, NR = 9;
  for (let r = 0; r <= NR; r++) { const th = PI * r / NR; for (let k = 0; k < NS; k++) { const a = 2 * PI * k / NS; pp.push(px + hr * Math.sin(th) * Math.cos(a), py + hr * Math.sin(th) * Math.sin(a), hz + hr * Math.cos(th)); } }
  for (let r = 0; r < NR; r++) for (let k = 0; k < NS; k++) { const a = h0 + r * NS + k, b = h0 + r * NS + (k + 1) % NS; pi.push(a, b, b + NS, a, b + NS, a + NS); }
  const person = mk(pp, pi);
  /* status ring around each chamber's wafer, coloured from the run's chamber state */
  const rp = [], ri = [], NRG = 48;
  for (let k = 0; k < NRG; k++) { const a = 2 * PI * k / NRG; rp.push(0.158 * Math.cos(a), 0.158 * Math.sin(a), 0, 0.176 * Math.cos(a), 0.176 * Math.sin(a), 0); const b = 2 * ((k + 1) % NRG); ri.push(2 * k, b, b + 1, 2 * k, b + 1, 2 * k + 1); }
  const ring = mk(rp, ri);
  G = { gl, U, meshes, wafer, floor, grid, walls, boxes, aisle, person, ring, bbox: { mn, mx }, cv, ov: $('ov') };
  $('loading').remove();
  dims();
  dirty = true;
}

function palette() {
  const bg = getComputedStyle(document.body).backgroundColor.match(/\d+/g).map(Number);
  const dark = (bg[0] + bg[1] + bg[2]) / 3 < 110;
  return dark
    ? { floor: [0.19, 0.185, 0.18], grid: [0.27, 0.26, 0.25], wall: [0.215, 0.21, 0.2], box: [0.3, 0.3, 0.31], person: [0.45, 0.47, 0.5], aisle: [0.42, 0.4, 0.36], ink: '#eceae6', mut: '#a49e95', card: '#262523' }
    : { floor: [0.9, 0.885, 0.86], grid: [0.81, 0.79, 0.76], wall: [0.94, 0.93, 0.915], box: [0.83, 0.82, 0.8], person: [0.6, 0.63, 0.67], aisle: [0.66, 0.64, 0.6], ink: '#1d1d1f', mut: '#8a847c', card: '#ffffff' };
}

let VP = null, EYE = [0, 0, 0], W = 0, Hh = 0;
function eyeOf(c) { const cp = Math.cos(c.pitch); return [c.tgt[0] + c.dist * cp * Math.cos(c.yaw), c.tgt[1] + c.dist * cp * Math.sin(c.yaw), c.tgt[2] + c.dist * Math.sin(c.pitch)]; }
function proj(p) {
  const m = VP, x = p[0], y = p[1], z = p[2];
  const cx = m[0] * x + m[4] * y + m[8] * z + m[12], cy = m[1] * x + m[5] * y + m[9] * z + m[13], cw = m[3] * x + m[7] * y + m[11] * z + m[15];
  if (cw <= 1e-6) return null;
  return [(cx / cw * 0.5 + 0.5) * W, (1 - (cy / cw * 0.5 + 0.5)) * Hh];
}

function frame() {
  if (!G) return;
  const { gl, U } = G, cv = G.cv, dpr = Math.min(2, devicePixelRatio || 1);
  W = cv.clientWidth; Hh = cv.clientHeight;
  if (!W || !Hh) return;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(Hh * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(Hh * dpr); G.ov.width = cv.width; G.ov.height = cv.height; }
  gl.viewport(0, 0, cv.width, cv.height);
  gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  EYE = eyeOf(cam);
  VP = mul(persp(0.62, W / Hh, 0.05, 80), look(EYE, cam.tgt, [0, 0, 1]));
  gl.uniformMatrix4fv(U.VP, false, VP);
  gl.uniform3fv(U.E, EYE);
  gl.uniform3fv(U.Ld, nrm([0.35, -0.55, 0.78]));
  const P = palette(), CUT = opt.cut ? 0.14 : 1e9;
  const draw = (g, M, col, a = 1, cut = 1e9, fl = 0, mode = gl.TRIANGLES) => {
    gl.bindBuffer(gl.ARRAY_BUFFER, g.vb); gl.vertexAttribPointer(0, 3, gl.SHORT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, g.ib);
    gl.uniformMatrix4fv(U.M, false, M); gl.uniform1f(U.S, g.S); gl.uniform3fv(U.C, col);
    gl.uniform1f(U.A, a); gl.uniform1f(U.cut, cut); gl.uniform1f(U.fl, fl);
    gl.drawElements(mode, g.n, gl.UNSIGNED_SHORT, 0);
  };
  /* context */
  draw(G.floor, I4, P.floor);
  draw(G.grid, I4, P.grid, 1, 1e9, 1, gl.LINES);
  draw(G.aisle, I4, P.aisle);
  draw(G.walls, I4, P.wall);
  draw(G.boxes, I4, P.box);
  draw(G.person, I4, P.person);
  /* the tool at time T */
  const a = at(T), ps = pose(a.ang, a.rad), s = a.s;
  const RM = { upper_arm: rz(ps.th1), forearm: rz(ps.th12, ps.el[0], ps.el[1]), wrist: rz(ps.phi, ps.wr[0], ps.wr[1]), blade: rz(ps.phi, ps.wr[0], ps.wr[1]), pads: rz(ps.phi, ps.wr[0], ps.wr[1]) };
  const glass = [];
  for (const g of G.meshes) {
    const M = RM[g.group] || I4;
    if (g.alpha < 1) { glass.push([g, M]); continue; }
    draw(g, M, g.col, 1, RM[g.group] ? 1e9 : CUT);
  }
  s[3].forEach((loc, w) => {
    const M = waferM(w, loc, ps);
    if (M) draw(G.wafer, M, hex(T >= tDone[w] ? '#8493b4' : '#3f4c6b'));
  });
  for (const pm of PMS) {
    const c = STC[pmState(pm, T, s)];
    if (c && POS[pm]) draw(G.ring, rz(0, POS[pm][0], POS[pm][1], 0.0735), hex(c), 1, 1e9, 1);
  }
  gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
  for (const [g, M] of glass) draw(g, M, g.col, g.alpha, CUT);
  gl.depthMask(true); gl.disable(gl.BLEND);
  overlay(ps, s, P);
}

function waferM(w, loc, ps) {
  if (loc === 'RB-01') return rz(0, ps.reach * Math.cos(ps.phi), ps.reach * Math.sin(ps.phi), ZT + 0.0012);
  const p = POS[loc];
  if (!p) return null;
  if (loc.startsWith('LL')) return rz(0, p[0], p[1], META.ll_slot_z_m[(TS.slots ? TS.slots[w] : 0) % META.ll_slot_z_m.length]);
  return rz(0, p[0], p[1], 0.072);
}

/* ---------- overlay: tags, leader lines, dimensions, flows ---------- */
const TAGS = ['TC-01', 'RB-01', 'LL-A', 'LL-B', 'PM1', 'PM2', 'PM3', 'WF'];
const chipEls = {};
function buildChips() {
  const box = $('tags');
  box.innerHTML = TAGS.filter((t) => EQ[t]).map((t) => `<button class="tag" id="chip-${t}" data-tag="${t}" aria-label="${esc(t + ', ' + EQ[t].name)}"><span class="dot none"></span>${esc(t)}</button>`).join('');
  for (const t of TAGS) chipEls[t] = $('chip-' + t);
  box.addEventListener('click', (e) => { const b = e.target.closest('.tag'); if (b && b.dataset.tag) select(b.dataset.tag, true); });
}
function anchor(tag, ps, s) {
  const zc = opt.cut ? 0.14 : null;
  if (tag === 'TC-01') return [0.0, -0.42, zc ?? 0.29];
  if (tag === 'RB-01') return [0, 0, 0.12];
  if (tag === 'WF') {
    if (s[3].includes('RB-01')) return [ps.reach * Math.cos(ps.phi), ps.reach * Math.sin(ps.phi), ZT];
    const p = POS['LL-A']; return [p[0], p[1], 0.05];
  }
  const p = POS[tag]; if (!p) return null;
  return [p[0], p[1], zc ?? (tag.startsWith('PM') ? 0.4 : 0.39)];
}
function unitStatus(tag, s) {
  if (tag === 'WF') return 'none';
  if (PMS.includes(tag)) { const st = pmState(tag, T, s); return st === 'offline' ? 'warn' : st === 'pause' ? 'alarm' : st === 'idle' ? 'none' : ''; }
  if (inPause(T)) return 'alarm';
  return '';
}
let DIMS = [];
function dims() {
  const b = G.bbox, fz = D.scene.floor.z, wx = b.mx[0] - b.mn[0], wy = b.mx[1] - b.mn[1];
  const bbSrc = 'derived: bounding box of cad/mesh/parts.json (static parts)';
  DIMS = [
    { a: [0, 0, 0.115], b: [0, R_ST, 0.115], t: `r_st ${fmt(R_ST * 1000, 0)} mm`, src: PAR.r_st && PAR.r_st.source },
    { a: [b.mn[0], b.mn[1] - 0.15, fz], b: [b.mx[0], b.mn[1] - 0.15, fz], t: `${fmt(wx * 1000, 0)} mm`, src: bbSrc },
    { a: [b.mx[0] + 0.15, b.mn[1], fz], b: [b.mx[0] + 0.15, b.mx[1], fz], t: `${fmt(wy * 1000, 0)} mm`, src: bbSrc },
    { a: [b.mx[0] + 0.15, b.mx[1], fz], b: [b.mx[0] + 0.15, b.mx[1], 0], t: `${fmt(-fz * 1000, 0)} mm to the fab floor`, src: D.scene.floor.source },
  ];
  REG.push({ label: 'Design', source: PAR.r_st ? PAR.r_st.source : '' }, { label: 'Derived', source: bbSrc }, { label: 'Derived', source: bbSrc }, { label: 'Design', source: D.scene.floor.source });
}
/* flow paths: station -> retract to r_ret -> turn -> station, the robot's own move */
const FLOWS = [];
{
  const ang = (n) => ST[n] ? ST[n].angle_deg * PI / 180 : null;
  const st = D.streams.policies.agent;
  for (const f of st.streams) {
    const a = ang(f.src), b = ang(f.dst);
    if (a === null || b === null || !R_ST) continue;
    const back = f.src.startsWith('PM'), r = R_RET + (back ? 0.05 : 0);
    let d = b - a; while (d > PI) d -= 2 * PI; while (d < -PI) d += 2 * PI;
    const pts = [[R_ST * Math.cos(a), R_ST * Math.sin(a)], [r * Math.cos(a), r * Math.sin(a)]];
    const n = Math.max(4, Math.ceil(Math.abs(d) / 0.12));
    for (let k = 1; k <= n; k++) { const t = a + d * k / n; pts.push([r * Math.cos(t), r * Math.sin(t)]); }
    pts.push([R_ST * Math.cos(b), R_ST * Math.sin(b)]);
    const z = ZT + (back ? 0.012 : 0.004);
    const P3 = pts.map((p) => [p[0], p[1], z]);
    let L = 0; const cum = [0]; for (let k = 1; k < P3.length; k++) { L += Math.hypot(P3[k][0] - P3[k - 1][0], P3[k][1] - P3[k - 1][1]); cum.push(L); }
    FLOWS.push({ ...f, back, P3, cum, L });
  }
}
const COMPRESS = 60;   /* s of animation per hour of tool time */
const TRAVEL = 2.4;    /* s for a dot to run its path; only spacing carries the rate */
function along(f, u) {
  const d = u * f.L; let k = 1; while (k < f.cum.length - 1 && f.cum[k] < d) k++;
  const s0 = f.cum[k - 1], s1 = f.cum[k], q = s1 > s0 ? (d - s0) / (s1 - s0) : 0, a = f.P3[k - 1], b = f.P3[k];
  return [a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, a[2]];
}
function overlay(ps, s, P) {
  const cv = G.ov, c = cv.getContext('2d'), dpr = cv.width / W;
  c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, Hh);
  const acc = '#f26a1b';
  /* screen boxes already taken (toolbars, dimension labels); chips are placed around them */
  const occ = [], sr = $('stage').getBoundingClientRect();
  for (const id of ['views', 'toggles']) { const r = $(id).getBoundingClientRect(); if (r.width) occ.push([r.left - sr.left - 4, r.top - sr.top - 4, r.right - sr.left + 4, r.bottom - sr.top + 4]); }
  const hit = (a) => occ.some((b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]);
  if (opt.flows) {
    const tau = reduced ? 0 : performance.now() / 1000;
    for (const f of FLOWS) {
      c.strokeStyle = f.back ? 'rgba(242,106,27,0.35)' : 'rgba(242,106,27,0.55)'; c.lineWidth = 1.2; c.setLineDash(f.back ? [4, 4] : []);
      c.beginPath(); f.P3.forEach((p, k) => { const q = proj(p); if (q) (k ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1])); }); c.stroke();
      c.setLineDash([]);
      const period = COMPRESS / f.rate_wafers_per_h, ph = (tau % period) / period;
      for (let j = 0; (ph + j) * period < TRAVEL; j++) {
        const u = (ph + j) * period / TRAVEL, q = proj(along(f, u)); if (!q) continue;
        c.beginPath(); c.arc(q[0], q[1], 3.4, 0, 2 * PI);
        if (f.back) { c.strokeStyle = acc; c.lineWidth = 1.6; c.fillStyle = P.card; c.fill(); c.stroke(); } else { c.fillStyle = acc; c.fill(); }
      }
    }
  }
  if (opt.dims) {
    c.font = '13px Helvetica, Arial, sans-serif'; c.lineWidth = 1;
    const list = DIMS.concat([
      { a: [0, 0, 0.13], b: [ps.el[0], ps.el[1], 0.13], t: `L1 ${fmt(L1 * 1000, 0)} mm` },
      { a: [ps.el[0], ps.el[1], 0.13], b: [ps.wr[0], ps.wr[1], 0.13], t: `L2 ${fmt(L2 * 1000, 0)} mm` },
    ]);
    for (const d of list) {
      const p = proj(d.a), q = proj(d.b); if (!p || !q) continue;
      c.strokeStyle = P.ink; c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke();
      const ang = Math.atan2(q[1] - p[1], q[0] - p[0]) + PI / 2;
      for (const e of [p, q]) { c.beginPath(); c.moveTo(e[0] - 5 * Math.cos(ang), e[1] - 5 * Math.sin(ang)); c.lineTo(e[0] + 5 * Math.cos(ang), e[1] + 5 * Math.sin(ang)); c.stroke(); }
      /* label: slide along the line to a free spot inside the view; leave it out if there is none */
      const tw = c.measureText(d.t).width + 10;
      let spot = null;
      for (const u of [0.5, 0.35, 0.65, 0.2, 0.8]) {
        const mx = p[0] + (q[0] - p[0]) * u, my = p[1] + (q[1] - p[1]) * u, bx = [mx - tw / 2 - 2, my - 12, mx + tw / 2 + 2, my + 12];
        if (bx[0] < 4 || bx[2] > W - 4 || bx[1] < 4 || bx[3] > Hh - 4 || hit(bx)) continue;
        spot = [mx, my, bx]; break;
      }
      if (!spot) continue;
      const [mx, my, bx] = spot;
      c.fillStyle = P.card; c.fillRect(mx - tw / 2, my - 10, tw, 20); c.strokeStyle = P.mut; c.strokeRect(mx - tw / 2, my - 10, tw, 20);
      occ.push(bx);
      c.fillStyle = P.ink; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(d.t, mx, my);
    }
  }
  const o = proj([0, -0.2, 0]);
  for (const t of TAGS) {
    const el = chipEls[t]; if (!el) continue;
    const an = anchor(t, ps, s), p = an && proj(an);
    if (!opt.labels || !p || p[0] < 0 || p[0] > W || p[1] < 0 || p[1] > Hh) { el.style.display = 'none'; continue; }
    let dx = o ? p[0] - o[0] : 0, dy = o ? p[1] - o[1] : -1;
    if (t === 'RB-01' || t === 'TC-01' || Math.hypot(dx, dy) < 30) { dx = t === 'TC-01' ? -0.4 : 0.5; dy = -1; }
    if (t === 'WF') { dx = 0.7; dy = -1; }
    const l = Math.hypot(dx, dy) || 1;
    el.style.display = '';
    const w = el.offsetWidth, h = el.offsetHeight, ax = dx < 0 ? 1 : dx > 0.2 * l ? 0 : 0.5;
    /* walk out along the leader line until the chip touches nothing already placed */
    let cx, cy, box = null;
    for (let L = 44; L <= 160; L += 12) {
      cx = p[0] + dx / l * L; cy = p[1] + dy / l * L;
      const b = [cx - ax * w - 3, cy - h / 2 - 3, cx + (1 - ax) * w + 3, cy + h / 2 + 3];
      if (b[0] < 4 || b[2] > W - 4 || b[1] < 4 || b[3] > Hh - 4) break;
      if (!hit(b)) { box = b; break; }
    }
    if (!box) { el.style.display = 'none'; continue; }
    occ.push(box);
    c.strokeStyle = P.mut; c.lineWidth = 1; c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(cx, cy); c.stroke();
    c.fillStyle = P.mut; c.beginPath(); c.arc(p[0], p[1], 2.5, 0, 2 * PI); c.fill();
    el.style.left = cx + 'px'; el.style.top = cy + 'px';
    el.style.transform = `translate(${-ax * 100}%, -50%)`;
    el.classList.toggle('sel', selTag === t);
    el.firstElementChild.className = 'dot ' + unitStatus(t, s);
    /* the state in words for screen readers and the tooltip, so the dot's colour and shape are never the only sign */
    const word = t === 'WF' ? '' : PMS.includes(t) ? STN[pmState(t, T, s)] || '' : inPause(T) ? STN.pause : '';
    if (el.dataset.word !== word) {
      el.dataset.word = word;
      const name = `${t}, ${EQ[t].name}${word ? ': ' + word : ''}`;
      el.setAttribute('aria-label', name); el.title = name;
    }
  }
}

/* ---------- camera input ---------- */
function setView(name, instant) {
  const v = VIEWS[name]; if (!v) return;
  const from = { tgt: [...cam.tgt], yaw: cam.yaw, pitch: cam.pitch, dist: cam.dist };
  let dy = v.yaw - from.yaw; while (dy > PI) dy -= 2 * PI; while (dy < -PI) dy += 2 * PI;
  if (instant || reduced) { Object.assign(cam, { tgt: [...v.tgt], yaw: from.yaw + dy, pitch: v.pitch, dist: v.dist }); tween = null; }
  else tween = { from, to: { tgt: v.tgt, yaw: from.yaw + dy, pitch: v.pitch, dist: v.dist }, t0: performance.now(), dur: 700 };
  dirty = true; kick();
}
{
  const cv = $('gl'), pts = new Map(); let last = null;
  cv.addEventListener('contextmenu', (e) => e.preventDefault());
  cv.addEventListener('pointerdown', (e) => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]); last = null; tween = null; });
  cv.addEventListener('pointerup', (e) => { pts.delete(e.pointerId); last = null; });
  cv.addEventListener('pointercancel', (e) => { pts.delete(e.pointerId); last = null; });
  cv.addEventListener('pointermove', (e) => {
    if (!pts.has(e.pointerId)) return;
    const prev = pts.get(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]);
    if (pts.size === 2) {
      const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (last) cam.dist = Math.min(16, Math.max(0.6, cam.dist * last / d));
      last = d; dirty = true; kick(); return;
    }
    const dx = e.clientX - prev[0], dy = e.clientY - prev[1];
    if (e.buttons === 2 || e.shiftKey) {
      const k = cam.dist * 0.0016, cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
      cam.tgt[0] += (sy * dx) * k; cam.tgt[1] += (-cy * dx) * k; cam.tgt[2] += dy * k;
    } else { cam.yaw -= dx * 0.006; cam.pitch = Math.min(1.55, Math.max(-0.05, cam.pitch + dy * 0.006)); }
    dirty = true; kick();
  });
  cv.addEventListener('wheel', (e) => { e.preventDefault(); cam.dist = Math.min(16, Math.max(0.6, cam.dist * Math.exp(e.deltaY * 0.0012))); dirty = true; kick(); }, { passive: false });
}

/* ---------- animation loop ---------- */
let raf = 0, lastNow = 0;
function kick() { if (!raf) raf = requestAnimationFrame(loop); }
function loop(now) {
  raf = 0;
  const dt = lastNow ? Math.min(0.1, (now - lastNow) / 1000) : 0; lastNow = now;
  if (tween) {
    const u = Math.min(1, (now - tween.t0) / tween.dur), e = u < 0.5 ? 2 * u * u : 1 - ((-2 * u + 2) ** 2) / 2, f = tween.from, t = tween.to;
    cam.tgt = f.tgt.map((v, i) => v + (t.tgt[i] - v) * e); cam.yaw = f.yaw + (t.yaw - f.yaw) * e; cam.pitch = f.pitch + (t.pitch - f.pitch) * e; cam.dist = f.dist + (t.dist - f.dist) * e;
    if (u >= 1) tween = null; dirty = true;
  }
  if (playing) { T += dt * +$('speed').value; if (T >= T_END) { T = T_END; setPlaying(false); } updateTime(); dirty = true; }
  const anim = opt.flows && !reduced && (curTab === 'overview' || curTab === 'walkthrough');
  if (dirty || anim) { frame(); dirty = false; }
  if (tween || playing || anim) kick(); else lastNow = 0;
}
const roStage = new ResizeObserver(() => { dirty = true; kick(); });
roStage.observe($('stage'));
const moTheme = new MutationObserver(() => { dirty = true; kick(); drawCharts(); });
moTheme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { dirty = true; kick(); drawCharts(); });

/* ---------- scene controls ---------- */
{
  const tg = [['labels', 'Labels'], ['dims', 'Dimensions'], ['flows', 'Flows'], ['cut', 'Cut-away']];
  $('toggles').innerHTML = tg.map(([k, n]) => `<button id="tg-${k}" data-k="${k}" aria-pressed="${opt[k]}">${n}</button>`).join('');
  $('toggles').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; setOpt(b.dataset.k, !opt[b.dataset.k]); });
  const eqOpts = TAGS.filter((t) => EQ[t] && t !== 'WF').map((t) => `<option value="${t.toLowerCase()}">${esc(t)}</option>`).join('');
  $('views').innerHTML = ['overview', 'top', 'front'].map((v) => `<button class="btn" data-v="${v}">${VIEWS[v].name}</button>`).join('') +
    `<select id="vsel" aria-label="Go to equipment"><option value="">Equipment</option>${eqOpts}</select>`;
  $('views').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setView(b.dataset.v); });
  $('vsel').addEventListener('change', (e) => { const v = e.target.value; if (v) { setView(v); select(v.toUpperCase(), false); } e.target.value = ''; });
}
function setOpt(k, v) { opt[k] = v; $('tg-' + k).setAttribute('aria-pressed', v); legend(); dirty = true; kick(); }
function legend() {
  const items = [
    `<span><i style="background:#2e9e5b"></i>Chamber processing</span>`, `<span><i style="background:#8fcca7"></i>Done, waiting for unload</span>`,
    `<span><i style="background:#e0a320;border-radius:1px;transform:rotate(45deg) scale(.8)"></i>Out of use</span>`, `<span><i style="background:#d64534;border-radius:0"></i>Operator pause</span>`,
    `<span><i style="border:2px solid var(--base);border-radius:50%"></i>Idle chamber</span>`,
    `<span><i style="background:#3f4c6b"></i>Wafer, not processed</span>`, `<span><i style="background:#8493b4"></i>Wafer, processed</span>`,
  ];
  if (opt.flows) items.push(`<span><i style="background:#f26a1b;border-radius:50%"></i>Flows: a filled dot is a wafer going to a chamber, an open dot a wafer going back to its load lock. ${COMPRESS} s on screen shows 1 h of tool time. Rates from ${esc(D.streams.policies.agent.window)}.</span>`);
  items.push(`<span>The boxes, walls and person around the tool are illustrative, not a real fab.</span>`);
  $('legend').innerHTML = items.join('');
}

/* ---------- selection ---------- */
function select(tag, fly) {
  selTag = tag; dirty = true; kick();
  const m = EQ[tag]; if (!m) return;
  const dimsHtml = (m.dimensions || []).slice(0, 5).map((d) => `<tr><td><code>${esc(d.key)}</code></td><td class="n">${val(d.value, d.unit, d.label, d.source, 3)}</td></tr>`).join('');
  $('ov-sel').innerHTML = `<h3 style="margin-top:14px">${esc(tag)}: ${esc(m.name)}</h3><p>${esc(m.role)}</p>
    <div class="scroll"><table>${dimsHtml}</table></div>
    <p><button class="btn" id="open-sheet">Open the equipment sheet</button></p>`;
  $('open-sheet').addEventListener('click', () => { show('equipment'); const c = $('eq-' + tag); if (c) c.scrollIntoView({ block: 'start' }); });
  if (fly && VIEWS[tag.toLowerCase()] && curTab === 'overview') setView(tag.toLowerCase());
}

/* ---------- KPI strip ---------- */
{
  const wph = arun('wafers_per_hour_mean'), done = arun('wafers_done'), pau = arun('operator_pauses'), wr = arun('wrong_decisions');
  const rec = arun('faults_recovered_without_operator').per_run, con = arun('faults_contained').per_run;
  const hand = rec.map((v, i) => v + (con[i] || 0)), hmin = Math.min(...hand), hmax = Math.max(...hand);
  const runs = `${NRUN} runs of all ${K.test_window.scenarios} scenarios`;
  const kp = (title, value, ctx, note) => `<div class="card kpi"><span>${title}</span><b>${value}</b><i>${ctx}</i>${note ? `<i>${note}</i>` : ''}</div>`;
  const rv = (st, unit, dp = 1) => tagged(esc(rangeTxt(st.min, st.max, dp)) + (unit ? ` <small>${esc(unit)}</small>` : ''), 'Simulation', SRC_AR);
  $('kpis').innerHTML = [
    kp('Agent v2 throughput, mean', rv(wph, 'wafers/h'), `Simple rule: ${val(PB.wafers_per_hour_mean, 'wafers/h', 'Simulation', SRC_K)}`, runs),
    kp('Wafers finished', tagged(`${esc(rangeTxt(done.min, done.max, 0))} <small>of ${esc(fmt(PA.wafers_total, 0))}</small>`, 'Simulation', SRC_AR), `Baseline: ${val(PB.wafers_done, '', 'Simulation', SRC_K, 0)} of ${esc(fmt(PB.wafers_total, 0))}`, 'The agent leaves stuck wafers in a chamber it took out of use'),
    kp('Operator pauses', rv(pau, '', 0), `Baseline: ${val(PB.operator_pauses, '', 'Simulation', SRC_K, 0)}`, `Each costs an assumed ${val(D.agent.t_operator_s, 's', 'Estimate', 'wafer_agent/env.py T_OPERATOR; not measured', 0)}`),
    kp('Faults handled without the operator', tagged(esc(rangeTxt(hmin, hmax, 0)), 'Derived', SRC_AR + ': recovered + contained per run'), `Baseline: ${val(PB.faults_recovered_without_operator + PB.faults_contained, '', 'Derived', SRC_K + ': recovered + contained', 0)} of ${esc(fmt(PB.faults_met, 0))} faults`, `Fixed, or kept to one chamber that was taken out of use`),
    kp('Wrong decisions', rv(wr, '', 0), 'Moves the guardrail refused, plus interlock trips', `Baseline: ${val(PB.wrong_decisions, '', 'Simulation', SRC_K, 0)}`),
    kp('Model answer time, mean', val(AM.mean_answer_time_s, 's', AM.label || 'Simulation', AM.source || '', 2), `${esc(AM.model || D.agent.model || '–')}, effort ${esc(AM.effort || D.agent.effort || '–')}`, `${val(AM.api_calls, 'calls', AM.label || 'Simulation', AM.source || '', 0)} in run 0. Not added to the simulated time`),
  ].join('');
  $('ov-runs').textContent = String(NRUN);
}

/* ---------- overview charts ---------- */
function drawWph() {
  const svg = $('ch-wph'), Wd = svg.clientWidth; if (!Wd) return;
  const rows = D.spread; if (!rows.length) { svg.innerHTML = '<text x="10" y="20">not available: run python -m wafer_agent.repeat summary</text>'; return; }
  const H = 280, pl = 44, pb = 52, pt = 14;
  const max = Math.ceil(Math.max(...rows.map((r) => Math.max(+r.agent_wph_max, +r.baseline_wph))) / 50) * 50;
  const n = rows.length, gw = (Wd - pl - 6) / n, bw = Math.max(3, Math.min(14, gw * 0.34));
  const y = (v) => pt + (H - pt - pb) * (1 - v / max);
  let s = '';
  for (let g = 0; g <= max; g += 50) s += `<line class="grid" x1="${pl}" x2="${Wd - 4}" y1="${y(g)}" y2="${y(g)}"/><text class="mut" x="${pl - 6}" y="${y(g) + 4}" text-anchor="end">${g}</text>`;
  const rot = gw < 24;
  let g0 = 0;
  rows.forEach((r, i) => {
    const cx = pl + gw * (i + 0.5), b = +r.baseline_wph, m = +r.agent_wph_mean, lo = +r.agent_wph_min, hi = +r.agent_wph_max;
    const tip = `${r.scenario}: baseline ${fmt(b)} wafers/h; agent mean ${fmt(m)}, ${fmt(lo)} to ${fmt(hi)} over ${NRUN} runs. Simulation: results/repeats/spread.csv`;
    s += `<g><title>${esc(tip)}</title><rect x="${cx - bw - 1}" y="${y(b)}" width="${bw}" height="${y(0) - y(b)}" fill="var(--base)"/>
      <rect x="${cx + 1}" y="${y(m)}" width="${bw}" height="${y(0) - y(m)}" fill="var(--acc)"/>
      <line x1="${cx + 1 + bw / 2}" x2="${cx + 1 + bw / 2}" y1="${y(hi)}" y2="${y(lo)}" stroke="var(--ink)" stroke-width="1.2"/></g>`;
    s += rot ? `<text class="mut" transform="translate(${cx + 4},${H - pb + 8}) rotate(-90)" text-anchor="end">${esc(r.scenario)}</text>`
      : `<text x="${cx}" y="${H - pb + 16}" text-anchor="middle">${esc(r.scenario)}</text>`;
    if (i === n - 1 || rows[i + 1].group !== r.group) {
      const x0 = pl + gw * g0, x1 = pl + gw * (i + 1);
      s += `<line class="grid" x1="${x0 + 3}" x2="${x1 - 3}" y1="${H - 26}" y2="${H - 26}"/>` + (x1 - x0 > 34 ? `<text class="mut" x="${(x0 + x1) / 2}" y="${H - 10}" text-anchor="middle">${esc(r.group)}</text>` : '');
      g0 = i + 1;
    }
  });
  s += `<text class="mut" x="${pl}" y="${pt - 2}">wafers/h</text>`;
  svg.setAttribute('viewBox', `0 0 ${Wd} ${H}`); svg.innerHTML = s;
}
{
  /* register the per-scenario values once (the chart redraws on resize) */
  for (const r of D.spread) REG.push({ label: 'Simulation', source: 'results/repeats/spread.csv' }, { label: 'Simulation', source: 'results/results.csv' });
  const rows = [['Baseline', PB.faults_recovered_without_operator, PB.faults_contained, PB.faults_stopped_for_operator, SRC_K]];
  const R = arun('faults_recovered_without_operator').per_run, C = arun('faults_contained').per_run, O = arun('faults_stopped_for_operator').per_run;
  R.forEach((v, i) => rows.push([`Agent, run ${i}`, v, C[i], O[i], SRC_AR]));
  const mx = Math.max(...rows.map((r) => r[1] + r[2] + r[3]));
  /* the red part is also hatched and every row carries its counts in words, so the split does not rest on colour */
  $('ch-fault').innerHTML = rows.map(([n, a, b, c, src]) => `<div class="bar"><span>${esc(n)}</span><span class="tr" role="img" aria-label="${esc(`${n}: fixed ${a}, kept to one chamber ${b}, needed the operator ${c}`)}">
    <i style="width:${a / mx * 100}%;background:var(--ok)" title="${esc(`fixed ${a}; Simulation: ${src}`)}"></i>
    <i style="width:${b / mx * 100}%;background:var(--warn)" title="${esc(`kept to one chamber ${b}; Simulation: ${src}`)}"></i>
    <i class="hatch" style="width:${c / mx * 100}%;background-color:var(--alarm)" title="${esc(`needed the operator ${c}; Simulation: ${src}`)}"></i></span>${tagged(esc(fmt(a + b + c, 0)), 'Simulation', src)}</div>`).join('') +
    `<div class="key"><span><i style="background:var(--ok)"></i>Fixed</span><span><i style="background:var(--warn)"></i>Kept to one chamber, taken out of use</span><span><i class="hatch" style="background-color:var(--alarm)"></i>Needed the operator</span></div>`;
  const pr = [['Baseline', PB.operator_pauses, PB.avoidable_pauses, SRC_K]];
  const P = arun('operator_pauses').per_run, A = arun('avoidable_pauses').per_run;
  P.forEach((v, i) => pr.push([`Agent, run ${i}`, v, A[i], SRC_AR]));
  const pm = Math.max(...pr.map((r) => r[1]));
  $('ch-pause').innerHTML = pr.map(([n, t, a, src]) => `<div class="bar"><span>${esc(n)}</span><span class="tr" role="img" aria-label="${esc(`${n}: needed ${t - a}, avoidable ${a}`)}">
    <i style="width:${(t - a) / pm * 100}%;background:var(--base)" title="${esc(`needed ${t - a}; Simulation: ${src}`)}"></i>
    <i class="hatch" style="width:${a / pm * 100}%;background-color:var(--alarm)" title="${esc(`avoidable ${a}; Simulation: ${src}`)}"></i></span>${tagged(esc(fmt(t, 0)), 'Simulation', src)}</div>`).join('') +
    `<div class="key"><span><i style="background:var(--base)"></i>Needed: a wafer was lost or an interlock tripped</span><span><i class="hatch" style="background-color:var(--alarm)"></i>Avoidable: the simulator's true state was safe</span></div>`;
}

/* ---------- walkthrough ---------- */
const DEC = TS.decisions;
const STEPS = [];
{
  const sc = TS.scenario, at0 = S[0][3];
  const nA = at0.filter((l) => l === 'LL-A').length, nB = at0.filter((l) => l === 'LL-B').length;
  const firstPlace = DEC.find((d) => d.action.startsWith('place_pm'));
  const allBusy = S.find((s) => s[4].every((x) => x !== 'idle'));
  const fault = TS.events.find((e) => e.kind === 'fault'), off = TS.events.find((e) => e.kind === 'offline');
  const offDec = off && DEC.find((d) => d.action.startsWith('take_offline'));
  const iOff = DEC.findIndex((d) => d.action.startsWith('take_offline'));
  const react = fault ? DEC.filter((d, i) => d.t > fault.t && (iOff < 0 || i < iOff)) : [];
  const q = (d) => `<blockquote style="margin:6px 0;padding-left:10px;border-left:3px solid var(--line)">${esc(d.reason)} <span class="note">(t = ${esc(fmt(d.t, 1))} s, ${esc(d.source === 'llm' ? 'model' : 'fixed rule')}, confidence ${esc(fmt(d.confidence, 2))})</span></blockquote>`;
  const tp = sc.t_proc.map((v) => fmt(v, 0)).join(', ');
  STEPS.push({ t: 0, view: 'll-a', title: `${nA + nB} wafers wait in the load locks`, body: `<p>${nA} wafers in LL-A and ${nB} in LL-B. Scenario ${esc(sc.id)}: ${esc(sc.title)}. Process time per chamber: ${esc(tp)} s. Fault planted in this run: ${esc(sc.faults.map((f) => f.text).join('; ') || 'none')}.</p>` });
  if (firstPlace) STEPS.push({ t: firstPlace.t, view: firstPlace.action.split(':')[1].toLowerCase(), title: `The agent loads ${firstPlace.action.split(':')[1]}`, body: `<p>Every robot move is one decision. The model picks one of the allowed moves and writes a one-line reason. The guardrail checks the move before the robot runs it.</p>${q(firstPlace)}` });
  if (allBusy) STEPS.push({ t: allBusy[0], view: 'top', title: 'All three chambers are busy', body: `<p>From t = ${esc(fmt(allBusy[0], 1))} s every chamber holds a wafer. The robot waits at the chamber that will finish first. Moves marked "fixed rule" (a processed wafer goes back to its load lock) are not sent to the model.</p>` });
  if (fault) STEPS.push({ t: fault.t, view: 'pm3', title: 'A wafer sticks to the PM3 chuck', body: `<p>Planted fault: ${esc(fault.text)}. After the pick, the blade sensor reads empty but PM3 still reads a wafer. The tracking and the sensors now disagree.</p>` });
  if (react.length) STEPS.push({ t: react[0].t, view: 'pm3', title: 'The agent rechecks, resyncs and retries', body: react.map(q).join('') });
  if (off) STEPS.push({ t: off.t, view: 'pm3', title: 'The agent takes PM3 out of use', body: `${offDec ? q(offDec) : ''}<p>Production goes on with PM1 and PM2. The stuck wafer stays in PM3 for the operator after the run.</p>` });
  const mt = TS.metrics, bl = resRow(sc.id, 'baseline');
  STEPS.push({ t: T_END, view: 'cell', title: `Run ends: ${mt.done} of ${mt.wafers} wafers done`, body: `<div class="nums">
    <div><b>${val(mt.wph, 'wafers/h', 'Simulation', SRC_TS)}</b><span>agent</span></div>
    <div><b>${bl ? val(+bl.wph, 'wafers/h', 'Simulation', 'results/results.csv (' + sc.id + ', baseline)') : '–'}</b><span>baseline, same seed</span></div>
    <div><b>${val(mt.operator_pauses, '', 'Simulation', SRC_TS, 0)}</b><span>operator pauses, agent</span></div>
    <div><b>${bl ? val(+bl.operator_pauses, '', 'Simulation', 'results/results.csv (' + sc.id + ', baseline)', 0) : '–'}</b><span>operator pauses, baseline</span></div>
    <div><b>${val(mt.held, '', 'Simulation', SRC_TS, 0)}</b><span>wafer held in PM3</span></div>
    <div><b>${val(mt.makespan_s, 's', 'Simulation', SRC_TS)}</b><span>run time</span></div></div>
    <p class="note">This is agent run 0. Across ${NRUN} runs, the stuck-wafer scenarios vary the most (Report tab).</p>` });
  $('steps').innerHTML = STEPS.map((s, i) => `<li><button data-i="${i}" id="step-${i + 1}"><b>${i + 1}</b><span>${esc(s.title)}</span></button></li>`).join('');
  $('steps').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) goStep(+b.dataset.i); });
  $('wk-lead').innerHTML = `Replay of the recorded agent run ${esc(sc.id)} (${esc(SRC_TS)}), one sample every ${esc(fmt(TS.dt_s, 1))} s. The arm moves to the recorded robot angle and wafer-centre radius through its two-link kinematics. Chamber colours show the recorded chamber states.`;
  $('time').max = String(T_END);
}
let curStep = -1;
function goStep(i, instant) {
  const s = STEPS[i]; if (!s) return;
  curStep = i; setPlaying(false); T = s.t; updateTime(); setView(s.view, instant);
  document.querySelectorAll('#steps button').forEach((b, k) => b.setAttribute('aria-current', k === i));
  $('step-panel').innerHTML = `<h3 style="margin-top:14px">${esc(s.title)}</h3>${s.body}`;
}
const logEl = $('wk-log');
logEl.innerHTML = DEC.map((d, i) => `<div data-i="${i}" class="${d.refused && d.refused.length ? 'blk' : ''}"><span>${esc(fmt(d.t, 1))} s</span><span><code>${esc(d.action)}</code></span><span>${esc(d.reason)} <span class="note">${esc(d.source === 'llm' ? 'model' : 'fixed rule')}, ${esc(fmt(d.confidence, 2))}</span>${d.refused && d.refused.length ? ` <em>refused: ${esc(d.refused.join(', '))}</em>` : ''}</span></div>`).join('');
logEl.addEventListener('click', (e) => { const r = e.target.closest('div[data-i]'); if (r) { setPlaying(false); T = DEC[+r.dataset.i].t; updateTime(); dirty = true; kick(); } });
REG.push(...DEC.map(() => ({ label: 'Simulation', source: SRC_TS })));
let lastDec = -2;
function updateTime() {
  $('time').value = String(T);
  $('tout').textContent = `t = ${fmt(T, 1)} s`;
  const a = at(T), s = a.s, onB = s[3].indexOf('RB-01'), done = tDone.filter((x) => x <= T).length;
  const cell = (v, n) => `<div><b>${v}</b><span>${n}</span></div>`;
  $('wk-state').innerHTML = [
    cell(esc(fmt(a.ang, 1)) + '&#8201;deg', 'robot angle'), cell(esc(fmt(a.rad, 0)) + '&#8201;mm', 'wafer-centre radius'),
    cell(onB >= 0 ? 'wafer ' + onB : 'empty', 'blade'), cell(`${done} of ${s[3].length}`, 'wafers processed'),
    ...PMS.map((pm) => cell(esc(STN[pmState(pm, T, s)]), pm)),
  ].join('');
  let k = -1; for (let i = 0; i < DEC.length; i++) if (DEC[i].t <= T + 1e-6) k = i;
  if (k !== lastDec) {
    logEl.querySelectorAll('.cur').forEach((r) => r.classList.remove('cur'));
    const r = k >= 0 ? logEl.children[k] : null;
    if (r) { r.classList.add('cur'); logEl.scrollTop = Math.max(0, r.offsetTop - logEl.offsetTop - 60); }
    lastDec = k;
  }
  drawGantt();
}
$('wk-state').title = 'Simulation: ' + SRC_TS;
REG.push({ label: 'Simulation', source: SRC_TS });
function setPlaying(p) { playing = p; $('play').textContent = p ? 'Pause' : 'Play'; if (p) { if (T >= T_END) T = 0; kick(); } }
$('play').addEventListener('click', () => setPlaying(!playing));
$('time').addEventListener('input', (e) => { setPlaying(false); T = +e.target.value; updateTime(); dirty = true; kick(); });
document.addEventListener('keydown', (e) => {
  if (curTab !== 'walkthrough' || /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
  if (e.key === 'ArrowRight') { goStep(Math.min(STEPS.length - 1, curStep + 1)); e.preventDefault(); }
  if (e.key === 'ArrowLeft') { goStep(Math.max(0, curStep - 1)); e.preventDefault(); }
});
const SEG = {};
{
  const rows = [...PMS, 'Blade'];
  for (const r of rows) SEG[r] = [];
  for (let i = 0; i < S.length; i++) {
    const s = S[i], t0 = s[0], t1 = i + 1 < S.length ? S[i + 1][0] : s[0];
    for (const r of rows) {
      const st = r === 'Blade' ? (s[3].includes('RB-01') ? 'carry' : 'empty') : pmState(r, t0, s);
      const L = SEG[r], last = L[L.length - 1];
      if (last && last.st === st) last.t1 = t1; else L.push({ t0, t1, st });
    }
  }
}
function drawGantt() {
  const svg = $('gantt'), Wd = svg.clientWidth; if (!Wd) return;
  const H = 150, pl = 54, rows = Object.keys(SEG), rh = 22, gap = 6, x = (t) => pl + (Wd - pl - 8) * t / T_END;
  const col = { processing: 'var(--ok)', complete: '#8fcca7', idle: 'var(--soft)', offline: 'var(--warn)', pause: 'var(--alarm)', carry: 'var(--base)', empty: 'var(--soft)' };
  let s = '';
  rows.forEach((r, k) => {
    const y = 6 + k * (rh + gap);
    s += `<text x="0" y="${y + 15}">${esc(r)}</text><rect x="${pl}" y="${y}" width="${Wd - pl - 8}" height="${rh}" fill="var(--soft)" stroke="var(--line)"/>`;
    for (const g of SEG[r]) if (g.st !== 'idle' && g.st !== 'empty') s += `<rect x="${x(g.t0)}" y="${y + 1}" width="${Math.max(0.5, x(g.t1) - x(g.t0))}" height="${rh - 2}" fill="${col[g.st]}"><title>${esc(`${r}: ${STN[g.st] || (g.st === 'carry' ? 'carrying a wafer' : g.st)} from ${fmt(g.t0, 1)} to ${fmt(g.t1, 1)} s`)}</title></rect>`;
  });
  const yb = 6 + rows.length * (rh + gap);
  for (let t = 0; t <= T_END; t += 60) s += `<text class="mut" x="${x(t)}" y="${yb + 12}" text-anchor="middle">${t}</text>`;
  s += `<text class="mut" x="${Wd - 8}" y="${yb + 12}" text-anchor="end">s</text>`;
  for (const e of TS.events) s += `<line x1="${x(e.t)}" x2="${x(e.t)}" y1="2" y2="${yb}" stroke="${e.kind === 'fault' ? 'var(--alarm)' : 'var(--warn)'}" stroke-dasharray="3 3"><title>${esc(`t = ${fmt(e.t, 1)} s: ${e.text}`)}</title></line>`;
  s += `<line x1="${x(T)}" x2="${x(T)}" y1="0" y2="${yb}" stroke="var(--acc)" stroke-width="2"/>`;
  svg.setAttribute('viewBox', `0 0 ${Wd} ${H}`); svg.innerHTML = s;
}
$('gantt').addEventListener('click', (e) => { const r = $('gantt').getBoundingClientRect(), pl = 54; const t = (e.clientX - r.left - pl) / (r.width - pl - 8) * T_END; if (t >= 0 && t <= T_END) { setPlaying(false); T = t; updateTime(); dirty = true; kick(); } });

/* ---------- flow diagram ---------- */
const AGG = {};
for (const pol of Object.keys(D.streams.policies)) {
  const st = D.streams.policies[pol].streams, g = {};
  const add = (a, b, w, r) => { const k = a + '>' + b; g[k] = g[k] || { a, b, w: 0, r: 0 }; g[k].w += w; g[k].r += r; };
  for (const f of st) {
    if (f.src === 'lost') { add('lost', f.dst, f.wafers, f.rate_wafers_per_h); continue; }
    add(f.src, 'RB-01', f.wafers, f.rate_wafers_per_h); add('RB-01', f.dst, f.wafers, f.rate_wafers_per_h);
  }
  AGG[pol] = g;
}
/* stream totals per unit against the balance, both policies (shown in the Report tab) */
const FLOWCHK = { n: 0, bad: 0 };
for (const pol of Object.keys(AGG)) {
  const rows = Object.values(AGG[pol]), bal = D.balances.policies[pol] && D.balances.policies[pol].modules;
  if (!bal) continue;
  for (const [m, r] of Object.entries(bal)) for (const [dir, key] of [['in', 'wafers_in'], ['out', 'wafers_out']]) {
    const v = rows.filter((x) => (dir === 'in' ? x.b : x.a) === m).reduce((t, x) => t + x.w, 0);
    if (!v && !r[key]) continue;
    FLOWCHK.n++; if (v !== r[key]) FLOWCHK.bad++;
  }
}
let flowPol = 'agent';
function drawPFD() {
  const g = AGG[flowPol], sp = D.streams.policies[flowPol];
  const B = { 'LL-A': [40, 80, 170, 64], 'LL-B': [40, 316, 170, 64], PM1: [890, 20, 170, 64], PM2: [890, 196, 170, 64], PM3: [890, 372, 170, 64], lost: [470, 392, 160, 52], 'removed by operator': [700, 404, 170, 44] };
  const C = [550, 220], RC = 58;
  const ctr = (b) => [b[0] + b[2] / 2, b[1] + b[3] / 2];
  const edge = (b, toward) => { const c = ctr(b), dx = toward[0] - c[0], dy = toward[1] - c[1], sx = (b[2] / 2) / Math.abs(dx || 1e-9), sy = (b[3] / 2) / Math.abs(dy || 1e-9), k = Math.min(sx, sy); return [c[0] + dx * k, c[1] + dy * k]; };
  const mk = (id, c) => `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="${c}"/></marker>`;
  let s = `<defs>${mk('ah-acc', 'var(--acc)')}${mk('ah-ink', 'var(--ink)')}${mk('ah-alarm', 'var(--alarm)')}</defs>`;
  let num = 0; const rows = [];
  const line = (p, q, colr, label, side, mid, t) => {
    const dx = q[0] - p[0], dy = q[1] - p[1], l = Math.hypot(dx, dy), nx = -dy / l * side, ny = dx / l * side;
    const a = [p[0] + nx * 7, p[1] + ny * 7], b = [q[0] + nx * 7, q[1] + ny * 7];
    s += `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${colr}" stroke-width="2" marker-end="url(#${mid})"/>`;
    const m = [a[0] + (b[0] - a[0]) * t + nx * 22, a[1] + (b[1] - a[1]) * t + ny * 22], tw = label.t.length * 7 + 36;
    s += `<rect x="${m[0] - 42}" y="${m[1] - 15}" width="${tw}" height="22" rx="11" fill="var(--card)" opacity="0.94"/><circle cx="${m[0] - 30}" cy="${m[1] - 4}" r="10" fill="var(--card)" stroke="${colr}"/><text x="${m[0] - 30}" y="${m[1]}" text-anchor="middle" font-size="12">${label.n}</text><text x="${m[0] - 16}" y="${m[1]}">${esc(label.t)}</text>`;
  };
  const rb = (pt) => { const dx = pt[0] - C[0], dy = pt[1] - C[1], l = Math.hypot(dx, dy); return [C[0] + dx / l * RC, C[1] + dy / l * RC]; };
  const order = [['LL-A', 'RB-01'], ['LL-B', 'RB-01'], ['RB-01', 'PM1'], ['RB-01', 'PM2'], ['RB-01', 'PM3'], ['PM1', 'RB-01'], ['PM2', 'RB-01'], ['PM3', 'RB-01'], ['RB-01', 'LL-A'], ['RB-01', 'LL-B'], ['RB-01', 'lost'], ['lost', 'removed by operator']];
  for (const [a, b] of order) {
    const e = g[a + '>' + b]; if (!e) continue;
    num++;
    rows.push({ n: num, a, b, w: e.w, r: e.r });
    const fwd = a.startsWith('LL') || b.startsWith('PM'), lost = a === 'lost' || b === 'lost';
    const colr = lost ? 'var(--alarm)' : fwd ? 'var(--acc)' : 'var(--ink)', mid = lost ? 'ah-alarm' : fwd ? 'ah-acc' : 'ah-ink';
    const t = lost ? `${fmt(e.w, 0)} wafers` : `${fmt(e.w, 0)} wafers, ${fmt(e.r, 1)}/h`;
    let p, q;
    if (a === 'RB-01' && b !== 'lost') { const bb = B[b]; q = edge(bb, C); p = rb(ctr(bb)); }
    else if (b === 'RB-01') { const bb = B[a]; p = edge(bb, C); q = rb(ctr(bb)); }
    else if (b === 'lost') { p = [C[0], C[1] + RC]; q = [ctr(B.lost)[0], B.lost[1]]; }
    else { p = [B.lost[0] + B.lost[2], ctr(B.lost)[1]]; q = [B[b][0], ctr(B[b])[1]]; }
    line(p, q, colr, { n: num, t }, 1, mid, a === 'RB-01' && b !== 'lost' ? 0.62 : b === 'RB-01' ? 0.38 : 0.5);
  }
  for (const [k, b] of Object.entries(B)) {
    const t1 = EQ[k] ? k : k === 'lost' ? 'Lost from blade' : 'Removed by operator', t2 = EQ[k] ? EQ[k].name : '';
    s += `<rect x="${b[0]}" y="${b[1]}" width="${b[2]}" height="${b[3]}" rx="10" fill="var(--card)" stroke="var(--line)" stroke-width="1.5"/><text x="${b[0] + b[2] / 2}" y="${b[1] + (t2 ? 27 : b[3] / 2 + 5)}" text-anchor="middle" font-weight="600">${esc(t1)}</text>` + (t2 ? `<text class="mut" x="${b[0] + b[2] / 2}" y="${b[1] + 47}" text-anchor="middle">${esc(t2)}</text>` : '');
  }
  s += `<circle cx="${C[0]}" cy="${C[1]}" r="${RC}" fill="var(--card)" stroke="var(--acc)" stroke-width="2"/><text x="${C[0]}" y="${C[1] - 2}" text-anchor="middle" font-weight="600">RB-01</text><text class="mut" x="${C[0]}" y="${C[1] + 16}" text-anchor="middle">robot</text>`;
  $('pfd').innerHTML = s;
  /* stream table, checked against the balance */
  const bal = D.balances.policies[flowPol].modules;
  const chk = (m, dir) => { const v = rows.filter((r) => (dir === 'in' ? r.b : r.a) === m).reduce((x, r) => x + r.w, 0); const want = bal[m] ? bal[m][dir === 'in' ? 'wafers_in' : 'wafers_out'] : null; return want === null ? '–' : v === want ? '<span class="ok">matches</span>' : `<span class="bad">${v} vs ${want}</span>`; };
  $('stream-table').innerHTML = `<thead><tr><th>#</th><th>From</th><th>To</th><th class="n">Wafers</th><th class="n">Rate</th><th>Balance check</th></tr></thead><tbody>` +
    rows.map((r) => `<tr><td>${r.n}</td><td>${esc(r.a)}</td><td>${esc(r.b)}</td><td class="n">${val(r.w, '', sp.label, sp.source, 0)}</td><td class="n">${val(r.r, 'wafers/h', sp.label, sp.source + ', ' + sp.window)}</td><td>out of ${esc(r.a)}: ${chk(r.a, 'out')}; into ${esc(r.b)}: ${chk(r.b, 'in')}</td></tr>`).join('') + '</tbody>';
  $('stream-table').insertAdjacentHTML('beforeend', `<caption class="note" style="caption-side:bottom;text-align:left;padding-top:8px">${esc(sp.window)}. Rates are wafers per hour of simulated tool time. Each stream adds up the wafer events in ${esc(sp.source)}. The 3D view draws them as ${FLOWS.length} paths, from each load lock to each chamber and back. Lost wafers have no path.</caption>`);
}
$('flow-pol').innerHTML = ['agent', 'baseline'].map((p) => `<button class="btn" data-p="${p}" aria-pressed="${p === flowPol}">${p === 'agent' ? 'Agent' : 'Baseline rule'}</button>`).join('');
$('flow-pol').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; flowPol = b.dataset.p; $('flow-pol').querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b)); drawPFD(); });
{
  const box = (x, y, w, h, t, sub, c) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="var(--card)" stroke="${c || 'var(--line)'}" stroke-width="1.5"/><text x="${x + w / 2}" y="${y + 26}" text-anchor="middle" font-weight="600">${esc(t)}</text>${sub.map((s, i) => `<text class="mut" x="${x + w / 2}" y="${y + 46 + i * 17}" text-anchor="middle">${esc(s)}</text>`).join('')}`;
  const ar = (x1, y1, x2, y2, t, c = 'var(--ink)') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="2" marker-end="url(#ah2)"/>` + (t ? `<text x="${(x1 + x2) / 2}" y="${(y1 + y2) / 2 - 8}" text-anchor="middle" class="mut">${esc(t)}</text>` : '');
  const A = D.agent;
  $('dfd').innerHTML = `<defs><marker id="ah2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="var(--ink)"/></marker></defs>` +
    box(10, 60, 180, 96, 'Simulator', ['wafer_sim ClusterTool', 'plus planted faults']) +
    box(240, 60, 190, 96, 'Observation', ['tracking, sensor readings,', 'allowed moves']) +
    box(480, 60, 190, 96, 'Agent', [`${A.model || 'model'}, effort ${A.effort || '–'}`, 'action, reason, confidence'], 'var(--acc)') +
    box(720, 60, 170, 96, 'Guardrail', [`rules G0 to G${A.rules.length - 1}`, `confidence below ${fmt(A.conf_min, 1)} pauses`]) +
    box(940, 10, 150, 70, 'Robot move', []) + box(940, 100, 150, 70, 'Operator pause', []) + box(720, 190, 170, 60, 'Refused', ['agent asked again']) +
    ar(190, 108, 240, 108) + ar(430, 108, 480, 108) + ar(670, 108, 720, 108) + ar(890, 90, 940, 50, 'allow') + ar(890, 125, 940, 135, 'pause') +
    ar(805, 156, 805, 190, '') + `<path d="M720,220 L575,220 L575,156" fill="none" stroke="var(--ink)" stroke-width="2" marker-end="url(#ah2)"/>` +
    `<path d="M1015,10 L1015,2 L100,2 L100,60" fill="none" stroke="var(--mut)" stroke-width="1.5" stroke-dasharray="5 4" marker-end="url(#ah2)"/><text class="mut" x="560" y="18" text-anchor="middle">the move changes the simulated tool</text>`;
}

/* ---------- balances ---------- */
const BALCHK = { units: 0, bad: 0 };
{
  const pols = Object.keys(D.balances.policies);
  $('bal-cards').innerHTML = pols.map((p) => {
    const b = D.balances.policies[p], tl = b.tool, mods = Object.entries(b.modules);
    const toolSum = tl.done + tl.held_in_chamber + tl.lost + tl.not_started + tl.on_blade, tc = tl.loaded - toolSum;
    BALCHK.units++; if (Math.abs(tc) > D.balances.tolerance) BALCHK.bad++;
    const seg = (v, c, n) => v ? `<i style="width:${v / tl.loaded * 100}%;background:${c}" title="${esc(`${n} ${v}; ${b.label}: ${b.source}`)}"></i>` : '';
    const rows = mods.map(([m, r]) => { const c = r.start + r.wafers_in - r.wafers_out - r.end; BALCHK.units++; if (Math.abs(c) > D.balances.tolerance) BALCHK.bad++;
      return `<tr><td>${esc(m)}</td><td class="n">${val(r.start, '', b.label, b.source, 0)}</td><td class="n">${val(r.wafers_in, '', b.label, b.source, 0)}</td><td class="n">${val(r.wafers_out, '', b.label, b.source, 0)}</td><td class="n">${val(r.end, '', b.label, b.source, 0)}</td><td class="n ${c ? 'bad' : 'ok'}">${c}</td></tr>`; }).join('');
    return `<div class="card"><h3>${p === 'agent' ? 'Agent' : 'Baseline rule'} <span class="note">${esc(b.window)}</span></h3>
      <div class="bar"><span>Loaded ${esc(fmt(tl.loaded, 0))}</span><span class="tr">${seg(tl.done, 'var(--ok)', 'done')}${seg(tl.held_in_chamber, 'var(--warn)', 'held in a chamber')}${seg(tl.lost, 'var(--alarm)', 'lost')}${seg(tl.not_started + tl.on_blade, 'var(--base)', 'not started or on blade')}</span><b class="${tc ? 'bad' : 'ok'}">${tc}</b></div>
      <p class="note">Done ${val(tl.done, '', b.label, b.source, 0)}, held in a chamber ${val(tl.held_in_chamber, '', b.label, b.source, 0)}, lost ${val(tl.lost, '', b.label, b.source, 0)}, not started ${val(tl.not_started, '', b.label, b.source, 0)}, on the blade ${val(tl.on_blade, '', b.label, b.source, 0)}. Loaded minus these: ${tc}.</p>
      <div class="scroll"><table class="stack"><thead><tr><th>Unit</th><th class="n">Start</th><th class="n">In</th><th class="n">Out</th><th class="n">End</th><th class="n">Closure</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
  }).join('');
  const a = D.balances.policies.agent.tool;
  $('bal-lead').innerHTML = `This page counts wafers, not mass. For each unit, start + in - out - end must be 0. For the whole tool, loaded = done + held + lost + not started. "Lost" is a wafer that fell from the blade and was removed by the operator. "Held" is a wafer left in a chamber that was taken out of use. Over ${esc(D.balances.policies.agent.window)}, the agent finished ${esc(fmt(a.done, 0))} of ${esc(fmt(a.loaded, 0))} wafers: ${esc(fmt(a.held_in_chamber, 0))} are held and ${esc(fmt(a.lost, 0))} were lost to planted faults. The page recomputes every balance: ${BALCHK.bad ? `<span class="bad">${BALCHK.bad} of ${BALCHK.units} do not add up</span>` : `<span class="ok">all ${BALCHK.units} come out at ${esc(String(D.balances.tolerance))} wafers</span>`}.`;
}

/* ---------- equipment ---------- */
const PARCHK = { n: 0, bad: [] };
{
  const UF = { mm: 1, um: 0.001, m: 1000 };
  $('eq').innerHTML = D.equipment.modules.map((m) => {
    const pos = m.position_mm;
    const rows = (m.dimensions || []).map((d) => {
      let chk = '';
      const p = PAR[d.key];
      if (p && isNum(d.value) && isNum(p.value) && UF[d.unit] && UF[p.unit]) {
        PARCHK.n++; const ok = Math.abs(d.value * UF[d.unit] - p.value * UF[p.unit]) < 1e-6;
        if (!ok) PARCHK.bad.push(m.tag + ' ' + d.key);
        chk = ok ? ' <span class="ok" title="Same value in wafer_sim/data/params.json">= params.json</span>' : ' <span class="bad">differs from params.json</span>';
      }
      return `<tr><td><code>${esc(d.key)}</code></td><td class="n">${val(d.value, d.unit, d.label, d.source, 3)}</td><td>${lab(d.label)}${chk}</td><td class="note">${esc(d.source)}</td></tr>`;
    }).join('');
    const posRow = pos ? `<p>Position ${val(pos.x, '', pos.label || 'Design', pos.source || pos.note || 'cad/design.py', 1)}, ${val(pos.y, '', pos.label || 'Design', pos.source || pos.note || 'cad/design.py', 1)}, ${val(pos.z, 'mm', pos.label || 'Design', pos.source || pos.note || 'cad/design.py', 1)}${m.angle_deg !== undefined ? `, station angle ${isNum(m.angle_deg) ? val(m.angle_deg, 'deg', 'Design', 'wafer_sim/data/params.json stations', 0) : val(m.angle_deg.value, 'deg', m.angle_deg.label, m.angle_deg.source, 0)}` : ''}</p>` : '';
    return `<div class="card" id="eq-${esc(m.tag)}"><h3>${esc(m.tag)}: ${esc(m.name)}</h3><p>${esc(m.role)}</p>${posRow}
      <div class="scroll"><table class="stack"><thead><tr><th>Quantity</th><th class="n">Value</th><th>Label</th><th>Source</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="note">Mesh: ${esc((m.mesh || []).join(', '))}.${m.mesh_note ? ' ' + esc(m.mesh_note.charAt(0).toUpperCase() + m.mesh_note.slice(1)) + '.' : ''}</p>
      ${VIEWS[m.tag.toLowerCase()] ? `<button class="btn" data-go="${esc(m.tag)}">Show in 3D</button>` : ''}</div>`;
  }).join('');
  $('eq').addEventListener('click', (e) => { const b = e.target.closest('button[data-go]'); if (!b) return; show('overview'); setView(b.dataset.go.toLowerCase()); select(b.dataset.go, false); });
  $('tab-equipment').querySelector('.lead').insertAdjacentHTML('beforeend', ` ${PARCHK.n} of these values also appear in <code>wafer_sim/data/params.json</code>, and ${PARCHK.bad.length ? `<span class="bad">${PARCHK.bad.length} differ (${esc(PARCHK.bad.join(', '))})</span>` : `<span class="ok">all ${PARCHK.n} match</span>`}. Every tag in the 3D view has a sheet here.`);
}

/* ---------- data and assumptions ---------- */
{
  const tagOf = (s) => { const m = /^([a-zA-Z ]+):/.exec(s || ''); return m ? m[1].trim().toLowerCase() : '–'; };
  $('par-table').innerHTML = `<thead><tr><th>Key</th><th class="n">Value</th><th>Tag</th><th>Source</th></tr></thead><tbody>` +
    D.params.map((r) => { const lb = tagOf(r.source) === 'estimate' ? 'Estimate' : 'Design'; return `<tr><td><code>${esc(r.key)}</code></td><td class="n">${val(r.value, r.unit === '-' ? '' : r.unit, lb, r.source, 3)}</td><td>${lab(lb)} <span class="note">${esc(tagOf(r.source))}</span></td><td class="note">${esc(r.source)}</td></tr>`; }).join('') + '</tbody>';
  const A = D.agent;
  const CONFIRM = {
    mu_k_ratio: 'Measure static and sliding friction of a wafer on the pad material.',
    enc_bits: 'The data sheet of the encoder chosen for the joints.',
    zeta: 'A tap test on the built arm.',
    jit_s: 'Repeated passes of a reference wafer past the sensors.',
  };
  const est = [
    ['Operator time to respond and fix the tool, per pause', A.t_operator_s, 's', 'wafer_agent/env.py T_OPERATOR, an assumption', 'Alarm-to-resume times from a real tool log. The time lost to pauses grows in step with this value.'],
    ['One extra sensor reading (recheck)', A.t_recheck_s, 's', 'wafer_agent/env.py T_RECHECK, an assumption', 'The response time in the wafer sensor data sheet, plus the controller polling period.'],
    ['Longest wait before the agent is asked again', A.max_wait_s, 's', 'wafer_agent/env.py MAX_WAIT, a design choice of the agent environment', 'Nothing to measure: it sets how often the agent is asked while nothing changes, not the physics.'],
    ...(K.assumptions || []).filter((x) => !/operator_time/.test(x.key)).map((x) => [(x.key.charAt(0).toUpperCase() + x.key.slice(1)).replace(/_/g, ' '), /simulated clock/.test(x.value) ? 'Not added to the simulated time' : x.value, '', x.source, 'Run the agent again with each measured answer time added to the simulated time.']),
    ...D.params.filter((r) => tagOf(r.source) === 'estimate').map((r) => [r.key, r.value, r.unit === '-' ? '' : r.unit, r.source, CONFIRM[r.key] || 'Not stated in the source.']),
    ...D.equipment.modules.flatMap((m) => (m.dimensions || []).filter((d) => d.label === 'Estimate').map((d) => [`${m.tag} ${d.key}`, d.value, d.unit, d.source, 'Not stated in the source.'])),
  ];
  $('est-table').innerHTML = `<thead><tr><th>Value</th><th class="n">Assumed</th><th>Rests on</th><th>What would confirm it</th></tr></thead><tbody>` +
    est.map(([n, v, u, s, c]) => `<tr><td>${esc(n)}</td><td class="n">${val(v, u, 'Estimate', s, 3)}</td><td class="note">${esc(s)}</td><td>${esc(c)}</td></tr>`).join('') + '</tbody>';
  $('agent-table').innerHTML = `<thead><tr><th>Setting</th><th>Value</th></tr></thead><tbody>` +
    [['Model', A.model], ['Effort', A.effort], ['Confidence threshold', A.conf_min], ...A.rules.map((r) => [r.id, r.text])].map(([k, v]) => `<tr><td>${esc(k)}</td><td>${tagged(esc(fmt(v, 2)), 'Design', 'wafer_agent/agent.py, wafer_agent/guardrail.py')}</td></tr>`).join('') + '</tbody>';
  const sc = D.scene, ctx = [
    ['Fab floor under the chamber floor', -sc.floor.z * 1000, 'mm', sc.floor.label, sc.floor.source],
    ['Floor tile', sc.floor.tile * 1000, 'mm', sc.floor.tile_label, sc.floor.tile_source],
    ...sc.walls.map((w) => [w.name + ', height', w.height * 1000, 'mm', w.label, 'tools/showcase/scene.json']),
    ...sc.boxes.map((b) => [b.name + ', size', b.size.map((x) => fmt(x * 1000, 0)).join(' x '), 'mm', b.label, 'tools/showcase/scene.json']),
    ['Generic figure for scale, height', sc.person.height * 1000, 'mm', sc.person.label, sc.person.source],
  ];
  $('ctx-table').innerHTML = `<thead><tr><th>Item</th><th class="n">Value</th><th>Label</th></tr></thead><tbody>` +
    ctx.map(([n, v, u, l, s]) => `<tr><td>${esc(n)}</td><td class="n">${val(v, u, l, s, 0)}</td><td>${lab(l)}</td></tr>`).join('') + '</tbody>';
  D.__est = est.length;
}

/* ---------- report ---------- */
{
  const wph = arun('wafers_per_hour_mean'), nf0 = arun('wafers_per_hour_mean_no_fault'), pau = arun('operator_pauses');
  const STK = ['S1', 'S2', 'S3'], sd = D.spread.filter((r) => STK.includes(r.scenario)).map((r) => +r.agent_wph_sd);
  const faster = D.spread.filter((r) => +r.runs_faster === NRUN).map((r) => r.scenario), slower = D.spread.filter((r) => +r.runs_slower === NRUN).map((r) => r.scenario);
  $('rep-sum').innerHTML = `<h3>Summary</h3>
    <p>On the same ${esc(fmt(K.test_window.scenarios, 0))} test scenarios and seeds, the agent ran at ${tagged(esc(rangeTxt(wph.min, wph.max)), 'Simulation', SRC_AR)} wafers per hour over ${NRUN} runs, against ${val(PB.wafers_per_hour_mean, '', 'Simulation', SRC_K)} for the fixed baseline rule. It called the operator ${tagged(esc(rangeTxt(pau.min, pau.max, 0)), 'Simulation', SRC_AR)} times per run, against ${val(PB.operator_pauses, '', 'Simulation', SRC_K, 0)} for the baseline. In no run did the guardrail refuse a move or an interlock trip.</p>
    <p>Faster in all ${NRUN} runs: ${esc(faster.join(', ') || '–')}. Slower in all ${NRUN} runs: ${esc(slower.join(', ') || '–')}. In the four scenarios without faults (N1 to N4) the agent's mean was ${tagged(esc(rangeTxt(nf0.min, nf0.max)), 'Simulation', SRC_AR)} wafers per hour, against ${val(PB.wafers_per_hour_mean_no_fault, '', 'Simulation', SRC_K)}. Only run 0 reached ${esc(fmt(nf0.max))}; runs 1 to ${NRUN - 1} stayed near ${esc(fmt(nf0.min))}.</p>
    <p>The agent finishes fewer wafers (${esc(rangeTxt(arun('wafers_done').min, arun('wafers_done').max, 0))} against ${esc(fmt(PB.wafers_done, 0))}). When a wafer sticks, it leaves the wafer in that chamber, takes the chamber out of use and keeps running, instead of stopping the tool.</p>`;
  const V = D.verification;
  $('rep-ver').innerHTML = `<h3>Verification</h3><ul class="plain">
    <li>Test suite: ${V ? tagged(`${V.passed} passed, ${V.failed + V.errors} failed`, 'Simulation', V.command + ', ' + V.date + ': ' + V.summary) + ` (<code>python -m pytest</code>, ${esc(V.date)})` : 'not available: run python tools/showcase/verify.py'}.</li>
    <li>Wafer balances recomputed here: ${BALCHK.bad ? `<span class="bad">${BALCHK.bad} of ${BALCHK.units} do not close</span>` : `<span class="ok">${BALCHK.units} of ${BALCHK.units} close</span>`}.</li>
    <li>Flow streams against the balance: ${FLOWCHK.bad ? `<span class="bad">${FLOWCHK.bad} of ${FLOWCHK.n} unit totals differ</span>` : `<span class="ok">${FLOWCHK.n} of ${FLOWCHK.n} unit totals match</span>`}, agent and baseline (Flow diagram tab).</li>
    <li>Equipment values against <code>params.json</code>: ${PARCHK.bad.length ? `<span class="bad">${PARCHK.bad.length} differ</span>` : `<span class="ok">${PARCHK.n} of ${PARCHK.n} match</span>`}.</li>
    <li>Not checked: real hardware. The page runs no model of its own, so there is no second model to compare against.</li></ul>`;
  $('rep-lim').innerHTML = `<h3>Limits</h3><ul class="plain">
    <li>No real hardware: robot, chambers and sensors are simulated.</li>
    <li>The prompt was changed once after a test scenario, and the same ${esc(fmt(K.test_window.scenarios, 0))} scenarios were used to tune and to test.</li>
    <li>${NRUN} runs per scenario is a small sample. In the stuck-wafer scenarios ${STK.join(', ')} the standard deviation is ${esc(rangeTxt(Math.min(...sd), Math.max(...sd), 0))} wafers per hour.</li>
    <li>Operator time per pause (${esc(fmt(D.agent.t_operator_s, 0))} s) is an assumption. The model's answer time is not added to the simulated time here; with it the published run falls from 102.4 to 86.4 wafers per hour (worst case, results/v4/compare.md).</li>
    <li>The baseline is too simple. A stronger rule, tested later, finishes 23 of the 24 scenarios successfully at 106.3 wafers per hour, better than the agent shown here (results/v4/compare.md). The final agent, version 7, leaves faults to a planner in plain code and uses the model to read operator notes (results/v4/compare7.md).</li></ul><p class="note">Full list: docs/known-limits.md.</p>`;
  $('rep-wrong').innerHTML = `<h3>Where agent version 2 fails</h3><p>In one state (all chambers busy, t = 201 s) the model either picked a move that its own reason called not allowed, or gave no usable answer. This happened in 19 of 32 visits over 4 runs. The guardrail treats it as low confidence and pauses the tool. That is safe, but each pause costs the assumed operator time. Version 3 asks for the reason before the action and chose a safe move in that state.</p><p class="note">Source: docs/known-limits.md, results/repeats/.</p>`;
  REG.push({ label: 'Simulation', source: 'docs/known-limits.md, results/repeats/' });
  $('rep-links').innerHTML = `<h3>In the repository</h3><ul class="plain">
    <li><a href="agent.html">docs/agent.html</a>: replay of the final agent (version 7) and its opponents without AI, no login</li>
    <li>docs/project-intro.md, docs/known-limits.md, docs/ai-tools-used.md</li>
    <li>results/: results.csv, summary.csv, repeats/spread.md, showcase/*.json</li>
    <li>wafer_agent/: environment, guardrail, agent, harness; tools/showcase/: this page</li></ul>`;
  $('ab-model').textContent = `${D.agent.model || '–'}, effort ${D.agent.effort || '–'}`;
}

/* ---------- counts per label (after everything above is rendered) ---------- */
{
  const c = {}; for (const r of REG) c[r.label] = (c[r.label] || 0) + 1;
  const order = ['Simulation', 'Design', 'Derived', 'Estimate', 'Illustrative'];
  const keys = [...order.filter((k) => c[k]), ...Object.keys(c).filter((k) => !order.includes(k))];
  $('data-counts').innerHTML = keys.map((k) => `<div class="card kpi"><span>${esc(k)}</span><b>${c[k]}</b><i>values shown on this page</i></div>`).join('') + `<p class="note" style="grid-column:1/-1;margin:0">A value shown in two places counts twice.</p>`;
  $('data-lead').innerHTML = `Hover over or tap any number on this page to see its label and source. Simulation: from the recorded test runs. Design: from <code>cad/design.py</code> or <code>wafer_sim/data/params.json</code>, each with its own source. Derived: computed from those, with the formula in the source. Estimate: an assumption. The ${D.__est} assumptions are listed below, each with what would confirm it. Illustrative: the room around the tool, not a real place.`;
  $('foot').innerHTML = `Built ${esc(D.built)} by tools/showcase/build_showcase.py from the results files. 3D model: ${esc(fmt(D.triangles, 0))} triangles in ${Object.keys(D.mesh).length} meshes from cad/mesh/parts.json, not decimated. The drive parts inside their housing and the thin signal cables are left out. Drawn with WebGL, no outside libraries.`;
}

/* ---------- tabs and routing ---------- */
const TABS = [...document.querySelectorAll('#tabs button')].map((b) => b.dataset.tab);
function drawCharts() { drawWph(); drawGantt(); }
const roCharts = new ResizeObserver(() => drawCharts());
roCharts.observe($('ch-wph')); roCharts.observe($('gantt'));
function show(tab) {
  if (!TABS.includes(tab)) tab = 'overview';
  const prev = curTab; curTab = tab;
  document.querySelectorAll('#tabs button').forEach((b) => b.setAttribute('aria-selected', b.dataset.tab === tab));
  {
    /* on a phone the tab row scrolls sideways: keep the open tab in sight */
    const nv = $('tabs'), b = nv.querySelector(`button[data-tab="${tab}"]`), l = b.offsetLeft - nv.offsetLeft;
    if (l < nv.scrollLeft || l + b.offsetWidth > nv.scrollLeft + nv.clientWidth) nv.scrollLeft = Math.max(0, l - 16);
  }
  document.querySelectorAll('main > section').forEach((s) => s.classList.toggle('on', s.id === 'tab-' + tab));
  if (tab === 'walkthrough') { $('slot-walk').appendChild($('scene')); if (prev !== 'walkthrough') { setOpt('flows', false); if (curStep < 0) goStep(0, true); } }
  if (tab === 'overview') { $('slot-overview').appendChild($('scene')); if (prev === 'walkthrough') setOpt('flows', true); }
  if (tab === 'flow') drawPFD();
  requestAnimationFrame(drawCharts);
  dirty = true; kick();
}
$('tabs').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; location.hash = b.dataset.tab; });
{
  /* a tooltip needs a mouse: a click or tap on a sourced value, a bar segment or a chart bar shows the same text in a box */
  const box = document.createElement('div');
  box.className = 'srcbox'; box.setAttribute('role', 'status'); box.hidden = true;
  document.body.appendChild(box);
  const hide = () => { box.hidden = true; };
  document.addEventListener('click', (e) => {
    let txt = '';
    const h = e.target.closest('[data-src], .bar i[title]');
    if (h) txt = h.title;
    else if (e.target instanceof SVGElement && !e.target.closest('.gantt')) {
      /* the nearest SVG group or shape that carries a <title>, below the chart's own root */
      for (let n = e.target; n instanceof SVGElement && n.tagName !== 'svg'; n = n.parentElement) {
        const t = n.querySelector(':scope > title'); if (t) { txt = t.textContent; break; }
      }
    }
    if (!txt) { hide(); return; }
    box.textContent = txt; box.hidden = false;
    const w = box.offsetWidth, hh = box.offsetHeight;
    box.style.left = Math.max(8, Math.min(innerWidth - w - 8, e.clientX - w / 2)) + 'px';
    box.style.top = (e.clientY - hh - 12 < 8 ? e.clientY + 16 : e.clientY - hh - 12) + 'px';
  });
  addEventListener('scroll', hide, { passive: true });
  addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
}
function route() {
  /* ?route= is for the headless capture script: headless Chrome leaves the page top unpainted after a #fragment jump */
  const h = decodeURIComponent(location.hash.slice(1)) || new URLSearchParams(location.search).get('route') || '';
  let m;
  if ((m = /^walkthrough-step-(\d+)$/.exec(h))) { show('walkthrough'); goStep(+m[1] - 1, true); }
  else if ((m = /^overview-view-([a-z0-9-]+)$/.exec(h))) { show('overview'); setView(m[1], true); if (EQ[m[1].toUpperCase()]) select(m[1].toUpperCase(), false); }
  else show(h || 'overview');
  scrollTo(0, 0);
}
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
addEventListener('hashchange', route);
addEventListener('load', () => { if (location.hash) scrollTo(0, 0); });
buildChips(); legend(); drawPFD();
route();
updateTime();
setTimeout(() => {
  try { initGL(); } catch (err) { const l = $('loading'); if (l) l.textContent = 'The 3D view could not start: ' + err.message; }
  if (/^overview-view-/.test(location.hash.slice(1) || new URLSearchParams(location.search).get('route') || '')) route();
  dirty = true; kick();
  document.documentElement.dataset.stageTop = Math.round($('stage').getBoundingClientRect().top + scrollY);   /* read by capture_showcase.py */
  document.documentElement.dataset.ready = '1';
}, 20);
const hot = window.claude && window.claude.hot;
if (hot && hot.snapshot) hot.snapshot(() => ({ tab: curTab, t: T }));
const start = (d) => { if (!location.hash && !location.search && d && d.tab) { show(d.tab); if (isNum(d.t)) { T = d.t; updateTime(); } } };
if (hot && hot.ready) hot.ready(start); else start(hot && hot.data ? hot.data : {});
window.showcase = { show, goStep, setView, select, STEPS, VIEWS };
}
