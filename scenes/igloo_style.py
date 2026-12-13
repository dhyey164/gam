"""Igloo short #16, stage 3 (STYLED): the approved v4 blockout (scenes/igloo_v1.py) dressed in the anime look.

Same geometry, timing and camera as the blockout (so every QA check still holds), plus:
  - anime cel materials (toonreel.anime): cool blue shadows, screentone, rim light, ink outlines #141626 on
    characters and props, a soft ice-blue line on snow blocks, no ink on snow, water, glows or UI (design bible)
  - a painted gradient sky that ramps day <-> polar night with the story, a night tint, stars and a real aurora
  - snow strata on every cut face (fresh powder -> wind-packed -> firn -> blue glacier ice)
  - a frozen sea with cracks, ice boulders round the plateau foot, wind drifts on the snowfield
  - characters with faces (eyes, catchlights, blush, nose), open fur-ruffed hoods, parka hem trim, rounded limbs;
    a husky with ears, snout and eyes
  - a glowing soapstone lamp: point light + warm halo that ignites with the flame's squash-and-stretch
  - grade: contrast 1.08, saturation 1.12, vignette 0.2, grain 0.015, soft bloom on glows

Every added element and its meaning (C6): strata = the layers the blocks are cut from; boulders/drifts/stars =
static set dressing (no motion); halo + lamp light = the lamp's warmth, lit only while the flame burns.

    .venv/bin/python scenes/igloo_style.py --stills 1,122,250 --out out/igloo/style_stills     # styleframes (100%)
    .venv/bin/python scenes/igloo_style.py --meta out/igloo/meta_style.json
    .venv/bin/python scenes/igloo_style.py --scale 50 --out out/igloo/style50                 # preview render

Locally in Blender 5.2 (Windows):  blender -b -P scenes/igloo_style.py -- --scale 100 --out out/igloo/style100
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # noqa: I001
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import igloo_v1 as B  # noqa: E402
from igloo_v1 import *  # noqa: E402,F401,F403  (FPS, FRAMES, QA_* ... for toonreel.qa)
from toonreel.anime import Anime, gradient_sky  # noqa: E402
from toonreel.toon import action_fcurves, srgb  # noqa: E402

FPS, FRAMES = B.FPS, B.FRAMES
HIDE = B.HIDE
INK, INK_ICE = "#141626", "#7d98c4"

# base colours (design bible palette, tuned for snow scenes)
COL = {
    "snow": "#f4f8ff", "block": "#f7fbff", "cut": "#e6eefa", "cell": "#dfe8f4",
    "person": "#2f6db5", "kid": "#f2b53a", "skin": "#f3c4a0", "mitt": "#5a3d30",
    "dog": "#7a8496", "lamp": "#8e968c", "far": "#b8c8e2", "ice": "#4f78ad", "fur": "#d9b58c",
    "rug": "#c8553d", "cushion": "#f0c987", "wood": "#a8784f", "knife": "#c9d3de", "grain": "#ffffff",
}
TEX = {"fur": "grass", "wood": "wood", "lamp": "stone", "ice": "stone", "rug": "paint", "dog": "grass"}
SV = {"snow": 0.8, "block": 0.78, "far": 0.82, "grain": 0.8, "cut": 0.8, "cell": 0.8}
GLOW = {   # emission (no ink), never flat (C18): core, mid, edge colours (centre of a tube/puff -> its rim), strength
    "flame": (("#fffbe0", "#ffd35a", "#ff8a1f"), 2.6), "cold": (("#d8f6ff", "#4fb0ff", "#1d55d0"), 1.5),
    "warm": (("#fffbe6", "#ffd27a", "#ff9a52"), 1.35), "heat": (("#ffd9a8", "#ff6a3c", "#c8202a"), 1.6),
    "heatring": (("#ffe0a0", "#ff8a3c", "#e0402a"), 1.6), "wind": (("#ffffff", "#a8ddff", "#4a8fe0"), 1.2),
    "xray": (("#f0ffff", "#7fe3ff", "#2a9ee0"), 2.2), "glow": (("#fff0c0", "#ffd27a", "#ff9a3a"), 1.6),
    "flake": (("#ffffff", "#e6f4ff", "#a9cdf5"), 1.3),
    "spark": (("#ffe9a0", "#ffb22e", "#ff7614"), 5.0),     # rmxlmpqqh: tiny hot cores; the grade's bloom adds the halo
}
SKY = {"day": ("#4f86d4", "#dcefff"), "night": ("#0a1431", "#35538f")}
FOCUS = Vector((B.CX, 0.8, 0.6))                        # the subject: the igloo and the family (C17)
LAMP_AT = Vector((B.LAMP.x, B.LAMP.y, 0.3))
QA_FLAT_OK = ("Eye", "Shine", "Blush", "HuskyNose", "Stars")          # tiny decals: a flat colour is fine (C18)
QA_PARTICLES = ("WarmAir", "WarmSpark")                             # rmxlmpqqh: small sparks (C22)
QA_TWINS = [("FrontDome", r"Block\d+_(dome|key)$"), ("FrontArch", r"Block\d+_arch$")]   # rmxlmpqqh (C23)
NIGHT_TINT = "#b9c4ec"                                  # multiplies every cel material at night


def body_of(name):
    for n in ("Builder", "Partner", "Child"):
        if name.startswith(n):
            return n
    return None


# ------------------------------------------------------------------ mesh helpers
def _mesh(name, verts, faces, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = smooth
    return me


def ellipsoid_vf(c, r, seg=20, ring=12, open_cone=None):
    """ellipsoid; open_cone=(axis Vector, cos) drops the faces whose direction lies inside that cone (a hood)"""
    v, f = [], []
    v.append((c[0], c[1], c[2] - r[2]))
    for i in range(1, ring):
        th = math.pi * i / ring
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            v.append((c[0] + r[0] * math.sin(th) * math.cos(ph), c[1] + r[1] * math.sin(th) * math.sin(ph),
                      c[2] - r[2] * math.cos(th)))
    v.append((c[0], c[1], c[2] + r[2]))
    top = len(v) - 1

    def ix(i, j):
        return 1 + (i - 1) * seg + j % seg
    for j in range(seg):
        f.append((0, ix(1, j + 1), ix(1, j)))
    for i in range(1, ring - 1):
        for j in range(seg):
            f.append((ix(i, j), ix(i, j + 1), ix(i + 1, j + 1), ix(i + 1, j)))
    for j in range(seg):
        f.append((ix(ring - 1, j), ix(ring - 1, j + 1), top))
    if open_cone:
        ax, cs = open_cone
        cv = Vector(c)
        keep = []
        for fc in f:
            m = sum((Vector(v[k]) for k in fc), Vector()) / len(fc) - cv
            d = Vector((m.x / r[0], m.y / r[1], m.z / r[2])).normalized()
            if d.dot(ax) < cs:
                keep.append(fc)
        f = keep
    return v, f


def capsule_vf(lo, hi, seg=14, ring=8):
    """rounded capsule filling the box lo..hi along its longest axis"""
    ext = [hi[i] - lo[i] for i in range(3)]
    ax = max(range(3), key=lambda i: ext[i])
    o1, o2 = [i for i in range(3) if i != ax]
    r1, r2 = ext[o1] / 2, ext[o2] / 2
    rc = min(r1, r2)
    c1, c2 = (lo[o1] + hi[o1]) / 2, (lo[o2] + hi[o2]) / 2
    a0, a1 = lo[ax] + rc, hi[ax] - rc
    rows = []
    for i in range(ring + 1):                              # lower cap then upper cap
        th = math.pi * i / ring
        z = -math.cos(th)
        s = math.sin(th)
        rows.append(((a0 if i <= ring // 2 else a1) + rc * z, s))
    v, f = [], []
    for zc, s in rows:
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            p = [0, 0, 0]
            p[ax], p[o1], p[o2] = zc, c1 + r1 * s * math.cos(ph), c2 + r2 * s * math.sin(ph)
            v.append(tuple(p))
    for i in range(len(rows) - 1):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            f.append((a, b, b + seg, a + seg))
    f.append(tuple(range(seg))[::-1])
    n = len(rows) - 1
    f.append(tuple(n * seg + j for j in range(seg)))
    return v, f


def torus_vf(c, axis, R, r, seg=28, sides=8):
    axis = Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    w = axis.cross(u)
    v, f = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        d = u * math.cos(a) + w * math.sin(a)
        for j in range(sides):
            b = 2 * math.pi * j / sides
            p = Vector(c) + d * (R + r * math.cos(b)) + axis * (r * math.sin(b))
            v.append(tuple(p))
    for i in range(seg):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            a2, b2 = ((i + 1) % seg) * sides + j, ((i + 1) % seg) * sides + (j + 1) % sides
            f.append((a, b, b2, a2))
    return v, f


def bbox(o):
    xs = [v.co for v in o.data.vertices]
    lo = [min(p[i] for p in xs) for i in range(3)]
    hi = [max(p[i] for p in xs) for i in range(3)]
    return lo, hi


def swap_mesh(o, verts, faces, smooth=True):
    mats = list(o.data.materials)
    o.data = _mesh(o.name, verts, faces, smooth)
    for m in mats:
        o.data.materials.append(m)


def add_obj(name, verts, faces, parent=None, smooth=True, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, _mesh(name, verts, faces, smooth))
    bpy.context.scene.collection.objects.link(o)
    o.parent, o.location = parent, loc
    return o


# ------------------------------------------------------------------ styled scene
class Scene(B.Scene):
    def build(self):
        super().build()
        self.front_blocks()
        self.t = Anime(shadow_value=0.56, outline_color=INK, tone=0.08, rim=0.2)
        self.ts = Anime.__new__(Anime)                        # snow: same look, lighter screentone
        self.ts.shadow_value, self.ts._cache, self.ts.tint, self.ts.ink = 0.8, {}, self.t.tint, self.t.ink
        self.ts.tone, self.ts.rim = 0.035, 0.12
        self.smooth_puffs()
        self.ink_ice = self.t._make_outline_material(INK_ICE)
        self.ink_ice.name = "InkIce"
        self._far_navy(self.ink_ice)
        self.sky_and_light()
        self.detail_people()
        self.detail_husky()
        self.detail_set()
        self.lamp_glow()
        self.stars()
        self.restyle()
        self.aurora_v3()
        self.ink_scale()
        self.post_cel()

    # ---- sky, sun, night tint (same frames as the blockout's world colour keys; ramps >= 8 frames, C10)
    def sky_and_light(self):
        scene = bpy.context.scene
        w = scene.world
        w.use_nodes = True
        top, hor = gradient_sky(w, *SKY["night"])
        nt = srgb(NIGHT_TINT)
        keys = [(1, "night")]                     # v2 (review rmxli2nkp): polar night all the way through
        for f, st in keys:
            for sock, val in ((top, srgb(SKY[st][0])), (hor, srgb(SKY[st][1])),
                              (self.t.tint, nt if st == "night" else (1, 1, 1, 1))):
                sock.default_value = val
                sock.keyframe_insert("default_value", frame=f)
        self.sky_keys = keys
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy, sun.angle = 4.5, math.radians(1.5)
        so = bpy.data.objects.new("Sun", sun)
        scene.collection.objects.link(so)
        so.rotation_euler = (math.radians(48), 0, math.radians(-38))      # key light from front-left

    # ---- characters: faces, open hoods with fur ruffs, hem trim, rounded limbs
    def detail_people(self):
        for nm, rig in self.rigs.items():
            h = rig["h"]
            pel = rig["pel"]
            for part in ("UpArmL", "UpArmR", "ForeArmL", "ForeArmR", "ThighL", "ThighR", "ShinL", "ShinR"):
                o = bpy.data.objects[nm + part]
                swap_mesh(o, *capsule_vf(*bbox(o)))
            for side in "LR":
                o = bpy.data.objects[f"{nm}Boot{side}"]
                lo, hi = bbox(o)
                c = [(lo[i] + hi[i]) / 2 for i in range(3)]
                swap_mesh(o, *ellipsoid_vf(c, [(hi[i] - lo[i]) / 2 * 1.08 for i in range(3)], 14, 8))
                o = bpy.data.objects[f"{nm}Mitt{side}"]
                lo, hi = bbox(o)
                c = [(lo[i] + hi[i]) / 2 for i in range(3)]
                swap_mesh(o, *ellipsoid_vf(c, [(hi[i] - lo[i]) / 2 for i in range(3)], 14, 8))
            torso = bpy.data.objects[nm + "Torso"]
            for p in torso.data.polygons:
                p.use_smooth = True
            hood = bpy.data.objects[nm + "Hood"]                  # open hood: the face shows through
            hc = (-0.02 * h, 0, 0.66 * h)
            swap_mesh(hood, *ellipsoid_vf(hc, (0.15 * h,) * 3, 22, 12, (Vector((1, 0, 0.12)).normalized(), 0.62)))
            face = bpy.data.objects[nm + "Face"]
            swap_mesh(face, *ellipsoid_vf((0, 0, 0), (0.09 * h,) * 3, 18, 10))
            self.ruff = getattr(self, "ruff", [])
            fur = add_obj(nm + "Ruff", *torus_vf((0.088 * h, 0, 0.665 * h), (1, 0, 0.12), 0.112 * h, 0.03 * h), pel)
            hem = add_obj(nm + "Hem", *torus_vf((0, 0, -0.045 * h), (0, 0, 1), 0.19 * h, 0.03 * h, 24, 6), pel)
            for o in (fur, hem):
                o["style"] = "trim"
            # face (local to the pelvis): eyes with catchlights, blush, nose
            fx = 0.085 * h
            for s in (1, -1):
                e = add_obj(f"{nm}Eye{'L' if s > 0 else 'R'}",
                            *ellipsoid_vf((fx + 0.046 * h, s * 0.032 * h, 0.668 * h), (0.007 * h, 0.011 * h, 0.017 * h), 10, 6), pel)
                e["style"] = "eye"
                c = add_obj(f"{nm}Shine{'L' if s > 0 else 'R'}",
                            *ellipsoid_vf((fx + 0.052 * h, s * 0.029 * h, 0.676 * h), (0.003 * h, 0.004 * h, 0.005 * h), 6, 4), pel)
                c["style"] = "shine"
                b = add_obj(f"{nm}Blush{'L' if s > 0 else 'R'}",
                            *ellipsoid_vf((fx + 0.036 * h, s * 0.056 * h, 0.632 * h), (0.006 * h, 0.016 * h, 0.009 * h), 10, 6), pel)
                b["style"] = "blush"
            n = add_obj(nm + "Nose", *ellipsoid_vf((fx + 0.05 * h, 0, 0.646 * h), (0.009 * h, 0.009 * h, 0.008 * h), 8, 5), pel)
            n["style"] = "nose"

    def detail_husky(self):
        dog = bpy.data.objects["Husky"]
        for nm in ("HuskyBody", "HuskyHead"):
            o = bpy.data.objects[nm]
            lo, hi = bbox(o)
            swap_mesh(o, *ellipsoid_vf([(lo[i] + hi[i]) / 2 for i in range(3)], [(hi[i] - lo[i]) / 2 for i in range(3)], 18, 10))
        t = bpy.data.objects["HuskyTail"]
        lo, hi = bbox(t)
        swap_mesh(t, *capsule_vf(lo, [hi[0], hi[1], hi[2] + 0.03]))
        parts = [("HuskySnout", ellipsoid_vf((0.45, 0, 0.44), (0.075, 0.06, 0.048), 12, 8), "white"),
                 ("HuskyMask", ellipsoid_vf((0.40, 0, 0.45), (0.06, 0.09, 0.06), 12, 8), "white"),
                 ("HuskyBelly", ellipsoid_vf((0.02, 0, 0.24), (0.15, 0.11, 0.07), 12, 8), "white"),
                 ("HuskyNose", ellipsoid_vf((0.525, 0, 0.462), (0.018, 0.022, 0.016), 8, 5), "eye")]
        for s, sd in ((1, "L"), (-1, "R")):
            parts.append((f"HuskyEye{sd}", ellipsoid_vf((0.445, s * 0.048, 0.51), (0.01, 0.014, 0.017), 8, 5), "eye"))
            parts.append((f"HuskyShine{sd}", ellipsoid_vf((0.455, s * 0.046, 0.517), (0.004, 0.004, 0.005), 6, 4), "shine"))
            ear = [(0.33 - 0.035, s * 0.07 - 0.03, 0.56), (0.33 + 0.035, s * 0.07 - 0.03, 0.56),
                   (0.33 + 0.035, s * 0.07 + 0.03, 0.56), (0.33 - 0.035, s * 0.07 + 0.03, 0.56), (0.33, s * 0.075, 0.665)]
            parts.append((f"HuskyEar{sd}", (ear, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]), "dog"))
        for nm, (v, f), st in parts:
            o = add_obj(nm, v, f, dog, smooth=not nm.startswith("HuskyEar"))
            o["style"] = st

    # ---- set dressing: ice boulders at the plateau foot, wind drifts, sea floes (static: no motion, C6)
    def detail_set(self):
        r = random.Random(1616)
        n = 0
        edges = ([(B.GX0 - r.uniform(0.2, 1.6), r.uniform(B.GY0, B.GY1)) for _ in range(12)] +
                 [(B.GX1 + r.uniform(0.2, 1.6), r.uniform(B.GY0, B.GY1)) for _ in range(12)] +
                 [(r.uniform(B.GX0, B.GX1), B.GY1 + r.uniform(0.2, 1.8)) for _ in range(14)] +
                 [(r.uniform(B.GX0, B.GX1), B.GY0 - r.uniform(0.3, 1.8)) for _ in range(12)])
        for x, y in edges:                                       # C8: every boulder a different size and shape
            s = r.uniform(0.35, 1.25)
            v, f = ellipsoid_vf((0, 0, 0), (1, 1, 1), 7, 5)
            v = [(a * r.uniform(0.75, 1.25), b * r.uniform(0.75, 1.25), c * r.uniform(0.6, 1.1)) for a, b, c in v]
            o = add_obj(f"IceBoulder{n:02d}", v, f, smooth=False, loc=(x, y, B.SEA_Z + s * r.uniform(-0.1, 0.25)))
            o.scale = (s * r.uniform(0.9, 1.6), s * r.uniform(0.8, 1.3), s * r.uniform(0.6, 1.0))
            o.rotation_euler = (r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(0, 6.28))
            o["style"] = "boulder"
            n += 1
        for i in range(70):                                      # floes drifting nowhere: flat plates on the sea
            a = r.uniform(0, 6.28)
            d = r.uniform(11, 60)
            x, y = 0.5 + d * math.cos(a), 1.5 + d * math.sin(a) * 1.3
            if B.GX0 - 3 < x < B.GX1 + 3 and B.GY0 - 3 < y < B.GY1 + 3:
                continue
            k = r.randint(5, 8)
            R = r.uniform(0.8, 3.2)
            pts = [(R * r.uniform(0.6, 1.0) * math.cos(2 * math.pi * j / k), R * r.uniform(0.6, 1.0) * math.sin(2 * math.pi * j / k))
                   for j in range(k)]
            v = [(px, py, -0.12) for px, py in pts] + [(px * 0.95, py * 0.95, 0.08) for px, py in pts]
            f = [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)]
            o = add_obj(f"Floe{i:02d}", v, f, smooth=False, loc=(x, y, B.SEA_Z))
            o.rotation_euler.z = r.uniform(0, 6.28)
            o["style"] = "floe"
        drifts = ([(r.uniform(-7.0, -5.3), r.uniform(1.4, 7.4)) for _ in range(4)] +
                  [(r.uniform(4.6, 6.6), r.uniform(4.0, 7.5)) for _ in range(3)] +
                  [(r.uniform(-4.5, 3.5), r.uniform(5.2, 7.5)) for _ in range(5)])
        for i, (x, y) in enumerate(drifts):
            v, f = ellipsoid_vf((0, 0, 0), (1, 1, 1), 16, 8)
            v = [p for p in v]
            o = add_obj(f"Drift{i:02d}", v, f, loc=(x, y, -0.06))
            o.scale = (r.uniform(0.6, 1.3), r.uniform(0.3, 0.55), r.uniform(0.12, 0.24))
            o.rotation_euler.z = r.uniform(-0.6, 0.6)
            o["style"] = "drift"

    # ---- lamp: halo + warm point light that ignite with the flame (same scale keys, via a driver)
    def lamp_glow(self):
        root = bpy.data.objects["LampRoot"]
        flame = bpy.data.objects["Flame"]
        halo = add_obj("LampHalo", *ellipsoid_vf((0, 0, 0), (0.95, 0.6, 0.85), 24, 12), root, loc=(-0.45, 0.2, 0.4))   # stays inside the shell
        halo["style"] = "halo"
        halo["qa_ghost"] = True                               # a glow, not a surface: QA rays pass through it
        halo.visible_shadow = False
        for i in range(3):
            fc = halo.driver_add("scale", i)
            d = fc.driver
            d.type = "AVERAGE"
            var = d.variables.new()
            var.type = "SINGLE_PROP"
            var.targets[0].id = flame
            var.targets[0].data_path = "scale[0]"
        li = bpy.data.lights.new("LampLight", "POINT")
        li.color = srgb("#ffb35c")[:3]
        li.shadow_soft_size = 0.15
        lo = bpy.data.objects.new("LampLight", li)
        bpy.context.scene.collection.objects.link(lo)
        lo.parent, lo.location = root, (0, 0, 0.35)
        on = bpy.data.node_groups.new("LampOn", "ShaderNodeTree")       # 0..1: how lit the lamp is (cel warm light)
        on.interface.new_socket(name="On", in_out="OUTPUT", socket_type="NodeSocketFloat")
        val = on.nodes.new("ShaderNodeValue")
        on.links.new(val.outputs[0], on.nodes.new("NodeGroupOutput").inputs[0])
        for f, e in ((1, 1.0), (B.REW0 + 2, 1.0), (B.REW0 + 8, 0), (B.B_LAMP - 2, 0), (B.B_LAMP + 4, 1.35),
                     (B.B_LAMP + 14, 1.05), (B.B_LAMP + 20, 1.0)):
            li.energy = 300 * e
            li.keyframe_insert("energy", frame=f)
            val.outputs[0].default_value = e
            val.outputs[0].keyframe_insert("default_value", frame=f)

    # ---- aurora v3 (review rmxlmpqqh): big ribbons that wave across the sky in S-curves and recede into depth;
    # a bright green hem with vertical rays fading upward into blue/violet tips, every edge dissolving into a soft
    # sky glow (a wide haze strip behind each ribbon). Same objects and keys as the blockout (it unrolls on "warm").
    AURORA = [  # x span, y (start, end), depth fold, hem z = h0 + dh*u + amp*sin(2pi*cyc*u + ph), curtain height, tip, alpha
        ((-85, 85), (150, 190), 18, (14, 24, 9, 1.15, 0.0), 19, "#9b5cff", 1.0),
        ((-85, 85), (205, 165), 22, (54, -20, 8, 0.9, 1.4), 17, "#4f7dff", 0.9),
        ((-95, 95), (265, 250), 12, (20, 8, 5, 1.6, 2.6), 14, "#ff6ad5", 0.6),
    ]

    def aurora_v3(self):
        for i, (xs, ys, fold, (h0, dh, amp, cyc, ph), hgt, tip, k) in enumerate(self.AURORA):
            o = bpy.data.objects[f"Aurora{i}"]
            org = Vector(o.location)
            V, F, UV, mi = [], [], [], []
            n, rows = 120, 8

            def strip(dz, hk, slot):
                base = len(V)
                for j in range(n + 1):
                    u = j / n
                    x = xs[0] + (xs[1] - xs[0]) * u
                    y = ys[0] + (ys[1] - ys[0]) * u + fold * math.sin(u * 2 * math.pi * 0.8 + i * 1.7)
                    z0 = h0 + dh * u + amp * math.sin(2 * math.pi * cyc * u + ph) + dz
                    for r in range(rows + 1):
                        v = r / rows
                        V.append(Vector((x, y + 4 * v * v, z0 + hgt * hk * v)) - org)   # the curtain leans away
                for j in range(n):
                    for r in range(rows):
                        q = base + j * (rows + 1) + r
                        F.append((q, q + rows + 1, q + rows + 2, q + 1))
                        UV.append([(j / n, r / rows), ((j + 1) / n, r / rows), ((j + 1) / n, (r + 1) / rows), (j / n, (r + 1) / rows)])
                        mi.append(slot)
            strip(-4.0, 2.4, 1)                                       # soft sky glow behind / around it
            strip(0.0, 1.0, 0)
            swap_mesh(o, V, F, smooth=True)
            me = o.data
            me.materials.clear()
            me.materials.append(self.aurora_curtain(tip, i, k))
            me.materials.append(self.aurora_haze(i, k))
            uvl = me.uv_layers.new(name="UVMap")
            for p, uvs, m in zip(me.polygons, UV, mi):
                p.material_index = m
                for li, uv in zip(p.loop_indices, uvs):
                    uvl.data[li].uv = uv

    def _aurora_base(self, name):
        m = bpy.data.materials.new(name)
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = False
        nt = m.node_tree
        nt.nodes.clear()
        n = nt.nodes
        uv = n.new("ShaderNodeTexCoord")
        sep = n.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv.outputs["UV"], sep.inputs[0])
        return m, nt, uv, sep

    @staticmethod
    def _ramp(nt, sock, stops):
        r = nt.nodes.new("ShaderNodeValToRGB")
        cr = r.color_ramp
        cr.elements[0].position, cr.elements[0].color = stops[0][0], srgb(stops[0][1])
        cr.elements[1].position, cr.elements[1].color = stops[-1][0], srgb(stops[-1][1])
        for pos, c in stops[1:-1]:
            cr.elements.new(pos).color = srgb(c)
        nt.links.new(sock, r.inputs["Fac"])
        return r

    @staticmethod
    def _mr(nt, sock, a, b, lo=0.0, hi=1.0):
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        nt.links.new(sock, mr.inputs["Value"])
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = a, b
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = lo, hi
        return mr.outputs[0]

    @staticmethod
    def _mul(nt, *socks, k=None):
        out = socks[0]
        for s2 in socks[1:] + ((k,) if k is not None else ()):
            mm = nt.nodes.new("ShaderNodeMath")
            mm.operation = "MULTIPLY"
            nt.links.new(out, mm.inputs[0])
            if isinstance(s2, float):
                mm.inputs[1].default_value = s2
            else:
                nt.links.new(s2, mm.inputs[1])
            out = mm.outputs[0]
        return out

    def _aurora_out(self, m, nt, col, alpha, strength):
        n = nt.nodes
        em = n.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        nt.links.new(col, em.inputs["Color"])
        tr = n.new("ShaderNodeBsdfTransparent")
        mx = n.new("ShaderNodeMixShader")
        nt.links.new(alpha, mx.inputs["Fac"])
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        out = n.new("ShaderNodeOutputMaterial")
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
        return m

    def aurora_curtain(self, tip, i, k=1.0):
        m, nt, uv, sep = self._aurora_base(f"AuroraCurtain{i}")
        U, Vv = sep.outputs["X"], sep.outputs["Y"]
        hem = self._mr(nt, Vv, 0.0, 0.09)                        # a soft bright lower hem...
        up = self._mr(nt, Vv, 0.04, 1.0, 1.0, 0.0)               # ...fading slowly upward
        up2 = self._mul(nt, up, up)
        ends = self._mul(nt, self._mr(nt, U, 0.0, 0.14), self._mr(nt, U, 0.86, 1.0, 1.0, 0.0))
        mp = nt.nodes.new("ShaderNodeMapping")                   # vertical rays: noise stretched up the curtain
        mp.inputs["Scale"].default_value = (45.0, 1.0, 1.0)
        mp.inputs["Location"].default_value = (i * 3.1, 0, 0)
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.0
        nz.inputs["Detail"].default_value = 3.0
        nt.links.new(mp.outputs[0], nz.inputs["Vector"])
        ray = self._mr(nt, nz.outputs["Fac"], 0.3, 0.72, 0.55, 1.0)       # soft rays, not grass
        mp2 = nt.nodes.new("ShaderNodeMapping")                  # big bright / faint patches along the ribbon
        mp2.inputs["Scale"].default_value = (6.0, 0.6, 1.0)
        mp2.inputs["Location"].default_value = (i * 7.3, 0, 0)
        nt.links.new(uv.outputs["UV"], mp2.inputs["Vector"])
        nz2 = nt.nodes.new("ShaderNodeTexNoise")
        nz2.inputs["Scale"].default_value = 1.0
        nt.links.new(mp2.outputs[0], nz2.inputs["Vector"])
        patch = self._mr(nt, nz2.outputs["Fac"], 0.3, 0.7, 0.45, 1.0)
        alpha = self._mul(nt, hem, up2, ends, ray, patch, k=0.92 * k)
        col = self._ramp(nt, Vv, [(0.0, "#e6fff0"), (0.05, "#5dff9e"), (0.3, "#2ef0a6"), (0.55, "#25c8d8"),
                                  (0.78, "#3f78ff"), (1.0, tip)])
        return self._aurora_out(m, nt, col.outputs["Color"], alpha, 2.2)

    def aurora_haze(self, i, k=1.0):
        m, nt, uv, sep = self._aurora_base(f"AuroraHaze{i}")
        U, Vv = sep.outputs["X"], sep.outputs["Y"]
        prof = self._mul(nt, self._mr(nt, Vv, 0.0, 0.3), self._mr(nt, Vv, 0.3, 1.0, 1.0, 0.0))
        ends = self._mul(nt, self._mr(nt, U, 0.0, 0.3), self._mr(nt, U, 0.7, 1.0, 1.0, 0.0))
        alpha = self._mul(nt, prof, ends, k=0.13 * k)
        col = self._ramp(nt, Vv, [(0.0, "#38e8a8"), (0.45, "#1fb6c8"), (1.0, "#3456d8")])
        return self._aurora_out(m, nt, col.outputs["Color"], alpha, 1.1)

    def stars(self):
        """night sky stars (behind the scene); they fade in/out with the night ramps (C10)"""
        r = random.Random(77)
        v, f = [], []
        for i in range(260):
            az = r.uniform(-1.25, 1.25)
            el = r.uniform(0.08, 0.9)
            d = 380
            c = Vector((d * math.cos(el) * math.sin(az), 60 + d * math.cos(el) * math.cos(az), d * math.sin(el)))
            s = r.uniform(0.35, 1.0) * (1.6 if r.random() < 0.08 else 1.0)
            k = len(v)
            v += [tuple(c + Vector(p) * s) for p in ((-1, 0, 0), (0, 0, -1), (1, 0, 0), (0, 0, 1))]
            f.append((k, k + 1, k + 2, k + 3))
        o = add_obj("Stars", v, f, smooth=False)
        o["style"] = "star"
        o["qa_ghost"] = True
        o.visible_shadow = False
        self.star_obj = o                                     # night all through: always there

    # ---- C17: ink keeps a constant on-screen width, so the igloo reads as a clear silhouette even in the far
    # isometric diorama (review rmxli2nkp note 1); scene["ink"] = (camera distance / lens) relative to a close shot
    def ink_scale(self):
        scene = bpy.context.scene
        cam = self.cam
        scene["ink"] = 1.0
        for f in range(1, B.FRAMES + 1, 2):
            scene.frame_set(f)
            d = (cam.matrix_world.translation - FOCUS).length
            scene["ink"] = max(1.0, min(8.0, (d / cam.data.lens) / (3.0 / 28.0)))
            scene.keyframe_insert('["ink"]', frame=f)
        scene.frame_set(1)
        for o in bpy.data.objects:
            m = o.modifiers.get("Outline") if o.type == "MESH" else None
            if not m or "ink_k" not in o:
                continue
            k = o["ink_k"]
            small = body_of(o.name) or o.name.startswith(("Husky", "Lens", "Knife", "Sled", "Cushion", "Lamp"))
            _drive(m, "thickness", f"{k:.4f}*min(ink,2.5)" if small else f"{k:.4f}*ink", scene)

    # ---- every cel material: focus on the subject (C17), depth gradient on snow (C18), warm lamp light (rmxli2nkp)
    def post_cel(self):
        lamp_on = bpy.data.node_groups["LampOn"]
        done = set()
        self.seam_mats = {m.name for o in bpy.data.objects if o.type == "MESH" and "seamu" in o.data.attributes
                          for m in o.data.materials if m and not m.name.startswith("Ink")}
        snowy = {m.name for m in self.ts._cache.values()} | {"SnowStrata", "SeaIce"}
        for o in bpy.data.objects:
            if o.type not in ("MESH", "CURVE"):
                continue
            for m in o.data.materials:
                if not m or m.name in done or not m.node_tree:
                    continue
                links = [lk for lk in m.node_tree.links if lk.from_node.type == "GROUP" and lk.from_node.node_tree
                         and lk.from_node.node_tree.name == "DayTint"]
                if not links:
                    continue
                done.add(m.name)
                self._post(m, links[0].to_node, lamp_on, m.name in snowy or m.name.startswith(("SnowStrata", "FrontGround", "FrontDome", "FrontArch")))

    def _post(self, m, mul, lamp_on, snowy):
        nt = m.node_tree
        n, L = nt.nodes, nt.links.new
        col = mul.inputs[0].links[0].from_socket
        geo = n.new("ShaderNodeNewGeometry")

        def math(op, a, b):
            x = n.new("ShaderNodeMath")
            x.operation = op
            for i, v in enumerate((a, b)):
                if isinstance(v, (int, float)):
                    x.inputs[i].default_value = v
                else:
                    L(v, x.inputs[i])
            return x.outputs[0]

        def scale(c, f):
            x = n.new("ShaderNodeVectorMath")
            x.operation = "SCALE"
            L(c, x.inputs[0])
            L(f, x.inputs["Scale"])
            return x.outputs[0]
        # focus: things far from the igloo dim down (the background only complements the subject)
        d = n.new("ShaderNodeVectorMath")
        d.operation = "DISTANCE"
        L(geo.outputs["Position"], d.inputs[0])
        d.inputs[1].default_value = tuple(FOCUS)
        fr = n.new("ShaderNodeMapRange")
        L(d.outputs["Value"], fr.inputs["Value"])
        fr.inputs["From Min"].default_value, fr.inputs["From Max"].default_value = 3.2, 24.0
        fr.inputs["To Min"].default_value, fr.inputs["To Max"].default_value = 1.0, 0.5
        col = scale(col, fr.outputs[0])
        if m.name in self.seam_mats:   # rmxlmpqqh (C23): drawn block seams in the far views, the same on both halves
            su, sv = n.new("ShaderNodeAttribute"), n.new("ShaderNodeAttribute")
            su.attribute_type, su.attribute_name = "GEOMETRY", "seamu"
            sv.attribute_type, sv.attribute_name = "GEOMETRY", "seamv"
            ia = n.new("ShaderNodeAttribute")
            ia.attribute_type, ia.attribute_name = "VIEW_LAYER", "ink"
            has = math("GREATER_THAN", su.outputs["Fac"], 0.5)
            dd = math("SUBTRACT", math("MINIMUM", su.outputs["Fac"], sv.outputs["Fac"]), 1.0)
            wd = math("MULTIPLY", ia.outputs["Fac"], 0.003)
            line = math("LESS_THAN", dd, wd)
            far = n.new("ShaderNodeMapRange")
            L(ia.outputs["Fac"], far.inputs["Value"])
            far.inputs["From Min"].default_value, far.inputs["From Max"].default_value = 2.5, 4.5
            f = math("MULTIPLY", math("MULTIPLY", has, line), far.outputs[0])
            sm = n.new("ShaderNodeMix")
            sm.data_type = "RGBA"
            L(f, sm.inputs["Factor"])
            L(col, sm.inputs[6])
            sm.inputs[7].default_value = srgb(INK)
            col = sm.outputs[2]
        if snowy:   # painted depth on big snow planes: darker toward the bottom of the frame
            tc = n.new("ShaderNodeTexCoord")
            sep = n.new("ShaderNodeSeparateXYZ")
            L(tc.outputs["Window"], sep.inputs[0])
            sg = n.new("ShaderNodeMapRange")
            L(sep.outputs["Y"], sg.inputs["Value"])
            sg.inputs["To Min"].default_value, sg.inputs["To Max"].default_value = 0.8, 1.03
            col = scale(col, sg.outputs[0])
        # warm lamp light: faces turned to the lamp and near it get a warm cel band (no blown-out glow)
        lv = n.new("ShaderNodeVectorMath")
        lv.operation = "SUBTRACT"
        lv.inputs[0].default_value = tuple(LAMP_AT)
        L(geo.outputs["Position"], lv.inputs[1])
        ln = n.new("ShaderNodeVectorMath")
        ln.operation = "NORMALIZE"
        L(lv.outputs[0], ln.inputs[0])
        dot = n.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        L(ln.outputs[0], dot.inputs[0])
        L(geo.outputs["Normal"], dot.inputs[1])
        ll = n.new("ShaderNodeVectorMath")
        ll.operation = "LENGTH"
        L(lv.outputs[0], ll.inputs[0])
        near = n.new("ShaderNodeMapRange")
        L(ll.outputs["Value"], near.inputs["Value"])
        near.inputs["From Min"].default_value, near.inputs["From Max"].default_value = 0.3, 2.6
        near.inputs["To Min"].default_value, near.inputs["To Max"].default_value = 1.0, 0.0
        g = n.new("ShaderNodeGroup")
        g.node_tree = lamp_on
        amt = math("MULTIPLY", math("MULTIPLY", near.outputs[0], math("GREATER_THAN", dot.outputs["Value"], 0.15)), g.outputs[0])
        band = n.new("ShaderNodeValToRGB")                  # cel steps: none / warm / warmer
        cr = band.color_ramp
        cr.interpolation = "CONSTANT"
        cr.elements[0].position, cr.elements[0].color = 0.0, (0, 0, 0, 1)
        cr.elements[1].position, cr.elements[1].color = 0.12, (0.42, 0.42, 0.42, 1)
        cr.elements.new(0.5).color = (0.72, 0.72, 0.72, 1)
        L(amt, band.inputs["Fac"])
        warm = n.new("ShaderNodeVectorMath")
        warm.operation = "MULTIPLY"
        L(col, warm.inputs[0])
        warm.inputs[1].default_value = (1.45, 0.98, 0.62)
        mx = n.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        L(band.outputs["Color"], mx.inputs["Factor"])
        L(col, mx.inputs[6])
        L(warm.outputs[0], mx.inputs[7])
        L(mx.outputs[2], mul.inputs[0])

    def _far_navy(self, m):
        """block seams are soft ice-blue up close, and turn navy as the camera pulls back so the whole igloo reads
        as one crisp drawn silhouette in the far diorama (C17, review rmxli2nkp note 1)"""
        nt = m.node_tree
        em = next(x for x in nt.nodes if x.type == "EMISSION")
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_type, at.attribute_name = "VIEW_LAYER", "ink"
        mr = nt.nodes.new("ShaderNodeMapRange")
        nt.links.new(at.outputs["Fac"], mr.inputs["Value"])
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 2.0, 5.0
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        nt.links.new(mr.outputs[0], mx.inputs["Factor"])
        mx.inputs[6].default_value = srgb(INK_ICE)
        mx.inputs[7].default_value = srgb(INK)
        nt.links.new(mx.outputs[2], em.inputs["Color"])

    # ---- materials
    def cel(self, color, sv=None, tex="paint"):
        return self.t.material(color, sv, tex)

    def snowcel(self, color, sv=None):
        return self.ts.material(color, sv, "paint")

    @staticmethod
    def seam_dist(me, key=False):
        """per-vertex distances (m) to the nearest block edge along u and along v, from block_mesh's vertex order
        (w, v, u); each is exact under linear interpolation. The key block's edges at the cut and its crown pole
        are not seams (the two halves are one block)."""
        nu, nv = (12, 3) if key else (3, 2)
        if len(me.vertices) != 2 * (nu + 1) * (nv + 1):
            return None
        P = [v.co for v in me.vertices]
        ix = lambda u, v, w: w * (nv + 1) * (nu + 1) + v * (nu + 1) + u   # noqa: E731
        out = [(9.0, 9.0)] * len(P)
        for w in (0, 1):
            for v in range(nv + 1):
                cu = [0.0]
                for u in range(1, nu + 1):
                    cu.append(cu[-1] + (P[ix(u, v, w)] - P[ix(u - 1, v, w)]).length)
                for u in range(nu + 1):
                    cv = [0.0]
                    for vv in range(1, nv + 1):
                        cv.append(cv[-1] + (P[ix(u, vv, w)] - P[ix(u, vv - 1, w)]).length)
                    du = 9.0 if key else min(cu[u], cu[-1] - cu[u])
                    dv = cv[v] if key else min(cv[v], cv[-1] - cv[v])
                    out[ix(u, v, w)] = (du, dv)
        return out

    @staticmethod
    def put_seams(me, per_vert):
        """corner attributes seamu / seamv = 1 + distance to the block edge (0 = not a block: no seams)"""
        for k, nm in enumerate(("seamu", "seamv")):
            at = me.attributes.new(nm, "FLOAT", "CORNER")
            for li, lp in enumerate(me.loops):
                at.data[li].value = 1.0 + per_vert[lp.vertex_index][k]

    def front_blocks(self):
        """rmxlmpqqh (C23): the near half of the dome / tunnel (the X-ray stand-ins) is built from the same blocks
        as the far half, mirrored across the cut, so both sides show the same rows, seams, bevels and shading"""
        import re
        import bmesh
        G = 0.006                                           # same offset as the blockout stand-ins (no z-fight, C2)
        for stand, rx in QA_TWINS:
            o = bpy.data.objects[stand]
            V, F, keyv, SD = [], [], set(), []
            for t in sorted((t for t in bpy.data.objects if t.type == "MESH" and re.match(rx, t.name)), key=lambda t: t.name):
                base = len(V)
                for v in t.data.vertices:                   # Basis = the finished shape
                    x, y, z = v.co
                    V.append((x, -y - G, z))
                sd = self.seam_dist(t.data, t.name.endswith("_key")) or [(9.0, 9.0)] * len(t.data.vertices)
                SD += sd
                self.put_seams(t.data, sd)                  # the far half gets the same drawn seams
                F += [tuple(base + i for i in reversed(p.vertices)) for p in t.data.polygons]
                if t.name.endswith("_key"):
                    keyv |= set(range(base, len(V)))
            swap_mesh(o, V, F, smooth=False)
            self.put_seams(o.data, SD)
            bm = bmesh.new()                                # bevel the block edges like the far half (not the crown pole)
            bm.from_mesh(o.data)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)   # outward, so the ink hull grows outside (C20)
            lay = bm.edges.layers.float.new("bevel_weight_edge")
            for e in bm.edges:
                if not e.is_manifold or {v.index for v in e.verts} & keyv:
                    continue
                if e.calc_face_angle(0.0) > math.radians(30):
                    e[lay] = 1.0
            bm.to_mesh(o.data)
            bm.free()
            bv = o.modifiers.new("Bevel", "BEVEL")
            bv.width, bv.segments, bv.limit_method = 0.018, 2, "WEIGHT"

    def smooth_puffs(self):
        """air puffs: little lumpy clouds, every one a different shape (rmxli2nkp); bubbles: smooth round balls"""
        r = random.Random(4242)
        for o in bpy.data.objects:
            if o.type != "MESH":
                continue
            if o.name.startswith("WarmAir"):                # rmxlmpqqh (C22): warm air = tiny glowing sparks, not blobs
                i = int(o.name[7:])
                rr = random.Random(900 + i)
                R = 0.013 if i % 6 == 0 else rr.uniform(0.0055, 0.01)      # mostly tiny, a few bigger glows
                swap_mesh(o, *ellipsoid_vf((0, 0, 0), (R, R, R), 10, 6))
                for ax in range(3):                         # a spark that drifts past the lens stays a spark (C22)
                    d = o.driver_add("delta_scale", ax).driver
                    d.type = "SCRIPTED"
                    v = d.variables.new()
                    v.name, v.type = "d", "LOC_DIFF"
                    v.targets[0].id, v.targets[1].id = o, self.cam
                    d.expression = "min(1.0, max(0.3, d / 2.6))"
                for j in range(2):                          # two little satellites ride along with every mote
                    off = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.6, 1))).normalized() * rr.uniform(0.07, 0.17)
                    r2 = rr.uniform(0.003, 0.006)
                    sp = add_obj(f"WarmSpark{i:02d}_{j}", *ellipsoid_vf((0, 0, 0), (r2, r2, r2), 8, 5), parent=o, loc=off)
                    sp["style"] = "spark"
                if i % 6 == 0 or i % 4 == 1:                # the bigger glows get a soft halo (light, not a particle)
                    h = add_obj(f"SparkHalo{i:02d}", *ellipsoid_vf((0, 0, 0), (R * 3.6,) * 3, 12, 8), parent=o)
                    h["style"], h["qa_ghost"] = "sparkhalo", True
                continue
            if o.name.startswith(("ColdAir", "ColdPool", "ColdGustAir")):
                lo, hi = bbox(o)
                c = Vector([(lo[i] + hi[i]) / 2 for i in range(3)])
                R = max(hi[i] - lo[i] for i in range(3)) / 2
                V, Fc = [], []
                lobes = [(Vector((0, 0, 0)), 1.0)] + [(Vector((r.uniform(-1, 1), r.uniform(-0.7, 0.7), r.uniform(-0.5, 0.6))).normalized()
                                                        * R * r.uniform(0.55, 0.85), r.uniform(0.55, 0.8)) for _ in range(r.randint(2, 4))]
                for off, k in lobes:
                    v, f = ellipsoid_vf(c + off, (R * k * r.uniform(0.9, 1.15), R * k * r.uniform(0.85, 1.1), R * k * r.uniform(0.75, 1.0)), 14, 8)
                    base = len(V)
                    V += v
                    Fc += [tuple(base + i for i in fc) for fc in f]
                swap_mesh(o, V, Fc)
            elif o.name.startswith("Pocket"):
                lo, hi = bbox(o)
                swap_mesh(o, *ellipsoid_vf([(lo[i] + hi[i]) / 2 for i in range(3)], [(hi[i] - lo[i]) / 2 for i in range(3)], 16, 10))

    def outline(self, o, k=0.016, ink=None):
        o.data.materials.append(ink or self.t.ink)
        mod = o.modifiers.new("Outline", "SOLIDIFY")
        mod.thickness, mod.offset = k, 1.0
        mod.use_flip_normals, mod.use_rim, mod.use_even_offset = True, False, False   # even offset spikes (C20)
        o["ink_k"] = k
        mod.material_offset = len(o.data.materials) - 1

    def glow(self, color, strength):
        key = ("glow", color, strength)
        if key not in self.t._cache:
            self.t._cache[key] = self.t.glow(color, strength)
        return self.t._cache[key]

    def glow_grad(self, cols, strength, radial=None):
        """emission with a gradient (C18, review rmxli2nkp): bright core -> deeper rim, so a tube reads as a tube
        and a puff as a ball. radial=(centre, radius): a flat ring/disc instead fades from its centre outwards"""
        key = ("grad", cols, strength, radial and str(tuple(radial[0])), radial and round(radial[1], 3))
        if key in self.t._cache:
            return self.t._cache[key]
        m = bpy.data.materials.new("GlowGrad_" + cols[1])
        nt = m.node_tree
        nt.nodes.clear()
        n, L = nt.nodes, nt.links.new
        if radial:
            d = n.new("ShaderNodeVectorMath")
            d.operation = "DISTANCE"
            if radial[0] == "obj":                            # object space: centred on the object's origin
                L(n.new("ShaderNodeTexCoord").outputs["Object"], d.inputs[0])
                d.inputs[1].default_value = (0, 0, 0)
            else:
                L(n.new("ShaderNodeNewGeometry").outputs["Position"], d.inputs[0])
                d.inputs[1].default_value = tuple(radial[0])
            mr = n.new("ShaderNodeMapRange")
            L(d.outputs["Value"], mr.inputs["Value"])
            mr.inputs["From Max"].default_value = radial[1]
            fac = mr.outputs[0]
        else:
            lw = n.new("ShaderNodeLayerWeight")
            lw.inputs["Blend"].default_value = 0.45
            inv = n.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            L(lw.outputs["Facing"], inv.inputs[1])            # 0 at the centre, 1 at the rim
            fac = inv.outputs[0]
        rmp = n.new("ShaderNodeValToRGB")
        cr = rmp.color_ramp
        cr.elements[0].position, cr.elements[0].color = 0.0, srgb(cols[0])
        cr.elements[1].position, cr.elements[1].color = 1.0, srgb(cols[2])
        e = cr.elements.new(0.45)
        e.color = srgb(cols[1])
        L(fac, rmp.inputs["Fac"])
        em = n.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        L(rmp.outputs["Color"], em.inputs["Color"])
        out = n.new("ShaderNodeOutputMaterial")
        L(em.outputs[0], out.inputs["Surface"])
        self.t._cache[key] = m
        return m

    def strata(self, base):
        """snow layers on every cut face, banded by world height (cel-flat bands with a wavy edge)"""
        m = base.copy()
        m.name = "SnowStrata"
        nt = m.node_tree
        n, L = nt.nodes, nt.links.new
        mul = next(lk.to_node for lk in nt.links if lk.from_node.type == "GROUP")
        src = mul.inputs[0].links[0].from_socket
        geo = n.new("ShaderNodeNewGeometry")
        sep = n.new("ShaderNodeSeparateXYZ")
        L(geo.outputs["Position"], sep.inputs[0])
        nz = n.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.9
        L(geo.outputs["Position"], nz.inputs["Vector"])
        wob = n.new("ShaderNodeMath")
        wob.operation = "MULTIPLY_ADD"
        L(nz.outputs["Fac"], wob.inputs[0])
        wob.inputs[1].default_value = 0.22
        L(sep.outputs["Z"], wob.inputs[2])
        rmp = n.new("ShaderNodeValToRGB")
        cr = rmp.color_ramp
        cr.interpolation = "CONSTANT"
        bands = [(0.0, "#8fb8e4"), (0.25, "#b4d0ee"), (0.47, "#d3e3f5"), (0.74, "#eaf2fb"), (0.93, "#ffffff")]
        cr.elements[0].position, cr.elements[0].color = bands[0][0], srgb(bands[0][1])
        cr.elements[1].position, cr.elements[1].color = bands[1][0], srgb(bands[1][1])
        for p, c in bands[2:]:
            e = cr.elements.new(p)
            e.color = srgb(c)
        mr = n.new("ShaderNodeMapRange")                     # z -3.2 .. 0  ->  0 .. 1
        L(wob.outputs[0], mr.inputs["Value"])
        mr.inputs["From Min"].default_value = B.GZ + 0.1
        mr.inputs["From Max"].default_value = 0.11
        L(mr.outputs[0], rmp.inputs["Fac"])
        m2 = n.new("ShaderNodeVectorMath")
        m2.operation = "MULTIPLY"
        L(src, m2.inputs[0])
        L(rmp.outputs["Color"], m2.inputs[1])
        L(m2.outputs[0], mul.inputs[0])
        return m

    def sea(self):
        m = self.cel(COL["ice"], 0.72, "stone").copy()
        m.name = "SeaIce"
        nt = m.node_tree
        n, L = nt.nodes, nt.links.new
        mul = next(lk.to_node for lk in nt.links if lk.from_node.type == "GROUP")
        src = mul.inputs[0].links[0].from_socket
        tc = n.new("ShaderNodeTexCoord")
        vo = n.new("ShaderNodeTexVoronoi")
        vo.feature = "DISTANCE_TO_EDGE"
        vo.inputs["Scale"].default_value = 0.08
        L(tc.outputs["Object"], vo.inputs["Vector"])
        crack = n.new("ShaderNodeMath")
        crack.operation = "LESS_THAN"
        L(vo.outputs["Distance"], crack.inputs[0])
        crack.inputs[1].default_value = 0.0025
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        L(crack.outputs[0], mix.inputs["Factor"])
        L(src, mix.inputs[6])
        mix.inputs[7].default_value = srgb("#2c5788")          # open leads: darker water, low contrast (background)
        L(mix.outputs[2], mul.inputs[0])
        return m

    def aurora_mat(self):
        """v2 (rmxli2nkp): many hues along the curtain, vertical rays, and a soft falloff on every edge (no hard cut)"""
        m = bpy.data.materials.new("AuroraGlow")
        m.surface_render_method = "BLENDED"
        nt = m.node_tree
        nt.nodes.clear()
        n, L = nt.nodes, nt.links.new
        tc = n.new("ShaderNodeTexCoord")
        sep = n.new("ShaderNodeSeparateXYZ")
        L(tc.outputs["Generated"], sep.inputs[0])
        hue = n.new("ShaderNodeValToRGB")                 # along the curtain
        cr = hue.color_ramp
        stops = [(0.0, "#3dffa0"), (0.22, "#35e6ff"), (0.45, "#5a7dff"), (0.62, "#b45cff"), (0.8, "#ff5cc8"), (1.0, "#46ffb0")]
        cr.elements[0].position, cr.elements[0].color = stops[0][0], srgb(stops[0][1])
        cr.elements[1].position, cr.elements[1].color = stops[-1][0], srgb(stops[-1][1])
        for pos, c in stops[1:-1]:
            cr.elements.new(pos).color = srgb(c)
        L(sep.outputs["X"], hue.inputs["Fac"])
        top = n.new("ShaderNodeValToRGB")                 # up the curtain: hue -> pale violet tips
        tr_ = top.color_ramp
        tr_.elements[0].position, tr_.elements[0].color = 0.0, (1, 1, 1, 1)
        tr_.elements[1].position, tr_.elements[1].color = 1.0, srgb("#d9b8ff")
        L(sep.outputs["Z"], top.inputs["Fac"])
        col = n.new("ShaderNodeMix")
        col.data_type, col.blend_type = "RGBA", "MULTIPLY"
        col.inputs["Factor"].default_value = 0.6
        L(hue.outputs["Color"], col.inputs[6])
        L(top.outputs["Color"], col.inputs[7])

        def band(sock, a, b, c, d):                       # 0 outside [a, d], 1 inside [b, c], smooth ramps between
            rise = n.new("ShaderNodeMapRange")
            rise.interpolation_type = "SMOOTHSTEP"
            L(sock, rise.inputs["Value"])
            rise.inputs["From Min"].default_value, rise.inputs["From Max"].default_value = a, b
            fall = n.new("ShaderNodeMapRange")
            fall.interpolation_type = "SMOOTHSTEP"
            L(sock, fall.inputs["Value"])
            fall.inputs["From Min"].default_value, fall.inputs["From Max"].default_value = c, d
            fall.inputs["To Min"].default_value, fall.inputs["To Max"].default_value = 1.0, 0.0
            mm = n.new("ShaderNodeMath")
            mm.operation = "MULTIPLY"
            L(rise.outputs[0], mm.inputs[0])
            L(fall.outputs[0], mm.inputs[1])
            return mm.outputs[0]
        vz = band(sep.outputs["Z"], 0.0, 0.18, 0.35, 1.0)    # bright low hem, long soft fade upward
        vx = band(sep.outputs["X"], 0.0, 0.15, 0.85, 1.0)    # the ends dissolve
        wv = n.new("ShaderNodeTexWave")                      # vertical rays
        wv.inputs["Scale"].default_value = 9.0
        wv.inputs["Distortion"].default_value = 3.0
        L(tc.outputs["Generated"], wv.inputs["Vector"])
        ray = n.new("ShaderNodeMath")
        ray.operation = "MULTIPLY_ADD"
        L(wv.outputs["Fac"], ray.inputs[0])
        ray.inputs[1].default_value, ray.inputs[2].default_value = 0.45, 0.55
        a = n.new("ShaderNodeMath")
        a.operation = "MULTIPLY"
        L(vz, a.inputs[0])
        L(vx, a.inputs[1])
        a2 = n.new("ShaderNodeMath")
        a2.operation = "MULTIPLY"
        L(a.outputs[0], a2.inputs[0])
        L(ray.outputs[0], a2.inputs[1])
        a3 = n.new("ShaderNodeMath")
        a3.operation = "MULTIPLY"
        L(a2.outputs[0], a3.inputs[0])
        a3.inputs[1].default_value = 0.85
        em = n.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.8
        L(col.outputs[2], em.inputs["Color"])
        tr = n.new("ShaderNodeBsdfTransparent")
        mx = n.new("ShaderNodeMixShader")
        L(a3.outputs[0], mx.inputs["Fac"])
        L(tr.outputs[0], mx.inputs[1])
        L(em.outputs[0], mx.inputs[2])
        out = n.new("ShaderNodeOutputMaterial")
        L(mx.outputs[0], out.inputs["Surface"])
        return m

    def spark_halo(self, halo):
        key = ("sparkhalo",)
        if key not in self.t._cache:
            m = halo.copy()
            m.name = "SparkHaloMat"
            for nd in m.node_tree.nodes:
                if nd.type == "MATH" and nd.operation == "MULTIPLY" and nd.inputs[1].default_value == 0.22:
                    nd.inputs[1].default_value = 0.55
                if nd.type == "MATH" and nd.operation == "POWER":
                    nd.inputs[1].default_value = 3.0
                if nd.type == "EMISSION":
                    nd.inputs["Color"].default_value = srgb("#ffb040")
                    nd.inputs["Strength"].default_value = 2.0
            self.t._cache[key] = m
        return self.t._cache[key]

    def halo_mat(self):
        m = bpy.data.materials.new("LampHaloMat")
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = True
        nt = m.node_tree
        nt.nodes.clear()
        n, L = nt.nodes, nt.links.new
        lw = n.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        p = n.new("ShaderNodeMath")
        p.operation = "POWER"
        inv = n.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        L(lw.outputs["Facing"], inv.inputs[1])
        L(inv.outputs[0], p.inputs[0])
        p.inputs[1].default_value = 2.2
        k = n.new("ShaderNodeMath")
        k.operation = "MULTIPLY"
        L(p.outputs[0], k.inputs[0])
        k.inputs[1].default_value = 0.22                 # rmxli2nkp: a soft warm haze, never a blown-out blob
        em = n.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = srgb("#ff9a2e")
        em.inputs["Strength"].default_value = 1.4
        tr = n.new("ShaderNodeBsdfTransparent")
        ad = n.new("ShaderNodeAddShader")
        L(em.outputs[0], ad.inputs[0])
        L(tr.outputs[0], ad.inputs[1])
        mx = n.new("ShaderNodeMixShader")
        L(k.outputs[0], mx.inputs["Fac"])
        L(tr.outputs[0], mx.inputs[1])
        L(ad.outputs[0], mx.inputs[2])
        out = n.new("ShaderNodeOutputMaterial")
        L(mx.outputs[0], out.inputs["Surface"])
        return m

    def with_alpha(self, base, old, method="DITHERED"):
        """copy `base` and fade it with the blockout material's keyed alpha (diffuse_color[3])"""
        m = base.copy()
        m.name = ("Ink_" if base.name.startswith("Ink") else "") + old.name + "Styled"   # Ink*: QA skips the hull
        m.surface_render_method = method
        nt = m.node_tree
        n, L = nt.nodes, nt.links.new
        out = next(x for x in n if x.type == "OUTPUT_MATERIAL")
        surf = out.inputs["Surface"].links[0].from_socket
        val = n.new("ShaderNodeValue")
        tr = n.new("ShaderNodeBsdfTransparent")
        mx = n.new("ShaderNodeMixShader")
        L(val.outputs[0], mx.inputs["Fac"])
        L(tr.outputs[0], mx.inputs[1])
        L(surf, mx.inputs[2])
        L(mx.outputs[0], out.inputs["Surface"])
        fc = next(c for c in action_fcurves(old.animation_data.action)
                  if c.data_path == "diffuse_color" and c.array_index == 3)
        for kp in fc.keyframe_points:
            val.outputs[0].default_value = kp.co[1]
            val.outputs[0].keyframe_insert("default_value", frame=kp.co[0])
            m.diffuse_color = (*old.diffuse_color[:3], kp.co[1])     # same fade on the viewport colour (QA reads it)
            m.keyframe_insert("diffuse_color", frame=kp.co[0])
        return m

    def restyle(self):
        t = self.t
        snow = self.snowcel(COL["snow"], SV["snow"])
        strata = self.strata(snow)
        sea = self.sea()
        aur = self.aurora_mat()
        halo = self.halo_mat()
        ink_alpha = {}
        for o in list(bpy.data.objects):
            if o.type not in ("MESH", "CURVE"):
                continue
            nm = o.name
            st = o.get("style")
            mats = list(o.data.materials)
            key0 = mats[0].name if mats and mats[0] else None
            ink, k = None, 0.0
            if st:                                              # objects added by the styled pass
                new = {"trim": (self.cel("#f6efe2", 0.7, "grass"), t.ink, 0.012),
                       "eye": (self.glow(INK, 1.0), None, 0), "shine": (self.glow("#ffffff", 1.0), None, 0),
                       "blush": (self.glow("#ff9a9a", 1.0), None, 0), "nose": (self.cel("#e6a07c", 0.6), None, 0),
                       "white": (self.cel("#f4f6fa", 0.7), t.ink, 0.012), "dog": (self.cel(COL["dog"], None, "grass"), t.ink, 0.012),
                       "boulder": (self.cel("#8db3d8", 0.62, "stone"), self.ink_ice, 0.02),
                       "floe": (self.snowcel("#a9bedd", 0.8), None, 0), "drift": (self.snowcel(COL["snow"], SV["snow"]), None, 0),
                       "halo": (halo, None, 0), "star": (self.glow("#fff6d8", 2.4), None, 0),
                       "spark": (self.glow_grad(*GLOW["spark"]), None, 0),
                       "sparkhalo": (self.spark_halo(halo), None, 0)}[st]
                m, ink, k = new
                o.data.materials.clear()
                o.data.materials.append(m)
            elif key0 and key0.endswith("Mat") and mats[0].animation_data:     # alpha-faded blockout materials
                old = mats[0]
                if nm in ("FrontDome", "FrontArch"):              # same blocks, same look as the far half (C23)
                    base, ink, k = self.snowcel(COL["block"], SV["block"]), self.ink_ice, 0.012
                elif nm == "FrontGround":
                    base = strata
                elif nm == "PlatformGlow":
                    base = self.glow_grad(("#ffe2a0", "#ffb347", "#ff7a30"), 1.0, (LAMP_AT, 1.9))
                else:                                           # heat rings, lamp flash: hot inner edge, cooler outside
                    rmax = max(v.co.length for v in o.data.vertices)
                    base = self.glow_grad(GLOW["heatring"][0], GLOW["heatring"][1], ("obj", rmax))
                method = "DITHERED" if nm in ("FrontDome", "FrontArch") else "BLENDED"   # a blended box fades without grain
                o.data.materials[0] = self.with_alpha(base, old, method)
                if ink:
                    ink = ink_alpha.setdefault(nm, self.with_alpha(ink, old, method))
            else:
                for i, m in enumerate(mats):
                    if m is None:
                        continue
                    kname = m.name
                    if kname == "aurora":
                        new = aur
                    elif nm.startswith("WarmAir"):
                        new = self.glow_grad(*GLOW["spark"])
                    elif nm.startswith(("Flake", "Crystal")):
                        new = self.glow_grad(*GLOW["flake"])
                    elif nm.startswith("Pocket"):
                        new, ink, k = self.cel("#9fdcff", 0.75), self.ink_ice, 0.006
                    elif nm.startswith("Grain"):
                        new, ink, k = self.cel("#ffffff", 0.8), self.ink_ice, 0.006
                    elif nm == "LensBack":
                        new = self.cel("#24477a", 0.7)
                    elif nm == "LensRing":                        # rmxli2nkp: a bold bezel that never melts into the snow
                        new, ink, k = self.glow_grad(("#ffffff", "#7fe3ff", "#1b8fd6"), 1.4), t.ink, 0.03
                    elif kname in GLOW:
                        new = self.glow_grad(*GLOW[kname])
                    elif nm == "Sea":
                        new = sea
                    elif nm == "Ground":
                        new = strata
                    elif kname == "snow":
                        new = snow
                    elif kname == "block":
                        new, ink, k = self.snowcel(COL["block"], SV["block"]), self.ink_ice, 0.012
                    elif kname == "far":
                        new = self.snowcel(COL["far"], SV["far"])
                        if nm.startswith("FarIgloo"):
                            ink, k = self.ink_ice, 0.06
                    elif kname == "person" and body_of(nm) == "Partner":
                        new, ink, k = self.cel("#d9453b"), t.ink, 0.016
                    elif kname in COL:
                        new = self.cel(COL[kname], SV.get(kname), TEX.get(kname, "paint"))
                        ink, k = t.ink, (0.016 if body_of(nm) or nm.startswith("Husky") else 0.02)
                    else:
                        continue
                    o.data.materials[i] = new
            if o.type == "MESH" and ink and k:
                self.outline(o, k, ink)
            if o.type == "MESH" and nm.startswith("Block") and not nm.endswith("_key"):   # (crown pole: no bevel)
                bv = o.modifiers.new("Bevel", "BEVEL")
                bv.width, bv.segments, bv.limit_method = 0.018, 2, "ANGLE"
                o.modifiers.move(len(o.modifiers) - 1, 0)
            if nm.startswith(("FarIgloo", "Hills", "Drift", "Cushion")) and o.type == "MESH":
                for p in o.data.polygons:
                    p.use_smooth = True


def _drive(target, path, expr, scene):
    fc = target.driver_add(path)
    d = fc.driver
    d.type = "SCRIPTED"
    v = d.variables.new()
    v.name, v.type = "ink", "SINGLE_PROP"
    v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = "SCENE", scene, '["ink"]'
    d.expression = expr                                     # a simple expression: runs without Python auto-exec


def setup_render(scene, width=1080, height=1920, fps=30, samples=16):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.fps = fps
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False


GRADE = {"contrast": 1.08, "saturation": 1.12, "vignette": 0.2, "grain": 0.015, "bloom": 0.4, "bloom_thr": 0.9}


def export_meta(path, cam):
    B.export_meta(path, cam)
    meta = json.load(open(path))
    meta["grade"] = GRADE
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=1)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/igloo/style50")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=50)
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=FPS, samples=a.samples)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    print(f"styled: frames {FRAMES} objects {len(bpy.data.objects)}")
    if a.meta:
        export_meta(a.meta, s.cam)
        return
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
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
