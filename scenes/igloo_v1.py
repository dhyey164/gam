"""Igloo short #16 "How Igloos Stay Warm at -40" (about 29 s): one continuous camera over a cut-away snowfield.

Stage 1 = BLOCKOUT (Workbench, flat greys plus a few story tints) to judge motion and camera only.
Beat timings come from the narration's word timestamps (out/igloo/voice/words.json).

    .venv/bin/python scenes/igloo_v1.py --stills 30,200,300,420,520,640,740,860 --scale 50 --out out/igloo/block_stills
    .venv/bin/python scenes/igloo_v1.py --meta out/igloo/meta.json
    .venv/bin/python scenes/igloo_v1.py --scale 50 --out out/igloo/block50          # whole blockout (Workbench, fast)

Locally in Blender 5.2 (Windows):  blender -b -P scenes/igloo_v1.py -- --scale 50 --out out/igloo/block50

Every animated element and what it means (C6):
  blocks        each wall block is a slab cut from the floor pit (rewind sends them back into the pit)
  pit / trench  the floor drops as slabs are lifted out; in beat 7 the tunnel floor is dug lower (cold trap)
  builder       walks in with a snow knife, cuts and lifts every slab, steps back to watch the key block land
  family        partner + child + husky walk over the snow and crawl in through the tunnel
  lamp          carried in by the partner, lit on "lamp"
  cold air      blue puffs blow in through the door, then sink and pool in the dug-down tunnel
  warm air      amber puffs rise from the lamp and people and gather under the dome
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
QA_ZFRAMES = [30, 230, 330, 440, 560, 680, 780, 860]
rnd = random.Random(16)

# ---- set dimensions (metres). Dome centre on the cut plane y=0; tunnel runs to -x.
CX = 0.8                                        # dome centre x
RI, RO, HI, HO = 1.75, 2.0, 1.8, 2.05           # inner/outer radius and height of the shell (ground z=0)
PLAT_X = 1.1                                    # sleeping platform (uncut snow) starts here
FLOOR, TUN_FLOOR = -0.4, -0.8                   # dug living floor, dug-down tunnel floor (cold trap)
TUN_X0, TUN_X1, TUN_W = -3.4, -0.4, 0.5         # trench x range and half-width (y 0..0.5)
RAMP_X = -4.4                                   # entrance ramp from the surface down to the trench
LAMP = Vector((2.15, 0.42, 0.0))

PAL = {                                         # blockout greys + story tints only
    "snow": (0.86, 0.87, 0.89), "cut": (0.74, 0.76, 0.80), "block": (0.95, 0.95, 0.96),
    "cell": (0.80, 0.83, 0.88), "person": (0.55, 0.42, 0.34), "kid": (0.72, 0.48, 0.30),
    "dog": (0.45, 0.45, 0.48), "lamp": (0.55, 0.52, 0.48), "flame": (1.0, 0.80, 0.25),
    "cold": (0.18, 0.47, 0.74), "warm": (0.95, 0.68, 0.35), "aurora": (0.50, 0.94, 0.69),
    "far": (0.80, 0.82, 0.86), "wood": (0.75, 0.60, 0.45), "knife": (0.3, 0.3, 0.32), "glow": (1.0, 0.85, 0.5),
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
        g = box("Ground", -60, 60, 0, 60, -40, 0, "snow")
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
        mesh_obj("FarField", [(-400, 60, 0), (400, 60, 0), (400, 500, 0), (-400, 500, 0)], [(0, 1, 2, 3)], "snow")
        for i, (x, y, r) in enumerate([(-16, 34, 1.6), (13, 28, 1.4), (27, 48, 1.8), (-30, 55, 1.5)]):
            d = uv_sphere(f"FarIgloo{i}", r, "far", seg=14, ring=6)
            d.location = (x, y, -0.02 * r)
            for v in d.data.vertices:
                v.co.z = max(0.0, v.co.z)
            self.far_igloos = getattr(self, "far_igloos", []) + [d]
        for i in range(6):                               # pressure ridges: tilted slabs
            b = box(f"Ridge{i}", -1.2, 1.2, -0.25, 0.25, -0.3, 0.5, "far")
            b.location = (-22 + i * 9 + rnd.uniform(-2, 2), 18 + rnd.uniform(0, 6), 0)
            b.rotation_euler = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.35, 0.35), rnd.uniform(0, 3.1))
        for i in range(5):                               # low white hills
            h = uv_sphere(f"Hills{i}", 30, "far", seg=16, ring=8, sz=0.18)
            h.location = (-110 + i * 55, 110 + rnd.uniform(-10, 10), 0)
        for i in range(7):                               # pale mountains at ~200 m
            m = cyl(f"Mountains{i}", rnd.uniform(40, 60), rnd.uniform(22, 34), "far", seg=7, r2=0.5)
            m.location = (-260 + i * 85, 210 + rnd.uniform(-20, 20), -1)
        # sled (prop) parked outside on the right
        sled = empty("Sled", (4.3, 2.2, 0))
        box("SledDeck", -0.8, 0.8, -0.28, 0.28, 0.12, 0.2, "wood", sled)
        for s in (-0.25, 0.25):
            box("SledRunner", -0.9, 0.9, s - 0.03, s + 0.03, 0.0, 0.12, "wood", sled)
        sled.rotation_euler.z = 0.35

    def pit_rects(self):
        """floor pit = 0.5 m cells inside the dome, left of the platform: (x0, x1, y0, y1, z_floor)"""
        out = []
        xs = [PLAT_X - 0.5 * k for k in range(4, -1, -1)]
        for j in range(3):
            y0, y1 = 0.5 * j, 0.5 * (j + 1)
            for i in range(len(xs) - 1):
                x0, x1 = xs[i], xs[i + 1]
                if all(math.hypot(x - CX, y) <= 1.72 for x in (x0, x1) for y in (y0, y1)):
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
        ROW, CAP, PASSES = math.radians(13), math.radians(78), 6
        specs = []                                      # (kind, P)
        for p in range(PASSES + 1):
            def bot(th, p=p):
                return max(0.0, (p - 1 + th / math.pi) * ROW) + (G / RO if p else 0.0)

            def top(th, p=p):
                return min(CAP, (p + th / math.pi) * ROW) - G / RO
            mid = min(CAP - ROW / 2, (p + 0.5) * ROW)
            n = max(3, round(math.pi * RO * math.cos(mid) / 0.62))
            for k in range(n):
                th0, th1 = k / n * math.pi, (k + 1) / n * math.pi
                if top(0.5 * (th0 + th1)) - bot(0.5 * (th0 + th1)) < math.radians(2.5):
                    continue
                gth = G / (RO * max(0.2, math.cos(mid)))
                th0g, th1g = (th0 + gth if k else th0), (th1 - gth if k < n - 1 else th1)
                P = self.dome_param(th0g, th1g, bot, top)
                c = P(0.5, 0.5, 0.5)
                if c.x < CX - 1.0 and c.y < 0.9 and c.z < 0.75:      # the doorway into the tunnel
                    continue
                specs.append(("dome", P))
        key_P = self.dome_param(0.0, math.pi, lambda th: CAP + G / RO, lambda th: math.radians(86))
        specs.append(("key", key_P))                    # vent hole stays open above 86 deg
        arch = []
        segs = [(-3.35, -2.8), (-2.79, -2.24), (-2.23, -1.68), (-1.67, -1.15)]
        for x0, x1 in segs:
            for a0, a1 in ((0.0, math.pi / 4 - 0.006), (math.pi / 4 + 0.006, math.pi / 2)):
                def P(u, v, w, x0=x0, x1=x1, a0=a0, a1=a1):
                    a = a0 + v * (a1 - a0)
                    r = 0.58 + w * 0.24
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
            o, sk = self.block_mesh(f"Block{i:02d}_{kind}", P, Q)
            self.block_objs.append((kind, o, sk, Q(0.5, 0.5, 0.5), P(0.5, 0.5, 0.5)))

        # lower trench cells: dug out in beat 7, thrown onto a snowbank by the ramp
        self.trench_objs = []
        for i in range(6):
            x0, x1 = TUN_X0 + 0.5 * i + 0.003, TUN_X0 + 0.5 * (i + 1) - 0.003
            Q = lambda u, v, w, x0=x0, x1=x1: Vector((x0 + u * (x1 - x0), 0.003 + w * (TUN_W - 0.006),  # noqa: E731
                                                      TUN_FLOOR + 0.003 + v * (-FLOOR - 0.006)))
            bx, by = -4.9 + 0.55 * (i % 3), 2.4 + 0.5 * (i // 3)
            bz = 0.0 if i < 3 else 0.0
            P = lambda u, v, w, bx=bx, by=by, bz=bz, i=i: Vector((bx + u * 0.5, by + w * 0.44,  # noqa: E731
                                                                  bz + 0.003 + v * (0.38 - 0.003)))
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

    # ---- people (low-poly blockout capsules), built at the origin of an empty
    def person(self, name, h=1.0, m="person"):
        root = empty(name)
        body = cyl(name + "Body", 0.17 * h, 0.95 * h, m, seg=10, parent=root, r2=0.13 * h)
        head = uv_sphere(name + "Head", 0.14 * h, m, parent=root, center=(0, 0, 1.12 * h))
        hood = uv_sphere(name + "Hood", 0.17 * h, m, parent=root, center=(-0.02, 0, 1.14 * h))
        hood.scale = (1, 1, 1)
        arm = box(name + "Arm", -0.04, 0.04, -0.04, 0.04, -0.5 * h, 0, m)
        arm_piv = empty(name + "ArmPivot", (0.0, -0.2 * h, 0.85 * h))
        arm_piv.parent = root
        arm.parent = arm_piv
        _ = (body, head)
        return root, arm_piv

    def walk(self, root, pts, bob=0.05, period=10):
        """pts: [(frame, (x,y,z), yaw_deg)]; adds a step bob between keys"""
        for f, p, yaw in pts:
            key(root, "location", f, p, "BEZIER")
            key(root, "rotation_euler", f, (0, 0, math.radians(yaw)), "BEZIER")
        for (f0, p0, _), (f1, p1, _) in zip(pts, pts[1:]):
            if (Vector(p1) - Vector(p0)).length > 0.3:
                for f in range(f0 + period // 2, f1, period):
                    pass  # bob is added in the styled stage with a proper walk cycle

    def cast(self):
        # the builder: walks in on the empty snowfield with a knife, works from the platform
        b, b_arm = self.person("Builder")
        knife = box("Knife", -0.015, 0.015, -0.02, 0.02, -0.75, -0.45, "knife", b_arm)
        _ = knife
        stand = (PLAT_X + 0.75, 0.75, 0.0)
        kscale(b, 1, 1.0)
        shrink(b, REW0 + 4, 6)                                  # rewind: everyone leaves the scene
        self.walk(b, [(REW0 + 3, (1.7, 0.9, 0), 210)])
        self.walk(b, [(B_MADE + 12, (7.5, 1.8, 0), 180), (B_CUT, stand, 200)])
        kscale(b, B_MADE + 5, HIDE)
        kscale(b, B_MADE + 12, 1.0)                             # (off-screen, far right)
        # chop + lift for each of the first slabs, then quicker swings for the time-lapse
        last = -99
        for i, tb in enumerate(self.t_build[:-1]):
            if tb - last < 10:                                  # time-lapse: swing on every other slab only
                continue
            amp = -70 if i < 4 else -40
            key(b_arm, "rotation_euler", tb - 4, (math.radians(amp), 0, 0))
            key(b_arm, "rotation_euler", tb + 2, (math.radians(10), 0, 0))
            last = tb
            cx = self.block_objs[i][3]
            yaw = math.degrees(math.atan2(cx.y - stand[1], cx.x - stand[0])) + 90
            key(b, "rotation_euler", tb - 2, (0, 0, math.radians(yaw)))
        key(b, "rotation_euler", B_KEY - 4, (0, 0, math.radians(180)))
        key(b_arm, "rotation_euler", B_KEY + 10, (math.radians(-150), 0, 0))  # arm up: "it holds!"
        key(b_arm, "rotation_euler", B_KEY + 26, (0, 0, 0))
        self.walk(b, [(B_KEY + 30, stand, 180), (B_AIR + 40, (PLAT_X + 1.0, 0.95, 0), 200)])
        # family: partner (with the lamp) + child + husky arrive over the snow and crawl through the tunnel
        p, _ = self.person("Partner")
        k, _ = self.person("Child", h=0.65, m="kid")
        dog = empty("Husky")
        bod = uv_sphere("HuskyBody", 0.18, "dog", seg=10, ring=6, sz=0.8, parent=dog, center=(0, 0, 0.25))
        bod.scale = (1.6, 1.0, 1.0)
        uv_sphere("HuskyHead", 0.12, "dog", parent=dog, center=(0.3, 0, 0.42))
        for o in (p, k, dog):
            kscale(o, 1, 1.0)
            shrink(o, REW0 + 6, 6)
            kscale(o, B_AIR + 27, HIDE)
            kscale(o, B_AIR + 34, 1.0)                          # off-screen, far left
        a0 = B_AIR + 36
        route = [(-9.5, 0.3, 0), (RAMP_X - 0.2, 0.25, 0), (TUN_X0 + 0.1, 0.25, FLOOR), (TUN_X1 - 0.1, 0.25, FLOOR)]
        for o, dst, lag, crouch in ((p, (PLAT_X + 0.35, 0.8, 0), 0, 0.5), (k, (PLAT_X + 0.7, 1.25, 0), 8, 0.85),
                                    (dog, (RAMP_X - 0.5, 1.1, 0), 4, 1.0)):
            fr = [a0 + lag, a0 + lag + 34, a0 + lag + 44, a0 + lag + 62, a0 + lag + 74]
            pts = [(fr[0], route[0], 0), (fr[1], route[1], 0)]
            if o is not dog:
                pts += [(fr[2], route[2], 0), (fr[3], route[3], 0), (fr[4], dst, 20)]
                kscale(o, fr[1], 1.0)
                kscale(o, fr[2], (1, 1, crouch))                # crawl through the low tunnel
                kscale(o, fr[3], (1, 1, crouch))
                kscale(o, fr[4], 1.0)
            else:
                pts += [(fr[2], dst, 120)]
                kscale(o, fr[2] + 6, (1, 1, 0.55))              # curls up by the entrance
            key(o, "location", B_AIR + 26, route[0], "BEZIER")       # moved off-stage while hidden
            self.walk(o, pts)
            # hook state (frame 1) = final positions
            key(o, "location", 1, dst if o is not dog else dst, "CONSTANT")
            key(o, "rotation_euler", 1, (0, 0, math.radians(20 if o is not dog else 120)), "CONSTANT")
            if o is dog:
                kscale(o, 1, (1, 1, 0.55))
                kscale(o, REW0 + 6, (1, 1, 0.55))
        key(b, "location", 1, (PLAT_X + 1.0, 0.95, 0), "BEZIER")
        # family settles (sits) for the loop
        for o in (b, p, k):
            kscale(o, B_END - 4, 1.0)
            kscale(o, B_END + 8, (1, 1, 0.72))
        for o in (b, p, k):                                     # sitting at the hook too
            kscale(o, 1, (1, 1, 0.72))
            kscale(o, REW0, (1, 1, 0.72))
        self.partner, self.lamp_arrive = p, a0 + 74

    def lamp(self):
        lamp = empty("LampRoot")
        cyl("LampBowl", 0.13, 0.07, "lamp", seg=12, parent=lamp, r2=0.17)
        flame = uv_sphere("Flame", 0.07, "flame", seg=8, ring=5, sz=1.6, parent=lamp, center=(0, 0, 0.0))
        flame.location = (0, 0, 0.09)
        glow = uv_sphere("Glow", 0.5, "glow", seg=12, ring=6, parent=lamp)
        glow.location = (0, 0, 0.2)
        # carried in by the partner (follows her route, offset to her hand), then set down
        for f in range(B_AIR + 36, self.lamp_arrive + 1, 2):
            bpy.context.scene.frame_set(f)
            loc = self.partner.matrix_world @ Vector((0.0, -0.25, 0.55))
            key(lamp, "location", f, tuple(loc), "LINEAR")
        key(lamp, "location", self.lamp_arrive + 8, tuple(LAMP), "BEZIER")
        key(lamp, "location", 1, tuple(LAMP), "CONSTANT")
        kscale(lamp, 1, 1.0)
        shrink(lamp, REW0 + 5, 6)
        kscale(lamp, B_AIR + 27, HIDE)
        kscale(lamp, B_AIR + 34, 1.0)
        # flame: lit in the hook, snuffed by the rewind, lit again on "lamp" (C10 ramps)
        kscale(flame, 1, 1.0)
        shrink(flame, REW0 + 2, 6)
        grow(flame, B_LAMP - 2, 8)
        EVENTS.append((B_LAMP, "chime"))
        kscale(glow, 1, 1.0)
        shrink(glow, REW0 + 2, 6)
        grow(glow, B_LAMP + 2, 14)
        glow.hide_render = True                                  # blockout: the warm glow is shown by the puffs

    def air(self):
        """cold (blue) and warm (amber) puffs. Paths are keyed per puff; puffs grow in / shrink out (no pops)"""
        self.cold = []
        for i in range(26):
            o = uv_sphere(f"ColdAir{i:02d}", 0.06, "cold", seg=8, ring=5)
            y = rnd.uniform(0.08, 0.42)
            pool = Vector((rnd.uniform(TUN_X0 + 0.25, TUN_X1 - 0.3), y, TUN_FLOOR + rnd.uniform(0.07, 0.28)))
            # hook: pooled in the trench, gently bobbing
            key(o, "location", 1, tuple(pool), "BEZIER")
            kscale(o, 1, 1.0)
            shrink(o, REW0 + 1 + i % 6, 6)
            # threat: blows in from the left over the snow, down the ramp, through the door, toward the family
            s = B_COLD + 4 + i * 2
            pts = [(s - 10, (-7.2, y, 0.9 + rnd.uniform(0, 0.4))), (s + 14, (RAMP_X, y, 0.25)),
                   (s + 24, (TUN_X0 + 0.3, y, FLOOR + 0.2)), (s + 40, (TUN_X1 + 0.2, y, FLOOR + 0.2)),
                   (s + 52, (PLAT_X - 0.1 + rnd.uniform(-0.3, 0.2), y + rnd.uniform(0.2, 0.6), FLOOR + 0.25))]
            key(o, "location", s - 17, pts[0][1], "BEZIER")
            grow(o, s - 16, 6)
            path_keys(o, pts)
            # fix: the dug-down tunnel catches it: back out and down into the cold trap
            t0 = max(pts[-1][0] + 16, B_SINK + i % 8)
            path_keys(o, [(t0, (TUN_X1 - 0.1, y, FLOOR + 0.1)), (t0 + 18, tuple(pool))])
            for f in range(t0 + 30, FRAMES + 1, 24):
                key(o, "location", f, tuple(pool + Vector((0.03 * math.sin(f * 0.2 + i), 0, 0.02 * math.sin(f * 0.13 + i)))))
            self.cold.append(o)
        EVENTS.extend([(B_COLD + 6, "whoosh"), (B_DOOR, "nope"), (B_SINK + 6, "whoosh")])
        self.warm = []
        for i in range(22):
            o = uv_sphere(f"WarmAir{i:02d}", 0.07, "warm", seg=8, ring=5)
            ang = rnd.uniform(0.15, math.pi - 0.15)
            r = rnd.uniform(0.4, 1.15)
            spot = Vector((CX + r * math.cos(ang), rnd.uniform(0.15, 1.1), rnd.uniform(1.0, 1.55)))
            key(o, "location", 1, tuple(spot), "BEZIER")
            kscale(o, 1, 1.0)
            shrink(o, REW0 + 1 + i % 5, 6)
            s = B_LAMP + 4 + i * 2
            src = LAMP + Vector((rnd.uniform(-0.1, 0.1), 0, 0.25)) if i % 2 == 0 else \
                Vector((PLAT_X + rnd.uniform(0.3, 1.0), rnd.uniform(0.6, 1.2), 1.0))
            key(o, "location", s - 1, tuple(src), "BEZIER")
            grow(o, s, 6)
            key(o, "location", s + 34, tuple(spot), "BEZIER")
            for f in range(s + 50, FRAMES + 1, 26):
                key(o, "location", f, tuple(spot + Vector((0.05 * math.sin(f * 0.11 + i), 0, 0.03 * math.sin(f * 0.17 + i)))))
            self.warm.append(o)

    def pockets(self):
        """beat 5: the cut face of a wall block, magnified: mostly air (bubbles in a ring lens)"""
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
        for i in range(16):
            ang, rr = rnd.uniform(0, 6.28), 0.26 * math.sqrt(rnd.random())
            b = uv_sphere(f"Pocket{i}", rnd.uniform(0.025, 0.05), "cold", seg=8, ring=4, sz=0.3, parent=lens,
                          center=(rr * math.cos(ang), -0.004, rr * math.sin(ang)))
            _ = b
        kscale(lens, 1, HIDE)
        grow(lens, B_POCKET - 10, 8)                 # magnifier opens on "air"
        shrink(lens, B_COLD - 4, 6)
        EVENTS.append((B_POCKET - 8, "bubbles"))
        LABELS.append(("MOSTLY AIR", tuple(c + Vector((0, 0, 0.45))), B_POCKET - 4, B_COLD - 6))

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
            kscale(o, B_END + 14 + 5 * i, 1.0)            # unrolls in (C10 ramp)
        EVENTS.append((B_END, "chime"))

    def labels_and_events(self):
        LABELS.append(("WIND-PACKED SNOW", (-0.2, 0.0, -0.15), B_CUT + 6, B_STACK - 2))
        LABELS.append(("SPIRAL", (CX - 1.1, 0.0, 1.2), B_SPIRAL, B_KEY - 4))
        LABELS.append(("KEY BLOCK", (CX, 0.3, HO + 0.25), B_KEY + 4, B_AIR - 2))
        LABELS.append(("TUNNEL", ((TUN_X0 + TUN_X1) / 2, 0.0, 0.95), B_LOW + 4, B_SINK + 10))
        LABELS.append(("COLD TRAP", ((TUN_X0 + TUN_X1) / 2, 0.0, TUN_FLOOR - 0.15), B_SINK + 16, B_BODY - 2))
        LABELS.append(("LAMP", tuple(LAMP + Vector((0, 0, 0.45))), B_LAMP + 2, B_END - 4))
        LABELS.append(("WARM", (CX + 0.2, 0.0, 1.35), B_LAMP + 16, B_END - 4))
        LABELS.append(("+16°C INSIDE", (CX + 0.6, 0.0, 0.8), 6, B_MADE - 6))
        EVENTS.append((B_MADE - 2, "rewind"))
        EVENTS.append((REW0 + 6, "whoosh"))

    # ---- camera: one continuous shot (frames are relative to the beats)
    def waypoints(self):
        return [
            (1, (0.7, -2.9, 0.45), (1.5, 0.8, 0.40), 28, 0),                          # hook: low through the cut face
            (B_MADE - 14, (1.9, -2.1, 0.45), (1.7, 0.8, 0.30), 28, 2),                 # slow drift right
            (REW1, (-0.6, -9.0, 5.2), (0.4, 1.8, -0.2), 26, -4),                       # rewind: fast pull back + up
            (B_CUT + 20, (0.6, -4.6, 1.5), (0.3, 0.8, -0.3), 26, -2),                  # swing down to face the section
            (B_STACK - 4, (-0.3, -3.6, 1.0), (0.4, 0.8, 0.0), 28, 0),
            (B_SPIRAL, (-2.6, -3.2, 2.0), (0.6, 0.9, 0.6), 28, -4),                    # rise with the spiral
            (B_KEY - 2, (-0.6, -2.1, 4.0), (0.8, 1.2, 1.4), 28, -2),
            (B_AIR + 2, (0.6, -1.6, 4.9), (0.8, 1.0, 1.6), 30, 0),                     # looking down on the key block
            (B_POCKET - 6, (2.1, -1.4, 1.0), (2.65, 0.2, 0.85), 30, 2),                # close on the wall section
            (B_COLD - 6, (2.4, -0.95, 0.95), (2.7, 0.3, 0.85), 32, 0),
            (B_COLD + 26, (-3.2, -6.2, 4.4), (-0.6, 1.0, 0.0), 26, -5),                # night switch: wide + high
            (B_DOOR + 6, (-3.4, -2.6, 0.7), (-1.6, 0.6, -0.3), 26, -2),                # follow the cold air to the door
            (B_LOW + 22, (-2.9, -2.3, 0.0), (-1.8, 0.6, -0.6), 26, 0),               # low along the tunnel
            (B_SINK + 30, (-1.4, -1.9, -0.25), (-2.4, 0.6, -0.75), 26, 3),
            (B_LAMP - 6, (0.1, -2.5, 0.3), (1.3, 0.8, 0.55), 28, 0),                    # rise through the interior
            (B_END - 4, (1.5, -1.9, 1.25), (1.8, 0.8, 0.7), 28, 2),                    # to the platform
            (FRAMES, (0.3, -10.5, 5.5), (0.6, 2.5, 1.3), 30, 0),                       # pull back + up over the snowfield
        ]

    @staticmethod
    def spline(wp, f, idx):
        """non-uniform Catmull-Rom (cubic Hermite) through the waypoints"""
        ts = [w[0] for w in wp]
        vs = [Vector(w[idx]) if idx < 3 else Vector((w[idx], 0, 0)) for w in wp]
        f = max(ts[0], min(ts[-1], f))
        i = max(j for j in range(len(ts) - 1) if ts[j] <= f) if f < ts[-1] else len(ts) - 2

        def tan(j):
            """monotone (Fritsch-Carlson style) tangents: eased, never overshoots a waypoint"""
            if j == 0 or j == len(ts) - 1:
                return Vector((0, 0, 0))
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
        pos = {f: self.spline(wp, f, 1) for f in range(-2, FRAMES + 4)}
        bank = {}
        for f in range(0, FRAMES + 2):
            acc = pos[f + 1] - 2 * pos[f] + pos[f - 1]
            fwd = (self.spline(wp, f, 2) - pos[f]).normalized()
            right = fwd.cross(Vector((0, 0, 1))).normalized()
            bank[f] = max(-0.1, min(0.1, -acc.dot(right) * 28))
        prev = None
        for f in range(1, FRAMES + 1):
            loc = pos[f].copy()
            tgt = self.spline(wp, f, 2)
            lens = self.spline(wp, f, 3).x
            win = [bank[g] for g in range(max(0, f - 8), min(FRAMES + 1, f + 9))]
            roll = math.radians(self.spline(wp, f, 4).x) + sum(win) / len(win)
            loc += Vector((0.02 * math.sin(f / 23.0), 0.012 * math.sin(f / 31.0 + 1), 0.016 * math.sin(f / 19.0 + 2)))
            tgt += Vector((0.01 * math.sin(f / 29.0 + 3), 0, 0.008 * math.sin(f / 17.0)))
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
        self.air()
        self.pockets()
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
        "chips": [[4, REW0 - 2, "−40°C"], [REW1 - 4, B_STACK - 1, "Hour 0"], [B_STACK, B_AIR - 1, "Hour 1"],
                  [B_COLD + 4, B_LOW - 1, "Night"], [B_END + 4, FRAMES, "−40°C"]],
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
