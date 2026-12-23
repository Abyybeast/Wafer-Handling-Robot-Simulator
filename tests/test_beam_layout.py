"""The light beams against the CAD model (cad/beam_sight.json) and the fault sets with a layout that fits (beam_layout.py)."""
import csv
import json
import math
import sys
from pathlib import Path

import pytest

from wafer_agent import beam_layout as bl
from wafer_agent.beams import clearance, reach
from wafer_agent.beams7 import seen_break
from wafer_sim import params

ROOT = Path(__file__).resolve().parents[1]
SIGHT = json.loads((ROOT / "cad" / "beam_sight.json").read_text(encoding="utf-8"))
LAY = {l["id"]: l for l in SIGHT["layouts"]}


def test_the_sight_check_used_the_blade_of_the_design_table_and_the_beams_of_the_simulator():
    sys.path.insert(0, str(ROOT / "cad"))
    try:
        import design
    finally:
        sys.path.pop(0)
    D, b, P = design.D, SIGHT["blade"], params.load()
    assert (b["half_width"], b["tine_inner"], b["tine_tip_x"], b["palm_front_x"]) == (D["bl_w"] / 2, D["bl_gap"] / 2, D["bl_xt"], D["bl_x1"])
    assert (LAY["simulator"]["r"], LAY["simulator"]["s"]) == (1000 * P["r_sens"], 1000 * P["s_sens"]) == (440.0, 100.0)
    assert SIGHT["wafer_radius"] == 1000 * P["R_w"] == 150.0


def test_the_simulated_beam_place_cannot_be_built():
    sim = LAY["simulator"]
    for port, parts in sim["fixed"].items():                       # the line goes through the valve and its open gate at every PM port
        pm = port.split()[0]
        assert {f"{pm}/valve_body", f"{pm}/valve_gate"} <= set(parts), port
    assert not sim["line_free_of_fixed_parts_inside_the_chamber"] and not sim["sees_both_edges_on_both_beams"]
    b = SIGHT["blade"]
    for beam in sim["beams"].values():                             # the blade hides the back edge: it lies over the palm, inside the blade width
        assert beam["front_edge_seen"] and not beam["back_edge_seen"]
        assert sim["half_chord"] > b["tine_tip_x"] and -sim["half_chord"] < b["palm_front_x"] and sim["s"] < b["half_width"]
        assert abs(beam["wafer"][0][0] - beam["front_edge_expected_at"]) <= 1.0 and beam["parts"]["blade"][0][1] > beam["back_edge_expected_at"]
    assert sim["rim_points_seen"] == 2 and LAY["in_chamber"]["rim_points_seen"] == 2 and LAY["in_chamber"]["line_free_of_fixed_parts_inside_the_chamber"]


def test_a_layout_outside_the_blade_sees_four_rim_points_but_misses_larger_breaks():
    fit = LAY["outside_blade"]
    assert fit["s"] > SIGHT["blade"]["half_width"] and fit["sees_both_edges_on_both_beams"] and fit["line_free_of_fixed_parts_inside_the_chamber"]
    assert fit["rim_points_seen"] == 4 and fit["rim_angle_deg"] == 66.9 and fit["largest_missed_break_pct"] == 25.7
    assert fit["beams"]["+s"]["clear_travel_after_back_edge"] >= 200 and fit["beams"]["-s"]["parts"] == {}
    for port, parts in fit["fixed"].items():                       # only floor, lid and the frame under the floor: heads have to sit inside
        assert set(parts) == {"tc_body", "tc_lid", "tc_frame"} and parts["tc_frame"][1] <= parts["tc_body"][0]
    cap = lambda deg: 100 * (math.radians(deg) - math.sin(math.radians(deg)) * math.cos(math.radians(deg))) / math.pi  # noqa: E731
    assert round(cap(fit["rim_angle_deg"]), 1) == 25.7 and round(cap(90 - LAY["simulator"]["rim_angle_deg"]), 1) == 11.0
    geom, _ = bl.layout()
    P = dict(params.load(), **geom)
    assert geom == dict(r_sens=0.345, s_sens=0.138) and clearance(P) > 0.03 and reach(P) > P["r_ret"]
    k = 0.45                                                       # 22 % broken off at the front: seen by the simulated beams, not by these
    assert 0.20 < bl.cut_share(k) < 0.25 and seen_break(params.load(), k, 0.0) and not seen_break(P, k, 0.0)


def test_the_fault_sets_with_the_layout_that_fits():
    rows = list(csv.DictReader((bl.OUT / "beam_layout.csv").open(encoding="utf-8")))
    c, g = ([r for r in rows if r["set"] == s] for s in ("faults7", "faults6"))
    broke = [r for r in c if r["broken_pct"]]
    assert (len(c), len(g), len(broke)) == (100, 100, 17)
    assert [sum(int(r[k]) for r in c) for k in ("ok_simulated", "ok_fits")] == [98, 97]
    assert [sum(int(r[k]) for r in g) for k in ("ok_simulated", "ok_fits")] == [100, 100]
    assert [sum(int(r[k]) for r in broke) for k in ("ok_simulated", "ok_fits")] == [15, 14]
    assert {r["scenario"]: (r["ok_simulated"], r["ok_fits"]) for r in c if r["ok_simulated"] != r["ok_fits"]} == {"C39": ("0", "1"), "C46": ("1", "0"), "C71": ("1", "0")}
    md = " ".join((bl.OUT / "beam_layout.md").read_text(encoding="utf-8").split())
    for quote in ("| C1 to C100 | 98 of 100 | 97 of 100 | 17 | 15 | 14 |", "| G1 to G100 | 100 of 100 | 100 of 100 | 0 | 0 | 0 |",
                  "no longer passed: C46 (18.5 % broken off), C71 (9.4 % broken off); newly passed: C39 (3.4 % broken off)", "25.7 % of the wafer",
                  "is 15.2 um with the simulated layout and 12.5 um with the layout that fits. The tolerance is 100 um."):
        assert quote in md, quote


def test_wafer_centring_stays_inside_the_tolerance_with_the_layout_that_fits():
    lay = LAY["outside_blade"]
    sim, fit = bl.centring(), bl.centring(r_sens=lay["r"], s_sens=lay["s"])
    assert (round(sim, 1), round(fit, 1)) == (15.2, 12.5) and max(sim, fit) < 1e6 * params.load()["tol_place"]


def test_the_documents_quote_the_sight_check_and_the_layout_run():
    plan = " ".join((ROOT / "docs" / "v7-test-plan.md").read_text(encoding="utf-8").split())
    sim, fit = LAY["simulator"], LAY["outside_blade"]
    assert sim["beams"]["+s"]["parts"]["blade"] == [[351.0, 665.0]] and sim["beams"]["+s"]["back_edge_expected_at"] == 551.8
    assert fit["beams"]["+s"]["clear_travel_after_back_edge"] == 238.0 and fit["s"] - SIGHT["blade"]["half_width"] == 10.0
    for quote in ("| Simulator (used in all counted runs) | 440 mm | 100 mm | no | 2 of 4 | more than half the wafer |",
                  "| Outside the blade, inside the chamber | 345 mm | 138 mm | yes | 4 of 4 | 25.7 % of the wafer |",
                  "C1 to C100 97 of 100 (counted: 98), G1 to G100 100 of 100. Of the 17 broken wafers 14 pass (counted: 15)",
                  "C46 (18.5 % broken off) and C71 (9.4 %) are no longer seen, C39 (3.4 %) is seen now",
                  "12.5 um with the layout that fits, 15.2 um with the simulated one. The tolerance is 100 um",
                  "238 mm of travel after the wafer has left it", "67 degrees to each side of travel instead of 42"):
        assert quote in plan, quote
    limits = " ".join((ROOT / "docs" / "known-limits.md").read_text(encoding="utf-8").split())
    assert "passes 97 of 100 instead of 98" in limits and "25.7 % of the wafer can pass unseen instead of 11 %" in limits
    readme = " ".join((ROOT / "cad" / "README.md").read_text(encoding="utf-8").split())
    assert "from 351 mm to 665 mm of wafer-centre radius" in readme and "expected at 551.8 mm" in readme


@pytest.mark.parametrize("lot, ok", [("C46", False), ("C39", True), ("C1", True)])
def test_a_lot_with_the_layout_that_fits_runs_again_to_the_same_result(lot, ok):
    from wafer_agent.harness import run_one
    from wafer_agent.v4 import ALL_RULES, SETS, success
    sc = next(s for s in SETS["faults7"] if s.id == lot)
    geom, _ = bl.layout()
    load = params.load
    params.load = lambda **kw: dict(load(**kw), **geom)
    try:
        row = run_one(sc, ALL_RULES["plan_rule7"]())[0]
    finally:
        params.load = load
    was = next(r for r in csv.DictReader((bl.OUT / "beam_layout.csv").open(encoding="utf-8")) if r["scenario"] == lot)
    assert success(row) is ok and str(row["wph"]) == was["wph_fits"]
