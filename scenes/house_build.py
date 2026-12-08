"""10 s toon timelapse, v2: a crew builds a full-size house overnight.

Real proportions (10 x 7.5 m house, 3 m walls, 1.8 m workers), a real
neighbourhood around the lot, and the construction sequence a framing crew
actually follows. Camera orbits at near-human height; sky goes night -> day.

    .venv/bin/python scenes/house_build.py --stills 40,100,160,220,290 --scale 50 --out out/v2/test
    .venv/bin/python scenes/house_build.py --out out/v2/frames --samples 8
    .venv/bin/python scenes/house_build.py --events out/v2/events.json
"""
import argparse
import json
import math
import os
import random
import sys

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from toonreel.toon import MB, Toon, key, setup_render, srgb  # noqa: E402

FPS, FRAMES = 30, 300
EVENTS = []                      # (frame, kind, name) -> sound track
rnd = random.Random(21)

# ------------------------------------------------------------------ dimensions (m)
W, D = 10.0, 7.5                 # house footprint x, y (front faces -y)
FLOOR = 0.6                      # top of subfloor
WALL_H = 3.2
T = 0.14                         # stud depth
TOP = FLOOR + WALL_H             # top plate
PITCH = math.radians(35)
RISE = (D / 2) * math.tan(PITCH)
RIDGE = TOP + RISE
OH = 0.5                         # roof overhang
Z_EAVE = TOP - OH * math.tan(PITCH)
SLOPE_LEN = (D / 2 + OH) / math.cos(PITCH)
STREET_Y = -16.8                 # road centre line

PAL = {
    "grass": "#a3cd7f", "lawn": "#9fd07c", "dirt": "#a37a55", "dirt2": "#8f6a49",
    "concrete": "#c4c0b8", "concrete2": "#b3aea5", "asphalt": "#6d6f78", "curb": "#d6d3cc",
    "lumber": "#e0b97f", "osb": "#c99f62", "siding": "#f3e4c8", "trim": "#f8f6ef",
    "roof": "#cf6a4c", "roof2": "#c25e43", "door": "#4f73ad", "shutter": "#5e7e9c",
    "glass": "#a9cde3", "brick": "#b8664b", "brick2": "#a95a41", "stone": "#cbc7bf",
    "bush": "#6faa5a", "bush2": "#5f9a4d", "trunk": "#8a6142", "leaf": "#7dbb62",
    "leaf2": "#93c86f", "pine": "#5e9a5a", "skin": "#f1c8a4", "pants": "#3f5d8c",
    "boot": "#5a3d2b", "belt": "#6b4a2f", "metal": "#5b6270", "steel": "#9aa1ab",
    "mixer": "#ef8b2c", "dumpster": "#4f8a5b", "toilet": "#4a90c9", "truck": "#d9534f",
    "tire": "#2f2f36", "wood": "#c99a63", "fence": "#d8b98a", "hill": "#93bf80",
    "hill2": "#86b37a", "cloud": "#ffffff", "flower1": "#f28fb0", "flower2": "#f6d55c",
    "flower3": "#ffffff", "mail": "#d9534f", "cone": "#f07b2a", "brass": "#e3b341", "hat": "#f4c542",
}
NEIGHBOR_COLORS = ["#a9c4d8", "#b9cfa6", "#e9c3b8", "#f2df9a", "#d7c7e6", "#c9dccd"]

# Night -> dawn -> day: (frame, sky, scene tint, sun elevation, sun strength, sun colour)
SKY = [
    (0,   "#1c2546", "#8794d4", -8, 0.0, "#ffffff"),
    (70,  "#2a3460", "#93a0da", -4, 0.0, "#ffffff"),
    (120, "#e79a83", "#e9b7a6", 4, 3.0, "#ffb07a"),
    (165, "#f6c89a", "#f7dcc4", 16, 4.5, "#ffd2a0"),
    (215, "#a9d4ef", "#ffffff", 38, 5.0, "#fff6e8"),
    (300, "#9fd0f2", "#ffffff", 52, 5.0, "#ffffff"),
]
LIGHTS_OFF = 116                 # floodlights / street lamps switch off at dawn


# ------------------------------------------------------------------ animation helpers
def pop(obj, f, dur=7, axis="xyz", sound=True):
    if sound:
        EVENTS.append((f, "pop", obj.name))
    s0 = Vector(obj.scale)
    small = [0.001 if a in axis else s0[i] for i, a in enumerate("xyz")]
    over = [s0[i] * (1.15 if a in axis else 1) for i, a in enumerate("xyz")]
    key(obj, "scale", f - 1, (0.001,) * 3, "CONSTANT")
    key(obj, "scale", f, small)
    key(obj, "scale", f + int(dur * 0.6), over)
    key(obj, "scale", f + dur, tuple(s0))


def vanish(obj, f, dur=5):
    s0 = tuple(obj.scale)
    key(obj, "scale", f, s0)
    key(obj, "scale", f + 2, tuple(v * 1.1 for v in s0))
    key(obj, "scale", f + dur, (0.001,) * 3)


def drop(obj, f, height=4.0, dur=7, kind="drop"):
    EVENTS.append((f, kind, obj.name))
    loc = Vector(obj.location)
    key(obj, "scale", f - 1, (0.001,) * 3, "CONSTANT")
    key(obj, "scale", f, (1, 1, 1), "CONSTANT")
    key(obj, "location", f, (loc.x, loc.y, loc.z + height))
    key(obj, "location", f + dur, tuple(loc))
    key(obj, "location", f + dur + 2, (loc.x, loc.y, loc.z + 0.06))
    key(obj, "location", f + dur + 4, tuple(loc))
    EVENTS.append((f + dur, "thud", obj.name))


def frame_matrix(loc, rot):
    return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()


class Crew:
    """Work spots for the 3 workers: (frame, stand position, look-at)."""

    def __init__(self, n=3):
        self.spots = [[] for _ in range(n)]
        self.i = 0

    def at(self, f, p, who=None, z=None):
        p = Vector(p)
        if z is None:
            if p.z > TOP - 0.3:             # roof work: stand on the top plate line
                x = max(-W / 2, min(W / 2, p.x))
                y = max(-D / 2, min(D / 2, p.y))
                dx, dy = W / 2 - abs(x), D / 2 - abs(y)
                if dx < dy:
                    x = math.copysign(W / 2 - 0.2, x)
                else:
                    y = math.copysign(D / 2 - 0.2, y)
                stand = Vector((x, y, TOP))
            elif abs(p.x) < W / 2 and abs(p.y) < D / 2 and f > 50:
                stand = Vector((p.x, p.y, FLOOR))        # on the deck
            else:
                d = Vector((p.x, p.y, 0))
                d = d.normalized() if d.length > 0.1 else Vector((0, -1, 0))
                stand = Vector((p.x, p.y, 0)) + d * 0.9
        else:
            stand = Vector((p.x, p.y, z))
        w = self.i % len(self.spots) if who is None else who
        self.i += 1
        self.spots[w].append((f, tuple(stand), (p.x, p.y)))


# ------------------------------------------------------------------ scene builder
class Scene:
    def __init__(self):
        self.t = Toon(shadow_value=0.62)
        self.crew = Crew()
        self.glows = []          # (socket, on_value, off_frame)

    # outlines stay roughly constant on screen: thicker further from the camera's orbit
    def mk(self, obj, color, k=0.03, sv=None, mat=None):
        obj.data.materials.append(mat or self.t.material(color, sv))
        if k:
            vs = obj.data.vertices
            if len(vs):
                xs = [v.co.x for v in vs]
                ys = [v.co.y for v in vs]
                c = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
            else:
                c = Vector((0, 0))
            c += Vector(obj.location[:2])
            if obj.parent:
                c += Vector(obj.parent.location[:2])
            d = c.length
            self.t.outline(obj, k * (1 + max(0.0, d - 6) / 17))
        return obj

    def put(self, mb, name, color, k=0.03, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, sv=None, mat=None):
        o = mb.obj(name)
        o.location = loc
        o.rotation_euler = rot
        if parent:
            o.parent = parent
        return self.mk(o, color, k, sv, mat)

    def empty(self, name, loc=(0, 0, 0), rot=(0, 0, 0)):
        e = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(e)
        e.location, e.rotation_euler = loc, rot
        return e

    def glow_mat(self, color, strength, off_frame=None, day_color=None, day_strength=None):
        m = self.t.glow(color, strength)
        em = m.node_tree.nodes["Emission"]
        if off_frame is not None:
            col = em.inputs["Color"]
            st = em.inputs["Strength"]
            col.keyframe_insert("default_value", frame=off_frame - 1)
            st.keyframe_insert("default_value", frame=off_frame - 1)
            col.default_value = srgb(day_color) if day_color else col.default_value
            st.default_value = 0.0 if day_strength is None else day_strength
            from toonreel.toon import _prefs
            _prefs.edit.keyframe_new_interpolation_type = "CONSTANT"
            col.keyframe_insert("default_value", frame=off_frame)
            st.keyframe_insert("default_value", frame=off_frame)
        return m

    # ================================================================ ground & neighbourhood
    def ground(self):
        g = MB().cyl((0, 0, -0.03), 600, 0.04, segs=96, smooth=False).obj("Ground")
        self.mk(g, PAL["grass"], 0)
        # construction lot (dirt) – later covered by sod
        self.put(MB().span(-9, 9, -11.2, 9, -0.01, 0.01), "Lot", PAL["dirt"], 0.0)
        # street, curbs, sidewalks
        y0, y1 = STREET_Y - 3.5, STREET_Y + 3.5
        self.put(MB().span(-200, 200, y0, y1, -0.01, 0.02), "Road", PAL["asphalt"], 0)
        dash = MB()
        for x in range(-60, 61, 4):
            dash.span(x, x + 2, STREET_Y - 0.07, STREET_Y + 0.07, 0.02, 0.03)
        self.put(dash, "RoadDash", "#f3e7b5", 0)
        for side, (ya, yb) in (("N", (y1, y1 + 0.18)), ("S", (y0 - 0.18, y0))):
            self.put(MB().span(-200, 200, ya, yb, 0, 0.14), "Curb" + side, PAL["curb"], 0.012)
        for side, (ya, yb) in (("N", (y1 + 0.18, y1 + 2.0)), ("S", (y0 - 2.0, y0 - 0.18))):
            sw = MB()
            for x in range(-60, 60, 2):
                sw.span(x + 0.02, x + 1.98, ya, yb, 0, 0.1)
            self.put(sw, "Sidewalk" + side, PAL["concrete"], 0.008)

    def neighbor_house(self, name, cx, cy, rotz, w, d, wall_h, color, roof, glow_mats):
        e = self.empty(name, (cx, cy, 0), (0, 0, rotz))
        rise = d / 2 * math.tan(math.radians(33))
        self.put(MB().span(-w / 2 - 0.05, w / 2 + 0.05, -d / 2 - 0.05, d / 2 + 0.05, 0, 0.5),
                 name + "Base", PAL["concrete2"], 0.03, parent=e)
        self.put(MB().span(-w / 2, w / 2, -d / 2, d / 2, 0.5, 0.5 + wall_h), name + "Body", color, 0.04, parent=e)
        siding = MB()
        for z in [0.5 + 0.25 * i for i in range(1, int(wall_h / 0.25))]:
            siding.span(-w / 2 - 0.02, w / 2 + 0.02, -d / 2 - 0.02, d / 2 + 0.02, z, z + 0.012)
        self.put(siding, name + "Lap", color, 0.012, parent=e)
        top = 0.5 + wall_h
        ov = 0.45
        zr = top + rise
        ze = top - ov * math.tan(math.radians(33))
        v = [(-w / 2 - 0.4, -d / 2 - ov, ze), (w / 2 + 0.4, -d / 2 - ov, ze),
             (w / 2 + 0.4, d / 2 + ov, ze), (-w / 2 - 0.4, d / 2 + ov, ze),
             (-w / 2 - 0.4, 0, zr), (w / 2 + 0.4, 0, zr)]
        roofm = MB().poly(v, [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)])
        self.put(roofm, name + "Roof", roof, 0.04, parent=e)
        gab = MB()
        for sx in (-1, 1):
            x = sx * w / 2
            gab.poly([(x, -d / 2, top), (x, d / 2, top), (x, 0, top + rise - 0.05)], [(0, 1, 2)])
        self.put(gab, name + "Gable", color, 0.04, parent=e)
        frames, glass = MB(), MB()
        gm = rnd.choice(glow_mats)
        for side in (-1, 1):
            n = max(2, int(w / 2.6))
            for k in range(n):
                x = -w / 2 + w * (k + 0.5) / n
                if side == -1 and k == n // 2:
                    # front door
                    self.put(MB().span(x - 0.5, x + 0.5, -d / 2 - 0.06, -d / 2 + 0.02, 0.5, 2.6),
                             name + "Door", rnd.choice(["#4f73ad", "#b5534a", "#3f6f5a"]), 0.015, parent=e)
                    continue
                y = side * (d / 2 + 0.03)
                frames.span(x - 0.62, x + 0.62, y - 0.05, y + 0.05, 1.25, 2.75)
                glass.span(x - 0.5, x + 0.5, y - 0.07, y + 0.07, 1.37, 2.63)
            for k in (1,):
                y = (k - 0.5) * d * 0.4
                frames.span(side * (w / 2) - 0.05, side * (w / 2) + 0.05, y - 0.55, y + 0.55, 1.25, 2.75)
                glass.span(side * (w / 2) - 0.07, side * (w / 2) + 0.07, y - 0.43, y + 0.43, 1.37, 2.63)
        self.put(frames, name + "WinF", PAL["trim"], 0.012, parent=e)
        self.put(glass, name + "WinG", PAL["glass"], 0.0, parent=e, mat=gm)
        if rnd.random() < 0.7:
            self.put(MB().span(w / 4 - 0.35, w / 4 + 0.35, 0.6, 1.3, top, zr + 0.8), name + "Chim",
                     PAL["brick"], 0.03, parent=e)

    def neighbourhood(self):
        # warm windows at night; lights go out one house at a time at dawn
        glow_mats = [self.glow_mat("#ffd98a", 1.6, off, "#bcd7ea", 0.95) for off in (104, 112, 121, 130)]
        houses = [(-32, -1, 0, 11, 8, 3.0), (32, 0, 0, 10, 8.5, 2.8), (-13, -32, math.pi, 10, 8, 3.0),
                  (13, -33, math.pi, 12, 8, 2.8), (-14, 31, 0, 11, 8, 3.0), (14, 32, 0, 10, 7.5, 2.9),
                  (-42, -31, math.pi, 10, 8, 2.8), (46, 2, 0, 10, 8, 3.0)]
        for i, (x, y, r, w, d, h) in enumerate(houses):
            self.neighbor_house(f"NH{i}", x, y, r, w, d, h, NEIGHBOR_COLORS[i % len(NEIGHBOR_COLORS)],
                                rnd.choice([PAL["roof"], "#6d7a8c", "#8a6a5a", "#5f6f62"]), glow_mats)
        # privacy fences around the lot (sides + back)
        for nm, p0, p1 in (("FenceL", (-12, -10.5), (-12, 11)), ("FenceR", (12, -10.5), (12, 11)),
                           ("FenceB", (-12, 11), (12, 11))):
            mb = MB()
            a, b = Vector(p0), Vector(p1)
            L = (b - a).length
            dirv = (b - a).normalized()
            n = int(L / 0.17)
            for k in range(n):
                c = a + dirv * (k + 0.5) * L / n
                if abs(dirv.x) > 0.5:
                    mb.span(c.x - 0.075, c.x + 0.075, c.y - 0.02, c.y + 0.02, 0, 1.3)
                else:
                    mb.span(c.x - 0.02, c.x + 0.02, c.y - 0.075, c.y + 0.075, 0, 1.3)
            for k in range(int(L / 2.4) + 1):
                c = a + dirv * min(L, k * 2.4)
                mb.span(c.x - 0.06, c.x + 0.06, c.y - 0.06, c.y + 0.06, 0, 1.42)
            self.put(mb, nm, PAL["fence"], 0.012)
        # street lamps (far side) + power poles with sagging wires
        lamp_glow = self.glow_mat("#fff0b5", 4.0, LIGHTS_OFF, "#e8e4d8", 0.9)
        for i, x in enumerate((-24, -4, 16, 36)):
            y = STREET_Y - 4.6
            mb = MB().cyl((x, y, 2.6), 0.08, 5.2, 10).beam((x, y, 5.1), (x, y + 1.3, 5.3), 0.08, 0.08)
            self.put(mb, f"Lamp{i}", PAL["metal"], 0.015)
            head = MB().span(x - 0.22, x + 0.22, y + 1.05, y + 1.55, 5.1, 5.32)
            self.put(head, f"LampHead{i}", PAL["metal"], 0.012)
            self.put(MB().span(x - 0.17, x + 0.17, y + 1.1, y + 1.5, 5.06, 5.1), f"LampBulb{i}", "", 0.0,
                     mat=lamp_glow)
            L = bpy.data.lights.new(f"StreetLight{i}", "POINT")
            L.energy = 900
            L.color = srgb("#ffe2a6")[:3]
            L.shadow_soft_size = 0.2
            lo = bpy.data.objects.new(f"StreetLight{i}", L)
            bpy.context.scene.collection.objects.link(lo)
            lo.location = (x, y + 1.3, 4.9)
            key(L, "energy", 0, 900, "CONSTANT")
            key(L, "energy", LIGHTS_OFF, 0, "CONSTANT")
        poles = [(-34, STREET_Y - 5.4), (-8, STREET_Y - 5.4), (18, STREET_Y - 5.4), (44, STREET_Y - 5.4)]
        for i, (x, y) in enumerate(poles):
            mb = MB().cyl((x, y, 4.75), 0.13, 9.5, 10).span(x - 0.06, x + 0.06, y - 1.1, y + 1.1, 8.6, 8.75)
            self.put(mb, f"Pole{i}", PAL["wood"], 0.02)
        wires = MB()
        for (xa, ya), (xb, yb) in zip(poles, poles[1:]):
            for dy in (-0.9, 0, 0.9):
                pts = [Vector((xa + (xb - xa) * k / 8, ya + dy, 8.8 - 0.6 * math.sin(math.pi * k / 8)))
                       for k in range(9)]
                for p, q in zip(pts, pts[1:]):
                    wires.beam(p, q, 0.025, 0.025)
        self.put(wires, "Wires", "#2c2c33", 0.0)
        # trees: yard + street trees + distant treeline
        spots = [(-24, 12, 9, "d"), (24, 13, 8, "p"), (-4, 26, 10, "p"), (5, 27, 9, "d"),
                 (-25, -11, 8, "d"), (26, -10, 7, "p"), (-26, 20, 9, "p"), (26, 22, 8, "d"),
                 (0, -29, 8, "d"), (24, -27, 7, "p"), (-24, -26, 9, "d"), (-38, 12, 10, "d"),
                 (38, 14, 9, "p"), (-20, 30, 8, "d")]
        for i, (x, y, h, kind) in enumerate(spots):
            self.tree(f"Tree{i}", x, y, h, kind)
        for i in range(46):
            a = i / 46 * math.tau + rnd.uniform(-0.05, 0.05)
            r = rnd.uniform(60, 85)
            self.tree(f"Far{i}", math.cos(a) * r, math.sin(a) * r, rnd.uniform(9, 14), rnd.choice("dpd"))
        # rolling hills
        for i in range(14):
            a = i / 14 * math.tau + rnd.uniform(-0.1, 0.1)
            r = rnd.uniform(230, 300)
            h = MB().sphere((0, 0, 0), 1, scale=(rnd.uniform(70, 110), rnd.uniform(50, 80), rnd.uniform(22, 38)),
                            segs=24, rings=12)
            self.put(h, f"Hill{i}", rnd.choice([PAL["hill"], PAL["hill2"]]), 0.03,
                     loc=(math.cos(a) * r, math.sin(a) * r, -6), rot=(0, 0, a), sv=0.82)
        # clouds
        for i in range(9):
            a = i / 9 * math.tau + rnd.uniform(-0.3, 0.3)
            r = rnd.uniform(160, 240)
            mb = MB()
            for k in range(rnd.randint(4, 6)):
                mb.sphere((rnd.uniform(-14, 14), rnd.uniform(-4, 4), rnd.uniform(0, 5)), rnd.uniform(6, 10),
                          scale=(1, 0.7, 0.75), segs=14, rings=8)
            self.put(mb, f"Cloud{i}", PAL["cloud"], 0.04, loc=(math.cos(a) * r, math.sin(a) * r, rnd.uniform(38, 70)),
                     rot=(0, 0, a + math.pi / 2), sv=0.86)

    def tree(self, name, x, y, h, kind):
        trunk = MB().cyl((x, y, h * 0.2), h * 0.035, h * 0.4, 10)
        self.put(trunk, name + "T", PAL["trunk"], 0.03)
        crown = MB()
        if kind == "p":
            for k in range(3):
                z = h * (0.25 + 0.22 * k)
                r = h * (0.3 - 0.07 * k)
                crown.cyl((x, y, z + h * 0.15), r, h * 0.33, 14, r2=0.02, smooth=False)
            col = PAL["pine"]
        else:
            for k in range(rnd.randint(3, 5)):
                crown.sphere((x + rnd.uniform(-0.18, 0.18) * h, y + rnd.uniform(-0.18, 0.18) * h,
                              h * rnd.uniform(0.55, 0.75)), h * rnd.uniform(0.2, 0.28), segs=14, rings=9)
            col = rnd.choice([PAL["leaf"], PAL["leaf2"]])
        self.put(crown, name + "C", col, 0.035)

    # ================================================================ sky, stars, moon
    def sky(self):
        scene = bpy.context.scene
        world = bpy.data.worlds.new("Sky")
        scene.world = world
        nt = world.node_tree
        nt.nodes.clear()
        skyn = nt.nodes.new("ShaderNodeBackground")
        amb = nt.nodes.new("ShaderNodeBackground")
        amb.inputs["Color"].default_value = (0.02, 0.02, 0.03, 1)
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(amb.outputs[0], mix.inputs[1])
        nt.links.new(skyn.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])

        sun = bpy.data.lights.new("Sun", "SUN")
        sun.angle = math.radians(1.5)
        so = bpy.data.objects.new("Sun", sun)
        scene.collection.objects.link(so)
        moon = bpy.data.lights.new("MoonLight", "SUN")
        moon.color = srgb("#b9c8ff")[:3]
        mo = bpy.data.objects.new("MoonLight", moon)
        scene.collection.objects.link(mo)
        mo.rotation_euler = (math.radians(40), 0, math.radians(200))
        az = math.radians(-50)
        for f, skyc, tint, elev, strength, sunc in SKY:
            skyn.inputs["Color"].default_value = srgb(skyc)
            skyn.inputs["Color"].keyframe_insert("default_value", frame=f)
            self.t.tint.default_value = srgb(tint)
            self.t.tint.keyframe_insert("default_value", frame=f)
            key(so, "rotation_euler", f, (math.radians(90 - max(elev, 1.0)), 0, az))
            key(sun, "energy", f, strength)
            key(sun, "color", f, srgb(sunc)[:3])
            key(moon, "energy", f, 0.8 if f < 110 else 0.0)

        # stars: one mesh of tiny quads on a dome, fading out at dawn
        star_glow = self.t.glow("#ffffff", 2.0)
        st = star_glow.node_tree.nodes["Emission"].inputs["Strength"]
        for f, v in ((0, 2.0), (90, 2.0), (125, 0.0)):
            st.default_value = v
            st.keyframe_insert("default_value", frame=f)
        mb = MB()
        for _ in range(260):
            a = rnd.uniform(0, math.tau)
            el = math.radians(rnd.uniform(6, 50))
            r = 420
            c = Vector((math.cos(a) * math.cos(el) * r, math.sin(a) * math.cos(el) * r, math.sin(el) * r))
            s = rnd.uniform(0.6, 1.4)
            mb.box(c, (s, s, s), rot=(rnd.random(), rnd.random(), rnd.random()))
        so_ = self.put(mb, "Stars", "", 0.0, mat=star_glow)
        key(so_, "scale", 126, (1, 1, 1), "CONSTANT")
        key(so_, "scale", 127, (0.001,) * 3, "CONSTANT")
        # moon disc
        a, el, r = math.radians(70), math.radians(17), 400
        moon_mat = self.glow_mat("#fbf6dd", 1.2)
        msk = moon_mat.node_tree.nodes["Emission"].inputs["Strength"]
        for f, v in ((0, 1.2), (95, 1.2), (125, 0.0)):
            msk.default_value = v
            msk.keyframe_insert("default_value", frame=f)
        c = (math.cos(a) * math.cos(el) * r, math.sin(a) * math.cos(el) * r, math.sin(el) * r)
        mo_ = self.put(MB().sphere((0, 0, 0), 9, segs=24, rings=12), "Moon", "", 0.0, loc=c, mat=moon_mat)
        key(mo_, "scale", 126, (1, 1, 1), "CONSTANT")
        key(mo_, "scale", 127, (0.001,) * 3, "CONSTANT")

    # ================================================================ construction site gear
    def site(self):
        gear = []
        # stakes + string marking the footprint
        for i, (x, y) in enumerate([(-W / 2 - 0.4, -D / 2 - 0.4), (W / 2 + 0.4, -D / 2 - 0.4),
                                    (W / 2 + 0.4, D / 2 + 0.4), (-W / 2 - 0.4, D / 2 + 0.4)]):
            s = self.put(MB().span(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0, 0.6), f"Stake{i}", PAL["lumber"], 0.01)
            pop(s, 2 + i)
            gear.append(s)
        # floodlight towers for the night shift
        flood = self.glow_mat("#fff1b8", 3.0, LIGHTS_OFF, "#d9d4c4", 0.8)
        for i, (x, y, yaw) in enumerate([(-8.6, -8.4, math.radians(45)), (8.8, 7.5, math.radians(-135))]):
            tower = MB().cyl((x, y, 2.7), 0.07, 5.4, 10)
            for dx in (-0.45, 0.45):
                tower.beam((x, y, 0.05), (x + dx, y + 0.45, 0.05), 0.06, 0.06)
                tower.beam((x, y, 0.05), (x + dx, y - 0.45, 0.05), 0.06, 0.06)
            tower.span(x - 0.7, x + 0.7, y - 0.05, y + 0.05, 5.35, 5.45)
            to = self.put(tower, f"Tower{i}", PAL["metal"], 0.015)
            heads = MB()
            for dx in (-0.45, 0.45):
                heads.box((x + dx * math.cos(yaw), y + dx * math.sin(yaw), 5.6), (0.5, 0.25, 0.35), rot=(0, 0, yaw))
            ho = self.put(heads, f"TowerHeads{i}", PAL["metal"], 0.012)
            bulbs = MB()
            fwd = Vector((-math.sin(yaw), math.cos(yaw), 0))
            for dx in (-0.45, 0.45):
                c = Vector((x + dx * math.cos(yaw), y + dx * math.sin(yaw), 5.6)) + fwd * 0.13
                bulbs.box(c, (0.4, 0.03, 0.26), rot=(0, 0, yaw))
            bo = self.put(bulbs, f"TowerBulbs{i}", "", 0.0, mat=flood)
            L = bpy.data.lights.new(f"Flood{i}", "SPOT")
            L.energy = 20000
            L.spot_size = math.radians(80)
            L.color = srgb("#ffe7b0")[:3]
            L.shadow_soft_size = 0.15
            lo = bpy.data.objects.new(f"Flood{i}", L)
            bpy.context.scene.collection.objects.link(lo)
            lo.location = (x, y, 5.6)
            tgt = Vector((0, 0, 1.0)) - Vector((x, y, 5.6))
            lo.rotation_euler = tgt.to_track_quat("-Z", "Y").to_euler()
            key(L, "energy", 0, 20000, "CONSTANT")
            key(L, "energy", LIGHTS_OFF, 0, "CONSTANT")
            gear += [to, ho, bo]
        # cement mixer
        mx = MB().cyl((0, 0, 0.95), 0.5, 0.9, 18, rot=(math.radians(60), 0, 0), r2=0.28)
        mo = self.put(mx, "MixerDrum", PAL["mixer"], 0.02, loc=(6.8, -8.8, 0))
        mf = MB().beam((-0.5, -0.4, 0.3), (0.5, 0.6, 0.6), 0.08, 0.08).beam((0.3, -0.5, 0), (0.3, -0.5, 0.9), 0.07, 0.07)
        mf.cyl((-0.45, -0.2, 0.25), 0.25, 0.12, 14, rot=(0, math.radians(90), 0))
        mf.cyl((0.55, -0.2, 0.25), 0.25, 0.12, 14, rot=(0, math.radians(90), 0))
        mfo = self.put(mf, "MixerFrame", PAL["metal"], 0.015, loc=(6.8, -8.8, 0))
        pop(mo, 6)
        pop(mfo, 6, sound=False)
        gear += [mo, mfo]
        # wheelbarrow
        wb = MB()
        wb.poly([(-0.45, -0.3, 0.45), (0.45, -0.3, 0.45), (0.45, 0.3, 0.45), (-0.45, 0.3, 0.45),
                 (-0.3, -0.2, 0.15), (0.25, -0.2, 0.15), (0.25, 0.2, 0.15), (-0.3, 0.2, 0.15)],
                [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
        wbo = self.put(wb, "Barrow", "#3e8fb0", 0.015, loc=(-6.5, -7.8, 0), rot=(0, 0, 0.6))
        wbf = MB().beam((-0.3, 0.25, 0.2), (-1.3, 0.3, 0.55), 0.05, 0.05).beam((-0.3, -0.25, 0.2), (-1.3, -0.3, 0.55),
                                                                                0.05, 0.05)
        wbf.cyl((0.5, 0, 0.18), 0.18, 0.1, 14, rot=(math.radians(90), 0, 0))
        wbfo = self.put(wbf, "BarrowFrame", PAL["metal"], 0.012, loc=(-6.5, -7.8, 0), rot=(0, 0, 0.6))
        gear += [wbo, wbfo]
        # dumpster, portable toilet, lumber stacks, cones
        dm = MB().poly([(-1.6, -0.9, 0.15), (1.6, -0.9, 0.15), (1.6, 0.9, 0.15), (-1.6, 0.9, 0.15),
                        (-1.9, -1.0, 1.4), (1.9, -1.0, 1.4), (1.9, 1.0, 1.4), (-1.9, 1.0, 1.4)],
                       [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        dmo = self.put(dm, "Dumpster", PAL["dumpster"], 0.025, loc=(6.0, 8.0, 0), rot=(0, 0, 0.1))
        junk = MB()
        for k in range(7):
            junk.box((rnd.uniform(-1.3, 1.3), rnd.uniform(-0.6, 0.6), 1.2 + rnd.uniform(0, 0.25)),
                     (rnd.uniform(0.6, 1.6), 0.12, 0.08), rot=(rnd.uniform(-0.3, 0.3), 0, rnd.uniform(0, 3)))
        jo = self.put(junk, "DumpsterJunk", PAL["lumber"], 0.012, loc=(6.0, 8.0, 0), rot=(0, 0, 0.1))
        pop(dmo, 10)
        pop(jo, 150, sound=False)
        tl = MB().span(-0.6, 0.6, -0.6, 0.6, 0, 2.2).span(-0.68, 0.68, -0.68, 0.68, 2.2, 2.32)
        tlo = self.put(tl, "Toilet", PAL["toilet"], 0.02, loc=(-7.6, 8.2, 0), rot=(0, 0, -0.3))
        td = MB().span(-0.45, 0.45, -0.64, -0.6, 0.1, 2.0).span(0.3, 0.38, -0.7, -0.64, 1.0, 1.1)
        tdo = self.put(td, "ToiletDoor", "#3a78ad", 0.012, loc=(-7.6, 8.2, 0), rot=(0, 0, -0.3))
        pop(tlo, 12)
        pop(tdo, 12, sound=False)
        gear += [dmo, jo, tlo, tdo]
        stacks = []
        for i, (x, y, rz) in enumerate([(-7.8, -4.0, 1.57), (7.6, -2.5, 1.57)]):
            mb = MB()
            for layer in range(6):
                for k in range(5):
                    mb.box((0, (k - 2) * 0.16, 0.1 + layer * 0.1 + 0.05), (3.6, 0.14, 0.09))
                mb.span(-1.5, -1.4, -0.45, 0.45, 0, 0.1).span(1.4, 1.5, -0.45, 0.45, 0, 0.1)
            so = self.put(mb, f"Lumber{i}", PAL["lumber"], 0.01, loc=(x, y, 0), rot=(0, 0, rz))
            pop(so, 4 + i * 2)
            for f, s in ((0, 1.0), (120, 0.6), (200, 0.25)):
                key(so, "scale", max(f, 12), (1, 1, s), "LINEAR")
            stacks.append(so)
        gear += stacks
        for i, x in enumerate((-4, -1, 2, 5)):
            c = MB().cyl((0, 0, 0.35), 0.2, 0.7, 12, r2=0.03).span(-0.25, 0.25, -0.25, 0.25, 0, 0.04)
            co = self.put(c, f"Cone{i}", PAL["cone"], 0.01, loc=(x, -12.6, 0))
            gear.append(co)
        # scaffolding along the left wall for the roof work
        sc, planks = MB(), MB()
        x0, x1 = -W / 2 - 1.3, -W / 2 - 0.45
        for y in (-3.0, -1.0, 1.0, 3.0):
            for x in (x0, x1):
                sc.cyl((x, y, 2.2), 0.035, 4.4, 8)
        for z in (1.9, 3.7):
            for x in (x0, x1):
                sc.beam((x, -3.0, z), (x, 3.0, z), 0.05, 0.05)
            for y in (-3.0, -1.0, 1.0, 3.0):
                sc.beam((x0, y, z), (x1, y, z), 0.05, 0.05)
            for k in range(3):
                planks.span(x0 + 0.05 + k * 0.28, x0 + 0.3 + k * 0.28, -3.1, 3.1, z + 0.03, z + 0.08)
        for y0, y1 in ((-3.0, -1.0), (1.0, 3.0)):
            sc.beam((x0, y0, 0.1), (x0, y1, 1.9), 0.04, 0.04)
        sco = self.put(sc, "Scaffold", PAL["steel"], 0.01)
        plo = self.put(planks, "ScaffoldPlanks", PAL["wood"], 0.01)
        pop(sco, 104)
        pop(plo, 108, sound=False)
        gear += [sco, plo]
        for o in gear:
            vanish(o, 246 + rnd.randint(0, 8))
        self.truck()

    def truck(self):
        e = self.empty("Truck", (7.9, -6.0, 0), (0, 0, 0))
        body, glass, tires, lights = MB(), MB(), MB(), MB()
        # body faces -y (front toward the street)
        body.span(-0.95, 0.95, -2.7, -1.2, 0.55, 1.25)          # hood
        body.span(-0.95, 0.95, -1.2, 0.4, 0.55, 2.0)            # cab
        body.span(-0.95, 0.95, 0.4, 2.7, 0.55, 1.15)            # bed floor/sides
        body.span(-0.95, -0.85, 0.4, 2.7, 1.15, 1.45).span(0.85, 0.95, 0.4, 2.7, 1.15, 1.45)
        body.span(-0.95, 0.95, 2.6, 2.7, 1.15, 1.45)
        glass.span(-0.85, 0.85, -1.25, -1.15, 1.3, 1.9)
        glass.span(-0.97, -0.93, -1.05, 0.25, 1.3, 1.9).span(0.93, 0.97, -1.05, 0.25, 1.3, 1.9)
        for x in (-0.9, 0.9):
            for y in (-1.8, 1.7):
                tires.cyl((x, y, 0.42), 0.42, 0.3, 16, rot=(0, math.radians(90), 0))
        lights.span(-0.85, -0.55, -2.73, -2.69, 0.95, 1.1).span(0.55, 0.85, -2.73, -2.69, 0.95, 1.1)
        bumper = MB().span(-1.0, 1.0, -2.85, -2.7, 0.45, 0.65).span(-1.0, 1.0, 2.7, 2.85, 0.45, 0.65)
        self.put(body, "TruckBody", PAL["truck"], 0.025, parent=e)
        self.put(glass, "TruckGlass", PAL["glass"], 0.012, parent=e, sv=0.85)
        self.put(tires, "TruckTires", PAL["tire"], 0.015, parent=e)
        self.put(lights, "TruckLights", "#fff6d8", 0.0, parent=e)
        self.put(bumper, "TruckBumper", PAL["steel"], 0.012, parent=e)
        load = MB()
        for k in range(4):
            load.box((0, 1.5, 1.25 + k * 0.1), (1.5, 2.2, 0.08))
        lo = self.put(load, "TruckLoad", PAL["lumber"], 0.01, parent=e)
        vanish(lo, 70)
        # drive off at the end
        EVENTS.append((250, "truck", "Truck"))
        path = [(250, (7.9, -6.0, 0), 0), (262, (7.9, -14.2, 0), 0), (270, (5.0, STREET_Y - 1.7, 0), -1.5708),
                (298, (-38.0, STREET_Y - 1.7, 0), -1.5708)]
        for f, loc, rz in path:
            key(e, "location", f, loc)
            key(e, "rotation_euler", f, (0, 0, rz))

    # ================================================================ the house
    def walls_spec(self):
        # each wall: start corner, direction, length; openings (u centre, width, z0, z1, kind)
        return {
            "front": dict(p0=(-W / 2, -D / 2), dir=(1, 0), L=W, open=[
                (1.4, 1.2, 0.8, 2.2, "win"), (3.5, 1.0, 0.0, 2.2, "door"),
                (6.6, 1.8, 0.8, 2.2, "win"), (8.7, 1.2, 0.8, 2.2, "win")]),
            "right": dict(p0=(W / 2, -D / 2), dir=(0, 1), L=D, open=[
                (2.2, 1.0, 0.8, 2.2, "win"), (5.3, 1.0, 0.8, 2.2, "win")]),
            "back": dict(p0=(W / 2, D / 2), dir=(-1, 0), L=W, open=[
                (2.0, 1.2, 0.8, 2.2, "win"), (5.0, 0.9, 0.0, 2.2, "door"), (7.8, 1.2, 0.8, 2.2, "win")]),
            "left": dict(p0=(-W / 2, D / 2), dir=(0, -1), L=D, open=[(3.75, 1.2, 0.8, 2.2, "win")]),
        }

    @staticmethod
    def segments(L, openings, za, zb, ext=0.0):
        """Wall-length intervals for a horizontal band, minus openings that cover it."""
        cuts = sorted((u - w / 2, u + w / 2) for u, w, z0, z1, _ in openings if z0 < zb - 1e-6 and z1 > za + 1e-6)
        out, cur = [], -ext
        for a, b in cuts:
            if a > cur + 0.01:
                out.append((cur, a))
            cur = max(cur, b)
        if L + ext > cur + 0.01:
            out.append((cur, L + ext))
        return out

    def wall_world(self, w, u, z):
        p0, d = Vector((*w["p0"], 0)), Vector((*w["dir"], 0))
        return p0 + d * u + Vector((0, 0, FLOOR + z))

    def foundation(self):
        c = self.crew
        conc, conc2 = PAL["concrete"], PAL["concrete2"]
        # footings then stem walls
        feet = [MB().span(-W / 2 - 0.25, W / 2 + 0.25, -D / 2 - 0.25, -D / 2 + 0.25, -0.02, 0.12),
                MB().span(W / 2 - 0.25, W / 2 + 0.25, -D / 2 - 0.25, D / 2 + 0.25, -0.02, 0.12),
                MB().span(-W / 2 - 0.25, W / 2 + 0.25, D / 2 - 0.25, D / 2 + 0.25, -0.02, 0.12),
                MB().span(-W / 2 - 0.25, -W / 2 + 0.25, -D / 2 - 0.25, D / 2 + 0.25, -0.02, 0.12)]
        for i, mb in enumerate(feet):
            o = self.put(mb, f"Footing{i}", conc2, 0.02)
            pop(o, 9 + i * 2, axis="z")
        pts = [(0, -D / 2), (W / 2, 0), (0, D / 2), (-W / 2, 0)]
        stems = [(-W / 2, W / 2, -D / 2, -D / 2 + 0.2), (W / 2 - 0.2, W / 2, -D / 2, D / 2),
                 (-W / 2, W / 2, D / 2 - 0.2, D / 2), (-W / 2, -W / 2 + 0.2, -D / 2, D / 2)]
        for i, (x0, x1, y0, y1) in enumerate(stems):
            mb = MB().span(x0, x1, y0, y1, 0.12, 0.33)
            o = self.put(mb, f"Stem{i}", conc, 0.025)
            pop(o, 17 + i * 3, axis="z")
            c.at(17 + i * 3, (*pts[i], 0))
        # porch piers
        piers = MB()
        for x in (-3.7, -1.5, 0.7):
            for y in (-D / 2 - 2.3, -D / 2 - 1.2):
                piers.span(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0, 0.33)
        po = self.put(piers, "Piers", conc, 0.015)
        pop(po, 26, axis="z")
        sill = MB().span(-W / 2, W / 2, -D / 2, -D / 2 + 0.14, 0.33, 0.37).span(-W / 2, W / 2, D / 2 - 0.14, D / 2, 0.33, 0.37)
        sill.span(-W / 2, -W / 2 + 0.14, -D / 2, D / 2, 0.33, 0.37).span(W / 2 - 0.14, W / 2, -D / 2, D / 2, 0.33, 0.37)
        so = self.put(sill, "Sill", PAL["lumber"], 0.012)
        pop(so, 30, axis="z")
        # floor joists in 3 batches
        xs = [-W / 2 + 0.05 + k * 0.5 for k in range(int(W / 0.5) + 1)]
        for b in range(3):
            mb = MB()
            for x in xs[b::3]:
                mb.span(x - 0.025, x + 0.025, -D / 2 + 0.05, D / 2 - 0.05, 0.37, 0.58)
            mb.span(-W / 2, W / 2, -D / 2, -D / 2 + 0.05, 0.37, 0.58) if b == 0 else None
            mb.span(-W / 2, W / 2, D / 2 - 0.05, D / 2, 0.37, 0.58) if b == 0 else None
            o = self.put(mb, f"Joists{b}", PAL["lumber"], 0.012)
            pop(o, 33 + b * 3, axis="z")
            c.at(33 + b * 3, (rnd.uniform(-3, 3), -D / 2 - 0.2, 0))
        # subfloor panels row by row (staggered sheets)
        rows = int(math.ceil(D / 1.22))
        for r in range(rows):
            mb = MB()
            y0 = -D / 2 + r * 1.22
            y1 = min(D / 2, y0 + 1.22)
            off = 1.22 if r % 2 else 0
            x = -W / 2 - off
            while x < W / 2:
                mb.span(max(-W / 2, x) + 0.01, min(W / 2, x + 2.44) - 0.01, y0 + 0.01, y1 - 0.01, 0.58, FLOOR)
                x += 2.44
            o = self.put(mb, f"Subfloor{r}", PAL["osb"], 0.012)
            pop(o, 43 + r * 2)
            c.at(43 + r * 2, (rnd.uniform(-4, 4), (y0 + y1) / 2, FLOOR))

    def framing(self):
        c = self.crew
        self.wall_empties = {}
        starts = {"front": 56, "right": 69, "back": 82, "left": 95}
        for name, w in self.walls_spec().items():
            yaw = math.atan2(w["dir"][1], w["dir"][0])
            e = self.empty("Wall_" + name, (*w["p0"], FLOOR), (0, 0, yaw))
            self.wall_empties[name] = e
            L, ops = w["L"], w["open"]
            mb = MB()
            # plates (bottom plate is cut at doors)
            for a, b in self.segments(L, [o for o in ops if o[4] == "door"], 0, 0.05):
                mb.span(a, b, 0, T, 0, 0.05)
            mb.span(0, L, 0, T, WALL_H - 0.1, WALL_H - 0.05).span(0, L, 0, T, WALL_H - 0.05, WALL_H)
            # studs at 0.6 m centres, skipping openings
            us = [0.03] + [k * 0.6 for k in range(1, int(L / 0.6) + 1) if k * 0.6 < L - 0.1] + [L - 0.03]
            for u in us:
                if any(abs(u - uc) < wd / 2 + 0.1 for uc, wd, *_ in ops):
                    continue
                mb.span(u - 0.025, u + 0.025, 0, T, 0.05, WALL_H - 0.1)
            for uc, wd, z0, z1, kind in ops:
                for s in (-1, 1):
                    ku = uc + s * (wd / 2 + 0.075)
                    mb.span(ku - 0.025, ku + 0.025, 0, T, 0.05, WALL_H - 0.1)           # king
                    ju = uc + s * (wd / 2 + 0.025)
                    mb.span(ju - 0.025, ju + 0.025, 0, T, 0.05, z1)                     # jack
                mb.span(uc - wd / 2 - 0.05, uc + wd / 2 + 0.05, 0, T, z1, z1 + 0.24)   # header
                k = uc - wd / 2 + 0.3
                while k < uc + wd / 2:
                    mb.span(k - 0.02, k + 0.02, 0, T, z1 + 0.24, WALL_H - 0.1)         # cripples
                    if kind == "win":
                        mb.span(k - 0.02, k + 0.02, 0, T, 0.05, z0 - 0.05)
                    k += 0.4
                if kind == "win":
                    mb.span(uc - wd / 2, uc + wd / 2, 0, T, z0 - 0.05, z0)             # rough sill
            o = self.put(mb, f"Frame_{name}", PAL["lumber"], 0.012, parent=e)
            # build flat on the deck, then tilt up
            f = starts[name]
            o.location = (0, 0, T)
            o.rotation_euler = (math.radians(-90), 0, 0)
            pop(o, f, dur=5)
            key(o, "rotation_euler", f + 5, (math.radians(-90), 0, 0))
            key(o, "location", f + 5, (0, 0, T))
            key(o, "rotation_euler", f + 11, (math.radians(4), 0, 0))
            key(o, "location", f + 11, (0, 0, 0))
            key(o, "rotation_euler", f + 13, (0, 0, 0))
            EVENTS.append((f + 11, "raise", name))
            for k in range(3):
                c.at(f + k * 3, self.wall_world(w, L * (0.25 + 0.25 * k), 0) + Vector((0, 0, 0)), who=k,
                     z=FLOOR)
        # interior partitions (simple stud walls)
        for i, (p0, p1, f) in enumerate([((0.6, -D / 2 + T), (0.6, D / 2 - T), 106),
                                         ((0.6, 0.6), (W / 2 - T, 0.6), 110)]):
            a, b = Vector((*p0, 0)), Vector((*p1, 0))
            L = (b - a).length
            yaw = math.atan2(b.y - a.y, b.x - a.x)
            e = self.empty(f"Partition{i}", (a.x, a.y, FLOOR), (0, 0, yaw))
            mb = MB().span(0, L, -T / 2, T / 2, 0, 0.05).span(0, L, -T / 2, T / 2, WALL_H - 0.1, WALL_H)
            door_u = L * 0.35
            k = 0.3
            while k < L:
                if abs(k - door_u) > 0.55:
                    mb.span(k - 0.025, k + 0.025, -T / 2, T / 2, 0.05, WALL_H - 0.1)
                k += 0.6
            mb.span(door_u - 0.5, door_u + 0.5, -T / 2, T / 2, 2.1, 2.3)
            o = self.put(mb, f"PartitionF{i}", PAL["lumber"], 0.01, parent=e)
            pop(o, f)

    def roof_framing(self):
        c = self.crew
        xs = [-W / 2 + 0.04 + k * 0.6 for k in range(int((W - 0.08) / 0.6) + 1)] + [W / 2 - 0.04]
        tan = math.tan(PITCH)

        def line(y):  # roof plane height above y
            return TOP + (D / 2 - abs(y)) * tan

        for i, x in enumerate(xs):
            mb = MB()
            dz = 0.07 / math.cos(PITCH)
            ye = D / 2 + OH
            for s in (-1, 1):
                mb.beam((0, s * ye, TOP - OH * tan - dz), (0, 0, RIDGE - dz), 0.05, 0.14)
            mb.beam((0, -D / 2, TOP + 0.07), (0, D / 2, TOP + 0.07), 0.05, 0.14)
            mb.beam((0, 0, TOP + 0.14), (0, 0, RIDGE - 0.15), 0.05, 0.1)
            for s in (-1, 1):
                yb = s * D / 6
                mb.beam((0, yb, TOP + 0.14), (0, s * D / 4, line(D / 4) - 0.16), 0.05, 0.09)
                mb.beam((0, yb, TOP + 0.14), (0, s * 0.15, RIDGE - 0.35), 0.05, 0.09)
            if i in (0, len(xs) - 1):          # gable ends get vertical studs
                y = -D / 2 + 0.4
                while y < D / 2 - 0.3:
                    if abs(y) > 0.12:
                        mb.span(-0.025, 0.025, y - 0.025, y + 0.025, TOP + 0.14, line(y) - 0.14)
                    y += 0.4
            o = self.put(mb, f"Truss{i:02d}", PAL["lumber"], 0.01, loc=(x, 0, 0))
            f = 116 + i * 2
            drop(o, f, height=3.5, dur=6)
            c.at(f + 4, (x, rnd.choice([-1, 1]) * (D / 2 - 0.2), TOP + 0.5))
        # ridge board + sub-fascia
        rb = MB().span(-W / 2 - OH, W / 2 + OH, -0.025, 0.025, RIDGE - 0.3, RIDGE - 0.05)
        ro = self.put(rb, "RidgeBoard", PAL["lumber"], 0.01)
        pop(ro, 152)

    def slopes(self):
        """Empties for the two roof planes: local x along ridge, y up-slope, z out of the roof."""
        tan = math.tan(PITCH)
        front = self.empty("SlopeFront", (0, -(D / 2 + OH), TOP - OH * tan), (PITCH, 0, 0))
        back = self.empty("SlopeBack", (0, D / 2 + OH, TOP - OH * tan), (PITCH, 0, math.pi))
        return front, back

    def sheathing(self):
        c = self.crew
        f0 = 150
        for wi, (name, w) in enumerate(self.walls_spec().items()):
            e = self.wall_empties[name]
            L, ops = w["L"], w["open"]
            bands = sorted({0.0, 1.22, 2.44, WALL_H} | {o[2] for o in ops} | {o[3] for o in ops})
            mb = MB()
            for za, zb in zip(bands, bands[1:]):
                for a, b in self.segments(L, ops, za, zb, ext=0.0):
                    x = a
                    while x < b - 0.01:
                        x2 = min(b, (math.floor(x / 2.44) + 1) * 2.44)
                        mb.span(x + 0.004, x2 - 0.004, -0.02, 0, za + 0.004, zb - 0.004)
                        x = x2
            if name in ("left", "right"):     # gable triangle sheathing in bands
                z = WALL_H
                while z < WALL_H + RISE - 0.2:
                    z2 = min(WALL_H + RISE, z + 1.22)
                    hw = (D / 2) * (1 - (z2 - WALL_H) / RISE)
                    if hw > 0.1:
                        mb.span(D / 2 - hw, D / 2 + hw, -0.02, 0, z + 0.004, z2 - 0.004)
                    z = z2
            o = self.put(mb, f"WallSheath_{name}", PAL["osb"], 0.01, parent=e)
            pop(o, f0 + wi * 4, axis="z")
            c.at(f0 + wi * 4, self.wall_world(w, L / 2, 0.8))
        front, back = self.slopes()
        self.slope_empties = (front, back)
        rows = int(math.ceil(SLOPE_LEN / 1.22))
        for si, e in enumerate((front, back)):
            for r in range(rows):
                mb = MB()
                y0 = r * 1.22
                y1 = min(SLOPE_LEN, y0 + 1.22)
                x = -(W / 2 + OH) - (1.22 if r % 2 else 0)
                while x < W / 2 + OH:
                    mb.span(max(-(W / 2 + OH), x) + 0.005, min(W / 2 + OH, x + 2.44) - 0.005, y0 + 0.005, y1 - 0.005,
                            0, 0.02)
                    x += 2.44
                o = self.put(mb, f"RoofSheath{si}{r}", PAL["osb"], 0.012, parent=e)
                f = 164 + r * 3 + si
                pop(o, f)
                c.at(f, (rnd.uniform(-4, 4), (-1 if si == 0 else 1) * 1.5, TOP + 0.8))

    def chimney(self):
        cx, cy = 2.6, 1.9
        base = TOP - 0.3
        top = RIDGE + 0.9
        n = int((top - base) / 0.18)
        chunks = 5
        per = int(math.ceil(n / chunks))
        for ch in range(chunks):
            mb = MB()
            for k in range(ch * per, min(n, (ch + 1) * per)):
                z = base + k * 0.18
                o = 0.012 if k % 2 else -0.012
                mb.span(cx - 0.42 + o, cx + 0.42 + o, cy - 0.32 - o, cy + 0.32 - o, z + 0.005, z + 0.175)
            col = PAL["brick"] if ch % 2 == 0 else PAL["brick2"]
            ob = self.put(mb, f"Chimney{ch}", col, 0.012)
            pop(ob, 176 + ch * 2, axis="z", sound=ch == 0)
        cap = MB().span(cx - 0.5, cx + 0.5, cy - 0.4, cy + 0.4, top, top + 0.1)
        cap.span(cx - 0.12, cx + 0.12, cy - 0.12, cy + 0.12, top + 0.1, top + 0.35)
        pop(self.put(cap, "ChimneyCap", PAL["concrete2"], 0.012), 187)
        self.crew.at(178, (cx, cy, TOP + 1), who=2)

    def shingles(self):
        c = self.crew
        exp = 0.3
        rows = int(math.ceil(SLOPE_LEN / exp))
        for si, e in enumerate(self.slope_empties):
            for r in range(rows):
                mb = MB()
                y0 = r * exp
                y1 = min(SLOPE_LEN + 0.02, y0 + exp + 0.12)
                z0 = 0.02 + r * 0.012
                x = -(W / 2 + OH) - (0.45 if r % 2 else 0)
                while x < W / 2 + OH:
                    a, b = max(-(W / 2 + OH) - 0.03, x), min(W / 2 + OH + 0.03, x + 0.9)
                    if b - a > 0.05:
                        mb.span(a + 0.012, b - 0.012, y0, y1, z0, z0 + 0.03)
                    x += 0.9
                col = PAL["roof"] if r % 3 else PAL["roof2"]
                o = self.put(mb, f"Shingles{si}_{r:02d}", col, 0.01, parent=e)
                f = 188 + r * 2 + si
                pop(o, f, dur=5, sound=(r % 2 == 0))
                if r % 3 == 0:
                    c.at(f, (rnd.uniform(-4, 4), (-1 if si == 0 else 1) * (D / 2 - 0.2), TOP + 0.6))
            # rake + fascia trim, soffit
            trim = MB()
            for sx in (-1, 1):
                trim.span(sx * (W / 2 + OH) - 0.04, sx * (W / 2 + OH) + 0.04, -0.05, SLOPE_LEN + 0.05, -0.2, 0.1)
            trim.span(-(W / 2 + OH) - 0.04, W / 2 + OH + 0.04, -0.06, 0.0, -0.22, 0.06)
            trim.span(-(W / 2 + OH), W / 2 + OH, 0.0, OH / math.cos(PITCH), -0.2, -0.17)
            to = self.put(trim, f"RoofTrim{si}", PAL["trim"], 0.012, parent=e)
            pop(to, 226 + si * 2)
        top_z = 0.02 + rows * 0.012 + 0.03
        ridge_z = RIDGE + top_z / math.cos(PITCH)
        cap = MB().box((0, 0, ridge_z - 0.02), (W + 2 * OH + 0.06, 0.32, 0.14), rot=(math.radians(0), 0, 0))
        pop(self.put(cap, "RidgeCap", PAL["roof2"], 0.015), 224)
        # gutters + downspouts
        g = MB()
        for s in (-1, 1):
            y = s * (D / 2 + OH + 0.1)
            spans = [(-(W / 2 + OH), -4.2), (1.2, W / 2 + OH)] if s < 0 else [(-(W / 2 + OH), W / 2 + OH)]
            for ga, gb in spans:
                g.span(ga, gb, y - 0.08, y + 0.08, Z_EAVE - 0.32, Z_EAVE - 0.18)
            for x in (-(W / 2 - 0.1), W / 2 - 0.1):
                g.span(x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.1, Z_EAVE - 0.25)
                g.beam((x, y, Z_EAVE - 0.28), (x, s * (D / 2 + 0.05), Z_EAVE - 0.6), 0.08, 0.08)
        pop(self.put(g, "Gutters", "#e9e6df", 0.012), 230)

    def siding_and_windows(self):
        c = self.crew
        rows = int(round(WALL_H / 0.2))
        for wi, (name, w) in enumerate(self.walls_spec().items()):
            e = self.wall_empties[name]
            L, ops = w["L"], w["open"]
            for r in range(rows):
                za, zb = r * 0.2, (r + 1) * 0.2
                mb = MB()
                for a, b in self.segments(L, ops, za, zb, ext=0.03):
                    mb.span(a, b, -0.055 + (0.008 if r % 2 else 0), -0.02, za + 0.004, zb)
                o = self.put(mb, f"Siding_{name}_{r:02d}", PAL["siding"], 0.008, parent=e)
                o.location = (0, 0, 0)
                f = 192 + r * 2 + wi
                pop(o, f, dur=5, axis="z", sound=(wi == 0 and r % 2 == 0))
            if name in ("left", "right"):
                r = 0
                z = WALL_H
                while True:
                    z2 = z + 0.2
                    hw = (D / 2) * (1 - (z2 - WALL_H) / RISE) - 0.05
                    if hw < 0.15:
                        break
                    mb = MB().span(D / 2 - hw, D / 2 + hw, -0.055 + (0.008 if r % 2 else 0), -0.02, z + 0.004, z2)
                    o = self.put(mb, f"GableSiding_{name}_{r:02d}", PAL["siding"], 0.008, parent=e)
                    pop(o, 222 + r, dur=4, axis="z", sound=False)
                    z, r = z2, r + 1
                vent = MB().span(D / 2 - 0.35, D / 2 + 0.35, -0.09, -0.05, WALL_H + 1.0, WALL_H + 1.6)
                for k in range(5):
                    vent.span(D / 2 - 0.3, D / 2 + 0.3, -0.12, -0.09, WALL_H + 1.08 + k * 0.1, WALL_H + 1.12 + k * 0.1)
                pop(self.put(vent, f"Vent_{name}", PAL["trim"], 0.008, parent=e), 236)
            c.at(192 + wi * 6, self.wall_world(w, L * rnd.uniform(0.2, 0.8), 0.5))
            # corner boards
            cb = MB().span(-0.06, 0.12, -0.08, -0.02, 0, WALL_H).span(L - 0.12, L + 0.06, -0.08, -0.02, 0, WALL_H)
            cb.span(-0.06, L + 0.06, -0.09, -0.02, -0.12, 0.06)      # skirt board
            pop(self.put(cb, f"Corners_{name}", PAL["trim"], 0.008, parent=e), 228 + wi, axis="z", sound=False)
            # windows & doors
            for k, (uc, wd, z0, z1, kind) in enumerate(ops):
                f = 206 + wi * 7 + k * 2
                h = z1 - z0
                trim = MB()
                trim.span(uc - wd / 2 - 0.1, uc - wd / 2, -0.09, 0.02, z0 - (0 if kind == "door" else 0.02), z1 + 0.1)
                trim.span(uc + wd / 2, uc + wd / 2 + 0.1, -0.09, 0.02, z0 - (0 if kind == "door" else 0.02), z1 + 0.1)
                trim.span(uc - wd / 2 - 0.16, uc + wd / 2 + 0.16, -0.11, 0.02, z1 + 0.1, z1 + 0.22)  # head
                if kind == "win":
                    trim.span(uc - wd / 2 - 0.14, uc + wd / 2 + 0.14, -0.16, 0.02, z0 - 0.08, z0)   # sill
                    trim.span(uc - wd / 2, uc + wd / 2, 0.0, T, z0, z0 + 0.06)
                    trim.span(uc - wd / 2, uc + wd / 2, 0.0, T, z1 - 0.06, z1)
                    trim.span(uc - wd / 2, uc - wd / 2 + 0.06, 0.0, T, z0, z1)
                    trim.span(uc + wd / 2 - 0.06, uc + wd / 2, 0.0, T, z0, z1)
                    # sash split + muntins
                    trim.span(uc - wd / 2, uc + wd / 2, 0.03, 0.07, z0 + h / 2 - 0.03, z0 + h / 2 + 0.03)
                    nm = 2 if wd < 1.5 else 3
                    for m in range(1, nm):
                        uu = uc - wd / 2 + wd * m / nm
                        trim.span(uu - 0.015, uu + 0.015, 0.05, 0.07, z0, z1)
                    for zz in (z0 + h / 4, z0 + 3 * h / 4):
                        trim.span(uc - wd / 2, uc + wd / 2, 0.05, 0.07, zz - 0.015, zz + 0.015)
                    gl = MB().span(uc - wd / 2 + 0.06, uc + wd / 2 - 0.06, 0.07, 0.09, z0 + 0.06, z1 - 0.06)
                    go = self.put(gl, f"Glass_{name}{k}", PAL["glass"], 0.0, parent=e, sv=0.85)
                    pop(go, f + 1, sound=False)
                    if name in ("front", "back"):     # louvred shutters
                        sh = MB()
                        for s in (-1, 1):
                            u0 = uc + s * (wd / 2 + 0.12)
                            u1 = u0 + s * min(0.55, wd * 0.45)
                            a, b = min(u0, u1), max(u0, u1)
                            sh.span(a, b, -0.12, -0.09, z0 - 0.02, z1 + 0.04)
                            zz = z0 + 0.12
                            while zz < z1 - 0.08:
                                sh.span(a + 0.05, b - 0.05, -0.135, -0.12, zz, zz + 0.03)
                                zz += 0.11
                        so = self.put(sh, f"Shutters_{name}{k}", PAL["shutter"], 0.008, parent=e)
                        pop(so, f + 3, sound=False)
                else:
                    door = MB().span(uc - wd / 2, uc + wd / 2, -0.01, 0.04, z0, z1)
                    for pu, pz in ((-1, 0), (1, 0), (-1, 1), (1, 1)):
                        u = uc + pu * wd * 0.2
                        zc = z0 + 0.55 + pz * 0.95
                        door.span(u - wd * 0.15, u + wd * 0.15, -0.03, -0.01, zc - 0.35, zc + 0.35)
                    do = self.put(door, f"Door_{name}{k}", PAL["door"] if name == "front" else "#7d8f6e", 0.01,
                                  parent=e)
                    pop(do, f + 1, sound=False)
                    knob = MB().sphere((uc + wd / 2 - 0.12, -0.07, z0 + 1.0), 0.04, segs=10, rings=6)
                    pop(self.put(knob, f"Knob_{name}{k}", PAL["brass"], 0.006, parent=e), f + 3, sound=False)
                to = self.put(trim, f"Trim_{name}{k}", PAL["trim"], 0.008, parent=e)
                pop(to, f)
                if k % 2 == 0:
                    c.at(f, self.wall_world(w, uc, 0))

    def porch(self):
        c = self.crew
        x0, x1 = -3.8, 0.8
        yf = -D / 2 - 2.4
        deck = MB()
        x = x0
        while x < x1 - 0.01:
            deck.span(x + 0.006, min(x1, x + 0.14) - 0.006, yf, -D / 2, FLOOR - 0.04, FLOOR)
            x += 0.15
        rim = MB().span(x0 - 0.04, x1 + 0.04, yf - 0.04, yf, 0.3, FLOOR).span(x0 - 0.04, x0, yf, -D / 2, 0.3, FLOOR)
        rim.span(x1, x1 + 0.04, yf, -D / 2, 0.3, FLOOR)
        pop(self.put(rim, "PorchRim", PAL["trim"], 0.01), 230)
        pop(self.put(deck, "PorchDeck", PAL["wood"], 0.008), 232)
        c.at(232, (-1.5, yf - 0.3, 0))
        slope = math.radians(6)
        run = (-(D / 2 + OH)) - (yf - 0.35)
        z_front = (Z_EAVE - 0.26) - run * math.tan(slope)
        top = z_front - 0.22
        posts = MB()
        for px in (x0 + 0.1, -2.35, -0.65, x1 - 0.1):
            posts.span(px - 0.09, px + 0.09, yf + 0.02, yf + 0.2, FLOOR, top)
            posts.span(px - 0.13, px + 0.13, yf - 0.02, yf + 0.24, FLOOR, FLOOR + 0.2)
            posts.span(px - 0.12, px + 0.12, yf - 0.01, yf + 0.23, top - 0.12, top)
        posts.span(x0, x1, yf, yf + 0.22, top, top + 0.22)
        pop(self.put(posts, "PorchPosts", PAL["trim"], 0.01), 235)
        # shallow shed roof tucked under the main eave
        e = self.empty("PorchSlope", (0, yf - 0.35, z_front), (slope, 0, 0))
        plen = run / math.cos(slope)
        pr = MB().span(x0 - 0.3, x1 + 0.3, 0, plen, -0.12, 0.0)
        pop(self.put(pr, "PorchRoofDeck", PAL["trim"], 0.012, parent=e), 238)
        for r in range(int(plen / 0.3) + 1):
            mb = MB()
            x = x0 - 0.3 - (0.45 if r % 2 else 0)
            while x < x1 + 0.3:
                a, b = max(x0 - 0.3, x), min(x1 + 0.3, x + 0.9)
                if b - a > 0.05:
                    mb.span(a + 0.012, b - 0.012, r * 0.3, min(plen, r * 0.3 + 0.42), r * 0.012, r * 0.012 + 0.03)
                x += 0.9
            o = self.put(mb, f"PorchShingle{r}", PAL["roof"] if r % 3 else PAL["roof2"], 0.008, parent=e)
            pop(o, 240 + r, dur=4, sound=False)
        # railings (gap at the stairs)
        rail = MB()
        for a, b in ((x0 + 0.1, -2.35), (-0.65, x1 - 0.1)):
            rail.span(a, b, yf + 0.06, yf + 0.16, FLOOR + 0.9, FLOOR + 0.98)
            rail.span(a, b, yf + 0.08, yf + 0.14, FLOOR + 0.08, FLOOR + 0.14)
            k = a + 0.12
            while k < b - 0.05:
                rail.span(k - 0.02, k + 0.02, yf + 0.09, yf + 0.13, FLOOR + 0.14, FLOOR + 0.9)
                k += 0.12
        for sx in (x0 + 0.04, x1 - 0.04):
            rail.span(sx - 0.04, sx + 0.04, yf + 0.2, -D / 2 - 0.1, FLOOR + 0.9, FLOOR + 0.98)
            k = yf + 0.3
            while k < -D / 2 - 0.15:
                rail.span(sx - 0.02, sx + 0.02, k - 0.02, k + 0.02, FLOOR + 0.1, FLOOR + 0.9)
                k += 0.12
        pop(self.put(rail, "Railing", PAL["trim"], 0.006), 244)
        steps = MB()
        for k in range(3):
            y_out = yf - 0.3 * (3 - k)
            steps.span(-2.2, -0.8, y_out, yf, 0, 0.2 * (k + 1))
        pop(self.put(steps, "Steps", PAL["wood"], 0.01), 246)
        stringer = MB().span(-2.26, -2.2, yf - 0.95, yf, 0, 0.62).span(-0.8, -0.74, yf - 0.95, yf, 0, 0.62)
        pop(self.put(stringer, "Stringers", PAL["trim"], 0.008), 247, sound=False)
        lamp = MB().span(-2.25, -2.05, -D / 2 - 0.12, -D / 2 - 0.05, FLOOR + 1.6, FLOOR + 1.95)
        pop(self.put(lamp, "PorchLamp", "#3b3b44", 0.006), 250, sound=False)
        c.at(244, (x0, yf, 0))

    def landscaping(self):
        c = self.crew
        # sod tiles roll out over the dirt, avoiding house, porch, path and driveway
        def blocked(x, y):
            if abs(x) < W / 2 + 0.4 and abs(y) < D / 2 + 0.4:
                return True
            if -4.1 < x < 1.1 and -D / 2 - 3.6 < y < -D / 2:
                return True
            if -2.0 < x < -1.0 and y < -D / 2 - 3.0:
                return True          # path
            if 6.4 < x < 9.4 and y < 0.2:
                return True          # driveway
            return False

        rows = {}
        for ix in range(9):
            for iy in range(10):
                x, y = -9 + ix * 2 + 1, -11.2 + iy * 2.02 + 1
                if blocked(x, y):
                    # partial tiles near edges: split into 4
                    for qx in (-0.5, 0.5):
                        for qy in (-0.5, 0.5):
                            if not blocked(x + qx, y + qy):
                                rows.setdefault(iy, []).append((x + qx, y + qy, 0.98))
                    continue
                rows.setdefault(iy, []).append((x, y, 1.98))
        for iy in sorted(rows, reverse=True):
            mb = MB()
            for x, y, s in rows[iy]:
                mb.span(x - s / 2 + 0.01, x + s / 2 - 0.01, y - s / 2 + 0.01, y + s / 2 - 0.01, 0.0, 0.05)
            o = self.put(mb, f"Sod{iy}", PAL["lawn"], 0.0)
            f = 256 + (9 - iy) * 2
            pop(o, f, dur=5, axis="z", sound=iy % 2 == 0)
            c.at(f, (rnd.uniform(-7, 7), -11.2 + iy * 2.02 + 1, 0))
        # driveway slabs + path pavers
        for k in range(4):
            y0 = -11.2 + k * 2.85
            mb = MB().span(6.42, 9.38, y0 + 0.02, y0 + 2.83, 0, 0.08)
            pop(self.put(mb, f"Drive{k}", PAL["concrete"], 0.01), 264 + k * 2)
        mb = MB().span(6.42, 9.38, -14.0 + 0.2, -11.2 - 0.02, 0, 0.08)
        pop(self.put(mb, "DriveApron", PAL["concrete"], 0.01), 263)
        y = -D / 2 - 3.4
        k = 0
        while y > -11.4:
            mb = MB().span(-1.95, -1.05, y - 0.22, y + 0.22, 0, 0.07)
            pop(self.put(mb, f"Paver{k}", PAL["stone"], 0.008), 268 + k, dur=5, sound=False)
            y -= 0.6
            k += 1
        # foundation plantings, flowers, porch planters
        beds = [(-4.5, -D / 2 - 0.6), (2.0, -D / 2 - 0.6), (4.2, -D / 2 - 0.6), (W / 2 + 0.6, -2.0),
                (W / 2 + 0.6, 2.4), (-W / 2 - 0.6, -2.5), (-W / 2 - 0.6, 2.5)]
        for i, (x, y) in enumerate(beds):
            b = MB()
            for k in range(3):
                b.sphere((x + rnd.uniform(-0.35, 0.35), y + rnd.uniform(-0.2, 0.2), 0.35), rnd.uniform(0.35, 0.5),
                         scale=(1, 1, 0.8), segs=12, rings=8)
            pop(self.put(b, f"Bush{i}", rnd.choice([PAL["bush"], PAL["bush2"]]), 0.012), 272 + i)
            fl = MB()
            for k in range(7):
                fl.sphere((x + rnd.uniform(-0.7, 0.7), y + rnd.uniform(-0.45, 0.45) - 0.35, 0.12), 0.07, segs=8,
                          rings=6)
            pop(self.put(fl, f"Flowers{i}", rnd.choice([PAL["flower1"], PAL["flower2"], PAL["flower3"]]), 0.005),
                275 + i, sound=False)
        mbx = MB().cyl((-3.2, -11.6, 0.55), 0.05, 1.1, 8)
        pop(self.put(mbx, "MailPost", PAL["wood"], 0.008), 280, axis="z", sound=False)
        mbb = MB().span(-3.38, -3.02, -11.85, -11.35, 1.1, 1.36)
        pop(self.put(mbb, "MailBox", PAL["mail"], 0.008), 282)
        self.tree("YardTree", -6.2, -9.6, 5.5, "d")
        for nm in ("YardTreeT", "YardTreeC"):
            pop(bpy.data.objects[nm], 278, dur=10)
        # crew lines up on the lawn to admire the house
        for k, x in enumerate((-4.6, -3.6, -2.6)):
            c.spots[k].append((286, (x, -9.4 + abs(k - 1) * 0.3, 0), (0, 0)))

    # ================================================================ workers
    def workers(self):
        looks = [("#e8873a", None, PAL["hat"]), ("#5b8fd1", "#c8e04a", PAL["hat"]), ("#d9534f", None, "#f8f6ef")]
        for wi, (shirt, vest, hat) in enumerate(looks):
            root = self.empty(f"Worker{wi}")
            parts = []

            def part(mb, name, color, k=0.012):
                o = self.put(mb, f"W{wi}{name}", color, k, parent=root)
                parts.append(o)
                return o

            part(MB().span(-0.19, -0.03, -0.13, 0.11, 0, 0.12).span(0.03, 0.19, -0.13, 0.11, 0, 0.12), "Boots",
                 PAL["boot"])
            part(MB().span(-0.18, -0.02, -0.08, 0.08, 0.12, 0.92).span(0.02, 0.18, -0.08, 0.08, 0.12, 0.92), "Legs",
                 PAL["pants"])
            part(MB().span(-0.2, 0.2, -0.11, 0.11, 0.88, 0.96), "Belt", PAL["belt"])
            part(MB().span(-0.21, 0.21, -0.12, 0.12, 0.95, 1.48), "Torso", shirt)
            if vest:
                part(MB().span(-0.22, 0.22, -0.13, 0.13, 1.0, 1.44), "Vest", vest)
            part(MB().span(-0.05, 0.05, -0.05, 0.05, 1.46, 1.56), "Neck", PAL["skin"])
            part(MB().sphere((0, 0, 1.66), 0.12, scale=(1, 1, 1.1), segs=14, rings=9), "Head", PAL["skin"])
            part(MB().sphere((0, 0, 1.74), 0.135, scale=(1, 1.08, 0.72), segs=14, rings=8)
                 .cyl((0, -0.03, 1.73), 0.16, 0.02, 16), "Hat", hat)
            part(MB().span(-0.31, -0.21, -0.05, 0.05, 0.9, 1.45).sphere((-0.26, 0, 0.87), 0.055, segs=8, rings=6),
                 "ArmL", shirt)
            piv = self.empty(f"W{wi}Shoulder")
            piv.parent = root
            piv.location = (0.26, 0, 1.42)
            arm = MB().span(-0.05, 0.05, -0.05, 0.05, -0.55, 0.0)
            ao = self.put(arm, f"W{wi}ArmR", shirt, 0.012, parent=piv)
            hand = MB().sphere((0, 0, -0.58), 0.055, segs=8, rings=6)
            self.put(hand, f"W{wi}Hand", PAL["skin"], 0.008, parent=piv)
            ham = MB().span(-0.02, 0.02, -0.38, 0.0, -0.6, -0.56).span(-0.04, 0.04, -0.42, -0.34, -0.66, -0.52)
            self.put(ham, f"W{wi}Hammer", PAL["metal"], 0.006, parent=piv)
            # hammer swings while working
            phase = wi
            for fr in range(0, 282, 3):
                a = math.radians(-125 if ((fr // 3) + phase) % 2 == 0 else -35)
                key(piv, "rotation_euler", fr, (a, 0, 0))
                if ((fr // 3) + phase) % 2 == 1 and wi < 2:
                    EVENTS.append((fr, "hammer", f"Worker{wi}"))
            key(piv, "rotation_euler", 285, (0, 0, 0))
            # timelapse jumps between work spots
            spots = sorted(self.crew.spots[wi], key=lambda s: s[0])
            if not spots or spots[0][0] > 1:
                spots.insert(0, (0, (-3 + wi * 1.5, -6.5, 0), (0, 0)))
            r2 = random.Random(5 + wi)
            for i, (fr, pos, look) in enumerate(spots):
                nxt = spots[i + 1][0] if i + 1 < len(spots) else FRAMES + 1
                yaw = math.atan2(look[1] - pos[1], look[0] - pos[0]) + math.pi / 2
                for sub in range(fr, nxt, 4):
                    j = (0, 0) if sub == fr or fr >= 286 else (r2.uniform(-0.15, 0.15), r2.uniform(-0.15, 0.15))
                    key(root, "location", sub, (pos[0] + j[0], pos[1] + j[1], pos[2]), "CONSTANT")
                    jy = 0 if fr >= 286 else r2.uniform(-0.3, 0.3) * (sub != fr)
                    key(root, "rotation_euler", sub, (0, 0, yaw + jy), "CONSTANT")

    # ================================================================ camera
    def camera(self):
        scene = bpy.context.scene
        pivot = self.empty("Orbit", (0, 0, 0))
        cam = bpy.data.cameras.new("Cam")
        cam.lens = 28
        cam.clip_end = 2000
        co = bpy.data.objects.new("Cam", cam)
        scene.collection.objects.link(co)
        co.parent = pivot
        target = self.empty("LookAt", (0, 0, 1.5))
        c = co.constraints.new("TRACK_TO")
        c.target = target
        c.track_axis = "TRACK_NEGATIVE_Z"
        c.up_axis = "UP_Y"
        key(pivot, "rotation_euler", 0, (0, 0, math.radians(28 - 300)), "LINEAR")
        key(pivot, "rotation_euler", FRAMES, (0, 0, math.radians(28)), "LINEAR")
        key(co, "location", 0, (0, -20.0, 8.0))
        key(co, "location", FRAMES, (0, -19.0, 4.6))
        key(target, "location", 0, (0, 0, 1.4))
        key(target, "location", FRAMES, (0, -0.8, 2.6))
        scene.camera = co

    def build(self):
        self.ground()
        self.neighbourhood()
        self.sky()
        self.site()
        self.foundation()
        self.framing()
        self.roof_framing()
        self.sheathing()
        self.chimney()
        self.shingles()
        self.siding_and_windows()
        self.porch()
        self.landscaping()
        self.workers()
        self.camera()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/v2/frames")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None, help="comma-separated frames to render as stills")
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--blend", default=None)
    ap.add_argument("--events", default=None)
    a = ap.parse_args()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=FPS, samples=a.samples)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    print(f"objects: {len(bpy.data.objects)}  verts: {sum(len(m.vertices) for m in bpy.data.meshes)}")

    if a.events:
        os.makedirs(os.path.dirname(os.path.abspath(a.events)), exist_ok=True)
        with open(a.events, "w") as fh:
            json.dump({"fps": FPS, "frames": FRAMES,
                       "events": [{"frame": f, "kind": k, "name": n} for f, k, n in sorted(EVENTS)]}, fh, indent=1)
        print("wrote", a.events)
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
