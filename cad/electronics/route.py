#!/usr/bin/python3
"""Grid router for the WRH-E01 board (our own code). With ROUTE_ONLY=power it routes only the planes and the power
nets and leaves the signals to Freerouting (freeroute.py).

Board: 6 layers. F.Cu, In2.Cu, In3.Cu and B.Cu for routing; In1 = GND plane; In4 = +24 V plane over the driver band,
the regulator column and the connector band (gen_pcb.PLANE24) and a fifth routing layer in the rest. Grid 0.1 mm.
The 0.8 mm motor and bridge nets stay on the outer layers (70 um copper); inner layers are 35 um.
- Clearance: a cell is usable by net n when its distance (exact Euclidean distance transform) to copper of every
  other net exceeds half the track width + 0.20 mm + 0.05 mm rasterisation margin.
- Fine-pitch pins (pitch < 1 mm) leave the package on a straight stub along the pin axis. Pins on the net of the
  exposed pad of the same package (GND of the DRV8412) are tied to that pad by a short stub under the package.
- Power nets are 0.8 mm wide (2 oz outer copper, 3 A design phase current: IPC-2221 needs 0.45 mm for a 20 K rise)
  and keep the pad width (0.4 mm) within 3 mm of a fine-pitch pin, where the pins are 0.635 mm apart.
- Plane nets: vias beside the SMD pads of the passives; fine-pitch IC pins run to the nearest copper of their net.
- Signals: 8-direction A*, F.Cu prefers x, B.Cu prefers y (off-direction steps cost more), vias cost 1.2 mm.
- A net that cannot be completed rips up the nets in its way (probe search through their copper at a penalty)
  and is routed again first; each net is ripped at most four times.
Writes wrh-e01/wrh-e01.kicad_pcb and route_report.json; drc.py runs KiCad's DRC on the result.

Run:  /usr/bin/python3 cad/electronics/route.py
"""
from __future__ import annotations

import heapq
import json
import math
import os
import sys
import time

import numpy as np
import pcbnew
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_pcb  # noqa: E402

MM = pcbnew.FromMM
STEP = 0.1
CLR = 0.20 + 0.03          # copper is painted conservatively (cells within half a cell diagonal of the copper)
HALF_DIAG = 0.0708
HOLE_MIN = 0.66            # via centre to any other hole centre: 0.15 + 0.25 hole-to-hole + 0.25 largest small drill radius
VIA_D, VIA_DRILL = 0.6, 0.3          # power, supply and plane nets
SVIA_D, SVIA_DRILL = 0.45, 0.2       # signals: a 0.2 track passes between two of them 1.27 mm apart (staggered fan-out
                                     # of the 0.635 and 0.5 mm pitch pins); drill aspect ratio 8:1 on 1.6 mm
PLANES = {"GND": pcbnew.In1_Cu, "+24V": pcbnew.In4_Cu}
# routing layers (grid index -> KiCad layer): F.Cu, B.Cu, In4.Cu outside the +24 V plane, In2.Cu, In3.Cu
LAYER = [pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In4_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu]
NL = len(LAYER)
OUTER = (0, 1)


def in_plane24(x, y):
    """+24 V plane on In4: the driver band at the top, the regulator column at the left, the connector band at the
    bottom; In4 carries signals in the rest (gen_pcb.PLANE24)."""
    return (y <= gen_pcb.PLANE24["top"]) | (x <= gen_pcb.PLANE24["left"]) | (y >= gen_pcb.PLANE24["bottom"])
POWER = {"M1_U", "M1_V", "M1_W", "M2_U", "M2_V", "M2_W", "Z_A1", "Z_A2", "Z_B1", "Z_B2", "BRAKE_N", "SPARE_OUT",
         "SH1_A", "SH1_B", "SH2_A", "SH2_B", "SH3_AB", "SH3_CD", "+24V_IN", "+24V"}
MID = {"+12V", "+5V", "U8_SW", "U9_SW", "U10_SW", "+3V3"}
# logic and gate-drive supplies (< 0.4 A): narrower, routed after the signals so they do not wall in the MCU and the
# DRV8412 logic pins (a 0.5 mm +12 V track along the toes of pins 1..22 closed all of them in)
LATE = {"+3V3": 0.3, "+5V": 0.4, "+12V": 0.4}
W_POWER, W_MID, W_SIG, W_STUB = 0.8, 0.5, 0.2, 0.15
W_NECK = float(os.environ.get("ROUTE_NECK", "0.25"))     # within 3 mm of a 0.635 mm pitch pin: fits between the neighbours
# rip-up probe: a step through another net's copper costs PROBE_PEN cells; a high cost makes the search flood the board
PROBE_PEN = float(os.environ.get("ROUTE_PROBE_PEN", "6"))
PROBE_EXP = int(os.environ.get("ROUTE_PROBE_EXP", "2000000"))
NECK_R = 3.0
MAX_RIP = int(os.environ.get("ROUTE_MAX_RIP", "4"))           # rip-ups per net
# congestion history (PathFinder-style): every rip-up adds HIST_W to the cost of the contested cells, so nets that
# fought over a corridor look for another way instead of taking it back in turn
HIST_W = float(os.environ.get("ROUTE_HIST", "1.0"))
# escape ring: around each fine-pitch IC (MCU, DRV8412) the band RING mm wide outside its pads is kept for the nets of
# that IC on every layer, so through-going tracks and vias do not take the room its pins need to fan out
RING = float(os.environ.get("ROUTE_RING", "2.5"))
# MCU supply and ground pins leave inward, under the package, to a via: the decoupling capacitors sit under the MCU on
# the bottom side (gen_pcb.UNDER_U1) and the outer side of the pin row stays free for the signal escapes
INWARD = {"U1": {"GND", "+3V3", "+3V3A"}}
FULL_RING = {"GND", "+3V3", "+3V3A", "+12V", "+24V"}
# signals: a step on an outer layer costs OUTER_K times a step on an inner layer, so long runs go to In2..In4 and the
# outer layers stay free for pin escapes, short connections and the power tracks
OUTER_K = float(os.environ.get("ROUTE_OUTER_K", "1.0"))
BUDGET_S = float(os.environ.get("ROUTE_BUDGET_S", "1e9"))     # after this, no more rip-ups: finish best effort
# ROUTE_ONLY=power: route the planes, the 0.8 mm motor and bridge nets and the 0.5 mm supplies, lock that copper and
# leave the signals and the logic supplies (+3V3, +5V) to Freerouting (freeroute.py); no outer ground pour yet
POWER_ONLY = os.environ.get("ROUTE_ONLY", "") == "power"
PROTECT_SH = os.environ.get("ROUTE_PROTECT_SH", "0") == "1"   # on: 22 failures on this board (pw12) against 3 without


def is_bridge(fp):
    return str(fp.GetFPID().GetLibItemName()).startswith("HTSSOP-44")


def early(net):
    """Bootstrap nets of the DRV8412: they sit between two +24 V pins, so their vias are placed with those of the +24 V
    pins (stubs), and route.py routes them right after the motor tracks."""
    return "_BST_" in net


def left_to_freerouting(net):
    return POWER_ONLY and net not in PLANES and not early(net) and (width_of(net) <= W_SIG or net in LATE)


def seg_dist(a, b):
    """Shortest distance between segments a and b, each (x0, y0, x1, y1)."""
    def pt(px, py, s):
        x0, y0, x1, y1 = s
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
        return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))

    def cross(s1, s2):
        (ax, ay, bx, by), (cx, cy, dx, dy) = s1, s2
        o = lambda px, py, qx, qy, rx, ry: (qx - px) * (ry - py) - (qy - py) * (rx - px)
        d1, d2 = o(ax, ay, bx, by, cx, cy), o(ax, ay, bx, by, dx, dy)
        d3, d4 = o(cx, cy, dx, dy, ax, ay), o(cx, cy, dx, dy, bx, by)
        return d1 * d2 < 0 and d3 * d4 < 0
    if cross(a, b):
        return 0.0
    return min(pt(a[0], a[1], b), pt(a[2], a[3], b), pt(b[0], b[1], a), pt(b[2], b[3], a))


def via_size(net):
    """(diameter, drill) of the vias of a net."""
    return (SVIA_D, SVIA_DRILL) if width_of(net) <= W_SIG and net not in PLANES else (VIA_D, VIA_DRILL)


def width_of(net):
    if net in LATE:
        return LATE[net]
    return W_POWER if net in POWER else W_MID if net in MID else W_SIG


def mm(v):
    return v / 1e6


class Grid:
    def __init__(self, W, H):
        self.nx, self.ny = int(round(W / STEP)) + 1, int(round(H / STEP)) + 1
        self.fixed = [np.full((self.ny, self.nx), -1, np.int32) for _ in range(NL)]    # pads, stubs (never ripped)
        self.wire = [np.full((self.ny, self.nx), -1, np.int32) for _ in range(NL)]     # routed copper
        # cells inside the copper itself (not dilated): targets for joining a net
        self.core = {id(self.fixed): [np.full((self.ny, self.nx), -1, np.int32) for _ in range(NL)],
                     id(self.wire): [np.full((self.ny, self.nx), -1, np.int32) for _ in range(NL)]}
        X, Y = np.meshgrid(np.arange(self.nx) * STEP, np.arange(self.ny) * STEP)
        self.X, self.Y = X, Y
        m = 0.5 + 0.1
        self.keep = (X < m) | (Y < m) | (X > W - m) | (Y > H - m)
        for (hx, hy) in gen_pcb.HOLES:
            self.keep |= (X - hx) ** 2 + (Y - hy) ** 2 < 3.6 ** 2
        p24 = in_plane24(X, Y)
        near24 = ndimage.distance_transform_edt(~p24) * STEP < 0.6          # 0.3 zone clearance + margin
        self.plane24 = p24
        self.keep_l = [self.keep, self.keep, self.keep | near24, self.keep, self.keep]

    def ij(self, x, y):
        return int(round(y / STEP)), int(round(x / STEP))

    def box(self, x0, y0, x1, y1):
        i0, i1 = max(0, int(math.ceil(y0 / STEP))), min(self.ny - 1, int(math.floor(y1 / STEP)))
        j0, j1 = max(0, int(math.ceil(x0 / STEP))), min(self.nx - 1, int(math.floor(x1 / STEP)))
        return i0, i1, j0, j1

    def paint_box(self, arr, layers, net, x0, y0, x1, y1, core=True):
        for grow, tgt in ((HALF_DIAG, arr), (0.0, self.core[id(arr)]))[:2 if core else 1]:
            i0, i1, j0, j1 = self.box(x0 - grow, y0 - grow, x1 + grow, y1 + grow)
            if i1 < i0 or j1 < j0:
                i, j = self.ij((x0 + x1) / 2, (y0 + y1) / 2)
                i0 = i1 = i
                j0 = j1 = j
            for L in layers:
                tgt[L][i0:i1 + 1, j0:j1 + 1] = net

    def paint_seg(self, arr, L, net, x0, y0, x1, y1, w, core=True):
        r = w / 2 + HALF_DIAG
        i0, i1, j0, j1 = self.box(min(x0, x1) - r, min(y0, y1) - r, max(x0, x1) + r, max(y0, y1) + r)
        if i1 < i0 or j1 < j0:
            return
        X = self.X[i0:i1 + 1, j0:j1 + 1]
        Y = self.Y[i0:i1 + 1, j0:j1 + 1]
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1) if L2 > 0 else 0.0
        d2 = (X - (x0 + t * dx)) ** 2 + (Y - (y0 + t * dy)) ** 2
        sub = arr[L][i0:i1 + 1, j0:j1 + 1]
        sub[d2 <= r * r] = net
        if core:
            c = self.core[id(arr)][L][i0:i1 + 1, j0:j1 + 1]
            c[d2 <= (w / 2) ** 2 + 1e-9] = net


def pad_inside(G, pad, margin=0.03):
    """Grid cells whose centre lies inside the copper of the pad (its real shape: oval, round, rounded rectangle),
    at least `margin` from the edge, so a track ending there is joined to the pad."""
    bb = pad.GetBoundingBox()
    i0, i1, j0, j1 = G.box(mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
    m = int(margin * 1e6)
    out = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            x, y = int(round(j * STEP * 1e6)), int(round(i * STEP * 1e6))
            if all(pad.HitTest(pcbnew.VECTOR2I(x + dx, y + dy)) for dx, dy in ((0, 0), (m, 0), (-m, 0), (0, m), (0, -m))):
                out.append((i, j))
    if not out:
        out = [G.ij(mm(pad.GetPosition().x), mm(pad.GetPosition().y))]
    return out


def pad_layers(pad):
    if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
        return tuple(range(NL))
    return (0,) if pad.IsOnLayer(pcbnew.F_Cu) else (1,)


def is_ep(pad):
    bb = pad.GetBoundingBox()
    return mm(bb.GetWidth()) > 3.0 and mm(bb.GetHeight()) > 3.0 and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD


class Router:
    do_stubs = True                        # False when the board already carries its copper (finish_route.py)

    def __init__(self, board):
        self.b = board
        self.G = Grid(gen_pcb.W, gen_pcb.H)
        self.nets = {n.GetNetname(): n for n in board.GetNetsByName().values() if n.GetNetname()}
        self.nid = {name: i for i, name in enumerate(sorted(self.nets))}
        self.name = {i: n for n, i in self.nid.items()}
        self.pads = {}                     # net -> [(fp, pad)]
        self.stub_end = {}                 # (ref, pad) -> (L, x, y) start of the search
        self.tied = set()                  # (ref, pad) tied to the exposed pad
        self.fine = set()                  # (ref, pad) of fine-pitch pins
        self.fixed_tracks = []             # (L, net, x0, y0, x1, y1, w)
        self.wires = {}                    # net -> {"t": [...], "v": [...]}
        self.report = {"failed": [], "ripped": {}, "neck": 0}
        self.hist = [np.zeros((self.G.ny, self.G.nx), np.float32) for _ in range(NL)]
        self.holes = np.zeros((self.G.ny, self.G.nx), bool)        # drill centres (pads with holes, vias)
        self.inside = {}                   # (ref, pad) -> grid cells inside the pad copper
        self.fixed_vias = []               # (net, x, y): vias at the end of inward stubs (never ripped)
        self.via_end = {}                  # (ref, pad) -> (x, y) of the via its stub ends in
        NPTH = -2
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                bb = pad.GetBoundingBox()
                name = pad.GetNetname()
                owner = self.nid.get(name, NPTH)
                self.G.paint_box(self.G.fixed, pad_layers(pad), owner, mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()),
                                 core=False)                  # obstacle: the box; target: the real shape
                cells = pad_inside(self.G, pad)
                self.inside[(fp.GetReference(), pad.GetNumber())] = cells
                cf = self.G.core[id(self.G.fixed)]
                for L in pad_layers(pad):
                    for (i, j) in cells:
                        cf[L][i, j] = owner
                if name in self.nid:
                    self.pads.setdefault(name, []).append((fp, pad))
                if pad.GetDrillSize().x > 0:
                    i, j = self.G.ij(mm(pad.GetPosition().x), mm(pad.GetPosition().y))
                    self.holes[i, j] = True
        if self.do_stubs:
            self.stubs()
        else:
            self.inward, self.padboxes = [], []
        # escape rings: (window, nets of the IC, net -> cells of the window the net may use). Inside the ring a net of
        # the IC keeps to the lane from its own pins straight out to the ring edge (1.0 mm either side of the pin axis),
        # so it does not cut across the escapes of the other pins or under the package; supply nets may use all of it.
        self.rings = []
        for fp in board.GetFootprints():
            pads = [p for p in fp.Pads() if p.GetNetname()]
            if RING <= 0 or not any((fp.GetReference(), p.GetNumber()) in self.fine for p in pads) or len(pads) < 16:
                continue
            xs = [mm(p.GetBoundingBox().GetLeft()) for p in pads] + [mm(p.GetBoundingBox().GetRight()) for p in pads]
            ys = [mm(p.GetBoundingBox().GetTop()) for p in pads] + [mm(p.GetBoundingBox().GetBottom()) for p in pads]
            rx0, ry0, rx1, ry1 = min(xs) - RING, min(ys) - RING, max(xs) + RING, max(ys) + RING
            i0, i1, j0, j1 = self.G.box(rx0, ry0, rx1, ry1)
            win = (slice(i0, i1 + 1), slice(j0, j1 + 1))
            WX, WY = self.G.X[win], self.G.Y[win]
            cx, cy = mm(fp.GetPosition().x), mm(fp.GetPosition().y)
            own = {}
            for p in pads:
                n = p.GetNetname()
                if n in FULL_RING:
                    continue
                px, py = mm(p.GetPosition().x), mm(p.GetPosition().y)
                bb = p.GetBoundingBox()
                if is_ep(p):
                    continue
                if mm(bb.GetWidth()) >= mm(bb.GetHeight()):            # pin axis along x
                    lane = (np.abs(WY - py) <= 1.0) & ((WX >= px - 0.3) if px > cx else (WX <= px + 0.3))
                else:
                    lane = (np.abs(WX - px) <= 1.0) & ((WY >= py - 0.3) if py > cy else (WY <= py + 0.3))
                own[n] = own.get(n, np.zeros_like(lane)) | lane
            self.rings.append((win, {p.GetNetname() for p in pads}, own))

    # ------------------------------------------------------------------------------------------------ copper
    def add_fixed(self, L, net, x0, y0, x1, y1, w):
        self.fixed_tracks.append((L, net, x0, y0, x1, y1, w))
        self.G.paint_seg(self.G.fixed, L, self.nid[net], x0, y0, x1, y1, w)

    def add_fixed_via(self, net, x, y):
        self.fixed_vias.append((net, x, y))
        i, j = self.G.ij(x, y)
        self.holes[i, j] = True
        for L in range(NL):
            self.G.paint_seg(self.G.fixed, L, self.nid[net], x, y, x, y, via_size(net)[0])

    def add_wire(self, net, L, x0, y0, x1, y1, w):
        self.wires.setdefault(net, {"t": [], "v": []})["t"].append((L, x0, y0, x1, y1, w))
        self.G.paint_seg(self.G.wire, L, self.nid[net], x0, y0, x1, y1, w)

    def add_via(self, net, x, y):
        self.wires.setdefault(net, {"t": [], "v": []})["v"].append((x, y))
        i, j = self.G.ij(x, y)
        self.holes[i, j] = True
        for L in range(NL):
            self.G.paint_seg(self.G.wire, L, self.nid[net], x, y, x, y, via_size(net)[0])

    def rip(self, net):
        for (x, y) in self.wires.get(net, {"v": []})["v"]:
            i, j = self.G.ij(x, y)
            self.holes[i, j] = False
        self.wires.pop(net, None)
        k = self.nid[net]
        cw = self.G.core[id(self.G.wire)]
        for L in range(NL):
            self.G.wire[L][self.G.wire[L] == k] = -1
            cw[L][cw[L] == k] = -1
        for n2, w in self.wires.items():          # repaint the others where they shared cells
            for (L, x0, y0, x1, y1, wd) in w["t"]:
                self.G.paint_seg(self.G.wire, L, self.nid[n2], x0, y0, x1, y1, wd)
            for (x, y) in w["v"]:
                for L in range(NL):
                    self.G.paint_seg(self.G.wire, L, self.nid[n2], x, y, x, y, via_size(n2)[0])

    def owner(self, L):
        o = self.G.wire[L].copy()
        m = self.G.fixed[L] != -1
        o[m] = self.G.fixed[L][m]
        return o

    # ------------------------------------------------------------------------------------------------ stubs
    def inward_clear(self, net, seg, w):
        """An inward stub (pad to via) keeps 0.2 mm + 0.05 mm from the stubs and vias of other nets laid so far, and its
        via keeps the hole spacing (0.25 mm between 0.3 mm drills) from every other via. At the package corners the
        stubs of two sides meet."""
        vd = VIA_D
        x1, y1 = seg[2], seg[3]
        for n2, (bx0, by0, bx1, by1) in self.padboxes:     # the via passes every layer: pads of other nets (the
            if n2 != net:                                  # decoupling capacitors under the MCU on the bottom side)
                ddx = max(bx0 - x1, 0.0, x1 - bx1)
                ddy = max(by0 - y1, 0.0, y1 - by1)
                if math.hypot(ddx, ddy) < vd / 2 + CLR:
                    return False
        for n2, s2, w2 in self.inward:
            vx, vy = s2[2], s2[3]
            gap = math.hypot(x1 - vx, y1 - vy)
            if gap < vd + 0.25 + 0.05:                     # hole to hole (0.55) and, for other nets, copper to copper
                if n2 != net or gap < VIA_DRILL + 0.25 + 0.05:
                    return False
            if n2 == net:
                continue
            if seg_dist(seg, s2) < (w + w2) / 2 + CLR:     # stub to stub
                return False
            if seg_dist(seg, (vx, vy, vx, vy)) < w / 2 + vd / 2 + CLR:      # my stub to its via
                return False
            if seg_dist(s2, (x1, y1, x1, y1)) < w2 / 2 + vd / 2 + CLR:      # its stub to my via
                return False
        return True

    def stubs(self):
        self.inward = []                                   # (net, (x0, y0, x1, y1), width) of the inward stubs
        self.padboxes = []
        for fp in self.b.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                self.padboxes.append((p.GetNetname(), (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))))
        for fp in self.b.GetFootprints():
            pads = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.GetNetname()]
            if len(pads) < 6:
                continue
            ep = [p for p in pads if is_ep(p)]
            ep_net = ep[0].GetNetname() if ep else None
            cx, cy = mm(fp.GetPosition().x), mm(fp.GetPosition().y)
            pts = [(mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in pads if not is_ep(p)]
            inw = INWARD.get(fp.GetReference(), ())
            # supply pins first: they go inward to the via of their decoupling capacitor under the package; a ground
            # pin beside them (VSS next to VDD, 0.5 mm apart) goes inward only where that leaves room, else outward
            pads = sorted(pads, key=lambda q: 0 if q.GetNetname() in inw and q.GetNetname() not in PLANES else 1)
            for p in pads:
                if is_ep(p):
                    continue
                px, py = mm(p.GetPosition().x), mm(p.GetPosition().y)
                bb = p.GetBoundingBox()
                sx, sy = mm(bb.GetWidth()), mm(bb.GetHeight())
                near = min((math.hypot(px - qx, py - qy) for (qx, qy) in pts if (qx, qy) != (px, py)), default=9)
                if near > 1.0:
                    continue
                key = (fp.GetReference(), p.GetNumber())
                self.fine.add(key)
                net = p.GetNetname()
                along_x = sx >= sy
                d = (1.0 if px > cx else -1.0) if along_x else (1.0 if py > cy else -1.0)
                half = (sx if along_x else sy) / 2
                wpad = min(sx, sy)
                if net == ep_net:                                 # tie to the exposed pad, under the package
                    ebb = ep[0].GetBoundingBox()
                    if along_x:
                        ex = mm(ebb.GetRight()) - 0.3 if px > cx else mm(ebb.GetLeft()) + 0.3
                        self.add_fixed(0, net, px, py, ex, py, wpad)
                    else:
                        ey = mm(ebb.GetBottom()) - 0.3 if py > cy else mm(ebb.GetTop()) + 0.3
                        self.add_fixed(0, net, px, py, px, ey, wpad)
                    self.tied.add(key)
                    continue
                if net in INWARD.get(fp.GetReference(), ()):      # inward to a via under the package
                    idx = round((py if along_x else px) / near)
                    w_in = min(wpad, 0.3)
                    lengths = (1.45, 0.55, 1.0, 1.9, 2.35) if idx % 2 else (0.55, 1.45, 1.0, 1.9, 2.35)
                    for L_in in lengths:                          # the first length clear of the other inward stubs
                        ex, ey = (px - d * (half + L_in), py) if along_x else (px, py - d * (half + L_in))
                        if self.inward_clear(net, (px, py, ex, ey), w_in):
                            break
                    else:
                        ex = None                                 # no room (package corner): leave outward instead
                    if ex is not None:
                        self.inward.append((net, (px, py, ex, ey), w_in))
                        self.add_fixed(0, net, px, py, ex, ey, w_in)
                        self.add_fixed_via(net, ex, ey)
                        if net in PLANES:
                            self.tied.add(key)
                        else:
                            self.via_end[key] = (ex, ey)
                        continue
                sig = width_of(net) == W_SIG and net not in PLANES
                if left_to_freerouting(net):                     # Freerouting makes its own fan-out
                    continue
                shunt_node = net.startswith("SH") and is_bridge(fp)
                stagger = early(net) or (net == "+24V" and is_bridge(fp)) or shunt_node
                if stagger:
                    # DRV8412 power side: PVDD and bootstrap pins alternate (32 +24V, 33 BST_B, 34 BST_C, 35 +24V), so
                    # their vias go in two rows, 0.6 and 1.5 mm beyond the pad: 1.1 mm between neighbouring vias.
                    # by pin number, so all three bridges get the same pattern (even pins near, odd pins far)
                    L_s = 0.6 if int(p.GetNumber()) % 2 == 0 else 1.5
                    if shunt_node:
                        # 27 +24V far, 28 M_U, 29 SH_A near, 30 SH_B far, 31 M_V, 32 +24V near: each motor output
                        # leaves (0.25 mm neck) past one via at a time, 0.21 mm from it, on the top layer
                        L_s = 2.1 - L_s
                    ex, ey = (px + d * (half + L_s), py) if along_x else (px, py + d * (half + L_s))
                    if shunt_node:                                # the shunts sit on the bottom side: via at the stub end
                        self.add_fixed(0, net, px, py, ex, ey, W_NECK)
                        self.add_fixed_via(net, ex, ey)
                        self.via_end[key] = (ex, ey)
                    elif early(net):
                        self.add_fixed(0, net, px, py, ex, ey, W_STUB)
                        self.add_fixed_via(net, ex, ey)
                        self.via_end[key] = (ex, ey)
                    else:                                         # the via sits at the stub end, in the In4 plane
                        self.add_fixed(0, net, px, py, ex, ey, 0.3)
                        self.add_fixed_via(net, ex, ey)
                        self.tied.add(key)
                    continue
                L_out = 0.7 if sig else 0.9
                if near < 0.55 or (sig and near < 0.7):          # 0.5 and 0.635 mm pitch: alternate short and long stubs
                    idx = round((py if along_x else px) / near)
                    L_out += 0.9 if idx % 2 else 0.0
                w = W_STUB if (sig or near < 0.55) else wpad       # 0.5 mm pitch: a pad-wide stub walls in the neighbours
                if is_bridge(fp) and net in POWER:                 # beside a 0.6 mm +24 V via 0.635 mm away: 0.21 mm gap
                    w = W_NECK
                ex, ey = (px + d * (half + L_out), py) if along_x else (px, py + d * (half + L_out))
                self.add_fixed(0, net, px, py, ex, ey, w)
                self.stub_end[key] = (0, ex, ey)

    # ------------------------------------------------------------------------------------------------ search
    def free(self, net, w, soft=False):
        """Usable cells per layer and via sites for net at width w. soft: routed copper of other nets is ignored
        (probe search), only pads and stubs block."""
        k = self.nid[net]
        out, vok = [], None
        for L in range(NL):
            o = self.G.fixed[L] if soft else self.owner(L)
            other = (o != -1) & (o != k)
            dist = ndimage.distance_transform_edt(~other) * STEP
            ok_l = (dist > w / 2 + CLR) & ~self.G.keep_l[L]
            if net in POWER and L not in OUTER:                  # 3 A on 35 um inner copper would need 2.3 mm
                ok_l[:] = False
            out.append(ok_l)
            ok = (dist > via_size(net)[0] / 2 + CLR) & ~self.G.keep
            vok = ok if vok is None else (vok & ok)
        vok = vok & (ndimage.distance_transform_edt(~self.holes) * STEP > HOLE_MIN)
        for win, nets, own in self.rings:
            if net in FULL_RING and net in nets:
                continue
            allow = own.get(net) if net in nets else None
            for L in range(NL):
                if allow is None:
                    out[L][win] = False
                else:
                    out[L][win] &= allow
            if allow is None:
                vok[win] = False
            else:
                vok[win] &= allow
        return out, vok

    def pad_cells(self, fp, pad):
        key = (fp.GetReference(), pad.GetNumber())
        if key in self.via_end:
            i, j = self.G.ij(*self.via_end[key])
            return {(L, i, j) for L in range(NL)}
        if key in self.stub_end:
            L0, x, y = self.stub_end[key]
            i, j = self.G.ij(x, y)
            return {(L0, i, j)}
        return {(L, i, j) for L in pad_layers(pad) for (i, j) in self.inside[key]}

    def net_cells(self, net):
        """All copper of a net as grid cells (pads, stubs, wires, vias), inside the copper: targets for tree growth."""
        k = self.nid[net]
        cf, cw = self.G.core[id(self.G.fixed)], self.G.core[id(self.G.wire)]
        out = set()
        for L in range(NL):
            ii, jj = np.nonzero((cf[L] == k) | (cw[L] == k))
            out |= {(L, int(i), int(j)) for i, j in zip(ii, jj)}
        return out

    def astar(self, sources, targets, free, vok, any_via=False, max_exp=400000, soft_pen=None, via_cost=12.0, pref=True, via_mask=None,
              hist=None):
        tset = targets
        if tset:
            ti = np.fromiter((t[1] for t in tset), int)
            tj = np.fromiter((t[2] for t in tset), int)
            bi0, bi1, bj0, bj1 = int(ti.min()), int(ti.max()), int(tj.min()), int(tj.max())

            def h(i, j):
                di = 0 if bi0 <= i <= bi1 else min(abs(i - bi0), abs(i - bi1))
                dj = 0 if bj0 <= j <= bj1 else min(abs(j - bj0), abs(j - bj1))
                return max(di, dj) + 0.414 * min(di, dj)
        else:
            def h(i, j):
                return 0.0
        if pref:                                   # F.Cu and In2 prefer x (j), B.Cu and In3 prefer y (i)
            cx = {(0, 1): 1.0, (0, -1): 1.0, (1, 0): 1.8, (-1, 0): 1.8}
            cy = {(1, 0): 1.0, (-1, 0): 1.0, (0, 1): 1.8, (0, -1): 1.8}
            base = {0: cx, 1: cy, 2: {(0, 1): 1.0, (0, -1): 1.0, (1, 0): 1.0, (-1, 0): 1.0}, 3: cx, 4: cy}
            kl = {L: (OUTER_K if L in OUTER else 1.0) for L in range(NL)}
            cost = {L: {d: v * kl[L] for d, v in base[L].items()} for L in range(NL)}
            dcost = {L: 1.414 * 1.25 * kl[L] for L in range(NL)}
        else:
            cost = {L: {(0, 1): 1.0, (0, -1): 1.0, (1, 0): 1.0, (-1, 0): 1.0} for L in range(NL)}
            dcost = {L: 1.414 for L in range(NL)}
        NB = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        openq, g, came = [], {}, {}
        for s in sources:
            g[s] = 0.0
            heapq.heappush(openq, (h(s[1], s[2]), 0.0, s))
        n = 0
        ny, nx = self.G.ny, self.G.nx
        while openq:
            f, gc, cur = heapq.heappop(openq)
            if gc > g.get(cur, 1e18):
                continue
            L, i, j = cur
            if cur in tset or (any_via and vok[i, j] and cur not in sources and (via_mask is None or via_mask[i, j])):
                path = [cur]
                while path[-1] in came:
                    path.append(came[path[-1]])
                return path[::-1]
            n += 1
            if n > max_exp:
                return None
            prev = came.get(cur)
            for di, dj in NB:
                ii, jj = i + di, j + dj
                if not (0 <= ii < ny and 0 <= jj < nx):
                    continue
                nxt = (L, ii, jj)
                if not (free[L][ii, jj] or nxt in tset):
                    continue
                c = cost[L][(di, dj)] if (di == 0 or dj == 0) else dcost[L]
                if prev is not None and prev[0] == L and (i - prev[1], j - prev[2]) != (di, dj):
                    c += 0.3                                         # bends
                if soft_pen is not None and soft_pen[L][ii, jj]:
                    c += PROBE_PEN
                if hist is not None:
                    c += float(hist[L][ii, jj])
                ng = gc + c
                if ng < g.get(nxt, 1e18):
                    g[nxt] = ng
                    came[nxt] = cur
                    heapq.heappush(openq, (ng + h(ii, jj), ng, nxt))
            if vok[i, j] and not any_via:
                for L2 in range(NL):
                    if L2 == L:
                        continue
                    nxt = (L2, i, j)
                    if free[L2][i, j] or nxt in tset:
                        ng = gc + via_cost + (PROBE_PEN if soft_pen is not None and soft_pen[L2][i, j] else 0.0) + \
                            (float(hist[L2][i, j]) if hist is not None else 0.0)
                        if ng < g.get(nxt, 1e18):
                            g[nxt] = ng
                            came[nxt] = cur
                            heapq.heappush(openq, (ng + h(i, j), ng, nxt))
        return None

    def commit(self, net, path, w_of):
        """Path cells -> straight segments (width from w_of(cell)) and vias."""
        runs, cur = [], [path[0]]
        for c in path[1:]:
            if c[0] != cur[-1][0]:
                runs.append(cur)
                self.add_via(net, c[2] * STEP, c[1] * STEP)
                cur = [c]
            else:
                cur.append(c)
        runs.append(cur)
        for run in runs:
            pts = []
            for c in run:
                w = w_of(c)
                if len(pts) >= 2 and pts[-1][3] == w and pts[-2][3] == w:
                    a, b = pts[-2], pts[-1]
                    if (b[1] - a[1]) * (c[2] - b[2]) == (b[2] - a[2]) * (c[1] - b[1]):
                        pts[-1] = (c[0], c[1], c[2], w)
                        continue
                pts.append((c[0], c[1], c[2], w))
            for a, b in zip(pts, pts[1:]):
                self.add_wire(net, a[0], a[2] * STEP, a[1] * STEP, b[2] * STEP, b[1] * STEP, min(a[3], b[3]))

    # ------------------------------------------------------------------------------------------------ nets
    def neck_mask(self, net):
        """Cells within NECK_R of a fine-pitch pad of the net (pad-width tracks allowed there)."""
        m = np.zeros((self.G.ny, self.G.nx), bool)
        for fp, pad in self.pads.get(net, []):
            if (fp.GetReference(), pad.GetNumber()) in self.fine:
                i, j = self.G.ij(mm(pad.GetPosition().x), mm(pad.GetPosition().y))
                m[i, j] = True
        if not m.any():
            return None
        return ndimage.distance_transform_edt(~m) * STEP <= NECK_R

    def connect(self, net, sources, targets, w, any_via=False, soft=False, max_exp=400000, via_mask=None):
        """Route sources -> targets at width w (neck width near fine-pitch pads). Returns the path or None."""
        free, vok = self.free(net, w)
        neck = self.neck_mask(net) if w > W_NECK else None
        if neck is not None:
            fn, _ = self.free(net, W_NECK)
            free = [np.where(neck, fn[L], free[L]) for L in range(NL)]
        pen = None
        if soft:
            fs, vs = self.free(net, w, soft=True)
            if neck is not None:
                fsn, _ = self.free(net, W_NECK, soft=True)
                fs = [np.where(neck, fsn[L], fs[L]) for L in range(NL)]
            pen = [fs[L] & ~free[L] for L in range(NL)]
            free, vok = fs, vs
        power = net in POWER
        path = self.astar(sources, targets, free, vok, any_via=any_via, max_exp=max_exp, soft_pen=pen,
                          via_cost=60.0 if power else 12.0, pref=not power, via_mask=via_mask, hist=self.hist)
        if path is None or soft:
            return path

        def w_of(c):
            return W_NECK if (neck is not None and neck[c[1], c[2]]) else w
        self.commit(net, path, w_of)
        if neck is not None:
            self.report["neck"] += 1
        return path

    def blockers(self, net, path, w):
        """Nets whose routed copper lies within the clearance of a probe path."""
        k = self.nid[net]
        r = int(math.ceil((w / 2 + CLR + 0.4) / STEP))
        out = set()
        for (L, i, j) in path:
            sub = self.G.wire[L][max(0, i - r):i + r + 1, max(0, j - r):j + r + 1]
            for v in np.unique(sub):
                if v >= 0 and v != k:
                    out.add(self.name[int(v)])
        return out - set(PLANES)

    def congest(self, net, path, w):
        """Add HIST_W to the cells of a probe path that lie within the clearance of another net's routed copper."""
        if HIST_W <= 0:
            return
        k = self.nid[net]
        r = int(math.ceil((w / 2 + CLR) / STEP))
        for (L, i, j) in path:
            sub = self.G.wire[L][max(0, i - r):i + r + 1, max(0, j - r):j + r + 1]
            if ((sub >= 0) & (sub != k)).any():
                self.hist[L][i, j] += HIST_W

    def cells_near_pad(self, fp, pad):
        bb = pad.GetBoundingBox()
        i0, i1, j0, j1 = self.G.box(mm(bb.GetLeft()) - 1.0, mm(bb.GetTop()) - 1.0, mm(bb.GetRight()) + 1.0, mm(bb.GetBottom()) + 1.0)
        k = self.nid[pad.GetNetname()]
        out = set()
        cf = self.G.core[id(self.G.fixed)]
        for L in range(NL):
            ii, jj = np.nonzero(cf[L][i0:i1 + 1, j0:j1 + 1] == k)
            out |= {(L, int(i) + i0, int(j) + j0) for i, j in zip(ii, jj)}
        return out

    def route_plane_net(self, net):
        """Vias beside the SMD pads of passives; fine-pitch pins to the nearest copper of the net. +24 V: vias only
        inside the In4 plane; pads outside it are joined to the net by a track."""
        fails = []
        vmask = self.G.plane24 if net == "+24V" else None
        outside = []
        for fp, pad in self.pads.get(net, []):
            key = (fp.GetReference(), pad.GetNumber())
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or is_ep(pad) or key in self.tied or key in self.fine:
                continue
            if vmask is not None and not in_plane24(mm(pad.GetPosition().x), mm(pad.GetPosition().y)):
                outside.append((fp, pad))
                continue
            area = mm(pad.GetBoundingBox().GetWidth()) * mm(pad.GetBoundingBox().GetHeight())
            for _ in range(2 if area > 2.0 else 1):
                path = self.connect(net, self.pad_cells(fp, pad), set(), 0.3, any_via=True, max_exp=60000, via_mask=vmask)
                if path is None:
                    fails.append(f"{net}:{key[0]}.{key[1]}")
                    break
                L, i, j = path[-1]
                self.add_via(net, j * STEP, i * STEP)
        for fp, pad in self.pads.get(net, []):
            key = (fp.GetReference(), pad.GetNumber())
            if key not in self.fine or key in self.tied:
                continue
            src = self.pad_cells(fp, pad)
            # only vias reach the plane: the pin's own stub, or another pin's stub, is no target (the search started on
            # the stub end and stopped there at once, so three MCU ground pins never got a via)
            vias = self.wires.get(net, {"v": []})["v"] + [(x, y) for (n, x, y) in self.fixed_vias if n == net]
            tgt = {(L, *self.G.ij(x, y)) for (x, y) in vias for L in range(NL)}
            w = W_POWER if net in POWER else W_MID
            path = self.connect(net, src, tgt, w, any_via=True, max_exp=200000, via_mask=vmask)
            if path is None:
                path = self.connect(net, src, tgt, W_SIG, any_via=True, max_exp=200000, via_mask=vmask)
            if path is None:
                fails.append(f"{net}:{key[0]}.{key[1]}")
                continue
            L, i, j = path[-1]
            if (L, i, j) not in tgt:
                self.add_via(net, j * STEP, i * STEP)
        for fp, pad in outside:                          # e.g. the bus-voltage divider: a track into the plane region, a via
            src = self.pad_cells(fp, pad)
            path = None
            for w in (0.3, W_SIG):
                path = self.connect(net, src, set(), w, any_via=True, max_exp=2000000, via_mask=vmask)
                if path is not None:
                    break
            if path is None:
                fails.append(f"{net}:{fp.GetReference()}.{pad.GetNumber()}")
                continue
            L, i, j = path[-1]
            self.add_via(net, j * STEP, i * STEP)
        return fails

    def kelvin(self, net):
        """Shunt nodes (SHx): the 1 kOhm sense resistor joins the shunt pad itself, not the nearest copper of the net.
        The 0.8 mm track from the bridge pin to the shunt has about 2 mOhm (6 mm, 70 um), 20 % of the 10 mOhm shunt.
        Returns (sense pads, cells of the shunt pads)."""
        if not net.startswith("SH"):
            return [], set()
        name = lambda fp: str(fp.GetFPID().GetLibItemName())
        sense = [(fp, p) for fp, p in self.pads[net] if name(fp).startswith("R_0402")]
        shunt = set()
        for fp, p in self.pads[net]:
            if name(fp).startswith("R_2512"):
                shunt |= self.pad_cells(fp, p)
        return sense, shunt

    def route_net(self, net, tree=None, skip=()):
        """Tree growth: join each remaining pad to the nearest part of the net, then the sense pads of a shunt node to
        the shunt. Returns the first failure or None."""
        w = width_of(net)
        sense, shunt = self.kelvin(net)
        key = lambda x: (x[0].GetReference(), x[1].GetNumber())
        pl = [x for x in self.pads[net] if key(x) not in skip and key(x) not in {key(y) for y in sense}]
        if tree is None:
            tree = set(self.pad_cells(*pl[0]))
            pl = pl[1:]
        else:                                    # resumed after a failure: the copper already laid is part of the tree
            tree = set(tree) | self.net_cells(net)
        rest = [x for x in pl if not (self.pad_cells(*x) & tree)]
        while rest:
            ti = np.mean([c[1] for c in tree])
            tj = np.mean([c[2] for c in tree])
            rest.sort(key=lambda fp_pad: math.hypot(mm(fp_pad[1].GetPosition().y) / STEP - ti, mm(fp_pad[1].GetPosition().x) / STEP - tj))
            fp, pad = rest.pop(0)
            src = self.pad_cells(fp, pad)
            path = self.connect(net, src, tree, w)
            if path is None:
                return (fp, pad, src, tree, w)
            tree |= set(path) | src
        for fp, pad in sense:
            if key((fp, pad)) in skip:
                continue
            src = self.pad_cells(fp, pad)
            path = self.connect(net, src, shunt, W_SIG)
            if path is None:
                return (fp, pad, src, shunt, W_SIG)
            tree |= set(path) | src
        return None

    def route_net_budget(self, net):
        """Route a net again with a large search budget (used when no other net is in the way)."""
        w = width_of(net)
        sense, shunt = self.kelvin(net)
        sk = {(fp.GetReference(), p.GetNumber()) for fp, p in sense}
        pl = [x for x in self.pads[net] if (x[0].GetReference(), x[1].GetNumber()) not in sk]
        tree = set(self.pad_cells(*pl[0]))
        for fp, pad in pl[1:]:
            src = self.pad_cells(fp, pad)
            if src & tree:
                continue
            path = self.connect(net, src, tree, w, max_exp=3000000)
            if path is None:
                return False
            tree |= set(path) | src
        for fp, pad in sense:
            path = self.connect(net, self.pad_cells(fp, pad), shunt, W_SIG, max_exp=3000000)
            if path is None:
                return False
        return True

    def run(self):
        t0 = time.time()
        for net in PLANES:
            f = self.route_plane_net(net)
            self.report["failed"] += f
            print(f"  plane {net}: {len(f)} failed, {time.time() - t0:.0f} s", flush=True)
        order = []
        for net, pl in self.pads.items():
            if net in PLANES or len(pl) < 2 or left_to_freerouting(net):
                continue
            sense = {(f.GetReference(), q.GetNumber()) for f, q in self.kelvin(net)[0]}
            pl = [x for x in pl if (x[0].GetReference(), x[1].GetNumber()) not in sense]   # shunt nodes: pin to shunt
            xs = [mm(p.GetPosition().x) for _, p in pl]
            ys = [mm(p.GetPosition().y) for _, p in pl]
            span = max(xs) - min(xs) + max(ys) - min(ys)
            order.append((0 if net in POWER else 0.5 if early(net) else 3 if net in LATE else 1 if net in MID else 2, span, net))
        order.sort()
        queue = [n for _, _, n in order]
        ripped = {}
        while queue:
            net = queue.pop(0)
            fail = self.route_net(net)
            if fail is None:
                continue
            fp, pad, src, tree, w = fail
            key = f"{net}:{fp.GetReference()}.{pad.GetNumber()}"
            if ripped.get(net, 0) >= MAX_RIP or time.time() - t0 > BUDGET_S:
                path = self.connect(net, src, tree, W_SIG) if w > W_SIG else None
                if path is None:
                    self.report["failed"].append(key)
                    tree = tree | src
                else:
                    self.report.setdefault("narrowed", []).append(key)
                    tree = tree | set(path) | src
                more = self.route_net(net, tree=tree, skip={(fp.GetReference(), pad.GetNumber())})
                if more is not None:
                    self.report["failed"].append(f"{net}:{more[0].GetReference()}.{more[1].GetNumber()}")
                continue
            probe = self.connect(net, src, tree, w, soft=True, max_exp=PROBE_EXP)
            if probe is None:
                self.report["failed"].append(key + " (no probe path)")
                continue
            bl_all = self.blockers(net, probe, w)
            # shunt nodes (pin to shunt, a few mm) are not ripped by the motor tracks, which have room to go around
            bl = {b for b in bl_all if not (b.startswith("SH") and not net.startswith("SH"))} if PROTECT_SH else bl_all
            self.congest(net, probe, w)
            if bl_all and not bl:
                self.report["failed"].append(key + " (behind a shunt node)")
                continue
            if not bl:                                      # the search ran out of budget, not of space
                self.rip(net)
                path_ok = self.route_net_budget(net)
                if not path_ok:
                    self.report["failed"].append(key + " (search budget)")
                continue
            for b_ in bl:
                self.rip(b_)
                if b_ not in queue:
                    queue.append(b_)
                self.report["ripped"][b_] = self.report["ripped"].get(b_, 0) + 1
            self.rip(net)
            ripped[net] = ripped.get(net, 0) + 1
            queue.insert(0, net)
            print(f"  {net}: ripped {sorted(bl)}  {time.time() - t0:.0f} s", flush=True)
        self.report["elapsed_s"] = round(time.time() - t0, 1)

    # ------------------------------------------------------------------------------------------------ output
    def prune(self):
        """Remove track segments with a free end (stubs of connections that stayed open), repeatedly."""
        ends = {}

        def key(x, y):
            return (round(x, 3), round(y, 3))
        removed = 0
        for _ in range(20):
            items = [("f", i, t) for i, t in enumerate(self.fixed_tracks)] + \
                    [("w", (n, i), t) for n, wd in self.wires.items() for i, t in enumerate(wd["t"])]
            pts = {}
            for kind, idx, t in items:
                if kind == "f":
                    L, net, x0, y0, x1, y1, w = t
                else:
                    net = idx[0]
                    L, x0, y0, x1, y1, w = t
                for p in ((x0, y0), (x1, y1)):
                    pts.setdefault((net, L), []).append((p, w))
            vias = {(n, key(x, y)) for n, wd in self.wires.items() for (x, y) in wd["v"]} | \
                {(n, key(x, y)) for (n, x, y) in self.fixed_vias}
            def touched(net, L, p, w, self_seg):
                x, y = p
                for fp_, pad in self.pads.get(net, []):
                    if L in pad_layers(pad) and pad.HitTest(pcbnew.VECTOR2I(int(round(x * 1e6)), int(round(y * 1e6)))):
                        return True
                if (net, key(x, y)) in vias:
                    return True
                # a fixed via off the 0.1 mm grid (bootstrap and inward stubs end at the pad's own coordinate) meets
                # its path at the nearest grid point, up to 0.071 mm away
                if any(abs(x - vx) <= 0.0711 and abs(y - vy) <= 0.0711 for (n_, vx, vy) in self.fixed_vias if n_ == net):
                    return True
                for kind, idx, t in items:
                    if (kind, idx) == self_seg:
                        continue
                    if kind == "f":
                        L2, n2, x0, y0, x1, y1, w2 = t
                    else:
                        n2 = idx[0]
                        L2, x0, y0, x1, y1, w2 = t
                    if n2 != net or L2 != L:
                        continue
                    dx, dy = x1 - x0, y1 - y0
                    L2_ = dx * dx + dy * dy
                    tt = 0.0 if L2_ == 0 else max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2_))
                    if math.hypot(x - (x0 + tt * dx), y - (y0 + tt * dy)) <= min(w2 / 2, 0.075) + 1e-3:   # on the centre line
                        return True
                return False
            drop_f, drop_w = set(), set()
            for kind, idx, t in items:
                if kind == "f":
                    L, net, x0, y0, x1, y1, w = t
                else:
                    net = idx[0]
                    L, x0, y0, x1, y1, w = t
                if not (touched(net, L, (x0, y0), w, (kind, idx)) and touched(net, L, (x1, y1), w, (kind, idx))):
                    (drop_f if kind == "f" else drop_w).add(idx)
            if not drop_f and not drop_w:
                break
            removed += len(drop_f) + len(drop_w)
            self.fixed_tracks = [t for i, t in enumerate(self.fixed_tracks) if i not in drop_f]
            for n, wd in self.wires.items():
                wd["t"] = [t for i, t in enumerate(wd["t"]) if (n, i) not in drop_w]
        self.report["pruned_segments"] = removed

    def write(self, out):
        self.prune()
        b = self.b
        layer = dict(enumerate(LAYER))

        def track(L, net, x0, y0, x1, y1, w):
            if abs(x0 - x1) < 1e-9 and abs(y0 - y1) < 1e-9:
                return
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
            t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
            t.SetWidth(MM(w))
            t.SetLayer(layer[L])
            t.SetNet(self.nets[net])
            t.SetLocked(POWER_ONLY)                        # exported to Freerouting as protected wires
            b.Add(t)
        for (L, net, x0, y0, x1, y1, w) in self.fixed_tracks:
            track(L, net, x0, y0, x1, y1, w)
        nt = nv = 0
        allv = {}
        for net, wd in self.wires.items():
            allv.setdefault(net, []).extend(wd["v"])
        for (net, x, y) in self.fixed_vias:
            allv.setdefault(net, []).append((x, y))
        for net, wd in self.wires.items():
            for (L, x0, y0, x1, y1, w) in wd["t"]:
                track(L, net, x0, y0, x1, y1, w)
                nt += 1
        for net, vl in allv.items():
            seen = set()
            for (x, y) in vl:
                k = (round(x, 3), round(y, 3))
                if k in seen:
                    continue
                seen.add(k)
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                vd, vdr = via_size(net)
                v.SetDrill(MM(vdr))
                v.SetWidth(MM(vd))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(self.nets[net])
                v.SetLocked(POWER_ONLY)
                b.Add(v)
                nv += 1
        self.report.update(tracks=nt + len(self.fixed_tracks), vias=nv)
        for lay in () if POWER_ONLY else (pcbnew.F_Cu, pcbnew.B_Cu):   # ground pour on the outer layers
            z = pcbnew.ZONE(b)
            z.SetLayer(lay)
            z.SetNet(self.nets["GND"])
            z.SetLocalClearance(MM(0.3))
            z.SetMinThickness(MM(0.25))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)     # solid: routing around small pads starves thermal spokes
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline()
            ol.NewOutline()
            for (x, y) in ((0.5, 0.5), (gen_pcb.W - 0.5, 0.5), (gen_pcb.W - 0.5, gen_pcb.H - 0.5), (0.5, gen_pcb.H - 0.5)):
                ol.Append(MM(x), MM(y))
            b.Add(z)
        for fp in b.GetFootprints():                       # designators on the fab layer only (assembly drawing)
            fp.Reference().SetVisible(False)
            fp.Value().SetVisible(False)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(out)


def main():
    path, _, _ = gen_pcb.build()
    board = pcbnew.LoadBoard(path)
    r = Router(board)
    r.run()
    tag = os.environ.get("ROUTE_TAG", "")
    out = os.path.join(gen_pcb.OUT, f"wrh-e01{tag}.kicad_pcb")
    r.write(out)
    json.dump(r.report, open(os.path.join(gen_pcb.OUT, f"route_report{tag}.json"), "w"), indent=1)
    print(json.dumps({k: (v if not isinstance(v, (list, dict)) else (len(v), list(v)[:15])) for k, v in r.report.items()}))


if __name__ == "__main__":
    main()
