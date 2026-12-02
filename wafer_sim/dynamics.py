"""Joint torques of the 2-link arm with a slaved wrist, from the FreeCAD mass properties (cad/mass_properties.json).

Bodies (horizontal plane, gravity along the joint axes, so it does no work):
  1 upper arm, rotates with theta1;  2 forearm (with the elbow riser), rotates with theta1 + theta2;
  3 payload = wrist hub + blade + pads + wafer, rotates with phi = theta1 + theta2 / 2 (belt-slaved wrist,
    equal links), its centre of mass found from the CAD.
Mass matrix  M(q) = sum_i m_i Jv_i^T Jv_i + I_i Jw_i^T Jw_i,   torque  tau = M q'' + c(q, q'),
c_i = sum_jk (dM_ij/dq_k - 1/2 dM_jk/dq_i) q'_j q'_k   (derivatives of M by central differences).
The joint trajectory comes from the planned move (r(t), phi(t)) through the inverse kinematics with the wrist
offset; joint rates by central differences of the sampled angles.
drive_loads() adds the drive: rotor and shaft inertia (CAD groups theta1 / theta2), seal drag, the coupling of the
coaxial shafts (motor 2 turns the forearm through a 1:1 band, motor angles m1 = theta1, m2 = theta1 + theta2), and
gives the motor currents. Not modelled: bearing and band friction, joint compliance.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import kinematics as kin
from . import motion

MP = Path(__file__).resolve().parents[1] / "cad" / "mass_properties.json"


def bodies(d_w=None):
    """Mass, CoM (m, link frame) and Izz about the CoM (kg m^2) of the three moving bodies from the CAD.
    d_w: wrist axis to wafer centre (m), default from the parameter table."""
    mp = json.loads(MP.read_text())
    if d_w is None:
        from . import params as _params
        d_w = _params.load()["d_w"]
    out = {}
    for k in ("upper_arm", "forearm"):
        out[k] = (mp[k]["mass_kg"], np.array(mp[k]["com_mm"][:2]) * 1e-3, mp[k]["inertia_com_kg_m2"][2][2])
    # payload in the wrist frame (wafer centre at x = d_w): combine wrist, blade, pads and the wafer
    parts = []
    for k in ("wrist", "blade", "pads"):
        parts.append((mp[k]["mass_kg"], np.array(mp[k]["com_mm"][:2]) * 1e-3, mp[k]["inertia_com_kg_m2"][2][2]))
    m_w = mp["wafer"]["mass_kg"]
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


# drive data (sources: cad/design.py rows "mot1", "mot1_kt", "mot2", "mot2_kt", "seal_drag", "z_motor", "screw", "z_load")
DRIVE = {"kt": (2.37, 1.66), "ic": (5.41, 3.10), "ip": (21.9, 10.9), "seal_Nm": 0.44,
         "board_peak_A": 3.0,          # design: phase current limit of the WRH-E01 board (tracks, firmware limit)
         "lead_m": 0.005, "eta_screw": 0.9,   # HIWIN R12-05: lead 5 mm; efficiency 0.9 is an estimate for a ball screw
         "stepper_hold_Nm": 1.26, "brake_Nm": 2.0, "vacuum_N": 477.0}


def drive_inertia():
    mp = json.loads(MP.read_text())
    return tuple(mp[g]["inertia_com_kg_m2"][2][2] for g in ("theta1", "theta2"))


def drive_loads(P, kind, d, dt=1e-3, loaded=True):
    """Motor torques and currents over a move: arm dynamics mapped to the motor angles, plus rotor/shaft inertia
    and seal drag (seal 1: theta-1 shaft to carriage, seal 2: theta-2 shaft to theta-1 shaft)."""
    res = move_torques(P, kind, d, dt, loaded)
    t, q, tau = res["t"], res["q"], res["tau"]
    m = np.column_stack([q[:, 0], q[:, 0] + q[:, 1]])                 # motor angles
    md = np.gradient(m, dt, axis=0)
    mdd = np.gradient(md, dt, axis=0)
    J1, J2 = drive_inertia()
    sg = lambda w: np.tanh(w / 0.05)                                  # smooth sign for the seal drag  # noqa: E731
    rel = md[:, 1] - md[:, 0]
    Ts = DRIVE["seal_Nm"]
    tm1 = (tau[:, 0] - tau[:, 1]) + J1 * mdd[:, 0] + Ts * sg(md[:, 0]) - Ts * sg(rel)
    tm2 = tau[:, 1] + J2 * mdd[:, 1] + Ts * sg(rel)
    tm = np.column_stack([tm1, tm2])
    I = np.abs(tm) / np.array(DRIVE["kt"])
    win = (t >= 0) & (t <= res["T"])
    return {"t": t, "tm": tm, "I": I, "T": res["T"], "peak_Nm": np.max(np.abs(tm), axis=0), "rms_Nm": np.sqrt(np.mean(tm[win] ** 2, axis=0)),
            "peak_A": np.max(I, axis=0), "rms_A": np.sqrt(np.mean(I[win] ** 2, axis=0)), "J": (J1, J2)}


def z_axis_loads(P):
    """Ball-screw force and stepper torque for the Z handoff stroke: moving mass from the CAD (carriage, shafts,
    motors, arm), the bellows vacuum load and spring, the planned Z acceleration. Force + = down on the screw."""
    mp = json.loads(MP.read_text())
    groups = ("drive_z", "theta1", "theta2", "upper_arm", "forearm", "wrist", "blade", "pads", "hub")
    m = sum(mp[g]["mass_kg"] for g in groups if g in mp) + mp["wafer"]["mass_kg"]
    g0, a = 9.81, P["a_z"]
    F_up_vac = DRIVE["vacuum_N"]
    # bellows spring (12 N/mm, free length 86): +60 N up at Z low (91 long), -60 N at Z high (81), from cad/checks.json
    ck = json.loads((MP.parent / "checks.json").read_text()).get("drive", {}).get("z_axis", {})
    sp_lo = ck.get("z_low", {}).get("spring_N", 0.0)
    sp_hi = ck.get("z_high", {}).get("spring_N", 0.0)
    cases = {}
    for pos, sp in (("Z low", sp_lo), ("Z high", sp_hi)):
        cases[f"hold under vacuum, {pos}"] = m * g0 - F_up_vac - sp
        cases[f"accelerate up under vacuum, {pos}"] = m * (g0 + a) - F_up_vac - sp
        cases[f"accelerate down under vacuum, {pos}"] = m * (g0 - a) - F_up_vac - sp
        cases[f"hold vented, {pos}"] = m * g0 - sp
    k = DRIVE["lead_m"] / (2 * math.pi * DRIVE["eta_screw"])
    out = {"mass_kg": m, "cases": {c: {"F_N": F, "T_Nm": abs(F) * k} for c, F in cases.items()},
           "stepper_hold_Nm": DRIVE["stepper_hold_Nm"], "brake_Nm": DRIVE["brake_Nm"]}
    out["max_T_Nm"] = max(v["T_Nm"] for v in out["cases"].values())
    return out
