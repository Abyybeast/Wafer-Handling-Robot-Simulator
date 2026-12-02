"""Drive internals of the transfer robot, below the transfer-chamber floor (z = 0 on the floor, all at Z low).

Concept (sources in cad/design.py, group "drive"):
- The housing is bolted under the floor. An edge-welded bellows (DN63CF) joins it to the Z carriage, so the
  carriage, both shafts and both motors move together for the 10 mm handoff stroke (Z sealed by a bellows,
  as in US 5,234,303).
- Rotary vacuum seals: two magnetic-fluid seals of our own design, theta-1 shaft to carriage and theta-2 shaft
  to the theta-1 bore (coaxial twin-shaft seal: US 7,950,672; Cong et al. 2012). Motors, encoders and
  bearings are on the atmosphere side.
- Direct drive: frameless Kollmorgen KBM-35 (theta-1) and KBM-25 (theta-2); stators in the carriage, rotors
  on hubs. Absolute encoders RLS AksIM-2 (BiSS-C) read magnetic rings on hubs.
- Z: carriage on two HIWIN MGN12H guides; HIWIN R12-05 ball screw on the axis under the carriage; NEMA 23
  stepper with a 24 V brake under the bottom plate; Omron EE-SX672 home sensor.
- Electronics box with the axis controller board (cad/electronics) on the housing.

Groups: drive (static), bellows (static, drawn at Z low), drive_z (moves with Z), theta1 / theta2 (move with Z
and turn with their motor). Machined parts record holes and fits with geometry.feat().
"""
from __future__ import annotations

import json
import math
import os

import geometry as G
from geometry import CLR, TAP, V, Rec, ann, box, cbore, cut, cyl, feat, fuse, place, shcs

D = G.D
HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------------------------------------ layout (z, Z low)
Z_FL = (-45.0, -30.0)              # housing flange under the 30 mm floor
Z_BOT = -480.0                     # housing foot face = bottom plate top
PLATE_T = 20.0
FOOT_H = 16.0
R_TUBE = D["dr_body_d"] / 2        # 108
R_TUBE_I = R_TUBE - 6.0            # 102
CF = dict(od=114.3, pcd=92.08, n=8, hole=8.4, t=17.5)        # DN63CF (estimate, design.py "cf63")
BEL = dict(id=65.0, od=90.0, neck_od=70.0, neck=10.0)
Z_CAR = Z_FL[0] - D["bel_len"]     # -136: carriage top face
R_CAR = 80.0
Z_UP = (-275.0, Z_CAR)             # upper body: outer seal, 6012, theta-1 stator
Z_MID = (-305.0, -275.0)           # middle plate: 61812, theta-1 readhead
Z_LOW = (-440.0, -305.0)           # lower body (-425..-305: theta-2 stator, readhead, 6006) and bearing cap (-440..-425, ball nut)
Z_CAP = (-440.0, -425.0)
SEAL1 = dict(z0=-162.0, ro=40.0, ri=31.0 + D["seal_gap"], mag_ri=33.0, pole=5.0, mag=6.0, teeth=8)
SEAL2 = dict(z0=-159.0, ro=22.0, ri=15.0 + D["seal_gap"], mag_ri=16.5, pole=4.0, mag=5.0, teeth=6)
TOOTH = dict(w=0.2, slot=0.4, h=0.8)   # design.py "seal_tooth"
B6012, B61812, B61806, B6006, B6000 = (60, 95, 18), (60, 78, 10), (30, 42, 7), (30, 55, 13), (10, 26, 8)
Z_B6012 = (-180.0, -162.0)
CIRCLIP95 = dict(d2=99.5, m=3.15, s=3.0)    # DIN 472 for bore 95 (groove d2, width m, ring s): confirm with the ring supplier's table
Z_B61812 = (-305.0, -295.0)
Z_B61806 = [(-175.0, -168.0), (-300.0, -293.0)]
Z_B6006 = (-413.0, -400.0)
Z_SH1_END = -305.0
M1 = dict(so=139.956, ri=65.012, ls=83.74, lr=51.00, ro=89.0, z_top=-186.0)
M2 = dict(so=109.965, ri=50.012, ls=62.70, lr=32.16, ro=76.0, z_top=-318.0)
E1 = dict(ring_bore=64.0, ring_od=80.0, ring_t=2.0, rh_ri=32.2, rh_ro=45.0, arc=97.0, z_rh=-275.0)
E2 = dict(ring_bore=34.0, ring_od=49.0, ring_t=2.0, rh_ri=17.0, rh_ro=29.5, arc=190.0, z_rh=-392.0)
RH_T, RIDE = 2.0, 0.2              # readhead thickness, ride height (estimates)
RAIL = dict(w=12.0, h=8.0, land=96.0, z=(-470.0, -150.0))
BLK = dict(w=27.0, L=45.4, H=13.0, H1=3.0)
Z_BLK = (-207.4, -162.0)
NUT = dict(d=24.0, d1=40.0, pcd=32.0, L=33.0, fl=8.0)
Z_THREAD = (-476.0, Z_LOW[0] + 12.0)   # thread from the boss top to 12 mm inside the carriage at Z low
MOT_Z = dict(sq=56.4, hole=47.1, L=D["z_motor_len"], pilot=38.1, shaft=8.0, standoff=40.0)
# manufactured drive parts exported as single STEP files (step/parts) and drawn on their own sheets
DRAWN = ("drive_housing", "bottom_plate", "bearing_cover", "carriage_upper", "carriage_mid", "carriage_low", "carriage_cap", "rotor1_hub", "rotor2_hub",
         "enc1_hub", "enc2_hub", "spacer1", "spacer1b", "spacer2", "sleeve_61806_1", "shaft1_clamp", "shaft2_clamp",
         "seal1_pole_a", "seal1_magnet", "seal2_pole_a", "seal2_magnet", "ebox", "ebox_lid", "box_standoff1", "standoff1")

# catalogue masses of purchased parts drawn as simplified solids (kg). Motor rotor masses follow from the
# catalogue rotor inertia of an annulus with the drawn radii, m = 2 Jm / (ri^2 + ro^2); stator = kit - rotor.
MASS = {"rotor1": 2 * 1.52e-3 / (0.032506 ** 2 + 0.0445 ** 2), "rotor2": 2 * 2.66e-4 / (0.025006 ** 2 + 0.038 ** 2)}
MASS["stator1"] = 4.68 - MASS["rotor1"]
MASS["stator2"] = 1.79 - MASS["rotor2"]
BOX_MOUNT = [(-70.0, -455.0), (70.0, -455.0), (-70.0, -285.0), (70.0, -285.0)]
BOX_Y0 = R_TUBE + 2.0
BOX_Z0 = Z_BOT + FOOT_H + 2.0      # -462, clear of the housing foot


def pts(n, pcd, a0=0.0):
    return [(pcd / 2 * math.cos(math.radians(a0 + 360.0 * i / n)), pcd / 2 * math.sin(math.radians(a0 + 360.0 * i / n))) for i in range(n)]


def holes(n, pcd, d, z0, h, a0=0.0):
    return [cyl(d / 2, h, x, y, z0) for (x, y) in pts(n, pcd, a0)]


def bearing(b, z0):
    d, Dd, B = b
    mid = (d + Dd) / 4
    return fuse([ann(Dd / 2, mid + 0.3, B, z=z0), ann(mid - 0.3, d / 2, B, z=z0)])


def arc_plate(ri, ro, arc, t, z0, a_mid=90.0):
    a0 = math.radians(a_mid - arc / 2)
    n = 24
    outer = [V(ro * math.cos(a0 + math.radians(arc) * i / n), ro * math.sin(a0 + math.radians(arc) * i / n), z0) for i in range(n + 1)]
    inner = [V(ri * math.cos(a0 + math.radians(arc) * i / n), ri * math.sin(a0 + math.radians(arc) * i / n), z0) for i in range(n, -1, -1)]
    return G.Part.Face(G.Part.makePolygon(outer + inner + [outer[0]])).extrude(V(0, 0, t))


def board_info():
    bj = os.path.join(HERE, "electronics", "board.json")
    info = json.load(open(bj)) if os.path.exists(bj) else {}
    return {"w": info.get("w", 140.0), "h": info.get("h", 100.0)}


def box_size():
    b = board_info()
    return max(150.0, b["w"] + 20.0), max(200.0, b["h"] + 40.0)


# ------------------------------------------------------------------------------------------------ static parts
def housing():
    zf0, zf1 = Z_FL
    fl = cyl(D["drive_d"] / 2, zf1 - zf0, z=zf0)
    neck = cyl(64.0, 0.0 - zf1, z=zf1)
    tube = ann(R_TUBE, R_TUBE_I, zf0 - Z_BOT, z=Z_BOT)
    foot = ann(118.0, R_TUBE_I, FOOT_H, z=Z_BOT)
    lands = [box(RAIL["land"], R_TUBE_I + 1.0, -15.0, 15.0, RAIL["z"][0] - 5.0, RAIL["z"][1] + 5.0),
             box(-R_TUBE_I - 1.0, -RAIL["land"], -15.0, 15.0, RAIL["z"][0] - 5.0, RAIL["z"][1] + 5.0)]
    body = fuse([fl, neck, tube, foot] + lands)
    tools = [cyl(33.0, 0.0 - zf0 + 0.2, z=zf0 - 0.1),
             ann(77.2, 70.0, G.ORING_D + 0.1, z=zf1 - G.ORING_D),
             box(-60.0, 60.0, 50.0, 120.0, -440.0, -300.0)]                     # cable window to the electronics box
    feat("drive_housing", "bore", 0, 0, 0.0, 66.0, 45.0, "66 through flange and neck")
    feat("drive_housing", "groove", 0, 0, zf1, 154.4, G.ORING_D, "O-ring groove 140 / 154.4 x 4 (ISO 3601, 5.33)")
    for (x, y) in pts(8, G.DRV_PCD, 22.5):
        tools += [cyl(CLR[8] / 2, zf1 - zf0 + 0.2, x, y, zf0 - 0.1), cyl(cbore(8)[0] / 2, cbore(8)[1] + 0.1, x, y, zf0 - 0.1)]
    feat("drive_housing", "cbore", G.DRV_PCD / 2, 0, zf0, CLR[8], zf1 - zf0, "8 x 9 thru, cbore 14 x 8.4 from below, PCD 236 (ISO 4762 M8)", axis=(0, 0, 1), n=8)
    # access notches in the foot under the flange screws: screw and hex key pass the foot from below
    tools += [cyl(8.0, FOOT_H + 0.2, x, y, Z_BOT - 0.1) for (x, y) in pts(8, G.DRV_PCD, 22.5)]
    feat("drive_housing", "notch", G.DRV_PCD / 2, 0, Z_BOT, 16.0, FOOT_H, "8 x R8 notches in the foot under the flange screws", axis=(0, 0, 1), n=8)
    tools += holes(CF["n"], CF["pcd"], TAP[8], zf0 - 0.1, 14.1, 22.5)
    feat("drive_housing", "tapped", CF["pcd"] / 2, 0, zf0, 8, 14.0, "8 x M8-6H x 14 on PCD 92.08, DN63CF knife edge (ISO 3669)", axis=(0, 0, 1), n=8)
    tools += holes(8, 222.0, TAP[6], Z_BOT - 0.1, 12.1)
    feat("drive_housing", "tapped", 111.0, 0, Z_BOT, 6, 12.0, "8 x M6-6H x 12 on PCD 222 (bottom plate)", axis=(0, 0, 1), n=8)
    for sx in (1, -1):
        for i in range(13):
            tools.append(cyl(TAP[3] / 2, 8.1, sx * (RAIL["land"] - 0.1), 0.0, RAIL["z"][0] + 10.0 + 25.0 * i, V(sx, 0, 0)))
    feat("drive_housing", "tapped", RAIL["land"], 0, RAIL["z"][0] + 10.0, 3, 8.0, "2 x 13 x M3-6H x 8, pitch 25 (MGN12 rail)", axis=(-1, 0, 0), n=26)
    for (x, z) in BOX_MOUNT:
        ys = math.sqrt(R_TUBE ** 2 - x ** 2)
        tools.append(cyl(TAP[5] / 2, 8.1, x, ys + 0.1, z, V(0, -1, 0)))
    feat("drive_housing", "tapped", 70.0, 82.2, -455.0, 5, 8.0, "4 x M5-6H x 8 (electronics box standoffs)", axis=(0, -1, 0), n=4)
    tools.append(cyl(TAP[3] / 2, 8.1, 0.0, R_TUBE + 0.1, -232.0, V(0, -1, 0)))
    feat("drive_housing", "tapped", 0, R_TUBE, -232.0, 3, 8.0, "M3-6H x 8 (home sensor)", axis=(0, -1, 0))
    return cut(body, tools)


def bottom_plate():
    z0, z1 = Z_BOT - PLATE_T, Z_BOT
    body = fuse([cyl(118.0, PLATE_T, z=z0), cyl(20.0, 4.0, z=z1)])                # boss up to -476
    tools = [cyl(B6000[1] / 2, 2 * B6000[2] + 0.1, z=z0 - 0.1), cyl(6.0, PLATE_T + 4.2, z=z0 - 0.1)]   # open below: bearings in from below
    feat("bottom_plate", "bore", 0, 0, z0, B6000[1], 2 * B6000[2], "26 H7 x 16 from below for 2 x 6000", axis=(0, 0, 1))
    cb_d, cb_h = cbore(6)
    for (x, y) in pts(8, 222.0):
        tools += [cyl(CLR[6] / 2, PLATE_T + 0.2, x, y, z0 - 0.1), cyl(cb_d / 2, cb_h + 0.1, x, y, z0 - 0.1)]
    feat("bottom_plate", "cbore", 111.0, 0, z0, CLR[6], PLATE_T, "8 x 6.6 thru, cbore 11 x 6.4 from below, PCD 222", axis=(0, 0, 1), n=8)
    for (x, y) in ((23.55, 23.55), (-23.55, 23.55), (23.55, -23.55), (-23.55, -23.55)):
        tools.append(cyl(TAP[5] / 2, 12.1, x, y, z0 - 0.1))
    feat("bottom_plate", "tapped", 23.55, 23.55, z0, 5, 12.0, "4 x M5-6H x 12 on 47.1 square (motor standoffs)", axis=(0, 0, 1), n=4)
    tools += holes(3, 40.0, TAP[3], z0 - 0.1, 8.1, 90.0)
    feat("bottom_plate", "tapped", 0, 20.0, z0, 3, 8.0, "3 x M3-6H x 8 on PCD 40 (bearing cover)", axis=(0, 0, 1), n=3)
    return cut(body, tools)


def bearing_cover():
    z = Z_BOT - PLATE_T - 3.0
    return cut(ann(24.0, 9.0, 3.0, z=z), holes(3, 40.0, CLR[3], z - 0.1, 3.2, 90.0))     # bore 18: on the outer rings only


def bellows():
    zt = Z_FL[0]
    f1 = cut(ann(CF["od"] / 2, 33.0, CF["t"], z=zt - CF["t"]), holes(CF["n"], CF["pcd"], CF["hole"], zt - CF["t"] - 0.1, CF["t"] + 0.2, 22.5))
    n1 = ann(BEL["neck_od"] / 2, BEL["id"] / 2, BEL["neck"], z=zt - CF["t"] - BEL["neck"])
    zb = Z_CAR + CF["t"]
    n2 = ann(BEL["neck_od"] / 2, BEL["id"] / 2, BEL["neck"], z=zb)
    c_top, c_bot = zt - CF["t"] - BEL["neck"], zb + BEL["neck"]
    n = int((c_top - c_bot) / 3.0)
    pitch = (c_top - c_bot) / n
    conv = fuse([ann(BEL["od"] / 2, BEL["id"] / 2, pitch * 0.5, z=c_bot + i * pitch + pitch * 0.25) for i in range(n)] +
                [ann(BEL["id"] / 2 + 1.0, BEL["id"] / 2, c_top - c_bot, z=c_bot)])
    return fuse([f1, n1, conv, n2])


def bellows_bottom_flange():
    return cut(ann(CF["od"] / 2, 33.0, CF["t"], z=Z_CAR), holes(CF["n"], CF["pcd"], CF["hole"], Z_CAR - 0.1, CF["t"] + 0.2, 22.5))


def rail(sx):
    x0, x1 = (RAIL["land"] - RAIL["h"], RAIL["land"]) if sx > 0 else (-RAIL["land"], -RAIL["land"] + RAIL["h"])
    r = box(x0, x1, -RAIL["w"] / 2, RAIL["w"] / 2, RAIL["z"][0], RAIL["z"][1])
    tools = []
    xs = sx * RAIL["land"]
    for i in range(13):
        z = RAIL["z"][0] + 10.0 + 25.0 * i
        tools += [cyl(1.75, RAIL["h"] + 0.2, xs - sx * (RAIL["h"] + 0.1), 0, z, V(sx, 0, 0)),
                  cyl(3.0, 4.6, xs - sx * (RAIL["h"] + 0.1), 0, z, V(sx, 0, 0))]
    return cut(r, tools)


def z_motor():
    zt = Z_BOT - PLATE_T - MOT_Z["standoff"]
    s = MOT_Z["sq"] / 2
    m = fuse([box(-s, s, -s, s, zt - 5.0, zt), box(-s + 1.0, s - 1.0, -s + 1.0, s - 1.0, zt - MOT_Z["L"], zt - 5.0),
              cyl(MOT_Z["pilot"] / 2, 1.6, z=zt), cyl(MOT_Z["shaft"] / 2, 15.0, z=zt + 1.6)])
    return cut(m, [cyl(2.5, 5.2, x, y, zt - 5.1) for (x, y) in ((23.55, 23.55), (-23.55, 23.55), (23.55, -23.55), (-23.55, -23.55))])


def standoffs():
    """Motor standoffs 10 x 40 with M5-6H x 10 at both ends (bottom plate above, motor flange below)."""
    zt = Z_BOT - PLATE_T
    out = []
    for (x, y) in ((23.55, 23.55), (-23.55, 23.55), (23.55, -23.55), (-23.55, -23.55)):
        z0 = zt - MOT_Z["standoff"]
        out.append(cut(cyl(5.0, MOT_Z["standoff"], x, y, z0), [cyl(TAP[5] / 2, 10.1, x, y, z0 - 0.1), cyl(TAP[5] / 2, 10.1, x, y, zt - 10.0)]))
    return out


def coupling():
    zt = Z_BOT - PLATE_T - 4.0
    return cut(cyl(12.5, 30.0, z=zt - 30.0), [cyl(4.0, 12.1, z=zt - 30.1), cyl(5.0, 12.1, z=zt - 12.0)])


def ball_screw():
    j = cyl(5.0, Z_THREAD[0] - (Z_BOT - PLATE_T - 16.0), z=Z_BOT - PLATE_T - 16.0)       # journal and tail
    t = cyl(6.0, Z_THREAD[1] - Z_THREAD[0], z=Z_THREAD[0])
    return fuse([j, t])


def home_sensor():
    """Omron EE-SX672 on the tube at +y: U slot 5 wide and 9 deep, open toward the axis (vendor); body estimate."""
    body = box(-6.85, 6.85, 82.0, 101.5, -245.0, -219.0)
    return cut(body, [box(-2.5, 2.5, 81.9, 91.0, -245.1, -218.9)])


BOX_D, BOX_WALL, BOSS = 50.0, 3.0, 8.0           # box depth, wall, corner boss for the lid screws (design)


def board_holes():
    """Board mounting holes (gen_pcb.HOLES, KiCad y down) in the box: (x, z); board top edge up."""
    b = board_info()
    w, h = box_size()
    bx0 = -b["w"] / 2
    bz0 = BOX_Z0 + (h - b["h"]) / 2
    return [(bx0 + hx, bz0 + b["h"] - hy) for (hx, hy) in ((4.0, 4.0), (b["w"] - 4.0, 4.0), (4.0, b["h"] - 4.0), (b["w"] - 4.0, b["h"] - 4.0))]


def lid_screws():
    w, h = box_size()
    c = BOX_WALL + BOSS / 2
    return [(-w / 2 + c, BOX_Z0 + c), (w / 2 - c, BOX_Z0 + c), (-w / 2 + c, BOX_Z0 + h - c), (w / 2 - c, BOX_Z0 + h - c)]


def electronics_box():
    """Machined box: 3 mm walls, corner bosses with M3 for the lid, 4 bosses with M3 for the board standoffs, window
    to the housing, M20 cable-gland hole in the +x wall."""
    w, h = box_size()
    y0, z0 = BOX_Y0, BOX_Z0
    shell = cut(box(-w / 2, w / 2, y0, y0 + BOX_D, z0, z0 + h), [box(-w / 2 + BOX_WALL, w / 2 - BOX_WALL, y0 + BOX_WALL, y0 + BOX_D + 0.1, z0 + BOX_WALL, z0 + h - BOX_WALL)])
    c = BOX_WALL + BOSS / 2
    bosses = [box(x - BOSS / 2, x + BOSS / 2, y0 + BOX_WALL - 0.01, y0 + BOX_D, z - BOSS / 2, z + BOSS / 2) for (x, z) in lid_screws()]
    bosses += [cyl(4.0, 2.0, x, y0 + BOX_WALL - 0.01, z, V(0, 1, 0)) for (x, z) in board_holes()]
    body = fuse([shell] + bosses)
    tools = [box(-60.0, 60.0, y0 - 0.2, y0 + BOX_WALL + 0.2, -440.0, -300.0)] + [cyl(CLR[5] / 2, BOX_WALL + 0.4, x, y0 - 0.2, z, V(0, 1, 0)) for (x, z) in BOX_MOUNT]
    tools += [cyl(TAP[3] / 2, 10.1, x, y0 + BOX_D - 10.0, z, V(0, 1, 0)) for (x, z) in lid_screws()]
    tools += [cyl(TAP[3] / 2, BOX_WALL + 2.2, x, y0 - 0.1, z, V(0, 1, 0)) for (x, z) in board_holes()]
    tools.append(cyl(20.5 / 2, BOX_WALL + 0.4, w / 2 - BOX_WALL - 0.2, y0 + BOX_D / 2, z0 + h / 2, V(1, 0, 0)))
    feat("ebox", "tapped", lid_screws()[0][0], y0 + BOX_D, lid_screws()[0][1], 3, 10.0, "4 x M3-6H x 10 (lid)", axis=(0, -1, 0), n=4)
    feat("ebox", "tapped", board_holes()[0][0], y0, board_holes()[0][1], 3, BOX_WALL + 2.0, "4 x M3-6H thru (board standoffs)", axis=(0, 1, 0), n=4)
    feat("ebox", "hole", w / 2, y0 + BOX_D / 2, z0 + h / 2, 20.5, BOX_WALL, "20.5 thru (M20 x 1.5 cable gland, EN 62444)", axis=(-1, 0, 0))
    lid = cut(box(-w / 2, w / 2, y0 + BOX_D, y0 + BOX_D + 2.0, z0, z0 + h),
              [cyl(CLR[3] / 2, 2.4, x, y0 + BOX_D - 0.2, z, V(0, 1, 0)) for (x, z) in lid_screws()])
    return cut(body, tools), lid


def box_standoffs():
    """Standoffs from the round tube to the flat box back: the tube end is machined to the tube radius (saddle)."""
    out = []
    tube = cyl(R_TUBE, 500.0, z=-520.0)
    for (x, z) in BOX_MOUNT:
        ys = math.sqrt(R_TUBE ** 2 - x ** 2)
        s = cut(cyl(6.0, BOX_Y0 - ys + 8.0, x, ys - 8.0, z, V(0, 1, 0)), [cyl(CLR[5] / 2, BOX_Y0 - ys + 8.2, x, ys - 8.1, z, V(0, 1, 0)), tube])
        out.append(s)
    return out


# ------------------------------------------------------------------------------------------------ Z carriage
def carriage_upper():
    z0, z1 = Z_UP
    pads = [box(R_CAR - 3.0, R_CAR + 3.0, -16.0, 16.0, Z_BLK[0] - 2.0, Z_BLK[1] + 2.0),
            box(-R_CAR - 3.0, -R_CAR + 3.0, -16.0, 16.0, Z_BLK[0] - 2.0, Z_BLK[1] + 2.0)]
    flag = box(-0.75, 0.75, R_CAR - 2.0, 90.0, -236.0, -214.0)                          # home flag through the sensor slot
    body = fuse([cyl(R_CAR, z1 - z0, z=z0)] + pads + [flag])
    tools = [cyl(33.0, 10.2, z=z1 - 10.1),                                               # lip 66 over the seal
             cyl(SEAL1["ro"], 16.0, z=SEAL1["z0"]),                                      # seal housing 80 H7
             cyl(B6012[1] / 2, Z_B6012[1] - M1["z_top"], z=M1["z_top"]),                 # 95 H7 down to the stator
             cyl(CIRCLIP95["d2"] / 2, CIRCLIP95["m"], z=Z_B6012[0] - CIRCLIP95["m"]),   # DIN 472 groove under the 6012
             cyl(M1["so"] / 2 + 0.022, M1["z_top"] - z0 + 0.1, z=z0 - 0.1)]             # 140 H7 stator bore
    feat("carriage_upper", "bore", 0, 0, SEAL1["z0"] + 16.0, 80.0, 16.0, "80 H7 outer seal housing")
    feat("carriage_upper", "bore", 0, 0, Z_B6012[1], 95.0, Z_B6012[1] - M1["z_top"], "95 H7 for 6012 (locating bearing)")
    feat("carriage_upper", "groove", 0, 0, Z_B6012[0], CIRCLIP95["d2"], CIRCLIP95["m"], "groove 99.5 x 3.15 for the DIN 472 95 x 3 retaining ring")
    feat("carriage_upper", "bore", 0, 0, M1["z_top"], 140.0, M1["z_top"] - z0, "140 H7 for the KBM-35 stator")
    tools += holes(CF["n"], CF["pcd"], TAP[8], z1 - 14.0, 14.1, 22.5)
    feat("carriage_upper", "tapped", CF["pcd"] / 2, 0, z1, 8, 14.0, "8 x M8-6H x 14 on PCD 92.08, DN63CF knife edge (ISO 3669)", n=8)
    tools += holes(8, 150.0, TAP[5], z0 - 0.1, 12.1, 22.5)
    feat("carriage_upper", "tapped", 75.0, 0, z0, 5, 12.0, "8 x M5-6H x 12 on PCD 150 (to the bearing plate)", axis=(0, 0, 1), n=8)
    for sx in (1, -1):
        for (yy, zz) in ((-10.0, Z_BLK[0] + 12.7), (10.0, Z_BLK[0] + 12.7), (-10.0, Z_BLK[0] + 32.7), (10.0, Z_BLK[0] + 32.7)):
            tools.append(cyl(TAP[3] / 2, 6.1, sx * (R_CAR + 3.1), yy, zz, V(-sx, 0, 0)))
    feat("carriage_upper", "tapped", R_CAR + 3.0, 10.0, Z_BLK[0] + 12.7, 3, 6.0, "2 x 4 x M3-6H x 6 on 20 x 20 (MGN12H block)", axis=(-1, 0, 0), n=8)
    return cut(body, tools)


def carriage_mid():
    z0, z1 = Z_MID
    cb_d, cb_h = cbore(5)
    tools = [cyl(B61812[1] / 2, B61812[2] + 0.1, z=Z_B61812[0] - 0.1), cyl(33.5, z1 - Z_B61812[1] + 0.2, z=Z_B61812[1] - 0.1)]
    feat("carriage_mid", "bore", 0, 0, Z_B61812[0], 78.0, 10.0, "78 H7 for 61812", axis=(0, 0, 1))
    for (x, y) in pts(8, 150.0, 22.5):                                                   # up into the upper body
        tools += [cyl(CLR[5] / 2, z1 - z0 + 0.2, x, y, z0 - 0.1), cyl(cb_d / 2, cb_h + 0.1, x, y, z0 - 0.1)]
    feat("carriage_mid", "cbore", 75.0, 0, z0, CLR[5], z1 - z0, "8 x 5.5 thru, cbore 9.5 x 5.4 from below, PCD 150 at 22.5 deg", axis=(0, 0, 1), n=8)
    for (x, y) in pts(8, 150.0, 0.0):                                                    # down into the lower body
        tools += [cyl(CLR[5] / 2, z1 - z0 + 0.2, x, y, z0 - 0.1), cyl(cb_d / 2, cb_h + 0.1, x, y, z1 - cb_h)]
    feat("carriage_mid", "cbore", 75.0, 0, z1, CLR[5], z1 - z0, "8 x 5.5 thru, cbore 9.5 x 5.4 from above, PCD 150 at 0 deg", n=8)
    tools += [cyl(1.025, 5.1, x, y, z1 - 5.0) for (x, y) in pts(2, 77.0, 60.0)[:1] + pts(2, 77.0, 120.0)[:1]]
    feat("carriage_mid", "tapped", 38.5, 0, z1, 2.5, 5.0, "2 x M2.5-6H x 5 (readhead MB080)", n=2)
    return cut(cyl(R_CAR, z1 - z0, z=z0), tools)


def carriage_low():
    """Lower body: KBM-25 stator bore, readhead seat, 6006 bore open toward the bearing cap below."""
    z0, z1 = Z_CAP[1], Z_LOW[1]
    tools = [cyl(M2["so"] / 2 + 0.018, z1 - E2["z_rh"] + 0.1, z=E2["z_rh"]),              # 110 H7 down to the readhead seat
             cyl(22.0, E2["z_rh"] - Z_B6006[1] + 0.2, z=Z_B6006[1] - 0.1),                 # 44: shoulder on the outer ring only
             cyl(B6006[1] / 2, Z_B6006[1] - z0 + 0.1, z=z0 - 0.1)]                          # 55 H7, open below
    feat("carriage_low", "bore", 0, 0, z1, 110.0, z1 - E2["z_rh"], "110 H7 for the KBM-25 stator")
    feat("carriage_low", "bore", 0, 0, z0, 55.0, Z_B6006[1] - z0, "55 H7 for 6006", axis=(0, 0, 1))
    tools += holes(8, 150.0, TAP[5], z1 - 12.0, 12.1, 0.0)
    feat("carriage_low", "tapped", 75.0, 0, z1, 5, 12.0, "8 x M5-6H x 12 on PCD 150", n=8)
    tools += holes(6, 130.0, TAP[5], z0 - 0.1, 14.1, 30.0)
    feat("carriage_low", "tapped", 65.0, 0, z0, 5, 14.0, "6 x M5-6H x 14 on PCD 130 (bearing cap)", axis=(0, 0, 1), n=6)
    tools += [cyl(1.025, 5.1, x, y, E2["z_rh"] - 5.0) for (x, y) in pts(2, 46.0, 30.0)[:1] + pts(2, 46.0, 150.0)[:1]]
    feat("carriage_low", "tapped", 23.0, 0, E2["z_rh"], 2.5, 5.0, "2 x M2.5-6H x 5 (readhead MB049)", n=2)
    return cut(cyl(R_CAR, z1 - z0, z=z0), tools)


def carriage_cap():
    """Bearing cap: spigot 55 g6 clamps the 6006 outer ring, ball-nut flange on the bottom face."""
    z0, z1 = Z_CAP
    spig = ann(B6006[1] / 2, 22.0, Z_B6006[0] - z1, z=z1)          # 55 g6 in the 55 H7 bore (nominal size modelled)
    body = fuse([cyl(R_CAR, z1 - z0, z=z0), spig])
    cb_d, cb_h = cbore(5)
    tools = [cyl(7.0, z1 - z0 + 0.2, z=z0 - 0.1)]
    for (x, y) in pts(6, 130.0, 30.0):
        tools += [cyl(CLR[5] / 2, z1 - z0 + 0.2, x, y, z0 - 0.1), cyl(cb_d / 2, cb_h + 0.1, x, y, z0 - 0.1)]
    feat("carriage_cap", "cbore", 65.0, 0, z0, CLR[5], z1 - z0, "6 x 5.5 thru, cbore 9.5 x 5.4 from below, PCD 130", axis=(0, 0, 1), n=6)
    tools += holes(6, NUT["pcd"], TAP[4], z0 - 0.1, 10.1, 0.0)
    feat("carriage_cap", "tapped", NUT["pcd"] / 2, 0, z0, 4, 10.0, "6 x M4-6H x 10 on PCD 32 (ball nut flange)", axis=(0, 0, 1), n=6)
    feat("carriage_cap", "shaft", 0, 0, z1, 55.0, Z_B6006[0] - z1, "55 g6 spigot on the 6006 outer ring")
    return cut(body, tools)


def tooth_z(s):
    """Axial positions (from the pole face) of the rectangular teeth, centred in the pole piece."""
    n, w, g = s["teeth"], TOOTH["w"], TOOTH["slot"]
    m = (s["pole"] - (n * w + (n - 1) * g)) / 2
    return [m + i * (w + g) for i in range(n)]


def pole_piece(s, z):
    """Pole piece: bore at the tooth root (ri + tooth height), teeth to ri with the seal gap to the shaft."""
    rr = s["ri"] + TOOTH["h"]
    return fuse([ann(s["ro"], rr, s["pole"], z=z)] + [ann(rr + 0.01, s["ri"], TOOTH["w"], z=z + t) for t in tooth_z(s)])


def seal_rings(s):
    z = s["z0"]
    return (pole_piece(s, z), ann(s["ro"], s["mag_ri"], s["mag"], z=z + s["pole"]), pole_piece(s, z + s["pole"] + s["mag"]))


def stator(m):
    return ann(m["so"] / 2, m["ro"] / 2 + 0.5, m["ls"], z=m["z_top"] - m["ls"])


def rotor(m):
    zc = m["z_top"] - m["ls"] / 2
    return ann(m["ro"] / 2, m["ri"] / 2, m["lr"], z=zc - m["lr"] / 2)


def readhead(e):
    return arc_plate(e["rh_ri"], e["rh_ro"], e["arc"], RH_T, e["z_rh"])


def enc_ring(e):
    return ann(e["ring_od"] / 2, e["ring_bore"] / 2, e["ring_t"], z=e["z_rh"] + RH_T + RIDE)


def ball_nut():
    zt = Z_LOW[0]
    fl = cut(cyl(NUT["d1"] / 2, NUT["fl"], z=zt - NUT["fl"]), holes(6, NUT["pcd"], CLR[4], zt - NUT["fl"] - 0.1, NUT["fl"] + 0.2))
    return cut(fuse([fl, cyl(NUT["d"] / 2, NUT["L"] - NUT["fl"], z=zt - NUT["L"])]), [cyl(6.05, NUT["L"] + 0.2, z=zt - NUT["L"] - 0.1)])


def block(sx):
    xi, xo = sx * (RAIL["land"] - BLK["H"]), sx * (RAIL["land"] - BLK["H1"])
    b = box(min(xi, xo), max(xi, xo), -BLK["w"] / 2, BLK["w"] / 2, Z_BLK[0], Z_BLK[1])
    a, c = sx * (RAIL["land"] - RAIL["h"] - 0.3), xo + sx * 0.1
    return cut(b, [box(min(a, c), max(a, c), -RAIL["w"] / 2 - 0.3, RAIL["w"] / 2 + 0.3, Z_BLK[0] - 0.1, Z_BLK[1] + 0.1)])


# ------------------------------------------------------------------------------------------------ shafts and hubs
def shaft1():
    top = ann(31.0, 22.0, G.Z_SH_FL[0] - SEAL1["z0"], z=SEAL1["z0"])                  # 62 from the seal up to the flange
    low = ann(30.0, 22.0, SEAL1["z0"] - Z_SH1_END, z=Z_SH1_END)                         # 60 below: bearing and hub seats
    fl = ann(40.0, 22.0, G.Z_SH_FL[1] - G.Z_SH_FL[0], z=G.Z_SH_FL[0])
    tools = [cyl(G.TAP[4] / 2, 8.2, G.SH_PCD / 2 * math.cos(math.radians(30 + 60 * i)), G.SH_PCD / 2 * math.sin(math.radians(30 + 60 * i)), G.Z_SH_FL[0] - 0.1)
             for i in range(G.SH_N)]
    tools += holes(3, 52.0, TAP[5], Z_SH1_END - 0.1, 10.1, 90.0)
    feat("shaft1", "tapped", 26.0, 0, Z_SH1_END, 5, 10.0, "3 x M5-6H x 10 on PCD 52 (end clamp)", axis=(0, 0, 1), n=3)
    feat("shaft1", "shaft", 0, 0, SEAL1["z0"], 62.0, G.Z_SH_FL[0] - SEAL1["z0"], "62 g6 under the seal; shoulder for 6012")
    feat("shaft1", "shaft", 0, 0, Z_B6012[1], 60.0, SEAL1["z0"] - Z_SH1_END, "60 k5 bearing seats, 60 h6 hub seats")
    feat("shaft1", "bore", 0, 0, Z_SH1_END, 44.0, G.Z_SH_FL[1] - Z_SH1_END, "44 H7 (theta-2 bearing sleeves, inner seal)")
    return cut(fuse([top, low, fl]), tools)


def shaft2():
    z_end = Z_B6006[0]
    s = cyl(15.0, G.Z_BELT1[1] - z_end, z=z_end)
    feat("shaft2", "tapped", 6.0, 0, z_end, 4, 10.0, "3 x M4-6H x 10 on PCD 12 (end clamp)", axis=(0, 0, 1), n=3)
    feat("shaft2", "shaft", 0, 0, z_end, 30.0, G.Z_BELT1[1] - z_end, "30 k5 bearing seats, 30 h6 hub seats, 30 g6 under the seal")
    return cut(s, holes(3, 12.0, TAP[4], z_end - 0.1, 10.1, 90.0))


def hub(ro, ri, z0, h):
    return ann(ro, ri, h, z=z0)


# ------------------------------------------------------------------------------------------------ records
def records():
    R = []

    def add(rid, label, group, mat, shape, std=""):
        R.append(Rec(rid, label, group, mat, shape, std=std))

    # static
    add("drive_housing", "Drive housing", "drive", "Al6061-T6", housing())
    for i, (x, y) in enumerate(pts(8, G.DRV_PCD, 22.5)):
        add(f"drive_bolt{i + 1}", "Socket head cap screw M8 x 25", "drive", "SS304", place(shcs(8, 25), x, y, Z_FL[0] + cbore(8)[1], flip=True), "ISO 4762 - M8 x 25 - A2-70")
    add("bottom_plate", "Bottom plate with screw support", "drive", "Al6061-T6", bottom_plate())
    cb_h6 = cbore(6)[1]
    for i, (x, y) in enumerate(pts(8, 222.0)):
        add(f"bp_screw{i + 1}", "Socket head cap screw M6 x 25", "drive", "SS304", place(shcs(6, 25), x, y, Z_BOT - PLATE_T + cb_h6, flip=True), "ISO 4762 - M6 x 25 - A2-70")
    add("bearing_cover", "Bearing cover", "drive", "Al6061-T6", bearing_cover())
    for i, (x, y) in enumerate(pts(3, 40.0, 90.0)):
        add(f"bc_screw{i + 1}", "Socket head cap screw M3 x 8", "drive", "SS304", place(shcs(3, 8), x, y, Z_BOT - PLATE_T - 3.0, flip=True), "ISO 4762 - M3 x 8 - A2-70")
    for i, z0 in enumerate((Z_BOT - PLATE_T, Z_BOT - PLATE_T + B6000[2])):
        add(f"brg_6000_{i + 1}", "Deep groove ball bearing 6000", "drive", "Steel-52100", bearing(B6000, z0), "ISO 15 - 6000")
    add("ball_screw", "Ball screw d 12, lead 5", "drive", "Steel-52100", ball_screw(), "HIWIN R12-05")
    add("coupling", "Jaw coupling 25 x 30, bores 8 / 10", "drive", "Al6061-T6", coupling())
    for i, s in enumerate(standoffs()):
        add(f"standoff{i + 1}", "Motor standoff 10 x 40", "drive", "Al6061-T6", s)
    add("z_motor", "Z stepper motor with 24 V brake", "drive", "SS304", z_motor(), "StepperOnline 23HS22-2804D-B200")
    for sx, nm in ((1, "a"), (-1, "b")):
        add(f"rail_{nm}", "Guide rail MGN12, 320 long", "drive", "Steel-52100", rail(sx), "HIWIN MGN12R320")
    add("home_sensor", "Slot sensor (Z home)", "drive", "SS304", home_sensor(), "Omron EE-SX672")
    shell, lid = electronics_box()
    add("ebox", "Electronics box", "drive", "Al6061-T6", shell)
    add("ebox_lid", "Electronics box lid", "drive", "Al6061-T6", lid)
    for i, (x, z) in enumerate(lid_screws()):
        sc = shcs(3, 6)
        sc.rotate(V(0, 0, 0), V(1, 0, 0), -90)                     # head toward +y (out of the lid)
        sc.translate(V(x, BOX_Y0 + BOX_D + 2.0, z))
        add(f"lid_screw{i + 1}", "Socket head cap screw M3 x 6", "drive", "SS304", sc, "ISO 4762 - M3 x 6 - A2-70")
    fx, fy, fz = board_frame()
    for i, (x, z) in enumerate(board_holes()):
        add(f"pcb_spacer{i + 1}", "Hex spacer M3 x 10, female-female", "drive", "SS304",
            cut(cyl(2.75, 10.0, x, fy - 10.0, z, V(0, 1, 0)), [cyl(TAP[3] / 2, 10.2, x, fy - 10.1, z, V(0, 1, 0))]))
    b = board_info()
    add("pcb", "Axis controller board WRH-E01, 4 layers 1.6", "drive", "FR4",
        cut(box(fx, fx + b["w"], fy, fy + 1.6, fz, fz + b["h"]), [cyl(1.6, 1.8, x, fy - 0.1, z, V(0, 1, 0)) for (x, z) in board_holes()]))
    for i, s in enumerate(box_standoffs()):
        add(f"box_standoff{i + 1}", "Box standoff 12", "drive", "Al6061-T6", s)
    add("bellows", "Edge-welded bellows DN63CF", "bellows", "SS304", bellows(), "VACOM EWB63R-20")
    for i, (x, y) in enumerate(pts(CF["n"], CF["pcd"], 22.5)):
        add(f"cf_bolt_top{i + 1}", "Socket head cap screw M8 x 30", "bellows", "SS304", place(shcs(8, 30), x, y, Z_FL[0] - CF["t"], flip=True), "ISO 4762 - M8 x 30 - A2-70")
    # moving with Z
    add("bellows_flange_low", "Bellows lower flange DN63CF", "drive_z", "SS304", bellows_bottom_flange())
    for i, (x, y) in enumerate(pts(CF["n"], CF["pcd"], 22.5)):
        add(f"cf_bolt_low{i + 1}", "Socket head cap screw M8 x 30", "drive_z", "SS304", place(shcs(8, 30), x, y, Z_CAR + CF["t"]), "ISO 4762 - M8 x 30 - A2-70")
    add("carriage_upper", "Z carriage, upper body", "drive_z", "Al6061-T6", carriage_upper())
    add("carriage_mid", "Z carriage, theta-1 bearing plate", "drive_z", "Al6061-T6", carriage_mid())
    add("carriage_low", "Z carriage, lower body", "drive_z", "Al6061-T6", carriage_low())
    add("carriage_cap", "Z carriage, bearing cap", "drive_z", "Al6061-T6", carriage_cap())
    for i, (x, y) in enumerate(pts(6, 130.0, 30.0)):
        add(f"cap_screw{i + 1}", "Socket head cap screw M5 x 20", "drive_z", "SS304", place(shcs(5, 20), x, y, Z_CAP[0] + cbore(5)[1], flip=True), "ISO 4762 - M5 x 20 - A2-70")
    cb_h5 = cbore(5)[1]
    for i, (x, y) in enumerate(pts(8, 150.0, 22.5)):
        add(f"car_screw_up{i + 1}", "Socket head cap screw M5 x 35", "drive_z", "SS304", place(shcs(5, 35), x, y, Z_MID[0] + cb_h5, flip=True), "ISO 4762 - M5 x 35 - A2-70")
    for i, (x, y) in enumerate(pts(8, 150.0, 0.0)):
        add(f"car_screw_lo{i + 1}", "Socket head cap screw M5 x 35", "drive_z", "SS304", place(shcs(5, 35), x, y, Z_MID[1] - cb_h5), "ISO 4762 - M5 x 35 - A2-70")
    for i, (x, y) in enumerate(pts(6, NUT["pcd"])):
        add(f"nut_screw{i + 1}", "Socket head cap screw M4 x 16", "drive_z", "SS304", place(shcs(4, 16), x, y, Z_LOW[0] - NUT["fl"], flip=True), "ISO 4762 - M4 x 16 - A2-70")
    for k, (p, nm) in enumerate(zip(seal_rings(SEAL1), ("pole_a", "magnet", "pole_b"))):
        add(f"seal1_{nm}", "Outer seal " + ("magnet ring" if nm == "magnet" else "pole piece"), "drive_z", "NdFeB" if nm == "magnet" else "SS430", p)
    add("brg_6012", "Deep groove ball bearing 6012", "drive_z", "Steel-52100", bearing(B6012, Z_B6012[0]), "ISO 15 - 6012")
    add("circlip_95", "Retaining ring for bores 95 x 3", "drive_z", "Steel-52100",
        ann(CIRCLIP95["d2"] / 2 - 0.05, 44.0, CIRCLIP95["s"], z=Z_B6012[0] - CIRCLIP95["s"] - 0.05), "DIN 472 - 95 x 3")
    add("brg_61812", "Deep groove ball bearing 61812", "drive_z", "Steel-52100", bearing(B61812, Z_B61812[0]), "ISO 15 - 61812")
    add("brg_6006", "Deep groove ball bearing 6006", "drive_z", "Steel-52100", bearing(B6006, Z_B6006[0]), "ISO 15 - 6006")
    add("stator1", "Theta-1 motor stator", "drive_z", "Steel-52100", stator(M1), "Kollmorgen KBM-35X01-A")
    add("stator2", "Theta-2 motor stator", "drive_z", "Steel-52100", stator(M2), "Kollmorgen KBM-25X01-A")
    add("readhead1", "Theta-1 encoder readhead", "drive_z", "FR4", readhead(E1), "RLS AksIM-2 MB080")
    add("readhead2", "Theta-2 encoder readhead", "drive_z", "FR4", readhead(E2), "RLS AksIM-2 MB049")
    add("ball_nut", "Ball nut with flange", "drive_z", "Steel-52100", ball_nut(), "HIWIN R12-05K4-FSCDIN")
    for sx, nm in ((1, "a"), (-1, "b")):
        add(f"block_{nm}", "Guide block MGN12H", "drive_z", "Steel-52100", block(sx), "HIWIN MGN12H")
    # theta-1
    add("shaft1", "Theta-1 hollow shaft", "theta1", "SS630", shaft1())
    zc1 = M1["z_top"] - M1["ls"] / 2
    add("spacer1", "Theta-1 spacer 60 / 68", "theta1", "Al6061-T6", ann(34.0, 30.0, Z_B6012[0] - (zc1 + M1["lr"] / 2 + 2.0), z=zc1 + M1["lr"] / 2 + 2.0))
    add("rotor1_hub", "Theta-1 rotor hub", "theta1", "Al6061-T6", hub(M1["ri"] / 2, 30.0, zc1 - M1["lr"] / 2 - 2.0, M1["lr"] + 4.0))
    add("rotor1", "Theta-1 motor rotor", "theta1", "Steel-52100", rotor(M1), "Kollmorgen KBM-35X01-A")
    z_e1 = E1["z_rh"] + RH_T + RIDE
    add("enc1_hub", "Theta-1 encoder hub", "theta1", "Al6061-T6", hub(E1["ring_bore"] / 2, 30.0, z_e1, (zc1 - M1["lr"] / 2 - 2.0) - z_e1))
    add("enc1_ring", "Theta-1 encoder ring", "theta1", "NdFeB", enc_ring(E1), "RLS MRA080")
    add("spacer1b", "Theta-1 spacer 60 / 64", "theta1", "Al6061-T6", ann(32.0, 30.0, z_e1 - Z_B61812[1], z=Z_B61812[1]))
    for nm, p in zip(("pole_a", "magnet", "pole_b"), seal_rings(SEAL2)):
        add(f"seal2_{nm}", "Inner seal " + ("magnet ring" if nm == "magnet" else "pole piece"), "theta1", "NdFeB" if nm == "magnet" else "SS430", p)
    for i, (za, zb) in enumerate(Z_B61806):
        add(f"sleeve_61806_{i + 1}", "Bearing sleeve 44 / 42", "theta1", "SS304", ann(22.0, 21.0, zb - za, z=za))
    add("shaft1_clamp", "Theta-1 end clamp", "theta1", "SS304",
        cut(ann(34.0, 16.0, 6.0, z=Z_SH1_END - 6.0), holes(3, 52.0, CLR[5], Z_SH1_END - 6.1, 6.2, 90.0)))
    for i, (x, y) in enumerate(pts(3, 52.0, 90.0)):
        add(f"clamp1_screw{i + 1}", "Socket head cap screw M5 x 12", "theta1", "SS304", place(shcs(5, 12), x, y, Z_SH1_END - 6.0, flip=True), "ISO 4762 - M5 x 12 - A2-70")
    # theta-2
    add("shaft2", "Theta-2 shaft", "theta2", "SS630", shaft2())
    for i, (za, zb) in enumerate(Z_B61806):
        add(f"brg_61806_d{i + 1}", "Deep groove ball bearing 61806", "theta2", "Steel-52100", bearing(B61806, za), "ISO 15 - 61806")
    zc2 = M2["z_top"] - M2["ls"] / 2
    add("rotor2_hub", "Theta-2 rotor hub", "theta2", "Al6061-T6", hub(M2["ri"] / 2, 15.0, zc2 - M2["lr"] / 2 - 2.0, M2["lr"] + 4.0))
    add("rotor2", "Theta-2 motor rotor", "theta2", "Steel-52100", rotor(M2), "Kollmorgen KBM-25X01-A")
    add("collar2", "Split clamp collar 30 x 45 x 10", "theta2", "SS304", ann(22.5, 15.0, 10.0, z=zc2 + M2["lr"] / 2 + 2.0), "purchased")
    z_e2 = E2["z_rh"] + RH_T + RIDE
    add("enc2_hub", "Theta-2 encoder hub", "theta2", "Al6061-T6", hub(E2["ring_bore"] / 2, 15.0, z_e2, (zc2 - M2["lr"] / 2 - 2.0) - z_e2))
    add("enc2_ring", "Theta-2 encoder ring", "theta2", "NdFeB", enc_ring(E2), "RLS MRA049")
    add("spacer2", "Theta-2 spacer 30 / 33.6", "theta2", "Al6061-T6", ann(16.8, 15.0, z_e2 - Z_B6006[1], z=Z_B6006[1]))
    add("shaft2_clamp", "Theta-2 end clamp", "theta2", "SS304", cut(cyl(20.0, 5.0, z=Z_B6006[0] - 5.0), holes(3, 12.0, CLR[4], Z_B6006[0] - 5.1, 5.2, 90.0)))
    for i, (x, y) in enumerate(pts(3, 12.0, 90.0)):
        add(f"clamp2_screw{i + 1}", "Socket head cap screw M4 x 10", "theta2", "SS304", place(shcs(4, 10), x, y, Z_B6006[0] - 5.0, flip=True), "ISO 4762 - M4 x 10 - A2-70")
    return R


def board_frame():
    """Board plane in the electronics box: (x0, y, z0) of the lower-left corner, board in x-z, components toward +y,
    board top edge (KiCad y = 0) up; 10 mm standoffs on the 2 mm bosses of the back wall."""
    w, h = box_size()
    b = board_info()
    return (-b["w"] / 2, BOX_Y0 + BOX_WALL + 2.0 + 10.0, BOX_Z0 + (h - b["h"]) / 2)
