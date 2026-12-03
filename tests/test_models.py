"""Analytic and consistency checks for the Python reference models."""
import math

import numpy as np
import pytest

from wafer_sim import cluster, kinematics as kin, motion, params, slip, trajectory as tr
from wafer_sim.rng import Rng


@pytest.fixture
def P():
    return params.load()


# -- parameters ----------------------------------------------------------------------------------------------
def test_every_row_has_a_classified_source():
    classes = ("design:", "datasheet:", "standard:", "open data:", "derived:", "estimate:", "scenario:",
               "patent:", "vendor:", "paper:", "no data:", "project placeholder", "CAD:", "study:")
    for r in params.rows():
        assert r["source"].startswith(classes), r["key"]
        if r.get("kind") != "select":
            lo, hi = r["phys"]
            assert lo <= r["value"] <= hi, r["key"]


def test_wafer_mass(P):
    # m = rho pi R^2 t = 2329 * pi * 0.15^2 * 775e-6 = 0.1276 kg
    assert P["m_w"] == pytest.approx(2329 * math.pi * 0.15 ** 2 * 775e-6, rel=1e-12)
    assert 0.127 < P["m_w"] < 0.128


# -- kinematics ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("r", [0.2, 0.3, 0.45, 0.68])
@pytest.mark.parametrize("phi", np.radians([0, 18, 90, 162, 234, 306, -170]))
def test_fk_ik_roundtrip(P, r, phi):
    t1, t2 = kin.ik_wafer(r, phi, P["L1"], P["L2"], P["d_w"])
    x, y = kin.fk_wafer(t1, t2, P["L1"], P["L2"], P["d_w"])
    assert math.hypot(x - r * math.cos(phi), y - r * math.sin(phi)) < 1e-12


def test_elbow_stays_off_the_stretched_singularity(P):
    """Over the whole stroke the elbow stays at least 60 deg from the stretched singularity, and the radial gain of
    the arm dr_w/dtheta2 = L sin(theta2 / 2) stays above 0.5 L (retracted, the arm folds to 178 deg, where the gain
    is close to L: the folded pose is well conditioned for radial motion)."""
    for r in np.linspace(P["r_ret"], P["r_st"], 50):
        _, t2 = kin.ik_wafer(r, 0.0, P["L1"], P["L2"], P["d_w"])
        assert abs(math.degrees(t2)) > 60
        assert math.sin(abs(t2) / 2) > 0.5


def test_ik_outside_workspace(P):
    with pytest.raises(ValueError):
        kin.ik(P["L1"] + P["L2"] + 1e-3, 0.0, P["L1"], P["L2"])


def test_station_error_below_tolerance(P):
    for s in P["stations"]:
        e = kin.station_error(P["r_st"], s["angle"], P["L1"], P["L2"], P["enc_bits"], P["d_w"])
        assert e < P["tol_place"] / 10          # encoder quantisation uses < 10 % of the 0.1 mm budget


# -- trajectory ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("h", [1e-4, 0.01, 0.1, 0.48, 3.0, -0.48])
@pytest.mark.parametrize("v,a,j", [(1.0, 2.0, 20.0), (0.3, 5.0, 10.0), (2.0, 0.5, 100.0)])
def test_double_s_limits_and_endpoint(h, v, a, j):
    p = tr.double_s(h, v, a, j)
    t, s, vv, aa, jj = p.sample(p.T / 4000)
    assert s[-1] == pytest.approx(h, abs=1e-12)
    assert abs(vv[-1]) < 1e-9 and abs(aa[-1]) < 1e-9
    assert np.max(np.abs(vv)) <= v * (1 + 1e-9)
    assert np.max(np.abs(aa)) <= a * (1 + 1e-9)
    assert np.max(np.abs(jj)) <= j * (1 + 1e-9)
    assert np.all(np.diff(s) * np.sign(h) >= -1e-15)          # monotonic, no overshoot


def test_double_s_duration_closed_form():
    # all limits reached: T = h/v + v/a + a/j
    h, v, a, j = 3.0, 1.0, 2.0, 20.0
    assert tr.double_s(h, v, a, j).T == pytest.approx(h / v + v / a + a / j, rel=1e-12)
    # a_max reached, v_max not: h = vp (vp/a + a/j), T = 2 (vp/a + a/j)
    h = 0.48
    vp = 0.5 * a * (-a / j + math.sqrt((a / j) ** 2 + 4 * h / a))
    assert tr.double_s(h, v, a, j).T == pytest.approx(2 * (vp / a + a / j), rel=1e-12)
    # trapezoid: T = h/v + v/a when v_max is reached, else triangular T = 2 sqrt(h/a)
    assert tr.trapezoid(3.0, v, a).T == pytest.approx(3.0 / v + v / a, rel=1e-12)
    assert tr.trapezoid(h, v, a).T == pytest.approx(2 * math.sqrt(h / a), rel=1e-12)


def test_time_scaling():
    p = tr.double_s(0.48, 1.0, 2.0, 20.0)
    q = p.scaled(2.0)
    assert q.T == pytest.approx(2 * p.T) and q.h == pytest.approx(p.h)
    assert q.peaks[1] == pytest.approx(p.peaks[1] / 4)


# -- slip ----------------------------------------------------------------------------------------------------
def test_slip_analytic_trapezoid():
    """Blade accelerates at a > mu g, cruises long enough to re-stick, decelerates at a.
    Peak lag = (a - mu g) Ta^2 a / (2 mu g); the forward slip during braking cancels it."""
    P = params.load(profile="Trapezoid", a_max=4.0, v_max=500)
    mu, a = 0.2, 4.0
    res = slip.move_ext(P, 0.48, mu_s=mu)
    Ta = 0.5 / a
    lag = 0.5 * (a - mu * P["g"]) * Ta ** 2 * a / (mu * P["g"])
    assert -res["p"][:, 0].min() == pytest.approx(lag, rel=5e-3)
    assert abs(res["p_end"][0]) < 1e-6


def test_no_slip_below_mu_g(P):
    res = slip.move_ext(P, 0.48, mu_s=P["a_max"] / P["g"] * 1.01)
    assert np.max(np.abs(res["p"])) == 0.0
    res = slip.move_rot(P, math.pi)
    assert np.max(res["util"]) < 1.0 and np.max(np.abs(res["p"])) == 0.0


def test_centripetal_runaway_loses_wafer(P):
    res = slip.move_rot(P, math.pi, mu_s=0.15)
    assert res["lost"]


def test_slip_aware_planner_bounds_acceleration():
    P = params.load(a_max=6.0, w_max=360, slip_aware="On")
    a_safe = P["mu_s"] * P["g"] / P["slip_margin"]
    for d in (math.radians(72), math.radians(144), math.pi):
        _, peak = motion.plan_rotate(P, d, True)
        assert peak <= a_safe * (1 + 1e-6)
        res = slip.move_rot(P, d)
        assert np.max(res["util"]) <= 1.0 / P["slip_margin"] * 1.01
    _, peak = motion.plan_extend(P, 0.48, True)
    assert peak <= a_safe * (1 + 1e-9)


def test_compliance_sdof_static_gain():
    """Constant base acceleration a: static deflection q = -a / w^2."""
    a, fn = 1.5, 10.0
    n = 20000
    q, _, _ = slip.sdof_response(np.full(n, a), np.zeros(n), 1e-4, fn, 0.7)
    assert q[-1, 0] == pytest.approx(-a / (2 * math.pi * fn) ** 2, rel=1e-6)


# -- cluster tool --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("robot", ["Single-arm", "Dual-arm"])
@pytest.mark.parametrize("flow", ["Parallel", "Serial"])
@pytest.mark.parametrize("cap", [25, 2])
def test_cluster_completes_and_routes(robot, flow, cap):
    P = params.load(robot=robot, flow=flow, ll_cap=cap, n_wafers=20)
    ct = cluster.run(P)
    assert ct.done == 20 and ct.alarm is None
    # each PM processes one wafer at a time
    for k in range(3):
        runs = sorted((a, b) for (i, _, a, b) in ct.pm_log if i == ct.pms[k]["idx"])
        assert all(runs[i][1] <= runs[i + 1][0] + 1e-9 for i in range(len(runs) - 1))
    # routes
    visits = {}
    for (i, w, a, b) in ct.pm_log:
        visits.setdefault(w, []).append(i)
    pm_idx = [pm["idx"] for pm in ct.pms]
    for w, v in visits.items():
        assert v == pm_idx if flow == "Serial" else len(v) == 1
    # every wafer leaves its slot and comes back to it
    for w in ct.wafers:
        locs = [loc for (_, wid, loc) in ct.events if wid == w["id"]]
        assert locs[0][0] == "LL" and locs[-1] == ("LL", w["ll"], w["slot"])
    assert all(w["t_end"] > w["t_start"] for w in ct.wafers)


def test_throughput_bounds_and_dual_arm_advantage():
    """Process-bound parallel flow: WPH below 3600 n / T_proc, dual-arm swap above single-arm
    (Venkatesh et al. 1997: dual blade gives higher throughput when process-bound)."""
    res = {}
    for robot in ("Single-arm", "Dual-arm"):
        P = params.load(robot=robot, t_proc1=90, t_proc2=90, t_proc3=90)
        res[robot] = cluster.run(P).metrics()["wph"]
        assert res[robot] < 3600 * 3 / 90
    assert res["Dual-arm"] > res["Single-arm"]


def test_awc_recovers_offset():
    P = params.load(tau_s=0, jit_s=0, f_offcenter=1.0)
    ct = cluster.ClusterTool(P, physics=True).run()
    for pl in ct.places:
        if pl["is_pm"]:
            assert np.allclose(pl["awc"], pl["p"], atol=2e-6)       # exact chord geometry without latency
            assert np.all(np.abs(pl["err"]) < 2e-6)


def test_awc_latency_compensation():
    P = params.load(tau_s=500, jit_s=0, f_offcenter=0.5)
    ct = cluster.ClusterTool(P, physics=True).run()
    e = np.array([pl["err"] for pl in ct.places if pl["is_pm"]])
    assert np.max(np.abs(e)) < 0.02e-3                                # compensated to < 20 um


def test_fault_signatures():
    # mis-teach: constant radial error at PM2 only, invisible to AWC
    P = params.load(f_teach_dr=0.3)
    ct = cluster.ClusterTool(P, physics=True).run()
    pm2 = [pl for pl in ct.places if pl["station"] == "PM2"]
    other = [pl for pl in ct.places if pl["is_pm"] and pl["station"] != "PM2"]
    assert all(abs(pl["err"][0] - 0.3e-3) < 0.02e-3 for pl in pm2)
    assert all(abs(pl["err"][0]) < 0.02e-3 for pl in other)
    # encoder drift: the wafer is picked and placed with the same theta error, so the AWC sees only
    # (r_sens - r_st) dphi and corrects it into a placement error (r_st - r_sens) dphi at every PM
    P = params.load(f_drift=10)
    ct = cluster.ClusterTool(P, physics=True).run()
    pl = [p for p in ct.places if p["is_pm"]]
    t = np.array([p["t"] for p in pl])
    k_awc = np.polyfit(t, [p["awc"][1] for p in pl], 1)[0]
    k_err = np.polyfit(t, [p["err"][1] for p in pl], 1)[0]
    assert k_awc == pytest.approx(P["f_drift"] * (P["r_sens"] - P["r_st"]), rel=0.05)
    assert k_err == pytest.approx(P["f_drift"] * (P["r_st"] - P["r_sens"]), rel=0.05)


def test_rng_reference_values():
    r = Rng(1)
    u = [r.uniform() for _ in range(3)]
    # mulberry32(1) reference values
    assert u == pytest.approx([0.6270739405881613, 0.002735721180215478, 0.5274470399599522], abs=1e-15)


# -- dynamics from the CAD mass properties ----------------------------------------------------------------------
def test_dynamics_rigid_rotation_and_energy(P):
    """Rotation at fixed elbow: tau1 = (sum m |p|^2 + I) alpha. Rest-to-rest move: net work of the joints = 0."""
    from wafer_sim import dynamics as dyn
    B = dyn.bodies()
    q = np.array(kin.ik_wafer(P["r_ret"], 0.3, P["L1"], P["L2"], P["d_w"]))
    pos = dyn.com_positions(q, P["L1"], P["L2"], B)
    Izz = sum(B[k][0] * float(pos[i] @ pos[i]) + B[k][2] for i, k in enumerate(("upper_arm", "forearm", "payload")))
    tau = dyn.torques(q, np.zeros(2), np.array([4.0, 0.0]), P["L1"], P["L2"], B)
    assert tau[0] == pytest.approx(Izz * 4.0, rel=1e-6)
    res = dyn.move_torques(P, "ext", P["r_st"] - P["r_ret"])
    work = np.trapezoid(np.sum(res["tau"] * res["qd"], axis=1), res["t"])
    peak_power = np.max(np.abs(np.sum(res["tau"] * res["qd"], axis=1)))
    assert abs(work) < 0.01 * peak_power * res["T"]
