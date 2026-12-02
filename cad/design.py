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
    ("wafer", "notch_depth", 1.0, "mm", "standard: SEMI M1 notch depth 1.00 +0.25/-0.00 mm (secondary source; SEMI MF1152 test method)"),
    ("wafer", "notch_angle", 90.0, "deg", "standard: SEMI M1 notch opening 90 +5/-1 deg (secondary source); V form, bottom radius not modelled"),
    ("wafer", "slot_pitch", 10.0, "mm", "standard: SEMI 300 mm carrier slot pitch 10 mm (FOUP, SEMI E1.9 / E47.1)"),
    # -- transfer plane and robot -----------------------------------------------------------------------------
    ("robot", "z_tp", 110.0, "mm", "design: transfer plane (wafer underside on the pads) above the TC floor"),
    ("robot", "L1", 300.0, "mm", "derived: 2L cos(55.9 deg / 2) = 530 mm wrist reach at r_st; see l_derivation"),
    ("robot", "L2", 300.0, "mm", "design: equal links so the slaved wrist keeps the blade radial"),
    ("robot", "d_w", 190.0, "mm", "design: wrist 40 mm behind the wafer edge, so the forearm end (R32) stays 8 mm outside the wafers below in a 10 mm pitch cassette"),
    ("robot", "r_ret", 200.0, "mm", "design: retracted wafer centre radius (params.json)"),
    ("robot", "r_st", 680.0, "mm", "design: station radius, cf. Rorze RR493L180 transfer distance 635 mm"),
    ("robot", "hub_d", 180.0, "mm", "design: stationary drive cap inside the chamber, bolted to the floor (6 x M6)"),
    ("robot", "hub_h", 38.0, "mm", "design: leaves 2 mm under the shoulder flange of the theta-1 shaft (z 40-48)"),
    ("robot", "drive_d", 260.0, "mm", "design: drive housing flange under the TC floor (8 x M8 on PCD 236)"),
    ("robot", "drive_h", 300.0, "mm", "design: coaxial theta-1 / theta-2 drive below the floor"),
    ("robot", "shaft1_d", 60.0, "mm", "design: theta-1 hollow shaft (bore 44), flange 80 x 8 bolted to the upper arm, 6 x M4"),
    ("robot", "shaft2_d", 30.0, "mm", "design: theta-2 shaft, carries the shoulder pulley P1; runs in bearing B1 (61806)"),
    ("robot", "ua_w", 90.0, "mm", "design: upper-arm housing width at the shoulder (R45); tapers to 74 at the elbow"),
    ("robot", "ua_w1", 74.0, "mm", "design: upper-arm width at the elbow (R37): bearing boss 56 + walls"),
    ("robot", "ua_h", 30.0, "mm", "design: upper-arm height, tray 27 + cover 3"),
    ("robot", "ua_t", 4.0, "mm", "design: wall and floor thickness of the machined Al housing"),
    ("robot", "ua_z0", 48.0, "mm", "design: on the theta-1 shaft flange (z 40-48)"),
    ("robot", "fa_w", 70.0, "mm", "design: forearm width at the elbow (R35)"),
    ("robot", "fa_w1", 64.0, "mm", "design: forearm width at the wrist (R32): pulley P4 57 + walls 3"),
    ("robot", "fa_h", 20.0, "mm", "design: forearm height (tray 17 + cover 3); leaves 5.5 mm for the wrist flange under the blade"),
    ("robot", "fa_t", 3.0, "mm", "design: forearm wall, floor and cover thickness"),
    ("robot", "fa_z0", 81.0, "mm", "derived: slit bottom 78 + 3 mm clearance"),
    ("robot", "wr_d", 56.0, "mm", "design: wrist flange diameter; blade clamped on it with 4 x M3 and located by 2 dowels"),
    ("robot", "wr_t", 5.0, "mm", "derived: blade underside 106.5 - forearm top 101 - 0.5 mm gap; M3 thread engagement 4.5 mm"),
    ("robot", "pulley_p1", 50.0, "mm", "design: shoulder and elbow pulleys P1, P2, ratio 1:1, steel band 6 x 0.2 mm"),
    ("robot", "pulley_p3", 28.0, "mm", "design: elbow pulley P3 fixed to the upper arm; P3:P4 = 1:2 keeps the blade radial"),
    ("robot", "pulley_p4", 56.0, "mm", "derived: 2 x P3, wrist turns -theta2/2 relative to the forearm"),
    ("robot", "band_t", 0.2, "mm", "design: stainless steel band thickness (no lubricant in vacuum)"),
    ("robot", "z_stroke", 10.0, "mm", "design: handoff Z stroke (params.json)"),
    # -- standard parts -------------------------------------------------------------------------------------------
    ("standard parts", "brg_61806", "30 x 42 x 7", "mm", "standard: ISO 15 thin-section deep groove ball bearing 61806 (SKF/RS data), B1, B2a, B2b"),
    ("standard parts", "brg_61804", "20 x 32 x 7", "mm", "standard: ISO 15 bearing 61804 (Timken/Motion data), wrist B3a, B3b"),
    ("standard parts", "shcs_head", "M3 5.5x3, M4 7x4, M5 8.5x5, M6 10x6, M8 13x8", "mm", "standard: ISO 4762 head dk x k (max), hex key 2.5/3/4/5/6"),
    ("standard parts", "csk_m4", "8.96 x 2.48, 90 deg", "mm", "standard: ISO 10642 M4 countersunk head dk x k (supplier data); cover screws"),
    ("standard parts", "clearance", "M3 3.4, M4 4.5, M5 5.5, M6 6.6, M8 9", "mm", "standard: ISO 273 medium series (H13)"),
    ("standard parts", "counterbore", "dk + 1 x k + 0.4", "mm", "design rule; gives 6.5 for M3 as in supplier tables"),
    ("standard parts", "tap_drill", "d - P: M3 2.5, M4 3.3, M5 4.2, M6 5.0, M8 6.8", "mm", "standard: ISO 261 coarse pitch, tap drill = d - P"),
    ("standard parts", "dowel", "3 x 8", "mm", "standard: ISO 8734 dowel pin, locates the blade on the wrist flange"),
    ("standard parts", "oring_cs", 5.33, "mm", "standard: ISO 3601 / AS568 cross-section; groove 7.2 x 4.0 = 25 % squeeze (design)"),
    ("standard parts", "kf_od", "KF16 30, KF25 40, KF40 55", "mm", "vendor: ISO-KF (ISO 2861) flange outer diameters (Ideal Vacuum, MKS charts)"),
    ("standard parts", "isok_od", "DN100 130, DN160 180", "mm", "vendor: ISO-K (ISO 1609) flange outer diameters, INFICON welding flange data"),
    # -- end effector -------------------------------------------------------------------------------------------
    ("end effector", "bl_t", 2.5, "mm", "design: alumina blade 2.5 mm; vendor range 1.5-4.0 mm (search extract)"),
    ("end effector", "bl_w", 256.0, "mm", "design: overall width, tines outside the lift pins"),
    ("end effector", "bl_gap", 194.0, "mm", "design: gap between tines, clears lift pins at y = +/-69 mm"),
    ("end effector", "bl_x0", -225.0, "mm", "design: palm back edge, from the wafer centre (35 mm behind the wrist axis)"),
    ("end effector", "bl_x1", -95.0, "mm", "design: palm front edge (start of the tines)"),
    ("end effector", "bl_xt", 90.0, "mm", "design: tine tips, from the wafer centre"),
    ("end effector", "bl_r_out", 6.0, "mm", "design: outer corner radius"),
    ("end effector", "bl_r_in", 10.0, "mm", "design: tine root radius, lowers the stress concentration at the root"),
    ("end effector", "bl_chamfer", 0.2, "mm", "design: edge chamfer 0.2 x 45 deg on the ground ceramic"),
    ("end effector", "pad_d", 8.0, "mm", "design: contact pad diameter"),
    ("end effector", "pad_h", 1.0, "mm", "design: pad height above the blade, pad 1.5 mm in a 0.5 mm pocket"),
    ("end effector", "r_pad", 130.0, "mm", "design: pads on a 130 mm circle (params.json r_pad), angles 180, +/-60 deg"),
    ("end effector", "clamp", "48 x 56 x 3", "mm", "design: SS304 clamp bar over the wrist flange, 16 mm behind the wafer edge, 4 x ISO 4762 M3x10"),
    # -- transfer chamber and valves ---------------------------------------------------------------------------
    ("transfer chamber", "tc_apothem", 380.0, "mm", "derived: swing envelope 350 mm (wafer edge at r_ret + R) + 30 mm"),
    ("transfer chamber", "tc_wall", 30.0, "mm", "design: Al 6061-T6 wall"),
    ("transfer chamber", "tc_h", 200.0, "mm", "design: inner height"),
    ("transfer chamber", "tc_floor", 30.0, "mm", "design"),
    ("transfer chamber", "tc_lid", 30.0, "mm", "design: lid plate, O-ring sealed, viewport 120 x 10 sight glass"),
    ("transfer chamber", "tc_r_in", 25.0, "mm", "design: pocket corner radius (end-mill radius)"),
    ("transfer chamber", "tc_r_out", 20.0, "mm", "design: outer vertical edge radius"),
    ("transfer chamber", "slit_w", 336.0, "mm", "datasheet: SMC XGTP 300 mm slit valve, opening 50 x 336 mm"),
    ("transfer chamber", "slit_h", 50.0, "mm", "datasheet: SMC XGTP 300 mm slit valve, opening 50 x 336 mm"),
    ("transfer chamber", "slit_z0", 78.0, "mm", "derived: z_tp - 32 mm, wafer + 10 mm Z stroke clears the top by 7 mm"),
    ("transfer chamber", "valve_t", 50.0, "mm", "design: valve housing depth"),
    ("transfer chamber", "valve_w", 460.0, "mm", "design: valve housing width"),
    ("transfer chamber", "valve_h", 110.0, "mm", "design: valve housing height"),
    ("transfer chamber", "pump_port", "ISO-K DN100", "-", "design: TC roughing/turbo port under the floor at r = 250 mm"),
    # -- process module -----------------------------------------------------------------------------------------
    ("process module", "pm_d", 400.0, "mm", "design: chamber bore, 50 mm around the wafer"),
    ("process module", "pm_w", 520.0, "mm", "derived: bore + 2 x 60 mm wall (outer diameter of the chamber)"),
    ("process module", "pm_z0", -60.0, "mm", "design"),
    ("process module", "pm_z1", 320.0, "mm", "design: body top; lid 30 mm above"),
    ("process module", "chuck_d", 298.0, "mm", "design: electrostatic chuck 1 mm inside the wafer edge"),
    ("process module", "chuck_z1", 70.0, "mm", "design: below the lowest blade position (106.5 - 10 mm)"),
    ("process module", "ring_d", "302 / 340", "mm", "design: edge ring around the chuck, top at z = 68"),
    ("process module", "pin_d", 4.0, "mm", "design: lift pin, spherical tip R2"),
    ("process module", "pin_r", 80.0, "mm", "design: 3 pins on 80 mm circle at 0, +/-120 deg, inside the tine gap"),
    ("process module", "pin_z1", 115.0, "mm", "design: pin tips hold the wafer 5 mm above the transfer plane"),
    ("process module", "pm_pump", "ISO-K DN100", "-", "design: pumping port in the chamber floor"),
    # -- load lock --------------------------------------------------------------------------------------------
    ("load lock", "ll_w", 480.0, "mm", "design"),
    ("load lock", "ll_depth", 440.0, "mm", "design"),
    ("load lock", "ll_z0", -160.0, "mm", "design: room for the 25-slot cassette elevator"),
    ("load lock", "ll_z1", 380.0, "mm", "design: top of the lid"),
    ("load lock", "n_slots", 25, "-", "standard: 25-wafer 300 mm carrier"),
    ("load lock", "ll_handoff", 3.0, "mm", "design: elevator sets the target wafer 3 mm above the pads; the wafer below is 2.7 mm under the blade"),
    ("load lock", "ll_door", "380 x 360", "mm", "design: atmospheric door opening on the outer face, cassette loading"),
]

MATERIALS = {
    "Al6061-T6": {"rho": 2700.0, "E": 68.9e9, "nu": 0.33, "yield": 240e6, "color": "#b9c2cc",
                  "source": "datasheet: ASM/MatWeb Al 6061-T6, rho 2.70 g/cm^3, E 68.9 GPa (Aluminum Association typical); yield 240 MPa minimum T6"},
    "Alumina-99.5": {"rho": 3900.0, "E": 370e9, "nu": 0.22, "flex": 379e6, "color": "#f2efe6",
                     "source": "datasheet: CoorsTek AD-995, rho 3.90 g/cm^3 (ASTM C20), E 370 GPa (ASTM C848), nu 0.22, flexural 379 MPa (ASTM F417)"},
    "Silicon": {"rho": 2329.0, "E": 130e9, "nu": 0.28, "color": "#6b7a99",
                "source": "open data: Ioffe NSM Si, rho 2.329 g/cm^3; E 130 GPa <100> (Hopcroft et al. 2010)"},
    "SS304": {"rho": 8000.0, "E": 193e9, "nu": 0.29, "color": "#9aa0a6", "source": "datasheet: AK Steel 304, rho 8.00 g/cm^3, E 193 GPa"},
    "Steel-52100": {"rho": 7810.0, "E": 210e9, "nu": 0.30, "color": "#6f767d",
                    "source": "datasheet: AISI 52100 bearing steel, rho 7.81 g/cm^3 (ASM); bearings modelled as two rings"},
    "Glass-BF33": {"rho": 2230.0, "E": 64e9, "nu": 0.20, "color": "#a9d4e6",
                   "source": "datasheet: SCHOTT BOROFLOAT 33, rho 2.23 g/cm^3, E 64 GPa (viewport)"},
}

PART_MATERIAL = {
    "transfer_chamber": "Al6061-T6", "slit_valve": "Al6061-T6", "pm_body": "Al6061-T6", "pm_chuck": "Al6061-T6",
    "pm_pins": "SS304", "ll_body": "Al6061-T6", "ll_cassette": "Al6061-T6", "drive": "Al6061-T6", "hub": "Al6061-T6",
    "upper_arm": "Al6061-T6", "forearm": "Al6061-T6", "wrist": "Al6061-T6", "blade": "Alumina-99.5", "pads": "Alumina-99.5",
    "wafer": "Silicon", "ll_wafers": "Silicon",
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
    """Why L1 = L2 = 300 mm: the wrist radius must span r_ret - d_w ... r_st - d_w. At r_st the elbow keeps
    70.5 deg from the stretched singularity; retracted, the arm folds to 178 deg with the wrist 10 mm from the
    shoulder axis (radial motion stays well conditioned there: dr/dtheta2 = -L sin(theta2 / 2))."""
    rmin, rmax = D["r_ret"] - D["d_w"], D["r_st"] - D["d_w"]
    L = D["L1"]
    return {"r_w_min": rmin, "r_w_max": rmax, "theta2_stretched_deg": math.degrees(2 * math.acos(rmax / (2 * L))),
            "theta2_folded_deg": math.degrees(2 * math.acos(rmin / (2 * L)))}


def table_rows():
    return [{"group": g, "key": k, "value": v, "unit": u, "source": s} for (g, k, v, u, s) in ROWS]
