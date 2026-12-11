"""Report figures and numbers from the Python reference models.

Usage: python studies/run_all.py            -> report/figures/*.png and report/results.json
Each module of the project plan gets one main figure and one conclusion (numbers in results.json).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wafer_sim import cluster, kinematics as kin, motion, params, slip, trajectory as tr  # noqa: E402

FIG = ROOT / "report" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
MATLAB = ["#0072BD", "#D95319", "#EDB120", "#7E2F8E", "#77AC30", "#4DBEEE", "#A2142F"]
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9, "axes.titleweight": "bold", "axes.labelsize": 8.5,
    "axes.prop_cycle": matplotlib.cycler(color=MATLAB), "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.8,
    "axes.edgecolor": "#262626", "axes.linewidth": 0.8, "xtick.direction": "out", "ytick.direction": "out",
    "legend.fontsize": 7.5, "legend.framealpha": 0.92, "legend.edgecolor": "#7f7f7f", "legend.fancybox": False,
    "figure.dpi": 110, "savefig.dpi": 180, "savefig.bbox": "tight", "lines.linewidth": 1.4,
})
R: dict = {}


def save(fig, name):
    fig.savefig(FIG / name)
    plt.close(fig)
    print("  wrote", name)


def fault_run(over, fixes, n=60):
    """Run with fixes = [(t, fn(tool, t)), ...] applied when the robot clock passes t."""
    P = params.load(n_wafers=n, **over)
    tool = cluster.ClusterTool(P, physics=True)
    k = 0
    while tool.step():
        while k < len(fixes) and tool.t >= fixes[k][0]:
            fixes[k][1](tool, fixes[k][0])
            k += 1
    return tool


# ---------------------------------------------------------------------------------------------------------- 1
def fig_kinematics():
    P = params.load()
    fig, ax = plt.subplots(1, 2, figsize=(9.2, 4.2), gridspec_kw={"width_ratios": [1.15, 1]})
    a = ax[0]
    # the links sit at different heights (CAD), so the elbow folds as far as the retracted pose needs
    t2_ret = abs(kin.ik_wafer(P["r_ret"], 0.0, P["L1"], P["L2"], P["d_w"])[1])
    r_min, r_max = kin.workspace_grid(P["L1"], P["L2"], theta2_limit=t2_ret)
    th = np.linspace(0, 2 * np.pi, 400)
    a.fill(np.r_[r_max * np.cos(th), r_min * np.cos(th[::-1])] * 1000, np.r_[r_max * np.sin(th), r_min * np.sin(th[::-1])] * 1000,
           color="#dbe9f6", label=f"wrist reach, |theta2| <= {math.degrees(t2_ret):.1f} deg")
    for s, c in zip(P["stations"], MATLAB):
        for r, ls in ((P["r_st"], "-"), (P["r_ret"], ":")):
            t1, t2 = kin.ik_wafer(r, s["angle"], P["L1"], P["L2"], P["d_w"])
            ex, ey = kin.elbow(t1, P["L1"])
            wx, wy = kin.fk(t1, t2, P["L1"], P["L2"])
            x, y = kin.fk_wafer(t1, t2, P["L1"], P["L2"], P["d_w"])
            a.plot([0, ex * 1000, wx * 1000, x * 1000], [0, ey * 1000, wy * 1000, y * 1000], ls, color=c, lw=2 if ls == "-" else 1)
        a.plot(*(np.array([np.cos(s["angle"]), np.sin(s["angle"])]) * P["r_st"] * 1000), "o", color=c, label=s["name"])
    a.set_aspect("equal"); a.set_xlabel("x (mm)"); a.set_ylabel("y (mm)")
    a.set_title("Arm at the 5 stations (solid) and retracted (dotted)")
    a.legend(loc="upper left", ncol=2, fontsize=6.5, bbox_to_anchor=(0.0, -0.13))
    # extension: joint angles vs radius
    b = ax[1]
    r = np.linspace(P["r_ret"], P["r_st"], 200)
    t1 = np.array([kin.ik_wafer(x, 0.0, P["L1"], P["L2"], P["d_w"]) for x in r])
    man = [kin.manipulability(t2, P["L1"], P["L2"]) for t2 in t1[:, 1]]
    b.plot(r * 1000, np.degrees(t1[:, 0]), label="theta1 shoulder")
    b.plot(r * 1000, np.degrees(t1[:, 1]), label="theta2 elbow")
    b2 = b.twinx(); b2.plot(r * 1000, np.array(man) * 1e4, color=MATLAB[2], ls="--", label="manipulability"); b2.set_ylabel("manipulability sqrt(det JJ^T) (cm^2)")
    b2.grid(False)
    b.set_xlabel("wafer-centre radius r (mm)"); b.set_ylabel("joint angle (deg)"); b.set_title(f"Radial extension, L1 = L2 = {P['L1'] * 1000:.0f}, d_w = {P['d_w'] * 1000:.0f} mm")
    h1, l1 = b.get_legend_handles_labels(); h2, l2 = b2.get_legend_handles_labels(); b.legend(h1 + h2, l1 + l2, loc="center left")
    save(fig, "fig1_kinematics.png")
    err = {s["name"]: kin.station_error(P["r_st"], s["angle"], P["L1"], P["L2"], P["enc_bits"], P["d_w"]) * 1000 for s in P["stations"]}
    R["kinematics"] = {"station_error_mm": err, "encoder_bits": P["enc_bits"], "r_min_mm": r_min * 1000, "r_max_mm": r_max * 1000,
                       "max_fk_ik_error_m": max(math.hypot(*np.subtract(kin.fk_wafer(*kin.ik_wafer(P["r_st"], s["angle"], P["L1"], P["L2"], P["d_w"]), P["L1"], P["L2"], P["d_w"]),
                                                                       (P["r_st"] * math.cos(s["angle"]), P["r_st"] * math.sin(s["angle"])))) for s in P["stations"])}


# ---------------------------------------------------------------------------------------------------------- 2
def fig_scurve():
    P = params.load()
    h = P["r_st"] - P["r_ret"]
    s_prof = tr.double_s(h, P["v_max"], P["a_max"], P["j_max"])
    t_prof = tr.trapezoid(h, P["v_max"], P["a_max"])
    fig, ax = plt.subplots(4, 1, figsize=(5.6, 6.2), sharex=True)
    for prof, name, ls in ((s_prof, f"S-curve, T = {s_prof.T:.3f} s", "-"), (t_prof, f"trapezoid, T = {t_prof.T:.3f} s", "--")):
        t, s, v, a, j = prof.sample(1e-3)
        for k, (y, lab) in enumerate(((s * 1000, "position (mm)"), (v * 1000, "speed (mm/s)"), (a, "acceleration (m/s^2)"), (j, "jerk (m/s^3)"))):
            ax[k].plot(t, y, ls, label=name); ax[k].set_ylabel(lab)
    ax[2].axhline(P["mu_s"] * P["g"], color="#c00000", ls="--", lw=1, label="mu_s g")
    ax[3].set_ylim(-1.3 * P["j_max"], 1.3 * P["j_max"])
    ax[0].legend(loc="lower right"); ax[2].legend(loc="upper right", fontsize=7)
    ax[0].set_title(f"Extend {h * 1000:.0f} mm: v_max {P['v_max'] * 1000:.0f} mm/s, a_max {P['a_max']:.1f} m/s^2, j_max {P['j_max']:.0f} m/s^3")
    ax[-1].set_xlabel("t (s)")
    save(fig, "fig2_scurve.png")
    R["scurve"] = {"T_scurve_s": s_prof.T, "T_trapezoid_s": t_prof.T, "extra_time_pct": 100 * (s_prof.T / t_prof.T - 1)}


# ---------------------------------------------------------------------------------------------------------- 3
def fig_slip():
    """Main figure of module 2: move time vs slip risk."""
    P0 = params.load()
    amax = np.linspace(0.5, 6.0, 23)
    mus = [0.15, 0.20, 0.30, 0.40]
    fig, ax = plt.subplots(1, 2, figsize=(9.4, 4.0))
    out = {}
    for key, d, mk in (("rotate 144 deg", math.radians(144), "o"), ("extend 480 mm", P0["r_st"] - P0["r_ret"], "s")):
        T, ratio = [], []
        for a in amax:
            P = params.load(a_max=a)
            prof, pk = motion.plan_rotate(P, d, True) if "rot" in key else motion.plan_extend(P, d, True)
            T.append(prof.T); ratio.append(pk / (P["mu_s"] * P["g"]))
        ax[0].plot(ratio, T, mk + "-", ms=3, label=key)
        out[key] = {"a_max": amax.tolist(), "T": T, "ratio": ratio}
    ax[0].axvspan(1.0, 2.2, color="#fbe3e3", zorder=0, label="slip (peak > mu_s g)")
    ax[0].axvspan(1 / P0["slip_margin"], 1.0, color="#fff2dc", zorder=0, label=f"inside margin {P0['slip_margin']:.2f}")
    ax[0].set_xlim(0.2, 2.2)
    ax[0].set_xlabel("peak wafer acceleration / mu_s g (mu_s = 0.30)"); ax[0].set_ylabel("move time (s)")
    ax[0].set_title("Move time vs slip risk, sweep a_max 0.5 to 6 m/s^2")
    ax[0].legend(loc="upper right")
    b = ax[1]
    slip_res = {}
    for mu, c in zip(mus, [MATLAB[4], MATLAB[2], MATLAB[0], MATLAB[3]]):
        ex, lost = [], []
        for a in amax:
            res = slip.move_rot(params.load(a_max=a), math.radians(144), mu_s=mu)
            ex.append(float(np.max(np.hypot(res["p"][:, 0], res["p"][:, 1]))) * 1000); lost.append(bool(res["lost"]))
        b.plot(amax, ex, "o-", ms=3, color=c, label=f"mu = {mu:.2f}")
        slip_res[mu] = {"max_slip_mm": ex, "lost": lost}
    b.axhline(P0["r_pad"] / 2 * 1000, color="#c00000", ls="--", lw=1, label="wafer off the pads")
    b.set_yscale("symlog", linthresh=0.01); b.set_ylim(0, 200)
    b.set_xlabel("a_max setting (m/s^2)"); b.set_ylabel("largest slip during the move (mm)")
    b.set_title("Rotate 144 deg loaded (w_max 180 deg/s): slip on the blade")
    b.legend(loc="upper left")
    save(fig, "fig3_slip.png")
    R["slip"] = {"sweep": out, "rot144": {str(k): v for k, v in slip_res.items()},
                 "peak_rot_default": motion.plan_rotate(P0, math.radians(144), True)[1], "mu_g": P0["mu_s"] * P0["g"]}


# ---------------------------------------------------------------------------------------------------------- 4
def fig_wph_accel():
    """Main figure of module 3: WPH vs maximum acceleration, optimum before slip risk rises."""
    amax = np.linspace(0.5, 5.0, 19)
    P0 = params.load()
    fig, ax = plt.subplots(2, 1, figsize=(5.8, 5.6), sharex=True, gridspec_kw={"height_ratios": [1.6, 1]})
    res = {}
    for robot, c in (("Single-arm", MATLAB[0]), ("Dual-arm", MATLAB[1])):
        w, wa, ratio = [], [], []
        for a in amax:
            P = params.load(robot=robot, a_max=a)
            w.append(cluster.run(P).metrics()["wph"])
            wa.append(cluster.run(params.load(robot=robot, a_max=a, slip_aware="On")).metrics()["wph"])
            pk = max(motion.plan_rotate(P, math.radians(d), True)[1] for d in ((72, 144, 180) if robot == "Dual-arm" else (72, 144)))
            pk = max(pk, motion.plan_extend(P, P["r_st"] - P["r_ret"], True)[1])
            ratio.append(pk / (P["mu_s"] * P["g"]))
        ok = [i for i, r in enumerate(ratio) if r <= 1 / P0["slip_margin"]]
        best = max(ok, key=lambda i: w[i]) if ok else None
        ax[0].plot(amax, w, "o-", ms=3, color=c, label=f"{robot}, limits only")
        ax[0].plot(amax, wa, "--", color=c, label=f"{robot}, slip-aware planner")
        if best is not None:
            ax[0].plot(amax[best], w[best], "D", ms=7, color=c, mfc="white", mew=1.5, label=f"{robot} best inside margin: {w[best]:.1f} WPH")
        ax[1].plot(amax, ratio, "o-", ms=3, color=c, label=robot)
        res[robot] = {"a_max": amax.tolist(), "wph": w, "wph_slip_aware": wa, "peak_ratio": ratio, "best_index": best}
    ax[1].axhline(1.0, color="#c00000", ls="--", lw=1, label="slip threshold")
    ax[1].axhline(1 / P0["slip_margin"], color="#7f7f7f", ls="--", lw=1, label="1 / margin")
    ax[0].set_ylabel("throughput (WPH)"); ax[1].set_ylabel("peak a / mu_s g"); ax[1].set_xlabel("a_max (m/s^2)")
    ax[0].set_title("Throughput vs acceleration limit, 3 PMs x 60 s, parallel flow")
    ax[0].legend(loc="lower right", fontsize=6.8); ax[1].legend(loc="upper left", fontsize=6.8)
    save(fig, "fig4_wph_accel.png")
    R["wph_accel"] = res


def bounds(P):
    """Perkinson-style bounds from the planned move times."""
    stroke = P["r_st"] - P["r_ret"]
    tL = motion.plan_extend(P, stroke, True)[0].T; tE = motion.plan_extend(P, stroke, False)[0].T
    tZ = motion.plan_z(P, P["z_stroke"]).T
    get, put = tE + tZ + tL, tL + tZ + tE
    pm = [s["angle"] for s in P["stations"] if s["kind"] == "PM"]; ll = [s["angle"] for s in P["stations"] if s["kind"] == "LL"]
    rot = float(np.mean([motion.plan_rotate(P, abs(motion.wrap(a - b)), True)[0].T for a in pm for b in ll]))
    r180 = motion.plan_rotate(P, math.pi, True)[0].T
    tv = P["t_valve"]; vo = max(0.0, tv - rot)
    if P["robot"] == "Single-arm":
        tex = tv + get + rot + vo + put + get + rot + vo + put + tv
        trc = get + rot + vo + put + get + rot + vo + put
    else:
        tex = tv + get + r180 + put + tv
        trc = get + r180 + put + rot + vo + put + get + rot + vo
    tp = (P["t_proc1"] + P["t_proc2"] + P["t_proc3"]) / 3
    return 3600 * 3 / (tp + tex), 3600 / trc, tex, trc


def fig_wph_proc():
    tps = [10, 20, 30, 45, 60, 80, 100, 125, 150]
    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    res = {}
    for robot, c in (("Single-arm", MATLAB[0]), ("Dual-arm", MATLAB[1])):
        w, b, util = [], [], []
        for tp in tps:
            P = params.load(robot=robot, t_proc1=tp, t_proc2=tp, t_proc3=tp)
            m = cluster.run(P).metrics()
            pb, rb, _, _ = bounds(P)
            w.append(m["wph"]); b.append(min(pb, rb)); util.append(m["robot_util"])
        ax.plot(tps, w, "o-", ms=4, color=c, label=f"{robot}, discrete-event model")
        ax.plot(tps, b, "--", color=c, label=f"{robot}, bound min(PM, robot)")
        res[robot] = {"t_proc": tps, "wph": w, "bound": b, "robot_util": util}
    ax.set_xlabel("process time per wafer and PM (s)"); ax.set_ylabel("throughput (WPH)")
    ax.set_title("Throughput vs process time: robot-bound left, PM-bound right")
    ax.legend(loc="upper right")
    save(fig, "fig5_wph_proc.png")
    cur = {}
    for robot in ("Single-arm", "Dual-arm"):
        P = params.load(robot=robot)
        tool = cluster.run(P)
        m = tool.metrics(); pb, rb, tex, trc = bounds(P)
        cur[robot] = {"wph": m["wph"], "robot_util": m["robot_util"], "pm_util": m["pm_util_mean"], "bound_pm": pb, "bound_robot": rb,
                      "t_exchange": tex, "t_robot_cycle": trc, "bottleneck": "PM" if pb <= rb else "robot", "waits": m["waits"]}
        res.setdefault("tools", {})[robot] = tool
    R["wph_proc"] = {k: v for k, v in res.items() if k != "tools"}
    R["current"] = cur
    return res["tools"]


def fig_gantt(tools):
    fig, ax = plt.subplots(figsize=(9.4, 3.6))
    rows, t0, t1 = [], 300, 420
    for k, (robot, tool) in enumerate(tools.items()):
        base = k * 4
        rows += [f"{robot} robot"] + [f"{robot} {pm['name']}" for pm in tool.pms]
        for s in tool.segments:
            if s["kind"] == "wait" or s["t0"] > t1 or s["t0"] + s["T"] < t0:
                continue
            col = {"rot": MATLAB[0], "ext": MATLAB[5], "z": MATLAB[3]}[s["kind"]]
            ax.broken_barh([(max(t0, s["t0"]), min(t1, s["t0"] + s["T"]) - max(t0, s["t0"]))], (base - 0.35, 0.7), color=col)
        for idx, wid, a, b in tool.pm_log:
            if a > t1 or b < t0:
                continue
            j = [pm["idx"] for pm in tool.pms].index(idx)
            x0 = max(t0, a); x1 = min(t1, b)
            ax.broken_barh([(x0, x1 - x0)], (base + 1 + j - 0.35, 0.7), color=MATLAB[1])
            if x1 - x0 > 6:
                ax.text((x0 + x1) / 2, base + 1 + j, f"W{wid + 1}", ha="center", va="center", color="white", fontsize=7)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels(rows); ax.set_xlim(t0, t1); ax.invert_yaxis()
    ax.set_xlabel("t (s)"); ax.set_title("Gantt chart in steady state: single-arm (top) vs dual-arm swap (bottom)")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=MATLAB[0], label="rotate"), Patch(color=MATLAB[5], label="extend/retract"), Patch(color=MATLAB[3], label="Z"),
                       Patch(color=MATLAB[1], label="process")], loc="upper right", ncol=4, fontsize=7)
    save(fig, "fig6_gantt.png")


# ---------------------------------------------------------------------------------------------------------- 5
def fig_faults():
    cases = {
        "1. Teaching error at PM2": ({"f_teach_dr": 0.3, "f_teach_dt": -0.15}, [(300, lambda t, x: t.actions["reteach"].__setitem__("PM2", x))]),
        "2. Off-centre wafers, AWC off then on": ({"f_offcenter": 0.5, "awc": "Off"}, [(300, lambda t, x: setattr(t, "P", params.load(f_offcenter=0.5, awc="On")))]),
        "3. Pad wear (mu 0.30 -> 0.22 at 120 s)": ({"f_mu_drop": 0.08, "f_mu_drop_start": 120}, [(360, lambda t, x: t.actions.__setitem__("replace_pad", x))]),
        "4. Theta encoder drift 20 mdeg/min": ({"f_drift": 20}, [(360, lambda t, x: t.actions.__setitem__("rehome", x)),
                                                                (900, lambda t, x: (setattr(t, "P", params.load(f_drift=0)), t.actions.__setitem__("rehome", x)))]),
    }
    fig, axs = plt.subplots(2, 2, figsize=(10, 6.4))
    res = {}
    for (name, (over, fixes)), ax in zip(cases.items(), axs.flat):
        tool = fault_run(over, fixes)
        P = tool.P
        pm = [p for p in tool.places if p["is_pm"]]
        if "wear" in name:                                  # AWC hides the slip at the PMs; its readings show it
            aw = [p for p in pm if p["awc"] is not None]
            ax.plot([p["t"] for p in aw], [p["awc"][0] * 1000 for p in aw], "o", ms=3, color=MATLAB[0], label="AWC reading, radial")
            ax.plot([p["t"] for p in aw], [p["awc"][1] * 1000 for p in aw], "s", ms=2.5, color=MATLAB[1], mfc="none", label="AWC reading, tangential")
            ll = [p for p in tool.places if not p["is_pm"]]
            ax.plot([p["t"] for p in ll], [math.hypot(*p["err"]) * 1000 for p in ll], "x", ms=4, color="#7f7f7f", label="|error| in load-lock slot")
            ax.legend(loc="upper right", fontsize=6.5)
        for st, c in zip(("PM1", "PM2", "PM3") if "wear" not in name else (), MATLAB):
            a = [p for p in pm if p["station"] == st]
            ax.plot([p["t"] for p in a], [p["err"][0] * 1000 for p in a], "o", ms=3, color=c, label=f"{st} radial")
            ax.plot([p["t"] for p in a], [p["err"][1] * 1000 for p in a], "s", ms=2.5, color=c, mfc="none", label=f"{st} tangential")
        tol = P["tol_place"] * 1000
        ax.axhline(tol, color="#c00000", ls="--", lw=1); ax.axhline(-tol, color="#c00000", ls="--", lw=1)
        for t, _ in fixes:
            ax.axvline(t, color="#262626", ls="--", lw=1)
        if "wear" in name:
            ax.axvline(120, color="#b35c00", lw=1)
        ax.set_title(name); ax.set_xlabel("t (s)")
        ax.set_ylabel("AWC reading / slot error (mm)" if "wear" in name else "placement error at PM (mm)")
        last = fixes[-1][0]
        before = [p for p in pm if p["t"] < fixes[0][0] and p["t"] >= over.get("f_mu_drop_start", 0)]
        after = [p for p in pm if p["t"] >= last + 60]
        mx = lambda a: max([math.hypot(*p["err"]) for p in a] or [0.0]) * 1000  # noqa: E731
        slips = [s for s in tool.slips if math.hypot(*s["dp"]) > 1e-6]
        res[name] = {"max_err_before_mm": mx(before), "max_err_after_mm": mx(after), "n_before": len(before), "n_after": len(after),
                     "awc_max_before_mm": max([math.hypot(*p["awc"]) * 1000 for p in before if p["awc"] is not None] or [0.0]),
                     "slips_before_fix": len([s for s in slips if s["t"] < fixes[0][0]]), "slips_after_fix": len([s for s in slips if s["t"] >= fixes[-1][0]]),
                     "pm2_mean_mm": [float(np.mean([p["err"][k] for p in before if p["station"] == "PM2"] or [0])) * 1000 for k in (0, 1)]}
        if "drift" in name:
            t = np.array([p["t"] for p in before]); at = np.array([p["awc"][1] for p in before])
            res[name]["awc_slope_mm_per_min"] = float(np.polyfit(t, at, 1)[0] * 1000 * 60)
            mid = [p for p in pm if fixes[0][0] + 60 < p["t"] < fixes[1][0]]
            res[name]["max_err_between_fixes_mm"] = mx(mid[-5:])
        if "wear" in name:
            res[name]["max_slip_mm"] = max([math.hypot(*s["dp"]) for s in slips] or [0]) * 1000
    axs[0, 0].legend(loc="center right", fontsize=6.3, ncol=1)
    fig.tight_layout()
    save(fig, "fig7_faults.png")
    R["faults"] = res


def fig_vibration():
    jv = [5, 8, 12, 20, 30, 45, 70, 100, 150, 250]
    fig, ax = plt.subplots(figsize=(5.8, 3.6))
    out = {}
    for fn in (6, 12, 24):
        amp = []
        for j in jv:
            P = params.load(j_max=j, compliance="On", f_n=fn)
            r = slip.move_ext(P, P["r_st"] - P["r_ret"], mu_s=10, tail=0.6)
            k0 = int(math.ceil(r["profile"].T / slip.DT))
            amp.append(float(np.max(np.hypot(r["q"][k0:, 0], r["q"][k0:, 1]))) * 1000)
        ax.semilogx(jv, amp, "o-", ms=3, label=f"f_n = {fn} Hz")
        out[fn] = amp
    ax.set_xlabel("j_max (m/s^3)"); ax.set_ylabel("residual vibration amplitude (mm)")
    ax.set_title("Arm compliance: residual vibration after a 480 mm extend (zeta = 0.03)")
    ax.legend()
    save(fig, "fig8_vibration.png")
    R["vibration"] = {"j": jv, "amp_mm": {str(k): v for k, v in out.items()}}
    # the default recipe with the arm frequency from the CAD FE (params.json f_n)
    P = params.load(compliance="On")
    r = slip.move_ext(P, P["r_st"] - P["r_ret"], mu_s=10, tail=0.6)
    k0 = int(math.ceil(r["profile"].T / slip.DT))
    R["vibration"]["cad_fn"] = {"f_n": P["f_n"], "j_max": P["j_max"], "zeta": P["zeta"],
                                "amp_um": float(np.max(np.hypot(r["q"][k0:, 0], r["q"][k0:, 1]))) * 1e6}


def fig_awc():
    P = params.load()
    fig, ax = plt.subplots(1, 2, figsize=(9.4, 3.9))
    a = ax[0]
    R_w, rs, s = P["R_w"] * 1000, P["r_sens"] * 1000, P["s_sens"] * 1000
    th = np.linspace(0, 2 * np.pi, 200)
    off = (0.0, 2.0)
    for xc, c, lab in ((rs - 120, MATLAB[0], "entering"), (rs + 40, MATLAB[1], "leaving")):
        a.plot(xc + off[0] + R_w * np.cos(th), off[1] + R_w * np.sin(th), color=c, label=f"wafer {lab}")
    for sj in (s, -s):
        a.plot([rs], [sj], "o", color="#c00000"); a.annotate(f"beam at y = {sj:+.0f} mm", (rs, sj), (rs + 20, sj + 12), fontsize=7)
    a.axvline(rs, color="#7f7f7f", ls=":", lw=1)
    a.annotate("", xy=(rs + 200, -175), xytext=(rs - 200, -175), arrowprops=dict(arrowstyle="->"))
    a.text(rs, -192, "blade extends radially", ha="center", fontsize=7)
    a.set_aspect("equal"); a.set_xlabel("radial (mm)"); a.set_ylabel("tangential (mm)")
    a.set_title("AWC: two through-beam sensors at the PM port"); a.legend(loc="upper left", fontsize=7)
    b = ax[1]
    sig = [0.0, 0.1, 0.2, 0.5, 1.0]
    rows = {}
    for tau in (0, 50, 500):
        e = []
        for sg in sig:
            tool = cluster.ClusterTool(params.load(tau_s=tau, jit_s=10 if tau else 0, f_offcenter=sg, n_wafers=30), physics=True).run()
            e.append(max(math.hypot(*p["err"]) for p in tool.places if p["is_pm"]) * 1000)
        b.plot(sig, e, "o-", ms=3, label=f"tau = {tau} us" + (", jitter 10 us" if tau else ""))
        rows[tau] = e
    off_ = []
    for sg in sig:
        tool = cluster.ClusterTool(params.load(awc="Off", f_offcenter=sg, n_wafers=30), physics=True).run()
        off_.append(max(math.hypot(*p["err"]) for p in tool.places if p["is_pm"]) * 1000)
    b.plot(sig, off_, "k--", label="AWC off")
    b.axhline(P["tol_place"] * 1000, color="#c00000", ls="--", lw=1, label="tolerance")
    b.set_yscale("log"); b.set_xlabel("incoming offset, 1 sigma per axis (mm)"); b.set_ylabel("max placement error at PMs (mm)")
    b.set_title("Placement error with and without centering (30 wafers)"); b.legend(fontsize=7)
    save(fig, "fig9_awc.png")
    R["awc"] = {"sigma_mm": sig, "max_err_mm": {str(k): v for k, v in rows.items()}, "awc_off_mm": off_}


def fig_torques():
    """Joint torques from the FreeCAD mass properties along the loaded moves of the default recipe."""
    from wafer_sim import dynamics as dyn
    P = params.load()
    fig, ax = plt.subplots(2, 1, figsize=(7.2, 5.0), sharex=False)
    rows = []
    for (kind, d, name), a in zip((("ext", P["r_st"] - P["r_ret"], "extend 480 mm"), ("rot", math.radians(144), "rotate 144 deg")), ax):
        res = dyn.move_torques(P, kind, d)
        a.plot(res["t"], res["tau"][:, 0], label="shoulder theta1")
        a.plot(res["t"], res["tau"][:, 1], label="elbow theta2")
        a.set_ylabel("torque (N m)"); a.set_title(f"{name}, loaded: peak {res['peak'][0]:.2f} / {res['peak'][1]:.2f} N m (shoulder / elbow)")
        a.legend(loc="upper right")
        rows.append({"move": name, "T": res["T"], "peak": res["peak"].tolist(), "rms": res["rms"].tolist(), "speed": res["peak_speed"].tolist()})
    res = dyn.move_torques(P, "rot", math.pi)
    rows.append({"move": "rotate 180 deg", "T": res["T"], "peak": res["peak"].tolist(), "rms": res["rms"].tolist(), "speed": res["peak_speed"].tolist()})
    ax[-1].set_xlabel("t (s)")
    fig.tight_layout()
    save(fig, "fig10_torques.png")
    B = dyn.bodies()
    R["torques"] = {"rows": rows, "payload_kg": B["payload"][0], "bodies": {k: {"m": v[0], "com_m": v[1].tolist(), "Izz": v[2]} for k, v in B.items()}}


def fig_drive():
    """Motor torques and currents of the drive unit (WRH-006) along the loaded moves, and the Z-axis loads."""
    from wafer_sim import dynamics as dyn
    P = params.load()
    fig, ax = plt.subplots(2, 1, figsize=(7.2, 5.0))
    rows = []
    for (kind, d, name) in (("ext", P["r_st"] - P["r_ret"], "extend 480 mm"), ("rot", math.radians(144), "rotate 144 deg"),
                            ("rot", math.pi, "rotate 180 deg")):
        res = dyn.drive_loads(P, kind, d)
        rows.append({"move": name, "T": res["T"], "peak_Nm": res["peak_Nm"].tolist(), "rms_Nm": res["rms_Nm"].tolist(),
                     "peak_A": res["peak_A"].tolist(), "rms_A": res["rms_A"].tolist()})
        if name != "rotate 180 deg":
            a = ax[0] if kind == "ext" else ax[1]
            a.plot(res["t"], res["I"][:, 0], label="motor 1 (KBM-35)")
            a.plot(res["t"], res["I"][:, 1], label="motor 2 (KBM-25)")
            a.axhline(dyn.DRIVE["board_peak_A"], color="k", ls="--", lw=0.8, label="board limit 3 A")
            a.set_ylabel("|I| (A rms)")
            a.set_title(f"{name}: peak {res['peak_A'][0]:.2f} / {res['peak_A'][1]:.2f} A, rms {res['rms_A'][0]:.2f} / {res['rms_A'][1]:.2f} A")
            a.legend(loc="upper right", fontsize=7)
    ax[-1].set_xlabel("t (s)")
    fig.tight_layout()
    save(fig, "fig13_drive_currents.png")
    J1, J2 = dyn.drive_inertia()
    R["drive"] = {"rows": rows, "J_kgm2": [J1, J2], "z": dyn.z_axis_loads(P), "data": dyn.DRIVE}


def fig_mu_tradeoff():
    """F5: what the pad friction coefficient is worth in throughput, with the slip-aware planner on.

    mu_s = 0.30 is a literature value (US 9,698,035 B2). The planner scales each loaded move so it uses at most
    1 / slip_margin of mu_s g, so a lower measured mu_s costs throughput and a higher one gains it.
    """
    P0 = params.load()
    mus = np.round(np.arange(0.15, 0.501, 0.025), 3)
    fig, ax = plt.subplots(figsize=(5.8, 3.6))
    res = {"mu_s": mus.tolist()}
    for robot, c in (("Single-arm", MATLAB[0]), ("Dual-arm", MATLAB[1])):
        w = [cluster.run(params.load(robot=robot, mu_s=float(m), slip_aware="On")).metrics()["wph"] for m in mus]
        ax.plot(mus, w, "o-", ms=3, color=c, label=f"{robot}, slip-aware planner")
        res[robot] = w
    ax.axvline(P0["mu_s"], color="#7f7f7f", ls="--", lw=1, label=f"literature mu_s = {P0['mu_s']:.2f}")
    ax.axvspan(0.2, 0.5, color="#0072bd", alpha=0.05, label="recommended range 0.2 to 0.5")
    ax.set_xlabel("pad static friction coefficient mu_s (-)"); ax.set_ylabel("throughput (WPH)")
    ax.set_title("Throughput vs pad friction, 3 PMs x 60 s, every loaded move <= 80 % of mu_s g")
    ax.legend(loc="lower right", fontsize=6.8)
    save(fig, "fig14_wph_mu.png")
    i = int(np.argmin(np.abs(mus - P0["mu_s"])))
    res["at_literature"] = {"Single-arm": res["Single-arm"][i], "Dual-arm": res["Dual-arm"][i]}
    R["wph_mu"] = res


def gem_faults():
    """F3: each fault scenario through the GEM layer, no communication: first alarm and diagnosis per fault."""
    from wafer_gem import gem_model as gm
    rows = []
    for fault in gm.FAULTS:
        for arm in ("SINGLE", "DUAL"):
            evs, sv = gm.run_lot({2003: 1}, arm, fault, 25, "STUDY")
            al = [(e.id, e.ctx.get(3003, ""), e.t) for e in evs if e.kind == "alarm_set"]
            diag = gm.diagnose([(a, s) for a, s, _ in al])
            first = next(((a, t) for a, _, t in al if a == gm.FAULT_ALARM.get(fault)), (None, None))
            rows.append({"fault": fault, "arm": arm, "alarms": [a for a, _, _ in al], "first_alid": first[0],
                         "first_t_s": first[1], "diagnosis": diag[0], "wph": sv["Throughput"],
                         "ok": diag[0] == fault})
    evs, _ = gm.run_lot({}, "SINGLE", "NONE", 25, "STUDY")
    R["gem"] = {"rows": rows, "planner_off_alarms": [e.id for e in evs if e.kind == "alarm_set"],
                "n_sv": len(gm.STATUS_VARIABLES), "n_dv": len(gm.DATA_VALUES), "n_ec": len(gm.EQUIPMENT_CONSTANTS),
                "n_ce": len(gm.COLLECTION_EVENTS), "n_alarm": len(gm.ALARMS), "n_rcmd": len(gm.REMOTE_COMMANDS)}


def main():
    print("running studies ...")
    fig_kinematics(); fig_scurve(); fig_slip(); fig_wph_accel()
    tools = fig_wph_proc(); fig_gantt(tools)
    fig_faults(); fig_vibration(); fig_awc(); fig_torques(); fig_drive(); fig_mu_tradeoff(); gem_faults()
    fe = ROOT / "cad" / "fe" / "results.json"
    if fe.exists():
        R["fe"] = json.loads(fe.read_text())
    ck = ROOT / "cad" / "checks.json"
    if ck.exists():
        R["cad_checks"] = json.loads(ck.read_text())["summary"]
    (ROOT / "report" / "results.json").write_text(json.dumps(R, indent=1, default=float))
    print("wrote report/results.json")


if __name__ == "__main__":
    main()
