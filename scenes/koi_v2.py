"""Koi pilot v2 (29 s): "build a pond koi can live in for decades".

Narration: out/koi2/voice/voice.mp3 + words.json (ElevenLabs, timings drive the cuts).
Sets (camera hard-cuts between them):
    underwater (x=-100)  one koi grows over the years
    backyard   (origin)  stakes, finished pond, lily pads, waterfall, heron, cave, winter, spring, leap
    section    (x=+100)  pond cross-section: dig, 3 ft ruler, warm/cool layers, ice in winter

    .venv/bin/python scenes/koi_v2.py --stills 50,110,200,250,310,360,420,470,540,620,690,800 --scale 50 --out out/koi2/test
    .venv/bin/python scenes/koi_v2.py --meta out/koi2/meta.json
    .venv/bin/python scenes/koi_v2.py --samples 4 --out out/koi2/frames
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # noqa: I001  (must load before bmesh)
import bmesh  # noqa: F401
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import koi_pilot as kp  # noqa: E402
from koi_pilot import (COL, HIDE, PR, WATER_Z, Yaw, anim, annulus, basin, disc, drop, ellipse_ring,  # noqa: E402
                       hide_at, pop, smooth, vanish, wag)
from toonreel.koi import make_koi  # noqa: E402
from toonreel.toon import MB, key, set_interp, setup_render, srgb  # noqa: E402

FPS, FRAMES, VOFF = 30, 870, 0.4
EVENTS = kp.EVENTS
LABELS = []
rnd = random.Random(12)


def F(t):
    return int(round((t + VOFF) * FPS))


# ---- cuts / beats from the narration (out/koi2/voice/words.json)
B_BUILD, B_DIG, B_THREE, B_BOTTOM, B_SUMMER = F(2.0), F(4.32), F(5.72), F(6.96), F(8.0)
B_NEVER, B_FREEZE, B_ADD, B_LILY, B_FALL, B_OXY = F(8.72), F(9.12), F(10.56), F(10.8), F(12.48), F(13.2)
B_HERON, B_MEAL, B_GIVE, B_CAVE, B_COLD, B_SLOW = F(14.16), F(15.6), F(16.48), F(17.2), F(18.64), F(20.28)
B_STOP, B_SPRING, B_GET, B_KOI, B_OUT, B_END = F(21.84), F(22.8), F(23.68), F(24.88), F(25.6), F(26.48)

UX = Vector((-100, 0, 0))
CX = Vector((100, 0, 0))
SKY_SUMMER, SKY_WINTER = "#9fd5f0", "#c3d1de"
WINTER_YARD = (B_COLD, B_SPRING - 1)
WINTER_SECTION = (B_NEVER, B_ADD - 1)
SNOW = "#f4f8fb"


def box(s, name, x0, x1, y0, y1, z0, z1, color, k=0.012, parent=None):
    """box with its origin at its centre (so pops scale in place)"""
    c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    mb = MB().box((0, 0, 0), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))
    return s.put(mb, name, color, k, loc=c, parent=parent)


def key_socket(sock, frame, value, interp="BEZIER"):
    sock.default_value = value
    sock.keyframe_insert("default_value", frame=frame)
    set_interp(sock, "default_value", frame, interp)


class Scene(kp.Scene):
    # ================================================================ world + seasons
    def world(self):
        scene = bpy.context.scene
        world = bpy.data.worlds.new("Sky")
        scene.world = world
        nt = world.node_tree
        nt.nodes.clear()
        self.sky = nt.nodes.new("ShaderNodeBackground")
        amb = nt.nodes.new("ShaderNodeBackground")
        amb.inputs["Color"].default_value = (0.03, 0.03, 0.035, 1)
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(amb.outputs[0], mix.inputs[1])
        nt.links.new(self.sky.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 4.5
        sun.angle = math.radians(2)
        so = bpy.data.objects.new("Sun", sun)
        scene.collection.objects.link(so)
        so.rotation_euler = (math.radians(50), 0, math.radians(-32))
        sky = self.sky.inputs["Color"]
        key_socket(sky, 1, srgb(SKY_SUMMER), "CONSTANT")
        key_socket(self.t.tint, 1, (1, 1, 1, 1), "CONSTANT")
        for f0, f1 in (WINTER_SECTION, WINTER_YARD):
            key_socket(sky, f0, srgb(SKY_WINTER), "CONSTANT")
            key_socket(sky, f1 + 1, srgb(SKY_SUMMER), "CONSTANT")
            key_socket(self.t.tint, f0, srgb("#dfe7f6"), "CONSTANT")
            key_socket(self.t.tint, f1 + 1, (1, 1, 1, 1), "CONSTANT")
        self.sun_light = sun

    def snowfall(self, name, center, size, f0, f1, n=60):
        for i in range(n):
            p0 = center + Vector((rnd.uniform(-size.x, size.x), rnd.uniform(-size.y, size.y), 0))
            fl = self.put(MB().sphere((0, 0, 0), rnd.uniform(0.02, 0.035), segs=6, rings=4), f"{name}{i}", SNOW, 0.0, loc=p0)
            per = rnd.randint(50, 80)
            ph = rnd.uniform(0, per)
            drift = rnd.uniform(-0.3, 0.3)

            def fn(f, p0=p0, per=per, ph=ph, drift=drift):
                if f < f0 or f > f1:
                    return p0, None, HIDE
                u = ((f - f0 + ph) % per) / per
                return p0 + Vector((drift * u + 0.05 * math.sin(f / 7 + ph), 0, size.z * (1 - u))), None, (1, 1, 1)

            anim(fl, f0 - 2, f1 + 2, fn, 2)

    # ================================================================ underwater: koi over the years
    def underwater(self):
        o = UX
        self.put(MB().span(-8, 8, 4.0, 4.2, -1, 6), "UWBack", "#2f8fa6", 0, loc=o)
        self.put(MB().span(-8, 8, -6, 4.0, 3.2, 3.3), "UWSurface", "#8fd3e0", 0, loc=o)
        self.put(MB().span(-8, 8, -6, 4.0, -0.1, 0.0), "UWSand", "#d6c38f", 0, loc=o)
        pb = MB()
        for _ in range(90):
            pb.sphere((rnd.uniform(-4, 4), rnd.uniform(-2.5, 3.5), 0.02), rnd.uniform(0.04, 0.12), scale=(1.3, 1, 0.5),
                      segs=8, rings=5)
        self.put(pb, "UWPebbles", "#b9a473", 0.006, loc=o)
        rocks = MB()
        for x, y, r in ((-1.9, 1.8, 0.6), (-1.2, 2.4, 0.45), (2.0, 2.2, 0.7), (1.4, 1.4, 0.35)):
            rocks.sphere((x, y, 0.2), r, scale=(1.3, 1, 0.8), segs=12, rings=8)
        self.put(rocks, "UWRocks", "#6f8a8f", 0.015, loc=o)
        reeds = MB()
        for _ in range(26):
            x = rnd.choice((-1, 1)) * rnd.uniform(1.4, 2.6)
            y = rnd.uniform(0.8, 3.2)
            h = rnd.uniform(1.2, 2.6)
            reeds.cyl((x, y, h / 2), 0.05, h, segs=6, r2=0.005, rot=(rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 0))
        self.put(reeds, "UWReeds", "#3f9a5a", 0.008, loc=o)
        shafts = MB()
        for k in range(5):
            x = -1.6 + k * 0.8
            shafts.box((x, 2.5, 1.6), (0.25, 0.01, 4.0), rot=(0, 0.35, 0))
        sh = shafts.obj("UWShafts")
        sh.location = o
        self.see_through(sh, self.clear_mat("Shaft", "#ffffff", 0.12)[0])
        for i in range(18):
            p0 = o + Vector((rnd.uniform(-1.5, 1.5), rnd.uniform(0.5, 2.5), 0.1))
            b = self.put(MB().sphere((0, 0, 0), rnd.uniform(0.02, 0.05), segs=8, rings=5), f"UWBub{i}", "#e9fbff", 0.004, loc=p0)
            per = rnd.randint(40, 70)
            ph = rnd.uniform(0, per)
            anim(b, 1, B_BUILD, lambda f, p0=p0, per=per, ph=ph: (
                p0 + Vector((0.05 * math.sin(f / 5 + ph), 0, 3.1 * (((f + ph) % per) / per))), None, None), 2)
        k, piv = make_koi(self, self.t, "UWKoi", length=0.6, pattern="kohaku", seed=31)
        yaw = Yaw()

        def fn(f):
            s = 0.55 + 0.75 * smooth((f - 18) / 52)
            th = -math.pi / 2 + math.tau * f / 140
            p = Vector((1.1 * math.cos(th), 0.9 + 0.5 * math.sin(th), 0.8 + 0.06 * math.sin(f / 9)))
            v = Vector((-1.1 * math.sin(th), 0.5 * math.cos(th)))
            return o + p, (0, 0, yaw(math.atan2(v.y, v.x))), (s, s, s)

        anim(k, 1, B_BUILD, fn, 2)
        wag(piv, 1, B_BUILD, 10, 22, 31)
        hide_at(k, B_BUILD)

    # ================================================================ backyard
    def tree(self, name, x, y, h):
        self.put(MB().cyl((0, 0, h * 0.3), 0.14, h * 0.6, segs=8, r2=0.1), name + "Trunk", COL["trunk"], 0.02, loc=(x, y, 0))
        mb = MB()
        r = random.Random(hash(name) & 0xfff)
        for _ in range(5):
            mb.sphere((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(-0.2, 0.6)), r.uniform(0.7, 1.0), segs=12, rings=8)
        crown = self.put(mb, name + "Crown", COL["leaf"] if r.random() < 0.5 else COL["leaf2"], 0.03, loc=(x, y, h * 0.7))
        cap = self.put(MB().sphere((0, 0, 0.75), 0.75, scale=(1.1, 1.1, 0.45), segs=12, rings=6), name + "Snow", SNOW, 0.02,
                       parent=crown)
        self.winter_only(cap)
        return crown

    def winter_only(self, obj):
        s = tuple(obj.scale)
        key(obj, "scale", 1, HIDE, "CONSTANT")
        key(obj, "scale", WINTER_YARD[0], s, "CONSTANT")
        key(obj, "scale", WINTER_YARD[1] + 1, HIDE, "CONSTANT")

    def yard(self):
        g = ellipse_ring("Ground", PR[0], PR[1], 80, 0.0)
        self.mk(g, COL["grass"], 0)
        snow = ellipse_ring("SnowGround", PR[0] * 1.08, PR[1] * 1.08, 40, 0.012)
        self.mk(snow, SNOW, 0)
        self.winter_only(snow)
        tufts = MB()
        for _ in range(120):
            a = rnd.uniform(0, math.tau)
            rr = rnd.uniform(1.25, 6)
            x, y = PR[0] * rr * math.cos(a), PR[1] * rr * math.sin(a) * 1.6
            if abs(y) < 6:
                tufts.cyl((x, y, 0.04), 0.05, 0.08, segs=5, r2=0.0)
        self.put(tufts, "Tufts", COL["grass2"], 0)
        self.mk(basin("Basin", PR[0], PR[1], 0.7), COL["liner"], 0)
        pebbles = MB()
        for _ in range(60):
            a, rr = rnd.uniform(0, math.tau), rnd.uniform(0, 0.85)
            pebbles.sphere((PR[0] * 0.9 * rr * math.cos(a), PR[1] * 0.9 * rr * math.sin(a), -0.69),
                           rnd.uniform(0.04, 0.08), scale=(1.2, 1, 0.5), segs=8, rings=5)
        self.put(pebbles, "PondPebbles", COL["liner2"], 0)
        fe = MB()
        for i in range(-34, 35):
            x = i * 0.26
            fe.span(x - 0.11, x + 0.11, 6.0, 6.06, 0, 1.6 + 0.05 * (i % 2))
        fe.span(-9, 9, 5.95, 6.0, 0.35, 0.45).span(-9, 9, 5.95, 6.0, 1.2, 1.3)
        self.put(fe, "Fence", COL["fence"], 0.012)
        self.winter_only(box(self, "FenceSnow", -9, 9, 5.97, 6.09, 1.62, 1.72, SNOW, 0.008))
        self.crowns = [self.tree(nm, x, y, h) for nm, x, y, h in
                       (("T1", -5.6, 4.4, 3.6), ("T2", 5.8, 4.6, 4.0), ("T3", -7.5, 0.8, 3.2), ("T4", 7.8, 1.5, 3.4))]
        sh = MB()
        for x in (-3.4, -2.2, 1.4, 2.8, 4.2):
            sh.sphere((x, 5.4, 0.35), 0.55, scale=(1.3, 0.8, 0.8), segs=12, rings=8)
        self.put(sh, "Shrubs", COL["leaf2"], 0.02)
        caps = MB()
        for x in (-3.4, -2.2, 1.4, 2.8, 4.2):
            caps.sphere((x, 5.4, 0.62), 0.5, scale=(1.3, 0.8, 0.3), segs=12, rings=6)
        self.winter_only(self.put(caps, "ShrubSnow", SNOW, 0.012))
        fl = MB()
        for _ in range(30):
            fl.sphere((rnd.uniform(-4.5, 4.5), rnd.uniform(4.8, 5.6), rnd.uniform(0.5, 0.8)), 0.07, segs=6, rings=4)
        flowers = self.put(fl, "Flowers", "#f28db2", 0.006, loc=(0, 0, 0))
        key(flowers, "scale", WINTER_YARD[0] - 1, (1, 1, 1), "CONSTANT")
        key(flowers, "scale", WINTER_YARD[0], HIDE, "CONSTANT")
        key(flowers, "scale", B_SPRING + 2, HIDE, "CONSTANT")
        key(flowers, "scale", B_SPRING + 3, (0.001, 0.001, 0.001))
        key(flowers, "scale", B_SPRING + 9, (1, 1, 1))
        EVENTS.append((B_SPRING, "chime"))

        # ---- the plan: grass lid over the hole, stakes + string
        lid = disc("Lid", PR[0] * 1.01, PR[1] * 1.01, 0.004)
        self.mk(lid, COL["grass"], 0)
        hide_at(lid, B_DIG)
        for i in range(14):
            a = math.tau * i / 14
            p = (PR[0] * 1.02 * math.cos(a), PR[1] * 1.02 * math.sin(a), 0)
            st = self.put(MB().box((0, 0, 0.18), (0.05, 0.05, 0.36)).box((0, 0, 0.33), (0.07, 0.07, 0.05)), f"Stake{i}",
                          COL["fence"], 0.006, loc=p)
            pop(st, B_BUILD + 8 + 2 * i, 6, sound=(i % 2 == 0))
            hide_at(st, B_DIG)
        string = annulus("String", 0.985, 1.0, 64)
        string.scale = (PR[0] * 1.02, PR[1] * 1.02, 1)
        string.location = (0, 0, 0.3)
        self.mk(string, "#ffffff", 0.0)
        pop(string, B_BUILD + 40, 8, sound=False)
        EVENTS.append((B_BUILD + 40, "whoosh"))
        hide_at(string, B_DIG)

        # ---- finished pond
        for i in range(26):
            a = math.tau * i / 26 + rnd.uniform(-0.05, 0.05)
            sc = rnd.uniform(0.2, 0.3)
            st = self.put(MB().sphere((0, 0, 0), 1.0, scale=(1.25, 1.0, 0.55), segs=12, rings=7), f"Stone{i}",
                          rnd.choice(COL["stone"]), 0.012,
                          loc=(PR[0] * 1.03 * math.cos(a), PR[1] * 1.03 * math.sin(a), 0.02), rot=(0, 0, a))
            st.scale = (sc, sc, sc)
            key(st, "scale", B_DIG - 1, HIDE, "CONSTANT")
            key(st, "scale", B_DIG, (sc, sc, sc), "CONSTANT")
        mat, wcol, walpha = self.clear_mat("PondWater", "#5fb7d6", 0.42)
        water = self.see_through(disc("Water", PR[0] * 0.995, PR[1] * 0.995, 0.0), mat)
        water.location = (0, 0, WATER_Z)
        key_socket(wcol, WINTER_YARD[0], srgb("#8fb7cc"), "CONSTANT")
        key_socket(wcol, WINTER_YARD[1] + 1, srgb("#5fb7d6"), "CONSTANT")
        key_socket(wcol, 1, srgb("#5fb7d6"), "CONSTANT")
        gl = MB()
        for (x, y, s) in ((-1.2, -0.6, 0.5), (0.9, 0.7, 0.35), (1.4, -0.4, 0.25), (-0.4, 0.9, 0.3)):
            gl.sphere((x, y, 0.004), s, scale=(1.0, 0.12, 0.01), segs=10, rings=4)
        self.put(gl, "Glints", "#ffffff", 0, parent=water, mat=self.t.glow("#ffffff", 1.0))
        skim = annulus("IceSkim", 0.8, 1.0, 64)
        skim.scale = (PR[0], PR[1], 1)
        skim.location = (0, 0, WATER_Z + 0.008)
        self.mk(skim, "#e6f4fa", 0.0)
        self.winter_only(skim)

        self.lilies()
        self.waterfall()
        self.koi()
        self.heron()
        self.cave()
        self.snowfall("YardSnow", Vector((-0.8, -2.0, 0)), Vector((2.6, 1.8, 3.2)), *WINTER_YARD, n=70)
        # food pellets (stop feeding)
        for i in range(9):
            x, y = rnd.uniform(-0.6, 0.8), rnd.uniform(-0.7, 0.3)
            pel = self.put(MB().sphere((0, 0, 0), 0.04, segs=8, rings=5), f"Pellet{i}", "#c2853f", 0.005, loc=(x, y, 1.6))
            f0 = B_STOP + i

            def fn(f, x=x, y=y, f0=f0):
                if f < f0 or f > B_SPRING:
                    return (x, y, 1.6), None, HIDE
                t = min(1.0, (f - f0) / 10)
                return (x, y, 1.6 + (WATER_Z + 0.03 - 1.6) * t * t), None, (1, 1, 1)

            anim(pel, f0 - 2, B_SPRING + 1, fn, 1)
            if i % 3 == 0:
                EVENTS.append((f0 + 10, "plip"))
        EVENTS.append((B_STOP + 8, "nope"))
        # 50 years later: trees grow
        for c in self.crowns:
            key(c, "scale", B_KOI - 4, (1, 1, 1))
            key(c, "scale", B_KOI + 30, (1.35, 1.35, 1.35))

    def lilies(self):
        for i, (x, y, s) in enumerate(((-1.4, 0.6, 0.34), (1.2, -0.7, 0.3), (-0.3, -1.1, 0.26), (1.8, 0.5, 0.28),
                                       (-1.9, -0.3, 0.24), (0.4, 0.4, 0.22))):
            bm = bmesh.new()
            n = 20
            c = bm.verts.new((0, 0, 0))
            ring = [bm.verts.new((s * math.cos(0.4 + (math.tau - 0.5) * j / n), s * math.sin(0.4 + (math.tau - 0.5) * j / n), 0))
                    for j in range(n + 1)]
            for j in range(n):
                bm.faces.new((c, ring[j], ring[j + 1]))
            from toonreel.toon import _finish
            pad = _finish(f"Pad{i}", bm)
            sol = pad.modifiers.new("T", "SOLIDIFY")
            sol.thickness = 0.02
            pad.location = (x, y, WATER_Z + 0.015)
            pad.rotation_euler = (0, 0, rnd.uniform(0, math.tau))
            self.mk(pad, "#4c9a3d", 0.01)
            objs = [pad]
            if i % 2 == 0:
                fmb = MB()
                for j in range(6):
                    a = math.tau * j / 6
                    fmb.sphere((0.07 * math.cos(a), 0.07 * math.sin(a), 0.05), 0.06, scale=(1.5, 0.7, 0.6), segs=8, rings=5)
                fo = self.put(fmb, f"Lotus{i}", "#f7a8c8", 0.006, loc=(x, y, WATER_Z + 0.03))
                self.put(MB().sphere((0, 0, 0.07), 0.035), f"LotusC{i}", "#ffd84a", 0.004, parent=fo)
                objs.append(fo)
            for k_, o in enumerate(objs):
                s0 = tuple(o.scale)
                pop(o, B_LILY + 3 * i + 4 * k_, 7, sound=(k_ == 0))
                key(o, "scale", WINTER_YARD[0] - 1, s0, "CONSTANT")
                key(o, "scale", WINTER_YARD[0], HIDE, "CONSTANT")
                o.scale = s0
                pop(o, B_SPRING + 4 + 2 * i + 3 * k_, 6, sound=False)

    def waterfall(self):
        f0 = B_FALL - 2
        base = Vector((0.2, PR[1] * 1.12, 0))
        for i, (dx, dy, z, r) in enumerate(((-0.45, 0.15, 0.2, 0.42), (0.45, 0.2, 0.2, 0.4), (0.0, 0.35, 0.25, 0.45),
                                             (-0.3, 0.35, 0.55, 0.32), (0.32, 0.4, 0.55, 0.3), (0.0, 0.5, 0.82, 0.3))):
            rk = self.put(MB().sphere((0, 0, 0), r, scale=(1.2, 1.0, 0.7), segs=12, rings=8), f"FallRock{i}",
                          rnd.choice(COL["stone"]), 0.014, loc=base + Vector((dx, dy, z)))
            pop(rk, f0 + 2 * i, 7, sound=(i % 2 == 0))
        spill = MB().poly([(-0.18, 0.1, 0.95), (0.18, 0.1, 0.95), (0.22, -0.4, WATER_Z - 0.02), (-0.22, -0.4, WATER_Z - 0.02)],
                          [(0, 1, 2, 3)])
        sp = self.see_through(spill.obj("FallSpill"), self.clear_mat("FallSpill", "#d7f3fb", 0.75)[0])
        sp.location = base
        pop(sp, f0 + 14, 6, sound=False)
        EVENTS.append((f0 + 14, "trickle"))
        foam = annulus("Foam", 0.5, 1.0, 24)
        foam.scale = (0.32, 0.22, 1)
        foam.location = base + Vector((0, -0.45, WATER_Z + 0.01 - base.z))
        self.mk(foam, "#ffffff", 0.0)
        key(foam, "scale", 1, HIDE, "CONSTANT")
        key(foam, "scale", f0 + 15, HIDE, "CONSTANT")
        key(foam, "scale", f0 + 16, (0.32, 0.22, 1), "CONSTANT")
        anim(foam, f0 + 18, FRAMES, lambda f: (None, None, HIDE if WINTER_YARD[0] <= f <= WINTER_YARD[1] else
                                              (0.32 + 0.03 * math.sin(f / 3), 0.22 + 0.02 * math.cos(f / 4), 1)), 3)
        self.winter_only_hidden = [sp, foam]
        for o in (sp, foam):     # the waterfall is off in winter
            s = (0.32, 0.22, 1) if o is foam else (1, 1, 1)
            key(o, "scale", WINTER_YARD[0] - 1, s, "CONSTANT")
            key(o, "scale", WINTER_YARD[0], HIDE, "CONSTANT")
            key(o, "scale", WINTER_YARD[1] + 1, s, "CONSTANT")
        # oxygen bubbles
        src = base + Vector((0, -0.55, 0))
        for i in range(22):
            p0 = Vector((src.x + rnd.uniform(-0.5, 0.5), src.y + rnd.uniform(-0.5, 0.1), -0.62))
            b = self.put(MB().sphere((0, 0, 0), rnd.uniform(0.025, 0.05), segs=8, rings=5), f"O2Bub{i}", "#f2fcff", 0.004,
                         loc=p0)
            per = rnd.randint(28, 48)
            ph = rnd.uniform(0, per)

            def fn(f, p0=p0, per=per, ph=ph):
                if f < B_OXY - 4 or f >= B_HERON:
                    return p0, None, HIDE
                u = ((f + ph) % per) / per
                return p0 + Vector((0.04 * math.sin(f / 4 + ph), 0, (WATER_Z - 0.03 - p0.z) * u)), None, (1, 1, 1)

            anim(b, B_OXY - 6, B_HERON + 1, fn, 2)
        EVENTS.append((B_OXY, "bubbles"))
        LABELS.append(("OXYGEN", src + Vector((0.4, -0.2, -0.25)), B_OXY + 2, B_HERON - 1))

    def koi(self):
        self.pond_koi = []
        specs = [("kohaku", 0.6, 1.6, 0.95, 190, 1, 0.0, -0.26), ("ogon", 0.52, 1.25, 0.75, 160, -1, 2.0, -0.32),
                 ("showa", 0.52, 1.85, 0.9, 230, 1, 3.6, -0.38), ("sanke", 0.48, 1.0, 0.55, 140, -1, 4.8, -0.24),
                 ("kohaku", 0.44, 1.45, 0.6, 175, 1, 1.1, -0.44)]
        cave = Vector((-1.25, 0.25, -0.55))
        for i, (pat, L, A, B, per, dirn, th0, z) in enumerate(specs):
            k, piv = make_koi(self, self.t, f"PondKoi{i}", length=L, pattern=pat, seed=40 + i)
            yaw = Yaw()
            st = {"th": th0, "f": None, "dart": None}
            dart0 = B_CAVE + 6 + 3 * i

            def speed(f):
                if WINTER_YARD[0] <= f <= WINTER_YARD[1]:
                    return 0.28
                if B_HERON + 12 <= f < B_CAVE:
                    return 2.2          # spooked by the heron
                return 1.0

            def fn(f, A=A, B=B, per=per, dirn=dirn, z=z, st=st, yaw=yaw, dart0=dart0, i=i):
                if st["f"] is not None:
                    st["th"] += dirn * math.tau / per * speed(f) * (f - st["f"])
                st["f"] = f
                th = st["th"]
                winter = WINTER_YARD[0] <= f <= WINTER_YARD[1]
                zz = -0.56 if winter else z
                aa, bb = (A * 0.7, B * 0.7) if winter else (A, B)
                p = Vector((aa * math.cos(th), bb * math.sin(th), zz + 0.02 * math.sin(f / 9 + i)))
                v = dirn * Vector((-aa * math.sin(th), bb * math.cos(th)))
                a = yaw(math.atan2(v.y, v.x))
                vis = (1, 1, 1)
                if f < B_ADD:
                    vis = HIDE
                elif dart0 <= f < B_COLD:
                    t = (f - dart0) / 14
                    if st["dart"] is None:
                        st["dart"] = p.copy()
                    if t >= 1:
                        return cave, (0, 0, a), HIDE
                    d = cave - st["dart"]
                    a = yaw(math.atan2(d.y, d.x))
                    p = st["dart"].lerp(cave, smooth(t))
                    vis = (1 - 0.6 * t,) * 3
                if i == 0 and B_KOI - 8 <= f <= B_OUT + 15:   # the leap
                    j0 = B_OUT - 14
                    start = Vector((-0.9, -0.5, -0.3))
                    end = Vector((A * math.cos(-1.2), B * math.sin(-1.2), -0.3))
                    if f < j0:
                        t = smooth((f - (B_KOI - 8)) / (j0 - B_KOI + 8))
                        st.setdefault("pre", p.copy())
                        p = st["pre"].lerp(start, t)
                        d = start - st["pre"]
                        a = yaw(math.atan2(d.y, d.x)) if t < 0.9 else yaw(0.12)
                    else:
                        t = min(1.0, (f - j0) / 26)
                        p = start.lerp(end, t) + Vector((0, 0, 1.4 * 4 * t * (1 - t)))
                        pitch = -math.atan2(1.4 * 4 * (1 - 2 * t), 1.6)
                        a = yaw(0.12)
                        if t >= 1:
                            st["th"] = -1.2
                        return p, (0, pitch, a), vis
                return p, (0, 0, a), vis

            anim(k, B_ADD - 2, FRAMES, fn, 2)
            wag(piv, B_ADD, FRAMES, 11 + i, 20, 50 + i)
            self.pond_koi.append(k)
        j0 = B_OUT - 14
        self.splash(Vector((-0.9, -0.5, WATER_Z + 0.01)), j0 + 3, 10)
        self.splash(Vector((1.6 * math.cos(-1.2), 0.95 * math.sin(-1.2), WATER_Z + 0.01)), j0 + 26, 11)

    def heron(self):
        root = self.empty("Heron", (3.0, 1.2, 0))
        root.rotation_euler = (0, 0, math.pi + 0.4)
        grey, dark, white, yellow = "#a9bccd", "#7f93a8", "#e8eef4", "#e8c25a"
        self.put(MB().sphere((0, 0, 0), 0.32, scale=(1.5, 0.75, 0.78), segs=14, rings=9), "HeronBody", grey, 0.012,
                 loc=(0, 0, 1.0), parent=root)
        self.put(MB().poly([(-0.42, -0.08, 1.02), (-0.42, 0.08, 1.02), (-0.72, 0, 0.9)], [(0, 1, 2)]), "HeronTail",
                 dark, 0.008, parent=root)
        legs = MB()
        for s in (-1, 1):
            legs.beam((0.02, s * 0.1, 0.0), (0.0, s * 0.1, 0.8), 0.035, 0.035)
            legs.beam((0.02, s * 0.1, 0.01), (0.2, s * 0.13, 0.01), 0.03, 0.02)
        self.put(legs, "HeronLegs", yellow, 0.006, parent=root)
        self.wings = []
        for s in (-1, 1):
            pv = self.empty(f"HeronWingPiv{s}", (0.05, s * 0.18, 1.1), parent=root)
            self.put(MB().sphere((-0.15, s * 0.05, 0), 0.3, scale=(1.4, 0.3, 0.5), segs=12, rings=7), f"HeronWing{s}", dark,
                     0.01, parent=pv)
            self.wings.append((pv, s))
        neck = self.empty("HeronNeck", (0.38, 0, 1.12), parent=root)
        self.put(MB().beam((0, 0, 0), (0.12, 0, 0.42), 0.075, 0.075).beam((0.12, 0, 0.42), (0.04, 0, 0.72), 0.07, 0.07),
                 "HeronNeckMesh", white, 0.008, parent=neck)
        head = self.empty("HeronHead", (0.04, 0, 0.74), parent=neck)
        self.put(MB().sphere((0, 0, 0), 0.1, scale=(1.3, 0.8, 0.85), segs=12, rings=8), "HeronHeadMesh", white, 0.008,
                 parent=head)
        self.put(MB().beam((-0.02, 0, 0.07), (-0.24, 0, 0.02), 0.03, 0.02), "HeronCrest", "#2b2f36", 0.004, parent=head)
        self.put(MB().cyl((0.25, 0, -0.01), 0.035, 0.34, segs=8, r2=0.004, rot=(0, math.pi / 2, 0)), "HeronBeak", "#f2b33d",
                 0.005, parent=head)
        self.put(MB().sphere((0.06, -0.075, 0.025), 0.018).sphere((0.06, 0.075, 0.025), 0.018), "HeronEye", "#1c1b22", 0,
                 parent=head)
        land = B_HERON + 14
        leave0, leave1 = B_CAVE + 20, B_COLD - 1
        stand = Vector((3.0, 1.2, 0))
        sky_in = Vector((7.5, 5.5, 4.5))
        sky_out = Vector((-2.0, 8.0, 6.0))

        def fn(f):
            if f < B_HERON - 2 or f > leave1:
                return sky_in, None, HIDE
            if f < land:
                t = smooth((f - (B_HERON - 2)) / (land - B_HERON + 2))
                return sky_in.lerp(stand, t) + Vector((0, 0, 0.6 * math.sin(math.pi * t))), None, (1, 1, 1)
            if f < leave0:
                return stand, None, (1, 1, 1)
            t = smooth((f - leave0) / (leave1 - leave0))
            return stand.lerp(sky_out, t), None, (1, 1, 1)

        anim(root, B_HERON - 4, leave1 + 2, fn, 1)
        EVENTS.append((B_HERON, "flap"))
        EVENTS.append((land, "thud"))
        EVENTS.append((leave0, "flap"))

        def flapping(f):
            return (B_HERON - 2 <= f < land + 2) or (leave0 <= f <= leave1)

        for pv, s in self.wings:
            anim(pv, B_HERON - 4, leave1 + 2,
                 lambda f, s=s: (None, (s * (0.9 * math.sin(f * 0.9) + 0.5) if flapping(f) else 0, 0, 0), None), 1)
        strike = B_MEAL - 4
        for f, ang in ((1, 0), (strike - 6, -0.15), (strike, 1.25), (strike + 10, 1.25), (strike + 18, 0)):
            key(neck, "rotation_euler", f, (0, ang, 0))
        EVENTS.append((strike, "whoosh"))
        self.splash(Vector((2.35, 0.75, WATER_Z + 0.01)), strike + 2, 12)

    def cave(self):
        c = Vector((-1.35, 0.4, -0.7))
        root = self.empty("Cave", c)
        self.put(MB().sphere((0, 0.12, 0), 0.42, scale=(1.1, 1.0, 0.75), segs=14, rings=8), "CaveDark", "#1f2a30", 0,
                 parent=root)
        for i in range(7):
            a = math.pi * i / 6
            self.put(MB().sphere((0, 0, 0), 0.15, scale=(1.2, 1, 0.9), segs=10, rings=6), f"CaveStone{i}",
                     rnd.choice(COL["stone"]), 0.008, loc=(0.42 * math.cos(a), -0.12, 0.42 * math.sin(a)), parent=root)
        self.put(MB().sphere((0, 0.2, 0.3), 0.4, scale=(1.3, 1.0, 0.5), segs=12, rings=7), "CaveRoof", "#8a9096", 0.01,
                 parent=root)
        pop(root, B_CAVE - 2, 8)
        LABELS.append(("CAVE", c + Vector((-0.2, -0.3, 0.45)), B_CAVE + 4, B_COLD - 1))

    # ================================================================ cross-section
    def section(self):
        o = CX
        X, PD = 1.8, 1.0                 # pit half-width, depth
        bands = [(-0.25, 0.0, "#6b4a2b"), (-PD, -0.25, "#8b5e3c"), (-2.2, -PD, "#a9734a")]
        for nm, x0, x1 in (("L", -4.5, -X), ("R", X, 4.5)):
            for j, (z0, z1, c) in enumerate(bands):
                box(self, f"Soil{nm}{j}", x0, x1, -1, 1, z0, z1, c, 0.015).location += o
            box(self, f"Turf{nm}", x0, x1, -1, 1, 0.0, 0.07, COL["grass"], 0.012).location += o
            snow = box(self, f"SecSnow{nm}", x0, x1, -1, 1, 0.07, 0.14, SNOW, 0.01)
            snow.location += o
            pop(snow, WINTER_SECTION[0] + 2, 6, sound=False)
            hide_at(snow, WINTER_SECTION[1] + 1)
        box(self, "SoilBottom", -X, X, -1, 1, -2.2, -PD, "#a9734a", 0.015).location += o
        rocks = MB()
        for _ in range(26):
            x = rnd.choice((-1, 1)) * rnd.uniform(1.9, 4.3) if rnd.random() < 0.7 else rnd.uniform(-1.7, 1.7)
            z = rnd.uniform(-2.1, -0.1) if abs(x) > X else rnd.uniform(-2.1, -1.1)
            rocks.sphere((x, -1.005, z), rnd.uniform(0.05, 0.12), scale=(1.3, 0.2, 0.9), segs=8, rings=5)
        self.put(rocks, "SoilRocks", "#7d7368", 0.004, loc=o)
        self.put(MB().span(-12, 12, -12, 12, -2.3, -2.2), "SecFloor", "#6e5a48", 0, loc=o)
        # the plug of soil that gets dug out
        plugs = [box(self, "Plug0", -X, X, -1, 1, -0.25, 0.07, "#6b4a2b", 0.015),
                 box(self, "Plug1", -X, 0, -1, 1, -PD, -0.25, "#8b5e3c", 0.015),
                 box(self, "Plug2", 0, X, -1, 1, -PD, -0.25, "#8b5e3c", 0.015)]
        for i, p in enumerate(plugs):
            p.location += o
            vanish(p, B_DIG + 2 + 8 * i, 5)
            EVENTS.append((B_DIG + 2 + 8 * i, "dig"))
        for i, (x, s) in enumerate(((-2.8, 1.0), (2.9, 0.8))):
            mound = self.put(MB().sphere((0, 0, 0), 0.7 * s, scale=(1.3, 1.1, 0.6), segs=14, rings=8), f"Mound{i}",
                             "#8b5e3c", 0.015, loc=o + Vector((x, 0.2, 0.07)))
            pop(mound, B_DIG + 6 + 10 * i, 7, sound=False)
        liner = MB().span(-X, -X + 0.05, -1, 1, -PD, 0.02).span(X - 0.05, X, -1, 1, -PD, 0.02).span(-X, X, -1, 1, -PD, -PD + 0.05)
        ln = self.put(liner, "SecLiner", COL["liner"], 0.008, loc=o)
        pop(ln, B_DIG + 26, 6)
        # ruler
        rl = MB().span(-0.05, 0.05, -0.05, 0.05, 0, PD)
        for k in range(1, 12):
            w = 0.12 if k % 4 == 0 else 0.07
            rl.span(-0.05 - w, -0.05, -0.06, -0.04, k * PD / 12 - 0.008, k * PD / 12 + 0.008)
        ruler = self.put(rl, "Ruler", "#f7d24a", 0.008, loc=o + Vector((X - 0.18, -0.92, -PD + 0.05)))
        pop(ruler, B_THREE - 2, 8)
        LABELS.append(("3 FT", o + Vector((X - 0.3, -1.0, -PD / 2)), B_THREE + 4, B_SUMMER + 30))
        # water layers
        cool_m, ccol, calpha = self.clear_mat("CoolLayer", "#5fb7d6", 0.45)
        warm_m, wcol, walpha = self.clear_mat("WarmLayer", "#5fb7d6", 0.45)
        cool = MB().span(-X + 0.05, X - 0.05, -0.98, 0.98, 0, 0.66).obj("Cool")
        warm = MB().span(-X + 0.05, X - 0.05, -0.98, 0.98, 0, 0.27).obj("Warm")
        self.see_through(cool, cool_m)
        self.see_through(warm, warm_m)
        cool.location = o + Vector((0, 0, -PD + 0.05))
        warm.location = o + Vector((0, 0, -0.34))
        fill0 = B_THREE + 12
        for ob, f0, f1 in ((cool, fill0, fill0 + 10), (warm, fill0 + 10, fill0 + 15)):
            key(ob, "scale", 1, HIDE, "CONSTANT")
            key(ob, "scale", f0, (1, 1, 0.001), "LINEAR")
            key(ob, "scale", f1, (1, 1, 1))
        EVENTS.append((fill0, "fill"))
        key_socket(wcol, B_BOTTOM + 2, srgb("#5fb7d6"))
        key_socket(walpha, B_BOTTOM + 2, 0.45)
        key_socket(ccol, B_BOTTOM + 2, srgb("#5fb7d6"))
        key_socket(wcol, B_BOTTOM + 14, srgb("#f2b766"))
        key_socket(walpha, B_BOTTOM + 14, 0.55)
        key_socket(ccol, B_BOTTOM + 14, srgb("#3d86c6"))
        key_socket(calpha, B_BOTTOM + 14, 0.55)
        key_socket(wcol, WINTER_SECTION[0] - 1, srgb("#f2b766"), "CONSTANT")
        key_socket(walpha, WINTER_SECTION[0] - 1, 0.55, "CONSTANT")
        key_socket(wcol, WINTER_SECTION[0], srgb("#bfe3f0"), "CONSTANT")
        key_socket(walpha, WINTER_SECTION[0], 0.45, "CONSTANT")
        LABELS.append(("WARM", o + Vector((-X + 0.25, -1.0, -0.17)), B_SUMMER - 2, WINTER_SECTION[0] - 1))
        LABELS.append(("COOL", o + Vector((-X + 0.25, -1.0, -0.65)), B_BOTTOM + 14, WINTER_SECTION[0] - 1))
        sun = self.put(MB().sphere((0, 0, 0), 0.45, segs=16, rings=10), "SecSun", "", 0.0,
                       loc=o + Vector((-1.4, 3.0, 2.7)), mat=self.t.glow("#ffd34d", 2.0))
        pop(sun, B_BOTTOM + 8, 8, sound=False)
        hide_at(sun, WINTER_SECTION[0])
        ice = box(self, "Ice", -X + 0.05, X - 0.05, -0.99, 0.99, -0.15, 0.0, "#e3f5fb", 0.012)
        ice.location += o
        pop(ice, B_FREEZE, 8)
        EVENTS.append((B_FREEZE, "crack"))
        LABELS.append(("ICE", o + Vector((-0.6, -1.0, -0.07)), B_FREEZE + 4, B_ADD - 1))
        LABELS.append(("STILL LIQUID", o + Vector((-0.7, -1.0, -0.62)), F(9.68), B_ADD - 1))
        self.snowfall("SecFlake", o + Vector((0, -2.2, 0)), Vector((2.4, 0.8, 4.0)), *WINTER_SECTION, n=45)
        # two koi in the section
        for i, (pat, L, ph, dirn) in enumerate((("kohaku", 0.55, 0.0, 1), ("ogon", 0.48, 2.6, -1))):
            k, piv = make_koi(self, self.t, f"SecKoi{i}", length=L, pattern=pat, seed=60 + i)
            yaw = Yaw()
            st = {"th": ph, "f": None}

            def fn(f, st=st, yaw=yaw, dirn=dirn, i=i):
                winter = f >= WINTER_SECTION[0]
                if st["f"] is not None:
                    st["th"] += dirn * math.tau / 120 * (0.3 if winter else 1.0) * (f - st["f"])
                st["f"] = f
                th = st["th"]
                A, B = 1.25, 0.45
                z = (-0.8 if winter else -0.6) - 0.08 * i
                p = o + Vector((A * math.cos(th), 0.15 + B * math.sin(th), z + 0.02 * math.sin(f / 8)))
                v = dirn * Vector((-A * math.sin(th), B * math.cos(th)))
                vis = HIDE if f < fill0 + 6 else (1, 1, 1)
                return p, (0, 0, yaw(math.atan2(v.y, v.x))), vis

            anim(k, fill0, B_ADD, fn, 2)
            wag(piv, fill0, B_ADD, 11, 20, 60 + i)
            EVENTS.append((fill0 + 6 + i * 3, "splash"))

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
            (1, B_BUILD - 1, UX + V((0.4, -3.1, 1.0)), UX + V((0.0, -2.5, 0.95)), UX + V((0, 0.6, 0.8)), UX + V((0, 0.6, 0.8)), 30),
            (B_BUILD, B_DIG - 1, V((0.0, -6.9, 4.6)), V((0.4, -6.0, 3.9)), V((0, 0.2, 0)), V((0, 0.2, 0)), 28),
            (B_DIG, B_BOTTOM - 1, CX + V((0.0, -7.6, 0.5)), CX + V((0.1, -6.8, 0.1)), CX + V((0, 0, -0.45)), CX + V((0, 0, -0.5)), 32),
            (B_BOTTOM, WINTER_SECTION[0] - 1, CX + V((0.5, -5.6, 0.2)), CX + V((0.3, -5.0, -0.1)), CX + V((0, 0, -0.45)), CX + V((0, 0, -0.5)), 32),
            (WINTER_SECTION[0], B_ADD - 1, CX + V((-0.3, -5.4, 0.1)), CX + V((0.0, -6.4, 0.4)), CX + V((0, 0, -0.5)), CX + V((0, 0, -0.45)), 32),
            (B_ADD, B_FALL - 3, V((-1.9, -4.8, 3.0)), V((-1.3, -4.1, 2.5)), V((0, 0.1, -0.2)), V((0, 0.2, -0.2)), 28),
            (B_FALL - 2, B_HERON - 1, V((-0.9, -2.4, 1.6)), V((-0.6, -2.0, 1.35)), V((0.2, 1.4, 0.15)), V((0.2, 1.5, 0.1)), 28),
            (B_HERON, B_GIVE - 1, V((0.2, -3.6, 1.5)), V((0.6, -3.1, 1.3)), V((2.3, 0.8, 0.8)), V((2.4, 0.9, 0.7)), 28),
            (B_GIVE, B_COLD - 1, V((-0.2, -2.3, 1.2)), V((-0.5, -1.9, 0.95)), V((-1.2, 0.35, -0.5)), V((-1.25, 0.4, -0.55)), 30),
            (B_COLD, B_STOP - 1, V((-2.0, -5.0, 2.8)), V((-1.4, -4.4, 2.4)), V((0, 0, -0.3)), V((0, 0.1, -0.35)), 28),
            (B_STOP, B_GET - 1, V((0.9, -3.2, 2.3)), V((0.6, -2.8, 2.0)), V((0.1, -0.2, 0.0)), V((0.1, -0.1, -0.1)), 28),
            (B_GET, FRAMES, None, None, V((0, -0.2, -0.1)), V((0, -0.1, 0.1)), 28),
        ]
        prev = None
        for f0, f1, l0, l1, t0, t1, lens in shots:
            for f in range(f0, f1 + 1):
                t = (f - f0) / max(1, f1 - f0)
                e = 0.65 * smooth(t) + 0.35 * t
                if l0 is None:
                    ang = math.radians(-120 + 40 * e)
                    rr = 5.2 + 0.6 * e
                    loc = V((rr * math.cos(ang), rr * math.sin(ang), 2.6 - 0.4 * e))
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

    def build(self):
        self.glass_mat = self.clear_mat("Glass", "#dff4fb", 0.12)[0]
        self.tank_water = self.clear_mat("TankWater", "#7cc6e0", 0.3)[0]
        self.world()
        self.underwater()
        self.yard()
        self.section()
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
        "chips": [[18, 37, "Year 1"], [38, 53, "Year 15"], [54, B_BUILD - 1, "Year 30"],
                  [WINTER_SECTION[0], B_ADD - 1, "Winter"], [WINTER_YARD[0] + 2, B_STOP - 1, "November"],
                  [B_SPRING + 1, B_GET - 1, "April"], [B_KOI - 4, FRAMES, "50 years later"]],
        "cross": [B_STOP + 8, B_SPRING - 2],
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/koi2/frames")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=4)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    a = ap.parse_args()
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
