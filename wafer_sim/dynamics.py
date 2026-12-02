"""Joint torques of the 2-link arm with a slaved wrist, from the FreeCAD mass properties (cad/mass_properties.json).

Bodies (horizontal plane, gravity along the joint axes, so it does no work):
  1 upper arm, rotates with theta1;  2 forearm (with the elbow riser), rotates with theta1 + theta2;
  3 payload = wrist hub + blade + pads + wafer, rotates with phi = theta1 + theta2 / 2 (belt-slaved wrist,
    equal links), its centre of mass found from the CAD.
Mass matrix  M(q) = sum_i m_i Jv_i^T Jv_i + I_i Jw_i^T Jw_i,   torque  tau = M q'' + c(q, q'),
c_i = sum_jk (dM_ij/dq_k - 1/2 dM_jk/dq_i) q'_j q'_k   (derivatives of M by central differences).
The joint trajectory comes from the planned move (r(t), phi(t)) through the inverse kinematics with the wrist
offset; joint rates by central differences of the sampled angles.
Not modelled: friction in bearings and belts, drive inertia (motors, magnetic couplings), joint compliance.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import kinematics as kin
from . import motion

MP = Path(__file__).resolve().parents[1] / "cad" / "mass_properties.json"


def bodies():
    """Mass, CoM (m, link frame) and Izz about the CoM (kg m^2) of the three moving bodies from the CAD."""
    mp = json.loads(MP.read_text())
    out = {}
    for k in ("upper_arm", "forearm"):
        out[k] = (mp[k]["mass_kg"], np.array(mp[k]["com_mm"][:2]) * 1e-3, mp[k]["inertia_com_kg_m2"][2][2])
    # payload in the wrist frame (wafer centre at x = d_w): combine wrist, blade, pads and the wafer
    parts = []
    for k in ("wrist", "blade", "pads"):
        parts.append((mp[k]["mass_kg"], np.array(mp[k]["com_mm"][:2]) * 1e-3, mp[k]["inertia_com_kg_m2"][2][2]))
    m_w = mp["wafer"]["mass_kg"]
    d_w = 0.150
    parts.append((m_w, np.array([d_w, 0.0]), mp["wafer"]["inertia_com_kg_m2"][2][2]))
    m = sum(p[0] for p in parts)
    c = sum(p[0] * p[1] for p in parts) / m
    I = sum(p[2] + p[0] * float(np.sum((p[1] - c) ** 2)) for p in parts)
    out["payload"] = (m, c, I)
    return out


def _rot(a):
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def com_positions(q, L1, L2, B):
    t1, t2 = q
    phi = t1 + t2 / 2.0
    e = np.array([L1 * math.cos(t1), L1 * math.sin(t1)])
    w = e + L2 * np.array([math.cos(t1 + t2), math.sin(t1 + t2)])
    p1 = _rot(t1) @ B["upper_arm"][1]
    p2 = e + _rot(t1 + t2) @ B["forearm"][1]
    p3 = w + _rot(phi) @ B["payload"][1]
    return [p1, p2, p3]


JW = [np.array([1.0, 0.0]), np.array([1.0, 1.0]), np.array([1.0, 0.5])]     # body rates per joint rate


def mass_matrix(q, L1, L2, B, h=1e-6):
    M = np.zeros((2, 2))
    P0 = com_positions(q, L1, L2, B)
    Jv = [np.zeros((2, 2)) for _ in range(3)]
    for j in range(2):
        dq = np.zeros(2); dq[j] = h
        Pp, Pm = com_positions(q + dq, L1, L2, B), com_positions(q - dq, L1, L2, B)
        for i in range(3):
            Jv[i][:, j] = (Pp[i] - Pm[i]) / (2 * h)
    del P0
    for i, k in enumerate(("upper_arm", "forearm", "payload")):
        m, _, I = B[k]
        M += m * Jv[i].T @ Jv[i] + I * np.outer(JW[i], JW[i])
    return M


def torques(q, qd, qdd, L1, L2, B, h=1e-5):
    M = mass_matrix(q, L1, L2, B)
    dM = []
    for k in range(2):
        dq = np.zeros(2); dq[k] = h
        dM.append((mass_matrix(q + dq, L1, L2, B) - mass_matrix(q - dq, L1, L2, B)) / (2 * h))
    c = np.zeros(2)
    for i in range(2):
        for j in range(2):
            for k in range(2):
                c[i] += (dM[k][i, j] - 0.5 * dM[i][j, k]) * qd[j] * qd[k]
    return M @ qdd + c


def move_torques(P, kind, d, dt=1e-3, loaded=True):
    """Joint torques (N m) over a planned move: kind 'ext' (radial stroke d) or 'rot' (angle d at r_ret)."""
    B = bodies()
    if not loaded:
        m, c, I = B["payload"]
        mw = json.loads(MP.read_text())["wafer"]
        B["payload"] = (m - mw["mass_kg"], c, I)              # approximation: wafer mass removed, CoM kept
    if kind == "ext":
        prof, _ = motion.plan_extend(P, d, loaded)
    else:
        prof, _ = motion.plan_rotate(P, d, loaded)
    t = np.arange(-0.05, prof.T + 0.05, dt)
    s = prof.eval(t)[0]
    if kind == "ext":
        r = (P["r_ret"] if d > 0 else P["r_st"]) + s
        phi = np.zeros_like(t)
    else:
        r = np.full_like(t, P["r_ret"])
        phi = s
    q = np.array([kin.ik_wafer(ri, pi, P["L1"], P["L2"], P["d_w"]) for ri, pi in zip(r, phi)])
    q[:, 0] = np.unwrap(q[:, 0])
    qd = np.gradient(q, dt, axis=0)
    qdd = np.gradient(qd, dt, axis=0)
    tau = np.array([torques(q[k], qd[k], qdd[k], P["L1"], P["L2"], B) for k in range(len(t))])
    return {"t": t, "q": q, "qd": qd, "tau": tau, "T": prof.T,
            "peak": np.max(np.abs(tau), axis=0), "rms": np.sqrt(np.mean(tau[(t >= 0) & (t <= prof.T)] ** 2, axis=0)),
            "peak_speed": np.max(np.abs(qd), axis=0)}
