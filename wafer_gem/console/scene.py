"""3D view of the cluster tool for the host console: the FreeCAD meshes (cad/mesh/parts.json) in VTK.

The host knows the tool only through SECS/GEM events, so the arm is animated from them: a WaferPicked or
WaferPlaced event at a station queues a move (rotate to the station, extend, hand the wafer over, retract).
When events arrive faster than the moves can be shown (high SimSpeed), the queue is cut to the last move.
The arm pose comes from the same inverse kinematics as the simulator (wafer centre radius r, wrist d_w behind it).
"""
from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path

import numpy as np
import pyvista as pv

ROOT = Path(__file__).resolve().parents[2]
MESH = ROOT / "cad" / "mesh" / "parts.json"

ACCENT = "#f26a1b"          # orange accent of the console theme
STATIC = {                  # part: (opacity, colour override or None)
    "support": (1.0, "#4a4e55"), "drive": (1.0, "#d9dadc"), "bellows": (1.0, None), "hub": (1.0, "#e4e5e7"),
    "transfer_chamber": (0.10, "#cfd3d8"), "slit_valve": (0.55, "#c9ccd0"),
    "pm_body": (0.16, "#cfd3d8"), "pm_chuck": (1.0, "#e9e6df"), "pm_pins": (1.0, None),
    "ll_body": (0.16, "#cfd3d8"), "ll_cassette": (1.0, "#b8bcc2"),
}
ARM_COLOURS = {"upper_arm": ACCENT, "forearm": "#eceae6", "wrist": "#dadbdd", "blade": "#f4f1ea", "pads": "#f4f1ea"}
ARM_B_COLOURS = {"upper_arm": "#f7a26e", "forearm": "#f3f1ee", "wrist": "#e4e5e7", "blade": "#f4f1ea", "pads": "#f4f1ea"}


def _poly(m):
    v = np.asarray(m["v"], float).reshape(-1, 3)
    f = np.asarray(m["f"], np.int64).reshape(-1, 3)
    faces = np.hstack([np.full((len(f), 1), 3, np.int64), f]).ravel()
    return pv.PolyData(v, faces)


def _rz(a, tx=0.0, ty=0.0, tz=0.0):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, tx], [s, c, 0, ty], [0, 0, 1, tz], [0, 0, 0, 1]], float)


def ik_polar(r, phi, L1, L2, elbow=1):
    x, y = r * math.cos(phi), r * math.sin(phi)
    c2 = max(-1.0, min(1.0, (x * x + y * y - L1 * L1 - L2 * L2) / (2 * L1 * L2)))
    t2 = -elbow * math.acos(c2)
    t1 = math.atan2(y, x) - math.atan2(L2 * math.sin(t2), L1 + L2 * math.cos(t2))
    return t1, t2


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


class ToolScene:
    """Owns the actors in a pyvista Plotter and moves them. Call tick(dt) from a GUI timer."""

    def __init__(self, plotter: pv.Plotter, stations: list[dict], r_ret: float, r_st: float):
        self.pl = plotter
        data = json.loads(MESH.read_text())
        self.meta = data["_meta"]
        subs = self.meta.get("subs", {})
        self.L1, self.L2, self.dw = self.meta["L1_m"], self.meta["L2_m"], self.meta["d_w_m"]
        self.z_tp = self.meta["z_tp_m"]
        self.r_ret, self.r_st = r_ret, r_st
        self.stations = {s["name"]: s for s in stations}
        self.station_actor_tint = {}
        polys = {k: _poly(v) for k, v in data.items() if not k.startswith("_")}
        colour = {k: v["color"] for k, v in data.items() if not k.startswith("_")}

        for part, (op, col) in STATIC.items():
            for k in [part] + subs.get(part, []):
                if k in polys:
                    c = col if (k == part and col) else colour[k]
                    self.pl.add_mesh(polys[k], color=c, opacity=op, smooth_shading=False, specular=0.25,
                                     specular_power=20, ambient=0.18, diffuse=0.85)
        # robot arms: one set always, a second set for the dual-arm robot
        self.arms = []
        for b, cols in enumerate((ARM_COLOURS, ARM_B_COLOURS)):
            acts = {}
            for part in ("upper_arm", "forearm", "wrist", "blade", "pads"):
                acts[part] = [self.pl.add_mesh(polys[part].copy(), color=cols[part], specular=0.45, specular_power=30,
                                               ambient=0.2, diffuse=0.85)]
                for k in subs.get(part, []):
                    acts[part].append(self.pl.add_mesh(polys[k].copy(), color=colour[k], specular=0.4, ambient=0.2))
            self.arms.append(acts)
        # wafers: one per PM, one per blade
        self.wafer_poly = polys["wafer"]
        self.pm_wafer = {}
        for name, s in self.stations.items():
            if s["kind"] == "PM":
                a = self.pl.add_mesh(self.wafer_poly.copy(), color="#5d6b8a", specular=0.9, specular_power=60, ambient=0.25)
                a.user_matrix = _rz(0, self.r_st * math.cos(math.radians(s["angle"])),
                                    self.r_st * math.sin(math.radians(s["angle"])), 0.070)
                a.SetVisibility(False)
                self.pm_wafer[name] = a
        self.blade_wafer = [self.pl.add_mesh(self.wafer_poly.copy(), color="#5d6b8a", specular=0.9, specular_power=60,
                                             ambient=0.25) for _ in range(2)]
        for a in self.blade_wafer:
            a.SetVisibility(False)
        # status rings on the PM lids: orange = processing, green = done, red = alarm
        self.rings = {}
        for name, s in self.stations.items():
            if s["kind"] != "PM":
                continue
            ang = math.radians(s["angle"])
            ring = pv.Disc(center=(self.r_st * math.cos(ang), self.r_st * math.sin(ang), 0.33), inner=0.19, outer=0.215,
                           c_res=96)
            self.rings[name] = self.pl.add_mesh(ring, color="#d0d0d0", ambient=0.9, diffuse=0.2, specular=0.0)
        # pose state
        self.dual = False
        self.phi = math.radians(self.stations.get("LL-A", {"angle": 234})["angle"])
        self.r = [r_ret, r_ret]
        self.blade = [None, None]            # wafer id on each blade
        self.queue: deque = deque()
        self.move = None
        self._apply()

    # ---- public ---------------------------------------------------------------------------------------------
    def set_dual(self, dual: bool):
        self.dual = dual
        for acts in self.arms[1].values():
            for a in acts:
                a.SetVisibility(dual)
        self._apply()

    def reset(self):
        self.queue.clear(); self.move = None
        self.blade = [None, None]
        self.r = [self.r_ret, self.r_ret]
        for a in self.pm_wafer.values():
            a.SetVisibility(False)
        for name in self.rings:
            self.set_ring(name, "idle")
        self._apply()

    def pick(self, station: str, wafer: int):
        self._enqueue("pick", station, wafer)

    def place(self, station: str, wafer: int):
        self._enqueue("place", station, wafer)

    def set_ring(self, station: str, state: str):
        col = {"idle": "#d0d0d0", "busy": ACCENT, "done": "#2e9e5b", "alarm": "#d64534"}[state]
        if station in self.rings:
            self.rings[station].prop.color = col

    def tick(self, dt: float):
        """Advance the animation by dt seconds of wall time. Returns True when the scene changed."""
        if self.move is None and self.queue:
            self.move = dict(self.queue.popleft(), t=0.0, phi0=self.phi)
        if self.move is None:
            return False
        m = self.move
        m["t"] += dt
        b = m["arm"]
        target = m["phi"] - b * math.pi
        dphi = (target - m["phi0"] + math.pi) % (2 * math.pi) - math.pi
        T_rot = 0.25 + 0.35 * abs(dphi) / math.pi
        T_ext = 0.30
        t = m["t"]
        if t < T_rot:
            self.phi = m["phi0"] + dphi * _ease(t / T_rot)
        elif t < T_rot + T_ext:
            self.phi = m["phi0"] + dphi
            self.r[b] = self.r_ret + (self.r_st - self.r_ret) * _ease((t - T_rot) / T_ext)
        elif t < T_rot + 2 * T_ext:
            if not m.get("handed"):
                self._hand_over(m)
                m["handed"] = True
            self.r[b] = self.r_st - (self.r_st - self.r_ret) * _ease((t - T_rot - T_ext) / T_ext)
        else:
            self.r[b] = self.r_ret
            if not m.get("handed"):
                self._hand_over(m)
            self.move = None
        self._apply()
        return True

    # ---- internals ------------------------------------------------------------------------------------------
    def _enqueue(self, kind, station, wafer):
        s = self.stations.get(station)
        if s is None:
            return
        arm = 0
        if self.dual:
            # dual arm: picks on arm A, places on the arm that holds the wafer
            arm = 1 if (kind == "place" and self.blade[1] == wafer) or (kind == "pick" and self.blade[0] is not None) else 0
        self.queue.append(dict(kind=kind, station=station, wafer=wafer, arm=arm, phi=math.radians(s["angle"])))
        if len(self.queue) > 3:                 # events faster than the animation: show only the latest moves
            while len(self.queue) > 1:
                self._hand_over(self.queue.popleft(), quiet=True)
            if self.move is not None:
                self._hand_over(self.move, quiet=True)
                self.move = None

    def _hand_over(self, m, quiet=False):
        b, st = m["arm"], m["station"]
        if m["kind"] == "pick":
            self.blade[b] = m["wafer"]
            if st in self.pm_wafer:
                self.pm_wafer[st].SetVisibility(False)
                self.set_ring(st, "idle")
        else:
            if self.blade[b] == m["wafer"]:
                self.blade[b] = None
            elif self.blade[1 - b] == m["wafer"]:
                self.blade[1 - b] = None
            if st in self.pm_wafer:
                self.pm_wafer[st].SetVisibility(True)
                self.set_ring(st, "busy")
        if quiet:
            self.phi = m["phi"] - b * math.pi

    def _apply(self):
        for b, acts in enumerate(self.arms):
            if b == 1 and not self.dual:
                continue
            d = self.phi + b * math.pi
            zb = -0.03 * b
            rw = max(abs(self.L1 - self.L2) + 1e-6, min(self.L1 + self.L2 - 1e-6, self.r[b] - self.dw))
            t1, t2 = ik_polar(rw, d, self.L1, self.L2, 1 if b == 0 else -1)
            ex, ey = self.L1 * math.cos(t1), self.L1 * math.sin(t1)
            wx, wy = rw * math.cos(d), rw * math.sin(d)
            mats = {"upper_arm": _rz(t1, 0, 0, zb), "forearm": _rz(t1 + t2, ex, ey, zb)}
            for k in ("wrist", "blade", "pads"):
                mats[k] = _rz(d, wx, wy, 0.0)
            for part, acts_k in acts.items():
                for a in acts_k:
                    a.user_matrix = mats[part]
            w = self.blade_wafer[b]
            if self.blade[b] is not None:
                w.user_matrix = _rz(0, self.r[b] * math.cos(d), self.r[b] * math.sin(d), self.z_tp)
                w.SetVisibility(True)
            else:
                w.SetVisibility(False)


def style_plotter(pl: pv.Plotter):
    """Product-shot look: warm light background, three soft lights, anti-aliasing, a camera like the reference."""
    pl.set_background("#f1eee9", top="#fbfaf8")
    pl.remove_all_lights()
    pl.add_light(pv.Light(position=(2.5, -3.0, 4.0), focal_point=(0, 0, 0), intensity=0.85, light_type="scene light"))
    pl.add_light(pv.Light(position=(-3.0, 2.0, 2.5), focal_point=(0, 0, 0), intensity=0.35, light_type="scene light"))
    pl.add_light(pv.Light(position=(0.0, 0.0, 5.0), focal_point=(0, 0, 0), intensity=0.30, light_type="scene light"))
    try:
        pl.enable_anti_aliasing("ssaa")
    except Exception:                                            # noqa: BLE001 - older VTK
        pass
    pl.camera_position = [(1.55, -3.05, 2.85), (0.0, 0.12, -0.32), (0, 0, 1)]
    pl.camera.view_angle = 30
