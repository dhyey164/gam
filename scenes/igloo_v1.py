"""Igloo short #16 "How Igloos Stay Warm at -40" (about 29 s): one continuous camera over a cut-away snowfield.

v3 (review rmxjbwqhk): opens and ends on a near-orthographic isometric diorama (a snow plateau on a frozen sea),
a mild orbit instead of the 10->35 mm snap and handheld wiggle; dome rows tile with no gaps and a closed crown;
roomier, cozier interior with a shallower cold trap.

Stage 1 = BLOCKOUT (Workbench, flat greys plus a few story tints) to judge motion and camera only.
Beat timings come from the narration's word timestamps (out/igloo/voice/words.json).

    .venv/bin/python scenes/igloo_v1.py --stills 30,200,300,420,520,640,740,860 --scale 50 --out out/igloo/block_stills
    .venv/bin/python scenes/igloo_v1.py --meta out/igloo/meta.json
    .venv/bin/python scenes/igloo_v1.py --scale 50 --out out/igloo/block50          # whole blockout (Workbench, fast)

Locally in Blender 5.2 (Windows):  blender -b -P scenes/igloo_v1.py -- --scale 50 --out out/igloo/block50

Every animated element and what it means (C6):
  blocks        each wall block is a slab cut from the floor pit (rewind sends them back into the pit)
  pit / trench  the floor drops as slabs are lifted out; in beat 7 the tunnel floor is dug lower (cold trap)
  x-ray         the igloo is whole at the start/end; a scan bar fades the near half away on "Inside" (and back: loop)
  wind          gusts (drawn-on curves) sweep the snowfield and bend round the dome in the opening and ending
  builder       walks in with a snow knife, chops and lifts every slab, cheers when the key block holds
  family        partner + child + husky walk over the snow, crawl the tunnel, step up and sit on the platform
  lamp          carried in by the partner; big squash-and-stretch ignition + warm shockwave on "lamp"
  trapped air   a lens on the wall: round air bubbles (wobbling) packed between white snow grains
  warm loops    warm air circulates round the inside of the dome (dashes chasing round 3 loops); small ice
                crystals outside drift down slowly, still frozen (heat didn't escape)
  rugs/cushions furs and a rug unroll from one edge, cushions plop down when the family settles; a cut step
  cold air      comes from OUTSIDE only: curves trim inward through the door (beat 6); after the dig, new
                wind dives into the lowered tunnel and pools there (beat 7); the first puffs fade, never reverse;
                while the trench is dug, gusts keep running down the ramp into the tunnel (no dead moment)
  body heat     wavy heat lines and pulsing rings off every person
  warm air      a fountain from the lamp that gathers under the dome; the platform glows
  snow          blizzard falls at night; flakes shrink out before they wrap (C1)
  aurora        unrolls across the night sky at the end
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
from toonreel.toon import key, set_interp  # noqa: E402

FPS, VOFF = 30, 0.4
WORDS = json.load(open(os.path.join(ROOT, "assets/igloo/words.json")))   # approved Ryan take (upbeat, curious)
assert len(WORDS) == 80, "narration must be the 80-word production-sheet script"


def F(t):
    return int(round((t + VOFF) * FPS))


def W(i):                       # frame where word i starts
    return F(WORDS[i]["start"])


FRAMES = max(870, F(WORDS[-1]["end"]) + 24)
B_MADE, B_CUT, B_FLOOR, B_STACK, B_SPIRAL, B_KEY = W(8), W(13), W(20), W(23), W(28), W(31)
B_AIR, B_POCKET, B_COLD, B_DOOR, B_LOW, B_SINK = W(32), W(36), W(41), W(47), W(48), W(53)
B_BODY, B_LAMP, B_END, B_MINUS = W(61), W(66), W(72), W(78)
REW0, REW1 = B_MADE - 4, B_MADE + 30            # rewind: finished igloo at night -> empty snowfield by day
NIGHT_RAMP = 8                                  # C10: sky changes over >= 6 frames

HIDE = (1e-4, 1e-4, 1e-4)
EVENTS = []                                     # (frame, sfx kind) for sunny_audio
LABELS = []                                     # (text, world pos, f0, f1) for the compositor
QA_ZFRAMES = [30, 140, 230, 330, 440, 560, 680, 780, 860]
QA_MOVERS = tuple(f"{n}{p}" for n in ("Builder", "Partner", "Child") for p in ("Hood", "Face"))   # heads (C11)
QA_SOLIDS = ("Block",)                          # ...never inside the dome blocks (review rmxlezc2u)
QA_AMBIENT = ("Flake",)                         # looping blizzard: not "something new" for the dead-moment check
QA_FACING = [(n, "LampRoot", a, b) for n in ("Builder", "Partner", "Child")       # rmxli2nkp: they look at the lamp
             for a, b in ((1, REW0 + 4), (B_BODY + 8, B_END - 8))]
rnd = random.Random(16)

# ---- set dimensions (metres). Dome centre on the cut plane y=0; tunnel runs to -x.
CX = 0.8                                        # dome centre x
RI, RO, HI, HO = 2.0, 2.25, 2.0, 2.25           # inner/outer radius and height of the shell (ground z=0); v3: roomier
PLAT_X = 1.1                                    # sleeping platform (uncut snow) starts here
FLOOR, TUN_FLOOR = -0.4, -0.65                  # dug living floor, dug-down tunnel floor (cold trap; v3: shallower)
TUN_X0, TUN_X1, TUN_W = -3.4, -0.4, 0.5         # trench x range and half-width (y 0..0.5)
RAMP_X = -4.4                                   # entrance ramp from the surface down to the trench
LAMP = Vector((2.35, 0.35, 0.0))
# v3 diorama: the camp sits on a snow plateau with ice cliffs above a frozen sea (isometric opening/ending)
GX0, GX1, GY0, GY1, GZ, SEA_Z = -7.5, 7.0, -5.0, 8.0, -3.2, -3.0

PAL = {                                         # blockout greys + story tints only
    "snow": (0.86, 0.87, 0.89), "cut": (0.74, 0.76, 0.80), "block": (0.95, 0.95, 0.96),
    "cell": (0.80, 0.83, 0.88), "person": (0.55, 0.42, 0.34), "kid": (0.72, 0.48, 0.30),
    "dog": (0.45, 0.45, 0.48), "lamp": (0.55, 0.52, 0.48), "flame": (1.0, 0.80, 0.25),
    "cold": (0.18, 0.47, 0.74), "warm": (0.95, 0.68, 0.35), "aurora": (0.50, 0.94, 0.69),
    "far": (0.80, 0.82, 0.86), "wood": (0.75, 0.60, 0.45), "knife": (0.3, 0.3, 0.32), "glow": (1.0, 0.85, 0.5),
    "skin": (0.80, 0.62, 0.50), "mitt": (0.30, 0.24, 0.20), "heat": (0.90, 0.22, 0.16), "heatring": (0.95, 0.45, 0.2),
    "wind": (0.80, 0.90, 1.0), "xray": (0.45, 0.85, 1.0), "ice": (0.70, 0.83, 0.90), "fur": (0.62, 0.50, 0.38),
    "rug": (0.78, 0.40, 0.30), "cushion": (0.85, 0.72, 0.52), "grain": (0.99, 0.99, 1.0),
}
SKY_DAY, SKY_NIGHT = (0.62, 0.74, 0.88), (0.05, 0.09, 0.18)


# ------------------------------------------------------------------ helpers
_MATS = {}


def mat(name):
    if name not in _MATS:
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*PAL[name], 1.0)
        _MATS[name] = m
    return _MATS[name]


def mesh_obj(name, verts, faces, m=None, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if m:
        o.data.materials.append(mat(m))
    if parent:
        o.parent = parent
    return o


def box_vf(x0, x1, y0, y1, z0, z1):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def box(name, x0, x1, y0, y1, z0, z1, m, parent=None):
    v, f = box_vf(x0, x1, y0, y1, z0, z1)
    return mesh_obj(name, v, f, m, parent)


def uv_sphere(name, r, m, seg=10, ring=6, sz=1.0, parent=None, center=(0, 0, 0)):
    v, f = [], []
    for i in range(ring + 1):
        th = math.pi * i / ring
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            v.append((center[0] + r * math.sin(th) * math.cos(ph), center[1] + r * math.sin(th) * math.sin(ph),
                      center[2] + r * sz * math.cos(th)))
    for i in range(ring):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            f.append((a, b, b + seg, a + seg))
    return mesh_obj(name, v, f, m, parent)


def cyl(name, r, h, m, seg=10, z0=0.0, parent=None, center=(0, 0), r2=None):
    r2 = r if r2 is None else r2
    v = [(center[0] + r * math.cos(2 * math.pi * j / seg), center[1] + r * math.sin(2 * math.pi * j / seg), z0)
         for j in range(seg)]
    v += [(center[0] + r2 * math.cos(2 * math.pi * j / seg), center[1] + r2 * math.sin(2 * math.pi * j / seg), z0 + h)
          for j in range(seg)]
    f = [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))]
    f += [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    return mesh_obj(name, v, f, m, parent)


def empty(name, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def kscale(o, f, s, interp="BEZIER"):
    key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), interp)


def grow(o, f, dur=6, full=1.0):
    """appear: scale up from (almost) nothing, pivot = object origin (set at the base for growth)"""
    kscale(o, f, HIDE)
    kscale(o, f + dur, full)


def shrink(o, f, dur=6, full=1.0):
    kscale(o, f, full)
    kscale(o, f + dur, HIDE)


def path_keys(o, pts, interp="BEZIER"):
    """pts: [(frame, (x, y, z))...]"""
    for f, p in pts:
        key(o, "location", f, tuple(p), interp)


# ------------------------------------------------------------------ the scene
class Scene:
    WAYPOINTS = None

    def world(self):
        scene = bpy.context.scene
        w = bpy.data.worlds.new("World")
        scene.world = w
        sh = scene.display.shading
        sh.light, sh.color_type, sh.background_type = "STUDIO", "MATERIAL", "WORLD"
        sh.show_cavity, sh.cavity_type = True, "WORLD"
        sh.show_shadows, sh.shadow_intensity = True, 0.35
        sh.show_object_outline = True
        scene.display.shading.object_outline_color = (0.08, 0.09, 0.15)

        def sky(f, c):
            w.color = c
            w.keyframe_insert("color", frame=f)
        sky(1, SKY_NIGHT)                                   # hook: polar night
        sky(REW0 + 6, SKY_NIGHT)
        sky(REW0 + 6 + NIGHT_RAMP * 2, SKY_DAY)             # rewind to day
        sky(B_COLD - 2, SKY_DAY)
        sky(B_COLD - 2 + NIGHT_RAMP, SKY_NIGHT)             # threat: polar night returns
        self.night = [(1, REW0 + 14), (B_COLD + 2, FRAMES + 1)]

    def is_night(self, f):
        return any(a <= f <= b for a, b in self.night)

    # ---- ground: one wide slab cut along y=0, with the pit + trench + entrance ramp boolean-cut out
    def ground(self):
        g = box("Ground", GX0, GX1, 0, GY1, GZ, 0, "snow")
        cutters = []
        for x0, x1, y0, y1, z0 in self.pit_rects() + [(TUN_X0, TUN_X1, 0, TUN_W, TUN_FLOOR)]:
            cutters.append(box("Cut", x0, x1, y0 - 2, y1, z0, 0.5, None))
        # entrance ramp: surface (z=0) at RAMP_X down to the old floor level (-0.4) at TUN_X0
        v = [(RAMP_X, -2, 0.0), (TUN_X0 + 0.01, -2, FLOOR), (TUN_X0 + 0.01, -2, 0.5), (RAMP_X, -2, 0.5)]
        v += [(x, TUN_W, z) for x, _, z in v]
        ramp = mesh_obj("Cut", v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
        cutters.append(ramp)
        import bmesh
        for c in cutters:
            bm = bmesh.new()
            bm.from_mesh(c.data)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(c.data)
            bm.free()
        for c in cutters:
            mod = g.modifiers.new("cut", "BOOLEAN")
            mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", c
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(g.evaluated_get(dg))
        g.modifiers.clear()
        g.data = me
        g.data.materials.clear()
        g.data.materials.append(mat("snow"))
        for c in cutters:
            bpy.data.objects.remove(c)
        # far snowfield beyond the slab (edge-joined, never overlapping) + distant world
        mesh_obj("Sea", [(-400, -400, SEA_Z), (400, -400, SEA_Z), (400, 500, SEA_Z), (-400, 500, SEA_Z)], [(0, 1, 2, 3)], "ice")
        for i, (x, y, r) in enumerate([(-16, 34, 1.6), (13, 28, 1.4), (27, 48, 1.8), (-30, 55, 1.5)]):
            d = uv_sphere(f"FarIgloo{i}", r, "far", seg=14, ring=6)
            d.location = (x, y, SEA_Z - 0.02 * r)
            for v in d.data.vertices:
                v.co.z = max(0.0, v.co.z)
            self.far_igloos = getattr(self, "far_igloos", []) + [d]
        for i in range(6):                               # pressure ridges: tilted slabs
            b = box(f"Ridge{i}", -1.2, 1.2, -0.25, 0.25, -0.3, 0.5, "far")
            b.location = (-22 + i * 9 + rnd.uniform(-2, 2), 18 + rnd.uniform(0, 6), SEA_Z)
            b.rotation_euler = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.35, 0.35), rnd.uniform(0, 3.1))
        for i in range(5):                               # low white hills
            h = uv_sphere(f"Hills{i}", 30, "far", seg=16, ring=8, sz=0.18)
            h.location = (-110 + i * 55, 110 + rnd.uniform(-10, 10), SEA_Z)
        for i in range(7):                               # pale mountains at ~200 m
            m = cyl(f"Mountains{i}", rnd.uniform(40, 60), rnd.uniform(22, 34), "far", seg=7, r2=0.5)
            m.location = (-260 + i * 85, 210 + rnd.uniform(-20, 20), SEA_Z - 1)
        # sled (prop) parked outside on the right
        sled = empty("Sled", (4.3, 2.2, 0))
        box("SledDeck", -0.8, 0.8, -0.28, 0.28, 0.12, 0.2, "wood", sled)
        for s in (-0.25, 0.25):
            box("SledRunner", -0.9, 0.9, s - 0.03, s + 0.03, 0.0, 0.12, "wood", sled)
        sled.rotation_euler.z = 0.35

    def pit_rects(self):
        """floor pit = 0.5 m cells inside the dome, left of the platform: (x0, x1, y0, y1, z_floor)"""
        out = []
        xs = [PLAT_X - 0.5 * k for k in range(3, -1, -1)]          # v3: smaller pit (no box by the tunnel)
        for j in range(3):
            y0, y1 = 0.5 * j, 0.5 * (j + 1)
            for i in range(len(xs) - 1):
                x0, x1 = xs[i], xs[i + 1]
                if all(math.hypot(x - CX, y) <= RI - 0.03 for x in (x0, x1) for y in (y0, y1)):
                    out.append((x0, x1, y0, y1, FLOOR))
        return out

    # ---- blocks: every dome / tunnel block is a slab cut from the pit (shape key "Cut" = the slab in the pit)
    def dome_param(self, th0, th1, bot, top, nu=3, nv=2):
        def P(u, v, w):
            th = th0 + u * (th1 - th0)
            b, t = bot(th), top(th)
            ph = b + v * (t - b)
            R, H = RI + w * (RO - RI), HI + w * (HO - HI)
            return Vector((CX + R * math.cos(ph) * math.cos(th), R * math.cos(ph) * math.sin(th), H * math.sin(ph)))
        return P

    def block_mesh(self, name, P, Q, nu=3, nv=2):
        """closed grid block: P(u,v,w) final shape, Q(u,v,w) cut-slab shape (same topology)"""
        idx, verts, verts_q = {}, [], []
        pts = [(u, v, w) for w in (0, 1) for v in range(nv + 1) for u in range(nu + 1)]
        for p in pts:
            u, v, w = p
            onsurf = w in (0, 1)
            if onsurf:
                idx[p] = len(verts)
                verts.append(P(u / nu, v / nv, w))
                verts_q.append(Q(u / nu, v / nv, w))
        faces = []
        for v in range(nv):
            for u in range(nu):
                a = lambda uu, vv, ww: idx[(uu, vv, ww)]  # noqa: E731
                faces.append((a(u, v, 0), a(u, v + 1, 0), a(u + 1, v + 1, 0), a(u + 1, v, 0)))      # inner
                faces.append((a(u, v, 1), a(u + 1, v, 1), a(u + 1, v + 1, 1), a(u, v + 1, 1)))      # outer
        for u in range(nu):
            faces.append((idx[(u, 0, 0)], idx[(u + 1, 0, 0)], idx[(u + 1, 0, 1)], idx[(u, 0, 1)]))
            faces.append((idx[(u, nv, 0)], idx[(u, nv, 1)], idx[(u + 1, nv, 1)], idx[(u + 1, nv, 0)]))
        for v in range(nv):
            faces.append((idx[(0, v, 0)], idx[(0, v, 1)], idx[(0, v + 1, 1)], idx[(0, v + 1, 0)]))
            faces.append((idx[(nu, v, 0)], idx[(nu, v + 1, 0)], idx[(nu, v + 1, 1)], idx[(nu, v, 1)]))
        o = mesh_obj(name, verts, faces, "block")
        o.shape_key_add(name="Basis")
        sk = o.shape_key_add(name="Cut")
        for i, q in enumerate(verts_q):
            sk.data[i].co = q
        o.data.update()
        # normals: make the inner face point inward is irrelevant for Workbench; recalc for EEVEE later
        return o, sk

    def blocks(self):
        """spiral rows (half dome: the cut-away), key block, tunnel arch; plus their source slabs in the pit"""
        G = 0.004                                       # half-gap between neighbours (>= 5 mm seams, C2)
        ROW, PASSES = math.radians(13), 5
        specs = []                                      # (kind, P)
        # v3 (C13): the rows tile the shell with no gaps. Row 1 is the ramp row (cut diagonally from the ground),
        # rows 2..5 climb the spiral, and the key block caps everything above the spiral's end, up to the crown,
        # so the section through the dome is one clean arc (no skipped slivers, no stepped vent notch).
        for p in range(1, PASSES + 1):
            def bot(th, p=p):
                return 0.0 if p == 1 else (p - 1 + th / math.pi) * ROW + G / RO

            def top(th, p=p):
                return (p + th / math.pi) * ROW - G / RO
            mid = (p + 0.5) * ROW
            n = max(3, round(math.pi * RO * math.cos(mid) / 0.62))
            for k in range(n):
                th0, th1 = k / n * math.pi, (k + 1) / n * math.pi
                gth = G / (RO * max(0.2, math.cos(mid)))
                th0g, th1g = (th0 + gth if k else th0), (th1 - gth if k < n - 1 else th1)
                P = self.dome_param(th0g, th1g, bot, top)
                c = P(0.5, 0.5, 0.5)
                if c.x < CX - 1.0 and c.y < 0.9 and c.z < 0.75:      # the doorway into the tunnel
                    continue
                specs.append(("dome", P))
        self.key_bot = lambda th: (PASSES + th / math.pi) * ROW + G / RO
        key_P = self.dome_param(0.0, math.pi, self.key_bot, lambda th: math.radians(90))
        specs.append(("key", key_P))                    # the crown: fills the circle exactly
        arch = []
        segs = [(-3.35, -2.8), (-2.79, -2.24), (-2.23, -1.68), (-1.67, -1.15)]
        for x0, x1 in segs:
            for a0, a1 in ((0.0, math.pi / 4 - 0.006), (math.pi / 4 + 0.006, math.pi / 2)):
                def P(u, v, w, x0=x0, x1=x1, a0=a0, a1=a1):
                    a = a0 + v * (a1 - a0)
                    r = 0.66 + w * 0.24
                    return Vector((x0 + u * (x1 - x0), r * math.cos(a), 0.006 + r * math.sin(a)))
                arch.append(("arch", P))
        specs += arch

        # source slabs: upper pit cells + upper trench cells, sliced into layers, top layer first
        cells = [(x0, x1, y0, y1) for x0, x1, y0, y1, _ in self.pit_rects()]
        cells += [(TUN_X0 + 0.5 * i, TUN_X0 + 0.5 * (i + 1), 0.0, TUN_W) for i in range(6)]
        layers = math.ceil(len(specs) / len(cells))
        dz = -FLOOR / layers
        slabs = []
        for L in range(layers):
            z1 = -L * dz
            for x0, x1, y0, y1 in sorted(cells, key=lambda c: -c[0]):
                slabs.append((x0 + 0.003, x1 - 0.003, y0 + 0.003, y1 - 0.003, z1 - dz + 0.003, z1 - 0.003))
        extra = len(slabs) - len(specs)
        # leftovers become a windbreak wall outside (real practice), placed upwind on the left
        for i in range(extra):
            def P(u, v, w, i=i):
                x0, z0 = -5.6 + 0.55 * (i % 5), 0.36 * (i // 5)
                return Vector((x0 + u * 0.5, 1.6 + w * 0.25, z0 + 0.003 + v * 0.35))
            specs.append(("wind", P))

        self.block_objs = []
        for i, ((kind, P), s) in enumerate(zip(specs, slabs)):
            x0, x1, y0, y1, z0, z1 = s

            def Q(u, v, w, x0=x0, x1=x1, y0=y0, y1=y1, z0=z0, z1=z1):
                return Vector((x0 + u * (x1 - x0), y0 + w * (y1 - y0), z0 + v * (z1 - z0)))
            o, sk = self.block_mesh(f"Block{i:02d}_{kind}", P, Q, nu=12 if kind == "key" else 3, nv=3 if kind == "key" else 2)
            self.block_objs.append((kind, o, sk, Q(0.5, 0.5, 0.5), P(0.5, 0.5, 0.5)))

        # lower trench cells: dug out in beat 7, thrown onto a snowbank by the ramp
        self.trench_objs = []
        for i in range(6):
            x0, x1 = TUN_X0 + 0.5 * i + 0.003, TUN_X0 + 0.5 * (i + 1) - 0.003
            Q = lambda u, v, w, x0=x0, x1=x1: Vector((x0 + u * (x1 - x0), 0.003 + w * (TUN_W - 0.006),  # noqa: E731
                                                      TUN_FLOOR + 0.003 + v * (FLOOR - TUN_FLOOR - 0.006)))
            bx, by = -4.9 + 0.55 * (i % 3), 2.4 + 0.5 * (i // 3)
            bz = 0.0 if i < 3 else 0.0
            P = lambda u, v, w, bx=bx, by=by, bz=bz, i=i: Vector((bx + u * 0.5, by + w * 0.44,  # noqa: E731
                                                                  bz + 0.003 + v * (FLOOR - TUN_FLOOR - 0.006)))
            o, sk = self.block_mesh(f"Trench{i}", P, Q)
            self.trench_objs.append((o, sk, Q(0.5, 0.5, 0.5), P(0.5, 0.5, 0.5)))

    def fly(self, o, sk, a, b, f0, dur, to_final=True, lift=0.9):
        """move along an arc between the slab (shape key Cut=1) and the final shape (Cut=0)"""
        steps = max(2, dur // 2)
        for s in range(steps + 1):
            t = s / steps
            e = ease(t)
            f = f0 + round(t * dur)
            sk.value = 1 - e if to_final else e
            sk.keyframe_insert("value", frame=f)
            arc = math.sin(math.pi * e) * lift
            key(o, "location", f, (0, 0, arc), "LINEAR")
            set_interp(sk, "value", f, "LINEAR")

    def animate_blocks(self):
        dome = [b for b in self.block_objs if b[0] in ("dome", "key")]
        other = [b for b in self.block_objs if b[0] not in ("dome", "key")]
        n = len(dome)
        # build times: 4 slow hand-cut blocks during "cut hard snow blocks", then a time-lapse stack
        t_build = []
        for i in range(n):
            if i < 4:
                t_build.append(B_CUT + 8 + i * 12)
            elif i < n - 1:
                u = (i - 4) / max(1, n - 6)
                t_build.append(int(B_STACK + 2 + u * (B_KEY - 10 - B_STACK - 2)))
            else:
                t_build.append(B_KEY)                       # the key block drops in on "in."
        for i, (kind, o, sk, qc, pc) in enumerate(dome):
            dur = 16 if i < 4 else (22 if kind == "key" else 11)
            tb = t_build[i]
            # final at the hook; rewind in reverse order back into the pit
            u = 1 - i / max(1, n - 1)
            tr = int(REW0 + 2 + u * 22)
            sk.value = 0
            sk.keyframe_insert("value", frame=1)
            key(o, "location", 1, (0, 0, 0), "LINEAR")
            self.fly(o, sk, pc, qc, tr, 8, to_final=False, lift=0.5)
            self.fly(o, sk, qc, pc, tb, dur, to_final=True, lift=1.6 if kind == "key" else 0.9)
            o["build"] = tb
            if kind == "key":
                EVENTS.append((tb + dur, "crack"))      # glassy tink: the key block locks in
            elif i < 4:
                EVENTS.append((tb, "dig"))              # knife crunch as the slab is cut
                EVENTS.append((tb + dur, "thud"))
            elif i % 3 == 0:
                EVENTS.append((tb + dur, "thud"))
        self.t_build = t_build
        # tunnel arch + windbreak right after the dome (while the camera studies the wall)
        for j, (kind, o, sk, qc, pc) in enumerate(other):
            tb = B_AIR + 6 + j * 3
            tr = REW0 + 1 + (len(other) - j) // 3
            sk.value = 0
            sk.keyframe_insert("value", frame=1)
            key(o, "location", 1, (0, 0, 0), "LINEAR")
            self.fly(o, sk, pc, qc, tr, 8, to_final=False, lift=0.4)
            self.fly(o, sk, qc, pc, tb, 12, to_final=True, lift=0.8)
        EVENTS.append((B_AIR + 8, "thud"))
        # beat 7: dig the tunnel floor down (cold trap); slabs go to the snowbank
        for j, (o, sk, qc, pc) in enumerate(self.trench_objs):
            tb = B_LOW + 2 + j * 5
            sk.value = 0
            sk.keyframe_insert("value", frame=1)
            key(o, "location", 1, (0, 0, 0), "LINEAR")
            self.fly(o, sk, pc, qc, REW0 + 2 + j, 8, to_final=False, lift=0.4)
            self.fly(o, sk, qc, pc, tb, 12, to_final=True, lift=1.0)
            if j % 2 == 0:
                EVENTS.append((tb, "dig"))

    # ---- people: articulated low-poly rig (pelvis, spine, head + hood, 2-bone arms and legs). Faces +x locally.
    def person(self, name, h=1.25, m="person"):
        rig = {"h": h}
        root = empty(name)
        pel = empty(name + "Pelvis", (0, 0, 0.5 * h))
        pel.parent = root
        cyl(name + "Torso", 0.19 * h, 0.5 * h, m, seg=10, parent=pel, r2=0.14 * h, z0=-0.06 * h)   # parka
        uv_sphere(name + "Hood", 0.15 * h, m, parent=pel, center=(-0.02 * h, 0, 0.66 * h))
        face = uv_sphere(name + "Face", 0.09 * h, "skin", seg=8, ring=5, parent=pel, center=(0.0, 0, 0.0))
        face.location, face.scale = (0.085 * h, 0, 0.65 * h), (0.55, 1, 1.1)
        rig["root"], rig["pel"] = root, pel
        for side, s in (("L", 1), ("R", -1)):
            sh = empty(f"{name}Sh{side}", (0, s * 0.2 * h, 0.44 * h))
            sh.parent = pel
            box(f"{name}UpArm{side}", -0.045 * h, 0.045 * h, -0.045 * h, 0.045 * h, -0.27 * h, 0.02 * h, m, sh)
            el = empty(f"{name}El{side}", (0, 0, -0.27 * h))
            el.parent = sh
            box(f"{name}ForeArm{side}", -0.04 * h, 0.04 * h, -0.04 * h, 0.04 * h, -0.23 * h, 0, m, el)
            uv_sphere(f"{name}Mitt{side}", 0.055 * h, "mitt", seg=8, ring=4, parent=el, center=(0, 0, -0.26 * h))
            hp = empty(f"{name}Hip{side}", (0, s * 0.09 * h, 0))
            hp.parent = pel
            box(f"{name}Thigh{side}", -0.06 * h, 0.06 * h, -0.06 * h, 0.06 * h, -0.25 * h, 0.02 * h, m, hp)
            kn = empty(f"{name}Knee{side}", (0, 0, -0.25 * h))
            kn.parent = hp
            box(f"{name}Shin{side}", -0.05 * h, 0.05 * h, -0.05 * h, 0.05 * h, -0.21 * h, 0, "mitt", kn)
            box(f"{name}Boot{side}", -0.06 * h, 0.1 * h, -0.055 * h, 0.055 * h, -0.25 * h, -0.19 * h, "mitt", kn)
            rig["sh" + side], rig["el" + side], rig["hip" + side], rig["knee" + side] = sh, el, hp, kn
        return rig

    POSES = {
        "stand": {},
        "walkA": {"hipL": -26, "hipR": 22, "kneeR": 28, "shL": 20, "shR": -20, "elL": -15, "elR": -25},
        "walkB": {"hipL": 22, "hipR": -26, "kneeL": 28, "shL": -20, "shR": 20, "elL": -25, "elR": -15},
        "crawlA": {"pel_pitch": 75, "pel_z": 0.34, "hipL": -90, "hipR": -60, "kneeL": 95, "kneeR": 95,
                   "shL": -60, "shR": -85, "elL": 0, "elR": 0},
        "crawlB": {"pel_pitch": 75, "pel_z": 0.34, "hipL": -60, "hipR": -90, "kneeL": 95, "kneeR": 95,
                   "shL": -85, "shR": -60, "elL": 0, "elR": 0},
        "sit": {"pel_pitch": -8, "pel_z": 0.15, "hipL": -112, "hipR": -104, "kneeL": 108, "kneeR": 100,
                "shL": -38, "shR": -34, "elL": -55, "elR": -60},
        "sit_warm": {"pel_pitch": -4, "pel_z": 0.15, "hipL": -112, "hipR": -104, "kneeL": 108, "kneeR": 100,
                     "shL": -75, "shR": -75, "elL": -70, "elR": -70},          # hands out to the lamp
        "chop_up": {"shR": -125, "elR": -20, "shL": -30, "hipL": -8, "kneeR": 10},
        "chop_down": {"shR": -40, "elR": -10, "shL": -20, "pel_pitch": 18, "hipL": -18, "hipR": -18, "kneeL": 20, "kneeR": 20},
        "cheer": {"shR": -170, "shL": -165, "elR": -10, "elL": -10, "pel_pitch": -6},
    }

    def pose(self, rig, f, name, interp="BEZIER"):
        p = self.POSES[name]
        h = rig["h"]
        key(rig["pel"], "location", f, (0, 0, p.get("pel_z", 0.5) * h), interp)
        key(rig["pel"], "rotation_euler", f, (0, math.radians(p.get("pel_pitch", 0)), 0), interp)
        for j in ("shL", "shR", "elL", "elR", "hipL", "hipR", "kneeL", "kneeR"):
            key(rig[j], "rotation_euler", f, (0, math.radians(p.get(j, 0)), 0), interp)

    def travel(self, rig, pts, gait="walk", step=7):
        """pts: [(frame, (x,y,z), yaw_deg)] root path; the gait alternates A/B poses every `step` frames"""
        root = rig["root"]
        for f, p, yaw in pts:
            key(root, "location", f, tuple(p), "BEZIER")
            key(root, "rotation_euler", f, (0, 0, math.radians(yaw)), "BEZIER")
        f0, f1 = pts[0][0], pts[-1][0]
        k = 0
        for f in range(f0, f1, step):
            self.pose(rig, f, gait + ("A" if k % 2 == 0 else "B"))
            k += 1

    def cast(self):
        stand = (1.3, 0.45, 0.0)                       # builder works from the platform, under the crown (head clears)
        # review rmxlezc2u: seats pulled in from the wall so every head clears the dome (C11, checked by QA collide)
        seats = {"Builder": ((1.35, 0.55, 0.0), -11), "Partner": ((1.85, 0.85, 0.0), -45), "Child": ((1.8, 0.25, 0.0), 10)}
        b = self.person("Builder")
        knife = box("Knife", -0.015, 0.015, -0.02, 0.02, -0.5, -0.2, "knife", b["elR"])
        _ = knife
        p = self.person("Partner")
        k = self.person("Child", h=0.8, m="kid")
        self.rigs = {"Builder": b, "Partner": p, "Child": k}
        # hook (frame 1): everyone sitting round the lamp
        for nm, rig in self.rigs.items():
            pos, yaw = seats[nm]
            key(rig["root"], "location", 1, pos, "BEZIER")
            key(rig["root"], "rotation_euler", 1, (0, 0, math.radians(yaw)), "BEZIER")
            self.pose(rig, 1, "sit")
            for f in (REW0 + 5, REW0 + 11):                  # hold still until they vanish (no drift toward later keys)
                key(rig["root"], "location", f, pos, "BEZIER")
                key(rig["root"], "rotation_euler", f, (0, 0, math.radians(yaw)), "BEZIER")
                self.pose(rig, f, "sit")
            kscale(rig["root"], 1, 1.0)
            shrink(rig["root"], REW0 + 5, 6)                # rewind: they're not there yet
        # builder walks in over the empty snowfield, cuts, stacks, cheers the key block
        bt = [(B_MADE + 14, (5.6, 1.7, 0.0), 180), (B_CUT - 12, stand, 200)]
        key(b["root"], "location", REW0 + 12, bt[0][1], "BEZIER")
        kscale(b["root"], B_MADE + 6, HIDE)
        kscale(b["root"], B_MADE + 13, 1.0)                 # off-screen right
        self.travel(b, bt)
        self.pose(b, B_CUT - 6, "stand")
        last = -99
        for i, tb in enumerate(self.t_build[:-1]):
            if tb - last < 16:                              # time-lapse: swing on every few slabs only
                continue
            cx = self.block_objs[i][3]
            yaw = math.degrees(math.atan2(cx.y - stand[1], cx.x - stand[0]))
            key(b["root"], "rotation_euler", tb - 8, (0, 0, math.radians(yaw)))
            self.pose(b, tb - 8, "chop_up")
            self.pose(b, tb + 2, "chop_down")
            last = tb
        key(b["root"], "rotation_euler", B_KEY - 6, (0, 0, math.radians(-90)))
        self.pose(b, B_KEY - 6, "stand")
        self.pose(b, B_KEY + 12, "cheer")                   # "it holds!"
        self.pose(b, B_KEY + 26, "cheer")
        self.pose(b, B_KEY + 36, "stand")
        # family arrives: partner (carries the lamp), child, husky: over the snow, down the ramp, crawl the tunnel
        a0 = B_AIR + 36
        for nm, rig, lag in (("Partner", p, 0), ("Child", k, 8)):
            t = a0 + lag
            key(rig["root"], "location", B_AIR + 26, (-7.2, 0.28, 0.0), "BEZIER")
            kscale(rig["root"], B_AIR + 27, HIDE)
            kscale(rig["root"], B_AIR + 34, 1.0)
            self.travel(rig, [(t, (-7.2, 0.28, 0.0), 0), (t + 32, (RAMP_X - 0.35, 0.28, 0.0), 0)])
            # down on all fours at the top of the ramp, so the head is low before it reaches the arch (C11)
            self.travel(rig, [(t + 40, (RAMP_X - 0.25, 0.28, 0.0), 0), (t + 54, (TUN_X0 - 0.1, 0.28, FLOOR), 0),
                              (t + 66, (TUN_X1 - 0.3, 0.28, FLOOR), 0)],
                        gait="crawl", step=6)                 # 12 frames to get down, 12 to get up again
            self.travel(rig, [(t + 78, (TUN_X1 + 0.1, 0.3, FLOOR), 0), (t + 90, (0.85, 0.55, FLOOR), 15)])
            pos, yaw = seats[nm]
            self.travel(rig, [(t + 90, (0.85, 0.55, FLOOR), 15), (t + 98, (1.15, 0.62 + 0.3 * (nm == 'Partner'), 0.0), 20)])   # step up
            key(rig["root"], "location", t + 106, pos)
            key(rig["root"], "rotation_euler", t + 106, (0, 0, math.radians(yaw)))
            self.pose(rig, t + 97, "stand")
            self.pose(rig, t + 108, "sit")                   # sits as it arrives: the head stays clear of the wall
        self.lamp_arrive = a0 + 106
        # the builder joins them
        pos, yaw = seats["Builder"]
        self.travel(b, [(a0 + 92, stand, -90), (a0 + 106, pos, yaw)])    # turns to the lamp (rmxli2nkp)
        self.pose(b, a0 + 106, "stand")
        self.pose(b, a0 + 114, "sit")
        # body heat + lamp: hands out to the warmth, then settle
        for rig in self.rigs.values():
            self.pose(rig, B_BODY - 4, "sit")
            self.pose(rig, B_BODY + 6, "sit_warm")
            self.pose(rig, B_END - 6, "sit_warm")
            self.pose(rig, B_END + 6, "sit")
        # husky
        dog = empty("Husky")
        bod = uv_sphere("HuskyBody", 0.18, "dog", seg=10, ring=6, sz=0.8, parent=dog, center=(0, 0, 0.3))
        bod.scale = (1.7, 1.0, 1.0)
        uv_sphere("HuskyHead", 0.13, "dog", parent=dog, center=(0.34, 0, 0.47))
        tail = box("HuskyTail", -0.45, -0.25, -0.03, 0.03, 0.35, 0.42, "dog", dog)
        _ = tail
        spot = (RAMP_X - 0.6, 1.05, 0.0)
        key(dog, "location", 1, spot)
        key(dog, "location", REW0 + 12, spot)               # hold until it vanishes (no drift, rmxli2nkp)
        kscale(dog, 1, (1, 1, 0.6))
        shrink(dog, REW0 + 6, 6, full=(1, 1, 0.6))
        key(dog, "location", B_AIR + 26, (-7.2, 0.9, 0.0))
        kscale(dog, B_AIR + 27, HIDE)
        kscale(dog, B_AIR + 34, 1.0)
        path_keys(dog, [(a0 + 4, (-7.2, 0.9, 0.0)), (a0 + 40, spot)])
        key(dog, "rotation_euler", a0 + 40, (0, 0, 0))
        key(dog, "rotation_euler", a0 + 50, (0, 0, math.radians(150)))
        kscale(dog, a0 + 46, 1.0)
        kscale(dog, a0 + 54, (1, 1, 0.6))                   # curls up by the entrance

    def lamp(self):
        lamp = empty("LampRoot")
        cyl("LampBowl", 0.13, 0.07, "lamp", seg=12, parent=lamp, r2=0.17)
        flame = uv_sphere("Flame", 0.07, "flame", seg=8, ring=5, sz=1.6, parent=lamp, center=(0, 0, 0.0))
        flame.location = (0, 0, 0.09)
        p = self.rigs["Partner"]["root"]
        for f in range(B_AIR + 36, self.lamp_arrive + 1, 2):        # carried in by the partner
            bpy.context.scene.frame_set(f)
            key(lamp, "location", f, tuple(p.matrix_world @ Vector((0.28, -0.22, 0.45))), "LINEAR")
        key(lamp, "location", self.lamp_arrive + 8, tuple(LAMP), "BEZIER")
        key(lamp, "location", 1, tuple(LAMP), "BEZIER")
        key(lamp, "location", REW0 + 11, tuple(LAMP), "BEZIER")   # review rmxli2nkp: hold (it drifted toward the carry path)
        kscale(lamp, 1, 1.0)
        shrink(lamp, REW0 + 5, 6)
        kscale(lamp, B_AIR + 27, HIDE)
        kscale(lamp, B_AIR + 34, 1.0)
        # flame: flickers at the hook, snuffed by the rewind, then a big squash-and-stretch ignition on "lamp"
        for f in range(1, REW0, 6):
            kscale(flame, f, (1, 1, 1.0 + 0.18 * math.sin(f * 1.3)))
        shrink(flame, REW0 + 2, 6)
        kscale(flame, B_LAMP - 2, HIDE)
        kscale(flame, B_LAMP + 4, (1.9, 1.9, 3.0))
        kscale(flame, B_LAMP + 9, (0.8, 0.8, 0.7))
        kscale(flame, B_LAMP + 14, (1.2, 1.2, 1.4))
        kscale(flame, B_LAMP + 20, 1.0)
        for f in range(B_LAMP + 26, FRAMES + 1, 6):
            kscale(flame, f, (1, 1, 1.0 + 0.18 * math.sin(f * 1.3)))
        EVENTS.extend([(B_LAMP, "pop"), (B_LAMP + 3, "chime")])
        # flash ring: a warm shockwave that rolls out across the platform
        ring = self.ring("LampFlash", 0.12, 0.2, "heatring", LAMP + Vector((0, 0, 0.12)))
        self.fade_ring(ring, B_LAMP + 2, 22, 0.15, 2.4)
        # platform glows warm ("warm the platform")
        pts = [(PLAT_X, 0.006)]
        for j in range(17):
            a = math.radians(-2 + 90 * j / 16)
            x, y = CX + (RI - 0.03) * math.cos(a), (RI - 0.03) * math.sin(a)
            if x >= PLAT_X:
                pts.append((x, max(0.006, y)))
        pts.append((PLAT_X, math.sqrt(max(0, (RI - 0.03) ** 2 - (PLAT_X - CX) ** 2))))
        glow = mesh_obj("PlatformGlow", [(x, y, 0.007) for x, y in pts], [tuple(range(len(pts)))], None)
        gm = bpy.data.materials.new("PlatformGlowMat")
        glow.data.materials.append(gm)
        self.alpha_keys(gm, PAL["warm"], [(1, 0.4), (REW0 + 2, 0.4), (REW0 + 8, 0.0), (W(69) - 4, 0.0),
                                          (W(69) + 6, 0.55), (W(69) + 14, 0.4)])

    def cozy(self):
        """v3 (review rmxjbwqhk note 7): a roomy, cozy home. Furs and a rug are unrolled and cushions plopped down
        as the family settles (C6: each one is laid down from an edge, not popped); a cut step to climb up"""
        def pelt(name, x0, y0, w, d, z, m, seed):
            r = random.Random(seed)
            n = 12
            v = [(0.0, 0.0, 0.0)]
            for j in range(n):
                a = 2 * math.pi * j / n
                k = 1.0 + r.uniform(-0.12, 0.1) + (0.12 if j % 3 == 0 else 0.0)   # legs of the pelt
                v.append((0.5 * w * (1 + k * math.cos(a)), 0.5 * d * k * math.sin(a), 0.0))
            o = mesh_obj(name, v, [(0, j + 1, (j + 1) % n + 1) for j in range(n)], m)
            o.location = (x0, y0 + 0.5 * d, z)        # origin on the edge it unrolls from
            return o
        t_set = B_AIR + 36 + 96
        items = [pelt("FurRug", PLAT_X + 0.08, 0.72, 1.25, 0.95, 0.016, "fur", 3),
                 pelt("FurRug2", PLAT_X + 0.12, 0.08, 0.95, 0.5, 0.024, "fur", 5),
                 pelt("PitRug", -0.3, 0.2, 1.1, 0.95, FLOOR + 0.008, "rug", 7)]
        for j, o in enumerate(items):
            kscale(o, 1, 1.0)
            o.keyframe_insert("scale", frame=1)
            kscale(o, REW0 + 3, 1.0)
            kscale(o, REW0 + 9, (1e-4, 1.0, 1.0))      # rolled up (rewind)
            kscale(o, t_set + 6 * j - 1, (1e-4, 1.0, 1.0))
            kscale(o, t_set + 6 * j + 9, 1.0)          # unrolled across the floor
            EVENTS.append((t_set + 6 * j + 2, "thud"))
        for j, (x, y) in enumerate(((1.25, 1.3), (1.95, 1.3))):
            c = uv_sphere(f"Cushion{j}", 0.17, "cushion", seg=12, ring=6, sz=0.5)
            c.location = (x, y, 0.016 + 0.17 * 0.5 + 0.012)
            key(c, "location", 1, tuple(c.location))
            kscale(c, 1, 1.0)
            shrink(c, REW0 + 4, 6)
            f = t_set + 20 + 5 * j
            kscale(c, f - 1, HIDE)
            key(c, "location", f - 1, (x, y, c.location.z + 0.5))
            key(c, "location", f + 6, (x, y, c.location.z))
            kscale(c, f + 4, (0.6, 0.6, 0.6))
            kscale(c, f + 7, (1.18, 1.18, 0.78))       # plop: squash on landing
            kscale(c, f + 12, 1.0)
            EVENTS.append((f + 6, "pop"))
        # the step cut between the dug floor and the platform (the family steps up here)
        step = box("Step", PLAT_X - 0.3, PLAT_X - 0.006, 0.3, 0.9, FLOOR + 0.006, FLOOR / 2, "snow")
        _ = step

    def ring(self, name, r_in, r_out, m, loc, n=32):
        v, f = [], []
        for j in range(n):
            a = 2 * math.pi * j / n
            v += [(r_in * math.cos(a), r_in * math.sin(a), 0), (r_out * math.cos(a), r_out * math.sin(a), 0)]
        for j in range(n):
            a, b = 2 * j, 2 * ((j + 1) % n)
            f.append((a, b, b + 1, a + 1))
        o = mesh_obj(name, v, f, None)
        mm = bpy.data.materials.new(name + "Mat")
        o.data.materials.append(mm)
        o.location = loc
        o["mat"] = mm.name
        return o

    def alpha_keys(self, m, rgb, keys):
        for f, a in keys:
            m.diffuse_color = (*rgb, a)
            m.keyframe_insert("diffuse_color", frame=f)

    def fade_ring(self, o, f0, dur, s0, s1, rgb=None):
        m = bpy.data.materials[o["mat"]]
        rgb = rgb or PAL["heat"]
        self.alpha_keys(m, rgb, [(1, 0.0), (f0 - 1, 0.0), (f0, 0.85), (f0 + dur, 0.0)])
        kscale(o, 1, HIDE)
        kscale(o, f0 - 1, (s0, s0, 1))
        kscale(o, f0 + dur, (s1, s1, 1))
        kscale(o, f0 + dur + 1, HIDE)

    # ---- streamlines: curves that draw on and trim off (wind, cold air, heat)
    def streamline(self, name, pts, m, width=0.02, samples=10):
        pts = [Vector(p) for p in pts]
        dense = []
        for i in range(len(pts) - 1):
            p0, p1 = pts[max(0, i - 1)], pts[i]
            p2, p3 = pts[i + 1], pts[min(len(pts) - 1, i + 2)]
            for s in range(samples):
                t = s / samples
                dense.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                    + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
        dense.append(pts[-1])
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        sp.points.add(len(dense) - 1)
        for i, p in enumerate(dense):
            sp.points[i].co = (p.x, p.y, p.z, 1)
        cu.bevel_depth, cu.bevel_resolution = width, 2
        cu.bevel_factor_mapping_start = cu.bevel_factor_mapping_end = "SPLINE"
        o = bpy.data.objects.new(name, cu)
        bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(mat(m))
        cu.bevel_factor_start, cu.bevel_factor_end = 0.0, 0.0
        cu.keyframe_insert("bevel_factor_start", frame=1)
        cu.keyframe_insert("bevel_factor_end", frame=1)
        return o

    def trim(self, o, f0, draw, hold, erase):
        """draw on (head runs to the end), hold, then trim off from the tail"""
        cu = o.data
        for f, s, e in ((f0 - 1, 0.0, 0.0), (f0, 0.0, 0.0), (f0 + draw, 0.0, 1.0), (f0 + draw + hold, 0.0, 1.0),
                        (f0 + draw + hold + erase, 1.0, 1.0), (f0 + draw + hold + erase + 1, 0.0, 0.0)):
            cu.bevel_factor_start, cu.bevel_factor_end = s, e
            cu.keyframe_insert("bevel_factor_start", frame=f)
            cu.keyframe_insert("bevel_factor_end", frame=f)

    def dash(self, o, f0, dur, length=0.35):
        """a dash of length `length` (fraction) that runs along the line: wind gusts"""
        cu = o.data
        for f, s, e in ((f0 - 1, 0.0, 0.0), (f0, 0.0, 0.0), (f0 + dur * length, 0.0, length),
                        (f0 + dur, 1.0 - length, 1.0), (f0 + dur + dur * length, 1.0, 1.0), (f0 + dur + dur * length + 1, 0.0, 0.0)):
            cu.bevel_factor_start, cu.bevel_factor_end = s, e
            cu.keyframe_insert("bevel_factor_start", frame=int(round(f)))
            cu.keyframe_insert("bevel_factor_end", frame=int(round(f)))

    def wind(self):
        """opening + ending: gusts sweep across the snowfield and bend round the dome (layered heights = 2.5D)"""
        for i in range(14):
            y = -6.0 + 13.0 * i / 13 + rnd.uniform(-0.3, 0.3)
            z = [0.25, 0.8, 1.6, 2.6][i % 4]
            pts = []
            for j in range(9):
                x = -11 + 22 * j / 8
                yy = y + 0.35 * math.sin(j * 0.9 + i)
                d = math.hypot(x - CX, yy)
                if d < 3.0 and z < 2.4:                       # flow round the igloo
                    yy += (3.0 - d) * (1 if yy >= 0 else -1)
                pts.append((x, yy, z + 0.1 * math.sin(j + i)))
            o = self.streamline(f"Wind{i:02d}", pts, "wind", width=0.025 + 0.012 * (i % 4))
            ph = rnd.randrange(0, 30)
            for f0 in list(range(1 + ph - 30, 92, 34)) + list(range(782 + ph, FRAMES + 20, 34)):
                if f0 >= 2 or f0 + 40 > 2:
                    self.dash(o, max(2, f0), 40)
        EVENTS.extend([(2, "whoosh"), (FRAMES - 40, "whoosh")])

    def xray(self):
        """the igloo is whole at the start and end; on "Inside" an X-ray sweep fades the near half away
        (and on the last line it closes again, so the video loops)"""
        G = 0.006
        pieces = []
        pieces.append((box("FrontGround", GX0, GX1, GY0, -G, GZ, 0.0, None), -10.0))
        # near half of the dome (whole shell) + near half of the tunnel arch
        def Pd(u, v, w):
            th = math.pi + u * math.pi
            ph = v * math.radians(90)
            R, H = RI + w * (RO - RI), HI + w * (HO - HI)
            return Vector((CX + R * math.cos(ph) * math.cos(th), R * math.cos(ph) * math.sin(th) - G, H * math.sin(ph)))
        dome, _ = self.block_mesh("FrontDome", Pd, Pd, nu=16, nv=7)
        pieces.append((dome, CX))

        def Pa(u, v, w):
            a = math.pi / 2 + v * math.pi / 2
            r = 0.66 + w * 0.24
            return Vector((-3.35 + u * 2.2, r * math.cos(a) - G, 0.006 + r * math.sin(a)))
        arch, _ = self.block_mesh("FrontArch", Pa, Pa, nu=4, nv=3)
        pieces.append((arch, -2.25))
        o0, c0 = 100, 122                                  # opening sweep (left -> right), closing sweep
        e0 = W(76) + 4
        for o, xc in pieces:
            o.data.materials.clear()
            m = bpy.data.materials.new(o.name + "Mat")
            o.data.materials.append(m)
            rgb = PAL["block"] if o.name.startswith("Front" + "D") or o.name == "FrontArch" else PAL["snow"]
            u = (max(-10, min(10, xc)) + 10) / 20
            fo = int(o0 + u * (c0 - o0))
            fc = int(e0 + u * 22)
            if o.name == "FrontGround":                      # the ground goes last and comes back first (no void)
                fo, fc = c0, e0
            self.alpha_keys(m, rgb, [(1, 1.0), (fo, 1.0), (fo + 7, 0.0), (fc, 0.0), (fc + 7, 1.0)])
            for f, hid in ((1, False), (fo + 8, True), (fc - 1, False)):
                o.hide_render = o.hide_viewport = hid
                o.keyframe_insert("hide_render", frame=f)
                o.keyframe_insert("hide_viewport", frame=f)
        # the scan bar that does the sweep
        bar = box("XrayBar", -0.03, 0.03, -0.05, 0.02, -1.0, 3.2, "xray")
        path_keys(bar, [(o0 - 2, (-10.5, 0, 0)), (c0 + 8, (10.5, 0, 0))], "LINEAR")
        path_keys(bar, [(e0 - 2, (-10.5, 0, 0)), (e0 + 30, (10.5, 0, 0))], "LINEAR")
        kscale(bar, 1, HIDE)
        grow(bar, o0 - 6, 4)
        shrink(bar, c0 + 6, 4)
        grow(bar, e0 - 6, 4)
        shrink(bar, e0 + 28, 4)
        EVENTS.extend([(o0, "crack"), (e0, "crack")])

    def air(self):
        """cold (blue) comes from OUTSIDE only; warm (amber) rises from the lamp and the people"""
        # beat 6: wind curves trim inward through the door toward the family, puffs ride them
        self.cold_a = []
        for i in range(5):
            y = 0.1 + 0.08 * i
            pts = [(-7.6, y, 1.3 + 0.2 * i), (-5.3, y, 0.55), (RAMP_X + 0.3, y, 0.12), (TUN_X0 + 0.3, y, -0.18),
                   (-1.6, y, -0.2), (-0.3, y, -0.22), (0.5, y + 0.25, -0.2), (1.0, y + 0.35, -0.05)]
            o = self.streamline(f"ColdIn{i}", pts, "cold", width=0.022)
            self.trim(o, B_COLD + 2 + 3 * i, 26, 6, 18)
            o2 = self.streamline(f"ColdIn{i}b", pts, "cold", width=0.016)
            self.trim(o2, B_COLD + 24 + 3 * i, 24, 4, 14)
        for i in range(22):
            o = uv_sphere(f"ColdAir{i:02d}", 0.06, "cold", seg=8, ring=5)
            y = rnd.uniform(0.08, 0.45)
            s = B_COLD + 4 + i * 2
            pts = [(s - 10, (-7.2, y, 0.9 + rnd.uniform(0, 0.4))), (s + 14, (RAMP_X, y, 0.25)),
                   (s + 24, (TUN_X0 + 0.3, y, FLOOR + 0.2)), (s + 40, (TUN_X1 + 0.2, y, FLOOR + 0.2)),
                   (s + 52, (PLAT_X - 0.15 + rnd.uniform(-0.3, 0.1), y + rnd.uniform(0.15, 0.5), FLOOR + 0.25))]
            kscale(o, 1, HIDE)
            key(o, "location", s - 17, pts[0][1], "BEZIER")
            grow(o, s - 16, 6)
            path_keys(o, pts)
            # once the door is lowered these warm up and fade where they are (no backwards flow)
            shrink(o, max(pts[-1][0] + 4, B_LOW + 4 + i), 10)
            self.cold_a.append(o)
        # v3 (review rmxjbwqhk note 6): no dead moment while the trench is dug. Outside air keeps gusting down the
        # ramp into the tunnel (dashes + puffs that settle on the tunnel floor), only ever from outside (C12)
        gust = []
        for i in range(3):
            y = 0.12 + 0.13 * i
            pts = [(-7.4, y, 1.0 + 0.2 * i), (-5.4, y, 0.5), (RAMP_X + 0.3, y, 0.1), (TUN_X0 + 0.2, y, FLOOR + 0.22),
                   (TUN_X0 + 0.9, y, FLOOR + 0.12), (-1.6, y, FLOOR + 0.1)]
            o = self.streamline(f"ColdGust{i}", pts, "cold", width=0.02)
            per = 30 + 3 * i
            for s0 in range(B_DOOR + 6 + 7 * i, B_SINK + 10 - per, int(1.3 * per) + 3):
                self.dash(o, s0, per, 0.35)
            gust.append(pts)
        for i in range(16):
            o = uv_sphere(f"ColdGustAir{i:02d}", 0.055, "cold", seg=8, ring=5)
            y = rnd.uniform(0.1, 0.42)
            s = B_DOOR + 8 + 4 * i
            end = (rnd.uniform(TUN_X0 + 0.5, TUN_X1 - 0.6), y, FLOOR + rnd.uniform(0.07, 0.16))
            kscale(o, 1, HIDE)
            key(o, "location", s - 1, (-7.2, y, 1.0), "BEZIER")
            grow(o, s, 6)
            path_keys(o, [(s, (-7.2, y, 1.0)), (s + 18, (RAMP_X, y, 0.25)), (s + 28, (TUN_X0 + 0.25, y, FLOOR + 0.2)),
                          (s + 44, end)])
            shrink(o, max(s + 50, B_SINK - 4 + i % 5), 8)   # they melt into the new pool as it forms
        # beat 7: new wind from outside dives into the dug-down tunnel and stays there
        for i in range(5):
            y = 0.1 + 0.08 * i
            pts = [(-7.6, y, 1.1 + 0.15 * i), (-5.2, y, 0.4), (RAMP_X + 0.4, y, 0.05), (TUN_X0 + 0.1, y, -0.3),
                   (TUN_X0 + 0.5, y, -0.62), (-2.0, y, -0.66), (-1.1, y, -0.63), (-0.75, y, -0.55)]
            o = self.streamline(f"ColdTrap{i}", pts, "cold", width=0.022)
            self.trim(o, B_SINK + 2 + 3 * i, 28, max(4, B_BODY - B_SINK - 50), 14)
        for i in range(22):
            o = uv_sphere(f"ColdPool{i:02d}", 0.06, "cold", seg=8, ring=5)
            y = rnd.uniform(0.08, 0.42)
            pool = Vector((rnd.uniform(TUN_X0 + 0.25, TUN_X1 - 0.4), y, TUN_FLOOR + rnd.uniform(0.07, 0.26)))
            key(o, "location", 1, tuple(pool), "BEZIER")
            kscale(o, 1, 1.0)
            shrink(o, REW0 + 1 + i % 6, 6)
            s = B_SINK + 2 + i * 2
            key(o, "location", s - 17, (-7.2, y, 1.0), "BEZIER")
            grow(o, s - 16, 6)
            path_keys(o, [(s - 10, (-7.2, y, 1.0)), (s + 14, (RAMP_X, y, 0.2)), (s + 24, (TUN_X0 + 0.25, y, -0.35)),
                          (s + 40, tuple(pool))])
            for f in range(s + 52, FRAMES + 1, 24):
                key(o, "location", f, tuple(pool + Vector((0.03 * math.sin(f * 0.2 + i), 0, 0.02 * math.sin(f * 0.13 + i)))))
        EVENTS.extend([(B_COLD + 6, "whoosh"), (B_DOOR, "nope"), (B_SINK + 4, "whoosh")])
        # warm: a fountain from the lamp, then it gathers under the dome
        wr = random.Random(2616)
        spots = []
        while len(spots) < 34:                          # v5: a cloud filling the whole dome, not a clump
            sp = Vector((CX + wr.uniform(-1.6, 1.6), wr.uniform(0.15, 1.5), wr.uniform(0.55, 1.75)))
            if (sp - Vector((CX, 0, 0))).length < RI - 0.32 and all((sp - q).length > 0.22 for q in spots):
                spots.append(sp)
        for i in range(34):
            o = uv_sphere(f"WarmAir{i:02d}", 0.075 * wr.uniform(0.75, 1.35), "warm", seg=8, ring=5)
            spot = spots[i]
            key(o, "location", 1, tuple(spot), "BEZIER")
            kscale(o, 1, 1.0)
            shrink(o, REW0 + 1 + i % 5, 6)
            s = B_LAMP + 3 + int(i * 0.8)
            src = LAMP + Vector((0, 0, 0.2))
            key(o, "location", s - 1, tuple(src), "BEZIER")
            kscale(o, s - 1, HIDE)
            kscale(o, s + 5, 1.3)
            kscale(o, s + 14, 1.0)
            top = src + Vector((rnd.uniform(-0.5, 0.3), rnd.uniform(-0.2, 0.3), 1.0 + rnd.uniform(0, 0.3)))
            key(o, "location", s + 12, tuple(top), "BEZIER")
            key(o, "location", s + 40, tuple(spot), "BEZIER")
            for f in range(s + 56, FRAMES + 1, 26):
                key(o, "location", f, tuple(spot + Vector((0.05 * math.sin(f * 0.11 + i), 0, 0.03 * math.sin(f * 0.17 + i)))))

    def body_heat(self):
        """exaggerated: every person throws off wavy heat lines and pulsing warm rings on "Body heat" """
        for nm, rig in self.rigs.items():
            bpy.context.scene.frame_set(B_BODY)
            c = rig["root"].matrix_world.translation.copy()
            h = rig["h"]
            for j in range(2):
                x0 = c.x - 0.1 + 0.2 * j
                pts = [(x0 + 0.05 * math.sin(k * 1.7 + j), c.y - 0.1, 0.95 * h + 0.12 * k) for k in range(6)]
                pts = [(x + 0.07 * (1 if k % 2 else -1), y, z) for k, (x, y, z) in enumerate(pts)]
                o = self.streamline(f"BodyHeat{nm}{j}", pts, "heat", width=0.015)
                self.trim(o, B_BODY + 2 + 4 * j, 18, 22, 14)
            for k in range(2):
                r = self.ring(f"HeatRing{nm}{k}", 0.3, 0.36, "heatring", c + Vector((0, 0, 0.55 * h)))
                self.fade_ring(r, B_BODY + 4 + 14 * k, 18, 0.5, 1.6)
        EVENTS.append((B_BODY + 2, "bubbles"))

    def heat_lines(self):
        """beat 5 (v3, review rmxjbwqhk): 'mostly trapped air' = a lens full of round wobbling air bubbles between
        snow grains; 'heat barely escapes' = warm loops circulating along the inside of the dome, while small ice
        crystals drift down slowly outside, untouched"""
        c = Vector((CX + 0.5 * (RI + RO) * math.cos(math.radians(26)), -0.012, HI * math.sin(math.radians(26)) + 0.02))
        lens = empty("Lens", tuple(c))
        ring_v, ring_f = [], []
        n = 32
        for j in range(n):
            a = 2 * math.pi * j / n
            for r in (0.3, 0.34):
                ring_v.append((r * math.cos(a), 0, r * math.sin(a)))
        for j in range(n):
            a, b = 2 * j, 2 * ((j + 1) % n)
            ring_f.append((a, b, b + 1, a + 1))
        mesh_obj("LensRing", ring_v, ring_f, "knife", lens)
        back = [(0, 0.006, 0)] + [(0.3 * math.cos(2 * math.pi * j / n), 0.006, 0.3 * math.sin(2 * math.pi * j / n))
                                  for j in range(n)]
        mesh_obj("LensBack", back, [(0, j + 1, (j + 1) % n + 1) for j in range(n)], "ice", lens)
        spots = []
        for i in range(34):                               # snow grains (white, irregular) packed around the bubbles
            for _ in range(20):
                ang, rr = rnd.uniform(0, 6.28), 0.27 * math.sqrt(rnd.random())
                q = (rr * math.cos(ang), rr * math.sin(ang))
                if all(math.hypot(q[0] - x, q[1] - z) > 0.075 for x, z, _r in spots):
                    break
            r = rnd.uniform(0.014, 0.022)
            spots.append((q[0], q[1], r))
            g = uv_sphere(f"Grain{i:02d}", r, "grain", seg=5, ring=3, sz=rnd.uniform(0.5, 0.9), parent=lens,
                          center=(q[0], -0.03, q[1]))
            g.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
        k = 0
        for i in range(400):                              # round air bubbles in the gaps (most of the volume)
            ang, rr = rnd.uniform(0, 6.28), 0.25 * math.sqrt(rnd.random())
            x, z = rr * math.cos(ang), rr * math.sin(ang)
            r = rnd.uniform(0.026, 0.045)
            if any(math.hypot(x - sx, z - sz) < r + sr + 0.004 for sx, sz, sr in spots) or math.hypot(x, z) + r > 0.29:
                continue
            spots.append((x, z, r))
            bub = uv_sphere(f"Pocket{k:02d}", r, "cold", seg=10, ring=6, parent=lens, center=(0, 0, 0))
            bub.location = (x, -0.03, z)
            ph = rnd.uniform(0, 6.28)
            kscale(bub, 1, 1.0)
            for f in range(B_POCKET - 12, W(37) + 9, 4):  # gentle wobble (round, never snapping)
                w = 0.08 * math.sin(f * 0.55 + ph)
                kscale(bub, f, (1 + w, 1, 1 - w))
            k += 1
            if k >= 30:
                break
        kscale(lens, 1, HIDE)
        grow(lens, B_POCKET - 12, 8)
        shrink(lens, W(37) + 2, 6)
        EVENTS.append((B_POCKET - 10, "bubbles"))
        LABELS.append(("TRAPPED AIR", tuple(c + Vector((0, 0, 0.45))), B_POCKET - 6, W(37)))
        # warm air circulates round the inner perimeter of the dome (section plane), dashes keep running
        f0 = W(38) - 2                                   # "heat"
        ctr = Vector((CX, 0.05, 0.8))
        for j, sc in enumerate((0.88, 0.72, 0.56)):
            pts = []
            for k2 in range(13):                         # up the lamp side, over the top, down the far wall
                t = math.pi * k2 / 12
                p = Vector((CX + RI * math.cos(t), 0.05, 0.12 + (HI - 0.12) * math.sin(t)))
                pts.append(tuple(ctr + sc * (p - ctr)))
            for k2 in range(1, 6):                       # back along the floor to close the loop
                x = CX - RI + 2 * RI * k2 / 6
                pts.append(tuple(ctr + sc * (Vector((x, 0.05, 0.12)) - ctr)))
            pts.append(pts[0])
            guide = self.streamline(f"WarmLoop{j}", pts, "warm", width=0.014)
            self.trim(guide, f0 + 3 * j, 16, B_COLD - f0 - 22 - 3 * j, 6)
            per = 34 - 4 * j
            for d in range(2):                           # two dashes chase each other round each loop
                o = self.streamline(f"WarmDash{j}{d}", pts, "heat", width=0.042)
                for s0 in range(f0 + 4 + 3 * j + d * (int(1.3 * per) + 3) // 2, B_COLD - 4 - int(1.3 * per), int(1.3 * per) + 3):
                    self.dash(o, s0, per, 0.3)
        EVENTS.append((W(40), "crack"))
        # outside: small ice crystals drift down slowly, staying perfect (heat didn't escape)
        for i in range(13):
            x0 = CX + RO + rnd.uniform(0.35, 2.2)
            z0 = rnd.uniform(0.5, 2.8)
            fl = empty(f"Crystal{i:02d}", (x0, rnd.uniform(-0.3, -0.05), z0))
            sz = 0.045 if i else 0.075                   # one a bit bigger, near the wall
            if i == 0:
                fl.location = (CX + RO + 0.35, -0.08, 0.95)
            for a in range(3):
                arm = box(f"Crystal{i:02d}Arm{a}", -sz, sz, -0.004, 0.004, -0.005, 0.005, "grain", fl)
                arm.rotation_euler = (0, math.radians(60 * a), 0)
            a0, a1 = W(38) + rnd.randrange(0, 10), B_COLD - 2
            z_start = fl.location.z
            key(fl, "location", a0 - 8, tuple(fl.location), "LINEAR")
            key(fl, "location", a1 + 6, (fl.location.x - 0.15, fl.location.y, z_start - 0.45), "LINEAR")
            key(fl, "rotation_euler", a0 - 8, (0, 0, 0), "LINEAR")
            key(fl, "rotation_euler", a1 + 6, (0, math.radians(rnd.choice((-1, 1)) * 70), 0), "LINEAR")
            kscale(fl, 1, HIDE)
            grow(fl, a0 - 8, 8)
            shrink(fl, a1, 6)
        LABELS.append(("STILL FROZEN", (CX + RO + 1.2, -0.1, 0.45), W(40), B_COLD - 4))

    def snowfall(self):
        """blizzard at night; every flake shrinks out before it wraps (C1)"""
        per = 54
        for i in range(140):
            o = uv_sphere(f"Flake{i:03d}", 0.022, "block", seg=6, ring=3)
            x, y = rnd.uniform(-6, 6), rnd.uniform(-3.5, 5)
            ph = rnd.randrange(per)
            for f0 in range(1 - ph, FRAMES + 1, per):
                if not (self.is_night(f0) or self.is_night(f0 + per)):
                    continue
                a, b = max(1, f0), min(FRAMES, f0 + per)
                top = (x + 1.2, y, 5.5)
                pos = lambda f: (top[0] - 2.4 * (f - f0) / per, y, top[2] - 5.5 * (f - f0) / per)  # noqa: E731
                key(o, "location", a, pos(a), "LINEAR")
                key(o, "location", b, pos(b), "LINEAR")
                on = self.is_night(a) and self.is_night(b)
                kscale(o, a, HIDE, "LINEAR")
                kscale(o, min(b, a + 5), 1.0 if on else HIDE, "LINEAR")
                kscale(o, max(a + 5, b - 5), 1.0 if on else HIDE, "LINEAR")
                kscale(o, b, HIDE, "LINEAR")

    def aurora(self):
        for i in range(3):
            v, f = [], []
            n = 24
            org = Vector((0, 150 + 15 * i, 38 + 8 * i))
            for j in range(n + 1):
                x = -90 + 180 * j / n
                z = 6 * math.sin(j * 0.6 + i)
                y = 10 * math.cos(j * 0.4 + i)
                v += [(x, y, z), (x, y, z + 14 - 3 * i)]
            for j in range(n):
                f.append((2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1))
            o = mesh_obj(f"Aurora{i}", v, f, "aurora")
            o.location = org
            kscale(o, 1, 1.0)
            shrink(o, REW0 + 2, 8)
            kscale(o, B_END - 6 + 5 * i, HIDE)
            kscale(o, B_END + 14 + 5 * i, 1.0)
        EVENTS.append((B_END, "chime"))

    def labels_and_events(self):
        LABELS.append(("+16°C INSIDE", (CX + 0.5, 0.0, 1.0), W(6) - 2, B_MADE - 4))
        LABELS.append(("WIND-PACKED SNOW", (-0.2, 0.0, -0.15), B_CUT + 6, B_STACK - 2))
        LABELS.append(("SPIRAL", (CX - 1.1, 0.0, 1.2), B_SPIRAL, B_KEY - 4))
        LABELS.append(("KEY BLOCK", (CX, 0.3, HO + 0.25), B_KEY + 4, B_AIR - 2))
        LABELS.append(("TUNNEL", ((TUN_X0 + TUN_X1) / 2, 0.0, 0.95), B_LOW + 4, B_SINK + 10))
        LABELS.append(("COLD TRAP", ((TUN_X0 + TUN_X1) / 2, 0.0, TUN_FLOOR - 0.15), B_SINK + 16, B_BODY - 2))
        LABELS.append(("LAMP", tuple(LAMP + Vector((0, 0, 0.45))), B_LAMP + 2, B_END - 4))
        LABELS.append(("WARM", (CX + 0.2, 0.0, 1.35), W(67), B_END - 4))
        EVENTS.append((B_MADE - 2, "rewind"))
        EVENTS.append((W(3), "whoosh"))                 # drone dive

    # ---- camera: one continuous shot (frames are relative to the beats). Loops: last frame = first frame.
    @staticmethod
    def iso(az, dist=150.0, lens=200.0, el=35.0):
        """near-orthographic isometric diorama view (long lens from far away), azimuth from -y toward +x"""
        T = Vector((CX - 0.6, 1.0, 0.0))
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        return tuple(T + dist * d), tuple(T), lens

    def waypoints(self):
        """v3 (review rmxjbwqhk): iso diorama opening with a mild orbit, no handheld wiggle; ends on the same pose"""
        iso = self.iso
        p0, t0, l0 = iso(45)
        return [
            (1, p0, t0, l0, 0),                                                         # iso diorama
            (46, *iso(38), 0),                                                          # mild orbit
            (W(3) - 2, *iso(30, 140, 190), 0, "stop"),                                  # then one smooth spiral dive
            (B_MADE - 4, (0.9, -2.9, 0.5), (1.5, 0.8, 0.4), 28, 0, "stop"),             # ... into the X-ray: +16
            (REW1, (-0.6, -9.0, 5.2), (0.4, 1.8, -0.2), 26, -4),                        # rewind: fast pull back + up
            (B_CUT + 20, (0.6, -4.8, 1.5), (0.3, 0.8, -0.3), 26, -2),                   # swing down to the section
            (B_STACK - 4, (-0.3, -4.0, 1.1), (0.4, 0.8, 0.0), 28, 0),
            (B_SPIRAL, (-2.8, -3.6, 2.2), (0.6, 0.9, 0.6), 28, -4),                     # rise with the spiral
            (B_KEY - 2, (-0.7, -2.6, 4.3), (0.8, 1.2, 1.5), 28, -2),
            (B_AIR + 2, (0.6, -2.0, 5.3), (0.8, 1.0, 1.8), 30, 0, "stop"),                      # down on the key block
            (B_POCKET - 6, (2.3, -1.5, 1.1), (2.9, 0.2, 0.95), 30, 2),                  # close on the wall
            (B_COLD - 6, (2.3, -6.6, 1.3), (2.2, 0.3, 0.95), 26, 0),                     # whole section: warm loops
            (B_COLD + 26, (-3.2, -6.4, 4.4), (-0.6, 1.0, 0.0), 26, -5),                 # night: wide + high
            (B_DOOR + 6, (-3.4, -2.8, 0.7), (-1.6, 0.6, -0.3), 26, -2),                 # follow the cold to the door
            (B_LOW + 22, (-2.9, -2.5, 0.1), (-1.8, 0.6, -0.4), 26, 0),                  # low along the tunnel
            (B_SINK + 30, (-1.4, -2.1, -0.05), (-2.4, 0.6, -0.5), 26, 3, "stop"),
            (B_BODY - 2, (0.3, -3.3, 0.75), (1.5, 0.7, 0.6), 28, 0),                    # rise through the interior
            (B_LAMP + 4, (1.6, -1.6, 0.45), (2.15, 0.6, 0.3), 40, 2),                   # punch in on the lamp
            (B_END - 4, (1.0, -2.7, 1.45), (1.6, 0.8, 0.6), 28, 2),                      # warm platform
            (W(76), (CX, -6.5, 2.6), (CX, 0.6, 0.6), 26, 0, "stop"),                    # back out: the igloo closes
            (FRAMES, p0, t0, l0, 0),                                                    # = frame 1 (loop)
        ]

    def spirals(self):
        """review rmxlezc2u: the dive and the pull-out are each ONE smooth spiral (no waypoint bumps): target,
        azimuth, elevation, log-distance and log-lens all follow a single eased parameter"""
        wp = {w[0]: w for w in self.WAYPOINTS}
        a0, a1 = W(3) - 2, B_MADE - 4
        e0 = W(76)
        return [(a0, a1, wp[a0], wp[a1]), (e0, FRAMES, wp[e0], wp[FRAMES])]

    @staticmethod
    def spiral(A, B, u):
        """A, B: waypoints (f, pos, tgt, lens, roll). Smootherstep in u: zero velocity and acceleration at both ends"""
        s = u * u * u * (u * (6 * u - 15) + 10)
        ta, tb = Vector(A[2]), Vector(B[2])

        def polar(w):
            o = Vector(w[1]) - Vector(w[2])
            return math.atan2(o.x, -o.y), math.asin(o.z / o.length), o.length
        (aa, ea, da), (ab, eb, db) = polar(A), polar(B)
        if ab - aa > math.pi:
            ab -= 2 * math.pi
        elif aa - ab > math.pi:
            ab += 2 * math.pi
        az, el = aa + (ab - aa) * s, ea + (eb - ea) * s
        d = math.exp(math.log(da) + (math.log(db) - math.log(da)) * s)
        tgt = ta.lerp(tb, s)
        pos = tgt + d * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        lens = math.exp(math.log(A[3]) + (math.log(B[3]) - math.log(A[3])) * s)
        return pos, tgt, lens, A[4] + (B[4] - A[4]) * s

    @staticmethod
    def spline(wp, f, idx):
        """non-uniform Catmull-Rom (cubic Hermite) through the waypoints"""
        ts = [w[0] for w in wp]
        vs = [Vector(w[idx]) if idx < 3 else Vector((w[idx], 0, 0)) for w in wp]
        f = max(ts[0], min(ts[-1], f))
        i = max(j for j in range(len(ts) - 1) if ts[j] <= f) if f < ts[-1] else len(ts) - 2

        def tan(j):
            """monotone (Fritsch-Carlson style) tangents: eased, never overshoots a waypoint"""
            if j == 0 or j == len(ts) - 1 or (len(wp[j]) > 5 and wp[j][5] == "stop"):
                return Vector((0, 0, 0))                    # a "stop" waypoint: arrive at rest (a spiral starts there)
            out = Vector((0, 0, 0))
            for c in range(3):
                d0 = (vs[j][c] - vs[j - 1][c]) / (ts[j] - ts[j - 1])
                d1 = (vs[j + 1][c] - vs[j][c]) / (ts[j + 1] - ts[j])
                out[c] = 0.0 if d0 * d1 <= 0 else 2.0 / (1.0 / d0 + 1.0 / d1)
            return out
        t0, t1 = ts[i], ts[i + 1]
        h = t1 - t0
        u = (f - t0) / h
        h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        return h00 * vs[i] + h10 * h * tan(i) + h01 * vs[i + 1] + h11 * h * tan(i + 1)

    def camera(self):
        scene = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.clip_start, cd.clip_end = 0.05, 800
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
        self.cam = cam
        wp = self.WAYPOINTS = self.waypoints()
        spirals = self.spirals()

        def state(f):
            for f0, f1, A, B in spirals:
                if f0 <= f <= f1:
                    return self.spiral(A, B, (f - f0) / (f1 - f0)) + (True,)
            return (self.spline(wp, f, 1), self.spline(wp, f, 2), self.spline(wp, f, 3).x, self.spline(wp, f, 4).x, False)
        raw = {f: state(f) for f in range(-2, FRAMES + 4)}
        # C16: a light Gaussian pass over the waypoint spline (sigma 4 frames) rounds off the hard starts and
        # stops at waypoints; the spirals stay exact, and frame 1 / FRAMES keep their exact pose (loop)
        st = {}
        for f, r in raw.items():
            n = min(10, max(0, f - 1), max(0, FRAMES - f), *[max(0, abs(f - b) - 1) for a0, a1, _, _ in spirals for b in (a0, a1)])
            if r[4] or n == 0:
                st[f] = r
                continue
            ws = [(math.exp(-0.5 * (k / 4.0) ** 2), raw[f + k]) for k in range(-n, n + 1)]
            tw = sum(w for w, _ in ws)
            p_ = sum((w * x[0] for w, x in ws), Vector()) / tw
            t_ = sum((w * x[1] for w, x in ws), Vector()) / tw
            l_ = math.exp(sum(w * math.log(x[2]) for w, x in ws) / tw)
            st[f] = (p_, t_, l_, sum(w * x[3] for w, x in ws) / tw, False)
        pos = {f: st[f][0] for f in st}
        bank = {}
        for f in range(0, FRAMES + 2):
            acc = pos[f + 1] - 2 * pos[f] + pos[f - 1]
            fwd = (st[f][1] - pos[f]).normalized()
            right = fwd.cross(Vector((0, 0, 1))).normalized()
            near = max(0.0, min(1.0, (25.0 - (st[f][1] - pos[f]).length) / 10.0))
            # no banking on the far iso poses or inside the spirals (it read as a shake there)
            bank[f] = 0.0 if st[f][4] else near * max(-0.1, min(0.1, -acc.dot(right) * 28))
        prev = None
        for f in range(1, FRAMES + 1):
            loc = pos[f].copy()
            tgt = st[f][1]
            lens = st[f][2]
            win = [bank[g] for g in range(max(0, f - 8), min(FRAMES + 1, f + 9))]
            roll = math.radians(st[f][3]) + sum(win) / len(win)
            q = (tgt - loc).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), roll)
            rot = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
            prev = rot
            key(cam, "location", f, tuple(loc), "LINEAR")
            key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
            cd.lens = lens
            cd.keyframe_insert("lens", frame=f)
            set_interp(cd, "lens", f, "LINEAR")

    def build(self):
        self.world()
        self.ground()
        self.blocks()
        self.animate_blocks()
        self.cast()
        self.lamp()
        self.cozy()
        self.air()
        self.body_heat()
        self.heat_lines()
        self.wind()
        self.xray()
        self.snowfall()
        self.aurora()
        self.labels_and_events()
        self.camera()


def setup_render(scene, width=1080, height=1920, fps=30, samples=1):
    """blockout: Workbench (fast, flat). The styled stage switches to EEVEE + toonreel.anime."""
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.display.render_aa = "8"
    scene.view_settings.view_transform = "Standard"


def export_meta(path, cam):
    scene = bpy.context.scene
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
        "chips": [[1, W(3) - 2, "−40°C"], [REW1 - 4, B_STACK - 1, "Hour 0"], [B_STACK, B_AIR - 1, "Hour 1"],
                  [B_COLD + 4, B_LOW - 1, "Night"], [W(77), FRAMES, "−40°C"]],
        "cross": [B_DOOR - 2, B_LOW - 4],
        "grade": {"contrast": 1.0, "saturation": 1.0, "vignette": 0.0, "grain": 0.0},
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/igloo/block50")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=50)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    ap.add_argument("--cam", default=None)
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=FPS)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    print(f"frames: {FRAMES}  objects: {len(bpy.data.objects)}  beats: cut {B_CUT} stack {B_STACK} key {B_KEY} "
          f"air {B_AIR} cold {B_COLD} low {B_LOW} sink {B_SINK} lamp {B_LAMP} end {B_END}")
    if a.cam:                                          # debug view: x,y,z,tx,ty,tz,lens
        v = [float(t) for t in a.cam.split(",")]
        s.cam.animation_data_clear()
        s.cam.data.animation_data_clear()
        s.cam.location = v[:3]
        s.cam.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler()
        s.cam.data.lens = v[6]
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
