"""Build the #16 Igloo props into the current Blender file.

One collection per prop (prop_snow_knife, prop_qulliq, prop_sled, prop_furs).
Real scale in metres, origin at the base, low poly, named material slots that
toonreel/anime.py can swap (each placeholder stores its flat colour in "toon_color").
"""
import math

import bmesh
import bpy
from mathutils import Vector

PALETTE = {
    "toon_wood": "#9a6a3f",
    "toon_steel": "#c8ccd2",
    "toon_bone": "#e9dfc6",
    "toon_stone": "#8e938f",
    "toon_fur": "#a9825a",
    "toon_fur_light": "#e6d6b8",
    "toon_rope": "#c9b48a",
    "toon_oil": "#e0b64a",
    "toon_ink": "#141626",
}


def hex_rgba(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x ** 2.2 for x in c] + [1.0]


def mat(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.diffuse_color = hex_rgba(PALETTE[name])
        m["toon_color"] = PALETTE[name]
    return m


def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def obj_from_bm(name, bm, mats, col, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(mat(m))
    if smooth:
        me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def empty(name, loc, col, parent=None, size=0.05):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = size
    e.location = loc
    col.objects.link(e)
    if parent:
        e.parent = parent
    return e


def bevel(o, w, segs=1):
    md = o.modifiers.new("Bevel", "BEVEL")
    md.width = w
    md.segments = segs
    md.limit_method = "ANGLE"
    md.harden_normals = False
    return md


def box_bm(bm, x0, x1, y0, y1, z0, z1, mi=0):
    vs = [bm.verts.new(v) for v in [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([vs[i] for i in f]).material_index = mi


def profile_slab(bm, pts, z0, z1, mi=0):
    """Extrude a closed 2D outline (counter-clockwise) between z0 and z1."""
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    bm.faces.new(list(reversed(lo))).material_index = mi
    bm.faces.new(hi).material_index = mi
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([lo[i], lo[j], hi[j], hi[i]]).material_index = mi


def loft_bm(bm, rings, mi=0, cap=True):
    """rings: list of lists of (x, y, z) with equal counts, each a closed loop. Bridges them, caps the ends."""
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([a[i], a[j], b[j], b[i]]).material_index = mi
    if cap:
        bm.faces.new(list(reversed(vs[0]))).material_index = mi
        bm.faces.new(vs[-1]).material_index = mi


# ---------------------------------------------------------------- snow knife (pana)
def snow_knife():
    """Inuit snow knife: long, broad, gently curved blade with a thick spine and thin edge,
    antler handle with a swelling grip and a pommel knob, sinew wrap. Lies along +Y from the butt."""
    col = coll("prop_snow_knife")
    bm = bmesh.new()
    curve = lambda y: 0.035 * ((y - 0.15) / 0.36) ** 2 if y > 0.15 else 0.0   # blade bends toward +X

    # Handle: octagonal rings, slightly curved, thicker in the palm, knob at the butt
    hand = [(0.000, 0.016), (0.012, 0.021), (0.030, 0.015), (0.060, 0.017), (0.095, 0.018), (0.125, 0.015), (0.140, 0.016)]
    rings = []
    for y, r in hand:
        cx = -0.006 * math.sin(y / 0.14 * math.pi)
        rings.append([(cx + r * math.cos(a) * 1.15, y, r * math.sin(a) * 0.8) for a in [k * math.pi / 4 for k in range(8)]])
    loft_bm(bm, rings, mi=0)

    # Bolster / guard where the blade seats into the antler
    box_bm(bm, -0.032, 0.032, 0.140, 0.152, -0.008, 0.008, mi=2)  # rawhide collar

    # Blade: cross-section = thick spine on -X side, tapering to a sharp edge on +X side
    L, Y0 = 0.36, 0.150
    rings = []
    N = 22
    for i in range(N + 1):
        t = i / N
        y = Y0 + t * L
        w = 0.058 + 0.030 * math.sin(min(1.0, t * 1.2) * math.pi / 2)    # widens toward the tip
        if t > 0.78:                                                      # broad rounded tip
            k = (t - 0.78) / 0.22
            w *= math.sqrt(max(0.02, 1 - k * k))
        th = 0.0055 * (1 - 0.55 * t)                                      # spine thins toward the tip
        cx = curve(y)
        sx, ex = cx - w / 2, cx + w / 2
        rings.append([(sx, y, -th), (sx + w * 0.35, y, -th * 0.8), (ex, y, 0.0), (sx + w * 0.35, y, th * 0.8), (sx, y, th)])
    loft_bm(bm, rings, mi=1)

    # Sinew wrap bands on the handle
    for y in (0.035, 0.075, 0.112):
        r = 0.0205
        ring_a = [(-0.006 * math.sin(y / 0.14 * math.pi) + r * math.cos(a) * 1.15, y, r * math.sin(a) * 0.8) for a in [k * math.pi / 4 for k in range(8)]]
        ring_b = [(x, yy + 0.010, z) for x, yy, z in ring_a]
        loft_bm(bm, [ring_a, ring_b], mi=2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm("prop_snow_knife", bm, ["toon_bone", "toon_steel", "toon_rope"], col, smooth=False)
    o.modifiers.new("Weld", "WELD")
    o["grip_offset"] = 0.075
    empty("socket_grip", (0, 0.075, 0), col, parent=o)
    return o


# ---------------------------------------------------------------- qulliq (soapstone oil lamp)
def qulliq():
    col = coll("prop_qulliq")
    R, D, H = 0.24, 0.17, 0.065           # half-moon: straight front edge along X
    n = 14
    outer = [(R * math.cos(math.pi * i / n), -D * math.sin(math.pi * i / n)) for i in range(n + 1)]
    outer = list(reversed(outer))  # CCW
    bm = bmesh.new()
    profile_slab(bm, outer, 0.0, H, mi=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    # Hollow the oil basin: inset the top and push it down
    r = bmesh.ops.inset_region(bm, faces=[top], thickness=0.022, depth=0.0)
    bmesh.ops.translate(bm, vec=(0, 0, -0.038), verts=top.verts)
    top.material_index = 1  # oil surface
    o = obj_from_bm("prop_qulliq", bm, ["toon_stone", "toon_oil"], col)
    bevel(o, 0.006)
    # Wick: low ridge of moss along the straight front edge
    bm = bmesh.new()
    box_bm(bm, -0.18, 0.18, -0.014, 0.0, H - 0.02, H + 0.006, mi=0)
    w = obj_from_bm("qulliq_wick", bm, ["toon_rope"], col)
    w.parent = o
    bevel(w, 0.004)
    # Flame socket: centre of the wick, plus one per wick third for a flame row
    empty("socket_flame", (0, -0.007, H + 0.008), col, parent=o)
    for i, x in enumerate((-0.11, 0.11)):
        empty(f"socket_flame_{i + 1}", (x, -0.007, H + 0.008), col, parent=o, size=0.03)
    return o


# ---------------------------------------------------------------- caribou furs
def furs():
    col = coll("prop_furs")
    objs = []
    for idx, (sx, sy, rot, z, seed) in enumerate([(1.0, 1.0, 0.0, 0.0, 1), (0.85, 0.9, 0.5, 0.032, 2)]):
        # Hide outline: oval body with four leg flaps and a neck, jittered edge
        import random
        rnd = random.Random(seed)
        pts = []
        N = 40
        for i in range(N):
            a = 2 * math.pi * i / N
            rx, ry = 0.55, 0.78
            r = 1.0 + rnd.uniform(-0.05, 0.05)
            for la in (math.radians(40), math.radians(140), math.radians(220), math.radians(320)):
                d = abs((a - la + math.pi) % (2 * math.pi) - math.pi)
                r += 0.28 * math.exp(-(d / 0.16) ** 2)
            d = abs((a - math.pi / 2 + math.pi) % (2 * math.pi) - math.pi)
            r += 0.12 * math.exp(-(d / 0.22) ** 2)
            pts.append((rx * r * math.cos(a) * sx, ry * r * math.sin(a) * sy))
        bm = bmesh.new()
        profile_slab(bm, pts, 0.0, 0.025, mi=1)  # light belly fur at the edges
        for v in bm.verts:  # soft drape: edges sag a little, uneven
            r = math.hypot(v.co.x / 0.6, v.co.y / 0.85)
            v.co.z += 0.03 * max(0.0, 1.0 - r) + rnd.uniform(-0.004, 0.004)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        topf = max(bm.faces, key=lambda f: f.calc_center_median().z)
        inner = bmesh.ops.inset_region(bm, faces=[topf], thickness=0.09, depth=0.004)
        topf.material_index = 0  # darker back fur in the middle
        o = obj_from_bm(f"prop_furs_{idx + 1}", bm, ["toon_fur", "toon_fur_light"], col)
        o.rotation_euler.z = rot
        o.location.z = z
        bevel(o, 0.008)
        objs.append(o)
    objs[1].parent = objs[0]
    objs[0].name = "prop_furs"
    return objs[0]


# ---------------------------------------------------------------- sled (qamutiik)
def sled():
    """Qamutiik: two deep plank runners with a strong upswept front and a pale shoe,
    close-packed crossbars lashed on top (no nails), short upstanders at the back,
    a lashed load of furs and two tow traces leading forward."""
    col = coll("prop_sled")
    bm = bmesh.new()
    L, gauge, rh, rw = 3.0, 0.70, 0.24, 0.05
    tip = 0.42                                           # length of the upswept nose
    prof = [(-L / 2, 0.02), (L / 2 - tip, 0.02)]
    for k in range(1, 9):                                # bottom edge sweeps up
        a = k * (math.pi / 2.4) / 8
        prof.append((L / 2 - tip + tip * math.sin(a), 0.02 + 0.30 * (1 - math.cos(a))))
    end_y, end_z = prof[-1]
    prof += [(end_y - 0.05, end_z + 0.09)]               # rounded nose cap
    for k in range(8, 0, -1):                            # top edge follows, inside the bottom
        a = k * (math.pi / 2.4) / 8
        prof.append((L / 2 - tip + (tip - 0.06) * math.sin(a), rh + 0.26 * (1 - math.cos(a))))
    prof += [(L / 2 - tip, rh), (-L / 2 + 0.04, rh), (-L / 2, rh - 0.04)]
    shoe = [(-L / 2 + 0.03, 0.0), (L / 2 - tip, 0.0), (L / 2 - tip, 0.022), (-L / 2 + 0.03, 0.022)]

    def side_slab(pts, x0, x1, mi):
        lo = [bm.verts.new((x0, y, z)) for y, z in pts]
        hi = [bm.verts.new((x1, y, z)) for y, z in pts]
        n = len(pts)
        bm.faces.new(lo).material_index = mi
        bm.faces.new(list(reversed(hi))).material_index = mi
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([lo[j], lo[i], hi[i], hi[j]]).material_index = mi

    for sx in (-1, 1):
        x0 = sx * gauge / 2 - rw / 2
        side_slab(prof, x0, x0 + rw, 0)
        side_slab(shoe, x0 - 0.004, x0 + rw + 0.004, 2)   # bone/ice shoe under each runner

    # Crossbars: close-packed deck, overhanging the runners, small gaps
    bar, gap = 0.085, 0.022
    y = -L / 2 + 0.06
    i = 0
    while y + bar < L / 2 - tip + 0.02:
        over = 0.10 + 0.012 * ((i * 7) % 3)               # slightly uneven ends, hand-made
        box_bm(bm, -gauge / 2 - over, gauge / 2 + over, y, y + bar, rh, rh + 0.028, mi=0)
        for sx in (-1, 1):                                # lashing knot over each joint
            box_bm(bm, sx * gauge / 2 - 0.032, sx * gauge / 2 + 0.032, y + 0.012, y + bar - 0.012,
                   rh - 0.035, rh + 0.036, mi=1)
        y += bar + gap
        i += 1
    # Short upstanders at the back (to tie the load against), not a frame
    for sx in (-1, 1):
        box_bm(bm, sx * gauge / 2 - 0.022, sx * gauge / 2 + 0.022, -L / 2 + 0.07, -L / 2 + 0.12,
               rh + 0.028, rh + 0.38, mi=0)
    box_bm(bm, -gauge / 2 - 0.02, gauge / 2 + 0.02, -L / 2 + 0.075, -L / 2 + 0.115, rh + 0.30, rh + 0.34, mi=1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm("prop_sled", bm, ["toon_wood", "toon_rope", "toon_bone"], col)
    bevel(o, 0.007)

    # Load: rolled furs lashed on the deck, so it reads as a sled at a glance
    lb = bmesh.new()
    import random
    rnd = random.Random(7)
    for k, (yc, r, ln) in enumerate([(-0.85, 0.16, 0.92), (-0.47, 0.15, 0.98), (-0.10, 0.15, 0.86)]):
        # A rolled hide: a spiral strip extruded along X, so the ends show the roll, not a log.
        turns, th, r0 = 2.3, 0.024, 0.03
        M = 46
        outer, inner = [], []
        for i in range(M + 1):
            u = i / M
            ang = u * turns * 2 * math.pi + k
            rr = r0 + (r - r0) * u
            outer.append((rr * math.cos(ang), rr * math.sin(ang)))
            inner.append(((rr - th) * math.cos(ang), (rr - th) * math.sin(ang)))
        outline = outer + list(reversed(inner))            # closed strip outline in the YZ plane
        nst = 6
        rings = []
        for j in range(nst + 1):
            v = j / nst
            x = -ln / 2 + ln * v
            bulge = 1.0 + 0.10 * math.sin(v * math.pi)      # soft, stuffed middle
            sag = -0.02 * math.sin(v * math.pi)            # bundle settles in the middle
            ring = []
            for q, (py, pz) in enumerate(outline):
                xj = x + (rnd.uniform(-0.018, 0.018) if j in (0, nst) else 0.0)   # ragged hide edges
                ring.append((xj, yc + py * bulge, rh + 0.028 + r * 0.82 + pz * bulge * 0.82 + sag))
            rings.append(ring)
        vs = [[lb.verts.new(p_) for p_ in rg] for rg in rings]
        n_ = len(outline)
        for ra, rb in zip(vs, vs[1:]):
            for i in range(n_):
                j2 = (i + 1) % n_
                lb.faces.new([ra[i], ra[j2], rb[j2], rb[i]]).material_index = 1 if i in (M, n_ - 1) else 0
        half = M + 1                                       # ends: quads across the strip, so the spiral reads cleanly
        for ring_vs, flip in ((vs[0], True), (vs[-1], False)):
            for i in range(M):
                o0, o1 = ring_vs[i], ring_vs[i + 1]
                i0, i1 = ring_vs[n_ - 1 - i], ring_vs[n_ - 2 - i]
                quad = [o0, o1, i1, i0]
                lb.faces.new(list(reversed(quad)) if flip else quad).material_index = 1   # leather side
    for xc in (-0.22, 0.22):                              # ropes lashed over the load, front to back
        pts = [(-1.30, rh + 0.03), (-1.05, rh + 0.30), (-0.66, rh + 0.25), (-0.47, rh + 0.28),
               (-0.29, rh + 0.25), (-0.10, rh + 0.27), (0.12, rh + 0.22), (0.35, rh + 0.03)]
        rings = [[(xc + 0.009 * math.cos(a), yy, zz + (-0.01 if zz > rh + 0.1 else 0.0) + 0.009 * math.sin(a)) for a in [2 * math.pi * q / 6 for q in range(6)]]
                 for yy, zz in pts]
        loft_bm(lb, rings, mi=2)
    bmesh.ops.recalc_face_normals(lb, faces=lb.faces)
    load = obj_from_bm("prop_sled_load", lb, ["toon_fur_light", "toon_fur", "toon_rope"], col)  # pale caribou hair out, brown leather ends
    load.parent = o
    bevel(load, 0.01)
    load["optional"] = True                               # scenes can hide it for an empty sled

    # Tow traces: two lines from the nose, forward and down to the snow
    tb = bmesh.new()
    for sx in (-1, 1):
        p0 = Vector((sx * gauge / 2, L / 2 - 0.08, 0.30))
        p1 = Vector((sx * 0.08, L / 2 + 1.1, 0.02))
        d = (p1 - p0)
        rings = []
        for t in (0.0, 1.0):
            c = p0 + d * t
            rings.append([(c.x + 0.008 * math.cos(a), c.y, c.z + 0.008 * math.sin(a)) for a in [2 * math.pi * s / 6 for s in range(6)]])
        loft_bm(tb, rings, mi=0)
    traces = obj_from_bm("prop_sled_traces", tb, ["toon_rope"], col)
    traces.parent = o
    traces["optional"] = True

    empty("socket_load", (0, -0.4, rh + 0.028), col, parent=o, size=0.2)
    empty("socket_tow", (0, L / 2 + 1.1, 0.02), col, parent=o, size=0.1)
    return o


def build():
    for c in ("prop_snow_knife", "prop_qulliq", "prop_sled", "prop_furs"):
        old = bpy.data.collections.get(c)
        if old:
            for o in list(old.objects):
                bpy.data.objects.remove(o, do_unlink=True)
    made = [snow_knife(), qulliq(), furs(), sled()]
    return {o.name: [round(d, 3) for d in o.dimensions] for o in made}


if __name__ == "__main__":
    build()
