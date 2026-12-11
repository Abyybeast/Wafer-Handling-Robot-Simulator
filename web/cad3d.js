/* WebGL view of the FreeCAD model (cad/mesh/parts.json, metres): orthographic MATLAB view(3) camera, flat
 * Lambert shading, transparent chamber walls, the robot posed from the simulation each frame, a MATLAB axes box
 * with grid on the floor and back walls, tick labels on a 2D overlay. No libraries. */
(function (root) {
  "use strict";
  const VS = `attribute vec3 p; attribute vec3 n; uniform mat4 M; uniform mat4 VP; uniform vec3 L; varying float s;
    void main(){ vec3 nw = normalize(mat3(M) * n); s = 0.5 + 0.5 * abs(dot(nw, L)); gl_Position = VP * M * vec4(p, 1.0); }`;
  const FS = `precision mediump float; uniform vec4 C; varying float s; void main(){ gl_FragColor = vec4(C.rgb * s, C.a); }`;
  const LVS = `attribute vec3 p; uniform mat4 VP; void main(){ gl_Position = VP * vec4(p, 1.0); }`;
  const LFS = `precision mediump float; uniform vec4 C; void main(){ gl_FragColor = C; }`;

  function hex(c, a) { const v = parseInt(c.slice(1), 16); return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255, a === undefined ? 1 : a]; }
  function mat(a) { return new Float32Array(a); }
  function mul(A, B) {                                     // column-major 4x4
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += A[k * 4 + r] * B[c * 4 + k]; o[c * 4 + r] = s; }
    return o;
  }
  function rz(a, tx, ty, tz) { const c = Math.cos(a), s = Math.sin(a); return mat([c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, tx || 0, ty || 0, tz || 0, 1]); }

  function create(canvas, overlay, data) {
    const gl = canvas.getContext("webgl", { antialias: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
    if (!gl) return null;
    const prog = link(gl, VS, FS), lprog = link(gl, LVS, LFS);
    const meshes = {};
    for (const [name, m] of Object.entries(data)) {
      if (name.startsWith("_")) continue;
      const v = m.v, f = m.f, n = f.length;
      const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3);
      for (let t = 0; t < n; t += 3) {
        const a = f[t] * 3, b = f[t + 1] * 3, c = f[t + 2] * 3;
        const ux = v[b] - v[a], uy = v[b + 1] - v[a + 1], uz = v[b + 2] - v[a + 2];
        const wx = v[c] - v[a], wy = v[c + 1] - v[a + 1], wz = v[c + 2] - v[a + 2];
        let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
        const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l;
        for (let k = 0; k < 3; k++) {
          const i = f[t + k] * 3, o = (t + k) * 3;
          pos[o] = v[i]; pos[o + 1] = v[i + 1]; pos[o + 2] = v[i + 2];
          nor[o] = nx; nor[o + 1] = ny; nor[o + 2] = nz;
        }
      }
      const pb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
      const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb); gl.bufferData(gl.ARRAY_BUFFER, nor, gl.STATIC_DRAW);
      meshes[name] = { pb, nb, count: n, color: m.color };
    }
    // MATLAB axes box: floor grid and two back walls, rebuilt when the camera changes side
    const G = 1.0, zTop = 0.6, step = 0.2, ZF = -0.9;   // ZF: shop floor, floor_z in cad/design.py (900 mm under the TC floor)
    const gridBuf = gl.createBuffer(), boxBuf = gl.createBuffer();
    const cam = root.View ? root.View.cam : { az: -37.5, el: 30, zoom: 1, panx: 0, pany: 0 };

    function draw(state) {
      const W = canvas.clientWidth, H = canvas.clientHeight, dpr = root.devicePixelRatio || 1;
      if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) { canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); }
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(1, 1, 1, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      const az = (cam.az * Math.PI) / 180, el = (cam.el * Math.PI) / 180;
      const R = [Math.cos(az), Math.sin(az), 0], U = [-Math.sin(az) * Math.sin(el), Math.cos(az) * Math.sin(el), Math.cos(el)];
      const Dv = [Math.sin(az) * Math.cos(el), -Math.cos(az) * Math.cos(el), Math.sin(el)];
      const half = 1.6 / cam.zoom, aspect = W / H;
      const sx = 1 / (half * Math.max(aspect, 1e-3)), sy = 1 / half, sz = 1 / 4;
      const px = cam.panx / (W / 2), py = -cam.pany / (H / 2) + 0.13 * sy;   // centres the box (floor ZF to zTop) at the default elevation
      // view: rows R, U, D ; ortho scale; depth toward the viewer
      const V = mat([R[0] * sx, U[0] * sy, -Dv[0] * sz, 0, R[1] * sx, U[1] * sy, -Dv[1] * sz, 0, R[2] * sx, U[2] * sy, -Dv[2] * sz, 0, px, py, 0, 1]);
      const proj = (q) => { const x = q[0] * R[0] + q[1] * R[1] + q[2] * R[2], y = q[0] * U[0] + q[1] * U[1] + q[2] * U[2]; return [W / 2 + (x * sx + px) * W / 2, H / 2 - (y * sy + py) * H / 2]; };
      // grid
      const backX = Dv[0] > 0 ? -G : G, backY = Dv[1] > 0 ? -G : G;
      const gl_lines = [];
      for (let v = -G; v <= G + 1e-9; v += step) {
        gl_lines.push(v, -G, ZF, v, G, ZF, -G, v, ZF, G, v, ZF);
        gl_lines.push(backX, v, ZF, backX, v, zTop, v, backY, ZF, v, backY, zTop);
      }
      for (let z = -0.8; z <= zTop + 1e-9; z += 0.2) gl_lines.push(backX, -G, z, backX, G, z, -G, backY, z, G, backY, z);
      lines(gl_lines, [0.9, 0.9, 0.9, 1], V);
      lines([-G, -G, ZF, G, -G, ZF, G, -G, ZF, G, G, ZF, G, G, ZF, -G, G, ZF, -G, G, ZF, -G, -G, ZF, backX, backY, ZF, backX, backY, zTop], [0.15, 0.15, 0.15, 1], V);
      // solids
      gl.useProgram(prog);
      gl.uniformMatrix4fv(gl.getUniformLocation(prog, "VP"), false, V);
      const Ln = [0.35, -0.5, 0.8], ll = Math.hypot(...Ln);
      gl.uniform3f(gl.getUniformLocation(prog, "L"), Ln[0] / ll, Ln[1] / ll, Ln[2] / ll);
      const opaque = [], glass = [];
      for (const it of state.items) (it.alpha < 1 ? glass : opaque).push(it);
      gl.disable(gl.BLEND); gl.depthMask(true);
      for (const it of opaque) solid(it);
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      for (const it of glass) solid(it);
      gl.depthMask(true); gl.disable(gl.BLEND);
      // overlay: title and tick labels
      if (overlay) {
        const ctx = overlay.getContext("2d");
        if (overlay.width !== Math.round(W * dpr) || overlay.height !== Math.round(H * dpr)) { overlay.width = Math.round(W * dpr); overlay.height = Math.round(H * dpr); }
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
        ctx.font = "10px Helvetica, Arial"; ctx.fillStyle = "#262626"; ctx.textAlign = "center"; ctx.textBaseline = "top";
        const fy = -backY, fx = -backX;
        for (let v = -G; v <= G + 1e-9; v += 0.4) {
          const a = proj([v, fy * 1.07, ZF]); ctx.fillText(String(Math.round(v * 1000)), a[0], a[1]);
          const b = proj([fx * 1.07, v, ZF]); ctx.fillText(String(Math.round(v * 1000)), b[0], b[1]);
        }
        for (let z = -0.8; z <= zTop + 1e-9; z += 0.2) { const c = proj([fx, backY, z]); ctx.textAlign = "right"; ctx.fillText(String(Math.round(z * 1000)), c[0] - 4, c[1] - 5); }
        ctx.textAlign = "center";
        const xl = proj([0, fy * 1.22, ZF]), yl = proj([fx * 1.24, 0, ZF]);
        ctx.fillText("x (mm)", xl[0], xl[1]); ctx.fillText("y (mm)", yl[0], yl[1]);
        ctx.font = "bold 10px Helvetica, Arial"; ctx.textAlign = "left";
        ctx.fillText(state.title || "", 8, 6);
        for (const lab of state.labels || []) { const p = proj(lab.p); ctx.textAlign = "center"; ctx.fillText(lab.text, p[0], p[1]); }
      }
    }
    function solid(it) {
      const m = meshes[it.mesh]; if (!m) return;
      gl.bindBuffer(gl.ARRAY_BUFFER, m.pb);
      const ap = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, m.nb);
      const an = gl.getAttribLocation(prog, "n"); gl.enableVertexAttribArray(an); gl.vertexAttribPointer(an, 3, gl.FLOAT, false, 0, 0);
      gl.uniformMatrix4fv(gl.getUniformLocation(prog, "M"), false, it.M || mat([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]));
      const c = hex(it.color || m.color, it.alpha);
      gl.uniform4f(gl.getUniformLocation(prog, "C"), c[0], c[1], c[2], c[3]);
      gl.drawArrays(gl.TRIANGLES, 0, m.count);
    }
    function lines(arr, col, V) {
      gl.useProgram(lprog);
      gl.bindBuffer(gl.ARRAY_BUFFER, gridBuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.DYNAMIC_DRAW);
      const ap = gl.getAttribLocation(lprog, "p"); gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 3, gl.FLOAT, false, 0, 0);
      gl.uniformMatrix4fv(gl.getUniformLocation(lprog, "VP"), false, V);
      gl.uniform4f(gl.getUniformLocation(lprog, "C"), col[0], col[1], col[2], col[3]);
      gl.drawArrays(gl.LINES, 0, arr.length / 3);
      void boxBuf;
    }
    return { draw, meshes };
  }

  function link(gl, vs, fs) {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    return p;
  }

  /** Scene items for a View.scene state: chambers (static), robot parts posed, wafers. */
  function items(st, meta) {
    const P = st.P, out = [];
    out.push({ mesh: "transfer_chamber", alpha: 0.2 }, { mesh: "slit_valve", alpha: 0.45 }, { mesh: "pm_body", alpha: 0.13 },
      { mesh: "pm_chuck" }, { mesh: "pm_pins" }, { mesh: "ll_body", alpha: 0.13 }, { mesh: "ll_cassette" }, { mesh: "drive", alpha: 0.35 }, { mesh: "hub" },
      { mesh: "bellows" }, { mesh: "support" }, { mesh: "pumps" }, { mesh: "gas" }, { mesh: "efem", alpha: 0.18 }, { mesh: "cables" }, { mesh: "sig_cables" });
    const zoff = (b) => st.pose.z[b] || 0;
    // drive internals below the floor (arm A drive): Z carriage lifts, theta-1 / theta-2 shafts turn with their links
    if (meta.subs && st.arms.length) {
      const a0 = st.arms[0];
      out.push({ mesh: "drive_z", M: rz(0, 0, 0, zoff(0)) }, { mesh: "theta1", M: rz(a0.th[0], 0, 0, zoff(0)) },
        { mesh: "theta2", M: rz(a0.th[0] + a0.th[1], 0, 0, zoff(0)) });
    }
    st.arms.forEach((a, b) => {
      const col = b === 0 ? null : "#e8a07a";
      out.push({ mesh: "upper_arm", M: rz(a.th[0], 0, 0, zoff(b) - 0.03 * b), color: col || "#0072BD" });
      out.push({ mesh: "forearm", M: rz(a.th[0] + a.th[1], a.elbow[0], a.elbow[1], zoff(b) - 0.03 * b), color: col || "#4DA3DB" });
      for (const k of ["wrist", "blade", "pads"]) out.push({ mesh: k, M: rz(a.dir, a.wristPt[0], a.wristPt[1], zoff(b)) });
    });
    // parts of another material in a group (screws, bearings, glass) follow the group's transform, in their own colour
    const subs = meta.subs || {};
    for (const it of out.slice()) for (const k of subs[it.mesh] || []) out.push({ mesh: k, M: it.M, alpha: it.alpha });
    const zt = meta.z_tp_m;
    for (const w of st.wafers) {
      let z = w.loc[0] === "PM" ? 0.070 : w.loc[0] === "LL" ? meta.ll_slot_z_m[w.loc[2] % 25] : zt + (w.z - 0.2);
      if (w.loc[0] === "blade") z = zt + (st.pose.z[w.loc[1]] || 0);
      out.push({ mesh: "wafer", M: rz(0, w.x, w.y, z), color: w.color });
    }
    return out;
  }

  root.Cad3D = { create, items, rz };
})(typeof self !== "undefined" ? self : globalThis);
