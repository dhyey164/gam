"""Builds the full H1 set into H1_LastHouse.blend (run headless; argv: -- <h1 dir> <blockout_v3.blend>)."""
import json, math, os, random, sys, time, traceback
H = sys.argv[sys.argv.index("--") + 1]
BLOCK = sys.argv[sys.argv.index("--") + 2]
sys.path.insert(0, H)
import bpy
from mathutils import Matrix, Vector
import h1_common as C, h1_heroes as Hh, h1_kit as K, h1_scene as S, h1_hand_bm as HB, h1_hand as HH
t0 = time.time()
try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30
    sc.frame_start, sc.frame_end = 1, 1326
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    C.build_materials(); S.extra_materials()
    cam_json = json.load(open(os.path.join(H, "cam_v3.json")))
    cols = {n: C.coll(n) for n in ("Z0_World", "Z1_Porch", "Z2_Hall", "Z3_Kitchen", "Z4_Stairs", "Z5_Basement", "Z6_Van", "FP_Hands", "CAMERA")}
    S.world(cols["Z0_World"])
    S.house(cols["Z1_Porch"]); S.porch(cols["Z1_Porch"])
    S.hall(cols["Z2_Hall"])
    img, n = S.prints_mask(cam_json)
    S.dust_layer(cols["Z2_Hall"], img)
    print("PRINTS", n)
    S.kitchen_shell(cols["Z3_Kitchen"], "kit", S.F, 2.7, True)
    up = S.kitchen_kit(cols["Z3_Kitchen"], "kit", S.F, True)
    root, hinge, lid, ring = Hh.hatch(cols["Z3_Kitchen"], (1.3, 5.4, S.F), "dusty", "hatch", size=(1.6, 0.8), rot_z=math.radians(-90))
    S.stairs(cols["Z4_Stairs"])
    S.kitchen_shell(cols["Z5_Basement"], "base", S.B, 2.6, False)
    bs = S.kitchen_kit(cols["Z5_Basement"], "base", S.B, False)
    bpy.context.view_layer.update()
    # the lit stove: flame FX + light on each burner ring; a pot on the back burner with a rattling lid
    for i, r in enumerate(bs["rings"]):
        p = r.matrix_world.translation
        C.empty(f"FX_flame_burner_{i + 1}", cols["Z5_Basement"], (p.x, p.y, p.z + 0.03), kind="CONE", size=0.04)
    rp = bs["rings"][-1].matrix_world.translation
    import bmesh
    bm = bmesh.new()
    C.lathe(bm, [(0.0, 0.0), (0.105, 0.0), (0.11, 0.01), (0.11, 0.14), (0.115, 0.145)], 32, 0, cap=False)
    C.cyl(bm, (0.11, 0, 0.11), (0.17, 0, 0.115), 0.012, 10, 1)
    C.cyl(bm, (-0.11, 0, 0.11), (-0.17, 0, 0.115), 0.012, 10, 1)
    pot = C.obj("base_pot", bm, ["PBR_steel_dark", "PBR_rubber"], cols["Z5_Basement"], loc=(rp.x, rp.y, rp.z + 0.035), smooth=40)
    pot.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.003
    bm = bmesh.new()
    C.lathe(bm, [(0.0, 0.035), (0.03, 0.03), (0.11, 0.008), (0.118, 0.0)], 32, 0)
    C.cyl(bm, (0, 0, 0.033), (0, 0, 0.055), 0.012, 12, 1)
    pl = C.obj("base_pot_lid", bm, ["PBR_steel_dark", "PBR_plastic_dark"], cols["Z5_Basement"], loc=(0, 0, 0.145), smooth=40, parent=pot)
    pl["anim"] = "lid rattles on the boil: small location Z hops"
    C.empty("FX_steam_pot", cols["Z5_Basement"], (0, 0, 0.2), parent=pot, kind="CONE", size=0.05)
    C.empty("LIGHT_base_stove_flame", cols["Z5_Basement"], (rp.x - 0.1, rp.y, rp.z + 0.1), kind="SPHERE", size=0.06)
    tx, ty, zt = -0.9, 6.9, S.B + 0.772
    Hh.place_settings(cols["Z5_Basement"], [(tx - 0.42, ty, zt, -math.pi / 2), (tx + 0.42, ty, zt, math.pi / 2),
                                            (tx, ty - 0.25, zt, 0.0), (tx, ty + 0.25, zt, math.pi)], random.Random(5), "base_plate")
    S.corridor(cols["Z5_Basement"])
    import h1_van as V
    fifth = V.van(cols["Z6_Van"])
    # the camera
    cam = S.bring_camera(BLOCK, cols["CAMERA"])
    sc.camera = cam
    # hands (Blender Studio CC0 base mesh)
    with bpy.data.libraries.load(os.path.join(H, "hand_src.blend"), link=False) as (a, b):
        b.meshes = ["hand_src"]
    me = b.meshes[0]
    co, _ = HB.mesh_np(me)
    ch = HB.shift(me, HB.chains_from_seeds(co), HB.wrist_point(co))
    rigR, obR = HB.hand(cols["FP_Hands"], me, ch, "R")
    rigL, obL = HB.hand(cols["FP_Hands"], me, ch, "L")
    trk = cam_json["tracks"]
    frames = range(1, 1327)
    S.bake_track(rigR, trk["Glove"], frames)
    rigR.animation_data.action = bpy.data.actions.new("hand_anim.R")
    for t, pname in S.HAND_BEATS:
        S.apply_pose(rigR, "R", HH.POSES[pname], S.sec(t))
    S.bake_track(rigR, trk["Glove"], frames)
    rigL.parent = cam
    rigL.matrix_parent_inverse = Matrix()
    rigL.location = (-0.3, -0.48, -0.42)
    rigL.rotation_euler = (math.radians(-90), 0, math.radians(8))
    rigL.animation_data.action = bpy.data.actions["pose_torch.L"]
    tr = Hh.torch(cols["FP_Hands"], (0, 0, 0), "torch")
    tr.parent = rigL; tr.parent_type = "BONE"; tr.parent_bone = "hand.L"
    tr.location = (0.0, -0.03, -0.035)
    tr.rotation_euler = (0, 0, math.radians(90))
    plan = Hh.floor_plan(cols["FP_Hands"], (0, 0, 0), "floor_plan")
    planM = Matrix(((0, -1, 0, 0), (0, 0, -1, 0), (1, 0, 0, 0), (0, 0, 0, 1)))
    S.bake_track(plan, trk["Plan"], frames, planM)
    dev = Hh.meter_reader(cols["Z6_Van"], (0, 0, 0), "meter_reader")
    S.bake_track(dev, trk["Device"], frames, Matrix.Rotation(math.radians(-90), 4, "X"))
    # basement props = linked duplicates of the upstairs kit (shared mesh, clean materials on the object slots)
    linked = 0
    for ob in list(cols["Z5_Basement"].all_objects):
        if ob.type != "MESH" or not ob.name.startswith("base_"):
            continue
        up = bpy.data.objects.get("kit_" + ob.name[5:].replace("_RIG", ""))
        if not up or up.type != "MESH" or any(k in ob.name for k in ("wall", "floor", "ceiling", "skirting", "splash", "doorway")):
            continue
        if len(up.data.vertices) != len(ob.data.vertices) or len(up.data.polygons) != len(ob.data.polygons):
            continue
        mats = [sl.material for sl in ob.material_slots]
        old = ob.data
        ob.data = up.data
        for i, sl in enumerate(ob.material_slots):
            sl.link = "OBJECT"
            sl.material = mats[i] if i < len(mats) else None
        if old.users == 0:
            bpy.data.meshes.remove(old)
        linked += 1
    print("LINKED", linked)
    S.animate()
    for m in bpy.data.materials:
        if any(k in m.name for k in ("glass", "windscreen", "PBR_water")) and hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    # the delivery file
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(H, "H1_LastHouse.blend"), compress=True)
    print("SAVED objects", len(bpy.data.objects), "t", round(time.time() - t0, 1))
except Exception:
    traceback.print_exc()
