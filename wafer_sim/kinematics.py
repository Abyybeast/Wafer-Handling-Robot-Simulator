"""Planar 2-link arm with a slaved wrist.

Joint angles: theta1 (shoulder, from the x axis) and theta2 (elbow, relative to link 1). The blade is kept
pointing radially (along the line from the robot axis to the wafer centre) by a belt-driven wrist, so the
wafer centre position alone defines the pose. Lengths in m, angles in rad.

    x = L1 cos(theta1) + L2 cos(theta1 + theta2)
    y = L1 sin(theta1) + L2 sin(theta1 + theta2)
"""
from __future__ import annotations

import math

import numpy as np


def fk(theta1, theta2, L1, L2):
    """Forward kinematics: wafer-centre position (x, y) in m. Works on scalars or numpy arrays."""
    x = L1 * np.cos(theta1) + L2 * np.cos(theta1 + theta2)
    y = L1 * np.sin(theta1) + L2 * np.sin(theta1 + theta2)
    return x, y


def elbow(theta1, L1):
    return L1 * np.cos(theta1), L1 * np.sin(theta1)


def ik(x, y, L1, L2, elbow_sign=+1):
    """Inverse kinematics. elbow_sign = +1 puts the elbow on the counter-clockwise side.

    Returns (theta1, theta2). Raises ValueError outside the annulus |L1 - L2| <= r <= L1 + L2.
    """
    r2 = x * x + y * y
    c2 = (r2 - L1 * L1 - L2 * L2) / (2.0 * L1 * L2)
    if c2 > 1.0 + 1e-12 or c2 < -1.0 - 1e-12:
        raise ValueError(f"target r = {math.sqrt(r2):.4f} m outside workspace [{abs(L1 - L2):.4f}, {L1 + L2:.4f}] m")
    c2 = min(1.0, max(-1.0, c2))
    theta2 = -elbow_sign * math.acos(c2)
    theta1 = math.atan2(y, x) - math.atan2(L2 * math.sin(theta2), L1 + L2 * math.cos(theta2))
    return theta1, theta2


def ik_polar(r, phi, L1, L2, elbow_sign=+1):
    """IK for a wafer centre at radius r and direction phi (the robot's natural coordinates)."""
    return ik(r * math.cos(phi), r * math.sin(phi), L1, L2, elbow_sign)


def jacobian(theta1, theta2, L1, L2):
    s1, c1 = math.sin(theta1), math.cos(theta1)
    s12, c12 = math.sin(theta1 + theta2), math.cos(theta1 + theta2)
    return np.array([[-L1 * s1 - L2 * s12, -L2 * s12], [L1 * c1 + L2 * c12, L2 * c12]])


def manipulability(theta2, L1, L2):
    """Yoshikawa manipulability sqrt(det(J J^T)) = L1 L2 |sin theta2| (m^2)."""
    return L1 * L2 * abs(math.sin(theta2))


def quantize(angle, bits):
    """Encoder quantisation of a joint angle (rad) for an absolute encoder with 2^bits counts per turn."""
    q = 2.0 * math.pi / (2 ** int(bits))
    return round(angle / q) * q


def station_error(r, phi, L1, L2, bits):
    """Position error (m) at a station when the joints can only take encoder-quantised values.

    Returns the worst error over the four corners of the +/- half-count box around the IK solution, which
    bounds the error of a servo that settles on the nearest count of each joint.
    """
    t1, t2 = ik_polar(r, phi, L1, L2)
    q = 2.0 * math.pi / (2 ** int(bits))
    x0, y0 = r * math.cos(phi), r * math.sin(phi)
    worst = 0.0
    for d1 in (-0.5 * q, 0.5 * q):
        for d2 in (-0.5 * q, 0.5 * q):
            x, y = fk(t1 + d1, t2 + d2, L1, L2)
            worst = max(worst, math.hypot(x - x0, y - y0))
    return worst


def workspace_grid(L1, L2, n=361, theta2_limit=math.radians(165)):
    """Points reachable with |theta2| <= theta2_limit (for plotting the annulus)."""
    r_min = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(theta2_limit))
    return r_min, L1 + L2
