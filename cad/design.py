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
    ("robot", "drive_h", 450.0, "mm", "design: housing flange to bottom plate; holds the Z carriage with both motors stacked, 10 mm stroke + 3 mm overtravel each way"),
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
    # -- drive internals (cad/drive.py) ---------------------------------------------------------------------------
    ("drive", "dr_body_d", 216.0, "mm", "design: housing tube OD, inside the 8 x M8 flange bolts on PCD 236; wall 6"),
    ("drive", "bellows", "VACOM EWB63R-20", "-", "vendor: edge-welded bellows ID 65, OD 90, compressed 76, extended 96, free 86, stroke 20, DN63CF, 12 N/mm (vacom.net art. 300566, search extract)"),
    ("drive", "bel_len", 91.0, "mm", "design: bellows flange-to-flange length at Z low (81 at Z high), inside the 76-96 range"),
    ("drive", "cf63", "OD 114.3, PCD 92.08, 8 x 8.4, t 17.5", "mm", "estimate: common DN63CF / CF 4.5 in flange values; confirm against ISO 3669:2026"),
    ("drive", "seal", "coaxial magnetic-fluid seal", "-", "design: two seals, theta-1 to carriage and theta-2 to theta-1 (concept: US 7,950,672; Cong et al., Chin. J. Mech. Eng. 25(4):706, 2012)"),
    ("drive", "seal_drag", 0.44, "N m", "vendor: running torque of a 50 mm hollow-shaft seal at 100 rpm (Ferrotec HFL-050-MN, search extract); allowance per seal"),
    ("drive", "seal_gap", 0.1, "mm", "design: radial gap of the pole teeth on the shaft"),
    ("drive", "seal_tooth", "0.2 / 0.4 / 0.8", "mm", "design: tooth width / slot width / tooth height of the rectangular pole teeth; tooth = 2 x gap and slot = 4 x gap sealed best in tests of split magnetic-fluid seals (J. Magnetics, Korean Magnetics Society, koreascience.kr JAKO201713842135044); height 2 x slot is our choice"),
    ("drive", "seal_teeth", "8 / 6", "-", "design: teeth per pole piece, outer / inner seal (2 pole pieces per seal: 16 / 12 stages)"),
    ("drive", "mot1", "Kollmorgen KBM-35X01-A", "-", "datasheet: KBM selection guide KM_SG_00073 Rev H p.31-32: stator OD 139.956, rotor ID 65.012, stator 83.74, rotor 51.00 long"),
    ("drive", "mot1_kt", 2.37, "N m/A", "datasheet: KBM-35X01-A Kt (Arms); R 4.13 ohm line-line; Ic 5.41 A, Ip 21.9 A; Tc 12.6, Tp 40.9 N m; Jm 1.52e-3 kg m2; 4.68 kg"),
    ("drive", "mot2", "Kollmorgen KBM-25X01-A", "-", "datasheet: KBM selection guide p.25-26: stator OD 109.965, rotor ID 50.012, stator 62.70, rotor 32.16 long"),
    ("drive", "mot2_kt", 1.66, "N m/A", "datasheet: KBM-25X01-A Kt (Arms); R 8.98 ohm line-line; Ic 3.10 A, Ip 10.9 A; Tc 4.90, Tp 14.4 N m; Jm 2.66e-4 kg m2; 1.79 kg"),
    ("drive", "rotor_od", "89 / 76", "mm", "estimate: rotor OD of KBM-35 / KBM-25 (not in the extracted catalogue tables); stator bore 1 mm larger"),
    ("drive", "enc1", "RLS AksIM-2 MB080 + MRA080 ring, bore 64", "-", "vendor: readhead arc 64.4/85/90, 20 bit, BiSS-C, 4.5-5.5 V, 150 mA max (rls.si MBD01, search extract); ring OD 80 x 2 (third-party cross-reference)"),
    ("drive", "enc2", "RLS AksIM-2 MB049 + MRA049 ring, bore 34", "-", "vendor: readhead arc 34/54/59, 19 bit, BiSS-C (rls.si MBD01, search extract); ring OD 49 x 2 (third-party cross-reference)"),
    ("drive", "brg_th1", "6012 60 x 95 x 18 / 61812 60 x 78 x 10", "mm", "standard: ISO 15 (SKF product pages, search extract); upper and lower theta-1 bearing"),
    ("drive", "brg_th2", "61806 30 x 42 x 7 (x2) / 6006 30 x 55 x 13", "mm", "standard: ISO 15 (SKF, search extract); theta-2 in the theta-1 bore (sleeve 44/42) and in the carriage cap"),
    ("drive", "rail", "HIWIN MGN12H", "-", "datasheet: HIWIN MG catalogue 2025 p.89: rail 12 x 8, block 27 x 45.4, H 13, H1 3, holes 4-M3 on 20 x 20, C 3.72 kN"),
    ("drive", "screw", "HIWIN R12-05K4-FSCDIN", "-", "vendor: nut OD 24, flange OD 40, D2 32, L 33 (hiwin.de, search extract); screw d 12, lead 5"),
    ("drive", "z_motor", "StepperOnline 23HS22-2804D-B200", "-", "vendor: NEMA 23, 1.26 N m, 2.8 A, 0.9 ohm, brake 24 V 2.0 N m (omc-stepperonline.com, search extract); hole square 47.1 (RepRap wiki)"),
    ("drive", "z_motor_len", 96.0, "mm", "estimate: body + brake length of the 23HS22 brake motor (no drawing found); flange 56.4 square"),
    ("drive", "brg_screw", "6000 10 x 26 x 8 (x2)", "mm", "standard: ISO 15; fixed end of the ball screw in the bottom plate, fitted from below, held by the bearing cover"),
    ("drive", "circlip_95", "DIN 472 95 x 3, groove 99.5 x 3.15", "mm", "standard: DIN 472 retaining ring for bores; holds the 6012 (theta-1 locating bearing) downward; groove values to confirm with the ring supplier's table"),
    ("drive", "collar2", "split clamp collar 30 x 45 x 10", "-", "design: closes the theta-2 hub stack against the end clamp (purchased part, size class only)"),
    ("drive", "home_sensor", "Omron EE-SX672", "-", "vendor: slot 5, depth 9, width 13.7, 5-24 V, NPN (omron, search extract); other dims estimate"),
    ("drive", "z_load", 477.0, "N", "derived: 101.3 kPa x bellows mean area (pi/4 x 77.5^2 = 4717 mm2), pushes the carriage up under vacuum"),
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
    ("process module", "pm_neck", 120.0, "mm", "design: weld neck from the chamber floor to the DN100 ISO-K flange (was 80); the flange back face sits 20 mm below the chuck stem end (z = -160), so the pendulum valve (R95 body, 30 mm from the stem axis) and the claw clamps pass under the stem"),
    # -- load lock --------------------------------------------------------------------------------------------
    ("load lock", "ll_w", 480.0, "mm", "design"),
    ("load lock", "ll_depth", 440.0, "mm", "design"),
    ("load lock", "ll_z0", -160.0, "mm", "design: room for the 25-slot cassette elevator"),
    ("load lock", "ll_z1", 380.0, "mm", "design: top of the lid"),
    ("load lock", "n_slots", 25, "-", "standard: 25-wafer 300 mm carrier"),
    ("load lock", "ll_handoff", 3.0, "mm", "design: elevator sets the target wafer 3 mm above the pads; the wafer below is 2.7 mm under the blade"),
    ("load lock", "ll_door", "380 x 360", "mm", "design: atmospheric door opening on the outer face, cassette loading"),
    ("load lock", "ll_view", "120 x 10", "mm", "design: lid viewport over the cassette, same sight glass and clamp ring as the TC lid"),
    # -- chamber details -----------------------------------------------------------------------------------------
    ("process module", "pm_flange", "R272 x 25 / R268 x 20", "mm", "design: lid-seal flange at the top of the shell and base flange at the bottom (welded shell construction)"),
    ("process module", "pm_view", "120 x 10, centre z = 190", "mm", "design: side viewport on a 35 mm spot-faced boss opposite the slit, same sight glass as the TC lid"),
    # -- support frame -------------------------------------------------------------------------------------------
    ("support", "floor_z", -900.0, "mm", "design: fab floor 900 mm under the TC floor; the drive unit reaches 636 mm down, so 264 mm remain for its cable exit and the feet"),
    ("support", "shs", "80 x 80 x 4", "mm", "standard: EN 10219-2 cold-formed square hollow section 80 x 80 x 4, steel S235JRH (EN 10219-1)"),
    ("support", "frame_ap", 340.0, "mm", "design: apothem of the welded pentagonal ring under the TC floor (tube centre); inside the slit-valve actuators (r >= 420), outside the drive flange (R130) and the TC pump flange"),
    ("support", "frame_low", 80.0, "mm", "design: lower ring and cross members 80 mm above the floor, top of the feet"),
    ("support", "foot", "M16, pad 60, h 60", "mm", "design: levelling foot, M16 stud, 60 mm pad, 60 mm from floor to the leg end plate"),
    ("support", "stand_pm", "legs at x = r_st +/- 150, y = -60 / +150", "mm", "design: PM stand legs; the -y pair stands at y = -60 so the pendulum valve under the pump port (gate pocket to y = -324, actuator at y -130 ... -300) passes behind it; clear of the lift rod (was y = +/-150, which the actuator would hit)"),
    ("support", "stand_ll", "legs at x = r0 + 60, r1 - 30; y = +/-180", "mm", "design: load-lock stand legs, clear of the elevator drive and the KF40 port"),
    # -- pumping ---------------------------------------------------------------------------------------------------
    ("pumping", "iso_k_100", "130 / 102", "mm", "standard: ISO 1609 DN100 ISO-K flange, outer diameter 130, bore 102 (Inficon ISO-K welding flange datasheet)"),
    ("pumping", "kf16", 30.0, "mm", "standard: ISO 2861 KF16 flange outer diameter 30"),
    ("pumping", "turbo_d", 140.0, "mm", "estimate: body diameter of a DN100 ISO-K turbopump in the 250-300 l/s class (HiPace 300 type); the vendor drawing could not be read here"),
    ("pumping", "turbo_h", 150.0, "mm", "estimate: body height below the inlet flange, same pump class"),
    ("pumping", "turbo_drive", "120 x 120 x 50", "mm", "estimate: envelope of the mounted drive electronics (TC 110 type) under the body"),
    ("pumping", "turbo_m", 6.2, "kg", "vendor: Pfeiffer HiPace 300 with TC 110, 6.2 kg (product leaflet, figure read from a web search summary, not from the PDF)"),
    # -- process-module pendulum valve (between the chamber port and the turbopump) -----------------------------
    ("pumping", "pm_valve", "VAT 65.3, series 653, DN 100, ISO-F", "-", "vendor: VAT product data sheet 938344ED (17.03.2021): throttling pendulum valve with isolation, for downstream pressure control; Al EN AW-6061 body, stepper motor with servo control, FKM seals; valve seat on the chamber side recommended; example 65340-PAGH has ISO-F DN100 flanges"),
    ("pumping", "pv_ftf", 70.0, "mm", "vendor: VAT dimensional drawing 1280175 rev A (series 653, DN 100): face to face 70 = seat-side plate 14.15 + body 55.85"),
    ("pumping", "pv_body", "95 / 198.6 / 163 / 98, bore 100", "mm", "vendor: VAT drawing 1280175: body edge 95 above and 198.6 below the bore axis (gate pocket side), 163 to the actuator side, 98 to the other side; bore 100"),
    ("pumping", "pv_pocket", "R95 plate, R100 pocket at 98.6", "mm", "estimate: seat plate R95 about the bore and gate pocket arc R100 centred 98.6 from the bore axis (100 + 98.6 = 198.6), outline corners on the actuator side scaled from VAT drawing 1280175"),
    ("pumping", "pv_actuator", "158.2 deep, inner edge R96", "mm", "vendor: VAT drawing 1280175: actuator and controller stand 158.2 off the pump-side face (to the connector), inner edge R96 about the bore, reaching 163 sideways; the outline between is scaled from the drawing (estimate)"),
    ("pumping", "pv_mass", 12.0, "kg", "vendor: VAT product data sheet 938344ED, series 653, DN 100: weight approx. 12 kg"),
    ("pumping", "iso_f_100", "OD 165, PCD 145, 8 x M8", "mm", "vendor: ISO 1609 DN100 ISO-F: OD 165 and M8 (INFICON measurement flange datasheet, 2020-09), bolt circle 145 with 8 holes (Kurt J. Lesker ISO-F blank flanges; Leybold flange catalogue, k = 145); holes on 22.5 + n x 45 deg as on VAT drawing 1280175"),
    ("pumping", "pv_thread", "M8, thread depth 12", "mm", "design: 1.5 d engagement in aluminium (the JIS variant on drawing 1280175 has M10 depth 12)"),
    ("pumping", "pv_joint", "ISO-K to ISO-F, claw clamps", "-", "design: the chamber and pump ISO-K collar flanges are held on the valve's tapped ISO-F faces by claw clamps screwed into the M8 holes; claws and centring rings are not modelled"),
    ("pumping", "pv_orient", "pocket -y, actuator +x", "-", "design: valve seat up (chamber side), gate pocket toward -y of the station frame (away from the chamber axis, between the stand legs), actuator radially outward (+x), its R96 inner edge 26 mm off the turbopump body"),
    # -- fore-vacuum (backing) and load-lock roughing -------------------------------------------------------------
    ("roughing", "bp_pump", "Edwards nXR30i, 30 m^3/h, inlet NW25, outlet NW25, ultimate 0.03 mbar", "-", "vendor: Edwards nXRi dry pump brochure, p. 6 technical data; backs the four turbopumps (3 PM + TC) through one header"),
    ("roughing", "bp_mass", 27.0, "kg", "vendor: Edwards nXRi brochure, p. 6: nXR30i 27 kg"),
    ("roughing", "bp_sizing", "4 x 3.8 = 15.2 <= 30", "m^3/h", "derived: Pfeiffer pairs the HiPace 300 with an MVP 070 diaphragm pump (3.8 m^3/h) in the HiCube 300 Classic, and the HiPace 300 tolerates 15 hPa fore-vacuum (Pfeiffer data, read from a web search summary, not from the PDF); one nXR30i gives 30 m^3/h for the four. The process gas load is not checked: the model has no process recipe"),
    ("roughing", "lp_pump", "Edwards nXR90i, 90 m^3/h, inlet NW40, 1013 mbar continuous inlet", "-", "vendor: Edwards nXRi brochure, p. 6: nXR90i takes atmosphere at the inlet continuously (the nXR120i only 20 mbar), so it can cycle the load locks from 1013 mbar"),
    ("roughing", "lp_mass", 29.0, "kg", "vendor: Edwards nXRi brochure, p. 6: nXR90i 29 kg"),
    ("roughing", "rp_dims", "A 478 / 494, B 443 / 461, C 103 / 107, D 339 / 370; width 217, body 268, inlet face 301, feet 150 apart", "mm", "vendor: Edwards nXRi brochure, p. 6 dimension drawing, nXR30/40i / nXR60/90/120i: A overall length, B body length, C front face to inlet axis, D foot pitch; inlet centred across the width"),
    ("roughing", "rp_detail", "feet 40 x 40 x 15, front feet 45 behind the front face; connector 16 x 60 x 60 at 137..197; rear fittings to A, 80 x 160", "mm", "estimate: scaled from the brochure drawing; the front connector and the rear exhaust fittings fill the A - B length"),
    ("roughing", "ll_pumpdown", "22.6 (LL-B), 22.1 (LL-A) to 1 hPa; 21.8 at the pump inlet", "s", "derived: t = V/S ln(p0/p) + V/k (1/p - 1/p0), V = 78.6 L (cavity less nothing), S = 25 L/s, p0 = 1013 hPa; viscous line conductance C = k p, k = 135 d^4 / l (air, d = 3.48 cm): LL-B l = 200 cm, k = 99 L/(s hPa); LL-A l = 91 cm, k = 218. The throughput model takes 16 s (US 7,059,817 B2, wafer_sim params t_pump): that needs about 1.4 x this pump speed; reported here, the simulator value is not changed"),
    ("roughing", "llr_valve", "Pfeiffer ESV-S04100 DN40 ISO-KF angle valve: A 65, B 150, C 38, D 76, 1.2 kg", "-", "vendor: Pfeiffer datasheet ESV-S04100 (manual, 304, FKM). The tool needs the pneumatic variant ESVP-S04100; its A is also 65 (Pfeiffer shop listing); its actuator is taken inside the manual valve's B + C, D envelope (estimate)"),
    ("roughing", "llr_valve_mass", 1.2, "kg", "vendor: Pfeiffer datasheet ESV-S04100, 1.2 kg (manual valve; the pneumatic one is taken as the same, estimate)"),
    ("roughing", "llr_valve_outline", "flange 8, neck R19.05 to 40, housing R27.5 to 121, bonnet R38 to 150, actuator R38 to 188", "mm", "estimate: depths below the axial flange face scaled from the Pfeiffer drawing; side port R19.05 neck, flange face at A = 65"),
    ("roughing", "ll_port_dx", 100.0, "mm", "design: the load-lock KF40 roughing port sits at x_s = r_st + 100, y_s = 140 (was r_st + 120); the D 76 angle valve hung under it then clears the outer stand leg by 12 mm (at r_st + 120 it went 8 mm into the leg)"),
    ("roughing", "tube", "DN16 19.05 x 1.65, DN25 25.4 x 1.65, DN40 38.1 x 1.65", "mm", "vendor: MKS ISO-KF weld stubs: tube OD 0.75 / 1.0 / 1.5 in, wall 0.065 in, 304L"),
    ("roughing", "kf_collar", "KF16 R15 x 6, KF25 R20 x 8, KF40 R27.5 x 8", "mm", "standard / estimate: ISO 2861 flange outer diameters 30 / 40 / 55 (kf_od); collar thickness as drawn on the turbopump outlet and the load-lock port (estimate); clamps and centring rings are not modelled, mating faces touch"),
    ("roughing", "fv_bend", "2 x OD: R38.1 / R50.8 / R76.2", "mm", "design: bend centreline radius of the rigid welded 304L runs. INFICON MF flexible hose needs R60 / R115 / R149 for one bend (datasheet, DN16 / 25 / 40); a DN25 hose bend would not fit between the turbopump electronics (z -474) and the backing pump inlet (z -599), so the runs are rigid tube"),
    ("roughing", "fv_z", -525.0, "mm", "design: header axis height; 38 mm under the PM turbopump drive electronics (z -474), 94 mm over the backing pump body (z -632); its R50.8 bend down into the pump inlet leaves 15 mm of straight above the KF25 collar"),
    ("roughing", "fv_header", "x_s = r_st under PM1, PM2, PM3; corners on the gap bisectors at r = r_st / cos 36 = 840.5; capped 25 beyond the PM1 tee", "mm", "design: the header runs tangentially under each process module, 97 mm clear of the stand legs on both sides (legs at x_s = r_st +/- 150), and turns on the gap bisectors (126, 54 and 342 deg), outside the TC frame legs (r 420)"),
    ("roughing", "fv_branch", "KF16 at the outlet face (y_s -236), bend R38.1, tee at y_s -290, header stub face z -485", "mm", "design: each PM turbopump outlet drops straight onto a KF16 stub on the header; 30 mm beside the pendulum valve actuator (x_s >= 720), 95 mm from the drive electronics"),
    ("roughing", "fv_tc_tee", -420.0, "mm", "design: the TC turbopump branch enters the header 420 mm along -y_s under PM3 (global 776.5, -189.3); the TC pump outlet is turned 4.5 deg toward it so the branch runs straight at z -254, 26 mm past the TC frame leg at 342 deg and 35 mm past the LL-B stand"),
    ("roughing", "bp_front", 252.0, "deg", "design: backing pump in the gap at 342 deg, long axis tangential, inlet under the header corner (r 840.5), front (control panel) toward 252 deg, the tool's front; body r 732..949; 40 mm from the PM3 stand, 330+ from LL-B"),
    ("roughing", "lp_front", 198.0, "deg", "design: load-lock pump in the gap at 198 deg, long axis radial, front (control panel) outward; inlet at r 964 under the line corner; rear fittings at r 593, outside the LL-A and PM1 stand frames (r >= 558 and 507 there)"),
    ("roughing", "llr_z", -470.0, "mm", "design: roughing line axis height under the load locks; 35 mm under the angle valve actuators (z -416), 31 mm beside the elevator box (x_s 630..730, down to z -500); the drop at y_s = -15 passes 22 mm from the elevator bellows housing (R60); the R76.2 bend down into the pump inlet leaves 53 mm of straight"),
    ("roughing", "llr_front_y", -850.0, "mm", "design: the roughing line crosses the front gap (270 deg) at y = -850, 39 mm behind the line through the LL door corners (y = -889)"),
    ("roughing", "llr_line", "KF40 at the LL-B valve side port, x_s = r_st + 100 under LL-B, across the front at y = -850, x_s = r_st + 100 under LL-A, down into the pump", "mm", "design: both angle valves face the same way (side port -y_s), the LL-B line passes under LL-A and takes the LL-A branch on a KF40 stub (face z -430); y = -850 keeps the line behind the line through the LL door corners (y = -889), clear for the EFEM (not yet modelled)"),
    # pressure gauges on the free ISO-KF ports (HANDOFF item 3); envelopes with the catalogue mass, cables not modelled
    ("gauges", "g_fr", "Pfeiffer PKR 361 FullRange (Pirani / cold cathode), DN 25 ISO-KF, PT T03 140 010: body 44 x 44, 79 high, flange face to body 15", "mm", "vendor: Pfeiffer ActiveLine PKR / IKR 36x brochure, dimension drawing (DN 25 ISO-KF); PKR 361 datasheet: 1e-8 ... 1000 hPa, weight < 280 g"),
    ("gauges", "g_fr_mass", 0.28, "kg", "vendor: PKR 361 datasheet, weight < 280 g (upper bound used)"),
    ("gauges", "g_fr_detail", "neck R14.5, KF25 collar R20 x 8, body corners R4", "mm", "estimate: neck and corner radius scaled from the brochure drawing (body 44 wide); collar as kf_collar"),
    ("gauges", "g_cdg", "INFICON SKY CDG045D, DN 16 ISO-KF, 45 degC controlled: body D82 x 110.4, flange face to body 31.5, connector 3.8 above the body", "mm", "vendor: INFICON datasheet SKY CDG045D (tiba34e1-g, 2024), dimension drawing; full scale 0.1 ... 1000 Torr, the envelope is the same for every range"),
    ("gauges", "g_cdg_mass", 0.87, "kg", "vendor / estimate: CDG045D datasheet, weight 870 ... 942 g over the flange and interface variants; the lowest value is taken for DN 16 ISO-KF with the 15-pin interface"),
    ("gauges", "g_cdg_detail", "neck R6.35, KF16 collar R15 x 6, D-sub block 40 x 13 x 3.8", "mm", "estimate: neck as the 1/2 in tube variant drawn on the datasheet; connector block scaled from the top view (body D82); collar as kf_collar"),
    ("gauges", "g_red", "ISO-KF conical reducer DN 40 / DN 16, 304, 40 face to face, bore 16", "mm", "vendor: MKS 100313712 (length 40, inner diameter 16) and INFICON 211-282 (length 40, 304 / 1.4301, ISO 2861/1, DIN 28403)"),
    ("gauges", "g_red_outline", "KF40 collar R27.5 x 8, cone R24 to R10 over 26, KF16 collar R15 x 6", "mm", "estimate: outline between the two collars; collars as kf_collar"),
    ("gauges", "g_ll", "MKS 901P MicroPirani / piezo load-lock transducer, NW16 KF, RS232 / RS485 / analog: body D40.8 x 30.8, 36.2 with the D-sub, 49.1 from the flange face; neck D20, flange D30", "mm", "vendor: MKS datasheet 901P_01/20, dimensional drawing; 1e-5 ... 1500 Torr absolute, -760 ... +760 Torr differential (atmosphere switch), 3 set-point relays"),
    ("gauges", "g_ll_mass", 0.17, "kg", "vendor: MKS 901P datasheet, weight with KF16 flange 170 g"),
    ("gauges", "g_ll_detail", "KF16 collar R15 x 6, D-sub block 30.7 x 11.3 x 5.4", "mm", "estimate: connector block scaled from the 901P drawing (body D40.8); collar as kf_collar"),
    ("gauges", "g_tc", "PKR 361 on the TC lid KF25 port (r 250, 198 deg); CDG045D on the TC lid KF16 port (r 250, 270 deg)", "-", "design: the full-range gauge reads the TC base pressure and the crossover for the turbopump; the capacitance gauge reads the TC pressure gas-independently, to match it to the process module before a slit valve opens"),
    ("gauges", "g_pm", "CDG045D on the PM KF40 side port (+y_s, z 150) through the DN 40 / DN 16 reducer, axis along +y_s", "-", "design: process pressure for the VAT 653 controller (downstream pressure control, pm_valve); the PM has no second port, so no high-vacuum gauge on the PM"),
    ("gauges", "ll_gauge_port", "KF16 port on the load-lock +y_s side wall at x_s = 780, z = 250: bore 14, stub 18 x 2 x 40, collar R15 x 6 (Al, welded as the TC lid stubs)", "mm", "design: the load lock had no free port; its pump-down and vent need an absolute reading and an atmosphere switch (MKS 901P). On the side wall the gauge stays put when the lid opens. The axis at x_s 780 is 89 mm short of the door opening (x_s 869) and z 250 is inside the cavity (z -130 ... 350); the gauge is 97 mm under the lid and 122 mm from the door (checks.json, gauge_clearance_mm)"),
    # lid lifting: hoist points on the transfer-chamber and process-module lids
    ("lifting", "lift_lc", 23.0, "kg", "standard: revised NIOSH lifting equation (Waters et al. 1993, Ergonomics 36(7); NIOSH Pub. 94-110): load constant LC 23 kg, horizontal multiplier HM = 25 / H (H in cm, 25 ... 63). A lid held at its sides has its centre of mass at least its half width in front of the body, so H >= half width and RWL <= 23 x 25 / H: TC lid (apothem 410) 14.0 kg, PM lid (R 280) 20.5 kg, both under the lid masses (checks.json, lid_lifting); the lids get hoist points"),
    ("lifting", "eye_bolt", "DIN 580 - M8 - A4: thread d1 M8 x l 13, collar d2 20 x e 6, ring d3 36 / d4 20 (section k 8), h 36 from the contact face to the ring top, neck m 10", "mm", "vendor: ELESA+Ganter datasheet DIN 580 Lifting Eye Bolts (3/2025), p. 2 table DIN 580-A4; the drawing on p. 1 defines the symbols; A4 stainless for the clean room"),
    ("lifting", "eye_mass", 0.082, "kg", "vendor: same table, 82 g (A4)"),
    ("lifting", "eye_F1", 1400.0, "N", "vendor: same table, F1 max, pull along the bolt axis"),
    ("lifting", "eye_F3", 700.0, "N", "vendor: same table, F3 max: pull 45 ... 60 deg from the axis in the ring plane, or up to 45 deg across it; the check takes F3, so the ring orientation after screwing in does not matter; a pull at 90 deg is not allowed"),
    ("lifting", "eye_tap", 16.0, "mm", "design: blind M8-6H tapped hole, full thread 16 = l 13 + 3 mm run-out, so the collar seats on the lid face (datasheet: fully screwed in, faces in contact); tap drill 6.8, the 30 mm lid keeps a 14 mm floor"),
    ("lifting", "eye_strip", 30.3, "kN", "derived: the datasheet asks for a counter-thread as strong as the bolt; the lids are Al 6061-T6. Stripping area of the M8-6H internal thread over l 13 (FED-STD-H28/2B): A = pi n L d_s,min [1/(2n) + 0.57735 (d_s,min - E_n,max)], n 0.8 /mm, d_s,min 7.760 (6g), E_n,max 7.348 (6H, ISO 965-2) = 219 mm^2; at the shear yield 0.577 x 240 MPa (MATERIALS) = 138 MPa the thread strips at 30.3 kN, 21.6 x F1"),
    ("lifting", "lift_beta", 45.0, "deg", "design: 3-leg sling, leg angle at most 45 deg from the vertical (the DIN 580 F2 / F3 cases); leg tension <= sqrt(2) x the vertical share from statics about the lid centre of mass (checks.json, lid_lifting)"),
    ("lifting", "tc_eye", "3 x DIN 580 - M8 - A4 on the TC lid at r 300, 6 / 126 / 246 deg, ring plane radial", "-", "design: 120 deg spacing puts the lid centre of mass inside the triangle, so all three legs carry; the corners at 54, 198 and 270 deg hold the viewport and the gauges, and the sling legs pass these by the gaps in checks.json (lid_lifting)"),
    ("lifting", "tc_eye_r", 300.0, "mm", "design: see tc_eye; 103 mm inside the pentagon flats (apothem 410) and clear of the viewport ring (R 85 at r 230, 54 deg)"),
    ("lifting", "pm_eye", "3 x DIN 580 - M8 - A4 per PM lid at r 220 about the chamber axis, 90 / 210 / 330 deg in the station frame, ring plane radial", "-", "design: over the chamber wall (R 200 ... 260), outside the showerhead (R 185) and the gas space above it, so a tapped hole cannot reach the gas path; the 120 deg gap about +x_s is left for the gas line to the central inlet; the showerhead hangs from the lid and is lifted with it"),
    ("lifting", "pm_eye_r", 220.0, "mm", "design: see pm_eye"),
    ("gas", "pm_inlet", "KF16 stub at the lid centre, collar face z = 396 (lid top + 46): bore 14, stub 18 x 2 x 40, collar R15 x 6", "mm", "design: process gas enters above the showerhead on the chamber axis; the stub is the lid's own (Al, welded as the TC lid stubs)"),
    ("gas", "gas_adpt", "INFICON adaptor DN 16 ISO-KF / 1/4 in VCR male nut, 211-362; flange 304, nut 316L", "-", "vendor: INFICON data sheet 'ISO-KF / VCR adaptor' (2018-08), specifications table, column DN 16 ISO-KF / 1/4 in VCR"),
    ("gas", "gas_adpt_A", 35.8, "mm", "vendor: same sheet, dimension A, KF flange face to the VCR seal face"),
    ("gas", "gas_tube", "6.35 x 0.89 (1/4 in x 0.035 in), 316L", "mm", "vendor: Swagelok VCR catalogue MS-01-24, glands for automatic tube butt weld: 1/4 in tube OD, 0.035 in wall (316L-4-VCR-3AS); bore 4.57"),
    ("gas", "gas_od", 6.35, "mm", "vendor: see gas_tube"),
    ("gas", "gas_wall", 0.89, "mm", "vendor: see gas_tube (0.035 in)"),
    ("gas", "gas_nut_f", "Swagelok SS-4-VCR-1 female nut: length 20.6, hex 19.05 (3/4 in)", "mm", "vendor: Swagelok MS-01-24, nuts table, 1/4 in VCR: A 0.81 in (20.6), F 3/4 in"),
    ("gas", "gas_nut_m", "male nut 1/4 in VCR (Swagelok SS-4-VCR-4): length 18.0, hex 15.88 (5/8 in), thread 9/16-18", "mm", "vendor: Swagelok MS-01-24, nuts table, 1/4 in VCR: A 0.71 in (18.0), F 5/8 in; the adaptor's own nut is drawn with these sizes; thread size from the same catalogue (9/16-18 for 1/4 in VCR)"),
    ("gas", "gas_bend", 19.05, "mm", "vendor: Swagelok hand tube bender MS-HTB-4, 1/4 in tube OD, 3/4 in bend radius (product page); the 9/16 in bender MS-HTB-4T would also do"),
    ("gas", "gas_z", 480.0, "mm", "design: height of the horizontal runs. 48 mm of tube above the VCR seal face (z 431.8): 10.3 inside the female nut, 19 straight, then the R19.05 bend; 94 mm over the PM eye bolts (top z 386), so a run may cross a lid in any direction"),
    ("gas", "gas_span", 914.0, "mm", "vendor: Swagelok tubing support guidance, quoting the Manufacturers Standardization Society spacing: 3 ft between clamps for 3/16 to 3/8 in OD tube; longest free run and the clamps it needs are in checks.json (gas_lines); the clamps are not modelled"),
    ("gas", "gas_box", "620 x 300 x 500 enclosure, 2 mm 304 sheet", "mm", "estimate: envelope for 12 gas sticks (4 per process module; the project defines no process, so the count is an assumption) at 45 mm pitch = 540 + walls and a 372 mm vertical stick (shut-off valve, MFC, shut-off valve at 124 mm each over the VCR faces, MKS GE50A outline drawing 1042297 rev C sheet 1: 4.88 in over 4VCR, 139.3 high, 36.8 wide). Sticks, exhaust collar and door not modelled; the mass is the empty shell"),
    ("gas", "gas_box_w", 620.0, "mm", "estimate: see gas_box"),
    ("gas", "gas_box_d", 300.0, "mm", "estimate: see gas_box"),
    ("gas", "gas_box_h", 500.0, "mm", "estimate: see gas_box"),
    ("gas", "gas_box_t", 2.0, "mm", "estimate: sheet thickness of the enclosure"),
    ("gas", "gas_box_x", 1000.0, "mm", "design: front face of the box in the PM2 station frame (x_s 1000 ... 1300); 25 mm behind the plane of the PM2 viewport ring"),
    ("gas", "gas_box_y", 200.0, "mm", "design: near side of the box in the PM2 station frame (y_s 200 ... 820, towards PM1); the box stands beside the PM2 viewport sight line, 140 mm clear of the edge of the viewport ring (ring radius 60)"),
    ("gas", "gas_box_z", -100.0, "mm", "design: box floor height; the top at z = 400 stays 80 mm under the gas runs at z = 480, which drop into the box through its top, and the sticks sit at standing working height over the floor at z = -900"),
    ("gas", "gas_stand", "legs at x_s = 1050 / 1250, y_s = 250 / 770 beside PM2, tops at z = -100", "mm", "design: four-leg stand as the module stands (SHS 80 x 80 x 4, foot M16); legs 50 mm inside the box corners"),
    ("gas", "gas_in", "3 top holes D10 at x_s = 1100, y_s = 500 / 400 / 300 (PM1 / PM2 / PM3), tube ends 30 mm inside", "mm", "design: one process line per module; the VCR joint to the stick is inside the box (not modelled). 100 mm pitch leaves room for the female nuts (hex 19.05) and a wrench; this order keeps the three runs from crossing"),
    ("efem", "efem_lp", "TDK TAS300 Type-E4 FOUP load port: width 472, 493 in front of the BOLTS plane, 99 behind it, height 1386, horizontal datum plane 900 above the floor, BOLTS opening 416 x 1189 from 106 above the floor", "mm", "vendor: TDK TAS300 Type-E4 leaflet (July 2018), external view drawing. Drawn as an envelope: mounting plate, dock table, pedestal and door opener box; the inner split of the envelope and its sheet thicknesses are estimates, and the leaflet gives no mass, so the mass in mass_properties.json is that of the drawn sheet envelope"),
    ("efem", "efem_lp_w", 472.0, "mm", "vendor: see efem_lp"),
    ("efem", "efem_lp_d", 493.0, "mm", "vendor: see efem_lp"),
    ("efem", "efem_lp_h", 1386.0, "mm", "vendor: see efem_lp"),
    ("efem", "efem_lp_back", 99.0, "mm", "vendor: see efem_lp (door opener behind the BOLTS plane)"),
    ("efem", "efem_hdp", 900.0, "mm", "vendor: TDK TAS300 Type-E4 drawing, horizontal datum plane 900 above the floor (the SEMI E15.1 load height; the standard itself is not open and was not read). With floor_z = -900 the dock table is at z = 0"),
    ("efem", "efem_bolts_w", 416.0, "mm", "vendor: see efem_lp (BOLTS opening width)"),
    ("efem", "efem_bolts_h", 1189.0, "mm", "vendor: see efem_lp (BOLTS opening height)"),
    ("efem", "efem_bolts_z0", 106.0, "mm", "vendor: see efem_lp (BOLTS opening lower edge above the floor)"),
    ("efem", "efem_lp_n", 3, "-", "design: three load ports (two lots in process and one buffer); the project sets no throughput target for the front end"),
    ("efem", "efem_lp_pitch", 505.0, "mm", "estimate: 505 mm between load ports, the width per load port unit quoted in US 7,100,340 for the SEMI E15.1 / E63 interface (read from a search summary of the patent; the SEMI standards are not open and were not read). 33 mm between the 472 mm units"),
    ("efem", "efem_foup", "Entegris A300 FOUP, 25 wafers at 10 mm: width 426, depth 355, height 338; 5.4 kg empty, 8.2 kg with wafers", "mm", "vendor: Entegris A300 FOUPs data sheet 1220-7309ENT-0621, specifications table. Drawn as a box; wafers inside not modelled"),
    ("efem", "efem_foup_w", 426.0, "mm", "vendor: see efem_foup"),
    ("efem", "efem_foup_d", 355.0, "mm", "vendor: see efem_foup"),
    ("efem", "efem_foup_h", 338.0, "mm", "vendor: see efem_foup"),
    ("efem", "efem_foup_m", 8.2, "kg", "vendor: see efem_foup (with wafers)"),
    ("efem", "efem_foup_pos", "docked FOUP: door face on the front of the 10 mm mounting plate, wafer centre taken at the middle of the 355 mm depth", "mm", "estimate: the facial datum plane and the wafer centre offset are set by SEMI E47.1 / E15.1, which were not read; the reach check below uses this position"),
    ("efem", "efem_robot", "Tazmo MTE-D free access robot, axes R / T / W / Z / P: arm reach 480, Z 330, T 350 deg, W 360 deg, repeatability XY +/-0.1 (3 sigma), main body about 60 kg, 300 mm wafers", "mm", "vendor: Tazmo atmospheric robot product page (tazmo.co.jp, clean transfer robots), MTE-D table. The independent wrist axis W lets the end effector enter a load lock or a FOUP square to its opening from an offset base. Candidate, drawn as an envelope: body diameter, heights and link sizes are estimates (the page gives no outline dimensions)"),
    ("efem", "efem_reach", 480.0, "mm", "vendor: see efem_robot. Taken from the base axis to the wrist axis, as Tazmo states for its TT301A series (reach excluding the end effector); the MTE-D table does not say. If it includes the end effector the MTE-D is too short here and the 590 mm ET-MTE is the next candidate"),
    ("efem", "efem_zs", 330.0, "mm", "vendor: see efem_robot (Z stroke)"),
    ("efem", "efem_robot_m", 60.0, "kg", "vendor: see efem_robot (main body, approximate)"),
    ("efem", "efem_ee", 300.0, "mm", "design: wrist axis to wafer centre; with the wafer at the cassette centre (r_st = 680) the wrist stands at r = 980, 55 mm outside the load-lock door face (r = 925) and 25 mm outside its handles, so only the end effector enters the lock"),
    ("efem", "efem_track_y", -1250.0, "mm", "design: the robot rides a linear track parallel to the load-port wall at y = -1250; the load-lock axes diverge at 72 deg, so one fixed base cannot stand square to both doors within 480 mm. Wrist at r = 980 on a lock axis is 457.2 mm from the track line (checks.json, efem)"),
    ("efem", "efem_track", "linear axis 1500 long, 200 x 140 beam on the floor, carriage 300 x 300 x 60; stroke needed 1152", "mm", "estimate: no track was selected; the stroke is derived (base at x = +/-576 in front of each lock, +/-505 at the outer load ports), the beam and carriage sizes are envelopes"),
    ("efem", "efem_bolts_y", -1820.0, "mm", "design: BOLTS plane (outer face of the front wall). Interior depth 915 between the rear centre wall (inner face y = -902) and the front wall, so a wafer turns about the wrist (R = efem_ee + 150 = 450) with 8 mm to each wall; the FOUP wrist position is then 467.5 mm from the track line, inside the 480 mm reach"),
    ("efem", "efem_w", 1600.0, "mm", "design: outside width; the angled rear walls on the lock door planes meet the side walls at x = +/-800, and three load ports at 505 mm take 1482 mm"),
    ("efem", "efem_port_r", 925.0, "mm", "design: the two rear walls in front of the load locks lie on the plane r = 925 of each lock frame, the outer face of the door (lock body face at 900): 5 mm outside the end plates of the lock stand legs (r <= 920). A 25 mm frame closes the gap to the lock body around the door; handles and hinges stand in the wall opening"),
    ("efem", "efem_port", "wall opening 472 x 440 (y_s -230 ... 242, z -100 ... 340) around the 440 x 420 door and its hinges; frame 500 x 470 outside, 25 thick", "mm", "design: the manual hinged door and its handles are kept as modelled; a powered door for robot loading is not modelled"),
    ("efem", "efem_rear_y", -900.0, "mm", "design: rear centre wall between the two locks, 31 mm behind the lock body corners (y = -869) and the load-lock roughing line (tube 38.1 on y = -850)"),
    ("efem", "efem_z1", 1000.0, "mm", "estimate: top of the enclosure, 1900 above the floor; clears the BOLTS opening (top at z = 395) and leaves a plenum under the fan filter unit"),
    ("efem", "efem_t", 2.0, "mm", "estimate: enclosure drawn as 2 mm 304 sheet without its frame; the mass is that of the sheet"),
    ("efem", "efem_ffu", "fan filter unit envelope 1500 x 800 x 250 on the top", "mm", "estimate: no unit selected; cleanliness class and air speed are not set by the project"),
    ("cables", "cab_gland", "LAPP SKINTOP ST-M 20 x 1.5 (53111020): width across flats 25, overall length 37, thread length 9, clamping range 6 ... 13", "mm", "vendor: LAPP online catalogue, SKINTOP ST-M table, row M 20 x 1,5. Sits in the 20.5 hole of the electronics box (+x wall, WRH-016); drawn as a round envelope D25 x 28 outside the wall and the M20 thread; lock nut not modelled"),
    ("cables", "cab_insert", "LAPP SKINTOP DIX-M 20 multiple sealing insert, 2 x 6.0 (53320260, NBR), IP 54", "mm", "vendor: LAPP online catalogue, SKINTOP DIX-M table (M20: 2 x 6.0). Two cables through the one M20 hole of the box, so the box of WRH-016 stays as drawn; the insert is inside the gland and not modelled. Hole pitch 7 is an estimate (not in the table)"),
    ("cables", "cab_pitch", 7.0, "mm", "estimate: centre distance of the two 6.0 holes in the insert, one above the other"),
    ("cables", "cab_can", "LAPP UNITRONIC BUS CAN 1 x 2 x 0.22 (2170260): outer diameter 5.7, 120 ohm, loop resistance max. 186 ohm/km, 42 kg/km, fixed bend radius 8 x D", "mm", "vendor: LAPP online catalogue, UNITRONIC BUS CAN table and technical data. Host CAN FD link from J8 / J9 of the board WRH-E01"),
    ("cables", "cab_pwr", "LAPP OLFLEX CLASSIC 110 3 G 0.75 (1119103): outer diameter 5.7, 300/500 V, 55 kg/km", "mm", "vendor: LAPP online catalogue, OLFLEX CLASSIC 110 table. 24 V supply and protective earth to J1 of the board WRH-E01 (5 A fuse); its fixed bend radius 4 x D was read from a page summary, so the 8 x D of the CAN cable is used for both"),
    ("cables", "cab_d", 5.7, "mm", "vendor: see cab_can and cab_pwr (both 5.7)"),
    ("cables", "cab_bend", 46.0, "mm", "derived: 8 x 5.7 = 45.6, rounded up; bend centreline radius of both cables"),
    ("cables", "cab_r_km", 26.0, "ohm/km", "standard: IEC 60228 class 5 plain copper conductor 0.75 mm^2, maximum resistance at 20 degC; voltage drop of the supply pair in checks.json (cables)"),
    ("cables", "cab_i", 5.0, "A", "board: fuse rating at the 24 V input of WRH-E01 (README, controller board); the worst-case current for the voltage drop"),
    ("cables", "cab_can_kg_km", 42.0, "kg/km", "vendor: see cab_can"),
    ("cables", "cab_pwr_kg_km", 55.0, "kg/km", "vendor: see cab_pwr"),
    ("cables", "cab_tbox", "terminal box 120 x 60 x 160, 2 mm wall, on the inner face of the transfer-chamber frame leg at 54 deg, z -300 ... -140; cables enter through the bottom", "mm", "estimate: hand-over point of the 24 V supply and the CAN line to the facility; no enclosure was selected, and the supply unit and the host are outside the model. The leg at 54 deg (between PM2 and PM3) is the nearest one to the gland with nothing else on it"),
    ("cables", "cab_route", "from the gland 85 mm along +x at z = -362, a level run to under the terminal box, up into its bottom; cables end 20 mm inside", "mm", "design: the electronics box is fixed to the drive housing, which does not move (the Z carriage moves inside it), so both cables are laid fixed and need no drag chain. Motor, encoder, brake and sensor leads run from the board through the housing window inside the drive and are not modelled"),
]

MATERIALS = {
    "Al6061-T6": {"rho": 2700.0, "E": 68.9e9, "nu": 0.33, "yield": 240e6, "color": "#b9c2cc",
                  "source": "datasheet: ASM/MatWeb Al 6061-T6, rho 2.70 g/cm^3, E 68.9 GPa (Aluminum Association typical); yield 240 MPa minimum T6"},
    "Alumina-99.5": {"rho": 3900.0, "E": 370e9, "nu": 0.22, "flex": 379e6, "color": "#f2efe6",
                     "source": "datasheet: CoorsTek AD-995, rho 3.90 g/cm^3 (ASTM C20), E 370 GPa (ASTM C848), nu 0.22, flexural 379 MPa (ASTM F417)"},
    "Silicon": {"rho": 2329.0, "E": 130e9, "nu": 0.28, "color": "#6b7a99",
                "source": "open data: Ioffe NSM Si, rho 2.329 g/cm^3; E 130 GPa <100> (Hopcroft et al. 2010)"},
    "SS304": {"rho": 8000.0, "E": 193e9, "nu": 0.29, "color": "#9aa0a6", "source": "datasheet: AK Steel 304, rho 8.00 g/cm^3, E 193 GPa"},
    "SS316": {"rho": 8000.0, "E": 193e9, "nu": 0.29, "color": "#a7adb3",
              "source": "datasheet: AK Steel 316/316L, rho 8.00 g/cm^3, E 193 GPa; A4 fasteners (ISO 3506-1), the lid eye bolts"},
    "Steel-52100": {"rho": 7810.0, "E": 210e9, "nu": 0.30, "color": "#6f767d",
                    "source": "datasheet: AISI 52100 bearing steel, rho 7.81 g/cm^3 (ASM); bearings modelled as two rings"},
    "Glass-BF33": {"rho": 2230.0, "E": 64e9, "nu": 0.20, "color": "#a9d4e6",
                   "source": "datasheet: SCHOTT BOROFLOAT 33, rho 2.23 g/cm^3, E 64 GPa (viewport)"},
    "SS630": {"rho": 7800.0, "E": 196e9, "nu": 0.27, "color": "#8c939a",
              "source": "datasheet: 17-4PH (1.4542, SUS630) rho 7.8 g/cm^3, E 196 GPa (AK Steel 17-4PH); magnetic, for the seal shafts"},
    "SS430": {"rho": 7700.0, "E": 200e9, "nu": 0.28, "color": "#7d858d",
              "source": "datasheet: ferritic 430 (1.4016) rho 7.7 g/cm^3 (AK Steel 430); magnetic seal pole pieces"},
    "NdFeB": {"rho": 7500.0, "E": 160e9, "nu": 0.24, "color": "#5a5f66",
              "source": "estimate: sintered NdFeB about 7.5 g/cm^3 (typical supplier value); seal magnets and encoder rings"},
    "FR4": {"rho": 1850.0, "E": 22e9, "nu": 0.12, "color": "#2f6b3a",
            "source": "estimate: FR-4 laminate about 1.85 g/cm^3; readheads and the controller board"},
    "PC": {"rho": 1200.0, "E": 2.4e9, "color": "#c9a86a",
           "source": "datasheet: polycarbonate, Covestro Makrolon 2407: density 1.20 g/cm^3 (ISO 1183-1), tensile modulus 2400 MPa (ISO 527); FOUP shell (Entegris: ultrapure polycarbonate), mass from the FOUP data sheet"},
    "Cable-CAN": {"rho": 1646.0, "color": "#7a3fa0",
                  "source": "derived: LAPP UNITRONIC BUS CAN 1 x 2 x 0.22, 42 kg/km over the 5.7 mm outer diameter (25.5 mm^2) = 1.646 g/cm^3 mean density"},
    "Cable-PVC": {"rho": 2155.0, "color": "#8a8f94",
                  "source": "derived: LAPP OLFLEX CLASSIC 110 3 G 0.75, 55 kg/km over the 5.7 mm outer diameter (25.5 mm^2) = 2.155 g/cm^3 mean density"},
    "PA66": {"rho": 1140.0, "color": "#b8bcc0",
             "source": "estimate: polyamide 6.6 about 1.14 g/cm^3 (typical supplier value); cable gland body"},
    "Steel-S235": {"rho": 7850.0, "E": 210e9, "nu": 0.30, "color": "#3c4a5a",
                   "source": "standard: S235JRH (EN 10219-1), rho 7.85 g/cm^3 (EN 1991-1-1), E 210 GPa (EN 1993-1-1); support frame, painted"},
}

PART_MATERIAL = {
    "transfer_chamber": "Al6061-T6", "slit_valve": "Al6061-T6", "pm_body": "Al6061-T6", "pm_chuck": "Al6061-T6",
    "pm_pins": "SS304", "ll_body": "Al6061-T6", "ll_cassette": "Al6061-T6", "drive": "Al6061-T6", "hub": "Al6061-T6",
    "upper_arm": "Al6061-T6", "forearm": "Al6061-T6", "wrist": "Al6061-T6", "blade": "Alumina-99.5", "pads": "Alumina-99.5",
    "wafer": "Silicon", "ll_wafers": "Silicon",
}

D = {k: v for (_, k, v, _, _) in ROWS}

AUTHOR = "Afif Cahya Kautsar"          # every credit: title-block creator, legal owner and approver, DXF $LASTSAVEDBY,
                                       # PDF Author, FreeCAD CreatedBy, STEP author, KiCad title-block company, report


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
