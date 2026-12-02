"""Wafer on a passive end effector: Coulomb stick-slip in the horizontal plane.

In vacuum there is no suction grip; the wafer is held only by friction at the pads, so the largest
acceleration the blade can give the wafer is mu_s g. The wafer is a point mass for translation (its spin
relative to the blade is not modelled; the pad torque needed to spin it with the blade is reported as a
separate utilisation, see below).

Frames: inertial (x, y) and the blade frame (radial, tangential), rotating with the robot angle phi. The
nominal wafer centre on the blade is at blade-frame position b = (r + q_r, q_t), where r is the commanded
extension and q the optional arm-compliance deflection. p is the wafer offset from that nominal position
(blade frame, m). A blade material point at blade-frame coordinates c = b + p has

    X = R(phi) c
    V = R(phi) [b' + phi' J c]
    A = R(phi) [b'' + 2 phi' J b' + phi'' J c - phi'^2 c],      J (x, y) = (-y, x)

Stick:  |A| <= mu_s g        -> the wafer moves with the blade point, p constant.
Slip:   wafer acceleration = -mu_k g * v_rel / |v_rel|   (v_rel = wafer velocity - blade point velocity)
Re-stick when v_rel reverses and |A| <= mu_s g. Integration: semi-implicit Euler, dt = 0.2 ms by default.

Wafer lost: |p| > r_pad / 2 (the wafer centre leaves the circle inscribed in the three pads); the run stops.

Pad utilisation including spin: (|A| + I phi'' / (m r_pad)) / (mu_s g), a conservative linear interaction of
the force and torque demands on pads at radius r_pad.
"""
from __future__ import annotations

import math

import numpy as np

from . import motion

DT = 2e-4


def _rot(phi, v):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


def _J(v):
    return np.array([-v[1], v[0]])


def sdof_response(a_r, a_t, dt, f_n, zeta):
    """Arm-blade compliance: q'' + 2 zeta w q' + w^2 q = -a_cmd per in-plane axis (RK4, input linear in dt).

    Returns q, q', q'' arrays with shape (n, 2) in the blade frame.
    """
    w = 2.0 * math.pi * f_n
    n = len(a_r)
    u = np.stack([a_r, a_t], axis=1)
    q = np.zeros((n, 2)); qd = np.zeros((n, 2)); qdd = np.zeros((n, 2))

    def f(x, xd, uu):
        return xd, -2.0 * zeta * w * xd - w * w * x - uu

    x = np.zeros(2); xd = np.zeros(2)
    qdd[0] = -u[0]
    for k in range(n - 1):
        u0, u1 = u[k], u[k + 1]; um = 0.5 * (u0 + u1)
        k1x, k1v = f(x, xd, u0)
        k2x, k2v = f(x + 0.5 * dt * k1x, xd + 0.5 * dt * k1v, um)
        k3x, k3v = f(x + 0.5 * dt * k2x, xd + 0.5 * dt * k2v, um)
        k4x, k4v = f(x + dt * k3x, xd + dt * k3v, u1)
        x = x + dt / 6.0 * (k1x + 2 * k2x + 2 * k3x + k4x)
        xd = xd + dt / 6.0 * (k1v + 2 * k2v + 2 * k3v + k4v)
        q[k + 1] = x; qd[k + 1] = xd
        qdd[k + 1] = f(x, xd, u1)[1]
    return q, qd, qdd


def kinematics_rot(prof, phi0, r, dt=DT, tail=0.0):
    """Sampled commanded motion for a rotation from phi0 at fixed radius r (tail = extra rest time)."""
    t = np.arange(0.0, prof.T + tail + dt / 2, dt)
    s, v, a, _ = prof.eval(t)
    z = np.zeros_like(t)
    return t, np.full_like(t, r), z, z, phi0 + s, v, a


def kinematics_ext(prof, r0, phi, dt=DT, tail=0.0):
    t = np.arange(0.0, prof.T + tail + dt / 2, dt)
    s, v, a, _ = prof.eval(t)
    z = np.zeros_like(t)
    return t, r0 + s, v, a, np.full_like(t, phi), z, z


def simulate(t, r, rd, rdd, phi, phid, phidd, P, mu_s=None, mu_k=None, p0=(0.0, 0.0), compliance=None):
    """Wafer offset history during one commanded move.

    Returns dict: t, p (n x 2, blade frame, m), A (required blade-point acceleration magnitude, m/s^2),
    util (|A| / mu_s g), util_spin, sliding (bool array), q (compliance deflection, n x 2).
    The run is extended with the blade at rest until the wafer sticks, so the final offset is settled.
    """
    g = P["g"]
    mu_s = P["mu_s"] if mu_s is None else mu_s
    mu_k = mu_s * P["mu_k_ratio"] if mu_k is None else mu_k
    dt = t[1] - t[0]
    n = len(t)
    compliance = (P["compliance"] == "On") if compliance is None else compliance
    if compliance:
        a_r = rdd - r * phid ** 2
        a_t = r * phidd + 2.0 * rd * phid
        q, qd, qdd = sdof_response(a_r, a_t, dt, P["f_n"], P["zeta"])
    else:
        q = qd = qdd = np.zeros((n, 2))
    b = np.stack([r + q[:, 0], q[:, 1]], axis=1)
    bd = np.stack([rd + qd[:, 0], qd[:, 1]], axis=1)
    bdd = np.stack([rdd + qdd[:, 0], qdd[:, 1]], axis=1)

    def blade(k, p):
        c = b[k] + p
        V = _rot(phi[k], bd[k] + phid[k] * _J(c))
        A = _rot(phi[k], bdd[k] + 2.0 * phid[k] * _J(bd[k]) + phidd[k] * _J(c) - phid[k] ** 2 * c)
        X = _rot(phi[k], c)
        return X, V, A

    p = np.array(p0, dtype=float)
    P_hist = np.zeros((n, 2)); A_hist = np.zeros(n); sl = np.zeros(n, dtype=bool)
    p_lost = P["r_pad"] / 2.0          # inscribed circle of three pads on radius r_pad: support lost beyond it
    lost = False
    stuck = True
    Xw = Vw = None
    fric = mu_k * g
    for k in range(n):
        X, V, A = blade(k, p)
        Amag = math.hypot(A[0], A[1])
        A_hist[k] = Amag
        if stuck and Amag > mu_s * g:                      # break-away
            stuck = False
            Xw, Vw = X.copy(), V.copy()
            onset = A / Amag
        if not stuck:
            if k == n - 1:
                break
            vrel = Vw - V
            sp = math.hypot(vrel[0], vrel[1])
            if sp < 1e-12:
                aw = fric * onset; dir_ref = -onset
            else:
                aw = -fric * vrel / sp; dir_ref = vrel / sp
            Vw = Vw + aw * dt
            Xw = Xw + Vw * dt
            p = _rot(-phi[k + 1], Xw) - b[k + 1]
            X1, V1, A1 = blade(k + 1, p)
            vrel1 = Vw - V1
            if float(np.dot(vrel1, dir_ref)) <= 0.0 and math.hypot(A1[0], A1[1]) <= mu_s * g:
                stuck = True
        P_hist[k] = p
        sl[k] = not stuck
        if math.hypot(p[0], p[1]) > p_lost:
            lost = True
            P_hist[k:] = p; sl[k:] = True; A_hist[k:] = Amag
            stuck = True
            break
    # settle: blade at rest after the profile, wafer still sliding
    extra = 0
    if not stuck:
        Xb_end = _rot(phi[-1], b[-1] + p)
        vrel = Vw                                           # blade at rest
        while extra < 200000:
            sp = math.hypot(vrel[0], vrel[1])
            if sp < 1e-12:
                break
            step = fric * dt
            if step >= sp:
                Xw = Xw + vrel * (sp / fric) / 2.0
                break
            vrel = vrel - fric * dt * vrel / sp
            Xw = Xw + vrel * dt
            extra += 1
        p = _rot(-phi[-1], Xw) - b[-1]
        P_hist[-1] = p
        lost = lost or math.hypot(p[0], p[1]) > p_lost
        del Xb_end
    spin = P["I_w"] * np.abs(phidd) / (P["m_w"] * P["r_pad"])
    return {
        "t": t, "p": P_hist, "A": A_hist, "util": A_hist / (mu_s * g), "util_spin": (A_hist + spin) / (mu_s * g),
        "sliding": sl, "q": q, "p_end": p.copy(), "settle_steps": extra, "lost": lost,
    }


def move_rot(P, dphi, phi0=0.0, loaded=True, mu_s=None, p0=(0.0, 0.0), r=None, compliance=None, tail=0.0):
    prof, _ = motion.plan_rotate(P, dphi, loaded, r)
    r = P["r_ret"] if r is None else r
    res = simulate(*kinematics_rot(prof, phi0, r, tail=tail), P, mu_s=mu_s, p0=p0, compliance=compliance)
    res["profile"] = prof
    return res


def move_ext(P, dr, r0=None, loaded=True, mu_s=None, p0=(0.0, 0.0), compliance=None, tail=0.0):
    prof, _ = motion.plan_extend(P, dr, loaded)
    r0 = P["r_ret"] if r0 is None else r0
    res = simulate(*kinematics_ext(prof, r0, 0.0, tail=tail), P, mu_s=mu_s, p0=p0, compliance=compliance)
    res["profile"] = prof
    return res
