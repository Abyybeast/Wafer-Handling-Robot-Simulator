"""Design table of the cell for the FreeCAD model: dimensions (mm), materials and where each number comes from.

Read by cad/build_model.py (FreeCAD), cad/fe/*.py (gmsh + CalculiX) and the report. Every row starts its source
with a class: standard, datasheet, vendor, patent, open data, design (a choice of this project, with the reason),
derived (computed from other rows, formula given).

Coordinate frame: z = 0 on the top face of the transfer-chamber floor, robot axis at x = y = 0, station i on the
ray at its angle from params.json. Values in mm unless the unit says otherwise.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARAMS = json.loads((ROOT / "wafer_sim" / "data" / "params.json").read_text())

ROWS = [
    # -- wafer ------------------------------------------------------------------------------------------------
    ("wafer", "wafer_d", 300.0, "mm", "standard: SEMI M1, 300.00 +/- 0.20 mm"),
    ("wafer", "wafer_t", 0.775, "mm", "standard: SEMI M1, 775 +/- 25 um"),
    ("wafer", "slot_pitch", 10.0, "mm", "standard: SEMI 300 mm carrier slot pitch 10 mm (FOUP, SEMI E1.9 / E47.1)"),
    # -- transfer plane and robot -----------------------------------------------------------------------------
    ("robot", "z_tp", 110.0, "mm", "design: transfer plane (wafer underside on the pads) above the TC floor"),
    ("robot", "L1", 300.0, "mm", "derived: 2L cos(55.9 deg / 2) = 530 mm wrist reach at r_st; see l_derivation"),
    ("robot", "L2", 300.0, "mm", "design: equal links so the slaved wrist keeps the blade radial"),
    ("robot", "d_w", 150.0, "mm", "design: wrist axis 150 mm behind the wafer centre, under the blade palm"),
    ("robot", "r_ret", 200.0, "mm", "design: retracted wafer centre radius (params.json)"),
    ("robot", "r_st", 680.0, "mm", "design: station radius, cf. Rorze RR493L180 transfer distance 635 mm"),
    ("robot", "hub_d", 180.0, "mm", "design: rotating hub over the coaxial magnetically coupled drive"),
    ("robot", "hub_h", 45.0, "mm", "design"),
    ("robot", "drive_d", 260.0, "mm", "design: drive housing flange below the TC floor"),
    ("robot", "drive_h", 300.0, "mm", "design"),
    ("robot", "ua_w", 90.0, "mm", "design: upper-arm housing width (holds the elbow belt pulleys)"),
    ("robot", "ua_h", 30.0, "mm", "design: upper-arm housing height"),
    ("robot", "ua_t", 4.0, "mm", "design: wall thickness, closed Al housing"),
    ("robot", "ua_z0", 48.0, "mm", "design: 3 mm above the hub"),
    ("robot", "fa_w", 70.0, "mm", "design: forearm housing width (holds the wrist belt)"),
    ("robot", "fa_h", 22.0, "mm", "design: forearm height, passes the 50 mm slit with 3 mm below"),
    ("robot", "fa_t", 3.0, "mm", "design"),
    ("robot", "fa_z0", 81.0, "mm", "derived: slit bottom 78 + 3 mm clearance"),
    ("robot", "wr_d", 50.0, "mm", "design: wrist hub diameter"),
    ("robot", "z_stroke", 10.0, "mm", "design: handoff Z stroke (params.json)"),
    # -- end effector -------------------------------------------------------------------------------------------
    ("end effector", "bl_t", 2.5, "mm", "design: alumina blade 2.5 mm; vendor range 1.5-4.0 mm (search extract)"),
    ("end effector", "bl_w", 256.0, "mm", "design: overall width, tines outside the lift pins"),
    ("end effector", "bl_gap", 194.0, "mm", "design: gap between tines, clears lift pins at y = +/-69 mm"),
    ("end effector", "bl_x0", -190.0, "mm", "design: palm back edge, from the wafer centre"),
    ("end effector", "bl_x1", -95.0, "mm", "design: palm front edge (start of the tines)"),
    ("end effector", "bl_xt", 90.0, "mm", "design: tine tips, from the wafer centre"),
    ("end effector", "pad_d", 8.0, "mm", "design: contact pad diameter"),
    ("end effector", "pad_h", 1.0, "mm", "design: pad height, wafer 1 mm above the blade"),
    ("end effector", "r_pad", 130.0, "mm", "design: pads on a 130 mm circle (params.json r_pad), angles 180, +/-60 deg"),
    # -- transfer chamber and valves ---------------------------------------------------------------------------
    ("transfer chamber", "tc_apothem", 380.0, "mm", "derived: swing envelope 350 mm (wafer edge at r_ret + R) + 30 mm"),
    ("transfer chamber", "tc_wall", 30.0, "mm", "design: Al 6061-T6 wall"),
    ("transfer chamber", "tc_h", 200.0, "mm", "design: inner height"),
    ("transfer chamber", "tc_floor", 30.0, "mm", "design"),
    ("transfer chamber", "slit_w", 336.0, "mm", "datasheet: SMC XGTP 300 mm slit valve, opening 50 x 336 mm"),
    ("transfer chamber", "slit_h", 50.0, "mm", "datasheet: SMC XGTP 300 mm slit valve, opening 50 x 336 mm"),
    ("transfer chamber", "slit_z0", 78.0, "mm", "derived: z_tp - 32 mm, wafer + 10 mm Z stroke clears the top by 7 mm"),
    ("transfer chamber", "valve_t", 50.0, "mm", "design: valve housing depth"),
    ("transfer chamber", "valve_w", 460.0, "mm", "design: valve housing width"),
    ("transfer chamber", "valve_h", 110.0, "mm", "design: valve housing height"),
    # -- process module -----------------------------------------------------------------------------------------
    ("process module", "pm_d", 400.0, "mm", "design: chamber bore, 50 mm around the wafer"),
    ("process module", "pm_w", 520.0, "mm", "derived: bore + 2 x 60 mm wall"),
    ("process module", "pm_z0", -60.0, "mm", "design"),
    ("process module", "pm_z1", 320.0, "mm", "design"),
    ("process module", "chuck_d", 298.0, "mm", "design: electrostatic chuck 1 mm inside the wafer edge"),
    ("process module", "chuck_z1", 70.0, "mm", "design: below the lowest blade position (106.5 - 10 mm)"),
    ("process module", "pin_d", 4.0, "mm", "design: lift pin"),
    ("process module", "pin_r", 80.0, "mm", "design: 3 pins on 80 mm circle at 0, +/-120 deg, inside the tine gap"),
    ("process module", "pin_z1", 115.0, "mm", "design: pin tips hold the wafer 5 mm above the transfer plane"),
    # -- load lock --------------------------------------------------------------------------------------------
    ("load lock", "ll_w", 480.0, "mm", "design"),
    ("load lock", "ll_depth", 440.0, "mm", "design"),
    ("load lock", "ll_z0", -160.0, "mm", "design: room for the 25-slot cassette elevator"),
    ("load lock", "ll_z1", 380.0, "mm", "design"),
    ("load lock", "n_slots", 25, "-", "standard: 25-wafer 300 mm carrier"),
]

MATERIALS = {
    "Al6061-T6": {"rho": 2700.0, "E": 68.9e9, "nu": 0.33, "yield": 240e6, "color": "#b9c2cc",
                  "source": "datasheet: ASM/MatWeb Al 6061-T6, rho 2.70 g/cm^3, E 68.9 GPa (Aluminum Association typical); yield 240 MPa minimum T6"},
    "Alumina-99.5": {"rho": 3900.0, "E": 370e9, "nu": 0.22, "flex": 379e6, "color": "#f2efe6",
                     "source": "datasheet: CoorsTek AD-995, rho 3.90 g/cm^3 (ASTM C20), E 370 GPa (ASTM C848), nu 0.22, flexural 379 MPa (ASTM F417)"},
    "Silicon": {"rho": 2329.0, "E": 130e9, "nu": 0.28, "color": "#6b7a99",
                "source": "open data: Ioffe NSM Si, rho 2.329 g/cm^3; E 130 GPa <100> (Hopcroft et al. 2010)"},
    "SS304": {"rho": 8000.0, "E": 193e9, "nu": 0.29, "color": "#9aa0a6", "source": "datasheet: AK Steel 304, rho 8.00 g/cm^3, E 193 GPa"},
}

PART_MATERIAL = {
    "transfer_chamber": "Al6061-T6", "slit_valve": "Al6061-T6", "pm_body": "Al6061-T6", "pm_chuck": "Al6061-T6",
    "pm_pins": "SS304", "ll_body": "Al6061-T6", "ll_cassette": "Al6061-T6", "drive": "Al6061-T6", "hub": "Al6061-T6",
    "upper_arm": "Al6061-T6", "forearm": "Al6061-T6", "wrist": "Al6061-T6", "blade": "Alumina-99.5", "pads": "Alumina-99.5",
    "wafer": "Silicon",
}

D = {k: v for (_, k, v, _, _) in ROWS}


def stations():
    return [dict(s, angle=math.radians(s["angle_deg"])) for s in PARAMS["stations"]]


def ik_wrist(r_wafer, phi, elbow=+1):
    """Joint angles for a wafer centre at radius r_wafer and direction phi, with the wrist d_w behind it.

    Wrist radius r_w = r_wafer - d_w. Returns (theta1, theta2) in rad; theta2 = elbow * acos(...).
    """
    L1, L2, dw = D["L1"], D["L2"], D["d_w"]
    rw = r_wafer - dw
    c2 = (rw * rw - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    c2 = max(-1.0, min(1.0, c2))
    t2 = -elbow * math.acos(c2)
    t1 = phi - math.atan2(L2 * math.sin(t2), L1 + L2 * math.cos(t2))
    return t1, t2


def l_derivation():
    """Why L1 = L2 = 300 mm: wrist radius must span r_ret - d_w ... r_st - d_w with the elbow angle between
    40 and 172 deg (away from the stretched and the folded singularity)."""
    rmin, rmax = D["r_ret"] - D["d_w"], D["r_st"] - D["d_w"]
    L = D["L1"]
    return {"r_w_min": rmin, "r_w_max": rmax, "theta2_stretched_deg": math.degrees(2 * math.acos(rmax / (2 * L))),
            "theta2_folded_deg": math.degrees(2 * math.acos(rmin / (2 * L)))}


def table_rows():
    return [{"group": g, "key": k, "value": v, "unit": u, "source": s} for (g, k, v, u, s) in ROWS]
