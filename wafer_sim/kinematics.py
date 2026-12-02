"""Planar 2-link arm with a slaved wrist.

Joint angles: theta1 (shoulder, from the x axis) and theta2 (elbow, relative to link 1). The blade is kept
pointing radially (along the line from the robot axis to the wafer centre) by a belt-driven wrist, so the
wafer centre position alone defines the pose. The wrist axis sits d_w behind the wafer centre on the same ray
(FreeCAD model: d_w = 150 mm), so the links reach the wrist radius r - d_w. Lengths in m, angles in rad.

    wrist:  x = L1 cos(theta1) + L2 cos(theta1 + theta2),  y = L1 sin(theta1) + L2 sin(theta1 + theta2)
    wafer:  wrist + d_w (cos phi, sin phi),  phi = atan2(y_wrist, x_wrist)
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


def ik_wafer(r, phi, L1, L2, d_w, elbow_sign=+1):
    """IK for a wafer centre at radius r on the ray phi, wrist d_w behind it (r - d_w must be > 0)."""
    return ik_polar(r - d_w, phi, L1, L2, elbow_sign)


def fk_wafer(theta1, theta2, L1, L2, d_w):
    x, y = fk(theta1, theta2, L1, L2)
    phi = np.arctan2(y, x)
    return x + d_w * np.cos(phi), y + d_w * np.sin(phi)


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


def station_error(r, phi, L1, L2, bits, d_w=0.0):
    """Position error (m) of the wafer centre at a station when the joints take encoder-quantised values.

    Returns the worst error over the four corners of the +/- half-count box around the IK solution, which
    bounds the error of a servo that settles on the nearest count of each joint.
    """
    t1, t2 = ik_wafer(r, phi, L1, L2, d_w)
    q = 2.0 * math.pi / (2 ** int(bits))
    x0, y0 = r * math.cos(phi), r * math.sin(phi)
    worst = 0.0
    for d1 in (-0.5 * q, 0.5 * q):
        for d2 in (-0.5 * q, 0.5 * q):
            x, y = fk_wafer(t1 + d1, t2 + d2, L1, L2, d_w)
            worst = max(worst, math.hypot(x - x0, y - y0))
    return worst


def workspace_grid(L1, L2, n=361, theta2_limit=math.radians(165)):
    """Points reachable with |theta2| <= theta2_limit (for plotting the annulus)."""
    r_min = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(theta2_limit))
    return r_min, L1 + L2
