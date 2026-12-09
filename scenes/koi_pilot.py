"""30 s toon explainer pilot: why koi outgrow tanks, and how a pond + filter fixes it.

Original script, ElevenLabs narration (out/koi/voice/voice.mp3 + words.json). Shot
timing below is derived from the narration's word timestamps (voice starts at VOFF).

Sets live at different places in one .blend and the camera hard-cuts between them:
    interior  (x=-100)  tank on a cabinet, koi grows, cage, row of tanks
    backyard  (origin)  dig, stone ring, fill, koi drop in, algae, filter, clear water
    cutaway   (x=+100)  filter tower cross-section: sponge / bacteria / UV lamp

    .venv/bin/python scenes/koi_pilot.py --stills 60,200,280,360,450,520,580,630,680,740,800,880 --scale 50 --out out/koi/test
    .venv/bin/python scenes/koi_pilot.py --meta out/koi/meta.json      # events + label anchors
    .venv/bin/python scenes/koi_pilot.py --out out/koi/frames
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # noqa: I001  (must load before bmesh)
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from toonreel.koi import make_koi  # noqa: E402
from toonreel.toon import MB, Toon, _finish, key, setup_render, srgb  # noqa: E402

FPS, FRAMES, VOFF = 30, 915, 0.3
EVENTS = []          # (frame, kind)
LABELS = []          # (text, world_pos, f0, f1)
rnd = random.Random(7)
HIDE = (1e-4, 1e-4, 1e-4)


def F(t):
    """narration time (s) -> frame"""
    return int(round((t + VOFF) * FPS))


# cuts (from words.json)
C_GROW, C_TANKS, C_YARD = F(3.52), F(7.84), F(10.4)
C_FILL, C_WEEK, C_WASTE, C_FIX = F(13.04), F(15.04), F(17.44), F(19.56)
C_SPONGE, C_BACT, C_UV, C_CLEAR = F(21.32), F(22.99), F(25.04), F(27.28)

IX = Vector((-100, 0, 0))
CX = Vector((100, 0, 0))
PR = (2.6, 1.8)            # pond radii
WATER_Z = -0.08

COL = {
    "ink": "#1c1b22", "grass": "#8cc665", "grass2": "#79b457", "dirt": "#8b5e3c", "dirt2": "#a3714a",
    "wood": "#c8925a", "wall": "#a8d8cf", "cab": "#7a5236", "cab2": "#634129", "frame": "#2b2f36",
    "gravel": "#e2d2a8", "plant": "#4fae5a", "liner": "#3f5966", "liner2": "#35505c", "fence": "#d9b38c",
    "leaf": "#5aa64a", "leaf2": "#6fbf55", "trunk": "#8a5a3a", "stone": ["#9aa3a8", "#b4b8b2", "#8a9096", "#c2bfb4"],
    "filter": "#5a7d9a", "filter2": "#3f5a72", "pipe": "#2f3a44", "sponge": "#f2c94c", "pore": "#c99a2e",
    "ball": "#3b4756", "ball2": "#4d5b6d", "bact": "#38d0a5", "waste": "#d0a73a", "algae": "#5fbf3a",
    "algae2": "#4e9e2f", "muck": "#6b4a2b", "panel": "#e9eef2", "backdrop": "#24324a",
}


# ------------------------------------------------------------------ animation helpers
def pop(obj, f, dur=7, sound=True, pitch=None):
    if sound:
        EVENTS.append((f, "pop"))
    s0 = Vector(obj.scale)
    key(obj, "scale", f - 1, HIDE, "CONSTANT")
    key(obj, "scale", f, tuple(s0 * 0.001), "BEZIER")
    key(obj, "scale", f + int(dur * 0.6), tuple(s0 * 1.15))
    key(obj, "scale", f + dur, tuple(s0))


def vanish(obj, f, dur=5, sound=False):
    if sound:
        EVENTS.append((f, "whoosh"))
    s0 = tuple(obj.scale)
    key(obj, "scale", f, s0)
    key(obj, "scale", f + 2, tuple(v * 1.1 for v in s0))
    key(obj, "scale", f + dur, HIDE)


def hide_at(obj, f):
    key(obj, "scale", f - 1, tuple(obj.scale), "CONSTANT")
    key(obj, "scale", f, HIDE, "CONSTANT")


def drop(obj, f, height=1.5, dur=7, kind="thud"):
    loc = Vector(obj.location)
    s = tuple(obj.scale)
    key(obj, "scale", f - 1, HIDE, "CONSTANT")
    key(obj, "scale", f, s, "CONSTANT")
    key(obj, "location", f, (loc.x, loc.y, loc.z + height))
    key(obj, "location", f + dur, tuple(loc))
    key(obj, "location", f + dur + 2, (loc.x, loc.y, loc.z + 0.04))
    key(obj, "location", f + dur + 4, tuple(loc))
    EVENTS.append((f + dur, kind))


def anim(obj, f0, f1, fn, step=2):
    """fn(f) -> (loc|None, rot|None, scale|None); keyed LINEAR every `step` frames."""
    f = f0
    while True:
        loc, rot, sc = fn(f)
        if loc is not None:
            key(obj, "location", f, tuple(loc), "LINEAR")
        if rot is not None:
            key(obj, "rotation_euler", f, tuple(rot), "LINEAR")
        if sc is not None:
            key(obj, "scale", f, tuple(sc), "LINEAR")
        if f >= f1:
            break
        f = min(f1, f + step)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def wag(piv, f0, f1, period=12, amp=20, seed=0):
    ph = random.Random(seed).uniform(0, period)
    anim(piv, f0, f1, lambda f: (None, (0, 0, math.radians(amp) * math.sin(math.tau * (f + ph) / period)), None), 2)


class Yaw:
    """keeps successive yaw angles continuous"""

    def __init__(self):
        self.prev = None

    def __call__(self, a):
        if self.prev is not None:
            while a - self.prev > math.pi:
                a -= math.tau
            while a - self.prev < -math.pi:
                a += math.tau
        self.prev = a
        return a


# ------------------------------------------------------------------ geometry helpers
def ellipse_ring(name, rx, ry, r_out, z, n=64):
    """ground with an elliptical hole (pond)"""
    bm = bmesh.new()
    inner, outer = [], []
    for i in range(n):
        a = math.tau * i / n
        inner.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a), z)))
        outer.append(bm.verts.new((r_out * math.cos(a), r_out * math.sin(a), z)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((inner[i], outer[i], outer[j], inner[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    return _finish(name, bm)


def basin(name, rx, ry, depth, n=64):
    """open elliptical pit, normals facing inward"""
    bm = bmesh.new()
    top, bot = [], []
    for i in range(n):
        a = math.tau * i / n
        top.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a), 0.0)))
        bot.append(bm.verts.new((rx * 0.9 * math.cos(a), ry * 0.9 * math.sin(a), -depth)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], top[j], bot[j], bot[i]))
    bm.faces.new(bot)
    for f in bm.faces:
        f.normal_update()
        c = f.calc_center_median()
        if f.normal.dot(Vector((-c.x, -c.y, 0.5 if len(f.verts) > 4 else 0))) < 0 and len(f.verts) == 4:
            f.normal_flip()
    bot_face = [f for f in bm.faces if len(f.verts) > 4][0]
    if bot_face.normal.z < 0:
        bot_face.normal_flip()
    return _finish(name, bm)


def disc(name, rx, ry, z=0.0, n=48, h=0.0):
    mb = MB().cyl((0, 0, z), 1.0, max(h, 0.002), segs=n, smooth=False)
    o = mb.obj(name)
    o.data.transform(__import__("mathutils").Matrix.Diagonal((rx, ry, 1, 1)))
    return o


def annulus(name, r_in, r_out, n=32):
    bm = bmesh.new()
    a_in = [bm.verts.new((r_in * math.cos(math.tau * i / n), r_in * math.sin(math.tau * i / n), 0)) for i in range(n)]
    a_out = [bm.verts.new((r_out * math.cos(math.tau * i / n), r_out * math.sin(math.tau * i / n), 0)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a_in[i], a_out[i], a_out[j], a_in[j]))
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    return _finish(name, bm)


# ------------------------------------------------------------------ scene
class Scene:
    def __init__(self):
        self.t = Toon(shadow_value=0.64)
        self.cam = None

    # outline helper used by toonreel.koi too
    def mk(self, obj, color, k=0.012, mat=None, sv=None):
        obj.data.materials.append(mat or self.t.material(color, sv))
        if k:
            self.t.outline(obj, k)
        return obj

    def put(self, mb, name, color, k=0.012, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, mat=None):
        o = mb.obj(name)
        o.location, o.rotation_euler = loc, rot
        if parent:
            o.parent = parent
        return self.mk(o, color, k, mat)

    def empty(self, name, loc=(0, 0, 0), parent=None):
        e = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(e)
        e.location = loc
        if parent:
            e.parent = parent
        return e

    def clear_mat(self, name, color, alpha):
        """flat transparent material (water, glass); returns (mat, color socket, alpha socket)"""
        m = bpy.data.materials.new(name)
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = True
        nt = m.node_tree
        nt.nodes.clear()
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = srgb(color)
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        return m, em.inputs["Color"], mix.inputs["Fac"]

    def see_through(self, obj, mat):
        obj.data.materials.append(mat)
        obj.visible_shadow = False
        return obj

    # ================================================================ world
    def world(self):
        scene = bpy.context.scene
        world = bpy.data.worlds.new("Sky")
        scene.world = world
        nt = world.node_tree
        nt.nodes.clear()
        sky = nt.nodes.new("ShaderNodeBackground")
        sky.inputs["Color"].default_value = srgb("#9fd5f0")
        amb = nt.nodes.new("ShaderNodeBackground")
        amb.inputs["Color"].default_value = (0.03, 0.03, 0.035, 1)
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(amb.outputs[0], mix.inputs[1])
        nt.links.new(sky.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 4.5
        sun.angle = math.radians(2)
        so = bpy.data.objects.new("Sun", sun)
        scene.collection.objects.link(so)
        so.rotation_euler = (math.radians(50), 0, math.radians(-32))

    # ================================================================ interior set
    def tank(self, name, base, size=(0.9, 0.4, 0.45), plant=True, parent=None):
        """glass tank; returns its root empty (origin at bottom centre)"""
        w, d, h = size
        root = self.empty(name, base, parent)
        e = 0.022
        fr = MB()
        for z in (e / 2, h - e / 2):
            fr.span(-w / 2, w / 2, -d / 2, -d / 2 + e, z - e / 2, z + e / 2)
            fr.span(-w / 2, w / 2, d / 2 - e, d / 2, z - e / 2, z + e / 2)
            fr.span(-w / 2, -w / 2 + e, -d / 2, d / 2, z - e / 2, z + e / 2)
            fr.span(w / 2 - e, w / 2, -d / 2, d / 2, z - e / 2, z + e / 2)
        for sx in (-1, 1):
            for sy in (-1, 1):
                fr.span(sx * w / 2 - (e if sx > 0 else 0), sx * w / 2 + (0 if sx > 0 else e),
                        sy * d / 2 - (e if sy > 0 else 0), sy * d / 2 + (0 if sy > 0 else e), 0, h)
        self.put(fr, name + "Frame", COL["frame"], 0.006, parent=root)
        glass = MB().span(-w / 2, w / 2, -d / 2, d / 2, 0, h).obj(name + "Glass")
        glass.parent = root
        self.see_through(glass, self.glass_mat)
        wat = MB().span(-w / 2 + 0.01, w / 2 - 0.01, -d / 2 + 0.01, d / 2 - 0.01, 0.01, h * 0.88).obj(name + "Water")
        wat.parent = root
        self.see_through(wat, self.tank_water)
        gr = MB()
        r = random.Random(hash(name) & 0xffff)
        for _ in range(70):
            gr.sphere((r.uniform(-w / 2 + 0.03, w / 2 - 0.03), r.uniform(-d / 2 + 0.03, d / 2 - 0.03), 0.02),
                      r.uniform(0.012, 0.022), scale=(1.2, 1, 0.7), segs=6, rings=4)
        self.put(gr, name + "Gravel", COL["gravel"], 0.003, parent=root)
        if plant:
            pl = MB()
            for k in range(5):
                x = -w / 2 + 0.08 + k * 0.025
                pl.cyl((x, d / 4 - k * 0.03, 0.1 + k * 0.01), 0.025, 0.2 + 0.03 * k, segs=6, r2=0.003)
            self.put(pl, name + "Plant", COL["plant"], 0.004, parent=root)
        return root

    def interior(self):
        o = IX
        self.put(MB().span(-6, 12, -6, 1.0, -0.05, 0), "Floor", COL["wood"], 0, loc=o)
        fl = MB()
        for i in range(-24, 48):
            fl.span(i * 0.25 - 0.004, i * 0.25 + 0.004, -6, 1.0, 0, 0.002)
        self.put(fl, "FloorLines", "#b07d4b", 0, loc=o)
        self.put(MB().span(-6, 12, 1.0, 1.15, 0, 3.4), "BackWall", COL["wall"], 0.01, loc=o)
        self.put(MB().span(-6, 12, 0.98, 1.0, 0, 0.12), "Skirting", "#f4efe6", 0.006, loc=o)
        # picture + lamp + plant
        self.put(MB().span(-0.95, -0.35, 0.95, 0.99, 1.55, 2.05), "Pic", "#f4efe6", 0.01, loc=o)
        self.put(MB().span(-0.88, -0.42, 0.94, 0.95, 1.62, 1.98), "PicArt", "#f0a35e", 0, loc=o)
        self.put(MB().sphere((-0.65, 0.935, 1.8), 0.1, scale=(1, 0.1, 1)), "PicSun", "#f7d266", 0, loc=o)
        lamp = MB().cyl((0.95, 0.6, 0.02), 0.14, 0.04).cyl((0.95, 0.6, 0.8), 0.015, 1.56)
        lamp.cyl((0.95, 0.6, 1.62), 0.2, 0.28, r2=0.12)
        self.put(lamp, "Lamp", "#f4efe6", 0.008, loc=o)
        pot = MB().cyl((-1.2, 0.55, 0.18), 0.16, 0.36, r2=0.2)
        self.put(pot, "Pot", "#d7764a", 0.01, loc=o)
        lv = MB()
        for k in range(7):
            a = k / 7 * math.tau
            lv.sphere((-1.2 + 0.12 * math.cos(a), 0.55 + 0.12 * math.sin(a), 0.55 + 0.05 * (k % 3)), 0.13,
                      scale=(0.6, 0.6, 1.4), segs=8, rings=6)
        self.put(lv, "PotLeaves", COL["leaf"], 0.01, loc=o)
        # cabinet
        cab = MB().span(-0.55, 0.55, -0.27, 0.27, 0, 0.8)
        self.put(cab, "Cabinet", COL["cab"], 0.012, loc=o)
        dr = MB()
        for x0, x1 in ((-0.5, -0.02), (0.02, 0.5)):
            dr.span(x0, x1, -0.285, -0.27, 0.08, 0.72)
        self.put(dr, "Doors", COL["cab2"], 0.006, loc=o)
        self.put(MB().cyl((-0.08, -0.295, 0.45), 0.015, 0.03, rot=(math.pi / 2, 0, 0))
                 .cyl((0.08, -0.295, 0.45), 0.015, 0.03, rot=(math.pi / 2, 0, 0)), "Knobs", "#e5c07b", 0.004, loc=o)
        self.hero_tank = self.tank("HeroTank", o + Vector((0, 0, 0.8)))
        # hero koi: grows
        koi, piv = make_koi(self, self.t, "HeroKoi", length=0.6, pattern="kohaku", seed=3)
        center = o + Vector((0, 0, 0.8))
        yaw = Yaw()

        def grow(f):
            return 0.22 + (1.15 - 0.22) * smooth((f - C_GROW - 5) / 110)

        def fn(f):
            s = grow(f)
            L = 0.6 * s
            A = max(0.04, 0.42 - L / 2 - 0.02)
            th = math.tau * f / 75
            p = Vector((A * math.cos(th), 0.08 * math.sin(th), 0.2 + 0.015 * math.sin(f / 7)))
            v = Vector((-A * math.sin(th), 0.08 * math.cos(th)))
            a = yaw(math.atan2(v.y, v.x))
            cram = smooth((f - 172) / 16)
            if cram > 0:
                tgt = round(a / math.tau) * math.tau + 0.12 * math.sin(f / 11)
                a = a + (tgt - a) * cram
                p = p.lerp(Vector((0.03 * math.sin(f / 13), 0.0, 0.22)), cram)
            return center + p, (0, 0, a), (s, s, s)

        anim(koi, 1, C_YARD, fn, 2)
        wag(piv, 1, C_YARD, 9, 24, 3)
        # cage drops at "cage"
        cg = MB()
        w, d, h = 0.98, 0.48, 0.56
        n = 13
        for i in range(n):
            x = -w / 2 + w * i / (n - 1)
            for y in (-d / 2, d / 2):
                cg.cyl((x, y, h / 2), 0.012, h, segs=6)
        for j in range(6):
            y = -d / 2 + d * j / 5
            for x in (-w / 2, w / 2):
                cg.cyl((x, y, h / 2), 0.012, h, segs=6)
        for z in (0.02, h, h * 0.5):
            cg.span(-w / 2 - 0.02, w / 2 + 0.02, -d / 2 - 0.02, -d / 2 + 0.02, z - 0.015, z + 0.015)
            cg.span(-w / 2 - 0.02, w / 2 + 0.02, d / 2 - 0.02, d / 2 + 0.02, z - 0.015, z + 0.015)
            cg.span(-w / 2 - 0.02, -w / 2 + 0.02, -d / 2, d / 2, z - 0.015, z + 0.015)
            cg.span(w / 2 - 0.02, w / 2 + 0.02, -d / 2, d / 2, z - 0.015, z + 0.015)
        for i in range(n):
            x = -w / 2 + w * i / (n - 1)
            cg.cyl((x, 0, h), 0.012, d, segs=6, rot=(math.pi / 2, 0, 0))
        cage = self.put(cg, "Cage", "#4a505a", 0.006, loc=o + Vector((0, 0, 0.8)))
        drop(cage, F(6.88) - 6, height=1.2, dur=6, kind="clang")
        hide_at(cage, C_TANKS)
        # row of tanks for "hundreds of gallons"
        for i in range(8):
            r = self.tank(f"RowTank{i}", o + Vector((1.05 + i * 1.0, 0.1, 0.0)), plant=(i % 2 == 0))
            pop(r, C_TANKS + 10 + i * 6, dur=7)
        return self

    # ================================================================ backyard
    def tree(self, name, x, y, h):
        self.put(MB().cyl((x, y, h * 0.3), 0.14, h * 0.6, segs=8, r2=0.1), name + "Trunk", COL["trunk"], 0.02)
        mb = MB()
        r = random.Random(hash(name) & 0xfff)
        for _ in range(5):
            mb.sphere((x + r.uniform(-0.5, 0.5), y + r.uniform(-0.5, 0.5), h * 0.7 + r.uniform(-0.2, 0.6)),
                      r.uniform(0.7, 1.0), segs=12, rings=8)
        self.put(mb, name + "Crown", COL["leaf"] if r.random() < 0.5 else COL["leaf2"], 0.03)

    def yard(self):
        g = ellipse_ring("Ground", PR[0], PR[1], 80, 0.0)
        self.mk(g, COL["grass"], 0)
        tufts = MB()
        for _ in range(140):
            a = rnd.uniform(0, math.tau)
            rr = rnd.uniform(1.25, 7)
            x, y = PR[0] * rr * math.cos(a), PR[1] * rr * math.sin(a) * 1.6
            if abs(y) > 6:
                continue
            tufts.cyl((x, y, 0.04), 0.05, 0.08, segs=5, r2=0.0)
        self.put(tufts, "Tufts", COL["grass2"], 0)
        b = basin("Basin", PR[0], PR[1], 0.7)
        self.mk(b, COL["liner"], 0)
        pebbles = MB()
        for _ in range(60):
            a = rnd.uniform(0, math.tau)
            rr = rnd.uniform(0, 0.85)
            pebbles.sphere((PR[0] * 0.9 * rr * math.cos(a), PR[1] * 0.9 * rr * math.sin(a), -0.69),
                           rnd.uniform(0.04, 0.08), scale=(1.2, 1, 0.5), segs=8, rings=5)
        self.put(pebbles, "PondPebbles", COL["liner2"], 0)
        # fence + trees + shrubs
        fe = MB()
        for i in range(-34, 35):
            x = i * 0.26
            fe.span(x - 0.11, x + 0.11, 6.0, 6.06, 0, 1.6 + 0.05 * (i % 2))
        fe.span(-9, 9, 5.95, 6.0, 0.35, 0.45).span(-9, 9, 5.95, 6.0, 1.2, 1.3)
        self.put(fe, "Fence", COL["fence"], 0.012)
        for nm, x, y, h in (("T1", -5.6, 4.4, 3.6), ("T2", 5.8, 4.6, 4.0), ("T3", -7.5, 0.8, 3.2), ("T4", 7.8, 1.5, 3.4)):
            self.tree(nm, x, y, h)
        sh = MB()
        for x in (-3.4, -2.2, 1.4, 2.8, 4.2):
            sh.sphere((x, 5.4, 0.35), 0.55, scale=(1.3, 0.8, 0.8), segs=12, rings=8)
        self.put(sh, "Shrubs", COL["leaf2"], 0.02)
        fl = MB()
        for _ in range(26):
            x, y = rnd.uniform(-4.5, 4.5), rnd.uniform(4.8, 5.6)
            fl.sphere((x, y, rnd.uniform(0.5, 0.8)), 0.07, segs=6, rings=4)
        self.put(fl, "Flowers", "#f28db2", 0.006)
        # stepping stones toward camera
        ss = MB()
        for i, (x, y) in enumerate(((2.9, -1.9), (3.5, -2.7), (4.2, -3.4))):
            ss.cyl((x, y, 0.01), 0.32, 0.04, segs=10)
        self.put(ss, "Steps", "#c9c3b5", 0.01)

        # ---- shot D: the old tank on the lawn, then it's gone
        lawn_tank = self.tank("LawnTank", (-1.7, -2.4, 0.0))
        lk, lp = make_koi(self, self.t, "LawnKoi", length=0.6, pattern="kohaku", seed=3)
        lk.parent = lawn_tank
        lk.location = (0.02, 0, 0.22)
        lk.scale = (1.15, 1.15, 1.15)
        lk.rotation_euler = (0, 0, 0.1)
        wag(lp, C_YARD, C_YARD + 40, 9, 16, 5)
        vanish(lawn_tank, F(10.8) + 2, 6, sound=True)

        # ---- dig: grass lid goes, dirt piles appear
        lid = disc("Lid", PR[0] * 1.01, PR[1] * 1.01, 0.004)
        self.mk(lid, COL["grass"], 0)
        dig = F(11.84) - 2
        key(lid, "scale", dig, (1, 1, 1))
        key(lid, "scale", dig + 6, (0.001, 0.001, 1))
        key(lid, "scale", dig + 7, HIDE, "CONSTANT")
        EVENTS.append((dig, "dig"))
        piles = []
        for nm, (x, y), s in (("PileA", (-3.9, 2.2), 1.0), ("PileB", (-4.2, 0.9), 0.7)):
            mb = MB().sphere((0, 0, 0), 0.9 * s, scale=(1.2, 1, 0.55), segs=14, rings=8)
            for _ in range(6):
                mb.sphere((rnd.uniform(-0.9, 0.9) * s, rnd.uniform(-0.7, 0.7) * s, 0.05), 0.12 * s, segs=6, rings=4)
            p = self.put(mb, nm, COL["dirt"], 0.015, loc=(x, y, 0))
            piles.append(p)
        pop(piles[0], dig + 1, 8)
        pop(piles[1], dig + 4, 8, sound=False)
        sh = MB().beam((0, 0, 0), (0, 0, 1.1), 0.04, 0.04).box((0, 0, -0.12), (0.24, 0.03, 0.3))
        shovel = self.put(sh, "Shovel", "#9aa3ad", 0.008, loc=(-3.6, 2.2, 0.45), rot=(0.35, -0.3, 0))
        pop(shovel, dig + 6, 7, sound=False)
        for o_ in piles + [shovel]:
            hide_at(o_, C_FIX)
        # stone ring
        n = 26
        f0 = F(12.16)
        for i in range(n):
            a = math.tau * i / n + rnd.uniform(-0.05, 0.05)
            sc = rnd.uniform(0.2, 0.3)
            st = self.put(MB().sphere((0, 0, 0), 1.0, scale=(1.25, 1.0, 0.55), segs=12, rings=7),
                          f"Stone{i}", rnd.choice(COL["stone"]), 0.012,
                          loc=(PR[0] * 1.03 * math.cos(a), PR[1] * 1.03 * math.sin(a), 0.02),
                          rot=(0, 0, a + rnd.uniform(-0.3, 0.3)))
            st.scale = (sc, sc, sc)
            pop(st, f0 + i, 6, sound=(i % 3 == 0))

        # ---- water: rises, turns green, clears
        self.pond_mat, wcol, walpha = self.clear_mat("PondWater", "#5fb7d6", 0.42)
        water = self.see_through(disc("Water", PR[0] * 0.995, PR[1] * 0.995, 0.0), self.pond_mat)
        water.location = (0, 0, -0.68)
        key(water, "scale", C_FILL - 1, HIDE, "CONSTANT")
        key(water, "scale", C_FILL, (0.9, 0.9, 1), "CONSTANT")
        key(water, "location", C_FILL, (0, 0, -0.68))
        key(water, "scale", C_FILL + 18, (1, 1, 1))
        key(water, "location", C_FILL + 18, (0, 0, WATER_Z))
        EVENTS.append((C_FILL, "fill"))
        for f, c, al in ((C_WEEK + 14, "#5fb7d6", 0.42), (C_WEEK + 46, "#6c9c37", 0.62),
                         (C_CLEAR - 3, "#6c9c37", 0.62), (C_CLEAR, "#5fb7d6", 0.42)):
            interp = "CONSTANT" if f == C_CLEAR - 3 else "BEZIER"
            from toonreel.toon import _prefs
            _prefs.edit.keyframe_new_interpolation_type = interp
            wcol.default_value = srgb(c)
            wcol.keyframe_insert("default_value", frame=f)
            walpha.default_value = al
            walpha.keyframe_insert("default_value", frame=f)
        gl = MB()
        for (x, y, s) in ((-1.2, -0.6, 0.5), (0.9, 0.7, 0.35), (1.4, -0.4, 0.25), (-0.4, 0.9, 0.3)):
            gl.sphere((x, y, 0.004), s, scale=(1.0, 0.12, 0.01), segs=10, rings=4)
        glint = self.put(gl, "Glints", "#ffffff", 0, parent=water, mat=self.t.glow("#ffffff", 1.0))
        glint.location = (0, 0, 0.002)
        self.water = water

        # ---- koi go in
        self.pond_koi = []
        specs = [("kohaku", 0.55, 1.7, 1.0, 190, 1, 0.0, -0.26), ("ogon", 0.5, 1.3, 0.75, 160, -1, 2.0, -0.3),
                 ("showa", 0.5, 1.9, 0.9, 230, 1, 3.6, -0.36), ("sanke", 0.46, 1.0, 0.55, 140, -1, 4.8, -0.22),
                 ("kohaku", 0.42, 1.5, 0.6, 175, 1, 1.1, -0.42)]
        land0 = F(13.68) + 6
        for i, (pat, L, A, B, per, dirn, th0, z) in enumerate(specs):
            k, piv = make_koi(self, self.t, f"PondKoi{i}", length=L, pattern=pat, seed=10 + i)
            land = land0 + i * 4
            yaw = Yaw()

            def fn(f, A=A, B=B, per=per, dirn=dirn, th0=th0, z=z, land=land, yaw=yaw):
                th = th0 + dirn * math.tau * (f - land) / per
                p = Vector((A * math.cos(th), B * math.sin(th), z + 0.02 * math.sin(f / 9 + th0)))
                v = dirn * Vector((-A * math.sin(th), B * math.cos(th)))
                a = yaw(math.atan2(v.y, v.x))
                if f < land - 8:
                    return p + Vector((0, 0, 1.6 - z)), (0, 0.9, a), HIDE
                if f < land:
                    s = (f - (land - 8)) / 8
                    return p + Vector((0, 0, (1.6 - z) * (1 - s * s))), (0, 0.9 * (1 - s), a), (1, 1, 1)
                return p, (0, 0, a), (1, 1, 1)

            anim(k, land - 10, FRAMES, fn, 2)
            wag(piv, land, FRAMES, 11 + i, 20, 20 + i)
            self.splash(Vector((A * math.cos(th0), B * math.sin(th0), WATER_Z + 0.01)), land, i)
            self.pond_koi.append(k)

        # ---- a week later: algae
        self.algae = []
        for i in range(22):
            a = rnd.uniform(0, math.tau)
            rr = math.sqrt(rnd.uniform(0.1, 0.9))
            if rnd.random() < 0.5:   # floating mats near the edge
                rr = rnd.uniform(0.8, 0.95)
            p = (PR[0] * rr * math.cos(a), PR[1] * rr * math.sin(a), WATER_Z + 0.012)
            mb = MB()
            for _ in range(rnd.randint(2, 4)):
                mb.sphere((rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12), 0), rnd.uniform(0.08, 0.16),
                          scale=(1.2, 1, 0.18), segs=10, rings=5)
            al = self.put(mb, f"Algae{i}", rnd.choice((COL["algae"], COL["algae2"])), 0.006, loc=p,
                          rot=(0, 0, rnd.uniform(0, math.tau)))
            pop(al, C_WEEK + 22 + i * 2, 7, sound=(i % 4 == 0))
            f_grow = F(18.72) + i // 2
            key(al, "scale", f_grow, (1, 1, 1))
            key(al, "scale", f_grow + 10, (1.6, 1.6, 1.0))
            hide_at(al, C_CLEAR)
            self.algae.append(al)
        # ---- fish waste sinking + algae fuzz around it
        for i in range(12):
            x, y = rnd.uniform(-0.9, 0.9), rnd.uniform(-0.5, 0.7)
            pel = self.put(MB().sphere((0, 0, 0), 0.03, scale=(1.6, 1, 1), segs=8, rings=5), f"Waste{i}",
                           COL["muck"], 0.004, loc=(x, y, -0.25))
            f0 = F(17.76) + i * 2
            key(pel, "scale", f0 - 1, HIDE, "CONSTANT")
            key(pel, "scale", f0, (1, 1, 1), "CONSTANT")
            key(pel, "location", f0, (x, y, -0.25))
            key(pel, "location", f0 + 28, (x + rnd.uniform(-0.1, 0.1), y, -0.64))
            hide_at(pel, C_CLEAR)
            if i % 2 == 0:
                EVENTS.append((f0, "plip"))
            fz = MB()
            for _ in range(6):
                fz.sphere((rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1), rnd.uniform(0.0, 0.08)), rnd.uniform(0.03, 0.06),
                          segs=6, rings=4)
            fu = self.put(fz, f"Fuzz{i}", COL["algae"], 0.004, loc=(x, y, -0.64))
            pop(fu, F(18.72) + i, 6, sound=False)
            hide_at(fu, C_CLEAR)

        # ---- the filter shows up
        fx, fy = 3.5, 1.7
        fb = MB().span(-0.45, 0.45, -0.35, 0.35, 0, 0.75)
        filt = self.put(fb, "FilterBox", COL["filter"], 0.014, loc=(fx, fy, 0))
        lid2 = self.put(MB().span(-0.48, 0.48, -0.38, 0.38, 0, 0.08), "FilterLid", COL["filter2"], 0.01,
                        loc=(0, 0, 0.75), parent=filt)
        uv = self.put(MB().cyl((0, 0, 0.18), 0.09, 0.36).cyl((0, 0, 0.36), 0.1, 0.04), "FilterUV", "#eef0f2", 0.008,
                      loc=(0.25, 0, 0.83), parent=filt)
        self.put(MB().cyl((0, 0, 0.2), 0.095, 0.05), "UVRing", "#9b6bff", 0.004, loc=(0.25, 0, 0.83), parent=filt)
        drop(filt, F(19.76) + 2, height=1.6, dur=7)
        pipe_in = MB().beam((2.1, 0.55, -0.3), (2.75, 0.75, 0.25), 0.09, 0.09).beam((2.75, 0.75, 0.25), (fx - 0.45, fy - 0.2, 0.5),
                                                                                         0.09, 0.09)
        pi_ = self.put(pipe_in, "PipeIn", COL["pipe"], 0.008)
        pop(pi_, F(20.48) - 2, 7)
        pipe_out = MB().beam((fx - 0.2, fy + 0.3, 0.6), (2.6, 1.75, 0.35), 0.09, 0.09)
        po_ = self.put(pipe_out, "PipeOut", COL["pipe"], 0.008)
        pop(po_, F(20.48) + 4, 7)
        fall = MB().poly([(2.6, 1.72, 0.32), (2.6, 1.86, 0.32), (2.2, 1.6, WATER_Z), (2.2, 1.46, WATER_Z)], [(0, 1, 2, 3)])
        fall_o = self.see_through(fall.obj("Spill"), self.clear_mat("Spill", "#bfe9f7", 0.7)[0])
        pop(fall_o, F(20.48) + 10, 6, sound=False)
        EVENTS.append((F(20.48) + 10, "trickle"))

        # ---- happy ending: lily pads + flowers
        for i, (x, y, s) in enumerate(((-1.4, 0.6, 0.32), (1.2, -0.7, 0.28), (-0.3, -1.1, 0.24), (1.8, 0.5, 0.26))):
            bm = bmesh.new()
            n = 20
            c = bm.verts.new((0, 0, 0))
            ring = [bm.verts.new((s * math.cos(0.4 + (math.tau - 0.5) * j / n), s * math.sin(0.4 + (math.tau - 0.5) * j / n), 0))
                    for j in range(n + 1)]
            for j in range(n):
                bm.faces.new((c, ring[j], ring[j + 1]))
            pad = _finish(f"Pad{i}", bm)
            sol = pad.modifiers.new("T", "SOLIDIFY")
            sol.thickness = 0.02
            pad.location = (x, y, WATER_Z + 0.015)
            pad.rotation_euler = (0, 0, rnd.uniform(0, math.tau))
            self.mk(pad, "#4c9a3d", 0.01)
            pop(pad, C_CLEAR + 4 + 3 * i, 7)
            if i % 2 == 0:
                fmb = MB()
                for j in range(6):
                    a = math.tau * j / 6
                    fmb.sphere((0.07 * math.cos(a), 0.07 * math.sin(a), 0.05), 0.06, scale=(1.5, 0.7, 0.6), segs=8, rings=5)
                fo = self.put(fmb, f"Lotus{i}", "#f7a8c8", 0.006, loc=(x, y, WATER_Z + 0.03))
                self.put(MB().sphere((0, 0, 0.07), 0.035), f"LotusC{i}", "#ffd84a", 0.004, parent=fo)
                pop(fo, C_CLEAR + 16 + 3 * i, 7)
        return self

    def splash(self, p, f, i):
        EVENTS.append((f, "splash"))
        ring = annulus(f"Splash{i}", 0.8, 1.0)
        ring.location = p
        self.mk(ring, "#e8f7ff", 0.0)
        key(ring, "scale", f - 1, HIDE, "CONSTANT")
        key(ring, "scale", f, (0.15, 0.15, 1), "LINEAR")
        key(ring, "scale", f + 10, (0.55, 0.45, 1))
        key(ring, "scale", f + 16, (0.7, 0.6, 1))
        key(ring, "scale", f + 18, HIDE, "CONSTANT")
        for j in range(6):
            a = math.tau * j / 6 + i
            d = self.put(MB().sphere((0, 0, 0), 0.035, segs=6, rings=4), f"Drop{i}_{j}", "#e8f7ff", 0.004, loc=p)
            v = Vector((math.cos(a) * 0.4, math.sin(a) * 0.4, 0))

            def fn(fr, v=v):
                t = (fr - f) / 12
                if t < 0 or t > 1:
                    return p, None, HIDE
                return p + v * t + Vector((0, 0, 0.5 * 4 * t * (1 - t))), None, (1, 1, 1)

            anim(d, f - 1, f + 13, fn, 1)

    # ================================================================ filter cutaway
    def cutaway(self):
        o = CX
        self.put(MB().span(-12, 12, 2.0, 2.1, -6, 12), "Backdrop", COL["backdrop"], 0, loc=o)
        self.put(MB().span(-12, 12, -12, 2.0, -0.4, -0.3), "Stage", "#1d2a3f", 0, loc=o)
        W2, D2, H = 0.8, 0.4, 3.6
        sh = MB()
        sh.span(-W2, W2, D2, D2 + 0.08, -0.08, H)                 # back
        sh.span(-W2 - 0.08, -W2, -D2, D2 + 0.08, -0.08, H)        # sides
        sh.span(W2, W2 + 0.08, -D2, D2 + 0.08, -0.08, H)
        sh.span(-W2 - 0.08, W2 + 0.08, -D2, D2 + 0.08, -0.16, 0)  # floor
        self.put(sh, "Shell", COL["panel"], 0.014, loc=o)
        cut = MB()   # orange cut edges facing the camera
        for x0, x1 in ((-W2 - 0.08, -W2), (W2, W2 + 0.08)):
            cut.span(x0, x1, -D2 - 0.004, -D2, -0.08, H)
        cut.span(-W2 - 0.08, W2 + 0.08, -D2 - 0.004, -D2, -0.16, 0)
        self.put(cut, "CutEdge", "#f4a634", 0, loc=o)
        plates = MB()
        for z in (1.2, 2.4):
            plates.span(-W2, W2, -D2, D2, z - 0.03, z + 0.03)
        self.put(plates, "Plates", "#cfd7de", 0.01, loc=o)
        holes = MB()
        for z in (1.2, 2.4):
            for k in range(9):
                holes.cyl((-0.68 + k * 0.17, -D2 - 0.002, z), 0.016, 0.004, segs=8, rot=(math.pi / 2, 0, 0))
        self.put(holes, "PlateHoles", "#5c6672", 0, loc=o)
        wat = MB().span(-W2 + 0.005, W2 - 0.005, -D2 + 0.005, D2 - 0.005, 0.0, H - 0.15).obj("TowerWater")
        wat.location = o
        self.see_through(wat, self.clear_mat("TowerWater", "#6fc3e0", 0.22)[0])
        # inlet (top left) and outlet (bottom right)
        self.put(MB().beam((-2.0, 0, 3.4), (-0.55, 0, 3.4), 0.16, 0.16).beam((-0.55, 0, 3.48), (-0.55, 0, 3.25), 0.16, 0.16),
                 "Inlet", COL["pipe"], 0.01, loc=o)
        self.put(MB().beam((W2, 0, 0.3), (2.2, 0, 0.3), 0.16, 0.16), "Outlet", COL["pipe"], 0.01, loc=o)

        # --- chamber 1: sponge
        sp = MB().span(-0.7, 0.7, -0.33, 0.33, 2.5, 3.15)
        sponge = self.put(sp, "Sponge", COL["sponge"], 0.012, loc=o)
        pores = MB()
        for _ in range(34):
            pores.sphere((rnd.uniform(-0.65, 0.65), -0.335, rnd.uniform(2.55, 3.1)), rnd.uniform(0.02, 0.04),
                         scale=(1.3, 0.2, 1), segs=8, rings=4)
        pr_ = self.put(pores, "Pores", COL["pore"], 0, loc=(0, 0, 0), parent=sponge)
        pr_.location = (0, 0, 0)
        sponge_f = C_SPONGE + 2
        pop(sponge, sponge_f, 8)
        LABELS.append(("SPONGE", o + Vector((-0.55, -0.35, 3.1)), sponge_f + 4, C_CLEAR - 1))
        for i in range(16):
            start = o + Vector((-0.55, 0, 3.32))
            if i % 2:
                end = o + Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.25, 0.15), 3.19))
            else:
                end = o + Vector((rnd.uniform(-0.6, 0.6), -0.37, rnd.uniform(2.6, 3.1)))
            d = self.put(MB().sphere((0, 0, 0), 0.045, scale=(1.3, 1, 0.9), segs=8, rings=5), f"Muck{i}", COL["muck"],
                         0.005, loc=start)
            f0 = sponge_f + 4 + int(i * 2.4)

            def fn(f, start=start, end=end, f0=f0):
                t = (f - f0) / 16
                if t < 0:
                    return start, None, HIDE
                e = smooth(t)
                return start.lerp(end, e) + Vector((0, 0, 0.12 * math.sin(math.pi * e))), None, (1, 1, 1)

            anim(d, f0 - 1, f0 + 17, fn, 1)
            if i % 3 == 0:
                EVENTS.append((f0 + 16, "squish"))

        # --- chamber 2: bio balls + bacteria
        centers = []
        tries = 0
        while len(centers) < 30 and tries < 4000:
            tries += 1
            c = Vector((rnd.uniform(-0.66, 0.66), rnd.uniform(-0.26, 0.26), rnd.uniform(1.35, 2.25)))
            if all((c - q).length > 0.23 for q in centers):
                centers.append(c)
        bact_f = C_BACT + 1
        for i, c in enumerate(centers):
            mb = MB().sphere((0, 0, 0), 0.11, segs=12, rings=8)
            for k in range(3):  # spiky ring look
                mb.cyl((0, 0, 0), 0.125, 0.02, segs=12, rot=(0, k * math.pi / 3, 0))
            b = self.put(mb, f"Bio{i}", COL["ball"] if i % 2 else COL["ball2"], 0.006, loc=o + c,
                         rot=(rnd.random(), rnd.random(), rnd.random()))
            pop(b, bact_f + i // 2, 6, sound=(i % 5 == 0))
        LABELS.append(("BACTERIA", o + Vector((-0.5, -0.36, 1.95)), bact_f + 8, C_CLEAR - 1))
        for i in range(46):
            c = rnd.choice(centers)
            dv = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, -0.2), rnd.uniform(-1, 1))).normalized()
            p = o + c + dv * 0.13
            bc = self.put(MB().sphere((0, 0, 0), 0.022, scale=(2.2, 1, 1), segs=8, rings=5), f"Bact{i}", COL["bact"], 0.004,
                          loc=p, rot=(0, 0, rnd.uniform(0, math.tau)))
            fb = bact_f + 12 + i // 3
            pop(bc, fb, 5, sound=False)
            ph = rnd.uniform(0, 6)
            anim(bc, fb + 6, C_CLEAR, lambda f, ph=ph, r0=bc.rotation_euler.z: (None, (0, 0, r0 + 0.5 * math.sin(f / 3 + ph)), None), 3)
        EVENTS.append((bact_f + 12, "fizz"))
        for i in range(14):   # waste from above is eaten by bacteria
            start = o + Vector((rnd.uniform(-0.6, 0.6), -0.1, 2.36))
            end = o + rnd.choice(centers) + Vector((0, -0.14, 0.05))
            w = self.put(MB().sphere((0, 0, 0), 0.04, segs=8, rings=5), f"Ammo{i}", COL["waste"], 0.005, loc=start)
            f0 = bact_f + 16 + i * 2

            def fn(f, start=start, end=end, f0=f0):
                t = (f - f0) / 18
                if t < 0:
                    return start, None, HIDE
                if t <= 1:
                    return start.lerp(end, smooth(t)), None, (1, 1, 1)
                k = max(0.0, 1 - (t - 1) * 3)
                return end, None, (k + 1e-4,) * 3 if k > 0 else HIDE

            anim(w, f0 - 1, f0 + 26, fn, 1)

        # --- chamber 3: UV lamp
        lamp_root = self.empty("UVLamp", o + Vector((0, 0, 0.62)))
        sleeve = MB().cyl((0, 0, 0), 0.12, 1.36, segs=20, rot=(0, math.pi / 2, 0)).obj("Sleeve")
        sleeve.parent = lamp_root
        self.see_through(sleeve, self.clear_mat("Sleeve", "#ffffff", 0.18)[0])
        self.put(MB().cyl((-0.72, 0, 0), 0.13, 0.1, segs=16, rot=(0, math.pi / 2, 0))
                 .cyl((0.72, 0, 0), 0.13, 0.1, segs=16, rot=(0, math.pi / 2, 0)), "LampCaps", "#8a95a3", 0.008, parent=lamp_root)
        rod_mat = self.t.glow("#9097a3", 1.0)
        em = rod_mat.node_tree.nodes["Emission"]
        uv_f = C_UV + 1
        from toonreel.toon import _prefs
        _prefs.edit.keyframe_new_interpolation_type = "CONSTANT"
        em.inputs["Color"].keyframe_insert("default_value", frame=1)
        em.inputs["Strength"].keyframe_insert("default_value", frame=1)
        em.inputs["Color"].default_value = srgb("#c9a8ff")
        em.inputs["Strength"].default_value = 5.0
        em.inputs["Color"].keyframe_insert("default_value", frame=uv_f)
        em.inputs["Strength"].keyframe_insert("default_value", frame=uv_f)
        rod = self.put(MB().cyl((0, 0, 0), 0.045, 1.3, segs=12, rot=(0, math.pi / 2, 0)), "Rod", "", 0.006,
                       parent=lamp_root, mat=rod_mat)
        rod.visible_shadow = False
        halo = MB().cyl((0, 0, 0), 0.34, 1.4, segs=24, rot=(0, math.pi / 2, 0)).obj("Halo")
        halo.parent = lamp_root
        self.see_through(halo, self.clear_mat("Halo", "#b48cff", 0.22)[0])
        pop(halo, uv_f, 6, sound=False)
        EVENTS.append((uv_f, "hum"))
        LABELS.append(("UV LAMP", o + Vector((-0.45, -0.3, 0.75)), uv_f + 3, C_CLEAR - 1))
        for i in range(16):
            start = o + Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.25, 0.0), 1.15))
            end = o + Vector((start.x - o.x + rnd.uniform(-0.1, 0.1), -0.12, 0.62 + rnd.choice((-1, 1)) * 0.2))
            g = self.put(MB().sphere((0, 0, 0), 0.04, segs=8, rings=5), f"Cell{i}", COL["algae"], 0.005, loc=start)
            f0 = uv_f + 4 + int(i * 2.2)

            def fn(f, start=start, end=end, f0=f0):
                t = (f - f0) / 16
                if t < 0:
                    return start, None, HIDE
                if t <= 1:
                    return start.lerp(end, smooth(t)), None, (1, 1, 1)
                k = (t - 1) * 16 / 5
                if k > 1:
                    return end, None, HIDE
                return end, None, ((1 + 0.8 * k) * (1 - k) + 1e-3,) * 3

            anim(g, f0 - 1, f0 + 22, fn, 1)
            if i % 2 == 0:
                EVENTS.append((f0 + 16, "zap"))
        return self

    # ================================================================ camera
    def camera(self):
        scene = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.clip_start, cd.clip_end = 0.05, 500
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
        self.cam = cam
        V = Vector
        shots = [
            # f0, f1, loc0, loc1, tgt0, tgt1, lens
            (1, C_GROW - 1, IX + V((0.22, -1.05, 1.18)), IX + V((0.12, -0.92, 1.1)), IX + V((0.02, 0, 1.0)), IX + V((0, 0, 1.0)), 30),
            (C_GROW, C_TANKS - 1, IX + V((0.15, -1.15, 1.2)), IX + V((0.3, -2.0, 1.5)), IX + V((0, 0, 1.02)), IX + V((0, 0, 1.08)), 28),
            (C_TANKS, C_YARD - 1, IX + V((-1.1, -2.2, 1.7)), IX + V((-2.4, -3.6, 2.6)), IX + V((0.7, 0.2, 0.8)), IX + V((2.4, 0.4, 0.5)), 26),
            (C_YARD, C_FILL - 1, V((-2.2, -4.7, 1.3)), V((-0.6, -6.6, 3.7)), V((-1.6, -2.2, 0.25)), V((-0.3, -0.2, -0.1)), 28),
            (C_FILL, C_WEEK - 1, V((2.4, -5.4, 3.1)), V((1.7, -4.7, 2.6)), V((0, 0, -0.25)), V((0, 0, -0.25)), 30),
            (C_WEEK, C_WASTE - 1, V((0.1, -3.9, 5.8)), V((0.4, -3.1, 5.0)), V((0, -0.1, -0.2)), V((0.1, 0, -0.2)), 28),
            (C_WASTE, C_FIX - 1, V((-0.8, -2.5, 1.25)), V((-0.5, -2.0, 0.95)), V((0.1, 0.2, -0.45)), V((0.1, 0.2, -0.5)), 30),
            (C_FIX, C_SPONGE - 1, V((0.0, -4.6, 2.7)), V((0.6, -4.0, 2.3)), V((2.3, 0.9, 0.25)), V((2.5, 1.1, 0.3)), 28),
            (C_SPONGE, C_BACT - 1, CX + V((1.0, -3.3, 3.35)), CX + V((0.75, -2.9, 3.15)), CX + V((0, 0, 2.85)), CX + V((0, 0, 2.85)), 30),
            (C_BACT, C_UV - 1, CX + V((1.1, -3.2, 2.15)), CX + V((0.85, -2.85, 1.95)), CX + V((0, 0, 1.8)), CX + V((0, 0, 1.78)), 30),
            (C_UV, C_CLEAR - 1, CX + V((1.0, -3.0, 1.05)), CX + V((1.6, -6.0, 2.2)), CX + V((0, 0, 0.75)), CX + V((0, 0, 1.75)), 30),
            (C_CLEAR, FRAMES, None, None, V((0, -0.2, -0.3)), V((0, 0, -0.25)), 28),
        ]
        prev = None
        for f0, f1, l0, l1, t0, t1, lens in shots:
            for f in range(f0, f1 + 1):
                t = (f - f0) / max(1, f1 - f0)
                e = 0.65 * smooth(t) + 0.35 * t
                if l0 is None:   # final orbit
                    ang = math.radians(-118 + 46 * e)
                    rr = 4.9 - 0.5 * e
                    loc = V((rr * math.cos(ang), rr * math.sin(ang), 3.3 - 0.5 * e))
                else:
                    loc = l0.lerp(l1, e)
                tgt = t0.lerp(t1, e)
                q = (tgt - loc).to_track_quat("-Z", "Y")
                rot = q.to_euler("XYZ", prev) if prev is not None and f != f0 else q.to_euler("XYZ")
                prev = rot
                key(cam, "location", f, tuple(loc), "LINEAR")
                key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
                cd.lens = lens
                cd.keyframe_insert("lens", frame=f)
        return cam

    def build(self):
        self.glass_mat = self.clear_mat("Glass", "#dff4fb", 0.12)[0]
        self.tank_water = self.clear_mat("TankWater", "#7cc6e0", 0.3)[0]
        self.world()
        self.interior()
        self.yard()
        self.cutaway()
        self.camera()


def export_meta(path, cam):
    scene = bpy.context.scene
    labels = []
    for text, pos, f0, f1 in LABELS:
        pts = {}
        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            v = world_to_camera_view(scene, cam, pos)
            pts[f] = [round(v.x, 4), round(1 - v.y, 4)]
        labels.append({"text": text, "f0": f0, "f1": f1, "pos": pts})
    meta = {
        "fps": FPS, "frames": FRAMES, "voff": VOFF,
        "events": [{"frame": f, "kind": k} for f, k in sorted(EVENTS)],
        "labels": labels,
        "chips": [[C_GROW + 6, F(5.2), "Year 1"], [F(5.2) + 1, C_TANKS - 1, "Year 2"], [C_WEEK, C_WASTE - 1, "1 week later"]],
        "check": C_CLEAR + 2, "hearts": F(28.4),
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/koi/frames")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=FPS, samples=a.samples)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    print(f"objects: {len(bpy.data.objects)}  verts: {sum(len(m.vertices) for m in bpy.data.meshes)}")
    if a.meta:
        export_meta(a.meta, s.cam)
        return
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    os.makedirs(a.out, exist_ok=True)
    if a.stills:
        for f in [int(x) for x in a.stills.split(",")]:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(os.path.abspath(a.out), f"still_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        return
    scene.frame_start, scene.frame_end = a.start, a.end
    scene.render.filepath = os.path.join(os.path.abspath(a.out), "")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
