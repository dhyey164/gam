import bpy
from mathutils.bvhtree import BVHTree
sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
skip = ("hand.", "sleeve.", "floor_plan", "meter_reader", "torch", "dust_layer")
trees = []
for o in sc.objects:
    if o.type != "MESH" or any(k in o.name for k in skip) or o.users_collection[0].name in ("FP_Hands", "CAMERA"):
        continue
    if o.animation_data or (o.parent and o.parent.animation_data):
        continue
    e = o.evaluated_get(dg)
    trees.append((o.name, BVHTree.FromObject(e, dg)))   # world? FromObject is local -> transform below
cam = sc.camera
near = {}
for f in range(1, 1327, 3):
    sc.frame_set(f)
    p = cam.matrix_world.translation
    for name, t in trees:
        o = sc.objects[name]
        lp = o.matrix_world.inverted() @ p
        hit = t.find_nearest(lp, 0.12)
        if hit[0] is not None:
            d = ((o.matrix_world @ hit[0]) - p).length
            if d < 0.08:
                k = name
                near.setdefault(k, []).append((f, round(d, 3)))
for k, v in near.items():
    print("CAMNEAR", k, v[:4], len(v))
w = sc.objects["van_steering_wheel"]
n = w.matrix_world.to_3x3().col[2].normalized()
print("WHEEL normal", tuple(round(x, 2) for x in n), "toward driver(-Y) & up:", n.y < -0.3 and n.z > 0.3)
