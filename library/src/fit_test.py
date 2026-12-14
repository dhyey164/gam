"""Fit test: the koi v3 yard on top of kit_pond_shaft, grey Workbench stills.

Run: blender -b --python fit_test.py -- <project_root> <library.blend> <out_dir> <frame>
Builds the koi v3 scene, removes what the kit replaces (everything below the pond, the liner floor,
the neighbourhood outside the yard), appends kit_pond_shaft and renders two stills.
"""
import json
import os
import sys

import bpy
from mathutils import Vector

root, lib, out, frame = sys.argv[sys.argv.index("--") + 1:][:4]
frame = int(frame)
sys.path[:0] = [root, os.path.join(root, "scenes")]
os.chdir(root)
import koi_v3 as kv  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
kv.setup_render(scene, fps=kv.FPS, samples=1)
s = kv.Scene()
s.build()
scene.frame_set(frame)

PD = kv.PD
removed, kept_low = [], []
for o in list(bpy.data.objects):
    if o.type not in {"MESH", "CURVE"}:
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    zmin = min(v.z for v in bb)
    cx = sum(v.x for v in bb) / 8
    cy = sum(v.y for v in bb) / 8
    xmin, xmax = min(v.x for v in bb), max(v.x for v in bb)
    ymin, ymax = min(v.y for v in bb), max(v.y for v in bb)
    outside = not (-5.6 < cx < 5.6 and -1.0 < cy < 7.8) or xmin < -8 or xmax > 8 or ymax > 11
    below = zmin < -PD - 0.06
    old_polish = o.name.startswith(("Stone", "FallRock", "Pad", "Lotus"))
    if outside or below or old_polish or o.name.startswith("LinerFloor"):
        removed.append(o.name + (" [wide]" if (xmin < -8 or xmax > 8 or ymax > 11) else ""))
        bpy.data.objects.remove(o, do_unlink=True)

with bpy.data.libraries.load(lib, link=False) as (src, dst):
    dst.collections = [n for n in src.collections if n in ("kit_pond_shaft", "kit_koi_rim", "kit_koi_falls", "kit_koi_lily")]
for c in dst.collections:
    scene.collection.children.link(c)
# Place kit lilies where koi_v3 had its pads; a flower on every other pad
lily = bpy.data.collections.get("kit_koi_lily")
if lily:
    pads = {o.name.split(".")[0]: o for o in lily.objects}
    spots = ((-1.4, 0.75, "lily_pad_l"), (1.2, 0.55, "lily_pad_m"), (-0.3, 1.25, "lily_pad_m"), (1.75, 1.0, "lily_pad_s"),
             (-1.95, 0.45, "lily_pad_s"), (0.45, 0.45, "lily_pad_l"))
    for i, (x, y, nm) in enumerate(spots):
        d = pads[nm].copy()
        scene.collection.objects.link(d)
        d.location = (x, y, kv.WATER_Z + 0.004)
        d.rotation_euler.z = i * 1.3
        if i % 2 == 0:
            f = pads["lily_flower" if i != 4 else "lily_bud"].copy()
            scene.collection.objects.link(f)
            f.location = (x + 0.04, y + 0.03, kv.WATER_Z + 0.02)
            f.scale = pads["lily_flower"].scale
    for o in list(lily.objects):
        o.hide_render = True

# Grey blockout look (pipeline stage 1): Workbench, single grey, outlines + cavity
scene.render.engine = "BLENDER_WORKBENCH"
sh = scene.display.shading
sh.light = "STUDIO"
sh.color_type = "SINGLE"
sh.single_color = (0.62, 0.62, 0.64)
sh.show_object_outline = True
sh.show_cavity = True
sh.cavity_type = "BOTH"
sh.background_type = "VIEWPORT"
sh.background_color = (0.10, 0.12, 0.18)
scene.world = scene.world or bpy.data.worlds.new("w")
scene.render.resolution_x, scene.render.resolution_y = 540, 960
scene.render.resolution_percentage = 100
scene.render.film_transparent = False

cam = bpy.data.objects.new("fit_cam", bpy.data.cameras.new("fit_cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_end = 2000


def shot(name, tgt, off, lens):
    cam.data.lens = lens
    cam.location = Vector(tgt) + Vector(off)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(out, name)
    bpy.ops.render.render(write_still=True)


# Diorama pose: corner-on (front cut face + right cut face), ~35 deg down, long lens
shot("fit_diorama.png", (0.0, 3.0, -17.0), (62, -70, 52), 55)
# Close-up where the pond, liner and lawn meet the shaft
shot("fit_join.png", (0.0, 0.6, -0.8), (5.5, -7.5, 4.0), 32)
# Close-up of the rim, lilies and waterfall from the front, slightly above (kit colours)
sh.color_type = "MATERIAL"
shot("fit_polish.png", (0.2, 1.4, 0.25), (1.8, -5.2, 2.6), 40)

with open(os.path.join(out, "fit_removed.json"), "w") as fh:
    json.dump(sorted(removed), fh, indent=0)
print("FIT removed", len(removed))
