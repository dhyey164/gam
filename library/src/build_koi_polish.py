"""Koi set polish for #27: pond coping, lily pads and flower, waterfall rocks. No gaps where pieces meet (C13).

Coordinates match scenes/koi_v3.py: pond = half-ellipse PR = (2.6, 1.8) on the front cut face (y = 0),
water at WATER_Z = -0.08, turf top at z = 0.06, waterfall centred on x = 0.2 with the ribbon profile
in Scene.waterfall() (ledge A top z ~0.96, ledge B top z ~0.59, ribbon leaves B at y ~1.52).

Collections:
  kit_koi_rim    coping stones round the whole rim + a continuous mortar bed under the joints + accent boulders
  kit_koi_lily   lily_pad_s / _m / _l, lily_flower, lily_bud (origins at the water surface, not placed)
  kit_koi_falls  ledge A, ledge B and packed framing boulders that touch each other, the ledges and the rim
Every rock base sits below the turf top, so nothing floats.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

X, Y = 2.6, 1.8
WATER_Z = -0.08
TURF = 0.06
XC = 0.2
PROFILE = "koi_v3"
# pond27 (scenes/pond27_v1.py): round pond r 1.6, water -0.12, lawn top 0, one waterfall lip at y 1.85, z 0.62
PROFILES = {"koi_v3": dict(X=2.6, Y=1.8, WATER_Z=-0.08, TURF=0.06, XC=0.2),
            "pond27": dict(X=1.6, Y=1.6, WATER_Z=-0.12, TURF=0.0, XC=0.0)}

COLS = {"stone_a": "#9a958c", "stone_b": "#8a8378", "stone_c": "#aaa397", "mortar": "#5e5a53",
        "leaf": "#4c9a3d", "leaf_dark": "#3c7d31", "petal": "#f7a8c8", "petal_tip": "#fbe3ee", "lily_center": "#ffd84a"}


def hex_rgba(h):
    h = h.lstrip("#")
    return [(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)] + [1.0]


def mat(key):
    name = "toon_" + key
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = hex_rgba(COLS[key])
    m["toon_color"] = COLS[key]
    return m


def coll(name):
    if PROFILE != "koi_v3":
        name += "_" + PROFILE
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    for o in list(c.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    return c


def finish(name, bm, keys, col, bevel=0.0, smooth=False, loc=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for k in keys:
        me.materials.append(mat(k))
    if smooth:
        me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    col.objects.link(o)
    if bevel:
        md = o.modifiers.new("Bevel", "BEVEL")
        md.width, md.segments, md.limit_method = bevel, 1, "ANGLE"
    return o


def ell(t, d):
    return ((X + d) * math.cos(t), (Y + d) * math.sin(t))


def boulder(bm, rnd, c, r, sc=(1, 1, 0.7), base=TURF - 0.08, mi=0):
    """Lumpy rock whose underside is flattened onto `base`, so it sits in the ground instead of on it."""
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    vs = res["verts"]
    seed = rnd.random() * 10
    for v in vs:
        n = v.co.normalized()
        bump = 1 + 0.12 * math.sin(3.1 * n.x + seed) * math.cos(2.7 * n.y - seed) + rnd.uniform(-0.04, 0.04)
        v.co = Vector((n.x * r * sc[0] * bump, n.y * r * sc[1] * bump, n.z * r * sc[2] * bump)) + Vector(c)
        if v.co.z < base:
            v.co.z = base
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi


# ------------------------------------------------------------------ rim
def rim(rnd):
    col = coll("kit_koi_rim")
    bm = bmesh.new()
    # Split the rim (t = 0..pi) into stones of 0.35-0.6 m arc length; first and last end exactly on y = 0
    ts, t = [0.0], 0.0
    while t < math.pi:
        x, y = ell(t, 0.1)
        step = rnd.uniform(0.35, 0.6) / math.hypot((X + 0.1) * math.sin(t), (Y + 0.1) * math.cos(t))
        t = min(math.pi, t + step)
        if math.pi - t < 0.08:
            t = math.pi
        ts.append(t)
    joint = 0.012
    for i, (t0, t1) in enumerate(zip(ts, ts[1:])):
        d_in, d_out = -0.08, rnd.uniform(0.26, 0.36)      # overhang the water 8 cm, reach 26-36 cm onto the lawn
        top = TURF + rnd.uniform(0.04, 0.08)
        tilt = rnd.uniform(-0.015, 0.015)
        a = t0 + (joint / (X + 0.1) if i else 0.0)
        b = t1 - (joint / (X + 0.1) if t1 < math.pi else 0.0)
        samples = [a + (b - a) * k / 4 for k in range(5)]
        inner = [ell(s, d_in) for s in samples]
        outer = [ell(s, d_out * (0.92 + 0.08 * math.sin(k * 1.7 + i))) for k, s in enumerate(samples)]
        loop = inner + list(reversed(outer))
        lo = [bm.verts.new((x, y, WATER_Z + 0.03)) for x, y in loop]        # bottom just above the water line
        hi = [bm.verts.new((x, y, top + tilt * (k / len(loop) - 0.5) + rnd.uniform(-0.006, 0.006)))
              for k, (x, y) in enumerate(loop)]
        n = len(loop)
        mi = rnd.randrange(3)
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((lo[k], lo[j], hi[j], hi[k])).material_index = mi
        bm.faces.new(hi).material_index = mi
        bm.faces.new(list(reversed(lo))).material_index = mi
    finish("kit_koi_coping", bm, ["stone_a", "stone_b", "stone_c"], col, bevel=0.018)

    # Mortar bed: one continuous band under the joints, so no lawn or water shows between stones
    bm = bmesh.new()
    N = 64
    inner = [ell(math.pi * k / N, -0.06) for k in range(N + 1)]
    outer = [ell(math.pi * k / N, 0.24) for k in range(N + 1)]
    loop = inner + list(reversed(outer))
    lo = [bm.verts.new((x, y, WATER_Z + 0.02)) for x, y in loop]
    hi = [bm.verts.new((x, y, TURF + 0.025)) for x, y in loop]
    n = len(loop)
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((lo[k], lo[j], hi[j], hi[k]))
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))
    finish("kit_koi_mortar", bm, ["mortar"], col)

    # Accent boulders on the back half of the rim (leave the waterfall zone, t ~ 1.35-1.8, to kit_koi_falls)
    bm = bmesh.new()
    for t in (0.35, 0.8, 1.15, 2.05, 2.45, 2.8):
        x, y = ell(t + rnd.uniform(-0.05, 0.05), 0.28)
        r = rnd.uniform(0.18, 0.3)
        boulder(bm, rnd, (x, y, TURF + r * 0.35), r, sc=(rnd.uniform(1.1, 1.5), 1.0, 0.75), base=TURF - 0.02,
                mi=rnd.randrange(3))
    finish("kit_koi_rim_boulders", bm, ["stone_a", "stone_b", "stone_c"], col, smooth=True)
    return col


# ------------------------------------------------------------------ lilies
def lily_pad(name, r, col, rnd):
    bm = bmesh.new()
    notch = 0.42
    n = 28
    c = bm.verts.new((0, 0, 0.012))
    rings = []
    for ring_r, z in ((0.55, 0.006), (1.0, 0.0), (1.06, 0.022)):       # flat middle, upturned edge
        rings.append([bm.verts.new((r * ring_r * math.cos(notch / 2 + (math.tau - notch) * j / n),
                                    r * ring_r * math.sin(notch / 2 + (math.tau - notch) * j / n),
                                    z + rnd.uniform(-0.002, 0.002))) for j in range(n + 1)])
    for j in range(n):
        bm.faces.new((c, rings[0][j], rings[0][j + 1])).material_index = 0
        bm.faces.new((rings[0][j], rings[1][j], rings[1][j + 1], rings[0][j + 1])).material_index = 0
        bm.faces.new((rings[1][j], rings[2][j], rings[2][j + 1], rings[1][j + 1])).material_index = 1
    o = finish(name, bm, ["leaf", "leaf_dark"], col, smooth=True)
    sol = o.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness, sol.offset = 0.018, -1
    o["radius"] = r
    return o


def lily_flower(col, bud=False):
    bm = bmesh.new()
    layers = [(8, 0.11, 0.55, 0.0)] if bud else [(8, 0.14, 0.25, 0.0), (8, 0.11, 0.55, math.pi / 8), (6, 0.07, 0.9, 0.2)]
    for count, length, rise, off in layers:
        for k in range(count):
            a = off + math.tau * k / count
            d = Vector((math.cos(a), math.sin(a), 0))
            side = Vector((-d.y, d.x, 0))
            tip = d * length + Vector((0, 0, length * rise + 0.02))
            mid = d * length * 0.5 + Vector((0, 0, length * rise * 0.35 + 0.012))
            w = length * 0.28
            vs = [bm.verts.new(p) for p in (Vector((0, 0, 0.012)), mid + side * w, tip, mid - side * w)]
            f = bm.faces.new(vs)
            f.material_index = 0
            vs2 = [bm.verts.new(p + Vector((0, 0, -0.008))) for p in (Vector((0, 0, 0.012)), mid - side * w, tip, mid + side * w)]
            bm.faces.new(vs2).material_index = 1
    if not bud:
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.035)
        for v in res["verts"]:
            v.co.z = v.co.z * 0.6 + 0.04
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = 2
    return finish("lily_bud" if bud else "lily_flower", bm, ["petal", "petal_tip", "lily_center"], col, smooth=True)


def lilies(rnd):
    col = coll("kit_koi_lily")
    for i, (nm, r) in enumerate((("lily_pad_s", 0.18), ("lily_pad_m", 0.26), ("lily_pad_l", 0.34))):
        o = lily_pad(nm, r, col, rnd)
        o.location = (i * 0.9, -2.0, WATER_Z)
    f = lily_flower(col)
    f.scale = (1.5, 1.5, 1.5)
    f.location = (2.8, -2.0, WATER_Z)
    b = lily_flower(col, bud=True)
    b.scale = (1.5, 1.5, 1.5)
    b.location = (3.4, -2.0, WATER_Z)
    col["placement"] = "Origins sit at the water surface; scenes place them (pads at z = WATER_Z)."
    return col


# ------------------------------------------------------------------ waterfall rocks
def ledge(bm, rnd, x0, x1, y0, y1, ztop, zbot, mi):
    """Flat-topped slab with an irregular outline; the front lip (y0 side) is straight where the water leaves."""
    pts = []
    n = 22
    for k in range(n):
        a = math.tau * k / n
        x = (x0 + x1) / 2 + (x1 - x0) / 2 * math.cos(a) * rnd.uniform(0.85, 1.06)
        y = (y0 + y1) / 2 + (y1 - y0) / 2 * math.sin(a) * rnd.uniform(0.88, 1.05)
        if math.sin(a) < -0.5:                       # front lip: straight under the ribbon
            y = y0
        pts.append((x, y))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    lo = [bm.verts.new((cx + (x - cx) * 1.08, cy + (y - cy) * (1.0 if y == y0 else 1.08), zbot)) for x, y in pts]   # sides slope out
    hi = [bm.verts.new((x, y, ztop + rnd.uniform(-0.012, 0.012))) for x, y in pts]
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((lo[k], lo[j], hi[j], hi[k])).material_index = mi
    bm.faces.new(hi).material_index = mi
    bm.faces.new(list(reversed(lo))).material_index = mi


def falls(rnd):
    col = coll("kit_koi_falls")
    bm = bmesh.new()
    if PROFILE == "pond27":
        ledge(bm, rnd, XC - 0.5, XC + 0.5, 1.85, 2.6, 0.62, WATER_Z - 0.25, 0)   # one lip: ribbon y 1.85 -> 1.55
        k = dict(dx=0.85, dy=-0.45, z=0.65, r=0.8)
    else:
        ledge(bm, rnd, XC - 0.55, XC + 0.55, 2.11, 2.95, 0.965, TURF - 0.1, 0)       # A: ribbon runs y 2.95 -> 2.11
        ledge(bm, rnd, XC - 0.62, XC + 0.62, 1.52, 2.25, 0.59, WATER_Z - 0.25, 1)    # B: ribbon leaves at y ~1.52
        k = dict(dx=1.0, dy=0.0, z=1.0, r=1.0)
    finish("kit_falls_ledges", bm, ["stone_a", "stone_b", "stone_c"], col, bevel=0.03)

    # Packed framing boulders: each overlaps its neighbours and the ledges by ~20 %, stepping down to the rim
    bm = bmesh.new()
    for s in (-1, 1):
        for (dx, y, z, r) in ((0.78, 2.55, 0.62, 0.42), (0.72, 2.92, 0.95, 0.34), (0.86, 2.05, 0.32, 0.36),
                              (0.80, 1.72, 0.12, 0.28), (1.12, 2.45, 0.30, 0.34), (0.58, 3.25, 0.85, 0.36)):
            y2 = y + k["dy"]
            boulder(bm, rnd, (XC + s * dx * k["dx"] + rnd.uniform(-0.04, 0.04), y2, z * k["z"]), r * k["r"],
                    sc=(rnd.uniform(1.0, 1.25), rnd.uniform(0.9, 1.1), rnd.uniform(0.85, 1.05)),
                    base=TURF - 0.08 if y > 1.9 else WATER_Z - 0.2, mi=rnd.randrange(3))
    for (x, y, z, r) in ((XC - 0.15, 3.2, 1.05, 0.38), (XC + 0.2, 3.3, 1.0, 0.36)):    # backing behind ledge A
        boulder(bm, rnd, (x, y + k["dy"], z * k["z"]), r * k["r"], sc=(1.3, 1.0, 0.9), mi=rnd.randrange(3))
    finish("kit_falls_boulders", bm, ["stone_a", "stone_b", "stone_c"], col, smooth=True)
    col["ribbon_ledge_tops"] = [0.62] if PROFILE == "pond27" else [0.965, 0.59]
    return col


def build(profile="koi_v3"):
    global PROFILE
    PROFILE = profile
    globals().update(PROFILES[profile])
    rnd = random.Random(1127)
    out = {}
    for c in (rim(rnd), lilies(rnd), falls(rnd)):
        out[c.name] = {o.name: len(o.data.polygons) for o in c.objects}
    return out


if __name__ == "__main__":
    build()
