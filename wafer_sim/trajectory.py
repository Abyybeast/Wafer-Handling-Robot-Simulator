"""Rest-to-rest point-to-point profiles built from constant-jerk segments.

A profile is a list of segments (T, a0, j): duration T (s), acceleration at the segment start a0 and constant
jerk j. Position, speed and acceleration are integrated exactly, so the same segments evaluated in Python and
in the web page (web/physics.js) give identical numbers.

double_s(): symmetric jerk-limited ("S-curve", 7 segments) profile, Biagiotti & Melchiorri (2008),
    Trajectory Planning for Automatic Machines and Robots, Springer, sec. 3.4 (double S with v0 = v1 = 0).
trapezoid(): acceleration-limited profile with infinite jerk (3 segments), for comparison.
"""
from __future__ import annotations

import math

import numpy as np


class Profile:
    """Exact piecewise-cubic motion of displacement ``h`` (signed) from rest to rest."""

    def __init__(self, segs, sign=1.0):
        self.segs = [(float(T), float(a0), float(j)) for (T, a0, j) in segs if T > 0.0]
        self.sign = 1.0 if sign >= 0 else -1.0
        t = s = v = 0.0
        self._t0, self._s0, self._v0 = [], [], []
        for T, a0, j in self.segs:
            self._t0.append(t); self._s0.append(s); self._v0.append(v)
            s += v * T + a0 * T * T / 2.0 + j * T ** 3 / 6.0
            v += a0 * T + j * T * T / 2.0
            t += T
        self.T = t
        self.h = s * self.sign
        self._t0 = np.array(self._t0 + [t])

    # -- evaluation ------------------------------------------------------------------------------------------
    def eval(self, t):
        """(s, v, a, j) at time(s) t; t is clipped to [0, T]. Signs follow the displacement direction."""
        t = np.atleast_1d(np.asarray(t, dtype=float))
        s = np.empty_like(t); v = np.empty_like(t); a = np.zeros_like(t); jj = np.zeros_like(t)
        if not self.segs:
            s[:] = 0.0; v[:] = 0.0
            return s, v, a, jj
        tc = np.clip(t, 0.0, self.T)
        k = np.clip(np.searchsorted(self._t0, tc, side="right") - 1, 0, len(self.segs) - 1)
        for i, (T, a0, j) in enumerate(self.segs):
            m = k == i
            if not m.any():
                continue
            tau = tc[m] - self._t0[i]
            s[m] = self._s0[i] + self._v0[i] * tau + a0 * tau ** 2 / 2.0 + j * tau ** 3 / 6.0
            v[m] = self._v0[i] + a0 * tau + j * tau ** 2 / 2.0
            a[m] = a0 + j * tau
            jj[m] = j
        after = t >= self.T
        v[after] = 0.0; a[after] = 0.0; jj[after] = 0.0
        return self.sign * s, self.sign * v, self.sign * a, self.sign * jj

    def sample(self, dt):
        n = max(2, int(math.ceil(self.T / dt)) + 1)
        t = np.linspace(0.0, self.T, n)
        return (t, *self.eval(t))

    def scaled(self, k):
        """Same path, slowed down in time by k >= 1: a -> a/k^2, j -> j/k^3."""
        return Profile([(T * k, a0 / k ** 2, j / k ** 3) for (T, a0, j) in self.segs], self.sign)

    @property
    def peaks(self):
        """(max |v|, max |a|). Exact: a is piecewise linear and v peaks where a = 0, at a segment end."""
        if not self.segs:
            return 0.0, 0.0
        a_pk = max(max(abs(a0), abs(a0 + j * T)) for (T, a0, j) in self.segs)
        v_ends = [abs(v0 + a0 * T + j * T * T / 2.0) for (T, a0, j), v0 in zip(self.segs, self._v0)]
        return float(max(v_ends)), float(a_pk)


def _accel_phase(vp, a, j):
    """Tj, Ta, peak acceleration for 0 -> vp with limits a, j (jerk-limited)."""
    if vp * j >= a * a:
        Tj = a / j
        return Tj, Tj + vp / a, a
    Tj = math.sqrt(vp / j)
    return Tj, 2.0 * Tj, j * Tj


def double_s(h, v_max, a_max, j_max):
    """Symmetric 7-segment jerk-limited profile for displacement h (any sign)."""
    sign, h = (1.0 if h >= 0 else -1.0), abs(h)
    if h < 1e-15:
        return Profile([], sign)
    Tj, Ta, ap = _accel_phase(v_max, a_max, j_max)
    if h >= v_max * Ta:                                   # cruise at v_max
        vp, Tv = v_max, h / v_max - Ta
    else:                                                 # v_max not reached
        Tv = 0.0
        vp = 0.5 * a_max * (-a_max / j_max + math.sqrt((a_max / j_max) ** 2 + 4.0 * h / a_max))
        if vp * j_max < a_max * a_max:                    # a_max not reached either
            vp = (h * math.sqrt(j_max) / 2.0) ** (2.0 / 3.0)
        Tj, Ta, ap = _accel_phase(vp, a_max, j_max)
    Tc = Ta - 2.0 * Tj
    segs = [(Tj, 0.0, j_max), (Tc, ap, 0.0), (Tj, ap, -j_max), (Tv, 0.0, 0.0),
            (Tj, 0.0, -j_max), (Tc, -ap, 0.0), (Tj, -ap, j_max)]
    return Profile(segs, sign)


def trapezoid(h, v_max, a_max):
    """3-segment acceleration-limited profile (jerk unbounded)."""
    sign, h = (1.0 if h >= 0 else -1.0), abs(h)
    if h < 1e-15:
        return Profile([], sign)
    if h >= v_max * v_max / a_max:
        Ta, Tv, vp = v_max / a_max, h / v_max - v_max / a_max, v_max
    else:
        vp = math.sqrt(h * a_max)
        Ta, Tv = vp / a_max, 0.0
    return Profile([(Ta, a_max, 0.0), (Tv, 0.0, 0.0), (Ta, -a_max, 0.0)], sign)


def make(kind, h, v_max, a_max, j_max):
    return double_s(h, v_max, a_max, j_max) if kind == "S-curve" else trapezoid(h, v_max, a_max)


def duration(kind, h, v_max, a_max, j_max):
    return make(kind, h, v_max, a_max, j_max).T
