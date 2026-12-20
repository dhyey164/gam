import sys, os, bpy
H = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, H)
import h1_common as C
C.build_materials()
import h1_hand_bm as HB
col = bpy.context.scene.collection
with bpy.data.libraries.load(os.path.join(H, "hand_src.blend"), link=False) as (a, b):
    b.meshes = ["hand_src"]
me = b.meshes[0]
co, _ = HB.mesh_np(me)
ch = HB.shift(me, HB.chains_from_seeds(co), HB.wrist_point(co))
for side in ("R", "L"):
    rig, ob = HB.hand(col, me, ch, side)
    sl = bpy.data.objects[f"sleeve.{side}"]
    acts = [a for a in bpy.data.actions if a.name.endswith("." + side) and a.name.startswith("pose_")]
    print("CLIP", side, HB.sleeve_clip_report(rig, ob, sl, acts))
