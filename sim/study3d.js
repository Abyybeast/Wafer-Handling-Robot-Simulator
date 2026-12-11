/* 3D study tab (provisional): the FreeCAD assembly view and the CalculiX results of the CAD & FE tab stay as they are.
 * Added here: an in-page Euler-Bernoulli beam for the FE verification case (cantilever blade blank), so the reader can
 * change the section or the load and see the closed-form answer next to the three CalculiX meshes.
 *   tip = F L^3 / (3 E I),  I = b h^3 / 12,  f1 = (1.8751^2 / 2 pi) sqrt(E I / (rho b h L^4))   (SI) */
(function () {
  "use strict";
  const el = window.el, M = window.LAB.alumina;
  const f = (v, d) => (Number.isFinite(v) ? v.toFixed(d === undefined ? 2 : d) : "-");
  const ROWS = [
    { key: "L", label: "Length", unit: "mm", value: 200, rec: [100, 300], phys: [1, 2000], step: 1, source: "study: CalculiX verification case (cad/fe/results.json)" },
    { key: "b", label: "Width", unit: "mm", value: 31, rec: [10, 60], phys: [0.1, 500], step: 0.5, source: "study: CalculiX verification case (cad/fe/results.json)" },
    { key: "h", label: "Thickness", unit: "mm", value: 2.5, rec: [1, 5], phys: [0.05, 100], step: 0.05, source: "study: CalculiX verification case (cad/fe/results.json)" },
    { key: "F", label: "Tip load", unit: "N", value: 1, rec: [0.1, 5], phys: [0, 1000], step: 0.05, source: "study: CalculiX verification case (cad/fe/results.json)" },
    { key: "E", label: "Young's modulus", unit: "GPa", value: M.E / 1e9, rec: [300, 400], phys: [1, 1200], step: 1, source: M.source },
    { key: "rho", label: "Density", unit: "kg/m³", value: M.rho, rec: [3700, 4000], phys: [100, 25000], step: 10, source: M.source },
  ];
  const v = Object.fromEntries(ROWS.map((r) => [r.key, r.value]));
  let out, cvs;
  function beam(p) {
    const L = p.L * 1e-3, b = p.b * 1e-3, h = p.h * 1e-3, E = p.E * 1e9, I = (b * h * h * h) / 12;
    return { tip_mm: ((p.F * L * L * L) / (3 * E * I)) * 1e3, f1: ((1.8751 * 1.8751) / (2 * Math.PI)) * Math.sqrt((E * I) / (p.rho * b * h * L * L * L * L)),
      sigma_MPa: ((p.F * L * (h / 2)) / I) / 1e6 };
  }
  function update() {
    const r = beam(v), V = window.CAD_DATA.fe.verification, same = ROWS.every((q) => v[q.key] === q.value);
    const t = el("table", { class: "tbl" }, el("tr", {}, ...["Result", "Beam theory, in page", "CalculiX, finest mesh (" + V.meshes[V.meshes.length - 1].size_mm + " mm)", "Difference"].map((c) => el("th", {}, c))));
    const m = V.meshes[V.meshes.length - 1];
    const add = (name, a, b, d) => t.append(el("tr", {}, el("td", {}, name), el("td", { class: "num" }, a), el("td", { class: "num" }, b), el("td", { class: "num" }, d)));
    add("Tip deflection", f(r.tip_mm, 4) + " mm", same ? f(m.tip_mm, 4) + " mm" : "-", same ? f((m.tip_mm / r.tip_mm - 1) * 100, 2) + " %" : "-");
    add("First bending mode", f(r.f1, 2) + " Hz", same ? f(m.f1_hz, 2) + " Hz" : "-", same ? f((m.f1_hz / r.f1 - 1) * 100, 2) + " %" : "-");
    add("Root bending stress", f(r.sigma_MPa, 2) + " MPa", "-", "-");
    out.replaceChildren(t, el("p", { class: "note" }, same ? "At the case's own inputs the page reproduces the analytic values stored with the FE run (" + f(V.tip_analytic_mm, 4) + " mm, " + f(V.f1_analytic_hz, 2) + " Hz)."
      : "Inputs differ from the FE case, so the CalculiX column is empty: rerun cad/fe/fe.py for an FE answer. The beam column is a cross-check, not the FE result."));
    if (cvs.clientWidth) {
      const xs = Array.from({ length: 41 }, (_, i) => (v.L * i) / 40), L = v.L;
      window.Plot.figure(cvs, [{ title: "Deflected shape, tip load " + v.F + " N (still: static case)", xlabel: "x (mm)", ylabel: "deflection (mm)",
        series: [{ name: "beam theory", x: xs, y: xs.map((x) => -r.tip_mm * ((3 * L * x * x - x * x * x) / (2 * L * L * L))) }] }]);
    }
  }
  function row(r) {
    const box = el("input", { type: "text", inputmode: "decimal" }), sl = el("input", { type: "range", min: r.rec[0], max: r.rec[1], step: r.step }), why = el("div", { class: "why" }), w = el("div", { class: "prow" });
    const apply = (x) => {
      if (!Number.isFinite(x)) { box.value = v[r.key]; return; }
      w.classList.remove("amber", "red"); why.textContent = "";
      if (x < r.phys[0] || x > r.phys[1]) { x = Math.max(r.phys[0], Math.min(r.phys[1], x)); w.classList.add("red"); why.textContent = "clamped to the physical limit " + x + " " + r.unit; }
      else if (x < r.rec[0] || x > r.rec[1]) { w.classList.add("amber"); why.textContent = r.label + " " + x + " " + r.unit + " is outside the recommended " + r.rec[0] + " to " + r.rec[1]; }
      if (x < +sl.min) sl.min = x; if (x > +sl.max) sl.max = x;
      v[r.key] = x; box.value = x; sl.value = x; update();
    };
    box.addEventListener("change", () => apply(parseFloat(box.value))); sl.addEventListener("input", () => apply(parseFloat(sl.value)));
    w.append(el("div", { class: "ptop" }, el("label", { title: r.source }, r.label), box, el("span", { class: "unit" }, r.unit), el("button", { class: "rst", title: "reset", onclick: () => apply(r.value) }, "↺")),
      el("div", { class: "pbot" }, el("span", { class: "lim" }, r.rec[0]), sl, el("span", { class: "lim" }, r.rec[1]), el("span", { class: "src", title: r.source }, r.source)), why);
    box.value = r.value; sl.value = r.value;
    return w;
  }
  function build() {
    document.querySelector('#tabs button[data-tab="p-cad"]').addEventListener("click", () => setTimeout(() => {
      const info = document.getElementById("cad-info");
      if (!document.getElementById("lab-beam")) {
        out = el("div", {}); cvs = el("canvas", {});
        info.prepend(el("div", { id: "lab-beam" }, el("h3", {}, "Beam cross-check of the FE verification case (in page, editable)"),
          el("div", { class: "lab-beam-grid" }, el("div", {}, ...ROWS.map(row)), el("div", {}, out, el("div", { class: "box lab-beam-plot" }, cvs)))));
      }
      update();
    }, 80));
  }
  window.LabStudy3D = { build, beam };
})();
