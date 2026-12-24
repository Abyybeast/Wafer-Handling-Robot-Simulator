"""The port sensors against the CAD model (cad/beam_sight.json) and the three steps they went through (beam_layout.py):
the first beam place of the counted runs, the beams outside the blade, and the beams with a height sensor."""
import csv
import json
import math
import sys
from pathlib import Path

import pytest

from wafer_agent import beam_layout as bl
from wafer_agent import beams7
from wafer_agent.beams import FIRST, R_CHECK, check_time, clearance, inside, reach
from wafer_sim import params

ROOT = Path(__file__).resolve().parents[1]
SIGHT = json.loads((ROOT / "cad" / "beam_sight.json").read_text(encoding="utf-8"))
LAY = {l["id"]: l for l in SIGHT["layouts"]}
TOP = SIGHT["height_sensor"]
OUT = json.loads((bl.OUT / "beam_layout.json").read_text(encoding="utf-8"))


def design():
    sys.path.insert(0, str(ROOT / "cad"))
    try:
        import design as d
    finally:
        sys.path.pop(0)
    return d.D


def test_the_sight_check_used_the_blade_of_the_design_table_and_the_sensors_of_the_simulator():
    D, b, P = design(), SIGHT["blade"], params.load()
    assert (b["half_width"], b["tine_inner"], b["tine_tip_x"], b["palm_front_x"]) == (D["bl_w"] / 2, D["bl_gap"] / 2, D["bl_xt"], D["bl_x1"])
    mm = lambda *m: tuple(round(1000 * x, 6) for x in m)  # noqa: E731
    assert (LAY["simulator"]["r"], LAY["simulator"]["s"]) == mm(P["r_sens"], P["s_sens"]) == (345.0, 138.0)
    assert (LAY["first"]["r"], LAY["first"]["s"]) == mm(FIRST["r_sens"], FIRST["s_sens"]) == (440.0, 100.0)
    assert (TOP["r"],) == (D["r_top"],) == mm(beams7.TOP["r"]) == (365.0,) and TOP["band"] == D["top_band"] and beams7.TOP["on"]
    assert SIGHT["wafer_radius"] == 1000 * P["R_w"] == 150.0


def test_the_first_beam_place_cannot_be_built():
    first = LAY["first"]
    for port, parts in first["fixed"].items():                     # the line goes through the valve and its open gate at every PM port
        pm = port.split()[0]
        assert {f"{pm}/valve_body", f"{pm}/valve_gate"} <= set(parts), port
    assert not first["line_free_of_fixed_parts_inside_the_chamber"] and not first["sees_both_edges_on_both_beams"]
    b = SIGHT["blade"]
    for beam in first["beams"].values():                           # the blade hides the back edge: it lies over the palm, inside the blade width
        assert beam["front_edge_seen"] and not beam["back_edge_seen"]
        assert first["half_chord"] > b["tine_tip_x"] and -first["half_chord"] < b["palm_front_x"] and first["s"] < b["half_width"]
        assert abs(beam["wafer"][0][0] - beam["front_edge_expected_at"]) <= 1.0 and beam["parts"]["blade"][0][1] > beam["back_edge_expected_at"]
    assert first["rim_points_seen"] == 2 and LAY["in_chamber"]["rim_points_seen"] == 2 and LAY["in_chamber"]["line_free_of_fixed_parts_inside_the_chamber"]
    assert first["beams"]["+s"]["parts"]["blade"] == [[351.0, 665.0]] and first["beams"]["+s"]["back_edge_expected_at"] == 551.8


def test_the_beams_of_the_simulator_stand_outside_the_blade_and_see_both_edges():
    sim = LAY["simulator"]
    assert sim["s"] - SIGHT["blade"]["half_width"] == 10.0 and sim["sees_both_edges_on_both_beams"] and sim["line_free_of_fixed_parts_inside_the_chamber"]
    assert sim["rim_points_seen"] == 4 and sim["rim_angle_deg"] == 66.9 and sim["largest_missed_break_pct"] == 25.7
    assert sim["beams"]["+s"]["clear_travel_after_back_edge"] == 238.0 and sim["beams"]["-s"]["parts"] == {}
    for port, parts in sim["fixed"].items():                       # only floor, lid and the frame under the floor: heads have to sit inside
        assert set(parts) == {"tc_body", "tc_lid", "tc_frame"} and parts["tc_frame"][1] <= parts["tc_body"][0]
    P = params.load()
    assert reach(P) == R_CHECK and round(1000 * R_CHECK, 1) == 340.2            # the stroke of a beam check is the tested one
    assert round(1000 * inside(P)) == 54 and round(1000 * inside(dict(P, **FIRST))) == 12 and clearance(P) > 0.03 and round(check_time(P), 2) == 2.28


def test_the_height_sensor_tells_the_wafer_from_every_other_part_under_it():
    D = design()
    z = D["z_tp"] + D["wafer_t"]
    assert TOP["wafer_top_z"] == round(z, 3) and TOP["wafer_top_z_in_the_model"] == [round(z, 3)]
    assert TOP["line_free_of_fixed_parts_inside_the_chamber"] and TOP["wafer_is_the_highest_part_where_it_is"]
    for port, parts in TOP["fixed"].items():
        assert set(parts) == {"tc_body", "tc_lid", "tc_frame"}, port
    assert D["r_ret"] + 150 < TOP["r"] < D["tc_apothem"]                         # outside the wafer that turns, inside the wall
    assert abs(TOP["wafer"][0][0] - TOP["front_edge_expected_at"]) <= 1.0 and abs(TOP["wafer"][0][1] - TOP["back_edge_expected_at"]) <= 1.0
    assert D["r_ret"] < TOP["front_edge_expected_at"] < 1000 * R_CHECK and TOP["back_edge_expected_at"] < D["r_st"]     # both edges pass in a move out of a chamber
    near = TOP["nearest_other_part"]
    assert near == dict(part="pad1", z=110.0, from_wafer_top=0.775) and near["from_wafer_top"] > TOP["band"]
    tops = {part: zz for _, _, part, zz in TOP["highest_part_with_an_empty_blade"]}
    assert tops["clamp"] == 112.0 and tops["fa_cover"] == 101.0 and all(abs(zz - z) > TOP["band"] for zz in tops.values())
    assert TOP["front_edge_seen"] and TOP["back_edge_seen"]
    six = SIGHT["beams_and_height_sensor"]
    assert six == dict(rim_points_seen=6, rim_angles_deg=[0.0, 66.9, 113.1, 180.0, 246.9, 293.1], largest_gap_deg=66.9, largest_missed_break_pct=3.9)
    assert D["top_sample"] * 1.0 < 1000 * beams7.MISFIT_MAX                      # one sample at 1000 mm/s is 0.33 mm, the check allows 1 mm


def test_what_the_shape_check_sees_in_each_step():
    P = params.load()
    assert beams7.misfit(P, beams7.edges(P, P["R_w"], 0.0)) < 1e-12 and len(beams7.edges(P, P["R_w"], 0.0)) == 3       # a whole wafer fits, on three lines
    k = 0.45                                                       # 22 % broken off at the front: the beams outside the blade miss it, the height sensor does not
    assert 0.20 < bl.cut_share(k) < 0.25
    with bl.place("first") as P0:
        assert (round(P0["r_sens"], 9), round(P0["s_sens"], 9), beams7.TOP["on"]) == (0.440, 0.100, False) and beams7.seen_break(P0, k, 0.0)
    with bl.place("beams") as P1:
        assert (round(P1["r_sens"], 9), round(P1["s_sens"], 9), beams7.TOP["on"]) == (0.345, 0.138, False) and not beams7.seen_break(P1, k, 0.0) and len(beams7.edges(P1, 0.1, 0.0)) == 2
    with bl.place("now") as P2:
        assert beams7.TOP["on"] and beams7.seen_break(P2, k, 0.0) and beams7.seen_break(P2, k, 180.0)
    assert beams7.TOP["on"] and round(params.load()["s_sens"], 9) == 0.138
    coarse = {step: round(100 * bl.limit(step, d_deg=1.0, d_mm=0.5), 1) for step, _ in bl.STEPS}
    fine = {step: OUT["steps"][step]["limit_pct"] for step, _ in bl.STEPS}
    assert fine == dict(first=10.9, beams=27.7, now=4.3) and all(abs(coarse[s] - fine[s]) <= 0.3 for s in fine), coarse


def test_the_fault_sets_in_the_three_steps():
    rows = list(csv.DictReader((bl.OUT / "beam_layout.csv").open(encoding="utf-8")))
    c, g = ([r for r in rows if r["set"] == s] for s in ("faults7", "faults6"))
    broke = [r for r in c if r["broken_pct"]]
    keys = ("ok_first", "ok_beams", "ok_now")
    assert (len(c), len(g), len(broke)) == (100, 100, 17)
    assert [sum(int(r[k]) for r in c) for k in keys] == [98, 97, 100] == [OUT["steps"][s]["c"] for s, _ in bl.STEPS]
    assert [sum(int(r[k]) for r in g) for k in keys] == [100, 100, 100] == [OUT["steps"][s]["g"] for s, _ in bl.STEPS]
    assert [sum(int(r[k]) for r in broke) for k in keys] == [15, 14, 17] == [OUT["steps"][s]["broken_ok"] for s, _ in bl.STEPS]
    assert {r["scenario"]: "".join(r[k] for k in keys) for r in c if len({r[k] for k in keys}) > 1} == {"C9": "001", "C39": "011", "C46": "101", "C71": "101"}
    record = {r["scenario"]: r for r in csv.DictReader((bl.OUT / "faults7_plan_rule7_first" / "results.csv").open(encoding="utf-8"))}
    assert all(r["wph_first"] == record[r["scenario"]]["wph"] for r in c)        # the first step is the counted run of 2026-12-24, wafer for wafer
    counted = {r["scenario"]: r for r in csv.DictReader((bl.OUT / "faults7_plan_rule7" / "results.csv").open(encoding="utf-8"))}
    assert all(r["wph_now"] == counted[r["scenario"]]["wph"] for r in c)
    assert [(s["points_simulated"], s["points_cad"], s["free"]) for s in OUT["steps"].values()] == [(4, 2, False), (4, 4, True), (6, 6, True)]
    md = " ".join((bl.OUT / "beam_layout.md").read_text(encoding="utf-8").split())
    for quote in ("| C1 to C100 passed (of 100) | 98 | 97 | 100 |", "| Of the 17 with a broken wafer | 15 | 14 | 17 |", "| G1 to G100 passed (of 100) | 100 | 100 | 100 |",
                  "| Largest straight break that passes unseen (% of the wafer) | 10.9 | 27.7 | 4.3 |", "| Can be built in the CAD model | no | yes | yes |",
                  "no longer passed: C46 (18.5 % broken off), C71 (9.4 % broken off); newly passed: C39 (3.4 % broken off)",
                  "newly passed: C9 (2.4 % broken off), C46 (18.5 % broken off), C71 (9.4 % broken off)",
                  "gives the same result and the same wafers per hour in every scenario as the counted run of 2026-12-24", "are not a blind test",
                  "| Largest placement error, 30 wafers 0.5 mm off centre (um) | 15.2 | 12.5 | 12.5 |",
                  "| Largest placement error in a lot of 30 wafers while the theta encoder drifts 20 mdeg/min (um) | 1018 | 1425 | 1425 |",
                  "49 % of the drift is left at the chamber instead of 35 %"):
        assert quote in md, quote


def test_wafer_centring_stays_inside_the_tolerance_and_an_encoder_drift_is_seen_less():
    first, now = bl.centring(r_sens=440, s_sens=100), bl.centring()
    assert (round(first, 1), round(now, 1)) == (15.2, 12.5) and max(first, now) < 1e6 * params.load()["tol_place"]
    first, now = bl.drift(r_sens=440, s_sens=100), bl.drift()                   # the price of the move: more of a drift is left at the chamber
    assert (round(first), round(now)) == (1018, 1425) == (OUT["steps"]["first"]["drift_um"], OUT["steps"]["now"]["drift_um"])
    P = params.load()
    assert [OUT["steps"][k]["drift_left_pct"] for k in ("first", "now")] == [round(100 * (P["r_st"] - r) / P["r_st"]) for r in (0.440, P["r_sens"])] == [35, 49]


def test_the_documents_quote_the_sight_check_and_the_three_steps():
    text = lambda p: " ".join((ROOT / p).read_text(encoding="utf-8").split())  # noqa: E731
    plan = text("docs/v7-test-plan.md")
    for quote in ("| Largest straight break that passes unseen | 10.9 % | 27.7 % | 4.3 % |", "| C1 to C100 passed | 98 | 97 | 100 |", "| Of the 17 with a broken wafer | 15 | 14 | 17 |",
                  "365 mm from the robot axis", "0.775 mm below the top of the wafer", "not a blind test",
                  "C46 (18.5 % broken off) and C71 (9.4 %) are no longer seen, C39 (3.4 %) is seen now", "238 mm of travel after the wafer has left it",
                  "| Largest placement error, 30 wafers, theta encoder drifting 20 mdeg/min | 1.02 mm | 1.43 mm | 1.43 mm |"):
        assert quote in plan, quote
    limits = text("docs/known-limits.md")
    assert "more than 4.3 % of the wafer" in limits and "not a blind test" in limits and "97 of 100" in limits and "1.43 mm instead of 1.02 mm" in limits
    readme = text("cad/README.md")
    assert "from 351 mm to 665 mm of wafer-centre radius" in readme and "expected at 551.8 mm" in readme and "365 mm" in readme and "0.775 mm" in readme


@pytest.mark.parametrize("lot, step, ok", [("C46", "beams", False), ("C46", "now", True), ("C39", "first", False), ("C1", "now", True)])
def test_a_lot_runs_again_to_the_same_result(lot, step, ok):
    from wafer_agent.harness import run_one
    from wafer_agent.v4 import ALL_RULES, SETS, success
    sc = next(s for s in SETS["faults7"] if s.id == lot)
    with bl.place(step):
        row = run_one(sc, ALL_RULES["plan_rule7"]())[0]
    was = next(r for r in csv.DictReader((bl.OUT / "beam_layout.csv").open(encoding="utf-8")) if r["scenario"] == lot)
    assert success(row) is ok and str(row["wph"]) == was[f"wph_{step}"]
