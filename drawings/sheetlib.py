"""Drawing-sheet library: ISO 128 lines, ISO 129-1 dimensions, ISO 128-50 hatching, ISO 3098 lettering, on the
views projected from the FreeCAD model (cad/proj/views.json).

Model space holds the views at true size (mm). The sheet (frame and ISO 7200 title block) is a paper-space layout
whose viewport shows model space at the sheet scale 1:S; every annotation size is a paper size times S
(DIMSCALE = LTSCALE = S). Detail views are copies scaled by k in model space, dimensioned with DIMLFAC = 1/k so
the dimension text gives the true size.

Line types (ISO 128-20, element lengths from Table 3 with d = the line width):
  GEOMETRY  01.2 continuous wide 0.50     visible outlines, edges, ends of cutting planes
  HIDDEN    02.1 dashed narrow 0.25       dash 12d = 3.0, gap 3d = 0.75
  CENTER    04.1 long-dash dotted narrow  long dash 24d = 6.0, gap 0.75, dot, gap 0.75
  PHANTOM   05.1 long-dash double-dotted narrow, adjacent parts and the wafer outline
  DIM, HATCH, THIN  01.1 continuous narrow 0.25 (dimensions, hatching, thread roots, view limits)
  TEXT      lettering ISO 3098 type B (osifont), h 3.5 with d = 0.35; titles h 5 / 7
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import ezdxf
from ezdxf.enums import TextEntityAlignment

ROOT = Path(__file__).resolve().parents[1]
CAD = ROOT / "cad"
sys.path.insert(0, str(CAD))
import design  # noqa: E402

D = design.D
VIEWS = json.loads((CAD / "proj" / "views.json").read_text())
FEAT = json.loads((CAD / "features.json").read_text())
SIZES = {"A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}
LAYERS = {  # name: (aci colour, linetype, lineweight in 1/100 mm)
    "GEOMETRY": (7, "Continuous", 50), "HIDDEN": (3, "HIDDEN", 25), "CENTER": (1, "CENTER", 25),
    "PHANTOM": (6, "PHANTOM", 25), "DIM": (2, "Continuous", 25), "TEXT": (7, "Continuous", 35),
    "HATCH": (8, "Continuous", 25), "THIN": (7, "Continuous", 25), "TITLEBLOCK": (7, "Continuous", 50),
}
HATCH_SET = [(45.0, 2.5), (135.0, 2.5), (45.0, 4.0), (135.0, 4.0), (45.0, 1.6), (135.0, 1.6)]


def clean_lines(prims, min_gap, tol=0.1):
    """ISO 128-20: parallel lines closer than 0.7 mm on paper merge into one (the longer is kept); line ends closer
    than tol (hidden-line removal artefacts; the caller passes 0.05 mm on paper, at least 0.1) are joined."""
    lines = [p for p in prims if p[0] == "L"]
    other = [p for p in prims if p[0] != "L"]
    pts = []
    for p in lines:
        pts += [(p[1], p[2]), (p[3], p[4])]
    snap = {}
    grid = {}
    for (x, y) in pts:
        key = (round(x / tol), round(y / tol))
        found = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in grid.get((key[0] + dx, key[1] + dy), ()):
                    if abs(q[0] - x) < tol and abs(q[1] - y) < tol:
                        found = q
        if found is None:
            grid.setdefault(key, []).append((x, y))
            found = (x, y)
        snap[(x, y)] = found
    L = []
    for p in lines:
        a, b = snap[(p[1], p[2])], snap[(p[3], p[4])]
        if math.dist(a, b) > 1e-6:
            L.append(["L", a[0], a[1], b[0], b[1]])
    seen = set()
    U = []
    for p in L:                                   # identical after snapping: keep one
        k = tuple(sorted([(round(p[1], 4), round(p[2], 4)), (round(p[3], 4), round(p[4], 4))]))
        if k not in seen:
            seen.add(k)
            U.append(p)
    L = U
    L.sort(key=lambda p: -math.dist((p[1], p[2]), (p[3], p[4])))
    keep = []
    for p in L:
        x1, y1, x2, y2 = p[1:]
        ln = math.dist((x1, y1), (x2, y2))
        ux, uy = (x2 - x1) / ln, (y2 - y1) / ln
        drop = False
        for q in keep:
            X1, Y1, X2, Y2 = q[1:]
            Ln = math.dist((X1, Y1), (X2, Y2))
            vx, vy = (X2 - X1) / Ln, (Y2 - Y1) / Ln
            if abs(ux * vy - uy * vx) > 1e-6:
                continue
            d = abs((x1 - X1) * vy - (y1 - Y1) * vx)
            if d < 1e-9 or d >= min_gap:
                continue
            t1, t2 = sorted(((x1 - X1) * vx + (y1 - Y1) * vy, (x2 - X1) * vx + (y2 - Y1) * vy))
            if t1 >= -1e-6 and t2 <= Ln + 1e-6:
                drop = True
                break
        if not drop:
            keep.append(p)
    return keep + other


# ISO 129-1 diameter symbol: ezdxf prefixes diameter values with "Ø" (%%c); use U+2300, as in every other
# text of the sheets, and never twice.
from ezdxf.render import dim_diameter as _dd  # noqa: E402
_dd.PREFIX = "\u2300"
_dd.DiameterDimension.add_text = lambda self, text, pos, rotation, dxfattribs: super(_dd.DiameterDimension, self).add_text(text, pos, rotation, dxfattribs)


class Sheet:
    def __init__(self, sid, title, size="A2", S=1.0):
        self.sid, self.title, self.size, self.S = sid, title, size, S
        self.W, self.H = SIZES[size]
        doc = ezdxf.new("R2018", setup=["linetypes"], units=4)
        doc.header["$MEASUREMENT"] = 1
        doc.header["$LASTSAVEDBY"] = design.AUTHOR
        doc.header["$LUNITS"] = 2
        doc.header["$INSUNITS"] = 4
        doc.header["$LTSCALE"] = S
        doc.header["$PSLTSCALE"] = 0
        doc.header["$LWDISPLAY"] = 1
        doc.header["$DIMASSOC"] = 2
        doc.header["$DIMDSEP"] = 46                                 # decimal point (ISO 129-1, English text)
        lts = doc.linetypes
        for name, pat, desc in (("HIDDEN", [3.75, 3.0, -0.75], "ISO 128-20 02.1 dashed narrow, d 0.25: dash 12d, gap 3d"),
                                ("CENTER", [7.5, 6.0, -0.75, 0.0, -0.75], "ISO 128-20 04.1 long-dash dotted narrow, d 0.25: 24d, 3d, dot, 3d"),
                                ("PHANTOM", [8.25, 6.0, -0.75, 0.0, -0.75, 0.0, -0.75], "ISO 128-20 05.1 long-dash double-dotted narrow, d 0.25")):
            if name in lts:
                lts.remove(name)
            lts.add(name, pattern=pat, description=desc)
        st = doc.styles.new("ISO3098", dxfattribs={"font": "osifont.ttf"})
        st.dxf.width = 1.0
        doc.styles.get("Standard").dxf.font = "osifont.ttf"      # text added by other tools also in ISO 3098 lettering
        for name, (col, lt, lw) in LAYERS.items():
            doc.layers.add(name, color=col, linetype=lt, lineweight=lw)
        self.doc, self.msp = doc, doc.modelspace()
        self._dimstyle("ISO129", 1.0)
        self.k_styles = {1.0: "ISO129"}
        self.hatch_of = {}
        self.req = []
        self.notes = []
        self.dims = []            # DimStyleOverride of every dimension, for declutter()
        self.rdims = []           # radial, diameter and angular dimensions: redrawn by declutter() if they clash
        self.groups = []          # movable annotations: {'ents': [...], 'pin': handle of a polyline/line whose first point stays, 'r': mm}

    # ------------------------------------------------------------------------------------------- styles
    def _dimstyle(self, name, lfac):
        ds = self.doc.dimstyles.new(name)
        S = self.S
        for k, v in dict(dimscale=S, dimtxt=3.5, dimasz=3.0, dimexe=2.0, dimexo=1.0, dimgap=1.0, dimtad=1, dimjust=0,
                         dimtih=0, dimtoh=0, dimtix=0, dimtofl=1, dimdec=2, dimzin=8, dimazin=0, dimadec=0, dimdsep=ord("."),
                         dimlfac=lfac, dimtxsty="ISO3098", dimclrd=256, dimclre=256, dimclrt=256, dimlwd=25, dimlwe=25,
                         dimblk="", dimtdec=2, dimtzin=8, dimcen=0, dimfxlon=0, dimupt=0, dimatfit=3, dimtmove=0).items():
            try:
                ds.set_dxf_attrib(k, v)
            except Exception:  # noqa: BLE001
                pass
        return name

    def kstyle(self, k):
        if k not in self.k_styles:
            self.k_styles[k] = self._dimstyle(f"ISO129_K{str(k).replace('.', 'p')}", 1.0 / k)
        return self.k_styles[k]

    # ------------------------------------------------------------------------------------------- primitives
    def line(self, p, q, layer="GEOMETRY"):
        return self.msp.add_line(p, q, dxfattribs={"layer": layer})

    def text(self, s, p, h=3.5, layer="TEXT", align="MIDDLE_CENTER", rot=0.0, move=6.0):
        t = self.msp.add_text(s, height=h * self.S, dxfattribs={"layer": layer, "style": "ISO3098", "rotation": rot})
        t.set_placement(p, align=TextEntityAlignment[align])
        if move and layer == "TEXT":
            self.groups.append({"ents": [t], "pin": None, "r": move})
        return t

    def group(self, ents, r, pin=None):
        self.groups.append({"ents": list(ents), "pin": pin, "r": r})

    def mtext(self, lines, p, h=3.5, width=None, layer="TEXT"):
        m = self.msp.add_mtext("\\P".join(lines), dxfattribs={"layer": layer, "style": "ISO3098", "char_height": h * self.S})
        m.set_location(p, attachment_point=1)
        if width:
            m.dxf.width = width * self.S
        return m

    # ------------------------------------------------------------------------------------------- views
    def view(self, name, ox, oy, k=1.0, hidden=True, centres=True, hatch=None, skip_parts=(), centre_filter=None,
             mark_min_r=0.0, flip_y=False):
        """Draw a projected view with its origin at (ox, oy), scaled by k. Returns a mapper (x, y) -> model point."""
        v = VIEWS[name]
        sy = -1.0 if flip_y else 1.0

        def P(x, y):
            return (ox + k * x, oy + sy * k * y)

        brg = [b["box"] for b in v.get("bearings", [])]

        def inside_brg(pts):
            for (x0, y0, x1, y1) in brg:
                if all(x0 + 0.05 < x < x1 - 0.05 and y0 + 0.05 < y < y1 - 0.05 for x, y in pts):
                    return True
            return False

        def draw(p, layer):
            t = p[0]
            if t == "L":
                if brg and inside_brg([(p[1], p[2]), (p[3], p[4]), ((p[1] + p[3]) / 2, (p[2] + p[4]) / 2)]):
                    return
                self.msp.add_line(P(p[1], p[2]), P(p[3], p[4]), dxfattribs={"layer": layer})
            elif t == "C":
                self.msp.add_circle(P(p[1], p[2]), k * p[3], dxfattribs={"layer": layer})
            elif t == "A":
                if brg:
                    am = math.radians((p[4] + ((p[5] - p[4]) % 360) / 2))
                    if inside_brg([(p[1] + p[3] * math.cos(am), p[2] + p[3] * math.sin(am))]):
                        return
                a0, a1 = (p[4], p[5]) if not flip_y else (-p[5], -p[4])
                self.msp.add_arc(P(p[1], p[2]), k * p[3], a0, a1, dxfattribs={"layer": layer})
            else:
                pts = [P(x, y) for x, y in p[1]]
                if brg and inside_brg(p[1]):
                    return
                self.msp.add_lwpolyline(pts, dxfattribs={"layer": layer})

        for p in clean_lines(v["visible"], 0.7 * self.S / k, max(0.1, 0.05 * self.S / k)):
            draw(p, "GEOMETRY")
        if hidden:
            for p in v["hidden"]:
                draw(p, "HIDDEN")
        for p in v.get("breaks", []):
            if p[0] == "L" and math.dist(P(p[1], p[2]), P(p[3], p[4])) > 12.0 * self.S:
                # limit of a partial view: continuous narrow line with a zigzag (ISO 128-24, 01.1)
                a_, b_ = P(p[1], p[2]), P(p[3], p[4])
                L_ = math.dist(a_, b_)
                ux, uy = (b_[0] - a_[0]) / L_, (b_[1] - a_[1]) / L_
                nx, ny = -uy, ux
                m = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
                z = 2.0 * self.S
                pts = [a_, (m[0] - ux * z, m[1] - uy * z), (m[0] - ux * z / 2 + nx * 1.5 * z, m[1] - uy * z / 2 + ny * 1.5 * z),
                       (m[0] + ux * z / 2 - nx * 1.5 * z, m[1] + uy * z / 2 - ny * 1.5 * z), (m[0] + ux * z, m[1] + uy * z), b_]
                self.msp.add_lwpolyline(pts, dxfattribs={"layer": "THIN"})
            else:
                draw(p, "THIN")
        # hatching per part, ISO 128-50: 45 deg narrow lines; adjacent parts differ in direction or spacing
        for s in v["sections"]:
            if s["part"] in skip_parts:
                continue
            spec = (hatch or {}).get(s["part"])
            if spec is None:
                if s["part"] not in self.hatch_of:
                    self.hatch_of[s["part"]] = HATCH_SET[len(self.hatch_of) % len(HATCH_SET)]
                spec = self.hatch_of[s["part"]]
            for face in s["loops"]:
                outer = face[0]
                area = abs(sum(outer[i][0] * outer[i - 1][1] - outer[i - 1][0] * outer[i][1] for i in range(len(outer)))) / 2
                per = sum(math.dist(outer[i], outer[i - 1]) for i in range(len(outer)))
                thick_paper = 2 * area / max(per, 1e-9) * k / self.S
                h = self.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
                if thick_paper < 0.8 or spec == "solid":
                    h.set_solid_fill(color=256, style=0, rgb=None)
                    h.dxf.layer = "HATCH"
                else:
                    ang, sp = spec
                    h.set_pattern_fill("ANSI31", color=256, scale=sp * self.S / 3.175, angle=ang - 45.0)
                for i, loop in enumerate(face):
                    pts = [P(x, y) for x, y in loop]
                    if math.dist(pts[0], pts[-1]) < 1e-6:
                        pts = pts[:-1]
                    h.paths.add_polyline_path(pts, is_closed=True, flags=1 if i == 0 else 16)
        # bearings, ISO 8826-1 general simplified representation: rectangle with a free-standing upright cross
        for (x0, y0, x1, y1) in brg:
            a, b = P(x0, y0), P(x1, y1)
            xa, xb, ya, yb = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
            self.msp.add_lwpolyline([(xa, ya), (xb, ya), (xb, yb), (xa, yb)], close=True, dxfattribs={"layer": "GEOMETRY"})
            cx, cy = (xa + xb) / 2, (ya + yb) / 2
            hx, hy = 0.3 * (xb - xa), 0.3 * (yb - ya)
            self.line((cx - hx, cy), (cx + hx, cy), "GEOMETRY")
            self.line((cx, cy - hy), (cx, cy + hy), "GEOMETRY")
        if centres:
            c = v["centres"]
            ext = 2.0 * self.S
            seen = {(round(p[1], 1), round(p[2], 1)) for p in v["visible"] if p[0] in ("C", "A")}
            for (x, y, r) in c["marks"]:
                if r < mark_min_r or (centre_filter and not centre_filter(x, y, r)):
                    continue
                if v.get("cut") is None and (round(x, 1), round(y, 1)) not in seen:
                    continue                      # no centre mark on a hidden feature
                cx, cy = P(x, y)
                rr = k * r + ext
                lay = "CENTER" if k * r / self.S > 2.0 else "THIN"
                self.line((cx - rr, cy), (cx + rr, cy), lay)
                self.line((cx, cy - rr), (cx, cy + rr), lay)
            for (x1, y1, x2, y2) in c["lines"]:
                if centre_filter and not centre_filter((x1 + x2) / 2, (y1 + y2) / 2, None):
                    continue
                self.line(P(x1, y1), P(x2, y2), "CENTER")
        return P

    def label(self, s, p, h=5.0):
        return self.text(s, p, h=h, layer="TEXT", align="BOTTOM_CENTER", move=12.0)

    # ------------------------------------------------------------------------------------------- dimensions
    @staticmethod
    def _post(text, ov):
        if text != "<>" and "<>" in text:
            ov["dimpost"] = text
            return "<>"
        return text

    def dim_lin(self, p1, p2, base, angle=0.0, k=1.0, text="<>", tol=None, override=None, ted=False, text_at=None):
        ov = dict(override or {})
        text = self._post(text, ov)
        if ted:
            ov["dimgap"] = -1.0          # theoretically exact dimension: framed value (ISO 1101)
        if tol is not None:
            ov.update(dimtol=1, dimtp=tol[0], dimtm=tol[1] if len(tol) > 1 else tol[0], dimtfac=0.7)
        if ted:
            ov.pop("dimgap")
        d = self.msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, text=text, dimstyle=self.kstyle(k), override=ov,
                                    dxfattribs={"layer": "DIM"})
        if text_at is not None:                      # value off the centre line (ISO 129-1: text clear of other lines)
            d.set_location(text_at, leader=False, relative=False)
        d.render()
        if not ted:
            self.dims.append(d)
        if ted:                                  # frame around the value, drawn on the DIM layer
            meas = abs((p2[0] - p1[0]) if angle == 0 else (p2[1] - p1[1])) / k
            s = f"{meas:g}"
            S = self.S
            w, h = (len(s) * 3.5 * 0.72 + 2.0) * S, (3.5 + 2.0) * S
            if angle == 0:
                cx, cy = (p1[0] + p2[0]) / 2, base[1] + (1.0 + 1.75) * S
            else:
                cx, cy = base[0] - (1.0 + 1.75) * S, (p1[1] + p2[1]) / 2
                w, h = h, w
            self.msp.add_lwpolyline([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)],
                                    close=True, dxfattribs={"layer": "DIM"})
        return d

    def dim_al(self, p1, p2, dist, k=1.0, text="<>", tol=None):
        ov = {}
        text = self._post(text, ov)
        if tol is not None:
            ov.update(dimtol=1, dimtp=tol[0], dimtm=tol[1] if len(tol) > 1 else tol[0], dimtfac=0.7)
        d = self.msp.add_aligned_dim(p1=p1, p2=p2, distance=dist, text=text, dimstyle=self.kstyle(k), override=ov, dxfattribs={"layer": "DIM"})
        d.render()
        self.dims.append(d)
        return d

    def dim_dia(self, c, r, angle, k=1.0, text="<>", tol=None, _reg=True):
        ov = {"dimtofl": 1}
        t0 = text
        if text.startswith("\u2300"):              # the renderer adds the symbol itself
            text = text[1:]
        text = self._post(text, ov)
        if tol is not None:
            ov.update(dimtol=1, dimtp=tol[0], dimtm=tol[1] if len(tol) > 1 else tol[0], dimtfac=0.7)
        for i in range(6):                          # ezdxf can fail on a text box that cuts the line once: turn a little
            d = self.msp.add_diameter_dim(center=c, radius=r, angle=angle + 7.0 * i, text=text, dimstyle=self.kstyle(k), override=ov,
                                          dxfattribs={"layer": "DIM"})
            try:
                d.render()
                angle = angle + 7.0 * i
                break
            except TypeError:
                self.msp.delete_entity(d.dimension)
        if _reg:
            self.rdims.append({"d": d, "kind": "dia", "args": dict(c=c, r=r, angle=angle, k=k, text=t0, tol=tol)})
        return d

    def dim_rad(self, c, r, angle, k=1.0, text="<>", _reg=True):
        d = self.msp.add_radius_dim(center=c, radius=r, angle=angle, text=text, dimstyle=self.kstyle(k), dxfattribs={"layer": "DIM"})
        d.render()
        if _reg:
            self.rdims.append({"d": d, "kind": "rad", "args": dict(c=c, r=r, angle=angle, k=k, text=text)})
        return d

    def dim_ang(self, c, p1, p2, base, k=1.0, text="<>", _reg=True):
        d = self.msp.add_angular_dim_3p(base=base, center=c, p1=p1, p2=p2, text=text, dimstyle=self.kstyle(k), dxfattribs={"layer": "DIM"})
        d.render()
        if _reg:
            self.rdims.append({"d": d, "kind": "ang", "args": dict(c=c, p1=p1, p2=p2, base=base, k=k, text=text)})
        return d

    def remake(self, spec, **change):
        """Delete a radial / diameter / angular dimension and draw it again with changed arguments."""
        old = spec["d"].dimension
        blk = old.dxf.geometry
        self.msp.delete_entity(old)
        try:
            self.doc.blocks.delete_block(blk, safe=False)
        except Exception:  # noqa: BLE001
            pass
        a = dict(spec["args"], **change)
        fn = {"dia": self.dim_dia, "rad": self.dim_rad, "ang": self.dim_ang}[spec["kind"]]
        spec["d"] = fn(_reg=False, **a)
        spec["args"] = a
        return spec["d"]

    def leader(self, pts, lines, h=3.5, side=1, up=False):
        """Leader ending on an edge (arrow) with text at the last vertex, ISO 128-22 / ISO 129-1."""
        S = self.S
        pts = list(pts)
        pl = self.msp.add_lwpolyline(pts, dxfattribs={"layer": "DIM"})
        g = [pl]
        (x0, y0), (x1, y1) = pts[0], pts[1]
        a = math.atan2(y1 - y0, x1 - x0)
        L, w = 3.0 * S, 0.5 * S
        tip = (x0, y0)
        b = (x0 + L * math.cos(a), y0 + L * math.sin(a))
        n = (-math.sin(a) * w, math.cos(a) * w)
        h_ = self.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
        h_.set_solid_fill(color=256, style=0)
        h_.paths.add_polyline_path([tip, (b[0] + n[0], b[1] + n[1]), (b[0] - n[0], b[1] - n[1])], is_closed=True)
        xe, ye = pts[-1]
        width = max(len(s) for s in lines) * h * 0.72 * S
        xa = xe if side > 0 else xe - width
        g.append(self.line((xe, ye), (xe + side * width, ye), "DIM"))
        for i, s in enumerate(lines):
            if up:                                   # all lines above the reference line, the first on top
                yy = ye + 1.0 * S + (len(lines) - 1 - i) * (h + 2.0) * S
            else:
                yy = ye + 1.0 * S - i * (h + 2.0) * S if i == 0 else ye - 1.0 * S - h * S - (i - 1) * (h + 2.0) * S
            g.append(self.text(s, (xa, yy), h=h, align="BOTTOM_LEFT", move=0))
        self.group(g, 25.0, pin=pl)

    def dot_leader(self, p, q, s, h=3.5):
        """Leader ending inside a surface (dot), text at q."""
        S = self.S
        self.msp.add_circle(p, 0.5 * S, dxfattribs={"layer": "DIM"})
        hh = self.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
        hh.set_solid_fill(color=256, style=0)
        hh.paths.add_edge_path().add_arc(p, 0.5 * S, 0, 360)
        ln = self.line(p, q, "DIM")
        w = len(s) * h * 0.72 * S
        sh_ = self.line(q, (q[0] + w, q[1]), "DIM")
        tx = self.text(s, (q[0], q[1] + 1.0 * S), h=h, align="BOTTOM_LEFT", move=0)
        self.group([ln, sh_, tx], 20.0, pin=ln)

    # ------------------------------------------------------------------------------------------- symbols
    def cutting_plane(self, p, q, letter, view_dir, h=5.0):
        """ISO 128-44 / ISO 128-24: long-dash dotted narrow line, wide at the ends; arrows show the viewing
        direction; the letter at both ends."""
        S = self.S
        self.line(p, q, "CENTER")
        L = math.dist(p, q)
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        e = 8.0 * S
        for (a, sgn) in ((p, 1), (q, -1)):
            b = (a[0] + sgn * ux * e, a[1] + sgn * uy * e)
            self.line(a, b, "GEOMETRY")
            dx, dy = view_dir
            n = math.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            tail = a
            tip = (a[0] + dx * 9.0 * S, a[1] + dy * 9.0 * S)
            self.line(tail, tip, "DIM")
            ang = math.atan2(dy, dx)
            bl = (tip[0] - 3.0 * S * math.cos(ang) + 0.6 * S * math.sin(ang), tip[1] - 3.0 * S * math.sin(ang) - 0.6 * S * math.cos(ang))
            br = (tip[0] - 3.0 * S * math.cos(ang) - 0.6 * S * math.sin(ang), tip[1] - 3.0 * S * math.sin(ang) + 0.6 * S * math.cos(ang))
            hh = self.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
            hh.set_solid_fill(color=256, style=0)
            hh.paths.add_polyline_path([tip, bl, br], is_closed=True)
            lp = (tip[0] + dx * 1.5 * S - sgn * ux * 4.0 * S, tip[1] + dy * 1.5 * S - sgn * uy * 4.0 * S)
            self.text(letter, lp, h=h, align="MIDDLE_CENTER")

    def detail_circle(self, c, r, letter, h=5.0, ang=45.0):
        self.msp.add_circle(c, r, dxfattribs={"layer": "THIN"})
        a = math.radians(ang)
        p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
        q = (p[0] + 8.5 * self.S * math.cos(a), p[1] + 8.5 * self.S * math.sin(a))
        ln = self.line(p, q, "THIN")
        tx = self.text(letter, (q[0] + 2 * self.S * (1 if math.cos(a) >= 0 else -1), q[1]), h=h,
                       align="BOTTOM_LEFT" if math.cos(a) >= 0 else "BOTTOM_RIGHT", move=0)
        self.group([ln, tx], 10.0, pin=ln)

    def datum_axis(self, p, letter, side=1):
        """ISO 5459 datum feature symbol in line with a dimension line (datum = the axis of the dimensioned feature):
        filled triangle with its base on the extension line at p, pointing away along the dimension line, then a
        square frame with the letter (frame 3.5 / 0.84 high, as the MCP datum_feature)."""
        S = self.S
        ds = 3.5 / 0.84 * S
        x, y = p
        th = 0.6 * ds
        tri = [(x, y - th / 2), (x, y + th / 2), (x + side * th * 0.866, y)]
        h_ = self.msp.add_hatch(color=256, dxfattribs={"layer": "DIM"})
        h_.set_solid_fill(color=256, style=0)
        h_.paths.add_polyline_path(tri, is_closed=True)
        pl = self.msp.add_lwpolyline(tri, close=True, dxfattribs={"layer": "DIM"})
        x1 = x + side * (th * 0.866 + 0.8 * ds)
        ln = self.line((x + side * th * 0.866, y), (x1, y), "DIM")
        bx0, bx1 = (x1, x1 + ds) if side > 0 else (x1 - ds, x1)
        box = self.msp.add_lwpolyline([(bx0, y - ds / 2), (bx1, y - ds / 2), (bx1, y + ds / 2), (bx0, y + ds / 2)], close=True,
                                      dxfattribs={"layer": "DIM"})
        t = self.text(letter, ((bx0 + bx1) / 2, y), h=3.5, layer="TEXT", align="MIDDLE_CENTER", move=0)
        return (min(x, bx0), y - ds / 2, max(x, bx1), y + ds / 2), [h_, pl, ln, box, t]

    def thread_ends(self, P, x, y, major, k=1.0):
        """ISO 6410-1 end view of a tapped hole: thread root as a narrow 3/4 circle (minor circle is the drawn hole)."""
        c = P(x, y)
        self.msp.add_arc(c, k * major / 2, 5.0, 275.0, dxfattribs={"layer": "THIN"})

    # ------------------------------------------------------------------------------------------- requirements
    def require(self, rid, quantity, nominal, features, label, provenance="explicit", exact=None):
        item = {"id": rid, "quantity": quantity, "features": features, "provenance": provenance,
                "source": {"document": "cad/design.py", "label": label}}
        item["target"] = {"exact": exact} if exact is not None else {"nominal": nominal, "unit": "mm"}
        self.req.append(item)

    def save(self, path):
        # drop the anonymous dimension blocks left by declutter() trials (not referenced by any DIMENSION)
        used = {e.dxf.geometry for e in self.msp.query("DIMENSION")} | {e.dxf.name for e in self.msp.query("INSERT")}
        for b in [b.name for b in self.doc.blocks if b.name.startswith("*D") and b.name not in used]:
            try:
                self.doc.blocks.delete_block(b, safe=False)
            except Exception:  # noqa: BLE001
                pass
        self.doc.saveas(path)
        return path


def line_region(sh, layer, p_on, horizontal=True, tol=0.05):
    """Region that holds exactly the drawn line through the model point p_on (for requirement predicates)."""
    best = None
    for e in sh.msp.query(f'LINE[layer=="{layer}"]'):
        a, b = e.dxf.start, e.dxf.end
        if horizontal and abs(a.y - b.y) < 1e-6 and abs(a.y - p_on[1]) < 1e-3 and min(a.x, b.x) - 1e-6 <= p_on[0] <= max(a.x, b.x) + 1e-6:
            best = (min(a.x, b.x), a.y, max(a.x, b.x), a.y)
        if not horizontal and abs(a.x - b.x) < 1e-6 and abs(a.x - p_on[0]) < 1e-3 and min(a.y, b.y) - 1e-6 <= p_on[1] <= max(a.y, b.y) + 1e-6:
            best = (a.x, min(a.y, b.y), a.x, max(a.y, b.y))
    if best is None:                                # nearest longest line at that level
        cands = []
        for e in sh.msp.query(f'LINE[layer=="{layer}"]'):
            a, b = e.dxf.start, e.dxf.end
            if horizontal and abs(a.y - b.y) < 1e-6 and abs(a.y - p_on[1]) < 1e-3:
                cands.append((abs(b.x - a.x), (min(a.x, b.x), a.y, max(a.x, b.x), a.y), min(abs(a.x - p_on[0]), abs(b.x - p_on[0]))))
            if not horizontal and abs(a.x - b.x) < 1e-6 and abs(a.x - p_on[0]) < 1e-3:
                cands.append((abs(b.y - a.y), (a.x, min(a.y, b.y), a.x, max(a.y, b.y)), min(abs(a.y - p_on[1]), abs(b.y - p_on[1]))))
        if not cands:
            raise ValueError(f"no {layer} line through {p_on}")
        best = max(cands, key=lambda c: c[0])[1]
    return [best[0] - tol, best[1] - tol, best[2] + tol, best[3] + tol]


def pt_region(p, tol=0.05):
    return [p[0] - tol, p[1] - tol, p[0] + tol, p[1] + tol]


# ================================================================================================ sheet furniture
ZONES = {"A3": (8, 6), "A2": (12, 8), "A1": (16, 12), "A0": (24, 16)}
LETTERS = "ABCDEFGHJKLMNPQRSTUV"                      # I and O are not used (ISO 5457)


def wrap(s, n):
    out, cur = [], ""
    for w in s.split(" "):
        if len(cur) + len(w) + 1 > n and cur:
            out.append(cur)
            cur = "   " + w
        else:
            cur = (cur + " " + w) if cur else w
    out.append(cur)
    return out


def _rect(sh, x0, y0, x1, y1, layer):
    S = sh.S
    sh.msp.add_lwpolyline([(x0 * S, y0 * S), (x1 * S, y0 * S), (x1 * S, y1 * S), (x0 * S, y1 * S)], close=True, dxfattribs={"layer": layer})


def frame(sh):
    """ISO 5457: trimmed sheet, frame 20 mm left / 10 mm elsewhere (0.7 mm), centring marks, grid reference zones of
    50 mm counted from the centring axes, letters top-down and numbers left-right (3.5 mm)."""
    S, W, H = sh.S, sh.W, sh.H
    if "FRAME" not in sh.doc.layers:
        sh.doc.layers.add("FRAME", color=7, linetype="Continuous", lineweight=70)
        sh.doc.layers.add("FRAME_THIN", color=8, linetype="Continuous", lineweight=35)
    _rect(sh, 0, 0, W, H, "FRAME_THIN")                              # trimmed edge
    _rect(sh, 20, 10, W - 10, H - 10, "FRAME")                       # drawing frame
    _rect(sh, 5, 5, W - 5, H - 5, "FRAME_THIN")                      # grid reference border
    for (p, q) in (((W / 2, 0), (W / 2, 15)), ((W / 2, H), (W / 2, H - 15)), ((0, H / 2), (25, H / 2)), ((W, H / 2), (W - 15, H / 2))):
        sh.msp.add_line((p[0] * S, p[1] * S), (q[0] * S, q[1] * S), dxfattribs={"layer": "FRAME"})
    nx, ny = ZONES[sh.size]
    xs = sorted({W / 2 + 50 * i for i in range(-nx, nx + 1) if 20 < W / 2 + 50 * i < W - 10})
    ys = sorted({H / 2 + 50 * i for i in range(-ny, ny + 1) if 10 < H / 2 + 50 * i < H - 10})
    for x in xs:
        if abs(x - W / 2) > 1e-6:
            for (y0, y1) in ((5, 10), (H - 10, H - 5)):
                sh.msp.add_line((x * S, y0 * S), (x * S, y1 * S), dxfattribs={"layer": "FRAME_THIN"})
    for y in ys:
        if abs(y - H / 2) > 1e-6:
            for (x0, x1) in ((5, 20), (W - 10, W - 5)):
                sh.msp.add_line((x0 * S, y * S), (x1 * S, y * S), dxfattribs={"layer": "FRAME_THIN"})
    bx = [20] + xs + [W - 10]
    for i in range(len(bx) - 1):
        cx = (bx[i] + bx[i + 1]) / 2
        for cy in (7.5, H - 7.5):
            sh.text(str(i + 1), (cx * S, cy * S), h=3.5, layer="TITLEBLOCK", align="MIDDLE_CENTER")
    by = [H - 10] + ys[::-1] + [10]
    for j in range(len(by) - 1):
        cy = (by[j] + by[j + 1]) / 2
        for cx in (12.5, W - 7.5):
            sh.text(LETTERS[j], (cx * S, cy * S), h=3.5, layer="TITLEBLOCK", align="MIDDLE_CENTER")


def projection_symbol(sh, x, y, h=3.5):
    """ISO 5456-2 first-angle symbol (ISO 128 proportions for lettering height h): truncated cone, then its view."""
    S = sh.S
    d1, d2, L = 2 * h, 4 * h, 4 * h
    x0, xc = x, x + L + 2.5 * h + d2 / 2
    pts = [(x0, y - d1 / 2), (x0 + L, y - d2 / 2), (x0 + L, y + d2 / 2), (x0, y + d1 / 2)]
    sh.msp.add_lwpolyline([(px * S, py * S) for px, py in pts], close=True, dxfattribs={"layer": "TITLEBLOCK"})
    for r in (d1 / 2, d2 / 2):
        sh.msp.add_circle((xc * S, y * S), r * S, dxfattribs={"layer": "TITLEBLOCK"})
    sh.msp.add_line(((x0 - 1.0) * S, y * S), ((xc + d2 / 2 + 1.0) * S, y * S), dxfattribs={"layer": "CENTER"})
    sh.msp.add_line((xc * S, (y - d2 / 2 - 1.0) * S), (xc * S, (y + d2 / 2 + 1.0) * S), dxfattribs={"layer": "CENTER"})


def title_block(sh, f):
    """ISO 7200 title block, 180 mm wide, lower right corner, with the ISO 7200 data fields: legal owner,
    identification number, revision, date of issue, sheet, language, title, supplementary title, document type,
    document status, creator, approval person; plus scale, projection, material, mass, general tolerances."""
    S, W = sh.S, sh.W
    X0, Y0 = W - 10 - 180, 10.0
    rows = [0, 10, 24, 34, 46, 56]
    _rect(sh, X0, Y0, X0 + 180, Y0 + 56, "FRAME")
    for r in rows[1:-1]:
        sh.msp.add_line((X0 * S, (Y0 + r) * S), ((X0 + 180) * S, (Y0 + r) * S), dxfattribs={"layer": "TITLEBLOCK"})

    def cell(x0, x1, r0, r1, label, value, h=3.5):
        if x0 > 0:
            sh.msp.add_line(((X0 + x0) * S, (Y0 + r0) * S), ((X0 + x0) * S, (Y0 + r1) * S), dxfattribs={"layer": "TITLEBLOCK"})
        sh.text(label, ((X0 + x0 + 1.2) * S, (Y0 + r1 - 1.2) * S), h=1.8, layer="TITLEBLOCK", align="TOP_LEFT")
        if value:                                # value at the bottom, clear of the label (ISO 7200 field layout)
            sh.text(value, ((X0 + x0 + 1.5) * S, (Y0 + r0 + (1.2 if h >= 5.0 else 1.8)) * S), h=h, layer="TITLEBLOCK", align="LEFT")

    cell(0, 62, 0, 10, "Legal owner", f["owner"], 2.5)
    cell(62, 122, 0, 10, "Identification number", f["drawing_no"], 5.0)
    cell(122, 134, 0, 10, "Rev.", f.get("revision", "A"))
    cell(134, 162, 0, 10, "Date of issue", f.get("date", "2026-12-02"), 2.5)
    cell(162, 180, 0, 10, "Sheet", f.get("sheet", "1/1"), 2.5)
    cell(0, 140, 10, 24, "Title, supplementary title", "", 0)
    sh.text(f["title"], ((X0 + 2) * S, (Y0 + 15.0) * S), h=5.0, layer="TITLEBLOCK", align="LEFT")       # baselines
    sh.text(f.get("subtitle", ""), ((X0 + 2) * S, (Y0 + 11.5) * S), h=2.5, layer="TITLEBLOCK", align="LEFT")
    cell(140, 160, 10, 24, "Size", sh.size)
    cell(160, 180, 10, 24, "Lang.", "en")
    cell(0, 50, 24, 34, "Document type", f.get("doctype", "Detail drawing"), 2.5)
    cell(50, 92, 24, 34, "Document status", f.get("status", "Issued for study"), 2.5)
    cell(92, 136, 24, 34, "Created by", f.get("creator", design.AUTHOR), 2.5)
    cell(136, 180, 24, 34, "Approved by", f.get("approver", design.AUTHOR), 2.5)
    cell(0, 70, 34, 46, "MATERIAL", f.get("material", ""), 2.5)
    cell(70, 98, 34, 46, "Mass", f.get("mass", ""), 2.5)
    cell(98, 122, 34, 46, "SCALE", f["scale"], 3.5)
    cell(122, 180, 34, 46, "Projection (ISO 5456-2)", "", 0)
    projection_symbol(sh, X0 + 136, Y0 + 38.6, h=1.5)
    sh.text("FIRST ANGLE", ((X0 + 160) * S, (Y0 + 35.4) * S), h=1.8, layer="TITLEBLOCK", align="BOTTOM_LEFT")
    cell(0, 96, 46, 56, "General tolerances", f.get("tolerances", "ISO 2768-m, tolerancing ISO 8015"), 2.5)
    cell(96, 180, 46, 56, "Surface texture (ISO 21920-1)", f.get("texture", ""), 2.5)
    return X0, Y0 + 56


def parts_list(sh, rows, x0, y0):
    """ISO 7573 parts list directly above the title block: header at the bottom, items numbered upwards."""
    S = sh.S
    cols = [("Item", 10), ("Qty", 10), ("Designation", 68), ("Reference / standard", 52), ("Material", 40)]
    rh = 6.5
    n = len(rows)
    ytop = y0 + rh * (n + 1)
    _rect(sh, x0, y0, x0 + 180, ytop, "FRAME")
    xx = x0
    for name, w in cols[:-1]:
        xx += w
        sh.msp.add_line((xx * S, y0 * S), (xx * S, ytop * S), dxfattribs={"layer": "TITLEBLOCK"})
    for i in range(1, n + 1):
        sh.msp.add_line((x0 * S, (y0 + rh * i) * S), ((x0 + 180) * S, (y0 + rh * i) * S), dxfattribs={"layer": "TITLEBLOCK"})
    xx = x0
    for name, w in cols:
        sh.text(name, ((xx + 1.2) * S, (y0 + 2.0) * S), h=2.5, layer="TITLEBLOCK", align="BOTTOM_LEFT")
        xx += w
    for i, r in enumerate(rows):
        yy = y0 + rh * (i + 1) + 1.6
        xx = x0
        for (name, w), v in zip(cols, r):
            sh.text(str(v), ((xx + 1.2) * S, yy * S), h=2.5, layer="TITLEBLOCK", align="BOTTOM_LEFT")
            xx += w
    return ytop


def notes_block(sh, lines, x0, y0, width_chars=70, h=2.5):
    S = sh.S
    sh.text("NOTES", (x0 * S, y0 * S), h=3.5, layer="TEXT", align="BOTTOM_LEFT", move=0)
    y = y0 - 5.0
    for ln in lines:
        for part in wrap(ln, width_chars):
            sh.text(part, (x0 * S, y * S), h=h, layer="TEXT", align="BOTTOM_LEFT", move=0)
            y -= h + 1.8
    return y


def balloon(sh, n, c, target, r=5.0):
    """ISO 6433 item reference: circle (narrow), item number (h = 7), leader ending with a dot on the part."""
    S = sh.S
    cx, cy = c
    sh.msp.add_circle(c, r * S, dxfattribs={"layer": "DIM"})
    sh.text(str(n), c, h=7.0 if n < 10 else 5.0, layer="TEXT", align="MIDDLE_CENTER", move=0)
    dx, dy = target[0] - cx, target[1] - cy
    L = math.hypot(dx, dy)
    p = (cx + dx / L * r * S, cy + dy / L * r * S)
    sh.msp.add_line(p, target, dxfattribs={"layer": "DIM"})
    hh = sh.msp.add_hatch(color=256, dxfattribs={"layer": "HATCH"})
    hh.set_solid_fill(color=256, style=0)
    hh.paths.add_edge_path().add_arc(target, 0.6 * S, 0, 360)
