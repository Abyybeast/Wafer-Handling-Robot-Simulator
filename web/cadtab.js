/* CAD & FE tab: the FreeCAD assembly in WebGL, the design table with sources, interference and clearance checks,
 * FE results (CalculiX), joint torques from the CAD inertias, the drive and board studies and the ISO drawings with their measured
 * acceptance. All data is written into the page at build time (window.CAD_DATA). */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const el = window.el;
  const f = (v, d) => (Number.isFinite(v) ? v.toFixed(d === undefined ? 2 : d) : "-");
  let viewer = null, built = false;

  function tbl(head, rows, num) {
    const t = el("table", { class: "tbl" }, el("tr", {}, ...head.map((h) => el("th", {}, h))));
    for (const r of rows) t.append(el("tr", {}, ...r.map((c, i) => { const td = el("td", { class: num && num.includes(i) ? "num" : "" }); td.textContent = c; return td; })));
    return t;
  }

  function poseItems() {
    const C = window.CAD_DATA, meta = C.mesh._meta;
    const P = window.ParamStore.load();
    // robot reaching into PM2 (90 deg), wafer on the blade at Z high; a wafer in each load lock slot 13
    const r = P.r_st, dir = Math.PI / 2, rw = r - P.d_w;
    const th = window.WaferSim.ikPolar(rw, dir, P.L1, P.L2, 1);
    const st = { P, pose: { z: [0.010] }, arms: [{ dir, th, elbow: [P.L1 * Math.cos(th[0]), P.L1 * Math.sin(th[0])], wristPt: [0, rw] }],
      wafers: [{ loc: ["blade", 0], x: 0, y: r, z: 0, color: "#6b7a99" }] };
    for (const s of P.stations) if (s.kind === "LL") st.wafers.push({ loc: ["LL", 0, 12], x: P.r_st * Math.cos(s.angle), y: P.r_st * Math.sin(s.angle), z: 0, color: "#6b7a99" });
    return { items: window.Cad3D.items(st, meta), title: "FreeCAD assembly (cad/WaferRobotCell.FCStd), robot reaching into PM2",
      labels: P.stations.map((s) => ({ p: [1.0 * Math.cos(s.angle), 1.0 * Math.sin(s.angle), 0.45], text: s.name })) };
  }

  function build() {
    if (built) return;
    built = true;
    const C = window.CAD_DATA;
    if (!C) { $("#cad-info").textContent = "CAD data not included in this build."; return; }
    viewer = window.Cad3D.create($("#cad-gl"), $("#cad-ov"), C.mesh);
    if (viewer) window.View.attach3d($("#cad-ov"), () => redraw());
    else $("#cad-info").append(el("p", { class: "note" }, "WebGL is not available in this browser; the tables below still apply."));
    for (const b of document.querySelectorAll("#cad-bar button")) b.onclick = () => { window.View.setView(b.dataset.v); redraw(); };
    const box = $("#cad-info"); box.innerHTML = "";
    const D = C.design, M = C.mass, K = C.checks.summary, F = C.fe, T = C.torques;
    box.append(el("h3", {}, "1. Design table (cad/design.py): every dimension with its source"));
    box.append(tbl(["Group", "Key", "Value", "Unit", "Source"], D.map((r) => [r.group, r.key, String(r.value), r.unit, r.source])));
    box.append(el("h3", {}, "2. Parts from the CAD: material, mass and inertia"));
    const parts = ["upper_arm", "forearm", "wrist", "blade", "pads", "wafer", "hub", "drive", "transfer_chamber", "slit_valve", "pm_body", "pm_chuck", "ll_body", "ll_cassette", "support", "pumps"];
    box.append(tbl(["Part", "Material", "Volume (cm3)", "Mass (kg)", "Izz about CoM (kg m2)"], parts.filter((k) => M[k]).map((k) => [k, M[k].material, f(M[k].volume_cm3, 1), f(M[k].mass_kg, 4), M[k].inertia_com_kg_m2[2][2].toExponential(3)]), [2, 3, 4]));
    box.append(el("h3", {}, "3. Interference and clearance over the working poses (FreeCAD booleans)"));
    const sc = K.slit_and_pin_clearance;
    box.append(tbl(["Check", "Result"], [
      ["Robot poses checked (rotation at r_ret every 10 deg, Z low/high; extension into all 5 stations every 40 mm, with and without wafer)", String(K.poses_checked)],
      ["Poses with interference", String(K.poses_with_interference) + " (max " + f(K.max_interference_mm3, 3) + " mm3)"],
      ["Clearance to the TC wall while rotating retracted", f(K.rotation_clearance_to_tc_wall_mm, 1) + " mm"],
      ["Forearm to slit valve at full extension", f(Math.min(...Object.values(sc).map((x) => x.forearm_to_valve_mm)), 1) + " mm"],
      ["Blade to lift pins at full extension (PMs)", f(Math.min(...Object.values(sc).filter((x) => x.blade_to_pins_mm !== null).map((x) => x.blade_to_pins_mm)), 1) + " mm"],
      ["Elbow angle over the stroke (wrist " + f(K.l_derivation.r_w_min, 0) + "-" + f(K.l_derivation.r_w_max, 0) + " mm)", f(K.l_derivation.theta2_folded_deg, 1) + " deg folded, " + f(K.l_derivation.theta2_stretched_deg, 1) + " deg stretched"],
      ["Wrist, clamp screws to the chamber throat at Z high", f(Math.min(...Object.values(sc).map((x) => x.wrist_group_to_chamber_mm)), 1) + " mm"],
      ["Load lock: blade to the wafer below / carried wafer to the wafer above (10 mm pitch)", f(sc["LL-A"].blade_to_wafer_below_mm, 2) + " / " + f(sc["LL-A"].carried_wafer_to_wafer_above_mm, 2) + " mm"],
      ["Load lock: forearm end to the wafers below", f(sc["LL-A"].forearm_to_wafer_below_mm, 1) + " mm"],
      ["Assembly fit at the default pose (" + C.checks.assembly_fit.pairs_tested + " touching pairs)", C.checks.assembly_fit.interference.length + " interferences, " + C.checks.assembly_fit.thread_engagement + " thread engagements (expected)"],
      ["Parts in the model", K.parts + " (robot " + K.robot_parts + "), all solids valid"],
    ]));
    box.append(el("h3", {}, "4. Finite elements (" + F.mesher + ", " + F.solver + ", " + F.element + ")"));
    const V = F.verification;
    box.append(el("p", {}, "Verification: " + V.case + ". Euler-Bernoulli tip deflection " + f(V.tip_analytic_mm, 4) + " mm, f1 " + f(V.f1_analytic_hz, 2) + " Hz."));
    box.append(tbl(["Mesh (mm)", "Nodes", "Tip (mm)", "Error (%)", "f1 (Hz)", "Error (%)"], V.meshes.map((m) => [f(m.size_mm, 1), String(m.nodes), f(m.tip_mm, 4), f(m.tip_err_pct, 2), f(m.f1_hz, 2), f(m.f1_err_pct, 2)]), [1, 2, 3, 4, 5]));
    box.append(tbl(["Blade, mesh (mm)", "Nodes", "LC1 gravity: sag (mm)", "LC2 + 2.44 m/s2 radial: sag (mm)", "LC3 + 0.5 m/s2 Z: sag (mm)", "Max principal stress, LC3 (MPa)"],
      F.blade_static.map((r) => [f(r.size_mm, 1), String(r.nodes), f(r["LC1 gravity"].tip_sag_mm, 4), f(r["LC2 gravity + radial a"].tip_sag_mm, 4), f(r["LC3 gravity + Z a"].tip_sag_mm, 4), f(r["LC3 gravity + Z a"].max_principal_MPa, 1)]), [1, 2, 3, 4, 5]));
    const bs = F.blade_static, smax = bs[bs.length - 1]["LC3 gravity + Z a"].max_principal_MPa;
    box.append(el("p", { class: "note" }, "Peak stress sits at the clamp edge, where a fixed boundary gives a stress singularity, so it grows with mesh refinement; the finest value is " + f(100 * smax / 379, 1) + " % of the 379 MPa flexural strength. Sag converges with refinement."));
    box.append(tbl(["Modes", "Mesh (mm)", "f1..f6 (Hz)", "Direction of mode 1"], F.blade_modes.map((r) => ["blade + wafer", f(r.size_mm, 1), r.freq_hz.map((x) => f(x, 1)).join(", "), r.dominant_direction[0]])
      .concat(F.arm_modes.map((r) => ["arm extended, joints rigid", f(r.size_mm, 1), r.freq_hz.map((x) => f(x, 1)).join(", "), r.dominant_direction[0]]))));
    for (const img of C.images.fe) box.append(el("img", { src: img, style: "max-width:100%;border:1px solid #ddd;margin:6px 0" }));
    box.append(el("h3", {}, "5. Joint torques from the CAD inertias (default recipe, loaded moves)"));
    box.append(tbl(["Move", "Time (s)", "Peak shoulder (N m)", "Peak elbow (N m)", "RMS shoulder (N m)", "RMS elbow (N m)", "Peak shoulder speed (rad/s)", "Peak elbow speed (rad/s)"],
      T.rows.map((r) => [r.move, f(r.T, 3), f(r.peak[0], 3), f(r.peak[1], 3), f(r.rms[0], 3), f(r.rms[1], 3), f(r.speed[0], 2), f(r.speed[1], 2)]), [1, 2, 3, 4, 5, 6, 7]));
    box.append(el("p", { class: "note" }, "Link inertia only: bearing and belt friction, motor and coupling inertia and joint compliance are not in the CAD and are left out. Payload (wrist, blade, pads, wafer) " + f(T.payload_kg, 3) + " kg."));
    box.append(el("h3", {}, "6. Drawings (2D CAD from the 3D model, checked by measurement on the delivered DXF)"));
    box.append(tbl(["Sheet", "Title", "Scale", "Requirements measured", "Critique errors / warnings", "Overlaps", "Files"], C.drawings.map((d) => [d.id, d.title, d.scale, d.pass + " / " + d.required + " pass", d.errors + " / " + d.warnings, d.overlaps === null ? "-" : String(d.overlaps), "cad/drawings/" + d.id + "/"])));
    box.append(el("p", { class: "note" }, "ISO 128 lines (0.5 / 0.25, ISO 128-20 patterns), ISO 129-1 dimensions, ISO 128-50 hatching, ISO 5457 frame, ISO 7200 title block, ISO 7573 parts list, ISO 6433 balloons, ISO 1101 / 5459 GD&T, ISO 21920-1 surface texture, ISO 6410 threads, ISO 8826-1 bearings, ISO 3098 lettering. The remaining critique warnings flag sub-millimetre features (0.2 mm bands, 0.5 mm pulley lips) as possible untrimmed corners and the enlarged detail views dimensioned at true size (DIMLFAC)."));
    box.append(el("p", { class: "note" }, "Sheets shown in blueprint style (white on Prussian blue); the DXF and PDF files are standard black on white."));
    for (const d of C.drawings) if (d.img) box.append(el("img", { src: d.img, alt: d.id, style: "max-width:100%;border:1px solid #ccc;margin:6px 0" }));
    if (C.drive) {
      const D = C.drive, z = D.z;
      box.append(el("h3", {}, "7. Drive unit: motor currents and Z axis (WRH-006)"));
      box.append(tbl(["Move", "Time (s)", "Peak torque m1 / m2 (N m)", "Peak current m1 / m2 (A)", "RMS current m1 / m2 (A)"],
        D.rows.map((r) => [r.move, f(r.T, 3), f(r.peak_Nm[0], 2) + " / " + f(r.peak_Nm[1], 2), f(r.peak_A[0], 2) + " / " + f(r.peak_A[1], 2), f(r.rms_A[0], 2) + " / " + f(r.rms_A[1], 2)]), [1, 2, 3, 4]));
      box.append(el("p", { class: "note" }, "Motor 1 KBM-35X01-A (Kt " + D.data.kt[0] + " N m/A, Ic " + D.data.ic[0] + " A), motor 2 KBM-25X01-A (Kt " + D.data.kt[1] + " N m/A, Ic " + D.data.ic[1] + " A); board limit " + D.data.board_peak_A + " A per phase. Rotor and shaft inertia " + f(D.J_kgm2[0] * 1e3, 2) + " / " + f(D.J_kgm2[1] * 1e3, 2) + " g m2 from the CAD; seal drag " + D.data.seal_Nm + " N m per seal."));
      box.append(tbl(["Z case", "Screw force (N, + down)", "Screw torque (N m)"], Object.entries(z.cases).map(([k, v]) => [k, f(v.F_N, 0), f(v.T_Nm, 3)]), [1, 2]));
      box.append(el("p", { class: "note" }, "Moving mass " + f(z.mass_kg, 2) + " kg; bellows vacuum load " + D.data.vacuum_N + " N up; stepper holding torque " + z.stepper_hold_Nm + " N m, brake " + z.brake_Nm + " N m; ball screw lead 5 mm, efficiency 0.9 (estimate)."));
    }
    if (C.elec) {
      const E = C.elec;
      box.append(el("h3", {}, "8. Axis controller board WRH-E01"));
      box.append(el("p", {}, (E.board.layers || 6) + " layers, " + E.board.w + " x " + E.board.h + " mm, " + E.board.parts + " parts. Routing (own grid router for the power copper, Freerouting 1.9.0 for the signals): " + (E.route ? E.route.tracks + " track segments, " + E.route.vias + " vias, " + E.route.failed + " connections open" : "-") + ". KiCad DRC: " + (E.drc ? E.drc.violations + " violations, " + E.drc.unconnected + " unconnected pads" : "not run") + ". Schematic: " + (E.sch ? E.sch.words + " texts, " + E.sch.findings.length + " overlapping" : "-") + "."));
      if (E.img) box.append(el("img", { src: E.img, alt: "schematic", style: "max-width:100%;border:1px solid #ccc;margin:6px 0" }));
      const cap = ["Top copper (F.Cu) with the outer GND pour", "Bottom copper (B.Cu) with the outer GND pour", "Inner layer In2: signal tracks", "Inner layer In3: signal tracks", "Inner layer In4: +24 V plane and signal tracks"];
      (E.pcb || []).forEach((src, i) => {
        box.append(el("p", { class: "note" }, cap[i] || ""));
        box.append(el("img", { src, alt: cap[i] || "board", style: "max-width:100%;border:1px solid #ccc;margin:2px 0 8px" }));
      });
    }
    redraw();
  }

  function redraw() {
    if (!viewer || !document.querySelector("#p-cad.on")) return;
    viewer.draw(poseItems());
  }

  window.CadTab = { build, redraw };
  window.addEventListener("resize", redraw);
})();
