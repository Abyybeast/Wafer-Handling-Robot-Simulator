"""Drive-unit drawings: assembly WRH-006 and the part drawings WRH-007 ... WRH-016, on the views projected from the
FreeCAD model (cad/make_projections.py, views "dr_*" and "p_<part>_*").

Turned parts are dimensioned from their axisymmetric profile (views.json "_drive.profiles"): every diameter of an
axial cylinder (outside: dimension lines beyond the end it is seen from; bores: inside the bore when there is room),
every axial level from the datum face (parallel dimensioning, ISO 129-1), fits from the feature notes
(cad/features.json). Hole patterns are found as equal circles on a pitch circle in the end views and called out
with the ISO 129-1 symbols (⌀, ↧ depth, ⌴ counterbore, EQS). Part-specific dimensions, datums (ISO 5459),
geometrical tolerances (ISO 1101) and surface texture (ISO 21920-1) are listed per part below.

Run:  python cad/drawings/drive_sheets.py [WRH-006 ...]   (then the same MCP / finish / deliver steps as sheets.py)
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sheetlib import CAD, FEAT, VIEWS, Sheet, balloon, line_region  # noqa: E402
from sheets import DIAM, DEPTH, MP, MASS, finish_sheet, region  # noqa: E402

sys.path.insert(0, str(CAD))
import design  # noqa: E402

D = design.D
DRV = VIEWS["_drive"]
PROF = DRV["profiles"]
CBORE_SYM = "⌴"
TAP = {3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0, 8: 6.8, 2.5: 2.05}      # geometry.TAP (ISO 261 coarse, d - P); M2.5: 2.05
CLR = {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0}                 # geometry.CLR (ISO 273 medium)
SHCS_HEAD = {3: (5.5, 3.0), 4: (7.0, 4.0), 5: (8.5, 5.0), 6: (10.0, 6.0), 8: (13.0, 8.0)}   # ISO 4762 dk, k
MAT = {"Al6061-T6": "Al 6061-T6 (EN AW-6061 T6)", "SS304": "Stainless steel 304 (1.4301)", "SS630": "17-4PH H1150 (1.4542)",
       "SS430": "Ferritic stainless 430 (1.4016)", "NdFeB": "Sintered NdFeB N42, Ni-Cu-Ni coated"}


def cbore(m):
    dk, k = SHCS_HEAD[m]
    return dk + 1.0, k + 0.4


def fits_of(pid):
    """Diameter -> fit from the feature notes ("80 H7 ...", "62 g6 under the seal")."""
    out = {}
    for f in FEAT.get(pid, []):
        m = re.match(r"^(\d+(?:\.\d+)?) ([A-Za-z]{1,2}\d{1,2})\b", f.get("note", ""))
        if m:
            out.setdefault(round(float(m.group(1)), 2), m.group(2))
    return out


# ================================================================================================ generic turned part
class Turned:
    """Dimensions an axisymmetric part in a view whose axis is vertical ('v': view x = r, view y = z) or horizontal
    ('h', frame front_h: view x = z, view y = -r)."""

    def __init__(self, sh, P, pid, k=1.0, orient="v", fits=None, skip_d=(), skip_levels=(), datum="min", sectioned=True,
                 inner_outside=(), outer_side=None, level_side=1):
        self.sh, self.P, self.pid, self.k, self.o = sh, P, pid, k, orient
        self.prof = PROF[pid]
        self.fits = fits if fits is not None else fits_of(pid)
        self.skip_d = {round(d, 2) for d in skip_d}
        self.skip_levels = {round(z, 3) for z in skip_levels}
        self.datum = datum
        self.sec = sectioned
        self.inner_outside = {round(d, 2) for d in inner_outside}
        self.outer_side = outer_side or {}
        self.level_side = level_side
        self.step = 7.5 * sh.S / k                      # spacing of parallel dimension lines (view units)
        self.gap = 10.0 * sh.S / k                      # first dimension line from the outline
        span = {}
        for c in self.prof["cyl"]:                      # faces split by notches or holes: sum the spans
            key = (round(c[0], 3), c[3], round(c[1], 2), round(c[2], 2))
            span[key] = span.get(key, 0.0) + c[4]
        cyl = [c for c in self.prof["cyl"] if span[(round(c[0], 3), c[3], round(c[1], 2), round(c[2], 2))] > 90.0]
        self.outer = [c for c in cyl if not c[3]]
        self.inner = [c for c in cyl if c[3]]
        zs = [c[1] for c in cyl] + [c[2] for c in cyl]
        self.amin, self.amax = min(zs), max(zs)
        self.rmax = max(c[0] for c in self.outer) if self.outer else max(c[0] for c in cyl)
        self.n_up = self.n_dn = 0
        self.only = None

    def M(self, r, a):
        return self.P(r, a) if self.o == "v" else self.P(a, -r)

    def dia_text(self, d):
        f = self.fits.get(round(d, 2))
        return DIAM + "<>" + (" " + f if f else "")

    def _dia_beyond(self, r, a_ext, up, text):
        """Diameter dimension with the dimension line beyond one end of the part."""
        self.dimpos = getattr(self, "dimpos", {})
        if up:
            a_b = self.amax + self.gap + self.n_up * self.step
            self.n_up += 1
        else:
            a_b = self.amin - self.gap - self.n_dn * self.step
            self.n_dn += 1
        self.dimpos[round(2 * r, 2)] = (r, a_b)
        if self.o == "v":
            self.sh.dim_lin(self.M(-r, a_ext), self.M(r, a_ext), base=self.M(0, a_b), angle=0, k=self.k, text=text)
        else:
            self.sh.dim_lin(self.M(-r, a_ext), self.M(r, a_ext), base=self.M(0, a_b), angle=90, k=self.k, text=text)

    def _dia_inside(self, r, a, text):
        self.dimpos = getattr(self, "dimpos", {})
        self.dimpos[round(2 * r, 2)] = (r, a)
        ang = 0 if self.o == "v" else 90
        S, k = self.sh.S, self.k
        w = (len(text.replace("<>", "000")) + 1) * 3.5 * 0.72 * S / k        # value width (view units)
        at = None
        if r - w / 2 - 2.0 * S / k > w / 2:                                  # room left of the axis: value there
            u = -(r + 0.0) / 2
            at = self.M(u, a)
            at = (at[0], at[1] + (1.0 + 1.75) * S) if self.o == "v" else (at[0] - (1.0 + 1.75) * S, at[1])
        self.sh.dim_lin(self.M(-r, a), self.M(r, a), base=self.M(0, a), angle=ang, k=self.k, text=text, text_at=at)

    def diameters(self):
        S, k = self.sh.S, self.k
        done = set()
        # outside diameters, smallest nearest the part
        for r in sorted({c[0] for c in self.outer}):
            d = round(2 * r, 2)
            if d in self.skip_d or d in done:
                continue
            done.add(d)
            faces = [c for c in self.outer if abs(c[0] - r) < 1e-3]
            a0, a1 = min(c[1] for c in faces), max(c[2] for c in faces)
            bigger_above = any(c[0] > r + 1e-3 and c[2] > a1 + 1e-3 for c in self.outer)
            bigger_below = any(c[0] > r + 1e-3 and c[1] < a0 - 1e-3 for c in self.outer)
            up = self.outer_side.get(d)
            if up is None:
                if not bigger_above and (bigger_below or (a0 + a1) / 2 >= (self.amin + self.amax) / 2):
                    up = True
                elif not bigger_below:
                    up = False
                else:
                    up = None
            if up is None:                     # covered at both ends: across the bore, below the bore value
                self._dia_inside(r, a0 + 0.3 * (a1 - a0), self.dia_text(d))
                continue
            self._dia_beyond(r, a1 if up else a0, up, self.dia_text(d))
        # bores: inside when the bore is long and wide enough for the value, otherwise beyond the end
        for r in sorted({c[0] for c in self.inner}, reverse=True):
            d = round(2 * r, 2)
            if d in self.skip_d or d in done:
                continue
            done.add(d)
            faces = [c for c in self.inner if abs(c[0] - r) < 1e-3]
            c = max(faces, key=lambda c: c[2] - c[1])
            L_paper = (c[2] - c[1]) * k / S
            txt = self.dia_text(d)
            w_paper = (len(txt) + 1) * 3.5 * 0.72
            if d not in self.inner_outside and L_paper >= 8.0 and 2 * r * k / S >= w_paper + 8.0:
                self._dia_inside(r, c[1] + 0.62 * (c[2] - c[1]), txt)
            else:
                up = (c[1] + c[2]) / 2 >= (self.amin + self.amax) / 2
                self._dia_beyond(r, c[2] if up else c[1], up, txt)

    def level_list(self):
        cyl = self.outer + self.inner
        out = {}
        for c in cyl:
            for a in (c[1], c[2]):
                a = round(a, 3)
                r_here = max(x[0] for x in cyl if abs(x[1] - a) < 1e-3 or abs(x[2] - a) < 1e-3)
                out[a] = max(out.get(a, 0.0), r_here)
        return dict(sorted(out.items()))

    def levels(self):
        lv = self.level_list()
        a_d = self.amin if self.datum == "min" else self.amax if self.datum == "max" else self.datum
        r_d = lv.get(round(a_d, 3), self.rmax)
        others = sorted((a for a in lv if abs(a - a_d) > 1e-3 and a not in self.skip_levels
                         and (self.only is None or any(abs(a - o) < 1e-3 for o in self.only))), key=lambda a: abs(a - a_d))
        side = self.level_side
        for i, a in enumerate(others):
            rb = side * (self.rmax + self.gap + i * self.step)
            if self.o == "v":
                self.sh.dim_lin(self.M(side * r_d, a_d), self.M(side * lv[a], a), base=self.M(rb, 0), angle=90, k=self.k)
            else:
                self.sh.dim_lin(self.M(side * r_d, a_d), self.M(side * lv[a], a), base=self.M(rb, 0), angle=0, k=self.k)
        return len(others)


# ================================================================================================ hole patterns
def patterns(view, frame="top"):
    """Equal circles on a common circle about the axis in an end view: [(r_hole, pcd, n, first angle deg, visible)]."""
    v = VIEWS[view]
    groups = {}
    for vis, prims in ((True, v["visible"]), (False, v["hidden"])):
        for p in prims:
            if p[0] != "C":
                continue
            x, y, r = p[1:]
            rho = math.hypot(x, y)
            if rho < 0.5:
                continue
            key = (round(r, 2), round(rho, 2))
            groups.setdefault(key, {"vis": vis, "pts": set()})
            groups[key]["pts"].add((round(x, 3), round(y, 3)))
            groups[key]["vis"] |= vis
    out = []
    for (r, rho), g in groups.items():
        if len(g["pts"]) < 2:
            continue
        angs = sorted(math.degrees(math.atan2(y, x)) % 360 for x, y in g["pts"])
        out.append((r, 2 * rho, len(g["pts"]), angs, g["vis"]))
    return sorted(out, key=lambda t: (-t[1], t[0]))


def feat_n(f):
    m = re.match(r"^(\d+) x (\d+) x", f.get("note", "")) or None
    if m:
        return int(m.group(1)) * int(m.group(2))
    m = re.match(r"^(\d+) x", f.get("note", ""))
    return f.get("n") or (int(m.group(1)) if m else 1)


def callout(pid, r_hole, n):
    """ISO 129-1 callout for a hole pattern, matched to the feature notes of the part."""
    for f in FEAT.get(pid, []):
        f = dict(f, n=feat_n(f))
        if f["kind"] == "tapped" and f.get("n", 0) in (n, 2 * n) and abs(TAP.get(f["d"], -1) / 2 - r_hole) < 0.03:
            dd = f["d"]
            return [f"{n}× M{dd:g}-6H {DEPTH}{f['depth']:g}"]
        if f["kind"] == "cbore" and f.get("n", 0) == n:
            m = next((m for m, c in CLR.items() if abs(c - f["d"]) < 1e-3), None)
            if m is None:
                continue
            cb_d, cb_h = cbore(m)
            if abs(CLR[m] / 2 - r_hole) < 0.03:
                return [f"{n}× {DIAM}{CLR[m]:g} THRU", f"{CBORE_SYM}{DIAM}{cb_d:g} {DEPTH}{cb_h:g}"]
            if abs(cb_d / 2 - r_hole) < 0.03:
                return None                                      # the counterbore circle of the same pattern
    return [f"{n}× {DIAM}{2 * r_hole:g} THRU"]


def hole_callouts(sh, P, pid, view, k=1.0, flip_y=False, only_visible=True, ang_dim=True, skip=(), lead_r=None,
                  prefs=(45.0, -45.0, 135.0, -135.0, 60.0, -60.0)):
    """Pitch circle (centre line), callout leader to one hole, pitch circle diameter, angle of the first hole."""
    S = sh.S
    done = 0
    offsets = set()
    for (r, pcd, n, angs, vis) in patterns(view):
        if (only_visible and not vis) or round(pcd, 2) in skip:
            continue
        txt = callout(pid, r, n)
        if txt is None:
            continue
        if len(angs) >= 3 or n == 2:
            txt = [txt[0] + (" EQS" if n > 2 and len(angs) == n else "")] + txt[1:]
        c0 = P(0, 0)
        sh.msp.add_circle(c0, k * pcd / 2, dxfattribs={"layer": "CENTER"})
        # leader from the hole nearest a free direction (alternating per pattern), out of the view
        pref = prefs[done % len(prefs)]
        ah = min(angs, key=lambda x: abs((x - pref + 180) % 360 - 180))
        a = math.radians(ah if not flip_y else -ah)
        hx, hy = pcd / 2 * math.cos(a), pcd / 2 * math.sin(a)
        ux, uy = math.cos(a), math.sin(a)
        tip = P(hx + r * ux, hy + r * uy)
        bb = VIEWS[view]["bbox"]
        r_out = max(abs(v_) for v_ in bb)
        L = (lead_r * S) if lead_r else max(12.0 * S, k * (r_out - pcd / 2 - r) + 8.0 * S)
        mid = (tip[0] + ux * L, tip[1] + uy * L)
        side = 1 if ux >= 0 else -1
        end = (mid[0] + side * 4.0 * S, mid[1])
        sh.leader_up([tip, mid, end], txt, side=side)
        # pitch circle diameter
        sh.dim_dia(c0, k * pcd / 2, (ah + 180.0 + 180.0 / max(n, 2)) % 360, k=k, text=DIAM + "<>")
        # angular position of the first hole from the x axis
        a0 = min((x % (360.0 / n) for x in angs))
        if ang_dim and n > 1 and 1e-3 < a0 < 360.0 / n - 1e-3 and round(a0, 2) not in offsets:
            offsets.add(round(a0, 2))
            first = min(angs, key=lambda x: x % 360)
            p1 = P(pcd / 2 * 1.05, 0)
            p2 = P(pcd / 2 * 1.05 * math.cos(math.radians(first)), pcd / 2 * 1.05 * math.sin(math.radians(first)) * (-1 if flip_y else 1))
            sh.dim_ang(c0, p1, p2, base=P((pcd / 2 + 8 * S / k) * math.cos(math.radians(first / 2)),
                                           (pcd / 2 + 8 * S / k) * math.sin(math.radians(first / 2)) * (-1 if flip_y else 1)), k=k,
                       text=f"{round(first % (360.0 / n), 2):g}°")
        done += 1
    return done


def place(sh, view, cx, cy, k=1.0, **kw):
    """Draw a view with the centre of its bounding box at the paper point (cx, cy)."""
    bb = VIEWS[view]["bbox"]
    S = sh.S
    ox = cx * S - k * (bb[0] + bb[2]) / 2
    oy = cy * S - k * (bb[1] + bb[3]) / 2
    if kw.get("flip_y"):
        oy = cy * S + k * (bb[1] + bb[3]) / 2
    return sh.view(view, ox, oy, k=k, **kw)


def view_label(sh, P, view, text, above=8.0, k=1.0):
    bb = VIEWS[view]["bbox"]
    x = (bb[0] + bb[2]) / 2
    y = max(P(x, bb[3])[1], P(x, bb[1])[1])
    sh.text(text, (P(x, bb[3])[0], y + above * sh.S), h=5.0, layer="TEXT", align="BOTTOM_CENTER", move=0)


def arrow_ref(sh, tip, direction, letter):
    """ISO 128-30 reference arrow: viewing direction toward tip, letter at the tail."""
    S = sh.S
    dx, dy = direction
    n = math.hypot(dx, dy)
    dx, dy = dx / n, dy / n
    tail = (tip[0] - dx * 12 * S, tip[1] - dy * 12 * S)
    sh.line(tail, tip, "DIM")
    ang = math.atan2(dy, dx)
    bl = (tip[0] - 3.0 * S * math.cos(ang) + 0.6 * S * math.sin(ang), tip[1] - 3.0 * S * math.sin(ang) - 0.6 * S * math.cos(ang))
    br = (tip[0] - 3.0 * S * math.cos(ang) - 0.6 * S * math.sin(ang), tip[1] - 3.0 * S * math.sin(ang) + 0.6 * S * math.cos(ang))
    hh = sh.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
    hh.set_solid_fill(color=256, style=0)
    hh.paths.add_polyline_path([tip, bl, br], is_closed=True)
    sh.text(letter, (tail[0] - dx * 4 * S, tail[1] - dy * 4 * S), h=5.0, align="MIDDLE_CENTER")


def mass_of(pid):
    return MASS.get(pid)


def title(pid, dno, scale, extra=""):
    p = PROF[pid]
    m = mass_of(pid)
    return {"title": p["label"].upper(), "subtitle": f"Drive unit WRH-006, item {ITEM_NO.get(pid, '-')}" + extra, "drawing_no": dno,
            "scale": scale, "material": MAT.get(p["material"], p["material"]), "mass": f"{m:.3f} kg" if m else "-",
            "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "Ra 3.2 general, Ra 0.8 / 1.6 where shown"}


def std_notes(extra=()):
    return ["1  Dimensions in mm. Tolerancing ISO 8015. General tolerances ISO 2768-mK.",
            "2  Remove burrs, edges 0.2 × 45° unless otherwise stated. Threads ISO 261 coarse, tolerance 6H.",
            "3  Clean for vacuum service (atmosphere side): no oil, particle-free packing."] + [f"{i + 4}  {t}" for i, t in enumerate(extra)]


# ================================================================================================ items of WRH-006
DRIVE_ITEMS = [  # item, qty, designation, reference / standard, material, part ids
    (1, 1, "Drive housing", "WRH-007", "Al 6061-T6", ["drive_housing"]),
    (2, 1, "Bottom plate with screw support", "WRH-008", "Al 6061-T6", ["bottom_plate"]),
    (3, 1, "Bearing cover", "WRH-008", "Al 6061-T6", ["bearing_cover"]),
    (4, 1, "Z carriage, upper body", "WRH-009", "Al 6061-T6", ["carriage_upper"]),
    (5, 1, "Z carriage, theta-1 bearing plate", "WRH-010", "Al 6061-T6", ["carriage_mid"]),
    (6, 1, "Z carriage, lower body", "WRH-011", "Al 6061-T6", ["carriage_low"]),
    (7, 1, "Theta-1 hollow shaft", "WRH-012", "17-4PH", ["shaft1"]),
    (8, 1, "Theta-2 shaft", "WRH-013", "17-4PH", ["shaft2"]),
    (9, 1, "Theta-1 rotor hub", "WRH-014", "Al 6061-T6", ["rotor1_hub"]),
    (10, 1, "Theta-2 rotor hub", "WRH-014", "Al 6061-T6", ["rotor2_hub"]),
    (11, 1, "Theta-1 encoder hub", "WRH-014", "Al 6061-T6", ["enc1_hub"]),
    (12, 1, "Theta-2 encoder hub", "WRH-014", "Al 6061-T6", ["enc2_hub"]),
    (13, 1, "Spacer 60 / 68", "WRH-014", "Al 6061-T6", ["spacer1"]),
    (14, 1, "Spacer 60 / 64", "WRH-014", "Al 6061-T6", ["spacer1b"]),
    (15, 1, "Spacer 30 / 33.6", "WRH-014", "Al 6061-T6", ["spacer2"]),
    (16, 2, "Bearing sleeve 44 / 42", "WRH-014", "SS 304", ["sleeve_61806_1", "sleeve_61806_2"]),
    (17, 1, "Theta-1 end clamp", "WRH-014", "SS 304", ["shaft1_clamp"]),
    (18, 1, "Theta-2 end clamp", "WRH-014", "SS 304", ["shaft2_clamp"]),
    (19, 1, "Split clamp collar 30 × 45 × 10", "purchased", "Stainless", ["collar2"]),
    (20, 4, "Motor standoff 10 × 40", "WRH-014", "Al 6061-T6", ["standoff1", "standoff2", "standoff3", "standoff4"]),
    (21, 4, "Seal pole piece, outer seal", "WRH-015", "SS 430", ["seal1_pole_a", "seal1_pole_b"]),
    (22, 1, "Seal magnet ring, outer seal", "WRH-015", "NdFeB", ["seal1_magnet"]),
    (23, 2, "Seal pole piece, inner seal", "WRH-015", "SS 430", ["seal2_pole_a", "seal2_pole_b"]),
    (24, 1, "Seal magnet ring, inner seal", "WRH-015", "NdFeB", ["seal2_magnet"]),
    (25, 1, "Electronics box", "WRH-016", "Al 6061-T6", ["ebox"]),
    (26, 1, "Electronics box lid", "WRH-016", "Al 6061-T6", ["ebox_lid"]),
    (27, 4, "Box standoff", "WRH-016", "Al 6061-T6", ["box_standoff1", "box_standoff2", "box_standoff3", "box_standoff4"]),
    (28, 1, "Edge-welded bellows DN63CF", "VACOM EWB63R-20", "SS 316L", ["bellows"]),
    (29, 1, "Bellows lower flange DN63CF", "ISO 3669", "SS 304", ["bellows_flange_low"]),
    (30, 1, "Frameless motor, theta-1", "Kollmorgen KBM-35X01-A", "-", ["stator1", "rotor1"]),
    (31, 1, "Frameless motor, theta-2", "Kollmorgen KBM-25X01-A", "-", ["stator2", "rotor2"]),
    (32, 1, "Absolute encoder, theta-1", "RLS AksIM-2 MB080 + MRA080", "-", ["readhead1", "enc1_ring"]),
    (33, 1, "Absolute encoder, theta-2", "RLS AksIM-2 MB049 + MRA049", "-", ["readhead2", "enc2_ring"]),
    (34, 1, "Deep groove ball bearing 6012", "ISO 15", "Bearing steel", ["brg_6012"]),
    (35, 1, "Deep groove ball bearing 61812", "ISO 15", "Bearing steel", ["brg_61812"]),
    (36, 2, "Deep groove ball bearing 61806", "ISO 15", "Bearing steel", ["brg_61806_d1", "brg_61806_d2"]),
    (37, 1, "Deep groove ball bearing 6006", "ISO 15", "Bearing steel", ["brg_6006"]),
    (38, 2, "Deep groove ball bearing 6000", "ISO 15", "Bearing steel", ["brg_6000_1", "brg_6000_2"]),
    (39, 2, "Guide rail MGN12, 320 long", "HIWIN MGN12R320", "-", ["rail_a", "rail_b"]),
    (40, 2, "Guide block MGN12H", "HIWIN MGN12H", "-", ["block_a", "block_b"]),
    (41, 1, "Ball screw d 12, lead 5, with nut", "HIWIN R12-05K4-FSCDIN", "-", ["ball_screw", "ball_nut"]),
    (42, 1, "Jaw coupling 25 × 30, bores 8 / 10", "-", "Al / TPU", ["coupling"]),
    (43, 1, "Stepper motor NEMA 23 with brake", "StepperOnline 23HS22-2804D-B200", "-", ["z_motor"]),
    (44, 1, "Slot sensor (Z home)", "Omron EE-SX672", "-", ["home_sensor"]),
    (45, 1, "Axis controller board", "WRH-E01", "FR-4", []),
    (46, 8, "Socket head cap screw M8 × 25", "ISO 4762", "A2-70", ["drive_bolt1"]),
    (47, 16, "Socket head cap screw M8 × 30", "ISO 4762", "A2-70", ["cf_bolt_top1", "cf_bolt_low1"]),
    (48, 8, "Socket head cap screw M6 × 25", "ISO 4762", "A2-70", ["bp_screw1"]),
    (49, 16, "Socket head cap screw M5 × 35", "ISO 4762", "A2-70", ["car_screw_up1", "car_screw_lo1"]),
    (50, 3, "Socket head cap screw M5 × 12", "ISO 4762", "A2-70", ["clamp1_screw1"]),
    (51, 6, "Socket head cap screw M4 × 16", "ISO 4762", "A2-70", ["nut_screw1"]),
    (52, 3, "Socket head cap screw M4 × 10", "ISO 4762", "A2-70", ["clamp2_screw1"]),
    (53, 3, "Socket head cap screw M3 × 8", "ISO 4762", "A2-70", ["bc_screw1"]),
    (54, 1, "Z carriage, bearing cap", "WRH-011", "Al 6061-T6", ["carriage_cap"]),
    (55, 6, "Socket head cap screw M5 × 20", "ISO 4762", "A2-70", ["cap_screw1"]),
    (56, 1, "Retaining ring for bores 95 × 3", "DIN 472", "Spring steel", ["circlip_95"]),
    (57, 4, "Hex spacer M3 × 10, female-female", "-", "SS 304", ["pcb_spacer1"]),
    (58, 4, "Socket head cap screw M3 × 6", "ISO 4762", "A2-70", ["lid_screw1"]),
]
ITEM_NO = {pid: n for (n, q, d, r, m, ids) in DRIVE_ITEMS for pid in ids}


# ================================================================================================ sheet helpers
def lbl(sh, text, p_paper):
    return sh.text(text, (p_paper[0] * sh.S, p_paper[1] * sh.S), h=5.0, layer="TEXT", align="BOTTOM_CENTER", move=0)


def top_of(sh, P, view, T=None, extra=8.0):
    """Paper y above a view and the dimension lines placed beyond its top end."""
    bb = VIEWS[view]["bbox"]
    y = max(P(bb[0], bb[3])[1], P(bb[2], bb[3])[1]) / sh.S
    if T is not None and T.o == "v" and T.n_up:
        y = T.M(0, T.amax + T.gap + (T.n_up - 1) * T.step)[1] / sh.S + 5.0
    return y + extra
Sheet.leader_up = lambda self, pts, lines, **kw: Sheet.leader(self, pts, lines, up=True, **kw)
def datum_on_dia(sh, T, d, letter, side=1):
    """Axis datum on the dimension line of diameter d (ISO 5459, triangle on the extension line, in line)."""
    r, a = T.dimpos[round(d, 2)]
    p = T.M(side * r, a)
    box, ents = sh.datum_axis(p, letter, side=side if T.o == "v" else side)
    return box


def keep_box(sh, box):
    S = sh.S
    return (box[0] / S - 0.5, box[1] / S - 0.5, box[2] / S + 0.5, box[3] / S + 0.5)


def frame_at(symbol, tol, x, y, leader_to=None, datums=None, diameter=False):
    f = {"symbol": symbol, "tolerance": tol, "x": x, "y": y}
    if leader_to is not None:
        f["leader_to"] = leader_to
    if datums:
        f["datums"] = datums
    if diameter:
        f["diameter"] = True
    return f


def req_dist(sh, rid, nominal, p1_on, p2_on, horizontal, label, layer="GEOMETRY"):
    sh.require(rid, "distance", nominal, [{"kind": "predicate", "type": "line", "region": line_region(sh, layer, p1_on, horizontal)},
                                          {"kind": "predicate", "type": "line", "region": line_region(sh, layer, p2_on, horizontal)}], label)


def req_count(sh, rid, n, reg, r, label):
    sh.require(rid, "count", None, [{"kind": "predicate", "type": "circle", "region": reg, "radius_min": r - 0.01, "radius_max": r + 0.01}],
               label, exact=n)


# ================================================================================================ WRH-007 housing
def wrh007():
    S = 2.0
    pid = "drive_housing"
    sh = Sheet("WRH-007", "DRIVE HOUSING", "A1", S)
    PA = place(sh, "p_drive_housing_sec_a", 185, 330)
    T = Turned(sh, PA, pid, datum=-30.0, skip_levels={-34.0}, skip_d={140.0, 154.4})
    T.diameters()
    T.levels()
    lbl(sh, "E-E", (185, top_of(sh, PA, "p_drive_housing_sec_a", T)))
    keep = [keep_box(sh, datum_on_dia(sh, T, 128.0, "B", side=1))]
    # O-ring groove (ISO 3601-2 face seal, 5.33 cross-section)
    sh.leader_up([PA(-73.6, -32.0), PA(-100, 25), PA(-108, 25)], ["O-RING GROOVE " + DIAM + "140 / " + DIAM + "154.4", "DEPTH 4 (ISO 3601-2, 5.33)"], side=-1)
    # rail lands: faces 192 apart, M3 rows
    sh.dim_lin(PA(-96, -250), PA(96, -250), base=PA(0, -250), angle=0, tol=(0.05, 0.05))
    sh.dim_lin(PA(96, -460), PA(96, -160), base=PA(124, 0), angle=90, text="12× 25 (= <>)")
    sh.dim_lin(PA(96, -480), PA(96, -460), base=PA(124, 0), angle=90)
    sh.leader_up([PA(-97.0, -460.0), PA(-150, -400), PA(-158, -400)], ["2 × 13× M3-6H " + DEPTH + "8", "RAIL MGN12, PITCH 25"], side=-1)
    sh.leader_up([PA(-84, -18), PA(-110, -60), PA(-118, -60)], ["DN63CF FLANGE FACE", "KNIFE EDGE ISO 3669 (NOT DRAWN)"], side=-1)
    # view B from above, view D from below (reference arrows), view C from +y
    arrow_ref(sh, PA(-100, 30), (0, -1), "F")
    arrow_ref(sh, PA(-100, -520), (0, 1), "H")
    PB = place(sh, "p_drive_housing_top", 585, 465)
    view_label(sh, PB, "p_drive_housing_top", "F", above=10)
    sh.cutting_plane(PB(0, -142), PB(0, 142), "E", (-1, 0)) if False else sh.cutting_plane(PB(-142, 0), PB(142, 0), "E", (0, 1))
    hole_callouts(sh, PB, pid, "p_drive_housing_top", k=1.0)
    PD = place(sh, "p_drive_housing_bottom", 585, 225)
    view_label(sh, PD, "p_drive_housing_bottom", "H", above=10)
    hole_callouts(sh, PD, pid, "p_drive_housing_bottom", flip_y=False)
    arrow_ref(sh, PA(130, -250), (-1, 0), "C") if False else None
    PC = place(sh, "p_drive_housing_back", 395, 330)
    view_label(sh, PC, "p_drive_housing_back", "G", above=16)
    arrow_ref(sh, PB(90, 150), (0, -1), "G")
    # view C: window and box mounting (u = -x, v = z)
    sh.dim_lin(PC(-60, -300), PC(60, -300), base=PC(0, -290), angle=0)
    sh.dim_lin(PC(60, -440), PC(60, -300), base=PC(80, 0), angle=90)
    sh.dim_lin(PC(-120, -30), PC(-60, -300), base=PC(-150, 0), angle=90)
    sh.dim_lin(PC(-70, -455), PC(70, -455), base=PC(0, -470), angle=0)
    sh.dim_lin(PC(-70, -455), PC(-70, -285), base=PC(-95, 0), angle=90)
    sh.dim_lin(PC(-120, -30), PC(-70, -285), base=PC(-165, 0), angle=90)
    sh.dim_lin(PC(-120, -30), PC(0, -232), base=PC(-180, 0), angle=90)
    sh.leader_up([PC(72.0, -283.0), PC(100, -250), PC(108, -250)], ["4× M5-6H " + DEPTH + "8"], side=1)
    sh.leader_up([PC(1.5, -230.5), PC(30, -205), PC(38, -205)], ["M3-6H " + DEPTH + "8"], side=1)
    for (x, z) in ((-70, -455), (70, -455), (-70, -285), (70, -285)):
        sh.thread_ends(PC, -x, z, 5.0)
    sh.thread_ends(PC, 0, -232, 3.0)
    sh.notes = std_notes(["Material Al 6061-T6 (EN AW-6061 T6), stress relieved after rough machining.",
                          "Flange top face (datum A) seals on the O-ring against the transfer-chamber floor.",
                          "Rail lands: rails HIWIN MGN12R320 (WRH-006 item 39) bolted with ISO 4762 M3 × 8, both rails aligned to datum B.",
                          "Window 120 × 140 for the motor and encoder cables to the electronics box (WRH-016)."])
    mcp = {"datums": [{"letter": "A", "x": PA(-120, -30)[0], "y": PA(-120, -30)[1], "flip": True}],
           "frames": [frame_at("flatness", 0.02, PA(-200, 40)[0], PA(-200, 40)[1], leader_to=PA(-125, -30)),
                      frame_at("parallelism", 0.05, PA(-210, -520)[0], PA(-210, -520)[1], leader_to=PA(-115, -480), datums=["A"]),
                      frame_at("symmetry", 0.05, PA(12, -272)[0], PA(12, -272)[1], datums=["B"])],
           "textures": [{"x": PA(90, -30)[0], "y": PA(90, -30)[1], "ra": 0.8, "machining": "required"},
                        {"x": PA(60, -150)[0], "y": PA(60, -150)[1], "ra": 0.8, "machining": "required", "leader_to": PA(96, -150)}],
           "general_texture": {"ra": 3.2, "machining": "required"},
           "title": title(pid, "WRH-007", "1:2"), "keep_out": keep}
    R = sh.require
    req_dist(sh, "H1", 260.0, PA(-130, -38), PA(130, -38), False, "drive_d = 260 (flange OD)")
    req_dist(sh, "H2", 480.0, PA(0, 0) if False else PA(50, 0), PA(110, -480), True, "housing height 480 (floor to bottom plate)")
    req_count(sh, "H3", 8, region(PB, -135, -135, 135, 135, 1), CLR[8] / 2, "8 flange screw holes 9 (ISO 4762 M8, PCD 236)")
    return sh, mcp


# ================================================================================================ WRH-008 bottom plate, cover
def wrh008():
    S = 1.0
    sh = Sheet("WRH-008", "BOTTOM PLATE AND BEARING COVER", "A2", S)
    PA = place(sh, "p_bottom_plate_sec_a", 180, 345)
    T = Turned(sh, PA, "bottom_plate", datum="min")
    T.diameters()
    T.levels()
    lbl(sh, "E-E", (180, top_of(sh, PA, "p_bottom_plate_sec_a", T)))
    keep = [keep_box(sh, datum_on_dia(sh, T, 26.0, "B", side=1))] if 26.0 in T.dimpos else []
    arrow_ref(sh, PA(0, -500), (0, 1), "F")
    PB = place(sh, "p_bottom_plate_bottom", 180, 175)
    view_label(sh, PB, "p_bottom_plate_bottom", "F", above=6)
    sh.cutting_plane(PB(-128, 0), PB(128, 0), "E", (0, 1))
    hole_callouts(sh, PB, "bottom_plate", "p_bottom_plate_bottom")
    # bearing cover, 2:1
    k = 2.0
    PC = place(sh, "p_bearing_cover_sec_a", 470, 360, k=k)
    T2 = Turned(sh, PC, "bearing_cover", k=k)
    T2.diameters()
    T2.levels()
    lbl(sh, "ITEM 3: BEARING COVER, E-E (2:1)", (470, top_of(sh, PC, "p_bearing_cover_sec_a", T2)))
    PT = place(sh, "p_bearing_cover_top", 470, 250, k=k)
    lbl(sh, "ITEM 3: VIEW FROM ABOVE (2:1)", (470, top_of(sh, PT, "p_bearing_cover_top")))
    hole_callouts(sh, PT, "bearing_cover", "p_bearing_cover_top", k=k, only_visible=False)
    sh.notes = std_notes(["Item 2: bearing seat " + DIAM + "26 H7 for 2 × 6000 (ISO 15), fixed end of the ball screw.",
                          "Item 3 clamps the outer rings of the 6000 pair; screws ISO 4762 M3 × 8."])
    rows = [["3", "1", "Bearing cover", "WRH-006 item 3", "Al 6061-T6"], ["2", "1", "Bottom plate with screw support", "WRH-006 item 2", "Al 6061-T6"]]
    m2, m3 = mass_of("bottom_plate"), mass_of("bearing_cover")
    t = title("bottom_plate", "WRH-008", "1:1, 2:1")
    t.update(title="BOTTOM PLATE AND BEARING COVER", subtitle="Drive unit WRH-006, items 2 and 3",
             mass=(f"{m2:.3f} / {m3:.4f} kg" if m2 and m3 else "-"), material="Al 6061-T6")
    mcp = {"datums": [{"letter": "A", "x": PA(-100, -476)[0], "y": PA(-100, -476)[1], "flip": True}],
           "frames": [frame_at("flatness", 0.02, PA(-118, 0)[0], PA(0, -468)[1], leader_to=PA(-100, -476))],
           "general_texture": {"ra": 3.2, "machining": "required"}, "title": t, "parts": rows, "keep_out": keep}
    req_dist(sh, "P1", 236.0, PA(-118, -490), PA(118, -490), False, "bottom plate OD 236 (foot of the housing)")
    return sh, mcp


# ================================================================================================ carriage bodies
def carriage(sid, pid, title_, size, extra_views=("top",), notes=(), datum_d=None, face=None, inner_out=()):
    S = 1.0
    sh = Sheet(sid, title_, size, S)
    bb = VIEWS[f"p_{pid}_sec_a"]["bbox"]
    h = bb[3] - bb[1]
    W, H = sh.W, sh.H
    cy = H - 60 - h / 2 - (40 if size == "A1" else 30)
    PA = place(sh, f"p_{pid}_sec_a", 190, cy)
    T = Turned(sh, PA, pid, datum="max", inner_outside=inner_out)
    T.diameters()
    T.levels()
    lbl(sh, "E-E", (190, cy + h / 2 + 10 + 7.5 * T.n_up + 8))
    keep = []
    if datum_d and datum_d in T.dimpos:
        keep.append(keep_box(sh, datum_on_dia(sh, T, datum_d, "B", side=1)))
    Pv = {}
    xs = {"top": (190, cy - h / 2 - 140), "bottom": (450, cy), "side": (660 if size == "A1" else 450, cy)}
    for v in extra_views:
        vb = VIEWS[f"p_{pid}_{v}"]["bbox"]
        cx_, cy_ = xs[v]
        if v == "top":
            cy_ = cy - h / 2 - 60 - (vb[3] - vb[1]) / 2
        P_ = place(sh, f"p_{pid}_{v}", cx_, cy_)
        Pv[v] = P_
        letter = {"top": "F", "bottom": "G", "side": "H"}[v]
        view_label(sh, P_, f"p_{pid}_{v}", letter, above=8)
        if v in ("top", "bottom"):
            hole_callouts(sh, P_, pid, f"p_{pid}_{v}")
    if "top" in Pv:
        arrow_ref(sh, PA(0, bb[3]), (0, -1), "F")
        sh.cutting_plane(Pv["top"](-92, 0), Pv["top"](92, 0), "E", (0, 1))
    if "bottom" in Pv:
        arrow_ref(sh, PA(0, bb[1]), (0, 1), "G")
    if "side" in Pv:
        arrow_ref(sh, PA(bb[2], (bb[1] + bb[3]) / 2), (-1, 0), "H")
    sh.notes = std_notes(list(notes))
    zt = bb[3]
    mcp = {"datums": [{"letter": "A", "x": PA(-60, zt)[0], "y": PA(-60, zt)[1], "flip": True}],
           "general_texture": {"ra": 3.2, "machining": "required"},
           "title": title(pid, sid, "1:1"), "keep_out": keep, "frames": [], "textures": []}
    req_dist(sh, "C1", bb[3] - bb[1], PA(-70, bb[3]), PA(-70, bb[1]), True, f"{pid}: height {bb[3] - bb[1]:g}")
    return sh, mcp, PA, Pv, T


def wrh009():
    sh, mcp, PA, Pv, T = carriage("WRH-009", "carriage_upper", "Z CARRIAGE, UPPER BODY", "A1", ("top", "bottom", "side"),
                                  ["Material Al 6061-T6. Bore " + DIAM + "140 H7 takes the KBM-35 stator (bonded, Kollmorgen KBM installation instructions).",
                                   "Guide-block pads: MGN12H blocks (WRH-006 item 40), 4× M3 each on 20 × 20.",
                                   "Home flag 1.5 thick runs in the 5 mm slot of the EE-SX672 sensor.",
                                   "Retaining ring DIN 472 95 × 3 (WRH-006 item 56) under the 6012 in the groove " + DIAM + "99.5 × 3.15.",
                                   "Bearing and seal bores " + DIAM + "80, " + DIAM + "95, " + DIAM + "140: Ra 0.8."], datum_d=95.0, inner_out=(95.0,))
    P = Pv["side"]
    sh.dim_lin(P(-10, -194.7), P(10, -194.7), base=P(0, -215), angle=0)
    sh.dim_lin(P(10, -194.7), P(10, -174.7), base=P(30, 0), angle=90)
    sh.dim_lin(P(10, -136), P(10, -174.7), base=P(45, 0), angle=90)
    sh.leader_up([P(11.2, -173.5), P(40, -150), P(48, -150)], ["4× M3-6H " + DEPTH + "6"], side=1)
    for (y, z) in ((-10, -194.7), (10, -194.7), (-10, -174.7), (10, -174.7)):
        sh.thread_ends(P, y, z, 3.0)
    mcp["frames"] = [frame_at("circular_runout", 0.01, PA(-150, -120)[0], PA(-150, -120)[1], leader_to=PA(-47.5, -170), datums=["B"]),
                     frame_at("perpendicularity", 0.02, PA(-150, -300)[0], PA(-150, -300)[1], leader_to=PA(-83, -200), datums=["A"])]
    mcp["textures"] = []
    return sh, mcp


def wrh010():
    sh, mcp, PA, Pv, T = carriage("WRH-010", "carriage_mid", "Z CARRIAGE, THETA-1 BEARING PLATE", "A2", ("top",),
                                  ["Material Al 6061-T6. Bore " + DIAM + "78 H7 for the 61812 bearing (ISO 15).",
                                   "Counterbores from both sides: 8× from below to the upper body, 8× from above to the lower body."], datum_d=78.0)
    mcp["frames"] = [frame_at("parallelism", 0.02, PA(-150, -330)[0], PA(-150, -330)[1], leader_to=PA(-70, -305), datums=["A"])]
    return sh, mcp


def wrh011():
    sh, mcp, PA, Pv, T = carriage("WRH-011", "carriage_low", "Z CARRIAGE, LOWER BODY AND BEARING CAP", "A1", ("top", "bottom"),
                                  ["Item 6: bore " + DIAM + "110 H7 for the KBM-25 stator, " + DIAM + "55 H7 for the 6006 (theta-2 locating "
                                   "bearing), fitted from below; shoulder " + DIAM + "44 on the outer ring only.",
                                   "Item 54: spigot " + DIAM + "55 g6 clamps the 6006 outer ring; ball nut HIWIN R12-05K4-FSCDIN on 6× M4 "
                                   "(PCD 32) on the bottom face; 6× ISO 4762 M5 × 20 to item 6."], datum_d=55.0)
    PC = place(sh, "p_carriage_cap_sec_a", 660, 420)
    T2 = Turned(sh, PC, "carriage_cap", datum="min")
    T2.diameters()
    T2.levels()
    lbl(sh, "ITEM 54: BEARING CAP, E-E", (660, top_of(sh, PC, "p_carriage_cap_sec_a", T2)))
    PD = place(sh, "p_carriage_cap_bottom", 660, 250)
    view_label(sh, PD, "p_carriage_cap_bottom", "ITEM 54: J", above=8)
    arrow_ref(sh, PC(-60, -440), (0, 1), "J")
    hole_callouts(sh, PD, "carriage_cap", "p_carriage_cap_bottom")
    mcp["parts"] = [["54", "1", "Z carriage, bearing cap", "WRH-006 item 54", "Al 6061-T6"],
                    ["6", "1", "Z carriage, lower body", "WRH-006 item 6", "Al 6061-T6"]]
    mcp["title"]["title"] = "Z CARRIAGE, LOWER BODY AND BEARING CAP"
    mcp["title"]["subtitle"] = "Drive unit WRH-006, items 6 and 54"
    m6, m54 = mass_of("carriage_low"), mass_of("carriage_cap")
    mcp["title"]["mass"] = f"{m6:.3f} / {m54:.3f} kg" if m6 and m54 else "-"
    mcp["frames"] = [frame_at("circular_runout", 0.01, PA(-160, -350)[0], PA(-160, -350)[1], leader_to=PA(-55, -380), datums=["B"]),
                     frame_at("concentricity", 0.02, PA(-160, -420)[0], PA(-160, -420)[1], leader_to=PA(-27.5, -410), datums=["B"], diameter=True)]
    return sh, mcp


# ================================================================================================ shafts
def zone_marks(sh, T, zones, r, labels_side=1):
    """Limits of shaft zones with different fits: narrow lines across the contour (ISO 128-24 01.1) and zone
    letters; returns the notes lines."""
    S = sh.S
    for (name, a0, a1, fit, what) in zones:
        for a in (a0, a1):
            sh.line(T.M(r - 1.5, a), T.M(r + 1.5, a), "THIN")
            sh.line(T.M(-r - 1.5, a), T.M(-r + 1.5, a), "THIN")
        p = T.M(labels_side * (r + 4.0 * S), (a0 + a1) / 2)
        sh.text(name, p, h=3.5, align="MIDDLE_CENTER", move=0)
    return [f"Zone {n} ({DIAM}{2 * r:g} {fit}, {what}): {abs(a1 - a0):.2f} long, from {a0:.2f} to {a1:.2f} on the drive axis z."
            for (n, a0, a1, fit, what) in zones]


def wrh012():
    S = 1.0
    pid = "shaft1"
    sh = Sheet("WRH-012", "THETA-1 HOLLOW SHAFT", "A2", S)
    PA = place(sh, "p_shaft1_sec_a", 245, 290)
    lbl(sh, "E-E", (150, 290 + 40 + 22))
    T = Turned(sh, PA, pid, orient="h", datum=40.0, skip_d={60.0, 62.0})
    T.diameters()
    T.levels()
    # 60 mm seats: k5 for the bearings, h6 for the hubs
    zones = [("Z1", -305.0, -295.0, "k5", "61812 inner ring"), ("Z2", -272.8, -200.37, "h6", "encoder and rotor hubs"),
             ("Z3", -180.0, -162.0, "k5", "6012 inner ring")]
    sh.dim_lin(T.M(-31, -110), T.M(31, -110), base=T.M(0, -110), angle=90, text=DIAM + "<> g6")
    sh.dim_lin(T.M(-30, -236), T.M(30, -236), base=T.M(0, -236), angle=90, text=DIAM + "<> h6")
    sh.dim_lin(T.M(-30, -171), T.M(30, -171), base=T.M(0, -171), angle=90, text=DIAM + "<> k5")
    T.dimpos[60.0] = (30.0, -171.0)
    znotes = zone_marks(sh, T, zones, 30.0, labels_side=1)
    for (n, a0, a1, f, w) in zones:
        sh.dim_lin(T.M(30, a0), T.M(30, a1), base=T.M(-52, 0), angle=0)
    keep = []
    PB = place(sh, "p_shaft1_end_t", 515, 300)
    view_label(sh, PB, "p_shaft1_end_t", "F", above=8)
    arrow_ref(sh, T.M(0, 48), (-1, 0), "F")
    hole_callouts(sh, PB, pid, "p_shaft1_end_t", only_visible=False, prefs=(135.0, -135.0))
    PC = place(sh, "p_shaft1_end_b", 110, 150)
    view_label(sh, PC, "p_shaft1_end_b", "G", above=8)
    arrow_ref(sh, T.M(0, -305), (1, 0), "G")
    hole_callouts(sh, PC, pid, "p_shaft1_end_b")
    sh.notes = std_notes(["Material 17-4PH (1.4542), condition H1150, magnetic: return path of the outer seal (WRH-015).",
                          "Seal surface " + DIAM + "62 g6 under the pole teeth: Ra 0.4, no lead, no scratches. Datum A: axis of the 6012 seat (zone Z3)."] + znotes)
    t = title(pid, "WRH-012", "1:1")
    t["material"] = MAT["SS630"]
    mcp = {"frames": [frame_at("circular_runout", 0.01, T.M(-60, -120)[0], T.M(-60, -120)[1], leader_to=T.M(-31, -150), datums=["A"]),
                      frame_at("perpendicularity", 0.01, T.M(-60, 0)[0], T.M(-60, 0)[1], leader_to=T.M(-37, 40), datums=["A"])],
           "textures": [{"x": T.M(-31, -100)[0], "y": T.M(-31, -100)[1], "ra": 0.4, "machining": "required", "process": "ground"}],
           "general_texture": {"ra": 1.6, "machining": "required"}, "title": t, "keep_out": keep}
    # datums A and B on the two bearing seats (common axis A-B), on the upper contour, frame above
    mcp["datums"] = [{"letter": "A", "x": T.M(-30, -176)[0], "y": T.M(-30, -176)[1], "flip": True}]
    req_dist(sh, "S1", 353.0, T.M(10, -305), T.M(35, 48), False, "shaft1 length: z -305 to 48")
    return sh, mcp


def wrh013():
    S = 1.0
    pid = "shaft2"
    sh = Sheet("WRH-013", "THETA-2 SHAFT", "A2", S)
    PA = place(sh, "p_shaft2_front", 280, 300, hidden=True)
    T = Turned(sh, PA, pid, orient="h", datum="min", skip_d={30.0})
    T.levels()
    zones = [("Z1", -413.0, -400.0, "k5", "6006 inner ring"), ("Z2", -389.8, -331.27, "h6", "encoder and rotor hubs"),
             ("Z3", -300.0, -293.0, "k5", "61806 inner ring"), ("Z4", -175.0, -168.0, "k5", "61806 inner ring"),
             ("Z5", -159.0, -146.0, "g6", "inner seal, Ra 0.4"), ("Z6", 60.0, 68.0, "h6", "pulley P1")]
    sh.dim_lin(T.M(-15, -240), T.M(15, -240), base=T.M(0, -240), angle=90, text=DIAM + "<> (FITS: ZONES Z1-Z6)")
    znotes = zone_marks(sh, T, zones, 15.0, labels_side=1)
    for i, (n, a0, a1, f, w) in enumerate(zones):
        sh.dim_lin(T.M(15, a0), T.M(15, a1), base=T.M(-32 - 8 * (i % 2), 0), angle=0)
    PB = place(sh, "p_shaft2_end_b", 110, 160)
    view_label(sh, PB, "p_shaft2_end_b", "F", above=8)
    arrow_ref(sh, T.M(0, -413), (1, 0), "F")
    hole_callouts(sh, PB, pid, "p_shaft2_end_b")
    sh.notes = std_notes(["Material 17-4PH (1.4542), condition H1150, magnetic: return path of the inner seal (WRH-015).",
                          "Shaft not sectioned (ISO 128-44); the end clamp thread shown hidden."] + znotes)
    t = title(pid, "WRH-013", "1:1")
    t["material"] = MAT["SS630"]
    mcp = {"datums": [{"letter": "A", "x": T.M(-15, -406.5)[0], "y": T.M(-15, -406.5)[1], "flip": True}],
           "frames": [frame_at("circular_runout", 0.01, T.M(-45, -140)[0], T.M(-45, -140)[1], leader_to=T.M(-15, -152), datums=["A"])],
           "general_texture": {"ra": 1.6, "machining": "required"}, "title": t}
    req_dist(sh, "S1", 30.0, T.M(15, 0), T.M(-15, 0), True, "shaft2 diameter 30 (bearing bores 6006 / 61806)")
    return sh, mcp


# ================================================================================================ small parts (collective)
SMALL = [("rotor1_hub", "fit to the KBM-35 rotor bore " + DIAM + "65.012"), ("rotor2_hub", "fit to the KBM-25 rotor bore " + DIAM + "50.012"),
         ("enc1_hub", "seat of the MRA080 ring"), ("enc2_hub", "seat of the MRA049 ring"),
         ("spacer1", ""), ("spacer1b", ""), ("spacer2", ""), ("sleeve_61806_1", "outer rings of 2 × 61806"),
         ("shaft1_clamp", ""), ("shaft2_clamp", ""), ("standoff1", "")]


def wrh014():
    S = 1.0
    sh = Sheet("WRH-014", "HUBS, SPACERS, CLAMPS AND STANDOFFS", "A1", S)
    cells = [(110 + 165 * (i % 4), 500 - 150 * (i // 4)) for i in range(11)]
    rows = []
    keep = []
    for (pid, note), (cx, cy) in zip(SMALL, cells):
        n = ITEM_NO[pid]
        prof = PROF[pid]
        if pid == "standoff1":
            P_ = place(sh, "p_standoff1_front", cx, cy, hidden=True)
            x0, y0 = 23.55, 0
            sh.dim_lin(P_(x0 - 5, -500), P_(x0 + 5, -500), base=P_(x0, -508), angle=0, text=DIAM + "<>")
            sh.dim_lin(P_(x0 + 5, -540), P_(x0 + 5, -500), base=P_(x0 + 14, 0), angle=90)
            sh.leader_up([P_(x0 + 2.1, -502), P_(x0 + 22, -490), P_(x0 + 28, -490)], ["M5-6H " + DEPTH + "10", "BOTH ENDS"], side=1)
        else:
            k = 2.0 if prof["bbox"][3] - prof["bbox"][0] < 50 else 1.0
            P_ = place(sh, f"p_{pid}_sec_a", cx - (25 if pid.endswith("clamp") else 0), cy, k=k)
            T = Turned(sh, P_, pid, k=k)
            T.diameters()
            T.levels()
            if pid.endswith("clamp"):
                kk = 0.6 if pid == "shaft1_clamp" else 1.0
                PT = place(sh, f"p_{pid}_top", cx + 45, cy, k=kk)
                hole_callouts(sh, PT, pid, f"p_{pid}_top", k=kk, ang_dim=False, lead_r=8.0)
                rh = (5.5 if pid == "shaft1_clamp" else 4.5) / 2 * kk
                c0 = PT(0, 0)
                req_count(sh, f"K{n}", 3, [c0[0] - 40, c0[1] - 40, c0[0] + 40, c0[1] + 40], rh,
                          f"item {n}: 3 clearance holes " + ("5.5 (M5)" if pid == "shaft1_clamp" else "4.5 (M4)"))
        sc = "1:1" if pid == "standoff1" or (prof["bbox"][3] - prof["bbox"][0] >= 50) else "2:1"
        lbl(sh, f"ITEM {n} ({sc})", (cx, cy + 58))
        q = next(q for (nn, q, d, r, m, ids) in DRIVE_ITEMS if nn == n)
        rows.append([str(n), str(q), prof["label"], note[:24] if note else "WRH-006", "Al 6061-T6" if prof["material"] == "Al6061-T6" else "SS 304"])
    rows.sort(key=lambda r: -int(r[0]))
    sh.notes = std_notes(["Hub and spacer stacks are clamped axially by items 17 and 18; faces parallel within 0.01.",
                          "Rotor hubs: diametral clearance to the rotor bore 0.02 to 0.05 for the bonded joint (design value; confirm with the Kollmorgen KBM installation instructions).",
                          "Scales: 2:1 where marked, others 1:1."])
    t = {"title": "HUBS, SPACERS, CLAMPS AND STANDOFFS", "subtitle": "Drive unit WRH-006, items 9 to 18 and 20", "drawing_no": "WRH-014",
         "scale": "1:1, 2:1", "material": "see parts list", "mass": "see WRH-006", "tolerances": "ISO 2768-m, tolerancing ISO 8015",
         "texture": "Ra 1.6 general", "doctype": "Collective drawing"}
    mcp = {"title": t, "parts": rows, "general_texture": {"ra": 1.6, "machining": "required"}, "keep_out": keep}
    return sh, mcp


# ================================================================================================ seal parts
def wrh015():
    S = 0.5
    sh = Sheet("WRH-015", "MAGNETIC-FLUID SEAL PARTS", "A2", S)
    keep = []
    rows = []
    for (pid, cx, cy, sd, tz) in (("seal1_pole_a", 125, 345, DRV["seal1"], DRV["tooth_z1"]), ("seal2_pole_a", 330, 345, DRV["seal2"], DRV["tooth_z2"])):
        P_ = place(sh, f"p_{pid}_sec_a", cx, cy)
        T = Turned(sh, P_, pid, skip_d={2 * (sd["ri"] + DRV["tooth"]["h"])}, inner_outside={2 * sd["ri"]})
        T.only = [sd["z0"] + sd["pole"]]
        T.diameters()
        T.levels()
        n = ITEM_NO[pid]
        lbl(sh, f"ITEM {n} (2:1)", (cx, top_of(sh, P_, f"p_{pid}_sec_a", T)))
        # detail of the teeth, 20:1
        kd = 10.0
        clip = VIEWS[f"p_{pid}_det"]["clip"]
        PD = place(sh, f"p_{pid}_det", cx - 20, 175, k=kd)
        letter = "X" if pid.startswith("seal1") else "Y"
        lbl(sh, f"{letter} (20:1)", (cx - 20, top_of(sh, PD, f"p_{pid}_det")))
        sh.detail_circle(P_(sd["ri"] + 0.6, sd["z0"] + sd["pole"] / 2), 4.0, letter, ang=-60.0)
        z0 = sd["z0"]
        rt = sd["ri"]
        rr = rt + DRV["tooth"]["h"]
        t0 = z0 + tz[0]
        w, g = DRV["tooth"]["w"], DRV["tooth"]["slot"]
        zt = z0 + tz[-1]                                       # top tooth: width, slot below it, margin above
        sh.dim_lin(PD(rt, zt), PD(rt, zt + w), base=PD(rt - 0.25, 0), angle=90, k=kd)
        sh.dim_lin(PD(rt, zt - g), PD(rt, zt), base=PD(rt - 0.62, 0), angle=90, k=kd)
        sh.dim_lin(PD(rt, zt + w), PD(rr, z0 + sd["pole"]), base=PD(rt - 0.99, 0), angle=90, k=kd)
        sh.dim_lin(PD(rt, t0), PD(rr, t0 - 0.0), base=PD(0, z0 - 0.15), angle=0, k=kd)
        sh.text(f"{sd['teeth']} TEETH, PITCH {w + g:.1f}", PD(rr + 1.5, z0 + sd["pole"] / 2), h=3.5, align="MIDDLE_LEFT", move=0)
        rows.append([str(n), "4" if n == 21 else "2", PROF[pid]["label"] + (" (outer seal)" if n == 21 else " (inner seal)"), "-", "SS 430"])
    for (pid, cx, cy) in (("seal1_magnet", 125, 265), ("seal2_magnet", 330, 265)):
        P_ = place(sh, f"p_{pid}_sec_a", cx, cy)
        T = Turned(sh, P_, pid)
        T.diameters()
        T.levels()
        n = ITEM_NO[pid]
        lbl(sh, f"ITEM {n} (2:1)", (cx, top_of(sh, P_, f"p_{pid}_sec_a", T)))
        rows.append([str(n), "1", PROF[pid]["label"] + (" (outer seal)" if n == 22 else " (inner seal)"), "axially magnetised", "NdFeB N42"])
        ro = DRV["seal1" if pid.startswith("seal1") else "seal2"]["ro"]
        zm = PROF[pid]["bbox"][2] + 1.0
        req_dist(sh, f"M{n}", 2 * ro, P_(-ro, zm), P_(ro, zm), False, f"item {n}: magnet ring OD {2 * ro:g} = pole piece OD")
    rows.sort(key=lambda r: -int(r[0]))
    sh.notes = std_notes([f"Seal gap {D['seal_gap']:g} radial between tooth tips and shaft (WRH-012 / WRH-013, 17-4PH): tooth tip "
                          "diameters are the shaft diameter + 0.2.",
                          "Teeth: rectangular, width 0.2, slot 0.4, height 0.8 (tooth = 2 × gap, slot = 4 × gap; J. Magnetics, Korean "
                          "Magnetics Society, koreascience JAKO201713842135044).",
                          "Pole pieces ferritic 430, magnets sintered NdFeB N42 Ni-Cu-Ni, magnetised axially, both seals N facing up.",
                          "Ferrofluid: vacuum grade, low vapour pressure, filled after assembly (supplier to select)."])
    t = {"title": "MAGNETIC-FLUID SEAL PARTS", "subtitle": "Drive unit WRH-006, items 21 to 24", "drawing_no": "WRH-015", "scale": "2:1, 20:1",
         "material": "see parts list", "mass": "see WRH-006", "tolerances": "ISO 2768-f, tolerancing ISO 8015", "texture": "Ra 0.8 general",
         "doctype": "Collective drawing"}
    mcp = {"title": t, "parts": rows, "general_texture": {"ra": 0.8, "machining": "required"}, "keep_out": keep}
    return sh, mcp


# ================================================================================================ electronics box
def wrh016():
    S = 1.0
    sh = Sheet("WRH-016", "ELECTRONICS BOX, LID AND STANDOFF", "A2", S)
    pid = "ebox"
    bb = VIEWS["p_ebox_back"]["bbox"]
    PB = place(sh, "p_ebox_back", 150, 255, hidden=True)
    lbl(sh, "ITEM 25: VIEW FROM THE LID SIDE, LID REMOVED", (150, 255 + 100 + 12))
    w = bb[2] - bb[0]
    h = bb[3] - bb[1]
    z0, z1 = bb[1], bb[3]
    # back view: u = -x, v = z
    sh.dim_lin(PB(-95, z0), PB(95, z0), base=PB(0, z0 - 12), angle=0)
    sh.dim_lin(PB(95, z0), PB(95, z1), base=PB(-110, 0), angle=90)
    sh.dim_lin(PB(-60, -440), PB(60, -440), base=PB(0, -448), angle=0)
    sh.dim_lin(PB(60, -440), PB(60, -300), base=PB(40, 0), angle=90)
    sh.dim_lin(PB(60, z0), PB(60, -440), base=PB(30, 0), angle=90)
    sh.dim_lin(PB(-70, -455), PB(70, -455), base=PB(0, -405), angle=0)
    sh.dim_lin(PB(70, -455), PB(70, -285), base=PB(20, 0), angle=90)
    sh.leader_up([PB(-71.9, -453), PB(-110, -470), PB(-118, -470)], ["4× " + DIAM + "5.5 THRU"], side=-1)
    PT = place(sh, "p_ebox_top", 150, 95, hidden=True)
    lbl(sh, "F", (150, 95 + 25 + 8))
    PS = place(sh, "p_ebox_side", 300, 255, hidden=True)
    lbl(sh, "G", (300, 255 + 100 + 22))
    sh.dim_lin(PS(110, z1), PS(160, z1), base=PS(0, z1 + 8), angle=0)
    sh.dim_lin(PS(135 - 10.25, -362), PS(135 + 10.25, -362), base=PS(0, -335), angle=0, text=DIAM + "<> THRU")
    sh.dim_lin(PS(160, z0), PS(160, -362), base=PS(172, 0), angle=90)
    # lid, 1:2
    kl = 0.5
    PL = place(sh, "p_ebox_lid_back", 470, 300, k=kl)
    lbl(sh, "ITEM 26: LID (1:2)", (470, 300 + 50 + 14))
    sh.dim_lin(PL(-95, -462), PL(95, -462), base=PL(0, -480), angle=0, k=kl)
    sh.dim_lin(PL(95, -462), PL(95, -262), base=PL(-120, 0), angle=90, k=kl)
    sh.leader_up([PL(-88.0, -455.0), PL(-130, -500), PL(-138, -500)], ["4× " + DIAM + "3.4 THRU"], side=-1)
    # box standoff
    PS2 = place(sh, "p_box_standoff1_side", 470, 175, k=2.0)
    lbl(sh, "ITEM 27: BOX STANDOFF (2:1)", (470, 175 + 30))
    sh.notes = std_notes(["Item 25 machined from solid Al 6061-T6, walls 3; corner bosses 8 × 8 with M3-6H " + DEPTH + "10 for the lid.",
                          "Board WRH-E01 on 4 hex spacers M3 × 10 (female-female) on the M3-6H bosses " + DIAM + "8 × 2 of the back wall.",
                          "Cable gland M20 × 1.5 (EN 62444) in the " + DIAM + "20.5 hole; motor and encoder cables through the window.",
                          "Item 27: end face machined to the housing radius R108 (saddle)."])
    rows = [["27", "4", "Box standoff", "WRH-006", "Al 6061-T6"], ["26", "1", "Electronics box lid", "WRH-006", "Al 6061-T6"],
            ["25", "1", "Electronics box", "WRH-006", "Al 6061-T6"]]
    t = {"title": "ELECTRONICS BOX, LID AND STANDOFF", "subtitle": "Drive unit WRH-006, items 25 to 27", "drawing_no": "WRH-016",
         "scale": "1:1, 1:2, 2:1", "material": "Al 6061-T6", "mass": f"{(mass_of('ebox') or 0):.3f} / {(mass_of('ebox_lid') or 0):.3f} kg",
         "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "Ra 3.2 general"}
    mcp = {"title": t, "parts": rows, "general_texture": {"ra": 3.2, "machining": "required"}}
    req_dist(sh, "B1", 190.0, PB(-95, -360), PB(95, -360), False, "box width 190 (board 170 + 2 x 10)")
    return sh, mcp



# ================================================================================================ WRH-006 drive assembly
def interior_point(loop):
    """A point well inside a polygon (grid search for the largest distance to the edges)."""
    from matplotlib.path import Path as MPath
    pts = loop[:-1] if loop[0] == loop[-1] else loop
    path = MPath(pts)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    best, bd = None, -1.0
    for i in range(1, 12):
        for j in range(1, 12):
            x = min(xs) + (max(xs) - min(xs)) * i / 12
            y = min(ys) + (max(ys) - min(ys)) * j / 12
            if not path.contains_point((x, y)):
                continue
            d = min(math.dist((x, y), q) for q in pts[:: max(1, len(pts) // 60)])
            if d > bd:
                best, bd = (x, y), d
    return best


def wrh006():
    S = 2.0
    sh = Sheet("WRH-006", "DRIVE UNIT ASSEMBLY", "A0", S)
    PA = place(sh, "dr_sec_a", 300, 450)
    lbl(sh, "A-A", (300, 450 + 176 + 30))
    # adjacent part: transfer-chamber floor (phantom), z -30 .. 0
    for z in (0.0, -30.0):
        sh.line(PA(-230, z), PA(-70, z), "PHANTOM")
        sh.line(PA(70, z), PA(230, z), "PHANTOM")
    sh.text("TRANSFER CHAMBER FLOOR (ADJACENT PART)", PA(-150, 6), h=2.5, align="BOTTOM_CENTER", move=40)
    PB = place(sh, "dr_sec_b", 860, 640)
    lbl(sh, "B-B", (860, 640 + 70 + 14))
    sh.cutting_plane(PA(-150, -205), PA(150, -205), "B", (0, -1))
    sh.cutting_plane(PB(-135, 0), PB(135, 0), "A", (0, 1))
    PC = place(sh, "dr_view_c", 640, 450, hidden=False)
    lbl(sh, "C", (640, 450 + 176 + 30))
    arrow_ref(sh, PA(140, -560), (-1, 0), "C")
    # functional dimensions: floor to the shafts and the stroke
    sh.dim_lin(PA(130, -30), PA(20, -480), base=PA(175, 0), angle=90)
    sh.dim_lin(PA(130, -30), PA(30, -636), base=PA(190, 0), angle=90, text="(<>)")
    sh.dim_lin(PA(-31, 48), PA(31, 48), base=PA(0, 85), angle=0, text=DIAM + "<>")
    # balloons: sectioned parts at an inside point, others at the centre of their outline
    v = VIEWS["dr_sec_a"]
    sec = {}
    for s_ in v["sections"]:
        pts = max((f[0] for f in s_["loops"]), key=lambda lp: abs(sum(lp[i][0] * lp[i - 1][1] - lp[i - 1][0] * lp[i][1] for i in range(len(lp)))))
        sec.setdefault(s_["part"], pts)
    brg = {b["part"]: b["box"] for b in v["bearings"]}
    bbx = DRV["bbox"]
    left, right, side_c, side_b = [], [], [], []
    for (n, q, des, ref, mat, ids) in DRIVE_ITEMS:
        tgt = None
        if n == 44:                                        # slot sensor: seen only in B-B, between carriage and tube
            side_b.append((n, (0.0, 92.0)))
            continue
        if n == 45:                                        # board inside the box: note 8
            continue
        for pid in ids:
            if pid in sec:
                tgt = interior_point(sec[pid])
                if tgt and tgt[0] < 0 and any(pid2 in sec for pid2 in ids):
                    pass
                break
            if pid in brg:
                b = brg[pid]
                tgt = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
                break
        if tgt is None:
            for pid in ids:
                if pid in v["parts"] and pid in bbx:
                    b = bbx[pid]
                    hidden = b[4] > 108.0 and max(abs(b[0]), abs(b[3])) < 108.0 and b[2] > -480.0 and b[5] < -45.0   # behind the tube
                    if b[4] > 0 and b[1] > -40 and not hidden:   # behind the cutting plane and seen in A-A
                        tgt = ((b[0] + b[3]) / 2, (b[2] + b[5]) / 2)
                        break
        if tgt is None:
            for pid in ids:
                if pid in bbx:
                    b = bbx[pid]
                    side_c.append((n, ((b[1] + b[4]) / 2, (b[2] + b[5]) / 2)))
                    break
            continue
        (left if tgt[0] < 0 else right).append((n, tgt))

    def column(items, x_paper, P):
        items = sorted(items, key=lambda it: -P(*it[1])[1])
        ys = [P(*t)[1] / S for _, t in items]
        top, bot = 815.0, 70.0
        gap = 11.5
        # spread from the target heights, keeping the gap, inside [bot, top]
        out = []
        for i, y in enumerate(ys):
            y = min(y, top - i * 0.0)
            if out and y > out[-1] - gap:
                y = out[-1] - gap
            out.append(y)
        if out and out[-1] < bot:
            shift = bot - out[-1]
            out = [y + shift for y in out]
            for i in range(len(out) - 2, -1, -1):
                if out[i] > top - (0 if i == 0 else 0):
                    out[i] = min(out[i], top)
        for (n, t), y in zip(items, out):
            balloon(sh, n, (x_paper * S, y * S), P(*t))
    column(left, 170.0, PA)
    column(right, 430.0, PA)
    column(side_c, 760.0, PC)
    for (n, t) in side_b:
        balloon(sh, n, (PB(*t)[0] + 40 * S, PB(*t)[1] + 95 * S), PB(*t))
    parts = [[str(n), str(q), des, ref, mat] for (n, q, des, ref, mat, ids) in DRIVE_ITEMS]
    m_drive = sum(MP[g]["mass_kg"] for g in ("drive", "bellows", "drive_z", "theta1", "theta2") if g in MP)
    sh.notes = ["1  Drive unit drawn at Z low (bellows 91 long); Z stroke 10 up (bellows 81). Theta-1 = theta-2 = 0.",
                "2  Vacuum side above the magnetic-fluid seals (items 21 to 24) and inside the bellows (item 28); motors, encoders, "
                "bearings and the Z axis are on the atmosphere side.",
                "3  Assembly order: housing (1) to the chamber floor with items 46 through the foot notches; carriage, shafts and "
                "seals from below; bottom plate (2) last. Electronics box (25) after the housing screws at 67.5 and 112.5 deg.",
                "4  Hub stacks on the shafts clamped axially by the end clamps 17 and 18 (friction drive of the hubs).",
                "5  Fasteners, shafts, rails, guide blocks, ball screw, coupling and the purchased motor parts not sectioned "
                "(ISO 128-44); bearings in simplified representation (ISO 8826-1).",
                "6  Interference and clearances over all poses: cad/checks.json (drive section).",
                f"7  Mass of the drive unit from the CAD: {m_drive:.1f} kg.",
                "8  Item 45 (board WRH-E01) inside the electronics box 25, on 4 hex spacers M3 × 10."]
    mcp = {"title": {"title": "DRIVE UNIT ASSEMBLY", "subtitle": "Bellows-sealed Z, coaxial magnetic-fluid seals, frameless motors",
                     "drawing_no": "WRH-006", "scale": "1:2", "material": "see parts list", "mass": f"{m_drive:.1f} kg",
                     "doctype": "Assembly drawing", "tolerances": "ISO 2768-m, tolerancing ISO 8015", "texture": "see part drawings"},
           "parts": parts, "notes_width": 74}
    sh.require("D1", "distance", 450.0, [{"kind": "predicate", "type": "line", "layer": "PHANTOM", "region": region(PA, -231, -30.1, -69, -29.9, 0.1)},
                                         {"kind": "predicate", "type": "line", "region": line_region(sh, "GEOMETRY", PA(110, -480))}],
               "floor underside z = -30 to the housing foot z = -480")
    return sh, mcp


SHEETS = {"WRH-006": wrh006, "WRH-007": wrh007, "WRH-008": wrh008, "WRH-009": wrh009, "WRH-010": wrh010, "WRH-011": wrh011,
          "WRH-012": wrh012, "WRH-013": wrh013, "WRH-014": wrh014, "WRH-015": wrh015, "WRH-016": wrh016}


def main(ids):
    for sid in ids:
        sh, mcp = SHEETS[sid]()
        finish_sheet(sid, sh, mcp)


if __name__ == "__main__":
    main(sys.argv[1:] or list(SHEETS))
