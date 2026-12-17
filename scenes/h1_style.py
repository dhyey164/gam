"""Bodycam Files H1 "The Last House on My Route": STYLED stage (styleframes, then the render).

A subclass of the approved blockout v3 (scenes/h1_bodycam_v2.py: same set, events, glove, timing and the
body-locked POV camera), so every QA check keeps holding. Only the look changes, to the horror direction the owner
approved in the "Last Tube" test: realistic-leaning materials (grime, dust, wood grain, wet ground), real light
(EEVEE) and night. Story lighting:
  outside   night, rain, a dim cool moon; the porch bulb is dead; his chest torch is the main light
  upstairs  dark and cold: only the torch, our breath and the dust in its beam
  basement  warm: a bulb over the table, the blue gas flame, steam lit from above; it spills up through the hatch
  van       the torch off; the lit windows across the street, the meter reader's green screen, the dash glow
The bodycam finish (HUD, desaturation, vignette, REC wake-up, whip blur) is toonreel/bodycam.py on top.

    .venv/bin/python -m toonreel.qa --scene scenes/h1_style.py --audio out/h1/mix_dc.wav
    .venv/bin/python scenes/h1_style.py --stills 20,100,170,280 --scale 50 --out out/h1/styleframes
Locally (Blender 5.2):  blender -b -P scenes/h1_style.py -- --scale 50 --out out/h1/style50
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h1_bodycam_v1 as v1  # noqa: E402
import h1_bodycam_v2 as v2  # noqa: E402
from h1_bodycam_v2 import *  # noqa: E402,F401,F403  (QA lists, FPS, FRAMES, set constants)
from h1_bodycam_v2 import B, CUT, F, FRAMES, Z0  # noqa: E402

import bpy  # noqa: E402

from toonreel.toon import action_fcurves  # noqa: E402

TORCH = (1.0, 0.9, 0.78)
WARM = (1.0, 0.62, 0.32)


# ------------------------------------------------------------------ materials
def _nt(m):
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return nt, out


def _noise(nt, scale, detail=6.0, rough=0.6, coord="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = rough
    nt.links.new(tc.outputs[coord], nz.inputs["Vector"])
    return nz


def _ramp(nt, fac, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
    els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        e = els.new(p)
        e.color = (*c, 1)
    nt.links.new(fac, r.inputs["Fac"])
    return r


def _shade(m, base, rough=0.75, metal=0.0, grime=0.35, scale=6.0, fine=None, alpha=None, emit=None, estr=0.0):
    """a principled surface whose colour wanders with a grime noise (and a fine grain on top): never flat (C18)"""
    nt, out = _nt(m)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    nz = _noise(nt, scale)
    dark = tuple(c * (1 - grime) for c in base)
    lite = tuple(min(1.0, c * (1 + grime * 0.35)) for c in base)
    r = _ramp(nt, nz.outputs["Fac"], [(0.3, dark), (0.55, base), (0.8, lite)])
    col = r.outputs["Color"]
    if fine:                                            # fine grain (wood, carpet, paper fibre)
        fz = _noise(nt, fine, 2.0, 0.5)
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 0.35
        nt.links.new(col, mx.inputs["A"])
        nt.links.new(fz.outputs["Color"], mx.inputs["B"])
        col = mx.outputs["Result"]
    nt.links.new(col, p.inputs["Base Color"])
    # roughness wanders too (wet patches, worn spots)
    rr = _ramp(nt, nz.outputs["Fac"], [(0.2, (max(0.05, rough - 0.25),) * 3), (0.8, (min(1.0, rough + 0.1),) * 3)])
    nt.links.new(rr.outputs["Color"], p.inputs["Roughness"])
    if emit is not None:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = estr
    if alpha is not None:
        p.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    return p


LOOK = {   # material -> (rough, metal, grime, noise scale, fine grain)
    "ground": (0.9, 0, 0.45, 3, 40), "road": (0.35, 0, 0.5, 4, 60), "grass": (0.85, 0, 0.5, 8, 90),
    "wall": (0.85, 0, 0.4, 2.5, 30), "wallin": (0.9, 0, 0.45, 2.0, 25), "trim": (0.6, 0, 0.3, 5, None),
    "roof": (0.8, 0, 0.4, 4, 50), "deck": (0.55, 0, 0.45, 3, 70), "floor": (0.7, 0, 0.4, 3, 70),
    "dust": (0.95, 0, 0.3, 1.5, 120), "print": (0.9, 0, 0.3, 12, 120), "door": (0.6, 0, 0.45, 3, 80),
    "metal": (0.4, 0.8, 0.35, 8, None), "dial": (0.4, 0, 0.15, 10, None), "needle": (0.4, 0, 0.1, 20, None),
    "mail": (0.8, 0, 0.35, 9, 200), "glove": (0.55, 0, 0.25, 10, 80), "sleeve": (0.8, 0, 0.3, 8, 150),
    "stove": (0.45, 0.1, 0.4, 5, None), "wood": (0.6, 0, 0.4, 4, 90), "fridge": (0.4, 0, 0.35, 4, None),
    "plate": (0.25, 0, 0.1, 6, None), "food": (0.6, 0, 0.35, 20, 60), "paper": (0.8, 0, 0.15, 6, 200),
    "ink": (0.6, 0, 0.1, 10, None), "warm": (0.55, 0, 0.35, 4, 90), "warmwall": (0.8, 0, 0.35, 2.5, 30),
    "warmfloor": (0.6, 0, 0.4, 3, 80), "van": (0.35, 0.3, 0.25, 4, None), "seat": (0.85, 0, 0.3, 10, 150),
    "dash": (0.6, 0, 0.25, 6, 80), "device": (0.5, 0, 0.2, 8, None), "bulb": (0.2, 0, 0.2, 10, None),
    "moth": (0.9, 0, 0.3, 15, None), "winoff": (0.08, 0, 0.2, 3, None), "cut": (0.7, 0, 0.3, 4, None),
    "flap": (0.4, 0.8, 0.35, 8, None),
}


def stylize():
    for m in list(bpy.data.materials):
        if m.name.startswith("Ink"):
            continue
        base = tuple(m.diffuse_color[:3])
        n = m.name.split(".")[0]
        if n == "winlit" or m.name.startswith("Win") and m.animation_data:
            p = _shade(m, (0.05, 0.05, 0.06), 0.1, 0, 0.2, 3, emit=(1.0, 0.72, 0.38), estr=0.0)
            _key_glow(m, p)
            continue
        if n == "winlit":
            _shade(m, base, 0.3, emit=(1.0, 0.72, 0.38), estr=6.0)
        elif n == "flame":
            _shade(m, (0.2, 0.35, 1.0), 0.5, 0, 0.2, 30, emit=(0.25, 0.5, 1.0), estr=25.0)
        elif n == "screen":
            _shade(m, base, 0.3, 0, 0.1, 30, emit=(0.4, 1.0, 0.55), estr=3.0)
        elif n == "steam":
            _shade(m, (0.85, 0.86, 0.88), 0.9, 0, 0.2, 20, alpha=0.22)
        elif n == "rain":
            _shade(m, (0.8, 0.85, 0.95), 0.2, 0, 0.1, 30, alpha=0.28)
        else:
            r, mt, g, s, fn = LOOK.get(n, (0.7, 0, 0.35, 4, None))
            _shade(m, base, r, mt, g, s, fn)


def _key_glow(m, p):
    """windows that light up in the story: copy the blockout's colour keys onto the emission strength"""
    ad = m.animation_data
    if not ad or not ad.action:
        return
    frames = sorted({int(k.co.x) for fc in action_fcurves(ad.action) for k in fc.keyframe_points})
    if len(frames) < 2:
        return
    s = p.inputs["Emission Strength"]
    s.default_value = 0.0
    s.keyframe_insert("default_value", frame=frames[0])
    s.default_value = 6.0
    s.keyframe_insert("default_value", frame=frames[-1])


# ------------------------------------------------------------------ light
def _light(name, kind, loc, energy, color, size=0.1, parent=None, rot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy, ld.color = energy, color
    if kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if rot:
        o.rotation_euler = rot
    if parent:
        o.parent = parent
    return o


def light_rig(s):
    scene = bpy.context.scene
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.012, 0.016, 0.03, 1)
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")        # a thin damp haze: the torch beam shows in it
    vol.inputs["Density"].default_value = 0.012
    vol.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    moon = _light("Moon", "SUN", (0, 0, 20), 0.06, (0.6, 0.7, 1.0), rot=(0.9, 0.2, 2.6))
    moon.data.angle = 0.05
    # the chest torch: a spot on the bodycam, a little right of the lens; off once he's back in the van
    torch = _light("Torch", "SPOT", (0.1, -0.08, 0.02), 180.0, TORCH, 0.03, parent=s.cam)
    torch.data.spot_size, torch.data.spot_blend = 1.0, 0.65
    torch.data.energy = 180.0
    torch.data.keyframe_insert("energy", frame=CUT - 1)
    torch.data.energy = 0.0
    torch.data.keyframe_insert("energy", frame=CUT)
    for fc in action_fcurves(torch.data.animation_data.action):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"
    # the basement: a bare bulb over the table, the gas flame, a little bounce on the stairs
    _light("BaseBulb", "POINT", (-0.9, 6.9, B + 2.3), 220.0, WARM, 0.08)
    _light("BaseFlame", "POINT", (2.25, 6.8, B + 1.02), 25.0, (0.35, 0.55, 1.0), 0.05)
    _light("BaseBounce", "POINT", (1.3, 6.0, B + 1.2), 40.0, WARM, 0.4)
    # the van: dash glow, the device screen, the lit house across the street (its windows carry the emission)
    _light("DashGlow", "POINT", (-0.6, -12.3, Z0 + 1.05), 1.5, (0.5, 0.7, 1.0), 0.2)
    _light("HouseSpill", "AREA", (0.0, -3.0, Z0 + 2.5), 0.0, WARM, 3.0, rot=(1.57, 0, 3.14))
    hs = bpy.data.lights["HouseSpill"]
    hs.energy = 0.0
    hs.keyframe_insert("energy", frame=v1.T(54.2))
    hs.energy = 120.0
    hs.keyframe_insert("energy", frame=v1.T(54.2) + 20)


class Scene(v2.Scene):
    def build(self):
        super().build()
        stylize()
        light_rig(self)


QA_FLAT_OK = ()


def setup_render(scene, width=1080, height=1920, fps=30, samples=24):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.fps = fps
    scene.eevee.taa_render_samples = samples
    scene.eevee.use_shadows = True
    scene.eevee.volumetric_tile_size = "8"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.6
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/h1/style50")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=50)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--meta", default=None)
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=v1.FPS, samples=a.samples)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    if a.meta:
        v2.export_meta(a.meta, s)
        return
    os.makedirs(a.out, exist_ok=True)
    if a.stills:
        for f in [int(x) for x in a.stills.split(",")]:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(os.path.abspath(a.out), f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        return
    scene.frame_start, scene.frame_end = a.start, a.end
    scene.render.filepath = os.path.join(os.path.abspath(a.out), "")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
