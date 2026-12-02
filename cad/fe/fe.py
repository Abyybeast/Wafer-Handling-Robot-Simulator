"""Finite-element studies on the FreeCAD parts: gmsh (second-order tetrahedra) + CalculiX.

Usage: python cad/fe/fe.py            (needs /opt/freecad/bin/gmsh and /opt/freecad/bin/ccx, or GMSH / CCX env vars)
Units inside the solver: mm, N, tonne, s, MPa (frequencies in Hz).

Studies
  0. verification: alumina cantilever 200 x 31 x 2.5 mm, tip load and first mode vs Euler-Bernoulli
  1. end-effector blade, clamped between the wrist flange and the clamp bar (48 x 56 mm): wafer on three pads
       LC1 gravity; LC2 gravity + peak radial acceleration of a loaded rotation; LC3 gravity + Z acceleration
       -> sag at the tine tips, max principal stress vs alumina flexural strength, mesh refinement
  2. blade with the wafer as three point masses: first six modes
  3. arm at full extension (upper arm + forearm + wrist + blade fused, joints rigid, shoulder fixed): first modes
Writes cad/fe/results.json and cad/fe/field_*.json (surface triangles with nodal values for the web page).
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CAD = HERE.parent
sys.path.insert(0, str(CAD))
import design  # noqa: E402

GMSH = os.environ.get("GMSH", "/opt/freecad/bin/gmsh")
CCX = os.environ.get("CCX", "/opt/freecad/bin/ccx")
WORK = HERE / "work"
WORK.mkdir(exist_ok=True)
D, MAT = design.D, design.MATERIALS
G = 9806.65                                   # mm/s^2
M_WAFER = 0.127560 * 1e-3                     # tonne (from params: rho pi R^2 t = 0.12756 kg)


def mat_card(name, key):
    m = MAT[key]
    return f"*MATERIAL, NAME={name}\n*ELASTIC\n{m['E'] / 1e6:.6g}, {m['nu']}\n*DENSITY\n{m['rho'] * 1e-12:.6g}\n"


# ------------------------------------------------------------------------------------------------ meshing
def mesh(step: Path, size: float, tag: str, extra_geo: str = "", straight: bool = False, alg2d: int = 6) -> Path:
    """C3D10 mesh. straight=True puts the mid-side nodes on straight edges: a curved quadratic tet on a small
    feature of the detailed arm can fold over (non-positive Jacobian); a straight-sided one is valid whenever
    its linear tet is, at the cost of faceting curved faces at the element size."""
    geo = WORK / f"{tag}.geo"
    inp = WORK / f"{tag}_mesh.inp"
    geo.write_text(f"""SetFactory("OpenCASCADE");
Merge "{step}";
{extra_geo}
Coherence;
Mesh.CharacteristicLengthMax = {size};
Mesh.CharacteristicLengthMin = {size / 3};
Mesh.ElementOrder = 2;
Mesh.SecondOrderLinear = {1 if straight else 0};
Mesh.Algorithm = {alg2d};
Mesh.Optimize = 1;
Mesh.HighOrderOptimize = 0;
Physical Volume("SOLID") = Volume{{:}};
Mesh.SaveAll = 0;
""")
    subprocess.run([GMSH, str(geo), "-3", "-format", "inp", "-o", str(inp), "-v", "1"], check=True, capture_output=True, timeout=3600)
    return inp


def read_inp(path: Path):
    nodes, elems = {}, []
    sec = None
    for line in path.read_text().splitlines():
        if line.startswith("*"):
            l = line.upper()
            sec = "N" if l.startswith("*NODE") else "E" if (l.startswith("*ELEMENT") and "C3D10" in l) else None
            continue
        if not line.strip():
            continue
        p = [x for x in line.replace(",", " ").split()]
        if sec == "N":
            nodes[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
        elif sec == "E":
            elems.append([int(x) for x in p[1:11]])
    ids = np.array(sorted(nodes))
    xyz = np.array([nodes[i] for i in ids])
    return ids, xyz, np.array(elems)


def write_mesh(path: Path, ids, xyz, elems):
    with open(path, "w") as f:
        f.write("*NODE, NSET=NALL\n")
        for i, (x, y, z) in zip(ids, xyz):
            f.write(f"{i}, {x:.6f}, {y:.6f}, {z:.6f}\n")
        f.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
        for k, e in enumerate(elems, start=1):
            f.write(f"{k}, " + ", ".join(str(n) for n in e) + "\n")


def nset(name, ids):
    s = f"*NSET, NSET={name}\n"
    ids = list(ids)
    for k in range(0, len(ids), 12):
        s += ", ".join(str(i) for i in ids[k:k + 12]) + ",\n"
    return s


def run_ccx(tag: str, text: str):
    p = WORK / f"{tag}.inp"
    p.write_text(text)
    t0 = time.time()
    env = dict(os.environ, OMP_NUM_THREADS=str(os.cpu_count() or 4), CCX_NPROC_EQUATION_SOLVER=str(os.cpu_count() or 4))
    r = subprocess.run([CCX, "-i", tag], cwd=WORK, capture_output=True, text=True, timeout=7200, env=env)
    if r.returncode != 0 or "ERROR" in r.stdout:
        raise RuntimeError(r.stdout[-3000:])
    return time.time() - t0


def read_frd(tag: str):
    """Nodal DISP and STRESS blocks from the .frd file, per step (list of dicts)."""
    steps, cur, block = [], None, None
    with open(WORK / f"{tag}.frd") as f:
        for line in f:
            if line.startswith(" -4"):
                block = line.split()[1]
                if cur is None or block in cur:               # a repeated block name starts the next step
                    cur = {}
                    steps.append(cur)
                cur[block] = {}
            elif line.startswith(" -1") and block:
                node = int(line[3:13])
                vals = [float(line[13 + 12 * i:25 + 12 * i]) for i in range((len(line.rstrip()) - 13) // 12)]
                cur[block][node] = vals
            elif line.startswith(" -3"):
                block = None
    return steps


def read_freqs(tag: str):
    out, on = [], False
    for line in (WORK / f"{tag}.dat").read_text().splitlines():
        if "E I G E N V A L U E   O U T P U T" in line:
            on = True
            continue
        if on:
            p = line.split()
            if len(p) == 5 and p[0].isdigit():
                out.append(float(p[3]))
            elif out and not p:
                break
    return out


def principal_max(s):
    sxx, syy, szz, sxy, syz, szx = s[:6]
    T = np.array([[sxx, sxy, szx], [sxy, syy, syz], [szx, syz, szz]])
    return float(np.max(np.linalg.eigvalsh(T)))


def boundary_tris(elems):
    """Outer surface triangles (corner nodes) of a C3D10 mesh: faces that belong to one element only."""
    faces = {}
    for e in elems:
        c = e[:4]
        for f in ((c[0], c[1], c[2]), (c[0], c[1], c[3]), (c[1], c[2], c[3]), (c[0], c[2], c[3])):
            k = tuple(sorted(f))
            faces[k] = None if k in faces else f
    return [f for f in faces.values() if f is not None]


def export_field(name, ids, xyz, elems, values, label, unit, deform=None, scale=1.0, max_tri=10 ** 7, normalise=False):
    """Surface triangles with nodal values. normalise=True (mode shapes): displacement scaled so its largest
    magnitude is `scale` mm, values divided by their maximum."""
    if normalise and deform:
        umax = max(math.sqrt(sum(c * c for c in u[:3])) for u in deform.values()) or 1.0
        deform = {n: [c / umax for c in u[:3]] for n, u in deform.items()}
        vmax = max(abs(v) for v in values.values()) or 1.0
        values = {n: v / vmax for n, v in values.items()}
    tris = boundary_tris(elems)
    if len(tris) > max_tri:
        tris = tris[:: math.ceil(len(tris) / max_tri)]
    used = sorted({n for t in tris for n in t})
    idx = {n: i for i, n in enumerate(used)}
    pos = {n: k for k, n in enumerate(ids)}
    P = np.array([xyz[pos[n]] for n in used])
    if deform is not None:
        P = P + scale * np.array([deform.get(n, [0, 0, 0])[:3] for n in used])
    vals = [float(values.get(n, 0.0)) for n in used]
    out = {"label": label, "unit": unit, "v": np.round(P * 1e-3, 6).ravel().tolist(), "f": [idx[n] for t in tris for n in t],
           "val": [round(v, 6) for v in vals], "min": min(vals), "max": max(vals), "deform_scale": scale}
    (HERE / f"field_{name}.json").write_text(json.dumps(out, separators=(",", ":")))


# ------------------------------------------------------------------------------------------------ studies
R = {"solver": "CalculiX " + subprocess.run([CCX, "-v"], capture_output=True, text=True).stdout.strip().split()[-1],
     "mesher": "gmsh " + subprocess.run([GMSH, "--version"], capture_output=True, text=True).stderr.strip().splitlines()[-1]
     if subprocess.run([GMSH, "--version"], capture_output=True, text=True).stderr.strip() else "gmsh",
     "element": "C3D10 (10-node quadratic tetrahedron)"}


def verification():
    """Alumina cantilever L = 200, b = 31, h = 2.5 mm: tip deflection P L^3 / 3EI and f1 = 1.875^2/(2 pi) sqrt(EI / rho A L^4)."""
    import textwrap
    L, b, h, P = 200.0, 31.0, 2.5, 1.0
    step = WORK / "beam.step"
    (WORK / "beam_make.geo").write_text(textwrap.dedent(f"""SetFactory("OpenCASCADE");
Box(1) = {{0, 0, 0, {L}, {b}, {h}}};
Save "{step}";
"""))
    subprocess.run([GMSH, str(WORK / "beam_make.geo"), "-0", "-o", str(step), "-v", "1"], check=True, capture_output=True)
    E, rho = MAT["Alumina-99.5"]["E"] / 1e6, MAT["Alumina-99.5"]["rho"] * 1e-12
    I = b * h ** 3 / 12
    d_an = P * L ** 3 / (3 * E * I)
    f_an = 1.875104 ** 2 / (2 * math.pi) * math.sqrt(E * I / (rho * b * h * L ** 4))
    rows = []
    for size in (5.0, 2.5, 1.6):
        inp = mesh(step, size, f"beam_{size}")
        ids, xyz, el = read_inp(inp)
        write_mesh(WORK / f"beam_{size}_m.inp", ids, xyz, el)
        fix = ids[xyz[:, 0] < 1e-6]
        tip = ids[xyz[:, 0] > L - 1e-6]
        txt = f"*INCLUDE, INPUT=beam_{size}_m.inp\n" + nset("FIX", fix) + nset("TIP", tip) + mat_card("AL2O3", "Alumina-99.5")
        txt += "*SOLID SECTION, ELSET=EALL, MATERIAL=AL2O3\n*BOUNDARY\nFIX, 1, 3\n"
        txt += f"*STEP\n*STATIC\n*CLOAD\n" + "".join(f"{n}, 3, {-P / len(tip):.8g}\n" for n in tip) + "*NODE FILE\nU\n*END STEP\n"
        txt += "*STEP\n*FREQUENCY\n3\n*NODE FILE\nU\n*END STEP\n"
        t = run_ccx(f"beam_{size}", txt)
        st = read_frd(f"beam_{size}")
        dz = -np.mean([st[0]["DISP"][n][2] for n in tip])
        f1 = read_freqs(f"beam_{size}")[0]
        rows.append({"size_mm": size, "nodes": len(ids), "tip_mm": dz, "tip_err_pct": 100 * (dz / d_an - 1), "f1_hz": f1,
                     "f1_err_pct": 100 * (f1 / f_an - 1), "solve_s": round(t, 1)})
    R["verification"] = {"case": "alumina cantilever 200 x 31 x 2.5 mm, 1 N tip load", "tip_analytic_mm": d_an, "f1_analytic_hz": f_an, "meshes": rows}


def blade_model(size):
    inp = mesh(CAD / "step" / "fe" / "blade.step", size, f"blade_{size}")
    ids, xyz, el = read_inp(inp)
    write_mesh(WORK / f"blade_{size}_m.inp", ids, xyz, el)
    ztop = xyz[:, 2].max()
    zbot = xyz[:, 2].min()
    # clamped between the wrist flange and the clamp bar (48 x 56, centred on the wrist axis), full thickness
    fix = ids[(np.abs(xyz[:, 0]) <= 24.0 + 1e-6) & (np.abs(xyz[:, 1]) <= 28.0 + 1e-6)]
    pads = []
    dw = D["d_w"]
    for a in (180, 60, -60):
        cx, cy = dw + D["r_pad"] * math.cos(math.radians(a)), D["r_pad"] * math.sin(math.radians(a))
        sel = ids[(np.hypot(xyz[:, 0] - cx, xyz[:, 1] - cy) <= D["pad_d"] / 2 + 0.5) & (xyz[:, 2] > ztop - 1e-6)]
        if len(sel) == 0:
            k = np.argmin(np.hypot(xyz[:, 0] - cx, xyz[:, 1] - cy) + 10 * (ztop - xyz[:, 2]))
            sel = ids[[k]]
        pads.append(sel)
    tips = ids[(xyz[:, 0] > dw + D["bl_xt"] - 2)]
    return ids, xyz, el, fix, pads, tips, (zbot, ztop)


def blade_static(size, a_rad, a_z):
    ids, xyz, el, fix, pads, tips, _ = blade_model(size)
    hdr = f"*INCLUDE, INPUT=blade_{size}_m.inp\n" + nset("FIX", fix) + mat_card("AL2O3", "Alumina-99.5")
    hdr += "*SOLID SECTION, ELSET=EALL, MATERIAL=AL2O3\n*BOUNDARY\nFIX, 1, 3\n"
    cases = {"LC1 gravity": (0.0, 0.0), "LC2 gravity + radial a": (a_rad, 0.0), "LC3 gravity + Z a": (0.0, a_z)}
    txt = hdr
    for name, (ax, az) in cases.items():
        # d'Alembert: body force -a per unit mass; GRAV takes magnitude and direction of the field
        fx, fz = -ax * 1000.0, -(G + az * 1000.0)
        mag = math.hypot(fx, fz)
        # OP=NEW: CalculiX keeps loads of earlier steps unless told otherwise
        txt += f"*STEP\n*STATIC\n*DLOAD, OP=NEW\nEALL, GRAV, {mag:.6g}, {fx / mag:.8f}, 0., {fz / mag:.8f}\n*CLOAD, OP=NEW\n"
        for sel in pads:                                                  # wafer reaction through the pads
            for n in sel:
                txt += f"{n}, 1, {M_WAFER * fx / 3 / len(sel):.8g}\n{n}, 3, {M_WAFER * fz / 3 / len(sel):.8g}\n"
        txt += "*NODE FILE\nU\n*EL FILE\nS\n*END STEP\n"
    t = run_ccx(f"blade_static_{size}", txt)
    st = read_frd(f"blade_static_{size}")
    out = {"size_mm": size, "nodes": len(ids), "elements": len(el), "solve_s": round(t, 1)}
    for (name, _), s in zip(cases.items(), st):
        U, S = s["DISP"], s["STRESS"]
        sag = -min(U[n][2] for n in tips)
        smax = max(principal_max(v) for v in S.values())
        svm = max(math.sqrt(0.5 * ((v[0] - v[1]) ** 2 + (v[1] - v[2]) ** 2 + (v[2] - v[0]) ** 2) + 3 * (v[3] ** 2 + v[4] ** 2 + v[5] ** 2)) for v in S.values())
        out[name] = {"tip_sag_mm": sag, "max_principal_MPa": smax, "max_von_mises_MPa": svm,
                     "max_disp_mm": max(math.sqrt(sum(c * c for c in U[n][:3])) for n in U)}
    return out, (ids, xyz, el, st)


def blade_modes(size):
    ids, xyz, el, fix, pads, tips, _ = blade_model(size)
    txt = f"*INCLUDE, INPUT=blade_{size}_m.inp\n" + nset("FIX", fix) + mat_card("AL2O3", "Alumina-99.5")
    txt += "*SOLID SECTION, ELSET=EALL, MATERIAL=AL2O3\n"
    k = len(el) + 1
    for j, sel in enumerate(pads):                                        # wafer as three point masses
        txt += f"*ELEMENT, TYPE=MASS, ELSET=PADM{j}\n{k}, {sel[0]}\n*MASS, ELSET=PADM{j}\n{M_WAFER / 3:.8g}\n"
        k += 1
    txt += "*BOUNDARY\nFIX, 1, 3\n*STEP\n*FREQUENCY\n6\n*NODE FILE\nU\n*END STEP\n"
    t = run_ccx(f"blade_modes_{size}", txt)
    f = read_freqs(f"blade_modes_{size}")
    st = read_frd(f"blade_modes_{size}")
    shapes = []
    for s in st[:6]:
        U = s.get("DISP", {})
        if not U:
            continue
        a = np.array([U[n][:3] for n in U])
        dom = ["x (radial, in-plane)", "y (tangential, in-plane)", "z (vertical)"][int(np.argmax(np.sum(a * a, axis=0)))]
        shapes.append(dom)
    return {"size_mm": size, "nodes": len(ids), "freq_hz": f, "dominant_direction": shapes, "solve_s": round(t, 1)}, (ids, xyz, el, st)


def arm_modes(size):
    """Arm fused at full extension toward phi = 0 (joints rigid), shoulder fixed on the hub."""
    t1, t2 = design.ik_wrist(D["r_st"], 0.0)
    L1, dw = D["L1"], D["d_w"]
    ex, ey = L1 * math.cos(t1), L1 * math.sin(t1)
    wx = D["r_st"] - dw
    # The links meet only through their bearings (ISO 15 61806 at the elbow, 61804 at the wrist), which are not in
    # the FE STEP files; each bearing is meshed as a solid ring d..D x B so the joints are rigid, with an effective
    # density that gives the CAD bearing mass (the mass then leaves the lumped joint masses below).
    MP = json.loads((CAD / "mass_properties.json").read_text())
    cm = {c["id"]: c["mass_kg"] for g in ("upper_arm", "forearm") for c in MP[g]["components"]}
    ua_z0, ua_t, ua_h = D["ua_z0"], D["ua_t"], D["ua_h"]
    fz0 = D["fa_z0"]
    BR = {"61806": (30.0, 42.0, 7.0), "61804": (20.0, 32.0, 7.0)}      # ISO 15 d, D, B (cad/geometry.py BRG)
    rings = [("brg_B2a", "61806", ex, ey, ua_z0 + ua_t), ("brg_B2b", "61806", ex, ey, ua_z0 + ua_h - 3.0 - 5.0),
             ("brg_B3a", "61804", wx, 0.0, fz0 + 1.0), ("brg_B3b", "61804", wx, 0.0, fz0 + D["fa_h"] - 7.0)]
    rings_geo, ring_vols = "", ""
    for k, (_, code, x, y, zb) in enumerate(rings):
        d_, D_, B_ = BR[code]
        a, b, c = 20 + 3 * k, 21 + 3 * k, 22 + 3 * k
        rings_geo += (f"Cylinder({a}) = {{{x}, {y}, {zb}, 0, 0, {B_}, {D_ / 2}}};\n"
                      f"Cylinder({b}) = {{{x}, {y}, {zb}, 0, 0, {B_}, {d_ / 2}}};\n"
                      f"BooleanDifference({c}) = {{ Volume{{{a}}}; Delete; }}{{ Volume{{{b}}}; Delete; }};\n")
        ring_vols += f"Volume{{{c}}}; "
    geo = f"""
Rotate {{{{0,0,1}}, {{0,0,0}}, {t1}}} {{ Volume{{1}}; }}
Rotate {{{{0,0,1}}, {{0,0,0}}, {t1 + t2}}} {{ Volume{{2}}; }}
Translate {{{ex}, {ey}, 0}} {{ Volume{{2}}; }}
Translate {{{wx}, 0, 0}} {{ Volume{{3}}; Volume{{4}}; }}
{rings_geo}
BooleanUnion{{ Volume{{1}}; Delete; }}{{ Volume{{2}}; Volume{{3}}; Volume{{4}}; {ring_vols} Delete; }}
"""
    step = WORK / "arm_parts.step"
    # one STEP with the four solids in their local frames, in a known order
    parts = ["upper_arm", "forearm", "wrist", "blade"]
    merge = "\n".join(f'Merge "{CAD / "step" / "fe" / (p + ".step")}";' for p in parts)
    (WORK / "arm_merge.geo").write_text(f'SetFactory("OpenCASCADE");\n{merge}\nSave "{step}";\n')
    subprocess.run([GMSH, str(WORK / "arm_merge.geo"), "-0", "-o", str(step), "-v", "1"], check=True, capture_output=True)
    inp = mesh(step, size, f"arm_{size}", extra_geo=geo, straight=True, alg2d=5)   # Delaunay 2D: frontal fails on a seat face
    ids, xyz, el = read_inp(inp)
    write_mesh(WORK / f"arm_{size}_m.inp", ids, xyz, el)
    rr = np.hypot(xyz[:, 0], xyz[:, 1])
    zmin = D["ua_z0"]
    fix = ids[(rr <= 40.0) & (xyz[:, 2] <= zmin + 1e-3)]                  # bolted to the theta-1 shaft flange (80)
    # materials: blade elements (z above the forearm + wrist) alumina, the rest aluminium
    zbl = D["z_tp"] - D["pad_h"] - D["bl_t"] - 1e-3
    cz = np.array([np.mean(xyz[np.searchsorted(ids, e[:4]), 2]) for e in el])
    cx_ = np.array([np.mean(xyz[np.searchsorted(ids, e[:4]), 0]) for e in el])
    cy_ = np.array([np.mean(xyz[np.searchsorted(ids, e[:4]), 1]) for e in el])
    ring_of = np.full(len(el), -1)
    for j, (_, code, x, y, zb) in enumerate(rings):
        d_, D_, B_ = BR[code]
        r_ = np.hypot(cx_ - x, cy_ - y)
        ring_of[(r_ >= d_ / 2 - 1e-6) & (r_ <= D_ / 2 + 1e-6) & (cz >= zb - 1e-6) & (cz <= zb + B_ + 1e-6)] = j
    bl = [k + 1 for k in range(len(el)) if cz[k] > zbl and ring_of[k] < 0]
    al = [k + 1 for k in range(len(el)) if cz[k] <= zbl and ring_of[k] < 0]
    brg = {code: [k + 1 for k in range(len(el)) if ring_of[k] >= 0 and rings[ring_of[k]][1] == code] for code in BR}
    def elset(name, lst):
        s = f"*ELSET, ELSET={name}\n"
        for k in range(0, len(lst), 12):
            s += ", ".join(str(i) for i in lst[k:k + 12]) + ",\n"
        return s
    txt = f"*INCLUDE, INPUT=arm_{size}_m.inp\n" + nset("FIX", fix) + elset("EBL", bl) + elset("EAL", al)
    txt += mat_card("AL2O3", "Alumina-99.5") + mat_card("AL6061", "Al6061-T6")
    txt += "*SOLID SECTION, ELSET=EBL, MATERIAL=AL2O3\n*SOLID SECTION, ELSET=EAL, MATERIAL=AL6061\n"
    st = MAT["Steel-52100"]
    rho_eff = {}
    for code, (d_, D_, B_) in BR.items():
        vol = math.pi / 4 * (D_ ** 2 - d_ ** 2) * B_                                  # mm^3
        m_ = cm[[r[0] for r in rings if r[1] == code][0]]                             # kg, CAD bearing
        rho_eff[code] = m_ / (vol * 1e-9)
        txt += elset(f"E{code}", brg[code])
        txt += f"*MATERIAL, NAME=B{code}\n*ELASTIC\n{st['E'] / 1e6:.6g}, {st['nu']}\n*DENSITY\n{rho_eff[code] * 1e-12:.6g}\n"
        txt += f"*SOLID SECTION, ELSET=E{code}, MATERIAL=B{code}\n"
    # wafer: three point masses at the pad positions (nearest top-surface nodes of the blade)
    k = len(el) + 1
    for j, a in enumerate((180, 60, -60)):
        cx, cy = D["r_st"] + D["r_pad"] * math.cos(math.radians(a)), D["r_pad"] * math.sin(math.radians(a))
        n = ids[np.argmin(np.hypot(xyz[:, 0] - cx, xyz[:, 1] - cy) + 5 * np.abs(xyz[:, 2] - xyz[:, 2].max()))]
        txt += f"*ELEMENT, TYPE=MASS, ELSET=WM{j}\n{k}, {n}\n*MASS, ELSET=WM{j}\n{M_WAFER / 3:.8g}\n"
        k += 1
    # parts that are not meshed (bearings, pulleys, bands, post, screws, clamp): lumped at the elbow and the wrist
    lump = {"elbow": MP["upper_arm"]["mass_kg"] - MP["upper_arm"]["fe_solid_mass_kg"] - cm["brg_B2a"] - cm["brg_B2b"],
            "wrist": (MP["forearm"]["mass_kg"] - MP["forearm"]["fe_solid_mass_kg"] - cm["brg_B3a"] - cm["brg_B3b"])
                     + (MP["wrist"]["mass_kg"] - MP["wrist"]["fe_solid_mass_kg"])}
    for j, (key, (px, py)) in enumerate((("elbow", (ex, ey)), ("wrist", (wx, 0.0)))):
        n = ids[np.argmin(np.hypot(xyz[:, 0] - px, xyz[:, 1] - py) + 0.01 * np.abs(xyz[:, 2] - 85.0))]
        txt += f"*ELEMENT, TYPE=MASS, ELSET=LM{j}\n{k}, {n}\n*MASS, ELSET=LM{j}\n{lump[key] * 1e-3:.8g}\n"
        k += 1
    txt += "*BOUNDARY\nFIX, 1, 3\n*STEP\n*FREQUENCY\n6\n*NODE FILE\nU\n*END STEP\n"
    t = run_ccx(f"arm_modes_{size}", txt)
    f = read_freqs(f"arm_modes_{size}")
    st = read_frd(f"arm_modes_{size}")
    shapes = []
    for s in st[:6]:
        U = s.get("DISP", {})
        if not U:
            continue
        a = np.array([U[n][:3] for n in U])
        shapes.append(["x (radial, in-plane)", "y (tangential, in-plane)", "z (vertical)"][int(np.argmax(np.sum(a * a, axis=0)))])
    return {"size_mm": size, "nodes": len(ids), "elements": len(el), "freq_hz": f, "dominant_direction": shapes, "solve_s": round(t, 1),
            "pose": "full extension, wafer centre at r_st", "mesh": "C3D10, straight-sided (mid-side nodes on chords)", "joints": "rigid: bearings meshed as solid steel rings (61806 at the elbow, 61804 at the wrist); bearing, belt and drive compliance not modelled",
            "bearing_rings": {code: {"elements": len(brg[code]), "rho_eff_kg_m3": round(rho_eff[code], 1)} for code in BR},
            "lumped_kg": {k_: round(v_, 4) for k_, v_ in lump.items()}}, (ids, xyz, el, st)


def main():
    t0 = time.time()
    P = json.loads((CAD.parent / "wafer_sim" / "data" / "params.json").read_text())
    a_rad = 2.44                                   # m/s^2, peak wafer acceleration of a loaded rotation (report)
    a_z = next(r for r in P["params"] if r["key"] == "a_z")["value"]
    print("verification ..."); verification()
    print(json.dumps(R["verification"], indent=1))
    if "--verify-only" in sys.argv:
        return
    print("blade static ...")
    R["blade_static"] = []
    last = None
    for size in (4.0, 2.5, 1.8):
        res, last = blade_static(size, a_rad, a_z)
        R["blade_static"].append(res)
        print("  ", size, json.dumps(res["LC2 gravity + radial a"]))
    ids, xyz, el, st = last
    U = st[1]["DISP"]; S = st[1]["STRESS"]
    export_field("blade_disp", ids, xyz, el, {n: math.sqrt(sum(c * c for c in v[:3])) * 1000 for n, v in U.items()},
                 "displacement, gravity + 2.44 m/s^2 radial", "um", deform=U, scale=100.0)
    export_field("blade_stress", ids, xyz, el, {n: principal_max(v) for n, v in S.items()}, "max principal stress, gravity + 2.44 m/s^2 radial", "MPa")
    print("blade modes ...")
    R["blade_modes"] = []
    for size in (4.0, 2.5):
        res, m = blade_modes(size)
        R["blade_modes"].append(res)
        print("  ", size, res["freq_hz"][:4])
    ids, xyz, el, st = m
    U1 = st[0]["DISP"]
    export_field("blade_mode1", ids, xyz, el, {n: math.sqrt(sum(c * c for c in v[:3])) for n, v in U1.items()}, f"mode 1, {R['blade_modes'][-1]['freq_hz'][0]:.1f} Hz", "normalised", deform=U1, scale=25.0, normalise=True)
    print("arm modes ...")
    R["arm_modes"] = []
    for size in (8.0, 6.0):
        res, m = arm_modes(size)
        R["arm_modes"].append(res)
        print("  ", size, res["freq_hz"][:4], res["dominant_direction"][:4])
    ids, xyz, el, st = m
    U1 = st[0]["DISP"]
    export_field("arm_mode1", ids, xyz, el, {n: math.sqrt(sum(c * c for c in v[:3])) for n, v in U1.items()}, f"arm mode 1, {R['arm_modes'][-1]['freq_hz'][0]:.1f} Hz", "normalised", deform=U1, scale=60.0, normalise=True)
    R["elapsed_s"] = round(time.time() - t0, 1)
    R["loads"] = {"wafer_mass_kg": M_WAFER * 1000, "a_radial_m_s2": a_rad, "a_z_m_s2": a_z, "g_m_s2": G / 1000}
    (HERE / "results.json").write_text(json.dumps(R, indent=1))
    print(json.dumps(R["verification"], indent=1))


if __name__ == "__main__":
    main()
