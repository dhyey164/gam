"""Bodycam Files H1 "The Last House on My Route" (60 s): BLOCKOUT (stage 1).

Grey Workbench geometry, the real animated camera and the timing of the locked narration (Audio's H1 take,
line times measured from the audio, video time). The bodycam look (HUD, handheld shake, walk bob, torch,
REC wake-up and cut) is drawn by toonreel/bodycam.py on top of the frames, so the camera object itself stays
on clean eased moves that the QA gate can measure.

Production sheet: the ScriptWriter's whiteboard page p54 (15-beat shot table). Shots 2-6 start 0.9-1.7 s before
the table, on the voice (Audio's note); every hop eases in and settles (C28), the named thing is on screen while it
is said (C27), and there is one cut, to the van (the story's own time jump).

    .venv/bin/python scenes/h1_bodycam_v1.py --stills 40,180,330,470,560,640,700,850,1000,1100,1250,1370,1460,1560,1640,1760 --out out/h1/stills
    .venv/bin/python scenes/h1_bodycam_v1.py --meta out/h1/meta_v1.json
    .venv/bin/python scenes/h1_bodycam_v1.py --scale 50 --out out/h1/block50_v1
Locally (Blender 5.2):  blender -b -P scenes/h1_bodycam_v1.py -- --scale 50 --out out/h1/block50_v1

Every animated element and what it means (C6):
  camera     the meter reader's chest bodycam: the walk up the path, every look he takes
  glove      his gloved hand: wipes the meter, pushes the door, touches the burner, lifts the hatch, holds the plan
             and the handheld meter reader in the van
  dial       the meter's dial ticks forward while we watch: someone is using gas right now
  door       swings open, unlocked
  prints     our own boot prints appearing in the dust as we walk (the only ones)
  hatch      lifted by the glove; drops shut when we back away
  plan       the printed floor plan we hold up: one floor, no basement
  clock      the basement clock's pendulum swings on the same 1 s beat as the ticking under the floor
  flame      the lit burner in the basement; steam rises off four plates (dinner was just served)
  chair      one chair pushed back from the table, still rocking, then still
  windows    every window of the empty house lights up as we look back at it from the van
  plate      a fifth steaming plate on the van's passenger seat: the last frame
  ambient    rain, two moths at the dead porch bulb, dust motes in the hall, wipers (QA_AMBIENT)
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # noqa: I001
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Quaternion, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
from toonreel.toon import key, set_interp  # noqa: E402

FPS, FRAMES = 30, 1326              # 44.2 s (Audio's tight re-cut)
LINES = json.load(open(os.path.join(ROOT, "assets/h1/lines.json")))
# The scene is written on the first 60 s take's clock ("script seconds", assets/h1/lines_60s.json). T() maps script
# seconds onto the tight 44.2 s cut, line by line (each line's start and end, plus the dial tick, the hatch thud
# and "five"), so every beat lands on its words. Durations given in frames (moves, ticks, puffs) are not squeezed.
OLD = json.load(open(os.path.join(ROOT, "assets/h1/lines_60s.json")))
WARP = [(0.0, 0.0)]
for _o, _n in zip(OLD, LINES):
    WARP += [(_o["t0"], _n["t0"]), (_o["t1"], _n["t1"])]
WARP += [(14.25, 9.5), (49.05, 37.0), (56.6, 41.9), (58.11, 42.41), (60.0, 44.2)]
WARP = sorted(set(WARP))


def warp(t):
    for (a, x), (b, y) in zip(WARP, WARP[1:]):
        if t <= b:
            return x + (y - x) * (t - a) / (b - a)
    return WARP[-1][1] + (t - WARP[-1][0])


def T(t):                           # script seconds -> frame of the 44.2 s cut (frame 1 = 0.0 s)
    return min(int(round(warp(t) * FPS)) + 1, FRAMES)


HIDE = (1e-4, 1e-4, 1e-4)
Z0 = 3.0                            # ground level (the world sits on a 3 m plinth: the basement stays above z = 0)
F = Z0 + 0.45                       # house floor (porch deck, hall, kitchen)
B = F - 2.85                        # basement floor
CUT = int(round(37.2 * 30)) + 1      # the one cut: back in the van (37.2 s on the tight cut)
EVENTS, LABELS = [], []
rnd = random.Random(51)

PAL = {
    "ground": (0.30, 0.31, 0.30), "road": (0.20, 0.20, 0.21), "grass": (0.28, 0.32, 0.27),
    "wall": (0.62, 0.61, 0.58), "wallin": (0.55, 0.54, 0.51), "trim": (0.75, 0.74, 0.70), "roof": (0.33, 0.30, 0.29),
    "deck": (0.45, 0.40, 0.35), "floor": (0.50, 0.47, 0.42), "dust": (0.58, 0.55, 0.50), "print": (0.25, 0.23, 0.21),
    "door": (0.42, 0.36, 0.30), "metal": (0.55, 0.57, 0.60), "dial": (0.92, 0.92, 0.88), "needle": (0.85, 0.15, 0.1),
    "mail": (0.80, 0.74, 0.55), "glove": (0.95, 0.62, 0.15), "sleeve": (0.20, 0.32, 0.55),
    "stove": (0.78, 0.78, 0.76), "wood": (0.48, 0.38, 0.28), "fridge": (0.82, 0.82, 0.80), "plate": (0.95, 0.95, 0.93),
    "food": (0.70, 0.45, 0.25), "steam": (0.92, 0.92, 0.95), "flame": (0.25, 0.45, 1.0), "paper": (0.93, 0.92, 0.86),
    "ink": (0.15, 0.18, 0.30), "warm": (0.78, 0.60, 0.42), "warmwall": (0.70, 0.52, 0.38), "warmfloor": (0.55, 0.40, 0.28),
    "van": (0.80, 0.80, 0.82), "seat": (0.22, 0.22, 0.25), "dash": (0.18, 0.18, 0.20), "device": (0.25, 0.27, 0.30),
    "screen": (0.45, 0.95, 0.55), "rain": (0.70, 0.78, 0.88), "bulb": (0.70, 0.70, 0.66), "moth": (0.55, 0.50, 0.42),
    "winoff": (0.12, 0.13, 0.15), "winlit": (1.0, 0.82, 0.45), "sky": (0.04, 0.05, 0.08),
}
_MATS = {}


def mat(name, rgb=None):
    if name not in _MATS:
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*(rgb or PAL[name]), 1.0)
        _MATS[name] = m
    return _MATS[name]


def mesh_obj(name, verts, faces, m=None, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if m:
        o.data.materials.append(m if isinstance(m, bpy.types.Material) else mat(m))
    if parent:
        o.parent = parent
    return o


def box(name, x0, x1, y0, y1, z0, z1, m, parent=None):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh_obj(name, v, f, m, parent)


def cbox(name, c, s, m, parent=None):
    return box(name, c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2, c[2] - s[2] / 2,
               c[2] + s[2] / 2, m, parent)


def cyl_pts(r, h, seg, z0, center, r2, axis):
    r2 = r if r2 is None else r2
    pts = []
    for zz, rr in ((z0, r), (z0 + h, r2)):
        for j in range(seg):
            a, b = rr * math.cos(2 * math.pi * j / seg), rr * math.sin(2 * math.pi * j / seg)
            p = {"z": (a, b, zz), "y": (a, zz, b), "x": (zz, a, b)}[axis]
            pts.append((center[0] + p[0], center[1] + p[1], center[2] + p[2]))
    return pts


def cyl(name, r, h, m, seg=16, z0=0.0, center=(0, 0, 0), r2=None, axis="z", parent=None):
    v = cyl_pts(r, h, seg, z0, center, r2, axis)
    f = [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))]
    f += [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    return mesh_obj(name, v, f, m, parent)


def sphere(name, r, m, center=(0, 0, 0), seg=10, ring=6, sx=1.0, sy=1.0, sz=1.0, parent=None):
    v, f = [], []
    for i in range(ring + 1):
        th = math.pi * i / ring
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            v.append((center[0] + r * sx * math.sin(th) * math.cos(ph), center[1] + r * sy * math.sin(th) * math.sin(ph),
                      center[2] + r * sz * math.cos(th)))
    for i in range(ring):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            f.append((a, b, b + seg, a + seg))
    return mesh_obj(name, v, f, m, parent)


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


def origin_at(o, p):
    """move an object's origin to world point p without moving its geometry (pivots for hinges)"""
    p = Vector(p)
    o.data.transform(Matrix.Translation(-p))
    o.location = p


def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def ease(u):                        # an ease of an ease: a slow start, a quick rush, a long soft landing (C28)
    return smooth01(smooth01(u))


EASE_ACC = 18.8                     # peak |ease''| (per unit time squared)
SMOOTH_ACC = 5.8                    # peak |smooth01''|
TURN_ACC = 0.58                     # deg/frame^2 a turn may accelerate (camfeel's limit is 0.6): big turns take longer


def turn_frames(deg):
    """the shortest eased move that turns the view by deg without a jerky turn (C28: turns further take longer)"""
    return int(math.ceil(math.sqrt(EASE_ACC * deg / TURN_ACC)))


def yaw_pitch(d):
    return math.atan2(d.x, d.y), math.asin(max(-1.0, min(1.0, d.z / d.length)))


def ramp_dist(k, w=15.0):
    """distance (in frames at full speed) covered k frames after a move settles, speed easing in over w frames"""
    if k <= 0:
        return 0.0
    if k >= w:
        return k - w / 2
    x = k / w
    return w * (x ** 6 - 3 * x ** 5 + 2.5 * x ** 4)


def kscale(o, f, s, interp="BEZIER"):
    key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), interp)


def bake(o, f0, f1, step=1, loc=None, rot=None, scl=None):
    for f in list(range(f0, f1 + 1, step)) + ([f1] if (f1 - f0) % step else []):
        if loc:
            key(o, "location", f, tuple(loc(f)), "LINEAR")
        if rot:
            key(o, "rotation_euler", f, tuple(rot(f)), "LINEAR")
        if scl:
            s = scl(f)
            key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), "LINEAR")


def puff(name, loc, f0, r=0.05, rise=0.25, life=40, m="dust"):
    """a little cloud of dust or steam: swells from nothing as it lifts, then thins out and is gone (C1, C10)"""
    o = sphere(name, r, m, seg=8, ring=5, sz=0.7)
    x, y, z = loc
    bake(o, max(1, f0 - 2), f0 + life + 2, 2,
         loc=lambda f: (x + 0.04 * math.sin(max(0, f - f0) * 0.11), y, z + rise * smooth01((f - f0) / life) ** 0.7),
         scl=lambda f: HIDE if f <= f0 or f >= f0 + life else
         max(1e-4, math.sin(math.pi * (f - f0) / life) ** 0.8 * (0.6 + 0.6 * (f - f0) / life)))
    kscale(o, 1, HIDE, "CONSTANT")
    return o


def join(name, objs):
    """join meshes into one object (keeps materials), so a prop counts as one piece for QA and the outliner"""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    return o


# ------------------------------------------------------------------ the set (house faces -y; street at y = -14)
HALL = (-0.9, 0.9, 0.0, 3.2)                    # hall x0, x1, y0, y1
KIT = (-2.7, 2.7, 3.2, 8.7)                     # kitchen (and the identical basement) x0, x1, y0, y1
HATCH = (0.9, 1.7, 4.6, 6.2)                    # floor opening by the fridge; stairs run down to the north
STEPS, RISE, RUN = 11, 0.26, 0.24
METER = (1.55, -0.15, F + 1.05)                 # gas meter on the facade, right of the door (dial centre)
DOOR_W, DOOR_H = 0.9, 2.1
VAN = (-0.5, -13.0)                             # van cab centre
SEAT = (0.05, -13.05, Z0 + 1.0)                 # passenger seat cushion top (the fifth plate)
DRIVER = (-0.95, -13.05, Z0 + 1.42)             # bodycam in the van (seated chest)


class Scene:
    # ---- ground, street, sky
    def world(self):
        scene = bpy.context.scene
        w = bpy.data.worlds.new("World")
        w.color = PAL["sky"]
        scene.world = w
        sh = scene.display.shading
        sh.light, sh.color_type, sh.background_type = "STUDIO", "MATERIAL", "WORLD"
        sh.show_cavity, sh.cavity_type = True, "WORLD"
        sh.show_shadows, sh.shadow_intensity = True, 0.35
        sh.show_object_outline = True
        sh.object_outline_color = (0.05, 0.05, 0.07)
        # the world's base (QA void rays land here), with a pit for the basement under the house footprint
        for i, (x0, x1, y0, y1) in enumerate(((-60, -4, -60, 60), (4, 60, -60, 60), (-4, 4, -60, -0.06), (-4, 4, 9, 60))):
            box(f"Plinth{i}", x0, x1, y0, y1, 0.0, Z0, "ground")         # (the front strip stops inside the facade)
        box("PlinthPit", -4, 4, 0, 9, 0.0, B - 0.2, "ground")
        for i, (x0, x1, y0, y1) in enumerate(((-9, -4, -7, 12), (4, 9, -7, 12), (-4, 4, -7, -0.06), (-4, 4, 9, 12))):
            box(f"Lawn{i}", x0, x1, y0, y1, Z0, Z0 + 0.02, "grass")
        box("Road", -60, 60, -18.5, -10.0, Z0, Z0 + 0.01, "road")
        box("Path", -0.6, 0.6, -7.0, -2.9, Z0 + 0.026, Z0 + 0.045, "deck")
        for i, (x0, x1) in enumerate(((-30, -12), (12, 30))):        # neighbours far down the street, dark
            box(f"Neighbour{i}", x0, x1, 0, 10, Z0, Z0 + 6, "winoff")
        # far tree line / hills behind everything, so no look ever ends in empty sky at eye level
        for i in range(14):
            a = 2 * math.pi * i / 14
            box(f"Treeline{i}", 40 * math.cos(a) - 8, 40 * math.cos(a) + 8, 40 * math.sin(a) - 8, 40 * math.sin(a) + 8,
                Z0, Z0 + rnd.uniform(7, 12), "grass")

    # ---- the house shell: facade with door, porch, meter, windows; side and back walls; roof
    def house(self):
        x0, x1, d, h = -4.0, 4.0, 9.0, 5.8
        dz0, dz1 = F, F + DOOR_H
        hx = DOOR_W / 2
        # facade split round the door opening and five windows (window glass sits 2 cm proud of the wall)
        wins = [(-2.7, -1.7, F + 0.9, F + 2.2), (1.9, 2.9, F + 0.9, F + 2.2),
                (-2.9, -1.9, F + 3.2, F + 4.4), (-0.5, 0.5, F + 3.2, F + 4.4), (1.9, 2.9, F + 3.2, F + 4.4)]
        box("FacadeL", x0 - 0.006, -hx, -0.12, 0.0, Z0 - 0.3, Z0 + h, "wall")   # sunk 30 cm into the ground (C2)
        box("FacadeR", hx, x1 + 0.006, -0.12, 0.0, Z0 - 0.3, Z0 + h, "wall")
        box("FacadeTop", -hx, hx, -0.12, 0.0, dz1, Z0 + h, "wall")
        box("FacadeBase", -hx, hx, -0.12, 0.0, Z0 - 0.3, F - 0.003, "wall")
        self.windows = []
        for i, (a, b, c, e) in enumerate(wins):
            m = bpy.data.materials.new(f"Win{i}")
            m.diffuse_color = (*PAL["winoff"], 1)
            self.windows.append((box(f"Window{i}", a, b, -0.15, -0.13, c, e, m), m))
        box("SideL", x0, x0 + 0.12, 0.0, d, Z0, Z0 + h, "wall")
        box("SideR", x1 - 0.12, x1, 0.0, d, Z0, Z0 + h, "wall")
        box("Back", x0, x1, d - 0.12, d, Z0, Z0 + h, "wall")
        mesh_obj("Roof", [(x0 - 0.3, -0.6, Z0 + h), (x1 + 0.3, -0.6, Z0 + h), (x1 + 0.3, d / 2, Z0 + h + 2.6),
                          (x0 - 0.3, d / 2, Z0 + h + 2.6), (x0 - 0.3, d + 0.6, Z0 + h), (x1 + 0.3, d + 0.6, Z0 + h)],
                 [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)], "roof")
        # porch: deck, three steps, posts, roof slab, dead bulb with two moths
        box("PorchDeck", -2.0, 2.0, -2.0, -0.12, Z0 - 0.1, F, "deck")
        for i in range(3):
            box(f"PorchStep{i}", -1.0, 1.0, -2.0 - 0.3 * (i + 1), -2.0 - 0.3 * i, Z0 - 0.1, F - 0.1125 * (i + 1), "deck")
        for x in (-1.9, 1.9):
            box(f"PorchPost{x:+.0f}", x - 0.07, x + 0.07, -1.97, -1.83, F, F + 2.75, "trim")
        box("PorchRoof", -2.1, 2.1, -2.15, -0.12, F + 2.75, F + 2.88, "roof")
        box("BulbMount", -0.05, 0.05, -0.36, -0.12, F + 2.66, F + 2.72, "metal")
        piv = empty("BulbPivot", (0.0, -0.3, F + 2.66))
        self.bulb = sphere("PorchBulb", 0.07, "bulb", parent=piv)
        self.bulb.location = (0, 0, -0.12)
        cord = box("BulbCord", -0.006, 0.006, -0.006, 0.006, -0.06, 0.0, "metal", parent=piv)
        for f in range(1, FRAMES + 1, 2):
            a = 0.0
            for t0, amp in ((2.9, 0.42), (3.65, 0.2)):           # the gust (2.9 s), then a moth knocks it (3.65 s)
                t = (f - T(t0)) / FPS
                if t > 0:
                    a += amp * math.exp(-2.4 * t) * math.sin(2 * math.pi * t / 1.05) * smooth01(t / 0.08)
            key(piv, "rotation_euler", f, (a, 0.35 * a, 0), "LINEAR")
        # the porch light comes on by itself while we look back from the van (55.6 s)
        glow = sphere("PorchBulbGlow", 0.13, "winlit", parent=piv)
        glow.location = (0, 0, -0.12)
        glow["qa_ghost"] = True
        kscale(glow, 1, HIDE, "CONSTANT")
        kscale(glow, T(55.6), HIDE, "LINEAR")
        kscale(glow, T(55.6) + 3, 1.25)
        kscale(glow, T(55.6) + 8, 1.0)
        # a dead leaf skitters across the path in the wind (0.7 s)
        lf = mesh_obj("Leaf0", [(-0.035, -0.02, 0), (0.035, -0.02, 0), (0.03, 0.025, 0), (-0.03, 0.02, 0)], [(0, 1, 2, 3)], "wood")
        bake(lf, T(0.45) - 2, T(1.35) + 2, 1,
             loc=lambda f: (-0.7 + 1.6 * smooth01((f - T(0.45)) / 27), -4.6 + 0.35 * smooth01((f - T(0.45)) / 27),
                            Z0 + 0.06 + 0.12 * math.sin(math.pi * min(1, max(0, (f - T(0.45)) / 27)))),
             rot=lambda f: (0, 0, 2.5 * smooth01((f - T(0.45)) / 27)))
        for i in range(2):
            m = cbox(f"Moth{i}", (0, 0, 0), (0.03, 0.02, 0.008), "moth")
            r, w, ph = 0.16 + 0.06 * i, 2 * math.pi * (1.4 + 0.5 * i), i * 2.1
            bake(m, 1, CUT, 2, loc=lambda f, r=r, w=w, ph=ph: (r * math.cos(w * f / FPS + ph), -0.3 + r * math.sin(w * f / FPS + ph),
                                                             F + 2.55 + 0.06 * math.sin(3.1 * f / FPS + ph)))
        # door frame + door (hinged on its left edge, swings in), with a glass window in its upper half
        box("DoorFrameL", -hx - 0.06, -hx + 0.008, -0.14, 0.02, F, dz1 - 0.014, "trim")   # reaching 8 mm into the
        box("DoorFrameR", hx - 0.008, hx + 0.06, -0.14, 0.02, F, dz1 - 0.014, "trim")     # opening (C2)
        box("DoorFrameT", -hx - 0.06, hx + 0.06, -0.14, 0.02, dz1 - 0.008, dz1 + 0.06, "trim")
        e = 0.024
        parts = [box("DoorLow", -hx + e, hx - e, -0.04, 0.0, F + 0.01, F + 1.2, "door"),
                 box("DoorTop", -hx + e, hx - e, -0.04, 0.0, F + 1.95, dz1 - e, "door"),
                 box("DoorStileL", -hx + e, -hx + 0.14, -0.04, 0.0, F + 1.2, F + 1.95, "door"),
                 box("DoorStileR", hx - 0.14, hx - e, -0.04, 0.0, F + 1.2, F + 1.95, "door"),
                 cyl("DoorKnob", 0.03, 0.06, "metal", 10, center=(hx - 0.1, -0.04, F + 1.0), axis="y", z0=-0.06)]
        self.door = join("Door", parts)
        origin_at(self.door, (-hx + e, -0.02, F))
        fp = empty("FlapPivot", Vector((0.0, -0.047, F + 0.93)) - self.door.location, parent=self.door)
        flap = box("DoorFlap", -0.12, 0.12, -0.003, 0.003, -0.03, 0.03, "metal", parent=fp)
        flap.location = (0, 0, -0.03)
        for f in range(1, T(17.0), 1):
            a = 0.0
            for t0 in (1.9, 2.45, 16.3):                # gusts; then the door swinging open rattles it
                t = (f - T(t0)) / FPS
                if t > 0:
                    a += -0.55 * math.exp(-5.0 * t) * abs(math.sin(2 * math.pi * t / 0.3)) * smooth01(t / 0.05)
            key(fp, "rotation_euler", f, (a, 0, 0), "LINEAR")
        EVENTS.extend([(T(1.9), "flap"), (T(2.45), "flap")])
        key(self.door, "rotation_euler", T(16.3), (0, 0, 0), "BEZIER")       # the glove pushes: unlocked, it swings in
        key(self.door, "rotation_euler", T(17.5), (0, 0, math.radians(104)), "BEZIER")
        # gas meter: a grey box on the facade with four dials; dial 3 ticks forward on "the meter moves"
        mx, my, mz = METER
        box("MeterPipe", mx - 0.03, mx + 0.03, -0.18, -0.112, Z0 + 0.3, mz - 0.35, "metal")
        box("MeterBox", mx - 0.26, mx + 0.26, -0.32, -0.12, mz - 0.36, mz + 0.24, "metal")
        self.needles = []
        for i in range(4):
            cx = mx - 0.18 + 0.12 * i
            cyl(f"MeterDial{i}", 0.05, 0.01, "dial", 20, center=(cx, -0.333, mz + 0.02), axis="y", z0=-0.005)
            hub = empty(f"MeterHub{i}", (cx, -0.346, mz + 0.02))
            hub.rotation_euler = (0, math.radians(rnd.uniform(-150, 150)), 0)
            n = box(f"MeterNeedle{i}", -0.004, 0.004, -0.004, 0.0, -0.021, 0.021, "needle", parent=hub)
            n.location = (0, 0, 0.021)
            self.needles.append(hub)
        # the fast dial (0) ticks on while we watch; dial 2 makes one loud tick on "the meter moves" (14.3 s)
        for i, ticks in ((0, (6.35, 7.0, 13.05, 13.7, 14.9)), (2, (14.25,))):
            hub = self.needles[i]
            a = hub.rotation_euler.y
            for t in ticks:
                key(hub, "rotation_euler", T(t), (0, a, 0), "LINEAR")
                a += math.radians(36)
                key(hub, "rotation_euler", T(t) + 2, (0, a + math.radians(3), 0), "LINEAR")
                key(hub, "rotation_euler", T(t) + 4, (0, a, 0), "LINEAR")
                EVENTS.append((T(t), "tick"))
        # mail: a knee-high pile of yellowed letters inside the door
        for i in range(26):
            w, dpt = rnd.uniform(0.18, 0.28), rnd.uniform(0.11, 0.16)
            z = F + 0.003 + 0.018 * i
            c = (rnd.uniform(-0.22, 0.24), rnd.uniform(0.4, 0.62), z + 0.008)
            o = cbox(f"Mail{i}", (0, 0, 0), (w, dpt, 0.012), "mail")
            o.location = c
            o.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), rnd.uniform(-0.6, 0.6))
            slip = {25: (8.7, (0.3, 0.9)), 24: (10.45, (-0.32, 0.86)), 23: (11.25, (0.05, 0.95))}.get(i)
            if slip:                                    # the pile is so high its top letters slide off (8.7 s, 10.5 s)
                t0, (ex, ey) = slip
                c0, r0 = Vector(c), Vector(o.rotation_euler)
                c1, r1 = Vector((ex, ey, F + 0.012)), Vector((0, 0, r0.z + 0.9))
                bake(o, T(t0) - 1, T(t0) + 16, 1,
                     loc=lambda f, c0=c0, c1=c1, t0=t0: c0.lerp(c1, min(1, max(0, (f - T(t0)) / 15)) ** 1.6)
                     + Vector((0, 0, 0.1 * math.sin(math.pi * min(1, max(0, (f - T(t0)) / 15))))),
                     rot=lambda f, r0=r0, r1=r1, t0=t0: r0.lerp(r1, smooth01((f - T(t0)) / 15)))

    # ---- interior: hall + kitchen (and its identical twin in the basement)
    def walls(self, tag, zf, h, m_wall, m_floor):
        k0, k1, ky0, ky1 = KIT
        hx0, hx1, hy0, hy1 = HALL
        t = 0.1
        if tag == "Up":
            box("HallWallL", hx0 - t, hx0, 0.0, hy1, zf, zf + h, m_wall)
            box("HallWallR", hx1, hx1 + t, 0.0, hy1, zf, zf + h, m_wall)
            box("HallFloor", hx0, hx1, 0.0, hy1, zf - 0.2, zf, "dust")
            box("HallCeil", hx0, hx1, 0.0, hy1, zf + h, zf + h + 0.1, m_wall)
            box("KitFrontL", k0, hx0, ky0 - t, ky0, zf, zf + h, m_wall)
            box("KitFrontR", hx1, k1, ky0 - t, ky0, zf, zf + h, m_wall)
            box("KitCeil", k0, k1, ky0, ky1, zf + h, zf + h + 0.1, m_wall)
            # kitchen floor in four pieces round the hatch opening (camera cranes through it)
            a0, a1, b0, b1 = HATCH
            box("KitFloorW", k0, a0, ky0, ky1, zf - 0.25, zf, "dust")
            box("KitFloorE", a1, k1, ky0, ky1, zf - 0.25, zf, "dust")
            box("KitFloorS", a0, a1, ky0, b0, zf - 0.25, zf, "dust")
            box("KitFloorN", a0, a1, b1, ky1, zf - 0.25, zf, "dust")
        else:
            box("BaseFront", k0, k1, ky0 - t, ky0, zf, zf + h, m_wall)
            box("BaseFloor", k0, k1, ky0, ky1, zf - 0.2, zf, m_floor)
        box(f"{tag}WallW", k0 - t, k0, ky0, ky1, zf, zf + h, m_wall)
        box(f"{tag}WallE", k1, k1 + t, ky0, ky1, zf, zf + h, m_wall)
        box(f"{tag}WallN", k0, k1, ky1, ky1 + t, zf, zf + h, m_wall)

    def kitchen(self, tag, zf, warm):
        """the same kitchen twice: tag Up at floor F (cold, dusty), tag Base at floor B (warm, lit, dinner served)"""
        mw, mf = ("warm", "warmfloor") if warm else ("stove", "floor")
        wood = "warm" if warm else "wood"
        o = {}
        # stove on the east wall, four burners
        sx0, sx1, sy0, sy1 = 2.05, 2.7, 6.6, 7.3
        parts = [box(f"{tag}StoveBody", sx0, sx1, sy0, sy1, zf, zf + 0.9, "stove" if not warm else "warm"),
                 box(f"{tag}StoveBack", sx1 - 0.08, sx1, sy0, sy1, zf + 0.9, zf + 1.15, "stove" if not warm else "warm"),
                 box(f"{tag}OvenDoor", sx0 - 0.02, sx0, sy0 + 0.08, sy1 - 0.08, zf + 0.12, zf + 0.7, "metal")]
        for i, (bx, by) in enumerate(((2.25, 6.78), (2.25, 7.12), (2.5, 6.78), (2.5, 7.12))):
            parts.append(cyl(f"{tag}Burner{i}", 0.08, 0.02, "metal", 14, z0=zf + 0.9, center=(bx, by, 0)))
        o["stove"] = join(f"{tag}Stove", parts)
        # table + four chairs (W, E, S, N of the table)
        tx, ty = -0.9, 6.9
        parts = [box(f"{tag}TableTop", tx - 0.7, tx + 0.7, ty - 0.45, ty + 0.45, zf + 0.72, zf + 0.77, wood)]
        for sx in (-1, 1):
            for sy in (-1, 1):
                parts.append(box(f"{tag}Leg{sx}{sy}", tx + sx * 0.63 - 0.03, tx + sx * 0.63 + 0.03, ty + sy * 0.38 - 0.03,
                                 ty + sy * 0.38 + 0.03, zf, zf + 0.72, wood))
        o["table"] = join(f"{tag}Table", parts)
        o["chairs"] = []
        for i, (cx, cy, rot) in enumerate(((tx - 0.95, ty, 0), (tx + 0.95, ty, math.pi), (tx, ty - 0.75, math.pi / 2),
                                           (tx, ty + 0.75, -math.pi / 2))):
            parts = [box(f"{tag}ChSeat{i}", -0.21, 0.21, -0.21, 0.21, 0.42, 0.46, wood),
                     box(f"{tag}ChBack{i}", -0.21, -0.17, -0.21, 0.21, 0.46, 0.95, wood)]
            for lx in (-0.18, 0.18):
                for ly in (-0.18, 0.18):
                    parts.append(box(f"{tag}ChLeg{i}{lx}{ly}", lx - 0.02, lx + 0.02, ly - 0.02, ly + 0.02, 0, 0.42, wood))
            c = join(f"{tag}Chair{i}", parts)
            origin_at(c, (-0.19, 0, 0))                     # pivot on the back legs (it rocks on them)
            c.location = (cx - 0.19 * math.cos(rot), cy - 0.19 * math.sin(rot), zf)
            c.rotation_euler = (0, 0, rot)
            o["chairs"].append(c)
        # fridge beside the hatch, wall clock on the north wall, counter on the west wall
        o["fridge"] = box(f"{tag}Fridge", 1.95, 2.7, 4.7, 5.45, zf, zf + 1.8, "fridge" if not warm else "warm")
        box(f"{tag}Counter", -2.7, -2.1, 4.0, 6.0, zf, zf + 0.9, "stove" if not warm else "warm")
        cx, cz = -0.9, zf + 2.0
        face = cyl(f"{tag}ClockFace", 0.2, 0.04, "dial", 24, center=(cx, KIT[3] - 0.01, cz), axis="y", z0=-0.04)
        rim = cyl(f"{tag}ClockRim", 0.22, 0.03, wood, 24, center=(cx, KIT[3] - 0.005, cz), axis="y", z0=-0.03)
        hands = [box(f"{tag}ClockH{i}", -0.008, 0.008, -0.002, 0.0, 0.0, L, "ink") for i, L in enumerate((0.11, 0.16))]
        for hnd, ang in zip(hands, (-1.2, 2.3)):
            hnd.location = (cx, KIT[3] - 0.052, cz)
            hnd.rotation_euler = (0, ang, 0)
        case = box(f"{tag}ClockCase", cx - 0.09, cx + 0.09, KIT[3] - 0.05, KIT[3] - 0.01, cz - 0.75, cz - 0.2, wood)
        o["clock"] = join(f"{tag}Clock", [face, rim, case] + hands)
        hub = empty(f"{tag}SecHub", (cx, KIT[3] - 0.062, cz))
        hub.rotation_euler = (0, 0.4, 0)
        sec = box(f"{tag}SecHand", -0.003, 0.003, -0.002, 0.0, -0.075, 0.075, "needle", parent=hub)
        sec.location = (0, 0, 0.075)
        o["sechub"] = hub
        pend = join(f"{tag}Pendulum", [box(f"{tag}PendRod", -0.006, 0.006, -0.004, 0.0, -0.42, 0.0, "metal"),
                                       cyl(f"{tag}PendBob", 0.04, 0.012, "metal", 16, center=(0, 0, -0.45), axis="y",
                                           z0=-0.006)])
        pend.location = (cx, KIT[3] - 0.06, cz - 0.24)
        o["pendulum"] = pend
        return o

    def interior(self):
        self.walls("Up", F, 2.7, "wallin", "dust")
        self.up = self.kitchen("Up", F, False)
        self.walls("Base", B, 2.6, "warmwall", "warmfloor")
        self.base = self.kitchen("Base", B, True)
        # stairs down from the hatch, northward
        a0, a1, b0, _ = HATCH
        for k in range(1, STEPS + 1):
            box(f"Step{k}", a0 + 0.02, a1 - 0.02, b0 + RUN * (k - 1), b0 + RUN * k, F - RISE * k - 0.05, F - RISE * k, "wood")
        # hatch lid: hinged on its east edge (by the fridge), flush with the boards
        self.lid = box("HatchLid", a0 + 0.01, a1 - 0.01, b0 + 0.01, HATCH[3] - 0.01, F + 0.006, F + 0.04, "wood")
        origin_at(self.lid, (a1 - 0.01, (b0 + HATCH[3]) / 2, F + 0.006))
        key(self.lid, "rotation_euler", T(28.05), (0, 0, 0), "BEZIER")
        key(self.lid, "rotation_euler", T(28.95), (0, math.radians(-100), 0), "BEZIER")      # lifted, leans on the fridge
        key(self.lid, "rotation_euler", T(48.75), (0, math.radians(-100), 0), "BEZIER")
        key(self.lid, "rotation_euler", T(49.05), (0, 0, 0), "BEZIER")                         # drops shut (thud 49.05)
        EVENTS.append((T(49.05), "thud"))
        base = Vector(self.lid.location)
        for t in (26.1, 26.75, 27.35):                  # each tick under the floor knocks the lid up a little
            key(self.lid, "location", T(t), tuple(base), "LINEAR")
            key(self.lid, "location", T(t) + 1, tuple(base + Vector((0, 0, 0.014))), "LINEAR")
            key(self.lid, "location", T(t) + 4, tuple(base), "BEZIER")
            EVENTS.append((T(t), "knock"))
            puff(f"DustLid{t:.0f}{int(t * 10) % 10}", ((a0 + a1) / 2 - 0.25, (b0 + HATCH[3]) / 2, F + 0.06), T(t) + 1,
                 r=0.04, rise=0.15, life=26)
        puff("DustLidUp", (a0 + 0.1, (b0 + HATCH[3]) / 2, F - 0.1), T(28.95), r=0.06, rise=-0.3, life=36)   # dust falls in
        puff("DustLidShut", ((a0 + a1) / 2, b0 - 0.25, F + 0.08), T(49.05), r=0.08, rise=0.3, life=34)
        puff("DustLidFall", (a1 + 0.05, (b0 + HATCH[3]) / 2, F + 0.7), T(48.75), r=0.05, rise=-0.4, life=24)
        # the basement: the clock ticks (1 s grid), the stove is lit, four plates steam, a chair still rocks
        p = self.base["pendulum"]
        for f in range(T(34.8), FRAMES + 1, 3):
            ph = (f - T(34.8)) / FPS
            key(p, "rotation_euler", f, (0, math.radians(9) * math.sin(math.pi * ph), 0), "LINEAR")
        hub = self.base["sechub"]
        a = hub.rotation_euler.y
        for k in range(12):                             # the ticking we heard: one tick a second (34.8 s on)
            f0 = T(34.8) + FPS * k
            key(hub, "rotation_euler", f0, (0, a, 0), "LINEAR")
            a += math.radians(6 * 4)                    # (drawn 4x the real step, so the tick reads on a phone)
            key(hub, "rotation_euler", f0 + 2, (0, a, 0), "LINEAR")
        # a pot on the back burner, its lid rattling on the boil
        cyl("BasePot", 0.11, 0.14, "metal", 16, z0=B + 0.925, center=(2.25, 7.12, 0))
        pl = cyl("BasePotLid", 0.115, 0.012, "metal", 16, z0=0.0, center=(0, 0, 0))
        pl.location = (2.25, 7.12, B + 1.07)
        for t in (39.95, 40.75, 41.5):
            key(pl, "location", T(t), (2.25, 7.12, B + 1.07), "LINEAR")
            key(pl, "location", T(t) + 1, (2.25, 7.12, B + 1.088), "LINEAR")
            key(pl, "location", T(t) + 4, (2.25, 7.12, B + 1.07), "BEZIER")
            EVENTS.append((T(t), "rattle"))
        self.flames = []
        for i in range(5):
            fl = cyl(f"Flame{i}", 0.018, 0.07, "flame", 6, r2=0.002, center=(0, 0, 0))
            a = 2 * math.pi * i / 5
            fl.location = (2.25 + 0.06 * math.cos(a), 6.78 + 0.06 * math.sin(a), B + 0.92)
            bake(fl, 1, FRAMES, 3, scl=lambda f, i=i: (1, 1, 0.8 + 0.25 * math.sin(f * 0.9 + i * 1.7)))
            self.flames.append(fl)
        tx, ty = -0.9, 6.9
        self.plates = []
        for i, (px, py) in enumerate(((tx - 0.45, ty), (tx + 0.45, ty), (tx, ty - 0.27), (tx, ty + 0.27))):
            pl = cyl(f"Plate{i}", 0.12, 0.015, "plate", 20, z0=B + 0.77, center=(px, py, 0))
            fd = sphere(f"Food{i}", 0.07, "food", center=(px, py, B + 0.8), sz=0.4)
            self.plates.append(join(f"Plate{i}", [pl, fd]))
            self.steam(f"Steam{i}", (px, py, B + 0.83), T(34.0), FRAMES, seed=i)
        ch = self.base["chairs"][1]                                  # east chair: pushed back, rocking to a stop
        x, y, z = ch.location
        ch.location = (x + 0.36, y + 0.08, z)
        ch.rotation_euler = (0, 0, math.pi + 0.3)
        key(ch, "location", T(45.4), (x + 0.36, y + 0.08, z), "LINEAR")      # it scrapes back the last few cm
        key(ch, "location", T(45.4) + 6, (x + 0.42, y + 0.1, z), "BEZIER")
        key(ch, "location", T(46.95), (x + 0.42, y + 0.1, z), "LINEAR")      # and creeps once more as it rocks
        key(ch, "location", T(46.95) + 3, (x + 0.45, y + 0.11, z), "BEZIER")
        EVENTS.append((T(45.4), "scrape"))
        for f in range(1, FRAMES + 1, 2):
            t = (f - T(45.4)) / FPS
            amp = 0.0 if t < 0 else 0.11 * math.exp(-t * 1.6) * (1 - smooth01((t - 2.0) / 0.4))
            key(ch, "rotation_euler", f, (0, -amp * abs(math.sin(math.pi * 1.6 * t)) if t >= 0 else 0.0, math.pi + 0.3),
                "LINEAR")
        # dust motes drifting in the hall (ambient)
        for g, (xa, xb, za, zb) in enumerate(((-0.85, -0.45, 0.4, 2.3), (0.45, 0.85, 0.4, 2.3), (-0.4, 0.4, 1.85, 2.4))):
            motes = [cbox(f"DustMote{g}_{i}", (rnd.uniform(xa, xb), rnd.uniform(0.4, 2.5), F + rnd.uniform(za, zb)),
                          (0.008, 0.008, 0.008), "steam") for i in range(14)]
            d = join(f"DustMotes{g}", motes)
            bake(d, 1, CUT, 6, loc=lambda f, g=g: (0.04 * math.sin(f / 70 + g), 0.04 * math.sin(f / 53 + 1), 0.03 * math.sin(f / 41)))

    def steam(self, name, p, f0, f1, seed=0, n=3):
        """puffs rise off hot food, grow, thin out and are gone before they start again (C1)"""
        r = random.Random(seed)
        for k in range(n):
            s = sphere(f"{name}_{k}", 0.035, "steam", seg=8, ring=5)
            per, ph = 1.6, k / n
            dx, dy = r.uniform(-0.02, 0.02), r.uniform(-0.02, 0.02)

            def loc(f, ph=ph, dx=dx, dy=dy, per=per):
                u = ((f - f0) / (per * FPS) + ph) % 1.0
                return (p[0] + dx * u * 4 + 0.03 * math.sin(6 * u), p[1] + dy * u * 4, p[2] + 0.32 * u)

            def scl(f, ph=ph, per=per):
                if f < f0:
                    return HIDE
                u = ((f - f0) / (per * FPS) + ph) % 1.0
                return max(1e-4, math.sin(math.pi * u) ** 1.5 * (0.6 + 0.8 * u))

            bake(s, max(1, f0 - 2), f1, 2, loc=loc, scl=scl)

    # ---- rain: a vertically repeating sheet that slides down and steps back up by one period (seamless)
    def rain(self):
        for name, (x0, x1, y0, y1, z0, z1) in (("RainPorch", (-4, 4, -5.5, -2.2, Z0, Z0 + 4.5)),
                                               ("RainVan", (-4, 3, -11.6, -7.0, Z0, Z0 + 4.0))):
            P = 1.2
            v, f = [], []
            for _ in range(int((x1 - x0) * (y1 - y0) * 6)):
                x, y, z = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(0, P)
                for k in range(int((z1 - z0) / P) + 2):
                    zz = z0 + z + k * P
                    i = len(v)
                    v += [(x, y, zz), (x + 0.004, y, zz), (x + 0.004, y, zz + 0.18), (x, y, zz + 0.18)]
                    f.append((i, i + 1, i + 2, i + 3))
            o = mesh_obj(name, v, f, "rain")
            for fr in range(1, FRAMES + 1):
                key(o, "location", fr, (0, 0, -((fr * 8.0 / FPS) % P)), "LINEAR")

    # ---- the van cab (parked across the street, facing the house)
    def van(self):
        vx, vy = VAN
        zf = Z0 + 0.6
        box("VanFloor", vx - 0.95, vx + 0.95, vy - 0.55, vy + 0.95, Z0 + 0.35, zf, "van")
        box("VanRoof", vx - 0.95, vx + 0.95, vy - 0.55, vy + 0.95, zf + 1.45, zf + 1.5, "van")
        box("VanBulkhead", vx - 0.95, vx + 0.95, vy - 0.6, vy - 0.55, zf, zf + 1.45, "van")
        for s, x in (("L", vx - 0.95), ("R", vx + 0.95)):
            box(f"VanDoor{s}", x - 0.04, x + 0.04 if s == "L" else x + 0.04, vy - 0.55, vy + 0.95, zf, zf + 0.62, "van")
            box(f"VanPillarB{s}", x - 0.04, x + 0.04, vy - 0.55, vy - 0.45, zf + 0.62, zf + 1.45, "van")
            box(f"VanPillarA{s}", x - 0.04, x + 0.04, vy + 0.9, vy + 1.0, zf + 0.62, zf + 1.45, "van")
        box("VanDash", vx - 0.905, vx + 0.905, vy + 0.55, vy + 0.94, zf + 0.35, zf + 0.615, "dash")
        box("VanScreenBase", vx - 0.95, vx + 0.95, vy + 0.95, vy + 1.0, zf + 0.6, zf + 0.66, "van")
        box("VanScreenTop", vx - 0.95, vx + 0.95, vy + 0.9, vy + 1.0, zf + 1.38, zf + 1.45, "van")
        box("VanHood", vx - 0.95, vx + 0.95, vy + 1.0, vy + 2.2, Z0 + 0.6, zf + 0.6, "van")
        for s, sx in (("D", DRIVER[0]), ("P", SEAT[0])):
            box(f"Seat{s}Cushion", sx - 0.26, sx + 0.26, vy - 0.35, vy + 0.15, zf, SEAT[2] - 0.01, "seat")
            box(f"Seat{s}Back", sx - 0.26, sx + 0.26, vy - 0.5, vy - 0.36, SEAT[2], SEAT[2] + 0.55, "seat")
        w = cyl("VanWheel", 0.19, 0.03, "dash", 20, center=(DRIVER[0], vy + 0.45, zf + 0.62), axis="y", z0=0.0)
        w.rotation_euler = (math.radians(-35), 0, 0)
        # wipers sweep every 1.4 s (ambient)
        for i, x in enumerate((vx - 0.7, vx + 0.1)):
            wp = box(f"Wiper{i}", -0.008, 0.008, -0.01, 0.01, 0.0, 0.62, "dash")
            wp.location = (x, vy + 1.03, zf + 0.66)
            bake(wp, CUT - 2, FRAMES, 2, rot=lambda f: (math.radians(-35), -1.3 * (0.5 - 0.5 * math.cos(2 * math.pi * f / (1.4 * FPS))) + 0.1, 0))
        # the fifth plate on the passenger seat, steaming
        pl = cyl("FifthPlateDish", 0.12, 0.015, "plate", 20, z0=SEAT[2], center=(SEAT[0], SEAT[1] + 0.02, 0))
        fd = sphere("FifthFood", 0.07, "food", center=(SEAT[0], SEAT[1] + 0.02, SEAT[2] + 0.035), sz=0.4)
        self.fifth = join("FifthPlate", [pl, fd])
        self.steam("FifthSteam", (SEAT[0], SEAT[1] + 0.02, SEAT[2] + 0.06), CUT, FRAMES, seed=9)
        # the handheld meter reader, lying on the driver's lap until the glove lifts it
        dev = join("Device", [box("DevBody", -0.05, 0.05, -0.09, 0.09, -0.015, 0.015, "device"),
                              box("DevScreen", -0.04, 0.04, -0.02, 0.07, 0.015, 0.018, "screen")])
        self.device = dev
        bar = box("DeviceReading", -0.03, 0.03, -0.006, 0.006, 0.0, 0.004, "ink", parent=dev)
        for k, t in enumerate((51.95, 52.95)):
            key(bar, "location", T(t), (0, 0.03 * k - 0.005, 0.022), "LINEAR")
            key(bar, "location", T(t) + 1, (0, 0.03 * (k + 1) - 0.005, 0.022), "LINEAR")
            EVENTS.append((T(t), "beep"))
        key(bar, "location", 1, (0.0, -0.005, 0.022), "CONSTANT")
        # windows light up, one after another, as we look back at the house (C10: each ramps over 6 frames)
        for i, (o, m) in enumerate(self.windows):
            f0 = T(54.2) + 4 * i
            m.diffuse_color = (*PAL["winoff"], 1)
            m.keyframe_insert("diffuse_color", frame=f0)
            m.diffuse_color = (*PAL["winlit"], 1)
            m.keyframe_insert("diffuse_color", frame=f0 + 6)
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            c = sum(bb, Vector()) / 8
            gl = cbox(f"WinGlow{i}", (0, 0, 0), (1.0, 0.01, 1.2), "winlit")
            gl.location = (c.x, -0.165, c.z)
            gl["qa_ghost"] = True
            kscale(gl, 1, HIDE, "CONSTANT")
            kscale(gl, f0, HIDE, "LINEAR")
            kscale(gl, f0 + 6, (1.08, 1, 1.08))

    # ---- props in the hand: the glove, the plan
    def hand(self):
        sleeve = cyl("GloveSleeve", 0.05, 0.2, "sleeve", 12, center=(0, 0, 0), axis="y", z0=-0.24)
        palm = cbox("GlovePalm", (0, 0.04, 0), (0.09, 0.1, 0.035), "glove")
        fingers = [cbox(f"GloveFinger{i}", (-0.03 + 0.02 * i, 0.12, 0.0), (0.016, 0.07, 0.018), "glove") for i in range(4)]
        thumb = cbox("GloveThumb", (0.055, 0.06, 0.0), (0.018, 0.05, 0.018), "glove")
        self.glove = join("Glove", [sleeve, palm, thumb] + fingers)
        pl = [box("PlanSheet", -0.15, 0.15, -0.002, 0.0, -0.21, 0.21, "paper")]
        for i, (x0, x1, z0, z1) in enumerate(((-0.12, 0.12, 0.12, 0.125), (-0.12, 0.12, -0.12, -0.115),
                                              (-0.12, -0.115, -0.12, 0.125), (0.115, 0.12, -0.12, 0.125),
                                              (-0.02, -0.015, -0.12, 0.125), (-0.12, 0.12, 0.0, 0.005))):
            pl.append(box(f"PlanLine{i}", x0, x1, -0.004, -0.002, z0, z1, "ink"))
        self.plan = join("Plan", pl)

    # ------------------------------------------------------------------ the bodycam
    def shots(self):
        """(start s, frames, position, look-at, lens, drift, kind): one eased move each (kind "hook": already under
        way at frame 1; "cut": a hard cut). A move that turns far is lengthened (turn_frames) and later moves wait."""
        door = Vector((0.0, -0.02, F + 0.95))          # the lower door panel (the hook's aim stays on wood, not glass)
        bulb = Vector((0.0, -0.22, F + 1.4))            # step back: the whole door and the bulb above it
        mtr = Vector((METER[0], -0.4, METER[2] - 0.05))
        mail = Vector((0.0, 0.5, F + 0.2))
        hatch = Vector((1.3, 5.4, F))
        tbl, clk = Vector((-0.9, 7.55, B + 1.3)), Vector((-0.9, 7.9, B + 1.5))
        S = [   # times on the 44.2 s cut (Audio's tight re-cut): one shot per phrase, 1.3-2.5 s each
            (0.0, 1, (0.35, -9.4, Z0 + 1.45), door, 24, 1, "cut"),        # frame 1: the house, far down the path
            (0.03, 40, (0.1, -1.3, F + 1.35), door, 26, 1, "hook"),       # C24 hook: one fast push up to the door
            (1.45, 36, (-0.15, -1.95, F + 1.35), bulb, 24, 1, ""),        # step back: the door and the dead porch bulb
            (2.75, 40, (1.0, -1.35, F + 1.3), mtr, 26, 1, ""),            # 2 "I read gas meters" (the glove wipes it)
            (4.25, 18, (1.45, -1.1, F + 1.15), mtr, 28, 0.6, ""),         #   push in on the dials
            (4.95, 40, (0.02, -0.34, F + 1.78), mail, 26, 0.25, ""),      # 3 the mail pile through the door glass
            (6.75, 18, None, Vector((0.25, 0.85, F)), 30, 0.25, ""),      #   to the letter that just slid off
            (7.85, 40, (1.42, -1.2, F + 1.15), mtr, 28, 0.6, ""),         # 4 "the meter moves": back to it
            (9.6, 20, (1.5, -1.05, F + 1.1), mtr, 30, 0.3, ""),           #   (loud dial tick at 9.5)
            (10.55, 26, (0.2, -1.15, F + 1.3), Vector((0.0, -0.02, F + 1.05)), 26, 0.5, ""),   # 5 "So I went in"
            (12.1, 28, (0.0, 0.95, F + 1.35), Vector((0.0, 3.4, F + 0.3)), 24, 1, ""),         #   through the doorway
            (13.1, 26, (0.05, 1.7, F + 1.35), Vector((0.0, 2.9, F)), 24, 1, ""),               # 6 dust on the floor
            (14.15, 22, (0.08, 2.3, F + 1.35), Vector((0.05, 3.9, F)), 24, 1, ""),             #   no footprints ahead
            (14.95, 28, (0.12, 2.75, F + 1.35), Vector((0.15, 3.05, F)), 22, 0.5, ""),         #   except mine
            (15.95, 40, (1.15, 5.5, F + 1.35), Vector((2.3, 6.95, F + 0.9)), 26, 1, ""),       # 7 the cold stove
            (17.4, 18, (1.35, 6.15, F + 1.3), Vector((2.3, 6.8, F + 0.95)), 30, 0.5, ""),      #   glove over the burner
            (18.2, 34, (1.0, 4.0, F + 1.35), hatch, 24, 1, ""),           #   "under the floor": the lid knocks
            (19.95, 22, (1.08, 4.15, F + 1.33), Vector((1.45, 5.4, F - 0.05)), 26, 1, ""),   # 8 the hatch by the fridge
            (20.8, 26, (1.3, 4.2, F + 1.3), Vector((1.4, 5.6, F - 0.3)), 24, 0.5, ""),         #   over it, look down
            (21.75, 18, (1.3, 4.32, F + 1.25), Vector((1.3, 6.4, B + 0.6)), 24, 0.5, ""),      #   stairs going down
            (22.5, 28, (1.25, 4.28, F + 1.3), Vector((1.25, 4.8, F + 1.15)), 24, 0.3, ""),     # 9 the plan, held up
            (24.2, 20, (1.25, 4.36, F + 1.3), Vector((1.25, 4.8, F + 1.13)), 26, 0.3, ""),
            (25.3, 40, (1.3, 5.3, F - 0.42), Vector((-0.8, 7.1, B + 0.8)), 24, 0.0, ""),       # 10 crane down the stairs
            (26.9, 24, (1.3, 5.35, F - 0.44), tbl, 26, 0.0, ""),           #   same table, same clock
            (28.0, 20, (1.3, 5.4, F - 0.46), clk, 30, 0.0, ""),            #   (push in on the clock)
            (28.85, 40, (1.3, 5.6, F - 0.72), Vector((2.25, 6.95, B + 1.0)), 32, 0.0, ""),     # 11 "this stove was lit"
            (30.25, 40, (1.28, 5.62, F - 0.74), Vector((-0.9, 6.85, B + 0.8)), 30, 0.0, ""),   #   four plates, steaming
            (32.1, 20, (1.1, 5.85, F - 0.9), Vector((-0.75, 6.9, B + 0.8)), 34, 0.0, ""),    #   lean in: steaming
            (33.0, 26, (1.06, 5.88, F - 0.94), Vector((0.3, 7.0, B + 0.55)), 32, 0.0, ""),     # 12 the chair
            (34.6, 24, (0.98, 5.95, F - 1.0), Vector((0.32, 7.0, B + 0.5)), 38, 0.0, ""),
            (35.75, 30, (1.3, 3.9, F + 1.35), hatch, 24, 0.5, ""),       # 13 pull back up: the hatch drops (37.0)
            ((CUT - 1) / FPS, 1, DRIVER, Vector((-0.75, -11.0, Z0 + 1.35)), 24, 0.15, "cut"),  # 14 CUT: back in the van
            (37.45, 30, None, Vector((-0.85, -12.5, Z0 + 1.0)), 26, 0.15, ""),     #   tilt down to the meter reader
            (38.65, 18, None, Vector((-0.83, -12.55, Z0 + 1.08)), 30, 0.15, ""),
            (39.55, 36, None, Vector((0.0, 0.0, Z0 + 2.6)), 28, 0.01, ""),         # 15 look up: every window lit
            (40.85, 34, (-0.55, -13.05, Z0 + 1.36), Vector((SEAT[0], SEAT[1] + 0.02, SEAT[2] + 0.03)), 32, 0.3, ""),
        ]                                                                          # lean over: a fifth plate ("five" 42.41)
        return [(int(round(t * FPS)) + 1, n, p if p is None else Vector(p), Vector(q), lens, dr, kind)
                for t, n, p, q, lens, dr, kind in S]

    def schedule(self):
        """each move starts from wherever the last one (and its drift) left the camera; turns set the length"""
        if getattr(self, "_sch", None):
            return self._sch
        sch = []
        shots = self.shots()
        for j, (f0, n, p, q, lens, dr, kind) in enumerate(shots):
            nxt = shots[j + 1][0] if j + 1 < len(shots) else FRAMES
            if p is None:                               # stay put (keep the drift): only the view turns
                p = self._eval(sch[-1], max(f0, sch[-1]["f0"] + sch[-1]["n"] + 4))[0]
            d = (q - p).normalized()
            B_ = (p, d, lens, (q - p).length, dr)
            if kind == "cut":
                sch.append({"f0": f0, "n": 0, "A": B_, "B": B_, "kind": kind})
                continue
            prev = sch[-1]
            f0 = max(f0, prev["f0"] + prev["n"] + (4 if prev["n"] else 1))
            A = self._eval(prev, f0)
            (ya, pa), (yb, pb) = yaw_pitch(A[1]), yaw_pitch(d)
            dy = (yb - ya + math.pi) % (2 * math.pi) - math.pi
            cmax = 1.0 if pa * pb <= 0 else math.cos(min(abs(pa), abs(pb)))
            ang = math.degrees(abs(dy) * cmax + abs(pb - pa))
            # the ease that fits the slot: the full ease of an ease if the turn allows it, else a blend toward a
            # plain smootherstep (lower peak turn acceleration), and only if even that can't make it, a longer move
            m, n_eff = 1.0, n
            if kind != "hook" and ang > 0:
                # a big turn may use the slack before the next shot, so it can keep the full ease (C28)
                n = max(n, min(nxt - f0 - 4, turn_frames(ang)))
                c = TURN_ACC * n * n / ang                  # the peak |ease''| this slot can afford
                m = max(0.5, min(1.0, (c - SMOOTH_ACC) / (EASE_ACC - SMOOTH_ACC)))   # (>= half: it still eases, C28)
                n_eff = max(n, int(math.ceil(math.sqrt((SMOOTH_ACC + m * (EASE_ACC - SMOOTH_ACC)) * ang / TURN_ACC))))
            sch.append({"f0": f0, "n": n_eff, "A": A, "B": B_, "kind": kind, "m": m})
        self._sch = sch
        for e in sch:
            print(f"  cam move f{e['f0']} ({(e['f0'] - 1) / FPS:5.2f} s) {e['n']:3d} f  -> {(e['f0'] + e['n'] - 1) / FPS:5.2f} s")
        return sch

    def _eval(self, e, f):
        """camera (pos, view dir, lens, look distance, drift) at frame f >= e's start"""
        (pa, da, la, ra, _), (pb, db, lb, rb, dr) = e["A"], e["B"]
        p, d, lens, r = pb, db, lb, rb
        if e["n"] and f < e["f0"] + e["n"]:
            u = (f - e["f0"]) / e["n"]
            if e["kind"] == "hook":                     # under way at frame 1 (C24), landing softly
                u0 = 0.25
                w = (smooth01(u0 + (1 - u0) * u) - smooth01(u0)) / (1 - smooth01(u0))
            else:
                m = e.get("m", 1.0)
                w = m * ease(u) + (1 - m) * smooth01(u)
            (ya, qa), (yb, qb) = yaw_pitch(da), yaw_pitch(db)      # heading and pitch each ease monotonically
            dy = (yb - ya + math.pi) % (2 * math.pi) - math.pi
            yw, pw = ya + dy * w, qa + (qb - qa) * w
            d = Vector((math.sin(yw) * math.cos(pw), math.cos(yw) * math.cos(pw), math.sin(pw)))
            p, lens, r = pa.lerp(pb, w), math.exp(math.log(la) + (math.log(lb) - math.log(la)) * w), ra + (rb - ra) * w
        # the drift (C28): from the soft landing of each move on, keep pushing in gently toward what we look at,
        # level (no bob, so no small reversals, C15), and let the lens ease in a touch
        kf = ramp_dist(f - (e["f0"] + 0.72 * e["n"]), 18.0)
        cap = 0.3 * rb * dr
        push = cap * math.tanh(kf * min(0.0014 * rb, 0.006) / cap) if cap > 1e-6 else 0.0
        lz = 0.35 * math.tanh(kf * 0.0021 / 0.35)
        h = Vector((db.x, db.y, 0.0))
        h = h.normalized() if h.length > 1e-6 else Vector((0, 0, 0))
        return p + h * push, d, lens * math.exp(lz), r - push, dr

    def cam_state(self, f):
        sch = self.schedule()
        e = sch[0]
        for x in sch:
            if x["f0"] <= f:
                e = x
        p, d, lens, _, _ = self._eval(e, f)
        return p, d, lens

    def camera(self):
        scene = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.clip_start, cd.clip_end = 0.03, 400
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
        self.cam = cam
        prev = None
        self.M = {}
        for f in range(1, FRAMES + 1):
            pos, d, lens = self.cam_state(f)
            q = d.to_track_quat("-Z", "Y")
            rot = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
            prev = rot
            key(cam, "location", f, tuple(pos), "LINEAR")
            key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
            cd.lens = lens
            cd.keyframe_insert("lens", frame=f)
            set_interp(cd, "lens", f, "LINEAR")
            self.M[f] = Matrix.Translation(pos) @ q.to_matrix().to_4x4()
        EVENTS.append((2, "whoosh"))

    # ---- the glove's actions, in world space (it rises into frame from below the chest cam, then drops away)
    def hand_actions(self):
        g = self.glove
        self.gpos = {}

        def rest(f):                                     # just below the bottom of the frame, in front of the chest
            return self.M[f] @ Vector((0.12, -0.55, -0.25))

        acts = [  # (reach start, at target, leave, back down, world target (fn of f), wipe sideways amplitude)
            (T(4.95), T(5.25), T(5.6), T(5.9), lambda f: Vector(METER) + Vector((0.2, -0.43, 0.2)), 0.05),
            (T(15.95), T(16.3), T(16.75), T(17.1), lambda f: Vector((0.25, -0.22, F + 1.0)), 0.0),
            (T(23.75), T(24.1), T(24.7), T(25.1), lambda f: Vector((2.2, 6.8, F + 1.12)), 0.0),
            (T(27.9), T(28.15), T(28.45), T(28.85), lambda f: self.lid_edge(f), 0.0),
            (T(30.9), T(31.3), T(34.0), T(34.4), lambda f: self.M[f] @ Vector((0.0, -0.16, -0.56)), 0.0),
            (T(50.3), T(50.9), T(53.6), T(54.0), lambda f: self.M[f] @ Vector((0.0, -0.12, -0.52)), 0.0),
        ]
        vis = {}
        for a, b, c, d, tgt, wipe in acts:
            for f in range(a - 2, d + 3):
                vis[f] = True
        for f in range(1, FRAMES + 1):
            p = rest(f)
            for a, b, c, d, tgt, wipe in acts:
                if a <= f <= d:
                    t = tgt(f)
                    if wipe:
                        t = t + self.M[f].to_3x3() @ Vector((wipe * math.sin(2 * math.pi * (f - b) / 18), 0, 0)) * (b <= f <= c)
                    w = ease((f - a) / (b - a)) if f < b else (1.0 if f <= c else 1 - ease((f - c) / (d - c)))
                    p = rest(f).lerp(t, w)
            # the glove points from the chest toward where it reaches
            cpos = self.M[f].translation
            dirv = (p - (cpos + self.M[f].to_3x3() @ Vector((0.1, -0.5, 0.1)))).normalized()
            rot = dirv.to_track_quat("Y", "Z").to_euler()
            self.gpos[f] = p
            key(g, "location", f, tuple(p), "LINEAR")
            key(g, "rotation_euler", f, tuple(rot), "LINEAR")
            key(g, "scale", f, (1, 1, 1) if vis.get(f) else HIDE, "CONSTANT")
        # the plan rides in the glove (31.1-34.3) and the meter reader (50.5-53.8)
        for o, a, d, tilt in ((self.plan, T(30.9), T(34.4), -90), (self.device, T(50.3), T(54.0), -40)):
            for f in range(1, FRAMES + 1):
                if a - 1 <= f <= d + 1:
                    loc = self.gpos[f] + self.M[f].to_3x3() @ Vector((0.0, 0.06, 0.02))
                    face = self.M[f].to_quaternion() @ Matrix.Rotation(math.radians(tilt), 3, "X").to_quaternion()
                    key(o, "location", f, tuple(loc), "LINEAR")
                    key(o, "rotation_euler", f, tuple(face.to_euler()), "LINEAR")
                    sz = 1.0 if o is not self.plan else 0.5 + 0.5 * smooth01((f - T(31.45)) / 8)   # unfolded
                    key(o, "scale", f, (1, 1, sz), "CONSTANT")
                elif o is self.device and f >= CUT:
                    if f in (CUT, a - 2, d + 2) or f == FRAMES:
                        key(o, "location", f, (DRIVER[0] + 0.12, DRIVER[1] + 0.3, Z0 + 1.0), "LINEAR")
                        key(o, "rotation_euler", f, (0, 0, 0.2), "LINEAR")
                        key(o, "scale", f, (1, 1, 1), "CONSTANT")
                elif f in (1, a - 2, d + 2):
                    key(o, "scale", f, HIDE, "CONSTANT")

    def lid_edge(self, f):
        """the west edge of the hatch lid (where the glove grips it) as the lid swings up on its east hinge"""
        a0, a1, b0, b1 = HATCH
        ang = 0.0
        if f >= T(28.05):
            ang = math.radians(-100) * smooth01((f - T(28.05)) / (T(28.95) - T(28.05)))
        hinge = Vector((a1 - 0.01, (b0 + b1) / 2, F + 0.02))
        return hinge + Matrix.Rotation(ang, 3, "Y") @ Vector((-(a1 - a0) - 0.24, 0, 0.03))  # beside the edge

    # ---- our own boot prints in the dust, appearing as we walk (the only ones)
    def prints(self):
        fprev, side, n = None, 1, 0
        for f in range(T(16.9), T(27.2)):
            p = self.M[f].translation
            if p.y < 0.15 or p.x > 2.0:
                continue
            if fprev is None or (p - fprev).length > 0.42:
                fprev = p.copy()
                fwd = self.M[f].to_3x3() @ Vector((0, 0, -1))
                fwd.z = 0
                fwd = fwd.normalized() if fwd.length > 1e-3 else Vector((0, 1, 0))
                lat = Vector((fwd.y, -fwd.x, 0)) * 0.13 * side
                c = Vector((p.x, p.y, 0)) + lat + fwd * 0.3             # where the boot lands, a stride ahead
                if HATCH[0] - 0.1 < c.x < HATCH[1] + 0.1 and HATCH[2] - 0.1 < c.y < HATCH[3] + 0.1:
                    continue                                    # (never on the hatch lid: it lifts)
                o = mesh_obj(f"Print{n}", [(-0.055, -0.14, 0), (0.055, -0.14, 0), (0.06, 0.14, 0), (-0.06, 0.14, 0)],
                             [(0, 1, 2, 3)], "print")
                o.location = (c.x, c.y, F + 0.006)
                o.rotation_euler = (0, 0, math.atan2(-fwd.x, fwd.y))
                kscale(o, 1, HIDE, "CONSTANT")
                kscale(o, f - 1, HIDE)
                kscale(o, f + 7, 1.0)
                side, n = -side, n + 1

    def labels(self):
        """the printed caption on the plan (sheet: NO BASEMENT), placed by the compositor at the plan"""
        LABELS.append(("NO BASEMENT", "Plan", T(31.5), T(34.0)))

    def breaths(self):
        """things the narration shows between the big beats (C14): the draught from the opened door lifting the hall
        dust ahead of us, puffs of steam off the plates, the porch light flickering, the fifth plate steaming"""
        for k, t in enumerate((17.55, 18.6)):
            f = T(t)
            M = self.M[f]
            fwd = M.to_3x3() @ Vector((0, 0, -1))
            h = Vector((fwd.x, fwd.y, 0)).normalized()
            c = M.translation + h * 1.7
            puff(f"DustDraft{k}", (c.x, c.y, F + 0.04), f, r=0.07, rise=0.3, life=40)
        for k, t in enumerate((29.8, 30.75)):            # dust from the lifted lid trickles down the stairs
            puff(f"DustStairs{k}", (1.3, HATCH[2] + 0.5 + 0.35 * k, F - 0.3 - 0.4 * k), T(t), r=0.06, rise=-0.25, life=34)
        tx, ty = -0.9, 6.9
        for k, (t, (px, py)) in enumerate(((36.75, (tx + 0.45, ty)), (37.55, (tx, ty + 0.27)),
                                           (41.9, (tx - 0.45, ty)), (42.7, (tx, ty - 0.27)), (43.5, (tx + 0.45, ty)),
                                           (46.2, (tx + 0.45, ty)), (46.95, (tx + 0.45, ty)), (47.7, (tx, ty - 0.27)))):
            puff(f"SteamPuff{k}", (px, py, B + 0.86), T(t), r=0.06, rise=0.35, life=36, m="steam")
        glow = bpy.data.objects["PorchBulbGlow"]
        kscale(glow, T(56.55), 1.0)
        kscale(glow, T(56.55) + 2, 0.35)                # it stutters once
        kscale(glow, T(56.55) + 6, 1.0)
        for k, t in enumerate((57.55, 58.25, 58.95, 59.6)):
            puff(f"FifthPuff{k}", (SEAT[0] + 0.02 * k - 0.03, SEAT[1] + 0.02, SEAT[2] + 0.07), T(t), r=0.028, rise=0.25,
                 life=34, m="steam")

    def build(self):
        self.world()
        self.house()
        self.interior()
        self.rain()
        self.van()
        self.hand()
        self.camera()
        self.hand_actions()
        self.prints()
        self.breaths()
        self.labels()


# ------------------------------------------------------------------ QA (see CLAUDE.md)
# one subject per beat (C25/C27/C28): what each line is about
def S(t):                           # seconds on the 44.2 s cut -> frame (the camera's own clock)
    return int(round(t * FPS)) + 1


QA_SUBJECTS = [     # each beat runs from where its move lands to where the hand-off to the next subject starts
    (S(0.9), S(1.5), ("Door",)), (S(2.3), S(2.83), ("Door", "PorchBulb")), (S(3.9), S(5.2), ("MeterBox",)),
    (S(5.9), S(7.85), ("Mail",)), (S(9.0), S(10.5), ("MeterBox",)), (S(11.1), S(12.1), ("Door",)),
    (S(16.9), S(18.75), ("UpStove",)), (S(19.6), S(22.8), ("HatchLid", "Step")), (S(23.6), S(25.3), ("Plan",)),
    (S(26.5), S(28.85), ("BaseTable", "BaseClock")), (S(30.0), S(30.5), ("BaseStove", "BasePot")),
    (S(31.5), S(33.0), ("Plate",)), (S(33.9), S(35.7), ("BaseChair1",)),
    (S(38.0), S(39.5), ("Device",)), (S(40.4), S(40.85), ("Window",)), (S(42.4), FRAMES, ("FifthPlate",)),
]
QA_SHOW = [
    ("gas meters", T(4.59), T(6.97), ("MeterBox", "MeterDial"), 0.08),     # (the dials sit in front of its centre)
    ("the meter moves", T(11.93), T(15.19), ("MeterBox", "MeterDial"), 0.08),
    ("hatch", T(27.38), T(30.13), ("HatchLid",), 0.06),
    ("same clock", T(37.6), T(38.4), ("BaseClock",), 0.06),
    ("four plates", T(41.6), T(43.9), ("Plate",), 0.05),
    ("one chair", T(44.35), T(47.76), ("BaseChair1",), 0.08),
    ("five", T(58.11), T(58.6), ("FifthPlate",), 0.08),
]
# rain, moths, dust motes, wipers and the burner's flicker loop forever (background); the steam puffs are the
# narrated "still steaming" flow (C14 counts them), so they are not listed here
QA_AMBIENT = ("Rain", "Moth", "DustMotes", "Wiper", "Flame")
QA_MOVERS = ("Glove",)
QA_SOLIDS = ("UpStove", "HatchLid", "Door", "MeterBox")
QA_ZFRAMES = [40, 200, 330, 500, 700, 900, 1100, 1300, 1500, 1700]
QA_ALLOW_SNAP = ("Glove", "Plan", "Device",       # carried by the chest cam across the one cut (49.8 s, the van)
                 "PorchBulbGlow")                 # art-directed: the porch light stutters once (56.6 s)
QA_CUTS = [CUT]                                   # art-directed: the story's time jump back to the van (production sheet)
QA_CAM_REST = [(S(43.0), FRAMES)]                 # the last frame: hold on the fifth plate, then REC cuts
QA_HOOK = (45, 2.5)


def setup_render(scene, width=1080, height=1920, fps=30, samples=1):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.display.render_aa = "8"
    scene.view_settings.view_transform = "Standard"


def export_meta(path, s):
    scene = bpy.context.scene
    labels = []
    for text, obj, f0, f1 in LABELS:
        o = bpy.data.objects[obj]
        pts = {}
        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            v = world_to_camera_view(scene, s.cam, o.matrix_world.translation)
            pts[f] = [round(v.x, 4), round(1 - v.y, 4)]
        labels.append({"text": text, "f0": f0, "f1": f1, "pos": pts})
    meta = {"fps": FPS, "frames": FRAMES, "cut": CUT, "lines": LINES, "labels": labels,
            "events": [{"frame": f, "kind": k} for f, k in sorted(EVENTS)],
            "walk": [[S(0.03), S(1.35)], [S(1.5), S(2.7)], [S(2.83), S(4.2)], [S(10.53), S(15.9)], [S(16.2), S(17.7)],
                     [S(18.7), S(20.8)], [S(20.97), S(21.8)], [S(25.3), S(26.7)], [S(35.73), S(36.7)]]}
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=0)
    print("wrote", path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/h1/block50_v1")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=50)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=FPS)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    print(f"frames: {FRAMES}  objects: {len(bpy.data.objects)}")
    if a.meta:
        export_meta(a.meta, s)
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
