"""Koi pilot v3 (29 s): same narration as v2, ONE continuous camera move, anime cel look.

Everything happens on a single floating diorama: a block of backyard cut open along y=0,
so the front face is a cross-section of the pond (soil bands, water layers, cave, koi)
and the top is the yard (stones, lilies, waterfall, heron, fence, trees). The camera never
cuts: it flies a smooth spline between beats (narration timings from out/koi2/voice/words.json).

    .venv/bin/python scenes/koi_v3.py --stills 30,90,130,200,240,300,350,410,470,545,620,700,790,860 --scale 50 --out out/koi3/test
    .venv/bin/python scenes/koi_v3.py --meta out/koi3/meta.json
    .venv/bin/python scenes/koi_v3.py --samples 4 --out out/koi3/frames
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

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import koi_pilot as kp  # noqa: E402
from koi_pilot import COL, HIDE, PR, WATER_Z, Yaw, anim, annulus, pop, smooth, vanish, wag  # noqa: E402
from toonreel.anime import Anime, gradient_sky  # noqa: E402
from toonreel.koi import make_koi  # noqa: E402
from toonreel.props import gable_house, rock, roof_snow  # noqa: E402
from toonreel.swim import animate_fish  # noqa: E402
from toonreel.toon import MB, _finish, key, set_interp, setup_render, srgb  # noqa: E402

FPS, FRAMES, VOFF = 30, 870, 0.4
EVENTS = kp.EVENTS
LABELS = []
rnd = random.Random(21)


def F(t):
    return int(round((t + VOFF) * FPS))


B_BUILD, B_DIG, B_THREE, B_BOTTOM, B_SUMMER = F(2.0), F(4.32), F(5.72), F(6.96), F(8.0)
B_NEVER, B_FREEZE, B_ADD, B_LILY, B_FALL, B_OXY = F(8.72), F(9.12), F(10.56), F(10.8), F(12.48), F(13.2)
B_HERON, B_MEAL, B_GIVE, B_CAVE, B_COLD, B_SLOW = F(14.16), F(15.6), F(16.48), F(17.2), F(18.64), F(20.28)
B_STOP, B_SPRING, B_GET, B_KOI, B_OUT, B_END = F(21.84), F(22.8), F(23.68), F(24.88), F(25.6), F(26.48)

WIN1 = (B_NEVER, B_ADD - 1)          # "never freezes in winter"
WIN2 = (B_COLD, B_SPRING - 1)        # "when the water turns cold"
WINTERS = (WIN1, WIN2)
SNOW = "#f4f8fb"
PD = 1.0                             # pond depth
SX0, SX1, SY1, SZ0 = -5.0, 5.0, 7.2, -9.0   # slab extents (front face at y=0)
REW0, REW1 = B_BUILD, B_BUILD + 26   # rewind: finished pond -> empty lawn
FILL0 = B_THREE + 12

SKY = {"summer": ("#3a78d0", "#c4ecff"), "winter": ("#7f98b8", "#e6edf4")}


def is_winter(f):
    return any(a <= f <= b for a, b in WINTERS)


def key_socket(sock, frame, value, interp="BEZIER"):
    sock.default_value = value
    sock.keyframe_insert("default_value", frame=frame)
    set_interp(sock, "default_value", frame, interp)


def half_ellipse(rx, ry, a0=0.0, a1=math.pi, n=40, center=True):
    pts = [(rx * math.cos(a0 + (a1 - a0) * i / n), ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    if center:
        pts.append((0.0, 0.0))
    return pts


def lawn_outline(n=48):
    """slab top with the half-ellipse pond bitten out of the front edge (CCW)"""
    pts = [(SX0, 0.0), (-PR[0], 0.0)]
    pts += [(PR[0] * math.cos(math.pi - math.pi * i / n), PR[1] * math.sin(math.pi - math.pi * i / n))
            for i in range(1, n)]
    pts += [(PR[0], 0.0), (SX1, 0.0), (SX1, SY1), (SX0, SY1)]
    return pts


def prism(name, pts, z0, z1, caps=True):
    """extrude a 2D polygon (any winding, may be concave) from z0 to z1"""
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    if caps:
        bm.faces.new(hi)
        bm.faces.new(list(reversed(lo)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(name, bm)


def shown_between(obj, f0, f1):
    """visible only on [f0, f1] (hard)"""
    s = tuple(obj.scale)
    key(obj, "scale", 1, HIDE if f0 > 1 else s, "CONSTANT")
    if f0 > 1:
        key(obj, "scale", f0, s, "CONSTANT")
    key(obj, "scale", f1 + 1, HIDE, "CONSTANT")
    obj.scale = s


class Scene(kp.Scene):
    def __init__(self):
        self.t = Anime(shadow_value=0.56, outline_color="#141626", tone=0.08, rim=0.2)
        self.cam = None
        self.tex = "paint"

    def mk(self, obj, color, k=0.012, mat=None, sv=None, tex=None):
        obj.data.materials.append(mat or self.t.material(color, sv, tex or self.tex))
        if k:
            self.t.outline(obj, k * 1.3)
        return obj

    def put(self, mb, name, color, k=0.012, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, mat=None, tex=None, sv=None):
        o = mb.obj(name)
        o.location, o.rotation_euler = loc, rot
        if parent:
            o.parent = parent
        return self.mk(o, color, k, mat, sv=sv, tex=tex)

    # ---------------------------------------------------------------- appear/disappear helpers
    def rewind_then_pop(self, obj, f_gone, f_back, dur=7, sound=True):
        """exists in the opening (finished pond), vanishes in the rewind, pops back at f_back"""
        s0 = tuple(obj.scale)
        key(obj, "scale", 1, s0, "CONSTANT")
        vanish(obj, f_gone, 5)
        obj.scale = s0
        pop(obj, f_back, dur, sound=sound)
        obj.scale = s0

    def seasonal(self, obj, winter):
        """winter=True: only in winters; False: hidden in winters"""
        s = tuple(obj.scale)
        on, off = (HIDE, s) if winter else (s, HIDE)
        key(obj, "scale", 1, on, "CONSTANT")
        for a, b in WINTERS:
            key(obj, "scale", a, off, "CONSTANT")
            key(obj, "scale", b + 1, on, "CONSTANT")
        obj.scale = s

    # ================================================================ world
    def world(self):
        scene = bpy.context.scene
        world = bpy.data.worlds.new("Sky")
        scene.world = world
        top, hor = gradient_sky(world, *SKY["summer"])
        key_socket(top, 1, srgb(SKY["summer"][0]), "CONSTANT")
        key_socket(hor, 1, srgb(SKY["summer"][1]), "CONSTANT")
        key_socket(self.t.tint, 1, (1, 1, 1, 1), "CONSTANT")
        for a, b in WINTERS:
            key_socket(top, a, srgb(SKY["winter"][0]), "CONSTANT")
            key_socket(hor, a, srgb(SKY["winter"][1]), "CONSTANT")
            key_socket(top, b + 1, srgb(SKY["summer"][0]), "CONSTANT")
            key_socket(hor, b + 1, srgb(SKY["summer"][1]), "CONSTANT")
            key_socket(self.t.tint, a, srgb("#dbe4f6"), "CONSTANT")
            key_socket(self.t.tint, b + 1, (1, 1, 1, 1), "CONSTANT")
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 4.5
        sun.angle = math.radians(1.5)
        so = bpy.data.objects.new("Sun", sun)
        scene.collection.objects.link(so)
        so.rotation_euler = (math.radians(48), 0, math.radians(-38))   # key light from front-left
        # anime cumulus far behind the neighbourhood
        for i, (x, y, z, s) in enumerate(((-30, 150, 26, 7.0), (18, 170, 34, 8.5), (55, 150, 20, 6.0), (-70, 160, 16, 6.5),
                                          (-5, 190, 44, 9.0), (90, 185, 38, 8.0), (-100, 190, 30, 8.0))):
            mb = MB()
            r = random.Random(100 + i)
            for _ in range(7):
                mb.sphere((r.uniform(-1.4, 1.4), r.uniform(-0.3, 0.3), r.uniform(-0.1, 0.5)), r.uniform(0.6, 1.0),
                          scale=(1.25, 0.8, 0.85), segs=14, rings=8)
            c = self.put(mb, f"Cloud{i}", "#ffffff", 0.03 / s, loc=(x, y, z), tex="none")
            c.scale = (s, s, s)
            c.visible_shadow = False
            anim(c, 1, FRAMES, lambda f, x=x, y=y, z=z, i=i: ((x + 0.006 * f * (1 if i % 2 else -1), y, z), None, None), 30)

    def snowfall(self, name, f0, f1, n=70):
        for i in range(n):
            p0 = Vector((rnd.uniform(-4.2, 4.2), rnd.uniform(-1.8, 5.5), 0))
            fl = self.put(MB().sphere((0, 0, 0), rnd.uniform(0.022, 0.04), segs=6, rings=4), f"{name}{i}", SNOW, 0.0,
                          loc=p0, tex="none")
            per = rnd.randint(55, 85)
            ph = rnd.uniform(0, per)
            drift = rnd.uniform(-0.3, 0.3)

            def fn(f, p0=p0, per=per, ph=ph, drift=drift):
                if f < f0 or f > f1:
                    return p0, None, HIDE
                u = ((f - f0 + ph) % per) / per
                return p0 + Vector((drift * u + 0.05 * math.sin(f / 7 + ph), 0, -1.6 + 5.2 * (1 - u))), None, (1, 1, 1)

            anim(fl, f0 - 2, f1 + 2, fn, 2)

    # ================================================================ the diorama block
    def block(self):
        lawn = lawn_outline()
        rect = [(SX0, 0), (SX1, 0), (SX1, SY1), (SX0, SY1)]
        self.tex = "soil"
        self.mk(prism("Turf", lawn, -0.06, 0.06), COL["grass"], 0.014, tex="grass")
        self.mk(prism("Topsoil", lawn, -0.3, -0.06), "#6b4a2b", 0.014)
        self.mk(prism("Subsoil", lawn, -PD, -0.3), "#8b5e3c", 0.014)
        self.mk(prism("Clay", rect, -1.6, -PD), "#a9734a", 0.014)
        self.mk(prism("Gravel", rect, -2.6, -1.6), "#a8906c", 0.016, tex="soil")
        self.mk(prism("Bedrock", rect, SZ0, -2.6), "#77736f", 0.016, tex="deeprock")
        # stones + roots on the cut face
        rocks = MB()
        for j in range(260):
            x = rnd.uniform(-14, 14)
            z = -0.15 - 6.5 * rnd.random() ** 1.6
            if abs(x) < PR[0] + 0.15 and z > -PD - 0.1:
                continue
            big = rnd.random() < (0.3 if z < -2.6 else 0.1)
            r = rnd.uniform(0.18, 0.45) if big else rnd.uniform(0.035, 0.13)
            rock(rocks, (x, -0.01, z), r, scale=(rnd.uniform(0.9, 1.7), 0.28, rnd.uniform(0.6, 1.1)), seed=500 + j,
                 axis_rot=(0, rnd.uniform(0, math.tau), 0), subdiv=1 if r < 0.08 else 2)
        self.put(rocks, "FaceRocks", "#a19684", 0.005, tex="deeprock")
        roots = MB()
        for _ in range(9):
            x = rnd.choice((-1, 1)) * rnd.uniform(PR[0] + 0.3, 4.6)
            roots.beam((x, -0.012, -0.08), (x + rnd.uniform(-0.3, 0.3), -0.012, -rnd.uniform(0.25, 0.5)), 0.03, 0.01,
                       up=(0, 1, 0))
        self.put(roots, "Roots", "#4a3220", 0.0)
        self.tex = "paint"
        # grass tufts + flowers on top
        tufts = MB()
        for _ in range(170):
            x, y = rnd.uniform(SX0 + 0.15, SX1 - 0.15), rnd.uniform(0.15, SY1 - 0.15)
            if (x / (PR[0] + 0.35)) ** 2 + (y / (PR[1] + 0.35)) ** 2 < 1:
                continue
            h = rnd.uniform(0.07, 0.14)
            tufts.cyl((x, y, 0.06 + h / 2), 0.045, h, segs=5, r2=0.0)
        self.put(tufts, "Tufts", COL["grass2"], 0.0)
        snow = prism("SnowCover", lawn, 0.06, 0.1)
        self.mk(snow, SNOW, 0.01, tex="none")
        self.seasonal(snow, True)
        # fence along the back
        fe = MB()
        for i in range(-18, 19):
            x = i * 0.26
            fe.span(x - 0.1, x + 0.1, 6.6, 6.66, 0.06, 1.5 + 0.05 * (i % 2))
        fe.span(SX0 + 0.1, SX1 - 0.1, 6.55, 6.6, 0.35, 0.45).span(SX0 + 0.1, SX1 - 0.1, 6.55, 6.6, 1.1, 1.2)
        self.put(fe, "Fence", COL["fence"], 0.012, tex="wood")
        fs = self.put(MB().span(SX0 + 0.05, SX1 - 0.05, 6.57, 6.69, 1.52, 1.6), "FenceSnow", SNOW, 0.008, tex="none")
        self.seasonal(fs, True)
        self.crowns = [self.tree(nm, x, y, h) for nm, x, y, h in
                       (("T1", -3.9, 5.4, 3.4), ("T2", 4.0, 5.7, 3.9), ("T3", -4.3, 2.6, 2.6), ("T4", 4.4, 3.0, 2.8))]
        sh = MB()
        caps = MB()
        for x in (-2.6, -1.4, 1.2, 2.5):
            sh.sphere((x, 6.1, 0.4), 0.5, scale=(1.3, 0.8, 0.8), segs=12, rings=8)
            caps.sphere((x, 6.1, 0.66), 0.46, scale=(1.3, 0.8, 0.3), segs=12, rings=6)
        self.put(sh, "Shrubs", COL["leaf2"], 0.02, tex="leaf")
        self.seasonal(self.put(caps, "ShrubSnow", SNOW, 0.012, tex="none"), True)
        fl = MB()
        for _ in range(26):
            fl.sphere((rnd.uniform(-3.2, 3.2), rnd.uniform(5.6, 6.4), rnd.uniform(0.55, 0.8)), 0.07, segs=6, rings=4)
        flowers = self.put(fl, "Flowers", "#f28db2", 0.006)
        self.seasonal(flowers, False)
        EVENTS.append((B_SPRING, "chime"))

    def tree(self, name, x, y, h):
        self.put(MB().cyl((0, 0, h * 0.3), 0.14, h * 0.6, segs=8, r2=0.1), name + "Trunk", COL["trunk"], 0.02,
                 loc=(x, y, 0.05), tex="bark")
        mb = MB()
        r = random.Random(hash(name) & 0xfff)
        for _ in range(5):
            mb.sphere((r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(-0.2, 0.6)), r.uniform(0.7, 1.0), segs=14,
                      rings=9)
        crown = self.put(mb, name + "Crown", COL["leaf"] if r.random() < 0.5 else COL["leaf2"], 0.03,
                         loc=(x, y, h * 0.7), tex="leaf")
        cap = self.put(MB().sphere((0, 0, 0.75), 0.75, scale=(1.1, 1.1, 0.45), segs=12, rings=6), name + "Snow", SNOW, 0.02,
                       parent=crown, tex="none")
        self.seasonal(cap, True)
        return crown

    # ================================================================ the neighbourhood around the yard
    def ground(self, name, x0, x1, y0, y1):
        rect = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        self.mk(prism(name + "Turf", rect, -0.06, 0.06), COL["grass"], 0.014, tex="grass")
        self.mk(prism(name + "Top", rect, -0.3, -0.06), "#6b4a2b", 0.014, tex="soil")
        self.mk(prism(name + "Sub", rect, -PD, -0.3), "#8b5e3c", 0.014, tex="soil")
        self.mk(prism(name + "Clay", rect, -1.6, -PD), "#a9734a", 0.014, tex="soil")
        self.mk(prism(name + "Gravel", rect, -2.6, -1.6), "#a8906c", 0.016, tex="soil")
        self.mk(prism(name + "Rock", rect, SZ0, -2.6), "#77736f", 0.016, tex="deeprock")
        sn = prism(name + "Snow", rect, 0.06, 0.1)
        self.mk(sn, SNOW, 0.0, tex="none")
        self.seasonal(sn, True)

    def neighborhood(self):
        self.ground("GL", -90, SX0, 0, 200)
        self.ground("GR", SX1, 90, 0, 200)
        self.ground("GB", SX0, SX1, SY1, 200)
        # side fences of our yard
        fe = MB()
        for sx in (SX0 + 0.05, SX1 - 0.05):
            for i in range(26):
                y = 0.15 + i * 0.25
                fe.span(sx - 0.03, sx + 0.03, y - 0.1, y + 0.1, 0.06, 1.45 + 0.05 * (i % 2))
            fe.span(sx - 0.06, sx - 0.03, 0.1, 6.6, 0.35, 0.45).span(sx - 0.06, sx - 0.03, 0.1, 6.6, 1.1, 1.2)
        self.put(fe, "SideFence", COL["fence"], 0.012, tex="wood")
        # houses: backs to our fence, a street, a row facing it, more rows going back
        walls, roofs, wins, doors, snow = {}, {}, MB(), MB(), MB()
        wall_c = ["#f3e3c3", "#cfe3f0", "#f6d0c4", "#e8e0d0", "#d8ecd0", "#f0d9a8"]
        roof_c = ["#c8553d", "#3e6e9e", "#5a5f73", "#8e4f3a", "#2f7a6a", "#a8463a"]
        hr = random.Random(77)
        rows = [(12.8, 1, (-26, -18.5, -11, -3.2, 4.6, 12.2, 19.8, 27.5)),
                (28.0, -1, (-30, -22, -14, -6, 2, 10, 18, 26, 34)),
                (41.0, 1, (-34, -25, -16, -7, 2, 11, 20, 29, 38)),
                (56.0, -1, (-40, -30, -20, -10, 0, 10, 20, 30, 40))]
        sides = [(-17.5, 3.6, -1), (18.0, 3.8, -1)]
        specs = []
        for y, facing, xs in rows:
            for x in xs:
                specs.append((x + hr.uniform(-0.8, 0.8), y + hr.uniform(-0.6, 0.6), facing))
        specs += sides
        for i, (x, y, facing) in enumerate(specs):
            w, d = hr.uniform(4.6, 6.2), hr.uniform(4.0, 5.0)
            h = hr.choice((2.4, 3.3, 3.5))
            wc, rc = hr.choice(wall_c), hr.choice(roof_c)
            walls.setdefault(wc, MB())
            roofs.setdefault(rc, MB())
            v = gable_house(walls[wc], roofs[rc], wins, doors, x, y, w, d, h, facing=facing, seed=i)
            roof_snow(snow, v)
        for c, mb in walls.items():
            self.put(mb, f"Walls{c}", c, 0.03)
        for c, mb in roofs.items():
            self.put(mb, f"Roofs{c}", c, 0.03, tex="wood")
        self.put(wins, "Windows", "#9fd3ee", 0.012, tex="none")
        self.put(doors, "Doors", "#7a4f35", 0.012, tex="wood")
        self.seasonal(self.put(snow, "RoofSnow", SNOW, 0.02, tex="none"), True)
        # back fences between the rows of yards + the street
        bf = MB()
        for x in range(-40, 41):
            bf.span(x - 0.06, x + 0.06, 17.4, 17.46, 0.06, 1.2)
        bf.span(-40, 40, 17.38, 17.4, 0.4, 0.5)
        self.put(bf, "BackFences", "#d9c4a4", 0.02, tex="wood")
        road = MB().span(-90, 90, 20.0, 25.0, 0.06, 0.1)
        self.put(road, "Road", "#5b6068", 0.0, tex="soil")
        walk = MB().span(-90, 90, 19.0, 20.0, 0.06, 0.12).span(-90, 90, 25.0, 26.0, 0.06, 0.12)
        self.put(walk, "Sidewalks", "#d9d4c8", 0.0, tex="stone")
        dash = MB()
        for x in range(-88, 90, 4):
            dash.span(x, x + 2, 22.42, 22.58, 0.1, 0.11)
        self.put(dash, "RoadDash", "#f4f0e0", 0.0, tex="none")
        # power poles along the street
        pole = MB()
        for x in range(-36, 40, 12):
            pole.cyl((x, 19.4, 3.0), 0.09, 6.0, segs=8).span(x - 0.8, x + 0.8, 19.35, 19.45, 5.4, 5.5)
        for zz in (5.48, 5.2):
            pole.span(-36, 36, 19.38, 19.42, zz, zz + 0.02)
        self.put(pole, "Poles", "#6b5a4a", 0.02, tex="wood")
        # lots of trees between the houses
        tr = random.Random(5)
        for i in range(34):
            row = tr.choice((9.4, 16.0, 16.0, 33.0, 34.5, 48.0, 62.0))
            x = tr.uniform(-38, 38)
            if row < 17 and abs(x) < 6:
                continue
            self.tree(f"NT{i}", x, row + tr.uniform(-1, 1), tr.uniform(3.6, 5.6))
        for i, (x, y) in enumerate(((-9.5, 2.4), (-12.5, 5.5), (9.0, 2.0), (12.0, 5.8), (-21, 4.5), (22, 3.5))):
            self.tree(f"ST{i}", x, y, tr.uniform(3.0, 4.2))
        # neighbours' yards: a shed, raised beds, a trampoline-ish round thing, a small doghouse
        shed_w, shed_r = MB(), MB()
        gable_house(shed_w, shed_r, MB(), MB(), -8.2, 4.8, 2.2, 1.8, 1.7, facing=-1, seed=99, roof_h=0.6, overhang=0.12)
        self.put(shed_w, "Shed", "#b9d4c8", 0.015, tex="wood")
        self.put(shed_r, "ShedRoof", "#5a5f73", 0.015)
        beds = MB()
        for k in range(3):
            beds.span(7.0 + k * 1.3, 8.0 + k * 1.3, 3.8, 5.6, 0.06, 0.4)
        self.put(beds, "Beds", "#a87a52", 0.012, tex="wood")
        veg = MB()
        for k in range(3):
            for j in range(4):
                veg.sphere((7.5 + k * 1.3, 4.0 + j * 0.45, 0.48), 0.18, segs=10, rings=6)
        self.seasonal(self.put(veg, "Veg", "#5aa64a", 0.008, tex="leaf"), False)
        hedge = MB()
        for x in range(-30, 31, 2):
            if abs(x) > 6:
                hedge.sphere((x, 0.7, 0.45), 0.9, scale=(1.3, 0.7, 0.6), segs=12, rings=7)
        self.put(hedge, "FrontHedges", COL["leaf2"], 0.03, tex="leaf")
        # rolling hills + far mountains close the horizon
        hills = MB()
        hh = random.Random(8)
        for k in range(16):
            hills.sphere((hh.uniform(-160, 160), hh.uniform(75, 110), -6), hh.uniform(18, 32), scale=(1.8, 1.0, 0.55),
                         segs=24, rings=12)
        self.put(hills, "Hills", "#7fbf6a", 0.12, tex="grass", sv=0.7)
        far = MB()
        for k in range(10):
            far.cyl((hh.uniform(-260, 260), hh.uniform(200, 240), 14), hh.uniform(40, 70), 40, segs=7, r2=hh.uniform(2, 8),
                    smooth=False)
        self.put(far, "Mountains", "#9db8d6", 0.0, tex="none", sv=0.82)

    # ================================================================ the pond
    def pond(self):
        X, Y = PR
        # soil plugs that fill the pit before the dig (they also re-appear in the rewind)
        plugs = [prism("PlugTurf", half_ellipse(X, Y), -0.06, 0.06),
                 prism("PlugTop", half_ellipse(X, Y), -0.3, -0.06),
                 prism("PlugL", half_ellipse(X, Y, math.pi / 2, math.pi, 20), -PD, -0.3),
                 prism("PlugR", half_ellipse(X, Y, 0, math.pi / 2, 20), -PD, -0.3)]
        for p, c, tx in zip(plugs, (COL["grass"], "#6b4a2b", "#8b5e3c", "#8b5e3c"), ("grass", "soil", "soil", "soil")):
            self.mk(p, c, 0.014, tex=tx)
        for i, p in enumerate(plugs):
            key(p, "scale", 1, HIDE, "CONSTANT")                     # opening: pond is finished
            pop(p, REW0 + 18 - 3 * i, 6, sound=(i == 0))            # rewind: soil comes back (bottom first)
            p.scale = (1, 1, 1)
            vanish(p, B_DIG + 2 + 8 * i, 5)
            EVENTS.append((B_DIG + 2 + 8 * i, "dig"))
        for i, (x, s) in enumerate(((-3.6, 1.0), (3.7, 0.8))):
            m = self.put(MB().sphere((0, 0, 0), 0.6 * s, scale=(1.3, 1.1, 0.55), segs=14, rings=8), f"Mound{i}",
                         "#8b5e3c", 0.015, loc=(x, 1.2, 0.06), tex="soil")
            pop(m, B_DIG + 6 + 10 * i, 7, sound=False)
            vanish(m, FILL0 - 4, 5)
        # liner (half shell) + pebbles + reeds
        ring = half_ellipse(X, Y, n=40, center=False) + list(reversed(half_ellipse(X - 0.06, Y - 0.06, n=40, center=False)))
        liner = [prism("LinerWall", ring, -PD, 0.02), prism("LinerFloor", half_ellipse(X, Y), -PD, -PD + 0.04)]
        for o in liner:
            self.mk(o, COL["liner"], 0.008)
        peb = MB()
        for _ in range(80):
            a, rr = rnd.uniform(0.05, math.pi - 0.05), rnd.uniform(0.05, 0.92)
            rock(peb, (X * rr * math.cos(a), Y * rr * math.sin(a), -PD + 0.05), rnd.uniform(0.025, 0.1),
                 scale=(rnd.uniform(1.0, 1.6), rnd.uniform(0.8, 1.1), rnd.uniform(0.45, 0.7)), seed=900 + _, subdiv=1)
        pebbles = self.put(peb, "Pebbles", "#8c8a7a", 0.004, tex="stone")
        reeds = MB()
        for _ in range(16):
            a = rnd.choice((rnd.uniform(0.25, 0.9), rnd.uniform(2.2, 2.9)))
            x, y = X * 0.82 * math.cos(a), Y * 0.82 * math.sin(a)
            h = rnd.uniform(0.5, 0.85)
            reeds.cyl((x, y, -PD + h / 2), 0.035, h, segs=6, r2=0.005,
                      rot=(rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 0))
        rd = self.put(reeds, "Reeds", "#3f9a5a", 0.006, tex="leaf")
        for i, o in enumerate(liner + [pebbles, rd]):
            self.rewind_then_pop(o, REW0 + 12 - 2 * i, B_DIG + 26 + 2 * i, 6, sound=(i == 0))
        # stones on the rim (back half only)
        self.stones = []
        for i in range(19):
            a = 0.1 + (math.pi - 0.2) * i / 18 + rnd.uniform(-0.04, 0.04)
            sc = rnd.uniform(0.15, 0.36)
            shape = (rnd.uniform(1.0, 1.55), rnd.uniform(0.75, 1.1), rnd.uniform(0.42, 0.75))
            st = self.put(rock(MB(), (0, 0, 0), 1.0, scale=shape, seed=700 + i, yaw=rnd.uniform(-0.6, 0.6)), f"Stone{i}",
                          rnd.choice(COL["stone"]), 0.012 / sc * 0.25,
                          loc=(X * (1.02 + 0.12 * sc) * math.cos(a), Y * (1.02 + 0.12 * sc) * math.sin(a), 0.03 + 0.2 * sc),
                          rot=(0, 0, a), tex="stone")
            st.scale = (sc, sc, sc)
            self.rewind_then_pop(st, REW0 + 2 + i // 3, FILL0 + 2 + i, 6, sound=(i % 4 == 0))
        # water: cool bottom layer + warm top layer (both read as one body most of the time)
        ztop = WATER_Z
        zmid = -0.36
        cool_m, ccol, calpha = self.t.water("CoolLayer", "#4fa8d0", 0.36, FRAMES, ztop, -PD)
        warm_m, wcol, walpha = self.t.water("WarmLayer", "#4fa8d0", 0.36, FRAMES, ztop, -PD)
        cool = prism("Cool", half_ellipse(X - 0.07, Y - 0.07), 0, zmid + PD - 0.04, caps=True)
        warm = prism("Warm", half_ellipse(X - 0.065, Y - 0.065), 0, ztop - zmid)
        self.see_through(cool, cool_m)
        self.see_through(warm, warm_m)
        cool.location = (0, -0.002, -PD + 0.04)
        warm.location = (0, -0.002, zmid)
        f0 = FILL0
        for ob, a, b in ((cool, f0, f0 + 10), (warm, f0 + 10, f0 + 15)):
            key(ob, "scale", 1, (1, 1, 1), "CONSTANT")
            key(ob, "scale", REW0 + 4, (1, 1, 1))                 # drain in the rewind
            key(ob, "scale", REW0 + 12, (1, 1, 0.001), "CONSTANT")
            key(ob, "scale", REW0 + 13, HIDE, "CONSTANT")
            key(ob, "scale", a, (1, 1, 0.001), "LINEAR")
            key(ob, "scale", b, (1, 1, 1))
        EVENTS.append((REW0 + 4, "fill"))
        EVENTS.append((f0, "fill"))
        blue, warmc, deep = srgb("#4fa8d0"), srgb("#f2b766"), srgb("#2f78bd")
        key_socket(wcol, 1, blue, "CONSTANT")
        key_socket(ccol, 1, blue, "CONSTANT")
        key_socket(wcol, B_BOTTOM + 2, blue)
        key_socket(ccol, B_BOTTOM + 2, blue)
        key_socket(walpha, B_BOTTOM + 2, 0.36)
        key_socket(calpha, B_BOTTOM + 2, 0.36)
        key_socket(wcol, B_BOTTOM + 14, warmc)
        key_socket(walpha, B_BOTTOM + 14, 0.46)
        key_socket(ccol, B_BOTTOM + 14, deep)
        key_socket(calpha, B_BOTTOM + 14, 0.46)
        key_socket(wcol, WIN1[0] - 1, warmc, "CONSTANT")
        key_socket(walpha, WIN1[0] - 1, 0.46, "CONSTANT")
        key_socket(wcol, WIN1[0], srgb("#a9d6ea"), "CONSTANT")
        key_socket(walpha, WIN1[0], 0.38, "CONSTANT")
        key_socket(wcol, WIN1[1], srgb("#a9d6ea"))
        key_socket(ccol, WIN1[1], deep)
        key_socket(calpha, WIN1[1], 0.46)
        key_socket(wcol, WIN1[1] + 12, blue)
        key_socket(ccol, WIN1[1] + 12, blue)
        key_socket(calpha, WIN1[1] + 12, 0.36)
        LABELS.append(("WARM", Vector((-1.95, -0.02, -0.2)), B_SUMMER - 2, WIN1[0] - 1))
        LABELS.append(("COOL", Vector((-1.95, -0.02, -0.68)), B_BOTTOM + 14, WIN1[0] - 1))
        # surface glints
        gl = MB()
        for (x, y, s) in ((-1.2, 0.7, 0.45), (0.9, 1.1, 0.3), (1.6, 0.5, 0.22), (-0.4, 1.4, 0.26)):
            gl.sphere((x, y, ztop + 0.006), s, scale=(1.0, 0.12, 0.01), segs=10, rings=4)
        glints = self.put(gl, "Glints", "#ffffff", 0, mat=self.t.glow("#ffffff", 1.0))
        key(glints, "scale", 1, (1, 1, 1), "CONSTANT")
        key(glints, "scale", REW0 + 4, HIDE, "CONSTANT")
        key(glints, "scale", FILL0 + 15, (1, 1, 1), "CONSTANT")
        self.seasonal_extra_hide(glints, (1, 1, 1))
        # ruler on the cut face
        rl = MB().span(-0.05, 0.05, -0.02, 0.02, 0, PD)
        for k in range(1, 12):
            w = 0.12 if k % 4 == 0 else 0.07
            rl.span(-0.05 - w, -0.05, -0.025, -0.015, k * PD / 12 - 0.008, k * PD / 12 + 0.008)
        ruler = self.put(rl, "Ruler", "#f7d24a", 0.008, loc=(X - 0.22, -0.05, -PD + 0.04))
        pop(ruler, B_THREE - 2, 8)
        vanish(ruler, B_SUMMER + 30, 5)
        LABELS.append(("3 FT", Vector((X - 0.45, -0.06, -PD / 2)), B_THREE + 4, B_SUMMER + 30))
        # summer sun + winter ice
        sun = self.put(MB().sphere((0, 0, 0), 0.6, segs=18, rings=10), "SummerSun", "", 0.0,
                       loc=(-2.6, 9.0, 4.6), mat=self.t.glow("#ffd34d", 2.2))
        pop(sun, B_BOTTOM + 8, 8, sound=False)
        vanish(sun, WIN1[0] - 3, 4)
        ice = prism("Ice", half_ellipse(X - 0.06, Y - 0.06), ztop - 0.13, ztop + 0.01)
        self.mk(ice, "#e3f5fb", 0.012, tex="none")
        key(ice, "scale", 1, HIDE, "CONSTANT")
        for a, b in WINTERS:
            ice.scale = (1, 1, 1)
            pop(ice, a + 12, 8, sound=False)
            ice.scale = (1, 1, 1)
            key(ice, "scale", b, (1, 1, 1))
            key(ice, "scale", b + 6, HIDE, "LINEAR")
            EVENTS.append((a + 12, "crack"))
        LABELS.append(("ICE", Vector((-0.6, -0.02, -0.04)), WIN1[0] + 16, B_ADD - 1))
        LABELS.append(("STILL LIQUID", Vector((-0.75, -0.02, -0.62)), F(9.68), B_ADD - 1))
        self.snowfall("Flake", WIN1[0], WIN1[1])
        self.snowfall("Flake2", WIN2[0], WIN2[1])

    def seasonal_extra_hide(self, obj, s):
        for a, b in WINTERS:
            key(obj, "scale", a, HIDE, "CONSTANT")
            key(obj, "scale", b + 1, s, "CONSTANT")

    # ================================================================ hero koi grows (opening)
    def hero(self):
        self.tex = "scales"
        L = 0.6
        k, piv = make_koi(self, self.t, "HeroKoi", length=L, pattern="kohaku", seed=31)
        self.tex = "paint"

        def pos(f):
            th = math.pi * 0.15 + math.tau * f / 170 + 0.25 * math.sin(f / 31)
            r = 1 + 0.12 * math.sin(2 * th + 0.7)
            return Vector((0.95 * r * math.cos(th), 0.78 + 0.33 * r * math.sin(th), -0.5 + 0.06 * math.sin(f / 23)))

        def vis(f):
            sc = 0.6 + 0.75 * smooth((f - 18) / 52)
            return (sc,) * 3 if f < REW0 + 2 else HIDE

        animate_fish(k, piv, L, 1, REW0 + 4, pos, vis, lambda f: 1.0 + 0.5 * max(0, math.sin(f / 13)) ** 2, seed=3)
        EVENTS.append((REW0, "rewind"))
        for i in range(16):
            p0 = Vector((rnd.uniform(-1.6, 1.6), rnd.uniform(0.3, 1.4), -PD + 0.1))
            b = self.put(MB().sphere((0, 0, 0), rnd.uniform(0.02, 0.045), segs=8, rings=5), f"HeroBub{i}", "#e9fbff",
                         0.004, loc=p0, tex="none")
            per = rnd.randint(40, 70)
            ph = rnd.uniform(0, per)
            anim(b, 1, REW0 + 2, lambda f, p0=p0, per=per, ph=ph: (
                p0 + Vector((0.05 * math.sin(f / 5 + ph), 0, (WATER_Z - 0.05 - p0.z) * (((f + ph) % per) / per))), None,
                (1, 1, 1) if f < REW0 else HIDE), 2)

    # ================================================================ stakes + string (the plan)
    def plan(self):
        X, Y = PR
        f0 = REW1 + 4
        n = 9
        for i in range(n):
            a = math.pi * i / (n - 1)
            p = (X * 1.03 * math.cos(a), max(0.06, Y * 1.03 * math.sin(a)), 0.06)
            st = self.put(MB().box((0, 0, 0.18), (0.05, 0.05, 0.36)).box((0, 0, 0.33), (0.07, 0.07, 0.05)), f"Stake{i}",
                          COL["fence"], 0.006, loc=p, tex="wood")
            pop(st, f0 + 3 * i, 6, sound=(i % 2 == 0))
            vanish(st, B_DIG - 2, 4)
        mb = MB()
        pts = [(X * 1.03 * math.cos(math.pi * i / 32), max(0.06, Y * 1.03 * math.sin(math.pi * i / 32)), 0.36)
               for i in range(33)]
        for a, b in zip(pts, pts[1:]):
            mb.beam(a, b, 0.012, 0.012)
        string = self.put(mb, "String", "#ffffff", 0.0, tex="none")
        pop(string, f0 + 3 * n + 2, 8, sound=False)
        EVENTS.append((f0 + 3 * n + 2, "whoosh"))
        vanish(string, B_DIG - 2, 4)

    # ================================================================ lilies / waterfall / koi / heron / cave
    def lilies(self):
        for i, (x, y, s) in enumerate(((-1.4, 0.75, 0.32), (1.2, 0.55, 0.3), (-0.3, 1.25, 0.26), (1.75, 1.0, 0.27),
                                       (-1.95, 0.45, 0.23), (0.45, 0.45, 0.22))):
            bm = bmesh.new()
            n = 20
            c = bm.verts.new((0, 0, 0))
            ring = [bm.verts.new((s * math.cos(0.4 + (math.tau - 0.5) * j / n), s * math.sin(0.4 + (math.tau - 0.5) * j / n),
                                  0)) for j in range(n + 1)]
            for j in range(n):
                bm.faces.new((c, ring[j], ring[j + 1]))
            pad = _finish(f"Pad{i}", bm)
            sol = pad.modifiers.new("T", "SOLIDIFY")
            sol.thickness = 0.02
            pad.location = (x, y, WATER_Z + 0.015)
            pad.rotation_euler = (0, 0, rnd.uniform(0, math.tau))
            self.mk(pad, "#4c9a3d", 0.01, tex="leaf")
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
                key(o, "scale", WIN2[0] - 1, s0, "CONSTANT")
                key(o, "scale", WIN2[0], HIDE, "CONSTANT")
                o.scale = s0
                pop(o, B_SPRING + 4 + 2 * i + 3 * k_, 6, sound=False)

    def waterfall(self):
        f0 = B_FALL - 2
        base = Vector((0.2, PR[1] * 1.12, 0.06))
        for i, (dx, dy, z, r) in enumerate(((-0.45, 0.15, 0.2, 0.42), (0.45, 0.2, 0.2, 0.4), (0.0, 0.35, 0.25, 0.45),
                                             (-0.3, 0.35, 0.55, 0.32), (0.32, 0.4, 0.55, 0.3), (0.0, 0.5, 0.82, 0.3))):
            rk = self.put(rock(MB(), (0, 0, 0), r, scale=(rnd.uniform(1.0, 1.4), rnd.uniform(0.85, 1.1), rnd.uniform(0.6, 0.85)),
                               seed=800 + i), f"FallRock{i}",
                          rnd.choice(COL["stone"]), 0.014, loc=base + Vector((dx, dy, z)), tex="stone")
            pop(rk, f0 + 2 * i, 7, sound=(i % 2 == 0))
        spill = MB().poly([(-0.18, 0.1, 0.95), (0.18, 0.1, 0.95), (0.22, -0.4, WATER_Z - 0.08),
                           (-0.22, -0.4, WATER_Z - 0.08)], [(0, 1, 2, 3)])
        sp = self.see_through(spill.obj("FallSpill"), self.t.water("FallSpill", "#d7f3fb", 0.8, FRAMES, 1.0, 0.0)[0])
        sp.location = base
        pop(sp, f0 + 14, 6, sound=False)
        EVENTS.append((f0 + 14, "trickle"))
        foam = annulus("Foam", 0.5, 1.0, 24)
        foam.location = base + Vector((0, -0.45, WATER_Z + 0.012 - base.z))
        self.mk(foam, "#ffffff", 0.0, tex="none")
        anim(foam, 1, FRAMES, lambda f: (None, None, HIDE if (f < f0 + 16 or WIN2[0] <= f <= WIN2[1]) else
                                         (0.32 + 0.03 * math.sin(f / 3), 0.22 + 0.02 * math.cos(f / 4), 1)), 1)
        key(sp, "scale", WIN2[0] - 1, (1, 1, 1), "CONSTANT")
        key(sp, "scale", WIN2[0], HIDE, "CONSTANT")
        key(sp, "scale", WIN2[1] + 1, (1, 1, 1), "CONSTANT")
        src = base + Vector((0, -0.6, 0))
        for i in range(22):
            p0 = Vector((src.x + rnd.uniform(-0.5, 0.5), rnd.uniform(0.5, 1.3), -0.66))
            b = self.put(MB().sphere((0, 0, 0), rnd.uniform(0.025, 0.05), segs=8, rings=5), f"O2Bub{i}", "#f2fcff", 0.004,
                         loc=p0, tex="none")
            per = rnd.randint(28, 48)
            ph = rnd.uniform(0, per)

            def fn(f, p0=p0, per=per, ph=ph):
                if f < B_OXY - 4 or f >= B_HERON:
                    return p0, None, HIDE
                u = ((f + ph) % per) / per
                return p0 + Vector((0.04 * math.sin(f / 4 + ph), 0, (WATER_Z - 0.04 - p0.z) * u)), None, (1, 1, 1)

            anim(b, B_OXY - 6, B_HERON + 1, fn, 2)
        EVENTS.append((B_OXY, "bubbles"))
        LABELS.append(("OXYGEN", Vector((0.75, -0.02, -0.5)), B_OXY + 2, B_HERON - 1))

    def koi(self):
        """5 koi wander the half pond on meandering loops (burst-and-glide, banking, body bend),
        slow and deep in winter, scatter from the heron, dart into the cave, and one leaps at the end"""
        specs = [("kohaku", 0.58, 1.8, 0.48, 0.86, 200, 1, 0.0, -0.3), ("ogon", 0.5, 1.4, 0.4, 0.82, 170, -1, 2.0, -0.42),
                 ("showa", 0.5, 1.65, 0.52, 0.95, 240, 1, 3.6, -0.55), ("sanke", 0.46, 1.1, 0.36, 0.72, 150, -1, 4.8, -0.36),
                 ("kohaku", 0.42, 1.5, 0.44, 0.9, 185, 1, 1.1, -0.66)]
        cave = Vector((-1.2, 1.25, -0.78))
        land = FILL0 + 8
        j0 = B_OUT - 14

        def winter_w(f):
            w = 0.0
            for a, b in WINTERS:
                w = max(w, smooth(min(f - a + 10, b - f + 10) / 20))
            return w

        for i, (pat, L, A, B, cy, per, dirn, th0, z) in enumerate(specs):
            self.tex = "scales"
            k, piv = make_koi(self, self.t, f"PondKoi{i}", length=L, pattern=pat, seed=40 + i)
            self.tex = "paint"
            r = random.Random(60 + i)
            ph1, ph2, ph3, burst = r.uniform(0, 6), r.uniform(0, 6), r.uniform(0, 6), r.uniform(45, 75)
            dart0 = B_CAVE + 6 + 3 * i
            drop_f = land + 3 * i

            def path(th, f, ww, A=A, B=B, cy=cy, z=z, ph1=ph1, ph2=ph2, ph3=ph3, i=i):
                rr = (1 + 0.14 * math.sin(2 * th + ph1) + 0.07 * math.sin(3 * th + ph2)) * (1 - 0.3 * ww)
                x = A * rr * math.cos(th) + 0.18 * math.sin(f / 57 + ph3)
                y = cy + B * rr * math.sin(th)
                zz = (z + (-0.8 - z) * ww) + 0.07 * math.sin(f / 37 + ph2) + 0.03 * math.sin(th * 3 + ph1)
                y = max(0.28 + L * 0.2, y)
                q = (x / (PR[0] - 0.3)) ** 2 + (y / (PR[1] - 0.25)) ** 2
                if q > 1:
                    x, y = x / math.sqrt(q), max(0.3, y / math.sqrt(q))
                return Vector((x, y, zz))

            def speed(f, burst=burst, ph1=ph1):
                s_ = 1.0 + 0.55 * max(0.0, math.sin(math.tau * f / burst + ph1)) ** 3 - 0.15
                if B_HERON + 12 <= f < B_CAVE + 6:
                    s_ *= 2.3          # spooked by the heron
                return s_ * (1 - 0.72 * winter_w(f))

            P, V, S = {}, {}, {}
            th, st = th0, {}
            for f in range(FILL0 - 6, FRAMES + 6):
                th += dirn * math.tau / per * speed(f)
                ww = winter_w(f)
                p = path(th, f, ww)
                vis = (1, 1, 1)
                if f < drop_f:
                    p, vis = p + Vector((0, 0, 2.0)), HIDE
                elif f < drop_f + 9:
                    t = (f - drop_f) / 9
                    p = p + Vector((0, 0, 2.0 * (1 - t) ** 2))
                elif dart0 <= f < B_COLD:
                    t = (f - dart0) / 14
                    st.setdefault("dart", p.copy())
                    if t >= 1:
                        p, vis = cave.copy(), HIDE
                    else:
                        p, vis = st["dart"].lerp(cave, smooth(t)), (1 - 0.6 * t,) * 3
                elif B_COLD <= f < B_COLD + 22:       # come back out of the cave
                    t = smooth((f - B_COLD) / 22)
                    p, vis = cave.lerp(p, t), (0.4 + 0.6 * t,) * 3
                if i == 0 and B_KOI - 10 <= f <= j0 + 26:
                    start = Vector((-0.95, 0.62, -0.34))
                    if f < j0:
                        t = smooth((f - (B_KOI - 10)) / (j0 - B_KOI + 10))
                        st.setdefault("pre", p.copy())
                        p = st["pre"].lerp(start, t) + Vector((0, 0, -0.12 * math.sin(math.pi * t)))
                    else:
                        st.setdefault("end", path(-1.2, j0 + 26, 0))
                        t = (f - j0) / 26
                        p = start.lerp(st["end"], t) + Vector((0, 0, 1.4 * 4 * t * (1 - t)))
                        if f == j0 + 26:
                            th = -1.2
                P[f], V[f], S[f] = p, vis, speed(f)
            if i == 0:
                self.leap_end = st["end"]
            animate_fish(k, piv, L, FILL0 - 2, FRAMES, P.__getitem__, V.__getitem__, S.__getitem__, seed=i)
            EVENTS.append((drop_f + 9, "splash"))
        self.splash(Vector((-0.95, 0.62, WATER_Z + 0.01)), j0 + 3, 10)
        e = self.leap_end
        self.splash(Vector((e.x, e.y, WATER_Z + 0.01)), j0 + 26, 11)

    def heron(self):
        root = self.empty("Heron", (3.2, 1.1, 0.06))
        root.rotation_euler = (0, 0, math.pi - 0.25)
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
        wings = []
        for s in (-1, 1):
            pv = self.empty(f"HeronWingPiv{s}", (0.05, s * 0.18, 1.1), parent=root)
            self.put(MB().sphere((-0.15, s * 0.05, 0), 0.3, scale=(1.4, 0.3, 0.5), segs=12, rings=7), f"HeronWing{s}", dark,
                     0.01, parent=pv)
            wings.append((pv, s))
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
        stand = Vector((3.2, 1.1, 0.06))
        sky_in = Vector((7.0, 6.0, 4.5))
        sky_out = Vector((-2.0, 9.0, 6.0))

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

        for pv, s in wings:
            anim(pv, B_HERON - 4, leave1 + 2,
                 lambda f, s=s: (None, (s * (0.9 * math.sin(f * 0.9) + 0.5) if flapping(f) else 0, 0, 0), None), 1)
        strike = B_MEAL - 4
        for f, ang in ((1, 0), (strike - 6, -0.15), (strike, 1.25), (strike + 10, 1.25), (strike + 18, 0)):
            key(neck, "rotation_euler", f, (0, ang, 0))
        EVENTS.append((strike, "whoosh"))
        self.splash(Vector((2.3, 0.7, WATER_Z + 0.01)), strike + 2, 12)

    def cave(self):
        c = Vector((-1.2, 1.3, -0.8))
        root = self.empty("Cave", c)
        root.rotation_euler = (0, 0, 0)
        self.put(MB().sphere((0, 0.1, 0), 0.42, scale=(1.1, 1.0, 0.75), segs=14, rings=8), "CaveDark", "#1a2328", 0,
                 parent=root, tex="none")
        for i in range(7):
            a = math.pi * i / 6
            self.put(rock(MB(), (0, 0, 0), rnd.uniform(0.12, 0.19), scale=(1.2, 1, 0.9), seed=850 + i), f"CaveStone{i}",
                     rnd.choice(COL["stone"]), 0.008, loc=(0.42 * math.cos(a), -0.14, 0.42 * math.sin(a)), parent=root,
                     tex="stone")
        self.put(rock(MB(), (0, 0.15, 0.3), 0.42, scale=(1.35, 1.0, 0.5), seed=870, tilt=0.05), "CaveRoof", "#8a9096", 0.01,
                 parent=root, tex="stone")
        pop(root, B_CAVE - 2, 8)
        LABELS.append(("CAVE", c + Vector((-0.1, -1.3, 0.45)), B_CAVE + 4, B_COLD - 1))

    def pellets(self):
        for i in range(9):
            x, y = rnd.uniform(-0.6, 0.8), rnd.uniform(0.3, 1.1)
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
        for c in self.crowns:          # 50 years later: trees grow
            key(c, "scale", B_KOI - 4, (1, 1, 1))
            key(c, "scale", B_KOI + 30, (1.3, 1.3, 1.3))

    # ================================================================ one continuous camera
    WAYPOINTS = [   # frame, camera position, look-at, lens
        (1, (0.4, -0.85, -0.42), (0.0, 0.7, -0.5), 30),
        (60, (-0.25, -1.2, -0.32), (0.0, 0.75, -0.45), 30),
        (100, (-1.6, -7.6, 3.9), (0.0, 1.6, 0.3), 28),
        (141, (-0.9, -8.3, 4.3), (0.0, 1.5, 0.2), 28),
        (190, (1.3, -6.8, 1.5), (0.0, 0.7, -0.3), 30),
        (240, (0.6, -4.7, 0.2), (0.0, 0.6, -0.25), 30),
        (300, (-0.8, -5.0, 0.6), (0.0, 0.5, -0.2), 30),
        (345, (-2.3, -5.2, 3.6), (0.0, 1.0, 0.4), 28),
        (405, (-0.9, -3.2, 2.0), (0.1, 1.6, 0.5), 28),
        (460, (1.5, -3.7, 1.8), (2.5, 1.0, 1.1), 28),
        (500, (2.3, -3.3, 1.2), (2.3, 0.9, 1.0), 28),
        (548, (-0.5, -1.9, -0.35), (-1.1, 1.1, -0.7), 30),
        (600, (-2.7, -6.2, 3.1), (0.0, 1.3, 0.2), 28),
        (650, (-1.2, -5.7, 2.6), (0.0, 1.0, 0.2), 28),
        (700, (0.9, -3.7, 2.4), (0.1, 0.8, 0.4), 28),
        (760, (3.3, -7.2, 3.4), (0.0, 1.5, 0.7), 28),
        (800, (1.2, -5.3, 1.1), (0.0, 0.6, 0.7), 28),
        (870, (0.0, -9.8, 3.1), (0.0, 1.6, 0.8), 28),
    ]

    @staticmethod
    def spline(wp, f, idx):
        """non-uniform Catmull-Rom (cubic Hermite) through the waypoints"""
        ts = [w[0] for w in wp]
        vs = [Vector(w[idx]) if idx < 3 else Vector((w[idx], 0, 0)) for w in wp]
        f = max(ts[0], min(ts[-1], f))
        i = max(j for j in range(len(ts) - 1) if ts[j] <= f) if f < ts[-1] else len(ts) - 2

        def tan(j):
            if j == 0 or j == len(ts) - 1:
                return Vector((0, 0, 0))
            return (vs[j + 1] - vs[j - 1]) / (ts[j + 1] - ts[j - 1])

        t0, t1 = ts[i], ts[i + 1]
        h = t1 - t0
        u = (f - t0) / h
        h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        return h00 * vs[i] + h10 * h * tan(i) + h01 * vs[i + 1] + h11 * h * tan(i + 1)

    def camera(self):
        scene = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.clip_start, cd.clip_end = 0.05, 500
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
        self.cam = cam
        prev = None
        wp = self.WAYPOINTS
        for f in range(1, FRAMES + 1):
            loc = self.spline(wp, f, 1)
            tgt = self.spline(wp, f, 2)
            lens = self.spline(wp, f, 3).x
            # gentle handheld float
            loc += Vector((0.025 * math.sin(f / 23.0), 0.015 * math.sin(f / 31.0 + 1), 0.02 * math.sin(f / 19.0 + 2)))
            tgt += Vector((0.012 * math.sin(f / 29.0 + 3), 0, 0.01 * math.sin(f / 17.0)))
            q = (tgt - loc).to_track_quat("-Z", "Y")
            rot = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
            prev = rot
            key(cam, "location", f, tuple(loc), "LINEAR")
            key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
            cd.lens = lens
            cd.keyframe_insert("lens", frame=f)
            set_interp(cd, "lens", f, "LINEAR")

    def build(self):
        self.world()
        self.block()
        self.neighborhood()
        self.pond()
        self.hero()
        self.plan()
        self.lilies()
        self.waterfall()
        self.koi()
        self.heron()
        self.cave()
        self.pellets()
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
        "chips": [[18, 37, "Year 1"], [38, 53, "Year 15"], [54, REW0 - 1, "Year 30"], [REW1, B_DIG - 1, "Day 1"],
                  [WIN1[0], B_ADD - 1, "Winter"], [WIN2[0] + 2, B_STOP - 1, "November"],
                  [B_SPRING + 1, B_GET - 1, "April"], [B_KOI - 4, FRAMES, "50 years later"]],
        "cross": [B_STOP + 8, B_SPRING - 2],
        "grade": {"contrast": 1.08, "saturation": 1.12, "vignette": 0.2, "grain": 0.015},
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/koi3/frames")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=4)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    ap.add_argument("--step", type=int, default=1)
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
    scene.frame_step = a.step
    scene.render.filepath = os.path.join(os.path.abspath(a.out), "")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
