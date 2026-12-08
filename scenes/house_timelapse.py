"""10-second toon timelapse: a builder puts up a house overnight.

The camera orbits the lot while the sky goes from night through dawn to day.

    .venv/bin/python scenes/house_timelapse.py --out out/house/frames
    .venv/bin/python scenes/house_timelapse.py --still 200 --out out/test   # one frame
"""
import argparse
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from toonreel.toon import (Toon, box_mesh, cylinder_mesh, key, poly_mesh,  # noqa: E402
                           setup_render, sphere_mesh, srgb)

FPS = 30
FRAMES = 300  # 10 s
EVENTS = []  # (frame, kind, name) for the sound track

PAL = {
    "grass": "#a3cd7f", "grass_dark": "#8dbb6a", "dirt": "#a37a55",
    "slab": "#bdb8ae", "wall": "#f3e4c8", "trim": "#f8f6ef",
    "roof": "#cf6a4c", "door": "#4f73ad", "glass": "#a9cde3",
    "brick": "#b8664b", "stone": "#cbc7bf", "bush": "#6faa5a",
    "trunk": "#8a6142", "leaf": "#7dbb62", "leaf2": "#93c86f",
    "wood": "#c99a63", "skin": "#f1c8a4", "shirt": "#e8873a",
    "pants": "#3f5d8c", "hat": "#f4c542", "metal": "#5b6270",
    "mail": "#d9534f",
}

# Night -> dawn -> day keys (frame, sky colour, scene tint, sun elevation deg,
# sun strength, sun colour)
SKY = [
    (0,   "#1f2a4a", "#8794d4", -8, 0.0, "#ffffff"),
    (70,  "#2d3763", "#93a0da", -4, 0.0, "#ffffff"),
    (120, "#e79a83", "#e9b7a6", 4, 3.0, "#ffb07a"),
    (165, "#f6c89a", "#f7dcc4", 16, 4.5, "#ffd2a0"),
    (215, "#a9d4ef", "#ffffff", 38, 5.0, "#fff6e8"),
    (300, "#9fd0f2", "#ffffff", 52, 5.0, "#ffffff"),
]


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def pop(obj, f, dur=7, axis="xyz"):
    """Scale in from nothing with a little overshoot."""
    EVENTS.append((f, "pop", obj.name))
    s0 = Vector(obj.scale)
    small = [0.001 if a in axis else s0[i] for i, a in enumerate("xyz")]
    over = [s0[i] * (1.18 if a in axis else 1) for i, a in enumerate("xyz")]
    under = [s0[i] * (0.95 if a in axis else 1) for i, a in enumerate("xyz")]
    # fully hidden (all axes) until f, so outline hulls don't show early
    key(obj, "scale", f - 1, (0.001,) * 3, "CONSTANT")
    key(obj, "scale", f, small)
    key(obj, "scale", f + int(dur * 0.55), over)
    key(obj, "scale", f + int(dur * 0.8), under)
    key(obj, "scale", f + dur, tuple(s0))


def drop(obj, f, height=5.0, dur=8):
    """Fall from the sky and land with a squash."""
    EVENTS.append((f, "whoosh", obj.name))
    EVENTS.append((f + dur, "thud", obj.name))
    z = obj.location.z
    loc = Vector(obj.location)
    s0 = Vector(obj.scale)
    key(obj, "scale", f - 1, (0.001,) * 3, "CONSTANT")
    key(obj, "scale", f, tuple(s0), "CONSTANT")
    key(obj, "location", f, (loc.x, loc.y, z + height))
    key(obj, "location", f + dur, tuple(loc))
    key(obj, "scale", f + dur, tuple(s0))
    key(obj, "scale", f + dur + 2, (s0.x * 1.06, s0.y * 1.06, s0.z * 0.9))
    key(obj, "scale", f + dur + 5, tuple(s0))


class Builder:
    """Collects (frame, world position) work spots for the worker."""

    def __init__(self):
        self.spots = []

    def at(self, f, pos, stand_off=1.0, z=0.0):
        p = Vector((pos[0], pos[1], 0))
        d = p.normalized() if p.length > 0.01 else Vector((0, -1, 0))
        stand = p + d * stand_off
        self.spots.append((f, (stand.x, stand.y, z), (pos[0], pos[1])))


def build(t: Toon):
    rnd = random.Random(7)
    B = Builder()
    M = t.material

    def mk(obj, color, outline=0.03, sv=None):
        obj.data.materials.append(M(color, sv))
        if outline:
            t.outline(obj, outline)
        return obj

    # ------------------------------------------------ ground & surroundings
    g = cylinder_mesh("Ground", 90, 0.02, segs=96, smooth=False)
    g.location.z = -0.02
    g.data.materials.append(M(PAL["grass"]))
    lot = mk(box_mesh("Lot", 7.2, 6.0, 0.02), PAL["dirt"], 0.02)
    lot.location.z = 0.0

    for i in range(9):  # background trees for orbit parallax
        a = i / 9 * math.tau + rnd.uniform(-0.2, 0.2)
        r = rnd.uniform(17, 23)
        x, y = math.cos(a) * r, math.sin(a) * r
        trunk = mk(cylinder_mesh(f"Trunk{i}", 0.25, 1.8, 12), PAL["trunk"], 0.05)
        trunk.location = (x, y, 0)
        crown = mk(sphere_mesh(f"Crown{i}", rnd.uniform(1.4, 2.0), squash=1.15),
                   rnd.choice([PAL["leaf"], PAL["leaf2"]]), 0.04)
        crown.location = (x, y, 1.8 + crown.dimensions.z * 0.42)

    # ------------------------------------------------ site props (from frame 0)
    pile = []
    for i in range(4):
        p = mk(box_mesh(f"Plank{i}", 2.0, 0.28, 0.1), PAL["wood"], 0.015)
        p.location = (4.4, -1.6 + i * 0.3, 0)
        pile.append(p)
    pallet = mk(box_mesh("Bricks", 0.9, 0.9, 0.6), PAL["brick"], 0.02)
    pallet.location = (4.2, 1.2, 0)
    for f, s in ((0, 1.0), (150, 0.45), (230, 0.12)):
        key(pallet, "scale", f, (1, 1, s), "LINEAR")
        for p in pile:
            key(p, "scale", f, (1, 1, max(0.2, s)), "LINEAR")

    # floodlight for the night shift
    pole = mk(cylinder_mesh("Pole", 0.05, 3.0, 10), PAL["metal"], 0.015)
    pole.location = (-3.6, -3.0, 0)
    head = mk(box_mesh("LampHead", 0.45, 0.25, 0.3, origin="center"), PAL["metal"], 0.015)
    head.location = (-3.6, -2.95, 3.05)
    bulb = box_mesh("Bulb", 0.36, 0.05, 0.22, origin="center")
    bulb.location = (-3.48, -2.84, 3.0)
    bulb.rotation_euler = (0, 0, math.radians(-50))
    head.rotation_euler = (0, 0, math.radians(-50))
    glow = t.glow("#fff1b8", 3.0)
    bulb.data.materials.append(glow)
    em = glow.node_tree.nodes["Emission"].inputs["Strength"]
    for f, v in ((0, 3.0), (112, 3.0), (118, 0.0)):
        em.default_value = v
        key(em, "default_value", f, interp="CONSTANT")
    lamp = bpy.data.lights.new("Flood", "SPOT")
    lamp.energy = 7000
    lamp.color = srgb("#ffe7b0")[:3]
    lamp.spot_size = math.radians(95)
    lamp.shadow_soft_size = 0.1
    lo = bpy.data.objects.new("Flood", lamp)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = (-3.5, -2.85, 3.0)
    lo.rotation_euler = (math.radians(58), 0, math.radians(-50))
    for f, v in ((0, 7000), (112, 7000), (118, 0)):
        key(lamp, "energy", f, v, "CONSTANT")
    for o in (pole, head, bulb):
        key(o, "scale", 228, (1, 1, 1))
        key(o, "scale", 234, (0.001,) * 3)

    # ------------------------------------------------ the house
    W, D, H, T = 4.4, 3.2, 2.4, 0.2   # width (x), depth (y), wall height, thickness
    slab = mk(box_mesh("Slab", W + 0.5, D + 0.5, 0.22), PAL["slab"], 0.03)
    slab.scale = (1, 1, 1)
    pop(slab, 14, dur=10, axis="z")
    for f, c in ((10, (-2.6, -2)), (16, (2.6, -2)), (22, (2.6, 2)), (28, (-2.6, 2))):
        B.at(f, c, 0.6)

    base = 0.22
    rows = 6
    rh = H / rows
    f = 36
    for r in range(rows):
        z = base + r * rh
        segs = [
            ("F", (0, -D / 2 + T / 2), (W, T)),
            ("R", (W / 2 - T / 2, 0), (T, D - 2 * T)),
            ("Bk", (0, D / 2 - T / 2), (W, T)),
            ("L", (-W / 2 + T / 2, 0), (T, D - 2 * T)),
        ]
        for name, (x, y), (sx, sy) in segs:
            w = mk(box_mesh(f"Wall{name}{r}", sx, sy, rh), PAL["wall"], 0.025)
            w.location = (x, y, z)
            pop(w, f, dur=6, axis="z")
            B.at(f - 1, (x * 1.0, y * 1.0), 1.1)
            f += 4
    walls_done = f  # ~132

    # door + windows
    f = walls_done + 2
    door = mk(box_mesh("Door", 0.9, 0.08, 1.9), PAL["door"], 0.02)
    door.location = (0, -D / 2 - 0.02, base)
    pop(door, f)
    knob = mk(sphere_mesh("Knob", 0.05, 12, 8), PAL["hat"], 0.01)
    knob.location = (0.3, -D / 2 - 0.08, base + 0.95)
    pop(knob, f + 3)
    step = mk(box_mesh("Step", 1.3, 0.5, 0.12), PAL["slab"], 0.02)
    step.location = (0, -D / 2 - 0.45, 0)
    pop(step, f + 2)
    B.at(f - 1, (0, -D / 2), 1.0)
    f += 5

    def window(name, x, y, rotz, f0):
        fr = mk(box_mesh(name + "F", 0.9, 0.07, 0.9), PAL["trim"], 0.02)
        gl = mk(box_mesh(name + "G", 0.72, 0.04, 0.72), PAL["glass"], 0.0, sv=0.85)
        mx = mk(box_mesh(name + "M", 0.05, 0.05, 0.72), PAL["trim"], 0.008)
        my = mk(box_mesh(name + "N", 0.72, 0.05, 0.05), PAL["trim"], 0.008)
        z = base + 0.95
        out = Vector((x, y, 0)).normalized()
        for o, dz, push in ((fr, 0, 0.035), (gl, 0.09, 0.06), (mx, 0.09, 0.08), (my, 0.45, 0.08)):
            o.location = (x + out.x * push, y + out.y * push, z + dz)
            o.rotation_euler = (0, 0, rotz)
            pop(o, f0 + (0 if o is fr else 2))
        B.at(f0 - 1, (x, y), 1.0)

    wins = [(-1.45, -D / 2, 0), (1.45, -D / 2, 0), (W / 2, -0.4, math.pi / 2),
            (W / 2, 0.8, math.pi / 2), (0.9, D / 2, 0), (-1.2, D / 2, 0),
            (-W / 2, 0.2, math.pi / 2)]
    for i, (x, y, rz) in enumerate(wins):
        window(f"Win{i}", x, y, rz, f)
        f += 3

    # ladder against the right wall for the roof work
    lad = []
    for sx in (-0.25, 0.25):
        rail = mk(box_mesh("Rail", 0.06, 0.06, 3.1), PAL["wood"], 0.01)
        rail.location = (W / 2 + 0.75, 1.0 + sx, 0)
        rail.rotation_euler = (0, math.radians(-14), 0)
        lad.append(rail)
    for k in range(6):
        rung = mk(box_mesh("Rung", 0.06, 0.5, 0.05), PAL["wood"], 0.008)
        zz = 0.35 + k * 0.48
        rung.location = (W / 2 + 0.75 - math.tan(math.radians(14)) * zz, 1.0, zz)
        lad.append(rung)
    for o in lad:
        pop(o, 160, dur=6)

    # roof: gables, then the two slabs drop in, then ridge + chimney
    top = base + H
    rise = 1.35
    for nm, x in (("GableL", -W / 2 + T / 2), ("GableR", W / 2 - T / 2)):
        hx = T / 2
        v = [(x - hx, -D / 2, top), (x - hx, D / 2, top), (x - hx, 0, top + rise),
             (x + hx, -D / 2, top), (x + hx, D / 2, top), (x + hx, 0, top + rise)]
        gb = mk(poly_mesh(nm, v, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]),
                PAL["wall"], 0.025)
        # pop from its own base: origin at world 0 so animate z-scale around top
        gb.location = (0, 0, 0)
        key(gb, "scale", 162, (0.001,) * 3, "CONSTANT")
        key(gb, "scale", 163, (1, 1, 0.001), "CONSTANT")
        key(gb, "location", 163, (0, 0, top * 0.999), "CONSTANT")
        key(gb, "scale", 164, (1, 1, 0.001))
        key(gb, "location", 164, (0, 0, top * 0.999))
        key(gb, "scale", 171, (1, 1, 1))
        key(gb, "location", 171, (0, 0, 0))
    ang = math.atan2(rise, D / 2)
    slope = math.hypot(rise, D / 2) + 0.45
    for i, sgn in enumerate((-1, 1)):
        rf = mk(box_mesh(f"Roof{i}", W + 0.6, slope, 0.14, origin="center"), PAL["roof"], 0.03)
        # centre of the slope line, nudged down-slope (eave overhang) and out along the normal
        down = 0.18
        cy = sgn * (D / 4 + down * math.cos(ang) + 0.07 * math.sin(ang))
        cz = top + rise / 2 - down * math.sin(ang) + 0.07 * math.cos(ang)
        rf.location = (0, cy, cz)
        rf.rotation_euler = (-sgn * ang, 0, 0)
        drop(rf, 176 + i * 10, height=6)
    ridge = mk(box_mesh("Ridge", W + 0.7, 0.22, 0.12, origin="center"), PAL["brick"], 0.02)
    ridge.location = (0, 0, top + rise + 0.08)
    pop(ridge, 200)
    chim = mk(box_mesh("Chimney", 0.45, 0.45, 1.2), PAL["brick"], 0.025)
    chim.location = (1.2, 0.7, top + 0.6)
    pop(chim, 206, axis="z")
    cap = mk(box_mesh("ChimCap", 0.58, 0.58, 0.1), PAL["slab"], 0.015)
    cap.location = (1.2, 0.7, top + 1.8)
    pop(cap, 212)
    for k, ff in enumerate(range(166, 214, 6)):
        B.spots.append((ff, (W / 2 + 0.55, 1.0, 1.55 + (k % 2) * 0.1), (0, 1.0)))
    for o in lad:  # ladder leaves once the roof is on
        s = tuple(o.scale)
        key(o, "scale", 218, s)
        key(o, "scale", 223, (0.001,) * 3)

    # ------------------------------------------------ yard details
    f = 222
    for k in range(5):  # stepping-stone path
        st = mk(cylinder_mesh(f"Stone{k}", 0.28, 0.06, 7, smooth=False), PAL["stone"], 0.015)
        st.location = (rnd.uniform(-0.12, 0.12), -D / 2 - 1.0 - k * 0.65, 0.0)
        st.rotation_euler = (0, 0, rnd.uniform(0, 1))
        pop(st, f + k * 2)
    B.at(f, (0.6, -D / 2 - 2.0), 0.3)
    f += 12
    for k, (x, y) in enumerate([(-1.9, -D / 2 - 0.45), (1.9, -D / 2 - 0.45),
                                (-2.6, 0.6), (2.65, -0.9)]):
        bush = mk(sphere_mesh(f"Bush{k}", rnd.uniform(0.38, 0.5), squash=0.8, origin="bottom"),
                  PAL["bush"], 0.025)
        bush.location = (x, y, 0)
        pop(bush, f + k * 3)
        B.at(f + k * 3 - 1, (x, y), 0.8)
    f += 14
    for k in range(9):  # little picket fence along the front
        x = -3.3 + k * 0.82
        if abs(x) < 0.6:
            continue
        post = mk(box_mesh(f"Picket{k}", 0.12, 0.08, 0.7), PAL["trim"], 0.012)
        post.location = (x, -D / 2 - 2.2, 0)
        pop(post, f + k, axis="z")
    rail = mk(box_mesh("FenceRail", 6.8, 0.06, 0.08), PAL["trim"], 0.01)
    rail.location = (0, -D / 2 - 2.24, 0.45)
    pop(rail, f + 9, axis="x")
    mb = mk(cylinder_mesh("MailPost", 0.04, 0.9, 8), PAL["wood"], 0.01)
    mb.location = (0.95, -D / 2 - 2.3, 0)
    box = mk(box_mesh("MailBox", 0.3, 0.45, 0.25), PAL["mail"], 0.015)
    box.location = (0.95, -D / 2 - 2.3, 0.9)
    pop(mb, f + 10, axis="z")
    pop(box, f + 13)
    B.at(f + 2, (0.95, -D / 2 - 2.3), 0.7)
    # final: builder steps back to admire it
    B.spots.append((268, (-2.4, -D / 2 - 1.9, 0), (0, 0)))

    return B


def make_worker(t: Toon, B: Builder):
    M = t.material
    root = bpy.data.objects.new("Worker", None)
    bpy.context.scene.collection.objects.link(root)

    def part(obj, color, loc, out=0.015):
        obj.data.materials.append(M(color))
        t.outline(obj, out)
        obj.parent = root
        obj.location = loc
        return obj

    for sx in (-0.11, 0.11):
        part(box_mesh("Leg", 0.15, 0.17, 0.6), PAL["pants"], (sx, 0, 0))
    part(box_mesh("Body", 0.42, 0.26, 0.55), PAL["shirt"], (0, 0, 0.58))
    part(sphere_mesh("Head", 0.17, 16, 10), PAL["skin"], (0, 0, 1.33))
    part(sphere_mesh("Hat", 0.19, 16, 8, squash=0.7), PAL["hat"], (0, 0, 1.43))
    part(cylinder_mesh("Brim", 0.24, 0.03, 16), PAL["hat"], (0, -0.03, 1.4))
    larm = part(box_mesh("ArmL", 0.11, 0.11, 0.5), PAL["shirt"], (-0.27, 0, 1.08))
    larm.rotation_euler = (math.pi, 0, 0)
    pivot = bpy.data.objects.new("ArmPivot", None)
    bpy.context.scene.collection.objects.link(pivot)
    pivot.parent = root
    pivot.location = (0.27, 0, 1.08)
    arm = box_mesh("ArmR", 0.11, 0.11, 0.5)
    arm.data.materials.append(M(PAL["shirt"]))
    t.outline(arm, 0.015)
    arm.parent = pivot
    arm.rotation_euler = (math.pi, 0, 0)
    handle = box_mesh("Handle", 0.05, 0.05, 0.4)
    handle.data.materials.append(M(PAL["wood"]))
    t.outline(handle, 0.01)
    handle.parent = pivot
    handle.location = (0, -0.05, -0.5)
    handle.rotation_euler = (math.radians(-90), 0, 0)
    hammer = box_mesh("HammerHead", 0.1, 0.1, 0.22, origin="center")
    hammer.data.materials.append(M(PAL["metal"]))
    t.outline(hammer, 0.01)
    hammer.parent = pivot
    hammer.location = (0, -0.43, -0.5)

    # hammer swing all night; rests at the end
    for fr in range(0, 262, 3):
        a = math.radians(-120 if (fr // 3) % 2 == 0 else -30)
        key(pivot, "rotation_euler", fr, (a, 0, 0))
        if (fr // 3) % 2 == 1:
            EVENTS.append((fr, "hammer", "Worker"))
    key(pivot, "rotation_euler", 266, (0, 0, 0))

    # timelapse: jump between work spots (constant), tiny jitter in between
    B.spots.sort(key=lambda s: s[0])
    rnd = random.Random(3)
    for i, (fr, pos, look) in enumerate(B.spots):
        nxt = B.spots[i + 1][0] if i + 1 < len(B.spots) else FRAMES
        yaw = math.atan2(look[1] - pos[1], look[0] - pos[0]) + math.pi / 2
        for sub in range(fr, nxt, 4):
            j = (0, 0) if sub == fr else (rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12))
            key(root, "location", sub, (pos[0] + j[0], pos[1] + j[1], pos[2]), "CONSTANT")
            key(root, "rotation_euler", sub, (0, 0, yaw + rnd.uniform(-0.25, 0.25) * (sub != fr)),
                "CONSTANT")
    return root


def lights_and_sky(t: Toon):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeBackground")
    amb = nt.nodes.new("ShaderNodeBackground")
    amb.inputs["Color"].default_value = (0.02, 0.02, 0.03, 1)
    amb.inputs["Strength"].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    # camera sees the sky colour; objects are lit only by the sun (keeps ramps crisp)
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(amb.outputs[0], mix.inputs[1])
    nt.links.new(sky.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])

    sun = bpy.data.lights.new("Sun", "SUN")
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("Sun", sun)
    scene.collection.objects.link(so)
    moon = bpy.data.lights.new("Moon", "SUN")
    moon.energy = 0.8
    moon.color = srgb("#b9c8ff")[:3]
    mo = bpy.data.objects.new("Moon", moon)
    scene.collection.objects.link(mo)
    mo.rotation_euler = (math.radians(40), 0, math.radians(200))

    az = math.radians(-50)
    for f, skyc, tint, elev, strength, sunc in SKY:
        sky.inputs["Color"].default_value = srgb(skyc)
        sky.inputs["Color"].keyframe_insert("default_value", frame=f)
        t.tint.default_value = srgb(tint)
        t.tint.keyframe_insert("default_value", frame=f)
        e = max(elev, 1.0)
        key(so, "rotation_euler", f, (math.radians(90 - e), 0, az), "BEZIER")
        key(sun, "energy", f, strength)
        key(sun, "color", f, srgb(sunc)[:3])
        key(moon, "energy", f, 0.8 if f < 110 else 0.0)


def camera():
    scene = bpy.context.scene
    pivot = bpy.data.objects.new("Orbit", None)
    scene.collection.objects.link(pivot)
    pivot.location = (0, 0, 1.3)
    cam = bpy.data.cameras.new("Cam")
    cam.lens = 34
    co = bpy.data.objects.new("Cam", cam)
    scene.collection.objects.link(co)
    co.parent = pivot
    co.location = (0, -12.5, 7.0)
    target = bpy.data.objects.new("LookAt", None)
    scene.collection.objects.link(target)
    target.location = (0, 0, 1.1)
    c = co.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    key(pivot, "rotation_euler", 0, (0, 0, math.radians(-35)), "LINEAR")
    key(pivot, "rotation_euler", FRAMES, (0, 0, math.radians(-35 + 330)), "LINEAR")
    # a gentle push-in as the house finishes
    key(co, "location", 0, (0, -12.5, 7.0))
    key(co, "location", FRAMES, (0, -12.0, 5.9))
    scene.camera = co


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/house/frames")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--still", type=int, default=None)
    ap.add_argument("--scale", type=int, default=100, help="resolution %")
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--blend", default=None, help="also save the .blend here")
    ap.add_argument("--events", default=None, help="write build events (json) for the sound track and exit")
    a = ap.parse_args()

    clear()
    scene = bpy.context.scene
    setup_render(scene, fps=FPS, samples=a.samples)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    t = Toon(shadow_value=0.62)
    B = build(t)
    make_worker(t, B)
    lights_and_sky(t)
    camera()
    if a.events:
        import json
        os.makedirs(os.path.dirname(os.path.abspath(a.events)), exist_ok=True)
        with open(a.events, "w") as fh:
            json.dump({"fps": FPS, "frames": FRAMES,
                       "events": [{"frame": f, "kind": k, "name": n} for f, k, n in sorted(EVENTS)]}, fh, indent=1)
        return
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))

    os.makedirs(a.out, exist_ok=True)
    if a.still is not None:
        scene.frame_set(a.still)
        scene.render.filepath = os.path.join(os.path.abspath(a.out), f"still_{a.still:04d}.png")
        bpy.ops.render.render(write_still=True)
        return
    scene.frame_start, scene.frame_end = a.start, a.end
    scene.render.filepath = os.path.join(os.path.abspath(a.out), "")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
