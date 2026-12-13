"""Thumbnail still for igloo short #16: the builder mid-swing, the dome rising, a low hero camera.
    .venv/bin/python render/igloo_thumb.py -- --frame F --cam x,y,z,tx,ty,tz,lens --out path.png [--scale 100]
The composite (speed lines, title) is done afterwards by render/igloo_thumb_comp.py."""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bpy
from mathutils import Vector
import importlib.util
spec = importlib.util.spec_from_file_location("igloo_style", os.path.join(os.path.dirname(__file__), "..", "scenes", "igloo_style.py"))
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--frame", type=int, required=True)
ap.add_argument("--cam", default=None)
ap.add_argument("--out", required=True)
ap.add_argument("--scale", type=int, default=50)
ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--roll", type=float, default=0.0)
ap.add_argument("--yaw", type=float, default=None)
ap.add_argument("--mask", action="store_true")
ap.add_argument("--info", action="store_true")
a = ap.parse_args(argv)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
S.setup_render(scene, fps=S.FPS, samples=a.samples)
scene.render.resolution_percentage = a.scale
s = S.Scene(); s.build()
if a.info:
    print("TBUILD", s.t_build[:60]); print("BEATS", S.B.B_CUT, S.B.B_STACK, S.B.B_SPIRAL, S.B.B_KEY)
scene.frame_set(a.frame)
if a.info:
    for nm, r in s.rigs.items(): print("RIG", nm, tuple(round(c, 2) for c in r["root"].matrix_world.translation))
    print("CAM", tuple(round(c, 2) for c in s.cam.matrix_world.translation), s.cam.data.lens)
if a.cam:
    v = [float(t) for t in a.cam.split(",")]
    s.cam.animation_data_clear(); s.cam.data.animation_data_clear()
    if s.cam.parent: s.cam.parent = None
    s.cam.constraints.clear() if hasattr(s.cam, "constraints") else None
    s.cam.location = v[:3]
    import math
    from mathutils import Quaternion
    q = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y")
    s.cam.rotation_euler = (q @ Quaternion((0, 0, 1), math.radians(a.roll))).to_euler()   # dutch angle
    s.cam.data.lens = v[6]
    for f in range(1, S.FRAMES + 2, 2):                  # drop the shot's ink keys: ink follows this camera
        try:
            scene.keyframe_delete('["ink"]', frame=f)
        except RuntimeError:
            pass
    d = (Vector(v[:3]) - S.FOCUS).length
    scene["ink"] = max(1.0, min(8.0, (d / v[6]) / (3.0 / 28.0)))
    scene.frame_set(a.frame)
if a.yaw is not None:                                  # turn the builder toward the lens (3/4 view)
    import math
    root = s.rigs["Builder"]["root"]
    for f in range(1, S.FRAMES + 2):
        try:
            root.keyframe_delete("rotation_euler", frame=f)
        except RuntimeError:
            pass
    root.rotation_euler = (0, 0, math.radians(a.yaw))
    scene.frame_set(a.frame)
if a.mask:                                             # white silhouette of the builder on black (for the composite)
    keep = {o.name for o in s.rigs["Builder"]["root"].children_recursive} | {s.rigs["Builder"]["root"].name}
    white = bpy.data.materials.new("MaskWhite"); white.use_nodes = True
    nt = white.node_tree; nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (1, 1, 1, 1)
    outn = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], outn.inputs["Surface"])
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVE", "FONT") and o.name not in keep:
            o.hide_render = True
            if o.animation_data:
                o.animation_data_clear(); o.hide_render = True
        elif o.name in keep and o.type == "MESH":
            for m in o.modifiers:
                m.show_render = False
            for i in range(len(o.material_slots)):
                o.material_slots[i].link = "OBJECT"; o.material_slots[i].material = white
    w = bpy.data.worlds.new("MaskWorld"); scene.world = w
    w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
    scene.render.use_compositing = False
scene.render.filepath = os.path.abspath(a.out)
bpy.ops.render.render(write_still=True)
