"""Short #27 "What If Your Backyard Pond Was 1 Mile Deep?" (29 s): one continuous camera down a cut-away shaft.

Stage 1 = BLOCKOUT (Workbench, flat greys plus a few story tints) to judge motion and camera only.
Production sheet: the ScriptWriter's whiteboard page #27. Timings: frame = t * 30 (the sheet's times already
include the 0.4 s lead). Until the voice is recorded (open decisions), captions use assets/pond27/words_est.json,
word times spread evenly through each beat.

    .venv/bin/python scenes/pond27_v1.py --stills 30,150,300,420,540,650,740,850 --scale 50 --out out/pond27/block_stills
    .venv/bin/python scenes/pond27_v1.py --meta out/pond27/meta.json
    .venv/bin/python scenes/pond27_v1.py --scale 50 --out out/pond27/block50          # whole blockout

Locally in Blender 5.2 (Windows):  blender -b -P scenes/pond27_v1.py -- --scale 50 --out out/pond27/block50

The set: the koi backyard sits on a small plateau with a rocky skirt; the pond opens straight into one cut-away
shaft (cut at y = 0, the camera stays on the -y side) that drops through the strata to a sediment floor.
Depth is squashed: about 40 m of model = 1,609 m, non-linearly (the chip carries the real number), so the
dive keeps an even pace while the chip hits the sheet's numbers on each beat.

Every animated element and what it means (C6):
  koi           four koi circle in the pond (the pond is alive); the hero koi dives with us on "Let's dive",
                peels off and swims back up to the light, and leaps out of the pond at the end (loop)
  lily pads     bob on the surface ripples
  bubbles       ambient: small air bubbles rise up the shaft from the floor (vents in the sediment)
  balloon       a little air balloon tied to a pebble sinks beside us and squeezes to half its size by -10 m:
                the pressure has doubled (a bubble of air pushed down = the same air in half the room)
  light rays    sunbeams slant down the shaft and get shorter and fainter until they are gone by -200 m;
                the caustic flecks on the wall fade with them
  nerpa         a Baikal seal glides through the last of the light and away
  golomyanka    translucent oilfish hang and drift at -500 m
  floor         sediment puffs when the camera arrives; two sculpins rest there, one crawls, one flicks off
  magnifier     a bezelled lens pops up at the floor: a fingertip with two small adults stacked on its nail,
                bracing (knees bent, arms up) under the weight of the mile of water above them
  Baikal        a ghost outline of Baikal's depth profile slides in beside the shaft and lines up with it
  strata ticks  seams on the cut face light up one by one as we rise past them, like years ticking by
  splash        rings spread on the pond where the hero koi re-enters
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # noqa: I001
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
from toonreel.toon import key, set_interp  # noqa: E402

FPS, VOFF = 30, 0.4                              # the narrator take starts at 0.4 s (words_vo is take time)
WORDS = json.load(open(os.path.join(ROOT, "assets/pond27/words_vo.json")))     # locked VO, line times from the take
assert len(WORDS) == 80, "narration must be the locked 80-word script"
FRAMES = 870


def T(t):                       # sheet time (s, lead included) -> frame
    return int(round(t * FPS))


# beats = when each VO line starts (locked take, video time; the voice sits at 0.4 s)
# (narrator C11 take: assets/pond27/vo_27_narrator_c11.wav, placed at 0.4 s)
B_HOOK, B_DIVE, B_PRESS, B_DARK, B_TEMP = T(0.42), T(2.78), T(4.46), T(7.16), T(10.39)
B_PEB, B_THREAT, B_TEST, B_REVEAL, B_LOOP = T(14.93), T(17.89), T(21.66), T(23.9), T(26.34)
PEB_IN, PEB_LAND = 30, T(16.9)                  # the pebble plops in at 1.0 s, lands on "sink this far"
DIVE0, DIVE1 = B_DIVE, B_PEB                    # ONE eased spiral dive, at the floor before the pebble lands
RISE0 = B_REVEAL                                # ONE eased spiral rise back to the frame-1 pose

HIDE = (1e-4, 1e-4, 1e-4)
EVENTS = []                                     # (frame, sfx kind) for sunny_audio
LABELS = []                                     # (text, world pos, f0, f1) for the compositor
QA_ZFRAMES = [30, 150, 300, 420, 520, 640, 740, 860]
QA_MOVERS = ("PondKoi", "HeroKoi", "Nerpa", "Golo", "Sculpin", "Balloon", "SinkPebble")
QA_SOLIDS = ("Shaft", "Plateau", "Floor", "Rock")
QA_AMBIENT = ("Rise",)                          # looping bubbles up the shaft
PEB_X, PEB_Y = -1.0, 0.2                        # where the timer pebble sinks and lands
HOOK1 = 28                                      # C24: the fast zoom-in hook lands at 0.9 s
# C25: the subject of each beat (it must sit in the middle of the frame)
QA_SUBJECTS = [(HOOK1, B_PRESS, ("WaterSurface", "Water")), (PEB_IN, B_DIVE, ("SinkPebble", "PlopRing")), (B_DIVE + 4, B_PRESS, ("Stir",)),
               (B_PRESS, B_DARK, ("Balloon",)), (B_TEMP, B_PEB - 8, ("Thermo",)), (B_PEB + 10, B_THREAT, ("SinkPebble",)),
               (B_THREAT + 22, B_TEST, ("Lens",))]
# C27: what the narration names is on screen while it is said (words, f0, f1, objects, min height of the frame)
QA_SHOW = [("two grown adults", T(19.3), T(21.2), ("Fig",), 0.08), ("fish live near the very bottom", T(26.4), T(28.6), ("Sculpin",), 0.06)]
rnd = random.Random(27)

# ---- set dimensions (model metres). Cut plane y = 0; the camera stays at y < 0.
POND_R = 1.6                                    # pond = top of the shaft (half disc, centre on the cut)
WATER_Z = -0.12
PLAT = (-6.5, 6.5, 0.0, 9.0, -3.0)              # plateau slab x0, x1, y0, y1, bottom z
COL = (-3.0, 3.0, 3.4)                          # rock column x0, x1, back y (the tall slice under the pond)
FLOOR_Z, COL_Z = -40.0, -44.0
# real depth (m) at model z: piecewise-linear, set from the camera so each beat's chip lands on the sheet's
# numbers (filled in by Scene.depth_map once the camera exists)
DEPTH_MAP = None
STRATA = [("topsoil", 0.0, -0.9), ("clay", -0.9, -3.0), ("sandstone", -3.0, -12.0), ("shale", -12.0, -26.0),
          ("granite", -26.0, COL_Z)]

PAL = {                                         # blockout greys + story tints only
    "grass": (0.55, 0.68, 0.45), "topsoil": (0.48, 0.36, 0.26), "clay": (0.62, 0.48, 0.36),
    "sandstone": (0.66, 0.60, 0.50), "shale": (0.42, 0.40, 0.39), "granite": (0.30, 0.29, 0.30),
    "rock": (0.55, 0.54, 0.52), "skirt": (0.45, 0.43, 0.41), "house": (0.86, 0.84, 0.80), "roof": (0.55, 0.36, 0.30),
    "fence": (0.80, 0.74, 0.62), "trunk": (0.45, 0.34, 0.26), "leaf": (0.42, 0.62, 0.38),
    "water": (0.31, 0.70, 0.85), "pad": (0.40, 0.70, 0.35), "flower": (1.0, 0.75, 0.85), "fall": (0.70, 0.88, 0.97),
    "koi": (1.0, 0.48, 0.18), "koiw": (0.96, 0.95, 0.92), "koiy": (0.95, 0.72, 0.25),
    "nerpa": (0.45, 0.47, 0.50), "golo": (0.95, 0.78, 0.75), "sculpin": (0.52, 0.45, 0.40),
    "sediment": (0.55, 0.50, 0.42), "bubble": (0.85, 0.95, 1.0), "balloon": (0.95, 0.35, 0.35),
    "pebble": (0.50, 0.50, 0.52), "ray": (1.0, 0.97, 0.80), "caustic": (0.80, 0.96, 1.0),
    "bezel": (0.25, 0.85, 1.0), "lensbg": (0.12, 0.18, 0.30), "skin": (0.88, 0.70, 0.58), "nail": (1.0, 0.85, 0.85),
    "shirt": (0.30, 0.45, 0.80), "shirt2": (0.85, 0.40, 0.35), "pants": (0.25, 0.25, 0.32),
    "baikal": (0.98, 0.85, 0.25), "seam": (0.20, 0.20, 0.22), "seamlit": (1.0, 0.85, 0.35),
    "splash": (0.90, 0.97, 1.0), "far": (0.55, 0.62, 0.55), "stir": (0.06, 0.14, 0.24),
    "glass": (0.85, 0.92, 0.96), "red": (0.90, 0.20, 0.20), "chip": (1.0, 0.85, 0.35),
}
SKY = [(-400, (0.01, 0.02, 0.04)), (-60, (0.02, 0.04, 0.08)), (0, (0.05, 0.11, 0.20)),
       (45, (0.35, 0.55, 0.75)), (90, (0.62, 0.80, 0.95)), (300, (0.36, 0.60, 0.92))]   # backdrop z -> colour
WATER = [(0.0, (0.31, 0.70, 0.85)), (-1.0, (0.20, 0.45, 0.70)), (-5.0, (0.12, 0.35, 0.55)),
         (-12.0, (0.04, 0.12, 0.23)), (-40.0, (0.02, 0.03, 0.06))]                    # shaft water by depth


# ------------------------------------------------------------------ helpers
_MATS = {}


def lerp_tab(tab, z):
    tab = sorted(tab)
    if z <= tab[0][0]:
        return tab[0][1]
    for (z0, c0), (z1, c1) in zip(tab, tab[1:]):
        if z <= z1:
            u = (z - z0) / (z1 - z0)
            return tuple(a + (b - a) * u for a, b in zip(c0, c1))
    return tab[-1][1]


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


def uv_sphere(name, r, m, seg=12, ring=7, sz=1.0, parent=None, center=(0, 0, 0), sx=1.0, sy=1.0):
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


def cyl(name, r, h, m, seg=12, z0=0.0, parent=None, center=(0, 0), r2=None):
    r2 = r if r2 is None else r2
    v = [(center[0] + r * math.cos(2 * math.pi * j / seg), center[1] + r * math.sin(2 * math.pi * j / seg), z0)
         for j in range(seg)]
    v += [(center[0] + r2 * math.cos(2 * math.pi * j / seg), center[1] + r2 * math.sin(2 * math.pi * j / seg), z0 + h)
          for j in range(seg)]
    f = [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))]
    f += [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    return mesh_obj(name, v, f, m, parent)


def prism(name, pts, z0, z1, m, parent=None):
    """vertical prism over a (possibly concave) polygon, counter-clockwise"""
    n = len(pts)
    v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    f += [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
    return mesh_obj(name, v, f, m, parent)


def empty(name, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def bump(f, f0, f1):
    """0 outside [f0, f1], a smooth hump (zero slope at both ends) inside"""
    if f <= f0 or f >= f1:
        return 0.0
    return math.sin(math.pi * (f - f0) / (f1 - f0)) ** 2


def kscale(o, f, s, interp="BEZIER"):
    key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), interp)


def grow(o, f, dur=6, full=1.0):
    kscale(o, f, HIDE)
    kscale(o, f + dur, full)


def shrink(o, f, dur=6, full=1.0):
    kscale(o, f, full)
    kscale(o, f + dur, HIDE)


def bake(o, fn, f0, f1, step=1, rot=None, scl=None):
    """keyframe location (and optional rotation / scale functions) every `step` frames, LINEAR"""
    for f in list(range(f0, f1 + 1, step)) + ([f1] if (f1 - f0) % step else []):
        key(o, "location", f, tuple(fn(f)), "LINEAR")
        if rot:
            key(o, "rotation_euler", f, tuple(rot(f)), "LINEAR")
        if scl:
            s = scl(f)
            key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), "LINEAR")


# ------------------------------------------------------------------ the scene
class Scene:
    def mk(self, obj, color, k=0.0):
        """toonreel.koi calls this for each fish part: blockout = flat material from the hex colour"""
        h = color.lstrip("#")
        rgb = tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))
        obj.data.materials.append(mat("hex" + h, rgb))

    def world(self):
        scene = bpy.context.scene
        w = bpy.data.worlds.new("World")
        w.color = SKY[-1][1]
        scene.world = w
        sh = scene.display.shading
        sh.light, sh.color_type, sh.background_type = "STUDIO", "MATERIAL", "WORLD"
        sh.show_cavity, sh.cavity_type = True, "WORLD"
        sh.show_shadows, sh.shadow_intensity = True, 0.3
        sh.show_object_outline = True
        sh.object_outline_color = (0.08, 0.09, 0.15)
        # backdrop: a huge closed drum in colour bands, day sky above, fading to black below ("into black")
        R, seg = 420.0, 48
        zs = [z for z, _ in SKY]
        for i, (za, zb) in enumerate(zip(zs, zs[1:])):
            c = tuple((a + b) / 2 for a, b in zip(SKY[i][1], SKY[i + 1][1]))
            v = [(R * math.cos(2 * math.pi * j / seg), R * math.sin(2 * math.pi * j / seg), z) for z in (za, zb)
                 for j in range(seg)]
            f = [(j, seg + j, seg + (j + 1) % seg, (j + 1) % seg) for j in range(seg)]
            o = mesh_obj(f"Backdrop{i}", v, f, mat(f"sky{i}", c))
            o["qa_backdrop"] = True
        cap = mesh_obj("BackdropFloor", [(R * math.cos(2 * math.pi * j / seg), R * math.sin(2 * math.pi * j / seg), zs[0])
                                         for j in range(seg)], [tuple(range(seg))], mat("sky0"))
        cap["qa_backdrop"] = True

    # ---- plateau + backyard
    def plateau(self):
        x0, x1, y0, y1, zb = PLAT
        r = POND_R
        outline = [(x0, y0), (-r, 0.0)]
        outline += [(r * math.cos(math.pi - math.pi * k / 16), r * math.sin(math.pi - math.pi * k / 16)) for k in range(1, 16)]
        outline += [(r, 0.0), (x1, y0), (x1, y1), (x0, y1)]
        prism("PlateauGrass", outline, -0.08, 0.0, "grass")
        for name, za, zb_ in STRATA:                     # strata in the slab (the cut face shows them)
            hi, lo = min(za, -0.08), max(zb_, zb)
            if hi - lo > 1e-3:
                prism(f"Plateau_{name}", outline, lo, hi, name)
        # rocky skirt: the plateau's sides fall away as rough cliffs (not on the cut face)
        for i in range(26):
            side = rnd.choice(("L", "R", "B"))
            if side == "B":
                x, y = rnd.uniform(x0, x1), y1 + rnd.uniform(-0.4, 0.2)
            rr = rnd.uniform(0.9, 1.8)
            if side != "B":
                x, y = (x0 if side == "L" else x1) + rnd.uniform(-0.3, 0.3), rnd.uniform(rr + 0.3, y1)
            uv_sphere(f"Rock{i}", rr, "skirt", seg=7, ring=5, center=(x, y, zb - rnd.uniform(0.2, 1.4)),
                      sz=rnd.uniform(1.2, 2.0), sx=rnd.uniform(0.8, 1.3))

    def yard(self):
        # house, fence, trees, rim stones, waterfall: the koi backyard sitting on the plateau
        box("House", -5.4, -2.6, 5.4, 8.0, -0.05, 2.2, "house")
        mesh_obj("HouseRoof", [(-5.6, 5.2, 2.2), (-2.4, 5.2, 2.2), (-2.4, 8.2, 2.2), (-5.6, 8.2, 2.2), (-4.0, 5.2, 3.4),
                               (-4.0, 8.2, 3.4)], [(0, 1, 4), (3, 5, 2), (0, 4, 5, 3), (1, 2, 5, 4)], "roof")
        for i in range(14):
            x = -6.2 + i * 0.95
            box(f"FencePost{i}", x - 0.05, x + 0.05, 8.65, 8.75, -0.05, 0.9, "fence")
        box("FenceRail", -6.2, 6.2, 8.66, 8.74, 0.55, 0.65, "fence")
        for i, (x, y, h) in enumerate(((4.4, 6.8, 2.6), (5.4, 3.0, 2.0), (-5.6, 2.2, 2.2), (2.2, 7.6, 2.3))):
            cyl(f"Trunk{i}", 0.14, h * 0.55, "trunk", seg=8, center=(x, y), z0=-0.05)
            uv_sphere(f"Crown{i}", h * 0.33, "leaf", center=(x, y, h * 0.75), sz=1.1)
        for k in range(15):                         # rim stones round the half pond
            a = math.pi * (k + 0.5) / 15
            rr = POND_R + 0.18
            uv_sphere(f"Rim{k}", rnd.uniform(0.18, 0.26), "rock", seg=8, ring=5,
                      center=(rr * math.cos(a), rr * math.sin(a), 0.02), sz=0.6)
        for k, (x, y, s) in enumerate(((-0.35, 2.0, 0.42), (0.3, 2.05, 0.5), (0.0, 2.35, 0.55), (0.65, 2.3, 0.38))):
            uv_sphere(f"FallRock{k}", s, "rock", seg=8, ring=5, center=(x, y, 0.15 + s * 0.4), sz=0.8)
        fall = mesh_obj("Waterfall", [(-0.25, 1.85, 0.62), (0.25, 1.85, 0.62), (0.3, 1.55, WATER_Z), (-0.3, 1.55, WATER_Z)],
                        [(0, 1, 2, 3)], "fall")
        _ = fall

    # ---- the shaft: rock column under the pond, water inside, floor
    def shaft(self):
        x0, x1, yb = COL
        r = POND_R
        n = 24
        arc = [(r * math.cos(math.pi - math.pi * k / n), r * math.sin(math.pi - math.pi * k / n)) for k in range(n + 1)]
        outline = [(x0, 0.0)] + arc + [(x1, 0.0), (x1, yb), (x0, yb)]
        zb = PLAT[4]
        for name, za, zb_ in STRATA:
            hi, lo = min(za, zb - 0.006), max(zb_, COL_Z)     # 6 mm under the plateau slab (C2)
            if hi - lo > 1e-3:
                prism(f"Shaft_{name}", outline, lo, hi, name)
        # water: the back half of the column of water, tinted by depth (a curved sheet just inside the wall)
        zs = [0.0, -0.5, -1.0, -2.5, -5.0, -8.0, -12.0, -18.0, -26.0, -34.0, FLOOR_Z]
        for i, (za, zb2) in enumerate(zip(zs, zs[1:])):
            c = lerp_tab(WATER, (za + zb2) / 2)
            ri = r - 0.03
            v = [(ri * math.cos(math.pi - math.pi * k / n), ri * math.sin(math.pi - math.pi * k / n), z)
                 for z in (min(za, WATER_Z), zb2) for k in range(n + 1)]
            f = [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)]
            mesh_obj(f"Water{i}", v, f, mat(f"water{i}", c))
        # water surface (half disc) and floor
        surf = [(0.0, 0.0, WATER_Z)] + [(r * math.cos(math.pi * k / n), r * math.sin(math.pi * k / n), WATER_Z)
                                         for k in range(n + 1)]
        mesh_obj("WaterSurface", surf, [(0, k + 1, k + 2) for k in range(n)], "water")
        floor = [(0.0, 0.0, FLOOR_Z)] + [(r * math.cos(math.pi * k / n), r * math.sin(math.pi * k / n), FLOOR_Z)
                                          for k in range(n + 1)]
        mesh_obj("FloorSediment", floor, [(0, k + 1, k + 2) for k in range(n)], "sediment")
        for i in range(9):                          # rubble on the floor
            a = rnd.uniform(0.2, math.pi - 0.2)
            d = rnd.uniform(1.3, 1.42)                              # against the wall, clear of the sculpins
            uv_sphere(f"FloorRock{i}", rnd.uniform(0.07, 0.14), "granite", seg=7, ring=4,
                      center=(d * math.cos(a), d * math.sin(a), FLOOR_Z + 0.02), sz=0.6)
        # strata seams on the cut face (both sides of the shaft): they tick as we rise past (beat 8)
        self.seams = []
        zs = [-0.9 - 1.3 * k for k in range(30)]
        for i, z in enumerate(zs):
            if z < FLOOR_Z + 0.5:
                break
            for side, (a, b) in (("L", (x0, -r)), ("R", (r, x1))):
                o = box(f"Seam{i}{side}", a + 0.05, b - 0.05, -0.012, -0.006, z - 0.03, z + 0.03, "seam")
                self.seams.append((z, (a + 0.05, b - 0.05)))

    # ---- fish
    def fishes(self):
        from toonreel.koi import make_koi
        from toonreel.swim import animate_fish
        P = 2 * math.pi / (FRAMES - 1)                # every circle closes on the loop (frame 870 = frame 1)

        def ring(cx, cy, rx, ry, z, laps, ph):
            return lambda f: Vector((cx + rx * math.cos(laps * P * (f - 1) + ph), cy + ry * math.sin(laps * P * (f - 1) + ph), z))
        pats = ("orange", "sanke", "kohaku", "showa")
        for i in range(4):
            root, piv = make_koi(self, None, f"PondKoi{i}", length=0.45, pattern=pats[i], seed=i)
            path = ring(0.0, 0.85, 1.0 - 0.08 * i, 0.34 - 0.03 * i, -0.52 - 0.22 * i, (-1) ** i * (3 + i), i * 1.3)
            animate_fish(root, piv, 0.45, 1, FRAMES, path, lambda f: (1, 1, 1), lambda f: 1.0, seed=i, step=2)
        # hero koi (kohaku): circles, dives with us on "Let's dive", peels off and swims up; leaps at the end
        root, piv = make_koi(self, None, "HeroKoi", length=0.6, pattern="tock", seed=7)   # Tock, the mascot
        base = ring(0.0, 0.85, 0.9, 0.36, -0.28, 4, 2.0)

        def hero(f):
            p = base(f)
            d = bump(f, B_DIVE - 4, B_PRESS + 70)                    # down to about -2.2 and back up
            p.z -= 1.9 * d
            p.y = p.y + (0.2 - p.y) * min(1.0, 10 * d)                 # dives along the glass, clear of the others
            u = bump(f, T(27.2), T(28.6))                            # the leap: up out of the pond and back in
            p.z += 1.25 * u
            return p
        self.hero = (root, hero)
        animate_fish(root, piv, 0.6, 1, FRAMES, hero, lambda f: (1, 1, 1),
                     lambda f: 1.0 + 1.2 * bump(f, B_DIVE - 4, B_DIVE + 30) + 1.0 * bump(f, T(27.0), T(27.6)), seed=7, step=2)
        EVENTS.append((B_DIVE, "splash"))
        EVENTS.append((T(27.4), "splash"))
        EVENTS.append((T(28.5), "splash"))
        # splash rings where the hero re-enters (and where it leaves)
        for j, f0 in enumerate((T(27.35), T(28.5))):
            o = cyl(f"Splash{j}", 0.25, 0.02, "splash", seg=24, z0=WATER_Z + 0.01, center=(0, 0))
            o.location = (base(f0).x, base(f0).y, 0)
            kscale(o, 1, HIDE)
            kscale(o, f0, HIDE, "LINEAR")
            kscale(o, f0 + 3, (0.4, 0.4, 1), "LINEAR")
            kscale(o, f0 + 16, (2.2, 2.2, 1), "BEZIER")
            kscale(o, f0 + 22, HIDE)
        # Baikal seal (nerpa): glides through the last of the light (around -200 m) and away
        z200 = self.model_z(200)
        nerpa = empty("NerpaRoot")
        uv_sphere("NerpaBody", 0.42, "nerpa", parent=nerpa, sx=1.9, sy=0.9, sz=0.9)
        uv_sphere("NerpaHead", 0.26, "nerpa", parent=nerpa, center=(0.82, 0, 0.08))
        for s in (-1, 1):
            box(f"NerpaFlip{s}", 0.1, 0.45, s * 0.3, s * 0.55, -0.2, -0.14, "nerpa", nerpa)
        box("NerpaTail", -1.05, -0.7, -0.25, 0.25, -0.05, 0.05, "nerpa", nerpa)
        nf0, nf1 = B_DARK - 6, B_TEMP + 10

        def npos(f):
            u = (f - nf0) / (nf1 - nf0)
            tz = self.dive_state(max(DIVE0, min(DIVE1, f)))[1].z
            return Vector((-0.45 + 0.9 * u, 0.75 + 0.1 * math.sin(3 * u), tz - 1.4 + 2.4 * u + 0.15 * math.sin(6 * u)))
        bake(nerpa, npos, nf0, nf1, 2, rot=lambda f: (0, 0.25 + 0.1 * math.sin(f / 5), 0),
             scl=lambda f: 0.6 * max(1e-4, min(1, (min(f - nf0, nf1 - f)) / 8)))
        for j, fb in enumerate((B_DARK + 50, B_DARK + 90)):        # the seal breathes out a few bubbles (C14)
            for q in range(4):
                b = uv_sphere(f"NerpaBreath{j}{q}", 0.035 + 0.01 * q, "bubble", seg=8, ring=5)
                f0 = fb + 2 * q
                bake(b, lambda f, f0=f0, q=q: npos(f0) + Vector((0.5, -0.05 * q, 0.15 + 0.03 * (f - f0))), f0, f0 + 36, 2,
                     scl=lambda f, f0=f0: max(1e-4, min(1.0, (f - f0) / 4, (f0 + 36 - f) / 8)))
                kscale(b, 1, HIDE)
            EVENTS.append((fb, "bubbles"))
        kscale(nerpa, 1, HIDE)
        # golomyanka: translucent oilfish hang near -500 m, facing into the dark, drifting
        z500 = self.model_z(500)
        for i in range(4):
            g = empty(f"GoloRoot{i}")
            uv_sphere(f"GoloBody{i}", 0.2, "golo", parent=g, sx=2.4, sy=0.6, sz=0.75)
            for s in (-1, 1):
                box(f"GoloFin{i}{s}", -0.1, 0.25, s * 0.1, s * 0.42, -0.02, 0.0, "golo", g)
            x0, y0 = -0.6 + 0.4 * i, 0.5 + 0.25 * (i % 2)
            z0 = self.dive_state(B_TEMP + 15 + 22 * i)[1].z + 0.4      # they hang where we pass, one after another
            f0, f1 = B_TEMP - 30, B_PEB + 20

            def gp(f, x0=x0, y0=y0, z0=z0, i=i):
                return Vector((x0 + 0.001 * (f - B_TEMP) * (1 if i % 2 else -1), y0 + 0.05 * math.sin(f / 23 + i), z0 + 0.06 * math.sin(f / 17 + i)))
            bake(g, gp, f0, f1, 2, rot=lambda f, i=i: (0, 0.1 * math.sin(f / 19 + i), math.pi if i % 2 == 0 else 0.0),
                 scl=lambda f, f0=f0, f1=f1: max(1e-4, min(1.0, (f - f0) / 8, (f1 - f) / 8)))
            kscale(g, 1, HIDE)
        # sculpins on the floor: one crawls (beat 7), the other flicks off the floor (beat 9)
        for i, (x, y) in enumerate(((-0.5, 0.5), (0.55, 0.6))):
            s = empty(f"SculpinRoot{i}", (x, y, FLOOR_Z + 0.02))
            uv_sphere(f"SculpinHead{i}", 0.16, "sculpin", parent=s, center=(0.12, 0, 0.11), sx=1.2, sz=0.7)
            uv_sphere(f"SculpinBody{i}", 0.12, "sculpin", parent=s, center=(-0.12, 0, 0.09), sx=1.8, sz=0.6)
            for sd in (-1, 1):
                box(f"SculpinFin{i}{sd}", -0.02, 0.16, sd * 0.1, sd * 0.3, 0.03, 0.05, "sculpin", s)
            z = FLOOR_Z + 0.02
            key(s, "location", 1, (x, y, z))
            if i == 0:
                key(s, "location", B_TEST - 6, (x, y, z))
                key(s, "location", B_REVEAL - 6, (x + 0.6, y + 0.05, z))             # crawls across the floor
                key(s, "location", FRAMES - 60, (x + 0.6, y + 0.05, z))
                key(s, "location", FRAMES, (x, y, z))                               # back home (loop, off screen)
            else:                                   # the one that "lives down there": hops, turns to us, flicks off
                key(s, "location", B_THREAT + 60, (x, y, z))
                key(s, "location", B_THREAT + 66, (x - 0.06, y, z + 0.06))           # a little hop (C14)
                key(s, "location", B_THREAT + 74, (x - 0.1, y, z))
                x -= 0.1
                EVENTS.append((B_THREAT + 66, "plip"))
                key(s, "rotation_euler", 1, (0, 0, 0))
                key(s, "rotation_euler", B_THREAT + 96, (0, 0, 0))
                key(s, "rotation_euler", B_THREAT + 106, (0, 0, math.radians(25)))       # turns to look (C14)
                key(s, "rotation_euler", FRAMES - 4, (0, 0, math.radians(25)))
                key(s, "rotation_euler", FRAMES, (0, 0, 0))
                key(s, "location", B_LOOP + 10, (x, y, z))
                key(s, "location", B_LOOP + 22, (x - 0.5, y - 0.1, z + 0.7))         # flicks off the floor
                key(s, "location", B_LOOP + 50, (x - 0.9, y + 0.3, z + 0.25))
                key(s, "location", FRAMES, (x + 0.1, y, z))
                EVENTS.append((B_LOOP + 12, "pop"))

    # ---- "Something lives down there": a faint dark shape stirs far down the shaft and sinks out of sight
    def stir(self):
        """small and dark, no eyes (the payoff is a 13 cm sculpin): it darts across 50-80 m down, tail flicking,
        and the kick leaves a little silt puff behind it"""
        root = empty("StirRoot")
        uv_sphere("StirBody", 0.22, "stir", parent=root, sx=1.8, sy=0.7, sz=0.55)
        box("StirTail", -0.62, -0.36, -0.02, 0.02, -0.13, 0.13, "stir", root)
        f0, f1 = B_DIVE + 2, B_PRESS + 4
        za, zb = self.model_z(55), self.model_z(75)

        def pos(f):
            u = smooth01((f - f0) / (f1 - f0)) ** 0.7                     # a dart: fast off the mark
            return Vector((-1.0 + 1.9 * u, 0.85, za + (zb - za) * u))
        bake(root, pos, f0, f1, 2, rot=lambda f: (0, 0, 0.45 * math.sin((f - f0) / 2.2)),
             scl=lambda f: max(1e-4, min(1.0, (f - f0) / 6, (f1 - f) / 10)))
        kscale(root, 1, HIDE)
        for i in range(5):                                              # the kick: silt puff where it set off
            o = uv_sphere(f"StirPuff{i}", 0.07 + 0.02 * i, "sediment", seg=8, ring=5, sz=0.7)
            c = Vector((-1.0, 0.85, za))
            d = Vector((math.cos(1.3 * i) * 0.6, 0.1, math.sin(1.3 * i) * 0.5))
            g0 = f0 + 2 + i
            bake(o, lambda f, c=c, d=d, g0=g0: c + d * (0.1 + 0.35 * smooth01((f - g0) / 24)), g0, g0 + 34, 2,
                 scl=lambda f, g0=g0: max(1e-4, min(1.0, (f - g0) / 4, (g0 + 34 - f) / 14)))
            kscale(o, 1, HIDE)
        EVENTS.append((f0 + 2, "plip"))

    # ---- light: sunbeams + caustics that fade out by -200 m
    def light(self):
        z200 = self.model_z(200)
        for i in range(6):
            x = -1.1 + 0.44 * i
            o = mesh_obj(f"RayBeam{i}", [(-0.16, 0, 0), (0.16, 0, 0), (0.05, 0, -1), (-0.05, 0, -1)], [(0, 1, 2, 3)], "ray")
            o.location = (x * 0.8, 0.35 + 0.12 * (i % 3), WATER_Z - 0.02)
            o.rotation_euler = (0, math.radians(-3 + 1.2 * i), 0)
            L0 = -z200 * rnd.uniform(0.85, 1.0)
            key(o, "scale", 1, (1, 1, L0))
            key(o, "scale", B_DARK, (1, 1, L0))
            key(o, "scale", B_TEMP - 4, (0.6, 1, L0 * 0.15))           # shorter and thinner: the light is gone
            key(o, "scale", B_TEMP + 2, HIDE)
            key(o, "scale", FRAMES - 80, HIDE)
            key(o, "scale", FRAMES - 20, (1, 1, L0))                    # back as we rise into the sun (loop)
        for i in range(14):                                             # caustic flecks on the shaft wall
            a = rnd.uniform(0.3, math.pi - 0.3)
            z = rnd.uniform(-2.7, -0.3)
            o = mesh_obj(f"Caustic{i}", [(-0.12, 0, -0.05), (0.12, 0, -0.05), (0.12, 0, 0.05), (-0.12, 0, 0.05)],
                         [(0, 1, 2, 3)], "caustic")
            o.location = ((POND_R - 0.12) * math.cos(a), (POND_R - 0.12) * math.sin(a), z)
            o.rotation_euler = (0, 0, a + math.pi / 2)
            ph = rnd.uniform(0, 20)
            for f in range(1, FRAMES + 1, 10):
                fade = 1.0 if f < B_DARK or f > FRAMES - 40 else (0.0 if f > B_TEMP - 10 else 1 - (f - B_DARK) / (B_TEMP - 10 - B_DARK))
                s = fade * (0.7 + 0.3 * math.sin((f + ph) / 6))
                kscale(o, f, max(1e-4, s), "LINEAR")

    # ---- pressure: a balloon on a pebble sinks beside us and squeezes to half by -10 m
    def balloon(self):
        z10 = self.model_z(10)
        root = empty("BalloonRoot")
        uv_sphere("Balloon", 0.16, "balloon", parent=root, center=(0, 0, 0.3), sz=1.15)
        box("BalloonString", -0.004, 0.004, -0.004, 0.004, 0.0, 0.12, "pebble", root)
        uv_sphere("BalloonPebble", 0.07, "pebble", parent=root, sz=0.7)
        f0, f1 = B_PRESS - 10, B_DARK + 16

        def pos(f):
            u = smooth01((f - f0) / (B_DARK - 12 - f0))
            return Vector((1.28, 0.6, WATER_Z - 0.05 + (z10 - 0.5 - WATER_Z) * u))
        bake(root, pos, f0, f1, 2, scl=lambda f: max(1e-4, min(1.0, (f - f0) / 8, (f1 - f) / 6)))
        kscale(root, 1, HIDE)
        bal = bpy.data.objects["Balloon"]
        key(bal, "scale", f0, (1, 1, 1))
        key(bal, "scale", B_DARK - 12, (0.79, 0.79, 0.79))   # volume halves: radius x 0.79
        EVENTS.append((B_PRESS + 30, "pop"))
        LABELS.append(("2× PRESSURE", (1.28, 0.45, z10 + 0.35), B_PRESS + 42, B_DARK - 4))

    # ---- the pebble: the timer for the whole video. Plops in at 1.0 s, sinks ahead of the camera all the way
    # down, lands on the floor on "sink this far" with a silt puff and a "~30 MIN TO SINK" clock chip.
    def pebble(self):
        o = uv_sphere("SinkPebble", 0.09, "pebble", sz=0.72, sx=1.15)
        top = Vector((PEB_X + 0.1, PEB_Y, 1.2))
        land = Vector((PEB_X, PEB_Y, FLOOR_Z + 0.11))    # rests on the silt (any tumble angle)

        def zdive(f):
            return self.dive_state(min(max(f, DIVE0), DIVE1))[1].z + 0.55       # just above the frame centre

        def pos(f):
            if f <= PEB_IN:                                             # falls in from above the yard
                u = max(0.0, (f - (PEB_IN - 14)) / 14)
                return top.lerp(Vector((PEB_X, PEB_Y, WATER_Z)), u * u)
            if f <= DIVE0:                                              # drifts down under the lilies
                u = smooth01((f - PEB_IN) / (DIVE0 - PEB_IN))
                return Vector((PEB_X, PEB_Y, WATER_Z - 1.4 * u))
            if f <= DIVE1:                                              # rides ahead of the dive
                w = smooth01((f - DIVE0) / 40)
                z = (WATER_Z - 1.4) * (1 - w) + zdive(f) * w
                return Vector((PEB_X + 0.04 * math.sin(f / 9), PEB_Y, min(z, WATER_Z - 1.4)))
            u = smooth01((f - DIVE1) / (PEB_LAND - DIVE1))              # settles onto the floor
            z0 = zdive(DIVE1)
            return Vector((PEB_X, PEB_Y, z0 + (land.z - z0) * u))
        bake(o, pos, PEB_IN - 14, PEB_LAND, 1, rot=lambda f: (0.02 * f, 0.013 * f, 0.0),
             scl=lambda f: max(1e-4, min(1.0, (f - (PEB_IN - 15)) / 5)))
        kscale(o, 1, HIDE)
        kscale(o, FRAMES - 30, 1.0)
        kscale(o, FRAMES - 22, HIDE)                                    # gone before the loop (frame 1 has none)
        for j in range(2):                                              # plop rings
            r = cyl(f"PlopRing{j}", 0.12, 0.02, "splash", seg=20, z0=WATER_Z + 0.012, center=(0, 0))
            r.location = (PEB_X, PEB_Y, 0)
            f0 = PEB_IN + 4 * j
            kscale(r, 1, HIDE)
            kscale(r, f0, HIDE, "LINEAR")
            kscale(r, f0 + 3, (0.4, 0.4, 1), "LINEAR")
            kscale(r, f0 + 18, (2.4, 2.4, 1), "BEZIER")
            kscale(r, f0 + 24, HIDE)
        EVENTS.append((PEB_IN, "plip"))
        LABELS.append(("~30 MIN TO SINK", (PEB_X - 0.3, PEB_Y - 0.4, FLOOR_Z + 0.9), PEB_LAND, B_THREAT + 20))
        LABELS.append(("DEEPER THAN ANY MILITARY SUB HAS DIVED", (-0.8, 0.3, self.model_z(30)), T(4.0), T(5.8)))

    # ---- "the temperature stops changing": a thermometer rides beside us; its red column falls as we sink,
    # then stops dead at just under 4 °C and stays there (a little lock tick)
    def thermo(self):
        root = empty("ThermoRoot")
        box("ThermoTube", -0.05, 0.05, -0.02, 0.02, 0.0, 1.2, "glass", root)
        uv_sphere("ThermoBulb", 0.1, "red", parent=root, center=(0, 0, -0.04))
        col = box("ThermoCol", -0.03, 0.03, -0.03, 0.03, 0.0, 1.0, "red", root)
        f0, f1 = B_TEMP - 4, B_PEB - 6
        tl = B_TEMP + 46                                                # the column stops here

        def pos(f):
            t = self.dive_state(min(f, DIVE1))[1]
            return Vector((t.x - 0.8, 0.25, t.z - 0.2))
        bake(root, pos, f0, f1, 2, scl=lambda f: max(1e-4, min(1.0, (f - f0) / 8, (f1 - f) / 8)))
        kscale(root, 1, HIDE)
        key(col, "scale", f0, (1, 1, 0.85))
        key(col, "scale", B_TEMP + 16, (1, 1, 0.85))
        key(col, "scale", tl, (1, 1, 0.32))                             # falls as we sink...
        key(col, "scale", f1, (1, 1, 0.32))                             # ...then stops: same all year
        lock = box("ThermoLock", -0.16, 0.16, -0.035, -0.025, 0.3, 0.34, "chip")   # the "stopped" tick mark
        bake(lock, pos, tl, f1, 2, scl=lambda f: max(1e-4, min(1.0, (f - tl) / 6, (f1 - f) / 8)))
        kscale(lock, 1, HIDE)
        kscale(lock, tl - 1, HIDE)
        EVENTS.append((tl + 3, "chime"))

    # ---- rising bubbles (ambient): from vents in the floor all the way up
    def bubbles(self):
        n = 26
        for i in range(n):
            o = uv_sphere(f"Rise{i}", rnd.uniform(0.03, 0.07), "bubble", seg=8, ring=5)
            x, y = rnd.uniform(-1.2, 1.2), rnd.uniform(0.3, 1.3)
            if x * x + y * y > (POND_R - 0.2) ** 2:
                x *= 0.6
            z0 = rnd.uniform(FLOOR_Z, -1.0)
            span = rnd.uniform(4, 9)
            laps = rnd.choice((6, 8, 10))
            ph = rnd.uniform(0, 1)

            def pos(f, x=x, y=y, z0=z0, span=span, laps=laps, ph=ph, i=i):
                u = ((f - 1) / (FRAMES - 1) * laps + ph) % 1.0
                return Vector((x + 0.05 * math.sin(f / 7 + i), y, min(WATER_Z - 0.05, z0 + span * u)))

            def scl(f, laps=laps, ph=ph):
                u = ((f - 1) / (FRAMES - 1) * laps + ph) % 1.0
                return max(1e-4, min(1.0, u / 0.12, (1 - u) / 0.12))      # C1: grows in, shrinks out before the wrap
            bake(o, pos, 1, FRAMES, 2, scl=scl)

    # ---- the floor: arrival puff, the fingernail magnifier
    def floor_beat(self):
        for i in range(10):                                  # sediment puffs when we arrive
            a = 2 * math.pi * i / 10
            o = uv_sphere(f"Puff{i}", 0.12, "sediment", seg=8, ring=5, sz=0.7)
            c = Vector((PEB_X, PEB_Y, FLOOR_Z + 0.05))           # silt puff where the pebble lands
            d = Vector((math.cos(a), 0.4 * math.sin(a), 0))
            f0 = PEB_LAND
            bake(o, lambda f, c=c, d=d, f0=f0: c + d * (0.25 + 0.6 * smooth01((f - f0) / 30)) + Vector((0, 0, 0.25 * smooth01((f - f0) / 30))),
                 f0, f0 + 40, 2, scl=lambda f, f0=f0: max(1e-4, min(1.0, (f - f0) / 4, (f0 + 40 - f) / 14)))
            kscale(o, 1, HIDE)
        EVENTS.append((PEB_LAND, "thud"))
        # magnifier: bold bezel (navy ink + bright cyan ring) round a dark disc, with the fingertip and figures
        lens = empty("LensRoot", (0.75, -1.8, FLOOR_Z + 1.0))
        lens.rotation_euler = (math.radians(90), 0, 0)               # faces -y (the camera)
        cyl("LensBack", 0.62, 0.02, "lensbg", seg=40, z0=-0.03, parent=lens)
        ring_v, ring_f, n = [], [], 40
        for j in range(n):
            a = 2 * math.pi * j / n
            for rr in (0.62, 0.7):
                ring_v += [(rr * math.cos(a), rr * math.sin(a), 0.0), (rr * math.cos(a), rr * math.sin(a), 0.05)]
        for j in range(n):
            a0, b0 = 4 * j, 4 * ((j + 1) % n)
            ring_f += [(a0 + 1, b0 + 1, b0 + 3, a0 + 3), (a0, a0 + 2, b0 + 2, b0), (a0 + 2, a0 + 3, b0 + 3, b0 + 2),
                       (a0, b0, b0 + 1, a0 + 1)]
        mesh_obj("LensBezel", ring_v, ring_f, "bezel", lens)
        # fingertip (lying across the lens, nail up) and two stacked adults on the nail
        fing = empty("FingerRoot")
        fing.parent = lens
        fing.location = (-0.2, -0.3, -0.12)
        fing.rotation_euler = (math.radians(-90), 0, 0)                 # back into lens-local space
        uv_sphere("FingerTip", 0.15, "skin", parent=fing, center=(0, 0, 0), sx=2.2, sz=0.9, sy=1.0)
        uv_sphere("FingerNail", 0.09, "nail", parent=fing, center=(0.2, 0, 0.11), sx=1.2, sz=0.25)
        self.figures = []
        for k, (shirt, z) in enumerate((("shirt", 0.13), ("shirt2", 0.13 + 0.29))):
            rig = self.person(f"Fig{k}", 0.34, shirt)
            rig["root"].parent = fing
            rig["root"].location = (0.2, 0.0, z)
            self.figures.append(rig)
        grow(lens, B_THREAT + 14, 8)
        kscale(lens, 1, HIDE)
        kscale(lens, B_THREAT + 14, HIDE)
        kscale(lens, B_TEST + 10, 1.0)
        kscale(lens, B_TEST + 18, HIDE)
        EVENTS.append((B_THREAT + 14, "pop"))
        for k, fa in enumerate((B_THREAT + 66, B_THREAT + 92, B_THREAT + 116)):   # the weight of the water presses down
            arr = empty(f"PressArrow{k}")
            arr.parent = lens
            x = -0.3 + 0.3 * k
            box(f"PressShaft{k}", -0.02, 0.02, -0.01, 0.01, 0.0, 0.16, "bezel", arr)
            mesh_obj(f"PressHead{k}", [(-0.06, 0, 0.0), (0.06, 0, 0.0), (0, 0, -0.08)], [(0, 1, 2)], "bezel", arr)
            arr.rotation_euler = (math.radians(-90), 0, 0)
            for ff in range(1, FRAMES + 1, 3):
                if ff < fa or ff > B_TEST + 10:
                    sc = 1e-4
                else:
                    sc = min(1.0, (ff - fa) / 4)
                ph = ((ff - fa) % 24) / 24
                key(arr, "location", ff, (x, 0.42 - 0.08 * ph, 0.12), "LINEAR")
                key(arr, "scale", ff, (sc, sc, sc), "LINEAR")
        vent = (-0.3, 0.9, FLOOR_Z)                                  # a gas vent in the sediment puffs a burst (C14)
        for q in range(8):
            b = uv_sphere(f"VentBub{q}", 0.04 + 0.012 * (q % 3), "bubble", seg=8, ring=5)
            f0 = B_TEST + 18 + 3 * q
            bake(b, lambda f, f0=f0, q=q: Vector((vent[0] + 0.06 * math.sin(q * 2.1 + f / 6), vent[1], vent[2] + 0.1 + 0.05 * (f - f0))),
                 f0, f0 + 60, 2, scl=lambda f, f0=f0, q=q: tuple(max(1e-4, min(1.0, (f - f0) / 4, (f0 + 60 - f) / 10))
                                                                  * (1 + 0.12 * math.sin(f * 0.9 + q + k * 2.1)) for k in range(3)))
            kscale(b, 1, HIDE)
        EVENTS.append((B_TEST + 18, "bubbles"))
        bot, top = self.figures
        for f in range(B_THREAT + 14, B_TEST + 12, 12):            # brace and wobble under the load, looking up
            w = 1 if (f // 12) % 2 else -1
            self.pose(bot, f, "brace", wob=w)
            self.pose(top, f + 6, "brace_top", wob=-w)
        LABELS.append(("157× PRESSURE", (0.75, -1.8, FLOOR_Z + 1.85), B_THREAT + 22, B_TEST + 8))

    def person(self, name, h, shirt):
        rig = {"h": h}
        root = empty(name)
        pel = empty(name + "Pelvis", (0, 0, 0.5 * h))
        pel.parent = root
        cyl(name + "Torso", 0.13 * h, 0.42 * h, shirt, seg=10, parent=pel, r2=0.11 * h)
        uv_sphere(name + "Head", 0.1 * h, "skin", parent=pel, center=(0, 0, 0.56 * h))
        rig["root"], rig["pel"] = root, pel
        for side, s in (("L", 1), ("R", -1)):
            sh = empty(f"{name}Sh{side}", (0, s * 0.16 * h, 0.38 * h))
            sh.parent = pel
            box(f"{name}UpArm{side}", -0.035 * h, 0.035 * h, -0.035 * h, 0.035 * h, -0.22 * h, 0.02 * h, shirt, sh)
            el = empty(f"{name}El{side}", (0, 0, -0.22 * h))
            el.parent = sh
            box(f"{name}ForeArm{side}", -0.03 * h, 0.03 * h, -0.03 * h, 0.03 * h, -0.2 * h, 0, "skin", el)
            hp = empty(f"{name}Hip{side}", (0, s * 0.07 * h, 0))
            hp.parent = pel
            box(f"{name}Thigh{side}", -0.05 * h, 0.05 * h, -0.05 * h, 0.05 * h, -0.25 * h, 0.02 * h, "pants", hp)
            kn = empty(f"{name}Knee{side}", (0, 0, -0.25 * h))
            kn.parent = hp
            box(f"{name}Shin{side}", -0.045 * h, 0.045 * h, -0.045 * h, 0.045 * h, -0.25 * h, 0, "pants", kn)
            rig["sh" + side], rig["el" + side], rig["hip" + side], rig["knee" + side] = sh, el, hp, kn
        return rig

    POSES = {
        # bottom figure: knees bent, both arms up holding the other's feet, head tipped back to look up
        "brace": {"pel_z": 0.42, "hipL": -35, "hipR": -35, "kneeL": 60, "kneeR": 60, "shL": -165, "shR": -165,
                  "elL": -30, "elR": -30, "pel_pitch": -6},
        # top figure: stands on the shoulders, knees bent, arms up as if holding up the water
        "brace_top": {"pel_z": 0.45, "hipL": -25, "hipR": -25, "kneeL": 45, "kneeR": 45, "shL": -170, "shR": -170,
                      "elL": -15, "elR": -15, "pel_pitch": -10},
    }

    def pose(self, rig, f, name, wob=0):
        p = self.POSES[name]
        h = rig["h"]
        key(rig["pel"], "location", f, (0, 0, p.get("pel_z", 0.5) * h))
        key(rig["pel"], "rotation_euler", f, (math.radians(4 * wob), math.radians(p.get("pel_pitch", 0)), 0))
        for j in ("shL", "shR", "elL", "elR", "hipL", "hipR", "kneeL", "kneeR"):
            key(rig[j], "rotation_euler", f, (0, math.radians(p.get(j, 0) + (6 * wob if j[:2] == "sh" else 0)), 0))

    # ---- Baikal: a ghost outline of its depth profile slides in beside the shaft and lines up
    def baikal(self):
        zb = FLOOR_Z - 1.3              # Baikal (1,642 m) is DEEPER than the mile: its bottom overshoots the floor
                                        # (33 m, drawn larger so it reads), the dashed level line marks the mile
        prof = [(0, 0.0), (0.6, -6.0), (1.4, -16.0), (2.0, -28.0), (2.6, -36.0), (3.3, zb), (4.0, zb + 0.4),
                (4.8, -33.0), (5.6, -22.0), (6.4, -9.0), (7.0, 0.0)]
        pts = []
        for (xa, za), (xb, zb_) in zip(prof, prof[1:]):
            for k in range(6):
                u = k / 6
                pts.append((xa + (xb - xa) * u, za + (zb_ - za) * u))
        pts.append(prof[-1])
        root = empty("BaikalRoot", (COL[1] + 1.2, -0.05, 0.0))
        f0 = B_TEST + 30
        n = len(pts) - 1
        for i, ((xa, za), (xb, zb_)) in enumerate(zip(pts, pts[1:])):
            d = Vector((xb - xa, 0, zb_ - za))
            o = box(f"Baikal{i}", 0, d.length, -0.02, 0.02, -0.07, 0.07, "baikal", root)
            o.location = (xa, 0, za)
            o.rotation_euler = (0, -math.atan2(d.z, d.x), 0)
            fs = f0 + 8 + int(44 * i / n)                    # the outline draws on, top left round to top right
            key(o, "scale", 1, (1e-4, 1, 1))
            key(o, "scale", fs, (1e-4, 1, 1))
            key(o, "scale", fs + 3, (1, 1, 1), "LINEAR")
        key(root, "location", 1, (COL[1] + 1.2, -0.05, 0.0))
        kscale(root, 1, 1.0)
        kscale(root, B_LOOP - 10, 1.0)
        kscale(root, B_LOOP - 2, HIDE)
        L = COL[1] + 1.2 + 3.3 - POND_R                     # a dashed level line: the two bottoms line up
        for k in range(12):
            dsh = box(f"BaikalLevel{k}", 0, L / 12 * 0.6, -0.02, 0.02, -0.03, 0.03, "baikal")
            dsh.location = (POND_R + L * k / 12, -0.05, FLOOR_Z)
            fs = f0 + 56 + k
            key(dsh, "scale", 1, (1e-4, 1, 1))
            key(dsh, "scale", fs, (1e-4, 1, 1))
            key(dsh, "scale", fs + 3, (1, 1, 1), "LINEAR")
            key(dsh, "scale", B_LOOP - 12 + k // 2, (1, 1, 1))
            key(dsh, "scale", B_LOOP - 9 + k // 2, (1e-4, 1, 1), "LINEAR")
        EVENTS.append((f0 + 8, "pop"))
        EVENTS.append((f0 + 62, "chime"))
        LABELS.append(("BAIKAL 1,642 M", (COL[1] + 4.6, -0.05, zb - 1.5), T(23.3), T(26.2)))     # on "Baikal, 1,642 meters"

    # ---- strata tick as the camera rises past them (beat 8)
    def ticks(self):
        cam = self.cam
        scene = bpy.context.scene
        zs = {}
        for f in range(B_REVEAL, B_LOOP + 20):
            scene.frame_set(f)
            zs[f] = cam.matrix_world.translation.z
        lit = mat("seamlit")
        for k, (z, (a, b)) in enumerate(self.seams):
            hit = next((f for f in range(B_REVEAL, B_LOOP + 20) if zs[f] >= z), None)
            if hit is None:
                continue
            c = (a + b) / 2
            o2 = box(f"SeamLit{k}", a - c + 0.02, b - c - 0.02, -0.003, 0.003, -0.04, 0.04, lit)
            o2.location = (c, -0.022, z)
            kscale(o2, 1, HIDE)
            kscale(o2, hit, HIDE)
            kscale(o2, hit + 2, 1.0)
            kscale(o2, hit + 14, 1.0)
            kscale(o2, hit + 22, HIDE)
        EVENTS.append((B_REVEAL, "whoosh"))

    # ---- depth mapping (the chip): real metres at model z, set so each beat lands on the sheet's number
    def model_z(self, metres):
        """model z of a real depth, along the camera's dive (call after depth_map)"""
        pts = DEPTH_MAP
        for (za, ma), (zb, mb) in zip(pts, pts[1:]):
            if ma <= metres <= mb:
                return za + (zb - za) * (metres - ma) / (mb - ma)
        return pts[-1][0]

    def depth_map(self):
        global DEPTH_MAP
        zt = {f: self.dive_state(f)[1].z for f in range(DIVE0, DIVE1 + 1)}
        keys = [(0.0, 0.0), (zt[B_PRESS + 30], 10.0), (zt[B_DARK + 30], 200.0), (zt[DIVE1 - 40], 500.0),
                (FLOOR_Z + 0.55, 1609.0)]                           # the camera's floor target reads the full mile
        DEPTH_MAP = keys

    # ---- camera: frame 1 = frame 870 (loop). One spiral dive (DIVE0 -> DIVE1), a resting drift on the floor,
    # a pull-back that shows the whole depth beside Baikal, and one spiral rise back into the diorama.
    @staticmethod
    def iso(az, dist=130.0, lens=170.0, el=35.0):
        Tg = Vector((0.6, 1.6, -3.2))
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        return Tg + dist * d, Tg, lens

    @staticmethod
    def full():
        """frame 1 = last frame: the whole mile-deep shaft under the yard (a strange thin tower: what is that?)"""
        Tg = Vector((0.4, 1.2, -19.5))
        a, e = math.radians(38), math.radians(22)
        return Tg + 150.0 * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))), Tg, 105.0

    def poses(self):
        p0 = self.iso(42, 72)                            # where the fast zoom-in hook lands: the pond
        p1 = self.iso(36, 72)
        floor = (Vector((0.7, -4.8, FLOOR_Z + 1.25)), Vector((0.35, 0.6, FLOOR_Z + 0.5)), 26.0)
        drift = (Vector((-0.2, -5.0, FLOOR_Z + 1.4)), Vector((0.45, 0.6, FLOOR_Z + 0.55)), 26.0)
        wide = (Vector((6.5, -40.0, -21.0)), Vector((5.0, 1.0, -20.5)), 26.0)
        return p0, p1, floor, drift, wide

    def dive_state(self, f):
        """ONE eased spiral from the diorama into the shaft and down to the floor. Every channel runs on the same
        smootherstep s; distance and lens close in early (log), depth goes down late, so the move is one swell."""
        _, A, B, _, _ = self.poses()
        u = (f - DIVE0) / (DIVE1 - DIVE0)
        s = smooth01(u)
        sd = 1 - (1 - s) ** 2.4                          # close in early...
        sz = s ** 1.5                                    # ...descend late
        oa, ob = A[0] - A[1], B[0] - B[1]
        aa, ab = math.atan2(oa.x, -oa.y), math.atan2(ob.x, -ob.y)        # swings round the front of the cut
        ea, eb = math.asin(oa.z / oa.length), math.asin(ob.z / ob.length)
        da, db = oa.length, ob.length
        az = aa + (ab - aa) * s
        el = ea + (eb - ea) * sd
        d = math.exp(math.log(da) + (math.log(db) - math.log(da)) * sd)
        tgt = Vector((A[1].x + (B[1].x - A[1].x) * sd, A[1].y + (B[1].y - A[1].y) * sd, A[1].z + (B[1].z - A[1].z) * sz))
        pos = tgt + d * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        lens = math.exp(math.log(A[2]) + (math.log(B[2]) - math.log(A[2])) * sd)
        return pos, tgt, lens

    @staticmethod
    def spiral(A, B, u, turn=0.0):
        s = smooth01(u)
        oa, ob = A[0] - A[1], B[0] - B[1]
        aa, ab = math.atan2(oa.x, -oa.y), math.atan2(ob.x, -ob.y) + turn
        ea, eb = math.asin(oa.z / oa.length), math.asin(ob.z / ob.length)
        da, db = oa.length, ob.length
        az, el = aa + (ab - aa) * s, ea + (eb - ea) * s
        d = math.exp(math.log(da) + (math.log(db) - math.log(da)) * s)
        tgt = A[1].lerp(B[1], s)
        pos = tgt + d * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        return pos, tgt, math.exp(math.log(A[2]) + (math.log(B[2]) - math.log(A[2])) * s)

    def cam_state(self, f):
        p0, p1, floor, drift, wide = self.poses()
        if f <= HOOK1:                                   # C24: fast zoom-in hook, the whole mile -> the pond
            return self.spiral(self.full(), p0, (f - 1) / (HOOK1 - 1))
        if f <= DIVE0:                                   # mild orbit at the pond (starts and ends at rest)
            return self.spiral(p0, p1, (f - HOOK1) / (DIVE0 - HOOK1))
        if f <= DIVE1:
            return self.dive_state(f)
        if f <= B_TEST:                                  # the camera's rest: a slow drift round the floor
            return self.spiral(floor, drift, (f - DIVE1) / (B_TEST - DIVE1))
        if f <= RISE0:                                   # pull back to show the whole depth (and Baikal)
            return self.spiral(drift, wide, (f - B_TEST) / (RISE0 - B_TEST))
        return self.spiral(wide, self.full(), (f - RISE0) / (FRAMES - RISE0), turn=0.0)   # ONE spiral rise = frame 1

    def camera(self):
        scene = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.clip_start, cd.clip_end = 0.05, 1200
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
        self.cam = cam
        prev = None
        for f in range(1, FRAMES + 1):
            pos, tgt, lens = self.cam_state(f)
            q = (tgt - pos).to_track_quat("-Z", "Y")
            rot = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
            prev = rot
            key(cam, "location", f, tuple(pos), "LINEAR")
            key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
            cd.lens = lens
            cd.keyframe_insert("lens", frame=f)
            set_interp(cd, "lens", f, "LINEAR")
        EVENTS.append((2, "whoosh"))                     # the hook zoom
        EVENTS.append((HOOK1 - 2, "thud"))              # ...lands on the pond
        EVENTS.append((DIVE0, "whoosh"))

    def lilies(self):
        for i in range(5):
            a = rnd.uniform(0.35, math.pi - 0.35)
            d = rnd.uniform(0.6, 1.3)
            o = cyl(f"Lily{i}", rnd.uniform(0.18, 0.28), 0.02, "pad", seg=14)
            x, y = d * math.cos(a), d * math.sin(a)
            ph = rnd.uniform(0, 6)
            bake(o, lambda f, x=x, y=y, ph=ph: Vector((x, y, WATER_Z + 0.01 + 0.012 * math.sin(2 * math.pi * 6 * (f - 1) / (FRAMES - 1) + ph))),
                 1, FRAMES, 4, rot=lambda f, ph=ph: (0.05 * math.sin(2 * math.pi * 4 * (f - 1) / (FRAMES - 1) + ph), 0, ph))
            if i % 2 == 0:
                uv_sphere(f"LilyFlower{i}", 0.07, "flower", parent=o, center=(0, 0, 0.05), sz=0.8)

    def labels_and_events(self):
        LABELS.append(("3.5°C ALL YEAR", (-1.0, 0.2, self.model_z(500) + 0.8), B_TEMP + 10, B_TEMP + 66))
        LABELS.append(("SEE-THROUGH, ⅓ OIL", (-0.2, 0.75, self.dive_state(B_TEMP + 37)[1].z + 0.9), B_TEMP + 70, B_PEB - 4))
        LABELS.append(("DARK", (0.0, 0.3, self.model_z(200) - 0.6), B_DARK + 40, B_TEMP - 4))

    def build(self):
        self.world()
        self.plateau()
        self.yard()
        self.shaft()
        self.depth_map()
        self.lilies()
        self.fishes()
        self.stir()
        self.light()
        self.balloon()
        self.pebble()
        self.thermo()
        self.bubbles()
        self.floor_beat()
        self.baikal()
        self.camera()
        self.ticks()
        self.labels_and_events()

    # depth chip text per frame (from the camera's target depth)
    def chips(self):
        out = []
        for f in range(1, FRAMES + 1):
            if f < DIVE0 + 10 or f > FRAMES - 40:
                out.append([f, f, "−1,609 m", -10 if f < DIVE0 + 10 else FRAMES - 40])        # already up on frame 1 (loop)
                continue
            z = self.cam_state(f)[1].z
            m = 0.0
            for (za, ma), (zb, mb) in zip(DEPTH_MAP, DEPTH_MAP[1:]):
                if zb <= z <= za:
                    m = ma + (mb - ma) * (z - za) / (zb - za)
            if z < FLOOR_Z:
                m = 1609
            m = int(round(m / (1 if m < 20 else 10))) * (1 if m < 20 else 10)
            out.append([f, f, f"−{m:,} m" if m else "0 m", DIVE0 + 10])
        return out


def setup_render(scene, width=1080, height=1920, fps=30, samples=1):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.display.render_aa = "8"
    scene.view_settings.view_transform = "Standard"


def export_meta(path, s):
    scene = bpy.context.scene
    cam = s.cam
    labels = []
    for text, pos, f0, f1 in LABELS:
        pts = {}
        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            v = world_to_camera_view(scene, cam, Vector(pos))
            pts[f] = [round(v.x, 4), round(1 - v.y, 4)]
        labels.append({"text": text, "f0": f0, "f1": f1, "pos": pts})
    meta = {
        "fps": FPS, "frames": FRAMES, "voff": VOFF,
        "events": [{"frame": f, "kind": k} for f, k in sorted(EVENTS)],
        "labels": labels,
        "chips": s.chips(),
        "grade": {"contrast": 1.0, "saturation": 1.0, "vignette": 0.0, "grain": 0.0},
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=0)
    print("wrote", path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/pond27/block50")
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
    print(f"frames: {FRAMES}  objects: {len(bpy.data.objects)}  depth map: {DEPTH_MAP}")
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
