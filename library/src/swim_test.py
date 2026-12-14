"""Headless swim test: append rigged Tock from library.blend, drive it with toonreel.swim.animate_fish on an
S-curve with a burst and a glide, render a Workbench loop from above at 3/4.
Run: blender -b --factory-startup --python swim_test.py -- <project> <library.blend> <outdir>"""
import math
import sys

import bpy
from mathutils import Vector

proj, lib, out = sys.argv[sys.argv.index("--") + 1:][:3]
sys.path.insert(0, proj)
from toonreel.swim import animate_fish  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene
with bpy.data.libraries.load(lib, link=False) as (src, dst):
    dst.collections = ["char_koi_tock"]
col = dst.collections[0]
scene.collection.children.link(col)
rig = next(o for o in col.objects if o.type == "ARMATURE")
for o in col.objects:
    o.hide_render = o.type == "ARMATURE"
L = rig["length"]

F0, F1 = 1, 96


def pos(f):
    t = (f - F0) / (F1 - F0)
    return Vector((-1.2 + 2.4 * t, 0.45 * math.sin(t * math.tau), 0.0))


def speed(f):
    t = (f - F0) / (F1 - F0)
    def ease(a, b):
        x = min(1.0, max(0.0, (t - a) / (b - a)))
        return x * x * (3 - 2 * x)
    return 1.6 - 0.6 * ease(0.22, 0.38) - 0.5 * ease(0.58, 0.75)   # burst -> cruise -> glide, eased


animate_fish(rig, None, L, F0, F1, pos, lambda f: (1, 1, 1), speed, seed=1)

# Ground plane for scale/shadow reading
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, -0.25))
scene.render.engine = "BLENDER_WORKBENCH"
sh = scene.display.shading
sh.light, sh.color_type = "STUDIO", "MATERIAL"
sh.show_cavity, sh.show_object_outline, sh.show_shadows = True, True, True
scene.render.resolution_x, scene.render.resolution_y = 640, 400
scene.render.fps = 24
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 45
for f in range(F0, F1 + 1):                    # soft follow cam: tracks a smoothed point near the fish
    c = sum((pos(g) for g in range(max(F0, f - 6), min(F1, f + 6) + 1)), Vector()) / (min(F1, f + 6) - max(F0, f - 6) + 1)
    cam.location = c + Vector((0.3, -1.3, 1.1))
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
scene.frame_start, scene.frame_end = F0, F1
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = out + "/swim_####"
bpy.ops.render.render(animation=True)
print("SWIM ok")
