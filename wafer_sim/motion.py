"""Robot moves in the robot's natural coordinates: rotation phi (rad), extension r (m) and handoff z (m).

Limits come from the parameter table and are applied to the wafer centre:
  extension: |r''| <= a_max, |r'| <= v_max, |r'''| <= j_max
  rotation at the retracted radius r_ret: tangential |r_ret phi''| <= a_max, |phi'| <= w_max,
      |r_ret phi'''| <= j_max. The centripetal part r_ret phi'^2 is not limited by the robot; it adds to the
      wafer acceleration and is what the slip check is for.
The slip-aware planner slows a loaded move down in time by k = sqrt(peak / a_safe) when its peak wafer
acceleration exceeds a_safe = mu_s g / margin (time scaling divides every acceleration by k^2).
"""
from __future__ import annotations

import math

import numpy as np

from . import trajectory as tr


def wrap(a):
    """Angle wrapped to (-pi, pi]."""
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def limits(P, loaded):
    f = 1.0 if loaded else P["empty_factor"]
    return P["a_max"] * f, P["j_max"] * f


def wafer_accel_rot(prof, r, dt=1e-3):
    """Peak in-plane acceleration (m/s^2) of a wafer at radius r during a rotation profile."""
    _, _, w, al, _ = prof.sample(dt)
    return float(np.max(np.hypot(r * al, r * w * w))) if len(w) else 0.0


def a_safe(P):
    return P["mu_s"] * P["g"] / P["slip_margin"]


def plan_rotate(P, dphi, loaded, r=None):
    """Rotation by dphi (rad) with the blade(s) retracted. Returns (profile, peak wafer accel)."""
    r = P["r_ret"] if r is None else r
    a, j = limits(P, loaded)
    prof = tr.make(P["profile"], dphi, P["w_max"], a / r, j / r)
    peak = wafer_accel_rot(prof, r)
    if loaded and P["slip_aware"] == "On" and peak > a_safe(P):
        k = math.sqrt(peak / a_safe(P))
        prof = prof.scaled(k)
        peak /= k * k
    return prof, peak


def plan_extend(P, dr, loaded):
    """Radial extension (dr > 0) or retraction (dr < 0). Returns (profile, peak wafer accel)."""
    a, j = limits(P, loaded)
    prof = tr.make(P["profile"], dr, P["v_max"], a, j)
    peak = prof.peaks[1]
    if loaded and P["slip_aware"] == "On" and peak > a_safe(P):
        k = math.sqrt(peak / a_safe(P))
        prof = prof.scaled(k)
        peak /= k * k
    return prof, peak


def plan_z(P, dz):
    return tr.make(P["profile"], dz, P["v_z"], P["a_z"], P["j_z"])


def station_moves(P, loaded_in, loaded_out):
    """Durations (s) of the moves at one station: extend, z, retract."""
    stroke = P["r_st"] - P["r_ret"]
    ext = plan_extend(P, stroke, loaded_in)[0]
    ret = plan_extend(P, -stroke, loaded_out)[0]
    z = plan_z(P, P["z_stroke"])
    return ext, z, ret
