"""Drive unit loads (motor currents, Z axis), drive interference checks and the drawing-set overlap reports."""
import json
import math
from pathlib import Path

import pytest

from wafer_sim import dynamics as dyn
from wafer_sim import params

ROOT = Path(__file__).resolve().parents[1]


def test_motor_currents_inside_board_and_motor_ratings():
    P = params.load()
    for kind, d in (("ext", P["r_st"] - P["r_ret"]), ("rot", math.pi)):
        res = dyn.drive_loads(P, kind, d)
        assert all(res["peak_A"] < dyn.DRIVE["board_peak_A"])
        assert all(res["rms_A"] < min(dyn.DRIVE["ic"]))


def test_drive_inertia_from_cad_positive():
    J1, J2 = dyn.drive_inertia()
    assert J1 > J2 > 0


def test_z_axis_torque_inside_stepper_and_brake():
    z = dyn.z_axis_loads(params.load())
    assert z["max_T_Nm"] < z["stepper_hold_Nm"]
    assert z["max_T_Nm"] < z["brake_Nm"]
    # under vacuum the bellows lifts the carriage: the screw pulls down
    assert z["cases"]["hold under vacuum, Z low"]["F_N"] < 0


def test_drive_has_no_interference():
    ck = json.loads((ROOT / "cad" / "checks.json").read_text())
    assert ck["drive"]["interference"] == []


@pytest.mark.parametrize("sid", [f"WRH-{i:03d}" for i in range(1, 17)] + ["WRH-E02", "WRH-E03", "WRH-E04"])
def test_delivered_sheet_has_no_overlap_and_passes_requirements(sid):
    d = ROOT / "cad" / "drawings" / sid
    ov = json.loads((d / "overlap.json").read_text())
    assert ov["findings"] == [], ov["findings"][:3]
    acc = json.loads((d / "acceptance.json").read_text())
    assert acc["counts"]["fail"] == 0 and acc["counts"]["pass"] == acc["counts"]["required"]


def test_board_drc_has_no_copper_violations():
    """KiCad's DRC on the routed board: no clearance, short or hole violations (open connections are reported apart)."""
    drc = json.loads((ROOT / "cad" / "electronics" / "wrh-e01" / "drc.json").read_text())
    bad = {"clearance", "shorting_items", "tracks_crossing", "hole_clearance", "hole_near_hole", "copper_edge_clearance",
           "annular_width", "drill_out_of_range", "track_width", "via_diameter", "starved_thermal", "zones_intersect"}
    assert not bad & set(drc["by_kind"]), drc["by_kind"]
    assert drc["footprint_errors"] == 0


def test_schematic_netlist_matches_source():
    rep = json.loads((ROOT / "cad" / "electronics" / "wrh-e01" / "verify.json").read_text())
    assert rep["mismatches"] == [], rep["mismatches"][:5]
