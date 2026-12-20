"""Render the cluster tool from the project's CAD meshes (cad/mesh/parts.json, exported from the FreeCAD model).

Run:  blender -b -P tools/presentation/render_cad.py -- [--turntable <dir> | --top | --hero]
Writes PNGs to presentation-assets/renders/ and per-part STL (assembled positions, metres) to presentation-assets/cad/.
The arm pose is a display pose: facing PM2 (90 deg) at 75 % of the station reach, with one wafer on the blade.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "presentation-assets")
D = json.load(open(os.path.join(ROOT, "cad", "mesh", "parts.json")))
META = D.pop("_meta")
PRM = {r["key"]: r["value"] for r in json.load(open(os.path.join(ROOT, "wafer_sim", "data", "params.json")))["params"]}
R_ST = PRM["r_st"] * 1e-3                    # station reach, mm in the parameter table
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PHI, REACH = math.radians(90), 0.75 * R_ST
Z_CUT = 0.19                                  # lids and tops above this height are removed in the cutaway views
CUT = ("transfer_chamber", "pm_body", "ll_body", "slit_valve", "pumps")
HIDE_OPEN = ("efem", "gas", "sig_cables")     # left out of the open views: they cover the wafer plane
STATIONS = [("PM1", 162), ("PM2", 90), ("PM3", 18), ("LL-A", 234), ("LL-B", 306)]


def rz(a, x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Z")


def pose():
    L, dw = META["L1_m"], META["d_w_m"]
    rw = REACH - dw
    q = math.acos(rw / (2 * L))
    th1, th12 = PHI + q, PHI - q
    elbow = (L * math.cos(th1), L * math.sin(th1))
    wrist = (rw * math.cos(PHI), rw * math.sin(PHI))
    M = {"upper_arm": rz(th1), "theta1": rz(th1), "forearm": rz(th12, *elbow), "theta2": rz(th12)}
    for k in ("wrist", "blade", "pads"):
        M[k] = rz(PHI, *wrist)
    return M


def material(name, color, glass):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    b.inputs["Base Color"].default_value = (*[x ** 2.2 for x in c], 1)
    metal = name.startswith(("Al", "SS", "Steel", "NdFeB"))
    b.inputs["Metallic"].default_value = 0.55 if metal else 0.0
    b.inputs["Roughness"].default_value = 0.5 if metal else 0.6
    if glass:
        b.inputs["Alpha"].default_value = 0.25
        m.surface_render_method = "BLENDED" if hasattr(m, "surface_render_method") else m.surface_render_method
    return m


def add(name, v, f, mat, M=None, cut=False):
    verts = [Vector(v[i:i + 3]) for i in range(0, len(v), 3)]
    if M is not None:
        verts = [M @ p for p in verts]
    faces = [tuple(f[i:i + 3]) for i in range(0, len(f), 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in verts], [], faces)
    if cut:
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, Z_CUT), plane_no=(0, 0, 1), clear_outer=True)
        bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build(cutaway):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats, M = {}, pose()
    tints = {"upper_arm": "#0072BD", "forearm": "#4DA3DB"}          # same arm colours as the web simulator
    for key, m in D.items():
        g = key.split("~")[0]
        if cutaway and g in HIDE_OPEN:
            continue
        col = tints.get(key, m["color"])
        mk = m["material"] + col
        if mk not in mats:
            mats[mk] = material(m["material"] + ("-arm" if key in tints else ""), col, "Glass" in m["material"])
        add(key, m["v"], m["f"], mats[mk], M.get(g), cutaway and g in CUT)
    w = D["wafer"]
    sil = material("Silicon-wafer", "#3f4c6b", False)
    sil.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.9
    sil.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.15
    bpy.data.objects.remove(bpy.data.objects["wafer"])
    add("wafer_blade", w["v"], w["f"], sil, rz(0, REACH * math.cos(PHI), REACH * math.sin(PHI), META["z_tp_m"]))
    for nm, deg in (("PM1", 162), ("PM3", 18)):
        a = math.radians(deg)
        add("wafer_" + nm, w["v"], w["f"], sil, rz(0, R_ST * math.cos(a), R_ST * math.sin(a), 0.072))
    # floor, light, world
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.9))
    fl = bpy.context.object
    fm = bpy.data.materials.new("floor"); fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.31, 0.33, 1)
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    fl.data.materials.append(fm)
    world = bpy.data.worlds.new("w"); bpy.context.scene.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.31, 0.33, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    for loc, e, size in (((3, -3.5, 5), 260, 4), ((-4, 2, 4), 120, 5), ((0.5, 4, 3), 80, 4)):
        ld = bpy.data.lights.new("area", "AREA"); ld.energy = e; ld.size = size
        lo = bpy.data.objects.new("area", ld); lo.location = loc
        bpy.context.scene.collection.objects.link(lo)
        lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"; prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception as e:
        print("GPU not set:", e)
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = 0.7
    sc.render.image_settings.file_format = "PNG"
    return sc


def camera(sc, loc, target, lens=50, ortho=None):
    cd = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co); sc.camera = co
    co.location = loc
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cd.type = "ORTHO"; cd.ortho_scale = ortho
    else:
        cd.lens = lens
    return co


def shot(sc, name, res):
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(OUT, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)
    print("wrote", name)


def export_stl():
    out = os.path.join(OUT, "cad")
    build(False)
    groups = {}
    for ob in bpy.data.objects:
        if ob.type == "MESH" and ob.name != "Plane":
            groups.setdefault(ob.name.split("~")[0], []).append(ob)
    for g, obs in groups.items():
        bpy.ops.object.select_all(action="DESELECT")
        for ob in obs:
            ob.select_set(True)
        bpy.ops.wm.stl_export(filepath=os.path.join(out, g + ".stl"), export_selected_objects=True, global_scale=1.0)
    print("stl groups", len(groups))


if "--turntable" in ARGS:
    sc = build(True)
    piv = bpy.data.objects.new("pivot", None); sc.collection.objects.link(piv)
    cam = camera(sc, (3.0, -3.0, 2.6), (0, 0.05, -0.05), lens=50)
    cam.parent = piv
    sc.frame_start, sc.frame_end, sc.render.fps = 1, 120, 24
    piv.rotation_euler = (0, 0, 0); piv.keyframe_insert("rotation_euler", frame=1)
    piv.rotation_euler = (0, 0, 2 * math.pi); piv.keyframe_insert("rotation_euler", frame=121)
    try:
        for fc in piv.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
    except Exception as e:
        print("linear keys not set:", e)
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.filepath = os.path.join(ARGS[ARGS.index("--turntable") + 1], "f_")
    bpy.ops.render.render(animation=True)
elif "--hero" in ARGS:
    # one presentation hero image: lids open, low three-quarter view toward PM2, focus on the wafer on the blade
    sc = build(True)
    world = sc.world.node_tree.nodes["Background"]
    world.inputs[1].default_value = 0.35
    ld = bpy.data.lights.new("rim", "AREA"); ld.energy = 180; ld.size = 3; ld.color = (0.85, 0.9, 1.0)
    lo = bpy.data.objects.new("rim", ld); lo.location = (-2.5, 3.5, 2.2)
    sc.collection.objects.link(lo)
    lo.rotation_euler = (Vector((0, 0, 0)) - Vector(lo.location)).to_track_quat("-Z", "Y").to_euler()
    focus = (REACH * math.cos(PHI), REACH * math.sin(PHI), META["z_tp_m"])
    cam = camera(sc, (2.45, -2.25, 1.75), (0.0, 0.12, -0.28), lens=30)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (Vector(focus) - cam.location).length
    cam.data.dof.aperture_fstop = 4.0
    sc.cycles.samples = 160
    shot(sc, "cad_hero_1920x1080", (1920, 1080))
elif "--top" in ARGS:
    sc = build(True)
    camera(sc, (0, 0.05, 8), (0, 0.05, 0), ortho=4.6)
    sc.camera.rotation_euler = (0, 0, 0)
    shot(sc, "cad_top_raw_1920x1080", (1920, 1080))
    camera(sc, (0, 0.05, 8), (0, 0.05, 0), ortho=2.6)
    sc.camera.rotation_euler = (0, 0, 0)
    shot(sc, "cad_top_raw_1080x1080", (1080, 1080))
else:
    sc = build(False)
    camera(sc, (4.6, 3.6, 3.4), (0, -0.45, -0.1), lens=42)
    shot(sc, "cad_iso_overview_1920x1080", (1920, 1080))
    camera(sc, (4.4, 3.6, 3.8), (0, -0.45, -0.1), lens=32)
    shot(sc, "cad_iso_overview_1080x1080", (1080, 1080))
    sc = build(True)
    camera(sc, (2.9, -3.0, 2.9), (0, 0.05, -0.05), lens=50)
    shot(sc, "cad_iso_open_1920x1080", (1920, 1080))
    camera(sc, (2.6, -2.7, 3.0), (0, 0.05, 0.0), lens=42)
    shot(sc, "cad_iso_open_1080x1080", (1080, 1080))
    camera(sc, (0, 0.05, 8), (0, 0.05, 0), ortho=4.6)       # ortho_scale is the view width in metres (see label_top.py)
    sc.camera.rotation_euler = (0, 0, 0)
    shot(sc, "cad_top_raw_1920x1080", (1920, 1080))
    camera(sc, (0, 0.05, 8), (0, 0.05, 0), ortho=2.6)
    sc.camera.rotation_euler = (0, 0, 0)
    shot(sc, "cad_top_raw_1080x1080", (1080, 1080))
    camera(sc, (0.95, -0.55, 0.95), (0.02, 0.33, 0.08), lens=40)
    shot(sc, "cad_robot_closeup_1920x1080", (1920, 1080))
    camera(sc, (0.85, -0.5, 1.0), (0.02, 0.33, 0.08), lens=34)
    shot(sc, "cad_robot_closeup_1080x1080", (1080, 1080))
    export_stl()
