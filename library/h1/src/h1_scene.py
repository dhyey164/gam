"""H1 "The Last House on My Route": the full set, laid out on the final camera (blockout v3, scenes/h1_bodycam_v2.py
on claude/eager-sagan-1q6gr3). Same world coordinates as the blockout, so its camera drops straight in:
ground Z0 = 3.0, house floor F = 3.45, basement floor B = 0.60, house faces -Y, street at y = -14.

Lights / FX are NOT built: LIGHT_* and FX_* empties mark them for the artist.
"""
import json
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import h1_common as C
import h1_heroes as Hh
import h1_kit as K
from h1_common import MAT, box, coll, cyl, empty, obj

Z0 = 3.0
F = Z0 + 0.45
B = F - 2.85
HALL = (-0.9, 0.9, 0.0, 3.2)
KIT = (-2.7, 2.7, 3.2, 8.7)
HATCH = (0.9, 1.7, 4.6, 6.2)
STEPS, RUN = 12, 0.24          # brief: ~12 steps
RISE = round((3.45 - 0.6) / STEPS, 4)
METER = (1.55, -0.12, F + 1.05)
DOOR_W, DOOR_H = 0.9, 2.1
VAN = (-0.5, -13.0)
SEAT = (0.05, -13.05, Z0 + 1.0)
DRIVER = (-0.95, -13.05, Z0 + 1.42)
CUT = int(round(37.2 * 30)) + 1
WINS = [(-2.7, -1.7, F + 0.9, F + 2.2), (1.9, 2.9, F + 0.9, F + 2.2),
        (-2.9, -1.9, F + 3.2, F + 4.4), (-0.5, 0.5, F + 3.2, F + 4.4), (1.9, 2.9, F + 3.2, F + 4.4)]


def sec(t):
    return int(round(t * 30)) + 1


# ------------------------------------------------------------------ extra materials
def extra_materials():
    M, fl = C.material, C.flat
    M("PBR_lawn", fl("#28321f", 0.85, 0.25, 6.0, h=0.4), grime=0.4, wet=0.6, bump=0.6)
    M("PBR_asphalt", C.concrete("#2b2c2d", "#1f2021"), grime=0.5, wet=0.95)
    M("PBR_roof", C.boards("#2c2a29", "#1f1d1c", w=0.3, length=0.4), grime=0.6, wet=0.8)
    M("PBR_van_paint", fl("#c9c9c2", 0.35, 0.05), grime=0.5, wet=0.6)
    M("PBR_dash", C.plastic("#1d1e20", 0.6, 0.7), dust=0.3, grime=0.4)
    M("PBR_dust_layer", fl("#8c867a", 0.95, 0.1, 40.0), extra=None)
    M("PBR_void", fl("#050606", 1.0, 0.0))


def dust_material(img):
    m = C.material("PBR_dust_layer", C.flat("#8e887b", 0.95, 0.12, 30.0, h=0.2), extra=C.boot_dust_extra(img))
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "DITHERED"
    return m


# ------------------------------------------------------------------ panel with rectangular holes (axis-aligned)
def panel(bm, axis, t0, t1, ur, vr, holes=(), mi=0):
    """A slab normal to `axis` between t0..t1, spanning ur x vr in the other two axes (in x,y,z order), minus holes
    [(u0, u1, v0, v1)]. Built from cells so it stays all-quads."""
    a, b = [i for i in range(3) if i != axis]
    us = sorted({ur[0], ur[1], *[h[0] for h in holes], *[h[1] for h in holes]})
    vs = sorted({vr[0], vr[1], *[h[2] for h in holes], *[h[3] for h in holes]})
    us = [u for u in us if ur[0] <= u <= ur[1]]
    vs = [v for v in vs if vr[0] <= v <= vr[1]]
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in zip(vs, vs[1:]):
            cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
            if any(h[0] < cu < h[1] and h[2] < cv < h[3] for h in holes):
                continue
            p0, p1 = [0, 0, 0], [0, 0, 0]
            p0[axis], p1[axis] = t0, t1
            p0[a], p1[a], p0[b], p1[b] = u0, u1, v0, v1
            box(bm, p0, p1, mi)


def slab(name, col, axis, t0, t1, ur, vr, holes, mats, **kw):
    bm = bmesh.new()
    panel(bm, axis, t0, t1, ur, vr, holes)
    return obj(name, bm, mats, col, **kw)


def lap_siding(col, name, axis, t, sgn, ur, vr, holes, course=0.16, proj=0.022, margin=0.085):
    """Real lap boards (wedge courses) on a wall face at `t` (normal axis), outward sign sgn; skips the openings."""
    bm = bmesh.new()
    a, b = [i for i in range(3) if i != axis]

    def P(u, n, v):
        p = [0.0, 0.0, 0.0]
        p[axis], p[a], p[b] = n, u, v
        return p
    c0 = vr[0]
    k = 0
    while c0 < vr[1] - 1e-4:
        c1 = min(c0 + course, vr[1])
        cuts = sorted((h0 - margin, h1 + margin) for (h0, h1, v0, v1) in holes if v0 - margin < c1 and v1 + margin > c0)
        segs, u = [], ur[0]
        for h0, h1 in cuts:
            if h0 > u:
                segs.append((u, h0))
            u = max(u, h1)
        if u < ur[1]:
            segs.append((u, ur[1]))
        for u0, u1 in segs:
            prof = [(t, c1), (t + sgn * proj, c0), (t, c0)]
            va = [bm.verts.new(P(u0, n, v)) for n, v in prof]
            vb = [bm.verts.new(P(u1, n, v)) for n, v in prof]
            for i in range(3):
                bm.faces.new((va[i], va[(i + 1) % 3], vb[(i + 1) % 3], vb[i]))
            bm.faces.new(va[::-1])
            bm.faces.new(vb)
        c0 = c1
        k += 1
    return obj(name, bm, ["PBR_siding"], col, smooth=0)


def trim_frame(bm, axis, t, u0, u1, v0, v1, w=0.07, d=0.02, sill=True, mi=0):
    """architrave round an opening on the face at `t` (axis normal), protruding by d toward -normal side sign(d)"""
    a, b = [i for i in range(3) if i != axis]

    def bx(uu0, uu1, vv0, vv1):
        p0, p1 = [0, 0, 0], [0, 0, 0]
        p0[axis], p1[axis] = min(t, t + d), max(t, t + d)
        p0[a], p1[a], p0[b], p1[b] = uu0, uu1, vv0, vv1
        box(bm, p0, p1, mi)
    bx(u0 - w, u0, v0, v1 + w)
    bx(u1, u1 + w, v0, v1 + w)
    bx(u0 - w, u1 + w, v1, v1 + w)
    if sill:
        bx(u0 - w * 1.4, u1 + w * 1.4, v0 - w * 0.6, v0)


# ------------------------------------------------------------------ Z0: ground, street, neighbours
def world(col):
    L = []
    for i, (x0, x1, y0, y1) in enumerate(((-60, -4.0, -60, 60), (4.0, 60, -60, 60), (-4.0, 4.0, -60, -0.12),
                                          (-4.0, 4.0, 9.0, 60))):
        if y1 < -10 and y0 < -10:
            pass
        L.append(slab(f"ground_lawn_{i}", col, 2, Z0 - 0.3, Z0, (x0, x1), (max(y0, -10.0), y1), [], ["PBR_lawn"]))
    slab("ground_road", col, 2, Z0 - 0.3, Z0 + 0.012, (-60, 60), (-18.5, -10.0), [], ["PBR_asphalt"])
    bm = bmesh.new()
    box(bm, (-60, -10.0, Z0), (60, -9.75, Z0 + 0.14), 0)                       # kerb
    box(bm, (-60, -9.75, Z0), (60, -7.6, Z0 + 0.12), 0)                        # pavement
    box(bm, (-0.6, -7.6, Z0), (0.6, -2.9, Z0 + 0.045), 0)                     # front path
    obj("ground_pavement", bm, ["PBR_concrete_wet"], col, bevel=0.01, smooth=30)
    for i, (x0, x1) in enumerate(((-30, -12), (12, 30), (-50, -34), (34, 50))):
        bm = bmesh.new()
        box(bm, (x0, 0, Z0), (x1, 10, Z0 + 6), 0)
        obj(f"neighbour_{i}", bm, ["PBR_siding"], col)
    rnd = random.Random(8)
    for i in range(16):                                                       # far tree line (silhouette only)
        a = math.tau * i / 16
        c = Vector((45 * math.cos(a), 45 * math.sin(a) + 5))
        bm = bmesh.new()
        for j in range(7):                                    # clumped crowns, not single faceted balls
            o = Vector((rnd.uniform(-4, 4), rnd.uniform(-4, 4), rnd.uniform(-1, 4)))
            C.sphere(bm, (c.x + o.x, c.y + o.y, Z0 + 5 + o.z), rnd.uniform(2.5, 4.2), 0,
                     sc=(1, 1, rnd.uniform(0.9, 1.4)), sub=3, jitter=0.12, rnd=rnd)
        C.cyl(bm, (c.x, c.y, Z0), (c.x, c.y, Z0 + 4), 0.5, 10, 0)
        obj(f"treeline_{i}", bm, ["PBR_lawn"], col, smooth=60)
    empty("FX_rain_street", col, (0, -8, Z0 + 4), kind="CUBE", size=4)


# ------------------------------------------------------------------ Z1: house shell, porch, door, meter, mail
def house(col):
    x0, x1, d, h = -4.0, 4.0, 9.0, 5.8
    hx = DOOR_W / 2
    holes = [(-hx, hx, F, F + DOOR_H)] + [(a, b, c, e) for (a, b, c, e) in WINS]
    slab("house_facade", col, 1, -0.12, 0.0, (x0, x1), (Z0 - 0.3, Z0 + h), holes, ["PBR_siding"])
    slab("house_side_W", col, 0, x0, x0 + 0.12, (0.0, d), (Z0 - 0.3, Z0 + h), [], ["PBR_siding"])
    slab("house_side_E", col, 0, x1 - 0.12, x1, (0.0, d), (Z0 - 0.3, Z0 + h), [], ["PBR_siding"])
    slab("house_back", col, 1, d - 0.12, d, (x0, x1), (Z0 - 0.3, Z0 + h), [], ["PBR_siding"])
    # lap boards + corner boards (the flat wall read as wallpaper: user-visible shortfall, fixed with real courses)
    lap_siding(col, "house_siding_front", 1, -0.12, -1, (x0, x1), (Z0 + 0.45, Z0 + h), holes)
    lap_siding(col, "house_siding_W", 0, x0, -1, (0.0, d), (Z0 + 0.45, Z0 + h), [])
    lap_siding(col, "house_siding_E", 0, x1, 1, (0.0, d), (Z0 + 0.45, Z0 + h), [])
    cb = bmesh.new()
    for x, sg in ((x0, -1), (x1, 1)):
        box(cb, (x - 0.03 if sg < 0 else x - 0.1, -0.16, Z0 + 0.4), (x + 0.1 if sg < 0 else x + 0.03, -0.1, Z0 + h), 0)
        box(cb, (x - 0.03 if sg < 0 else x - 0.03, -0.16, Z0 + 0.4), (x + 0.03, 0.0, Z0 + h), 0)
    obj("house_corner_boards", cb, ["PBR_trim_paint"], col, bevel=0.006, smooth=30)
    # gutters along both eaves + a downpipe on the east corner (bent at the bottom onto a splash block)
    gb = bmesh.new()
    for y in (-0.66, d + 0.66):
        cyl(gb, (x0 - 0.3, y, Z0 + h - 0.04), (x1 + 0.3, y, Z0 + h - 0.04), 0.06, 16, 0)
    px = x1 + 0.12
    cyl(gb, (px, -0.66, Z0 + h - 0.04), (px, -0.25, Z0 + h - 0.35), 0.04, 12, 0)
    cyl(gb, (px, -0.25, Z0 + h - 0.35), (px, -0.25, Z0 + 0.3), 0.04, 12, 0)
    cyl(gb, (px, -0.25, Z0 + 0.3), (px, -0.55, Z0 + 0.08), 0.04, 12, 0)
    for z in (Z0 + 1.2, Z0 + 3.0, Z0 + 4.8):
        box(gb, (px - 0.05, -0.29, z), (px + 0.05, -0.21, z + 0.04), 1)
    box(gb, (px - 0.15, -0.85, Z0 - 0.02), (px + 0.15, -0.45, Z0 + 0.04), 2)
    obj("house_gutters", gb, ["PBR_galvanized", "PBR_steel_dark", "PBR_concrete"], col, smooth=40)
    bm = bmesh.new()
    box(bm, (x0 - 0.02, -0.16, Z0 - 0.3), (x1 + 0.02, -0.11, Z0 + 0.45), 0)    # foundation band
    obj("house_foundation", bm, ["PBR_concrete"], col, bevel=0.01, smooth=30)
    # gable roof
    me = bpy.data.meshes.new("house_roof")
    v = [(x0 - 0.3, -0.6, Z0 + h), (x1 + 0.3, -0.6, Z0 + h), (x1 + 0.3, d / 2, Z0 + h + 2.6), (x0 - 0.3, d / 2, Z0 + h + 2.6),
         (x0 - 0.3, d + 0.6, Z0 + h), (x1 + 0.3, d + 0.6, Z0 + h)]
    bmr = bmesh.new()
    vv = [bmr.verts.new(p) for p in v]
    for f in ((0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)):
        bmr.faces.new([vv[i] for i in f])
    ro = obj("house_roof", bmr, ["PBR_roof"], col)
    ro.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.12
    # windows: frames, sash bars, glow glass (one material each so the artist can light them one by one)
    tb = bmesh.new()
    for i, (a, b, c, e) in enumerate(WINS):
        trim_frame(tb, 1, -0.12, a, b, c, e, w=0.08, d=-0.035)
        box(tb, (a, -0.1, c), (b, -0.06, c + 0.05), 0)
        box(tb, ((a + b) / 2 - 0.02, -0.1, c), ((a + b) / 2 + 0.02, -0.07, e), 0)
        box(tb, (a, -0.1, (c + e) / 2 - 0.02), (b, -0.07, (c + e) / 2 + 0.02), 0)
        m = MAT["EMIT_window_glow"].copy()
        m.name = f"EMIT_window_glow_{i + 1}"
        gb = bmesh.new()
        box(gb, (a, -0.075, c), (b, -0.065, e), 0)
        obj(f"window_glass_{i + 1}", gb, [m], col)
        bmc = bmesh.new()                                                     # drawn blind behind the glass
        box(bmc, (a + 0.02, 0.05, c + (e - c) * 0.35), (b - 0.02, 0.06, e - 0.02), 0)
        obj(f"window_blind_{i + 1}", bmc, ["PBR_curtain"], col)
        empty(f"LIGHT_window_{i + 1}", col, ((a + b) / 2, 0.6, (c + e) / 2), kind="CUBE", size=0.4)
    trim_frame(tb, 1, -0.12, -hx, hx, F, F + DOOR_H, w=0.09, d=-0.03, sill=False)
    obj("house_trim", tb, ["PBR_trim_paint"], col, bevel=0.004, smooth=30)


def porch(col):
    bm = bmesh.new()
    box(bm, (-2.0, -2.0, Z0 - 0.1), (2.0, -0.12, F), 0)
    for i in range(3):
        box(bm, (-1.0, -2.0 - 0.3 * (i + 1), Z0 - 0.1), (1.0, -2.0 - 0.3 * i, F - 0.1125 * (i + 1)), 0)
    obj("porch_deck", bm, ["PBR_porch_boards"], col, bevel=0.006, smooth=30)
    bm = bmesh.new()
    for x in (-1.9, 1.9):
        box(bm, (x - 0.07, -1.97, F), (x + 0.07, -1.83, F + 2.75), 0)
    box(bm, (-2.1, -2.15, F + 2.75), (2.1, -0.12, F + 2.88), 0)
    for x in (-1.9, 1.9):                                                     # rails between post and wall
        box(bm, (x - 0.03, -1.83, F + 0.85), (x + 0.03, -0.12, F + 0.92), 0)
        for k in range(9):
            y = -1.75 + k * 0.18
            box(bm, (x - 0.018, y, F), (x + 0.018, y + 0.036, F + 0.85), 0)
    obj("porch_posts_roof", bm, ["PBR_trim_paint"], col, bevel=0.006, smooth=30)
    # dead porch bulb, swinging pivot; two moths (FX)
    K.pendant(col, "porch_bulb", (0.0, -0.3, F + 2.75), shade=False, drop=0.1)
    empty("FX_moths_porch", col, (0.0, -0.3, F + 2.55), kind="SPHERE", size=0.15)
    empty("FX_rain_porch", col, (0, -3.8, Z0 + 2.2), kind="CUBE", size=2.0)
    # gas meter (hero #4) on the facade, right of the door
    Hh.gas_meter(col, METER, 0.0, "gas_meter")
    # door (hinged on its west edge, swings in), glass upper panel, letter-plate flap
    hx = DOOR_W / 2
    e = 0.024
    hinge = empty("door_front_hinge", col, (-hx + e, -0.02, F), kind="SINGLE_ARROW", size=0.3)
    hinge["pivot"] = "rotate Z: 0 shut .. +104 deg open (swings in)"
    bm = bmesh.new()
    W = DOOR_W - 2 * e
    box(bm, (0, -0.025, 0.01), (W, 0.02, 1.2), 0)
    box(bm, (0, -0.025, 1.95), (W, 0.02, DOOR_H - e), 0)
    box(bm, (0, -0.025, 1.2), (0.14, 0.02, 1.95), 0)
    box(bm, (W - 0.14, -0.025, 1.2), (W, 0.02, 1.95), 0)
    for (a, b, c, dd) in ((0.1, W - 0.1, 0.12, 0.55), (0.1, W - 0.1, 0.65, 1.1)):     # raised panels
        box(bm, (a, -0.035, c), (b, -0.025, dd), 0)
    obj("door_front", bm, ["PBR_door_paint"], col, bevel=0.004, smooth=30, parent=hinge)
    gb = bmesh.new()
    box(gb, (0.14, -0.004, 1.2), (W - 0.14, 0.004, 1.95), 0)
    obj("door_front_glass", gb, ["PBR_glass_wet"], col, parent=hinge)
    hb = bmesh.new()
    cyl(hb, (W - 0.09, -0.025, 1.0), (W - 0.09, -0.07, 1.0), 0.01, 12, 0)
    C.sphere(hb, (W - 0.09, -0.075, 1.0), 0.026, 0, sc=(1, 0.7, 1), sub=2)
    cyl(hb, (W - 0.09, 0.02, 1.0), (W - 0.09, 0.065, 1.0), 0.01, 12, 0)
    C.sphere(hb, (W - 0.09, 0.07, 1.0), 0.026, 0, sc=(1, 0.7, 1), sub=2)
    for z in (0.25, 1.85):
        box(hb, (-0.012, -0.03, z), (0.04, 0.025, z + 0.1), 0)                   # hinge leaves
    box(hb, (W / 2 - 0.15, -0.032, 0.88), (W / 2 + 0.15, -0.025, 0.98), 0)       # letter plate
    obj("door_front_hardware", hb, ["PBR_brass"], col, smooth=40, parent=hinge)
    fp = empty("door_letter_flap_pivot", col, (W / 2, -0.034, 0.965), parent=hinge, kind="SINGLE_ARROW", size=0.05)
    fp["pivot"] = "rotate X: flap kicks in the wind (0 .. -0.6 rad)"
    fb = bmesh.new()
    box(fb, (-0.12, -0.003, -0.07), (0.12, 0.0, 0.0), 0)
    obj("door_letter_flap", fb, ["PBR_brass"], col, bevel=0.002, smooth=30, parent=fp)
    # mail pile inside the door: the top three letters slide off (8.7 / 10.5 / 11.3 s on the script clock)
    K.mail_pile(col, "mail", (0.01, 0.51, F))
    # door sill
    bm = bmesh.new()
    box(bm, (-hx - 0.05, -0.16, F - 0.02), (hx + 0.05, 0.02, F + 0.012), 0)
    obj("door_sill", bm, ["PBR_steel_dark"], col, bevel=0.003, smooth=30)


# ------------------------------------------------------------------ Z2: hall + side room
def hall(col):
    x0, x1, y0, y1 = HALL
    h = 2.7
    slab("hall_floor", col, 2, F - 0.2, F, (x0, x1), (y0, y1), [], ["PBR_floorboards"])
    side_door = (1.7, 2.55, F, F + 2.05)
    slab("hall_wall_W", col, 0, x0 - 0.1, x0, (y0, y1), (F, F + h), [side_door], ["PBR_wallpaper_peel"])
    slab("hall_wall_E", col, 0, x1, x1 + 0.1, (y0, y1), (F, F + h), [], ["PBR_wallpaper_peel"])
    slab("hall_wall_front_in", col, 1, 0.0, 0.002, (x0, x1), (F, F + h), [(-DOOR_W / 2, DOOR_W / 2, F, F + DOOR_H)],
         ["PBR_wallpaper_peel"])
    slab("hall_ceiling", col, 2, F + h, F + h + 0.1, (x0, x1), (y0, y1), [], ["PBR_ceiling_plaster"])
    bm = bmesh.new()                                                       # skirting + picture rail
    for x, sgn in ((x0, 1), (x1, -1)):
        a, b = (x, x + 0.018) if sgn > 0 else (x - 0.018, x)
        panel(bm, 0, a, b, (y0, y1), (F, F + 0.16), [side_door] if sgn > 0 else [])
        panel(bm, 0, a, b, (y0, y1), (F + 2.1, F + 2.14), [])
    trim_frame(bm, 0, x0, side_door[0], side_door[1], F, side_door[3], w=0.07, d=0.02, sill=False)
    obj("hall_trim", bm, ["PBR_wood_painted"], col, bevel=0.003, smooth=30)
    K.pendant(col, "hall_fitting", (0.0, 1.6, F + h), shade=True, drop=0.3)
    # side door, half open into the dark side room, light spilling out of it
    hinge = empty("door_side_hinge", col, (x0 - 0.05, side_door[1] - 0.02, F), kind="SINGLE_ARROW", size=0.3)
    hinge.rotation_euler.z = math.radians(-62)
    hinge["pivot"] = "rotate Z: 0 shut .. -95 deg (opens into the side room)"
    bm = bmesh.new()
    Wd = side_door[1] - side_door[0] - 0.03
    box(bm, (-0.02, -Wd, 0.005), (0.02, 0.0, 2.04), 0)
    for (a, b, c, dd) in ((-Wd + 0.1, -0.1, 0.15, 0.9), (-Wd + 0.1, -0.1, 1.05, 1.9)):
        box(bm, (-0.028, a, c), (-0.02, b, dd), 0)
        box(bm, (0.02, a, c), (0.028, b, dd), 0)
    obj("door_side", bm, ["PBR_wood_painted"], col, bevel=0.004, smooth=30, parent=hinge)
    hb = bmesh.new()
    C.sphere(hb, (0.05, -Wd + 0.07, 1.0), 0.025, 0, sub=2)
    C.sphere(hb, (-0.05, -Wd + 0.07, 1.0), 0.025, 0, sub=2)
    obj("door_side_knob", hb, ["PBR_brass"], col, smooth=40, parent=hinge)
    # the side room (only its first metre is ever seen through the gap)
    rx0 = -3.88
    slab("side_room_floor", col, 2, F - 0.2, F, (rx0, x0 - 0.1), (0.0, 3.2), [], ["PBR_floorboards"])
    slab("side_room_walls_N", col, 1, 3.1, 3.2, (rx0, x0 - 0.1), (F, F + h), [], ["PBR_plaster_stained"])
    slab("side_room_walls_S", col, 1, 0.0, 0.1, (rx0, x0 - 0.1), (F, F + h), [], ["PBR_plaster_stained"])
    slab("side_room_ceiling", col, 2, F + h, F + h + 0.1, (rx0, x0 - 0.1), (0.0, 3.2), [], ["PBR_ceiling_plaster"])
    empty("LIGHT_side_room_spill", col, (-2.2, 2.2, F + 1.2), kind="SPHERE", size=0.3)["note"] = \
        "red / sodium spill out of the half-open door (brief: Goretz ref)"
    K.debris(col, "hall_debris", (x0, x1, 0.25, y1 - 0.1, F), n=60, seed=11)
    empty("FX_dust_motes_hall", col, (0.6, 1.5, F + 2.2), kind="CUBE", size=0.4)


# ------------------------------------------------------------------ Z3 / Z5: the kitchen (twice)
def kitchen_shell(col, tag, zf, h, up):
    k0, k1, ky0, ky1 = KIT
    hx0, hx1 = HALL[0], HALL[1]
    v = "dusty" if up else "clean"
    floor = "PBR_checker_tile" if up else "PBR_checker_tile_clean"
    wall = "PBR_kitchen_wall" if up else "PBR_basement_twotone"
    holes = [(HATCH[0], HATCH[1], HATCH[2], HATCH[3])] if up else []
    slab(f"{tag}_floor", col, 2, zf - 0.25 if up else zf - 0.2, zf, (k0, k1), (ky0, ky1), holes, [floor])
    win = (4.4, 5.4, zf + 1.05, zf + 2.05)
    slab(f"{tag}_wall_W", col, 0, k0 - 0.1, k0, (ky0, ky1), (zf, zf + h), [win] if up else [], [wall])
    slab(f"{tag}_wall_E", col, 0, k1, k1 + 0.1, (ky0, ky1), (zf, zf + h), [], [wall])
    north_holes = [] if up else [(1.0, 1.9, zf, zf + 2.05)]
    slab(f"{tag}_wall_N", col, 1, ky1, ky1 + 0.1, (k0 - 0.1, k1 + 0.1), (zf, zf + h), north_holes, [wall])
    front_holes = [(hx0, hx1, zf, zf + 2.2)] if up else []
    slab(f"{tag}_wall_S", col, 1, ky0 - 0.1, ky0, (k0 - 0.1, k1 + 0.1), (zf, zf + h), front_holes, [wall])
    if up:
        slab(f"{tag}_ceiling", col, 2, zf + h, zf + h + 0.1, (k0, k1), (ky0, ky1), [], ["PBR_ceiling_plaster"])
    else:
        # the underside of the kitchen floor above: boards + joists (none across the hatch / stair opening)
        bm = bmesh.new()
        x = k0 + 0.2
        while x < k1:
            for (ya, yb) in (((ky0, HATCH[2]), (HATCH[3], ky1)) if HATCH[0] - 0.05 < x < HATCH[1] + 0.05 else ((ky0, ky1),)):
                box(bm, (x - 0.03, ya, zf + h - 0.2), (x + 0.03, yb, zf + h), 0)
            x += 0.4
        obj(f"{tag}_joists", bm, ["PBR_wood_raw"], col, bevel=0.004, smooth=30)
    # splashbacks: behind the counter (W) and behind the stove (E)
    sp = "PBR_splash_tile" if up else "PBR_splash_tile_clean"
    bm = bmesh.new()
    box(bm, (k0, 3.25, zf + 0.9), (k0 + 0.012, 6.1, zf + 1.45), 0)
    box(bm, (k1 - 0.012, 6.5, zf + 0.9), (k1, 7.45, zf + 1.6), 0)
    obj(f"{tag}_splashback", bm, [sp], col)
    bm = bmesh.new()
    for (a, b, ax, t, sg) in ((ky0, ky1, 0, k0, 1), (ky0, ky1, 0, k1, -1)):
        panel(bm, 0, t if sg > 0 else t - 0.018, t + 0.018 if sg > 0 else t, (a, b), (zf, zf + 0.14), [])
    panel(bm, 1, ky1 - 0.018, ky1, (k0, k1), (zf, zf + 0.14), north_holes)
    obj(f"{tag}_skirting", bm, ["PBR_wood_painted" if up else "PBR_wood_painted_clean"], col, bevel=0.003, smooth=30)
    if up:
        tb = bmesh.new()
        trim_frame(tb, 0, k0, win[0], win[1], win[2], win[3], w=0.07, d=0.025)
        box(tb, (k0 - 0.06, win[0], win[2]), (k0 - 0.03, win[1], win[2] + 0.04), 0)
        box(tb, (k0 - 0.06, (win[0] + win[1]) / 2 - 0.02, win[2]), (k0 - 0.03, (win[0] + win[1]) / 2 + 0.02, win[3]), 0)
        obj(f"{tag}_window_frame", tb, ["PBR_trim_paint"], col, bevel=0.003, smooth=30)
        gb = bmesh.new()
        box(gb, (k0 - 0.05, win[0], win[2]), (k0 - 0.045, win[1], win[3]), 0)
        obj(f"{tag}_window_glass", gb, ["PBR_glass_wet"], col)
        nb = bmesh.new()                                                    # the night outside: a dark yard card
        box(nb, (k0 - 1.2, win[0] - 1.0, zf - 1.0), (k0 - 1.18, win[1] + 1.0, zf + 3.0), 0)
        obj(f"{tag}_night_card", nb, ["PBR_void"], col)
        empty(f"LIGHT_{tag}_window_moon", col, (k0 - 0.8, (win[0] + win[1]) / 2, win[3]), kind="SINGLE_ARROW",
              size=0.4).rotation_euler = (0, math.radians(-70), 0)
        empty(f"FX_rain_{tag}_window", col, (k0 - 0.4, (win[0] + win[1]) / 2, (win[2] + win[3]) / 2), kind="CUBE", size=0.5)
        tb = bmesh.new()
        trim_frame(tb, 1, ky0, hx0, hx1, zf, zf + 2.2, w=0.07, d=0.02, sill=False)
        obj(f"{tag}_doorway_trim", tb, ["PBR_wood_painted"], col, bevel=0.003, smooth=30)
    else:
        tb = bmesh.new()
        trim_frame(tb, 1, ky1, 1.0, 1.9, zf, zf + 2.05, w=0.07, d=-0.02, sill=False)
        obj(f"{tag}_doorway_trim", tb, ["PBR_wood_painted_clean"], col, bevel=0.003, smooth=30)
    return v


def kitchen_kit(col, tag, zf, up):
    v = "dusty" if up else "clean"
    o = {}
    o["stove"], o["rings"] = Hh.stove(col, v, f"{tag}_stove", (2.7 - 0.64, 6.95, zf))
    o["stove"].rotation_euler.z = math.radians(-90)
    o["fridge"] = K.fridge(col, v, f"{tag}_fridge", (2.0, 5.075, zf))
    o["fridge"].rotation_euler.z = math.radians(-90)
    cnt = K.counter(col, v, f"{tag}_counter", (-2.1, 3.95, zf), length=2.1, sink_at=0.95)
    cnt.rotation_euler.z = math.radians(90)
    for i, (y, L) in enumerate(((3.3, 0.95), (5.75, 0.8))):
        wc = K.wall_cabinet(col, v, f"{tag}_wallcab_{i + 1}", (-2.35, y, zf + 1.48), length=L)
        wc.rotation_euler.z = math.radians(90)
    K.shelf(col, v, f"{tag}_shelf", (-2.5, 8.7 - 0.215, zf + 1.45), length=1.1, seed=3)
    tx, ty = -0.9, 6.9
    o["table"] = K.table(col, v, f"{tag}_table", (tx, ty, zf))
    o["chairs"] = []
    for i, (cx, cy, rot) in enumerate(((tx - 0.95, ty, 0.0), (tx + 0.95, ty, math.pi), (tx, ty - 0.75, math.pi / 2),
                                       (tx, ty + 0.75, -math.pi / 2))):
        px, py = cx - 0.2 * math.cos(rot), cy - 0.2 * math.sin(rot)
        rig = (not up) and i == 1
        if rig:                                                  # pushed back from the table, rocking to a stop
            px, py, rot = px + 0.45, py + 0.11, rot + 0.3
        o["chairs"].append(K.chair(col, v, f"{tag}_chair_{i + 1}" + ("_RIG" if rig else ""), (px, py, zf), rot, rigged=rig))
    o["clock"], o["pendulum"], o["hands"] = Hh.wall_clock(col, (-0.9, 8.7, zf + 2.3), 0.0, v, f"{tag}_clock")
    K.pendant(col, f"{tag}_ceiling_fitting", (-0.3, 6.2, zf + (2.7 if up else 2.6)), shade=True, drop=0.45)
    if up:
        K.curtains(col, v, f"{tag}_curtains", (-2.7 + 0.07, 4.9, zf + 2.17), width=1.15, height=1.25, gap=0.4) \
            .rotation_euler.z = math.radians(90)
    return o


# ------------------------------------------------------------------ Z4: the stairs down from the hatch
def stairs(col):
    a0, a1, b0, _ = HATCH
    tr, rs, st = bmesh.new(), bmesh.new(), bmesh.new()
    for k in range(1, STEPS + 1):
        y0, y1 = b0 + RUN * (k - 1), b0 + RUN * k
        z = F - RISE * k
        box(tr, (a0 + 0.04, y0 - 0.025, z - 0.035), (a1 - 0.04, y1, z), 0)              # tread with nosing
        box(rs, (a0 + 0.06, y0 - 0.005, z - RISE + 0.002), (a1 - 0.06, y0 + 0.01, z - 0.035), 0)
    obj("stairs_treads", tr, ["PBR_wood_dark"], col, bevel=0.004, smooth=30)
    obj("stairs_risers", rs, ["PBR_wood_painted"], col, bevel=0.002, smooth=30)
    for x in (a0 + 0.01, a1 - 0.04):                                   # stringers (sloped boards)
        bm = bmesh.new()
        L = math.hypot(RUN * STEPS, RISE * STEPS) + 0.3
        box(bm, (0, -0.03, -0.32), (0.03, L, 0.0), 0)
        ang = math.atan2(RISE, RUN)
        C.xform(bm, bm.verts, Matrix.Translation((x, b0 - 0.2, F + 0.02)) @ Matrix.Rotation(-ang, 4, "X"))
        obj(f"stairs_stringer_{'W' if x < 1.3 else 'E'}", bm, ["PBR_wood_raw"], col, bevel=0.004, smooth=30)
    # handrail on the west side: posts and a pipe rail following the pitch
    hb = bmesh.new()
    top = Vector((a1 - 0.02, b0 + RUN * 4.5, F - RISE * 5 + 0.9))      # starts below the kitchen floor
    bot = Vector((a1 - 0.02, b0 + RUN * STEPS - 0.1, F - RISE * STEPS + 0.9))
    cyl(hb, top, bot, 0.022, 16, 0)
    for t in (0.05, 0.5, 0.95):
        p = top.lerp(bot, t)
        k = max(1, min(STEPS, int((p.y - b0) / RUN) + 1))
        cyl(hb, (p.x, p.y, F - RISE * k), (p.x, p.y, p.z), 0.016, 12, 0)
    obj("stairs_handrail", hb, ["PBR_pipe_paint"], col, smooth=40)
    K.pendant(col, "stair_bulb", (1.3, 6.75, B + 2.6), shade=False, drop=0.28)
    empty("FX_dust_fall_stairs", col, (1.3, 5.2, F - 0.4), kind="CONE", size=0.2)


# ------------------------------------------------------------------ Z5: basement corridor beyond the clean kitchen
def corridor(col):
    x0, x1, y0, y1, h = 0.85, 2.05, 8.8, 13.8, 2.4
    slab("corridor_floor", col, 2, B - 0.2, B, (x0, x1), (y0, y1), [], ["PBR_concrete_wet"])
    slab("corridor_wall_W", col, 0, x0 - 0.1, x0, (y0, y1), (B, B + h), [], ["PBR_ward_tile"])
    slab("corridor_wall_E", col, 0, x1, x1 + 0.1, (y0, y1), (B, B + h), [], ["PBR_ward_tile"])
    slab("corridor_ceiling", col, 2, B + h, B + h + 0.1, (x0, x1), (y0, y1), [], ["PBR_concrete"])
    slab("corridor_end", col, 1, y1, y1 + 0.1, (x0 - 0.1, x1 + 0.1), (B, B + h), [(1.1, 1.8, B, B + 2.0)], ["PBR_ward_tile"])
    # ceiling pipes with brackets
    pb = bmesh.new()
    for (x, z, r) in ((x0 + 0.18, B + h - 0.12, 0.05), (x0 + 0.34, B + h - 0.1, 0.03), (x1 - 0.2, B + h - 0.14, 0.065)):
        cyl(pb, (x, y0 - 0.1, z), (x, y1, z), r, 18, 0)
        y = y0 + 0.4
        while y < y1:
            cyl(pb, (x, y - 0.02, z), (x, y + 0.02, z), r + 0.012, 18, 1)
            box(pb, (x - 0.01, y - 0.015, z), (x + 0.01, y + 0.015, B + h), 1)
            y += 1.2
    obj("corridor_pipes", pb, ["PBR_pipe_paint", "PBR_galvanized"], col, smooth=40)
    K.tube_light(col, "corridor_tube", (1.45, 11.0, B + h))
    K.bench(col, "corridor_bench_m1", (x0 + 0.25, 10.2, B), rot_z=math.radians(-90))
    K.hose(col, "corridor_hose", (x1, 12.3, B))
    bpy.data.objects["corridor_hose"].rotation_euler.z = math.radians(90)
    K.pallet(col, "corridor_pallet", (1.75, 13.62, B + 0.62), rot=(math.radians(-84), 0, 0))
    empty("LIGHT_corridor_end_spill", col, (1.45, 14.6, B + 1.0), kind="SPHERE", size=0.3)["note"] = \
        "red spill through the far doorway"
    empty("FX_drips_corridor", col, (1.2, 11.8, B + h - 0.2), kind="CONE", size=0.2)
    slab("corridor_beyond", col, 1, 15.2, 15.3, (0.5, 2.4), (B, B + 2.4), [], ["PBR_basement_paint"])


# Z6 van cab: see h1_van.py


# ------------------------------------------------------------------ boot prints in the dust (from the final camera)
def prints_mask(cam_json, res=150):
    k0, k1, y0, y1 = KIT[0], KIT[1], 0.0, KIT[3]
    W, H = int((k1 - k0) * res), int((y1 - y0) * res)
    m = np.zeros((H, W), dtype=np.float32)
    trk = cam_json["tracks"]["PovBody"]
    fprev, side = None, 1
    yy, xx = np.mgrid[0:H, 0:W]
    px = k0 + (xx + 0.5) / res
    py = y0 + (yy + 0.5) / res
    a0, a1, b0, b1 = HATCH
    stamps = 0
    for f in list(range(sec(12.5), sec(19.7))) + list(range(sec(36.6), CUT)):
        M = trk[f - 1]
        p = Vector((M[3], M[7]))
        if not (HALL[0] < p.x < KIT[1] and 0.15 < p.y < KIT[3]):
            continue
        if fprev is None or (p - fprev).length > 0.36:
            fwd = (p - fprev).normalized() if fprev is not None else Vector((0, 1))
            fprev = p.copy()
            lat = Vector((fwd.y, -fwd.x)) * 0.12 * side
            c = p + lat + fwd * 0.3
            side = -side
            if a0 - 0.1 < c.x < a1 + 0.1 and b0 - 0.1 < c.y < b1 + 0.1:
                continue
            # boot sole: ellipse heel + wider ball, oriented along fwd, with tread noise
            u = (px - c.x) * fwd.x + (py - c.y) * fwd.y
            v = -(px - c.x) * fwd.y + (py - c.y) * fwd.x
            ball = ((u - 0.05) / 0.09) ** 2 + (v / 0.05) ** 2 < 1
            heel = ((u + 0.09) / 0.05) ** 2 + (v / 0.04) ** 2 < 1
            tread = (np.sin(u * 420) > -0.35)
            m = np.maximum(m, ((ball | heel) & tread).astype(np.float32) * 0.92)
            stamps += 1
    rgba = np.zeros((H, W, 4), dtype=np.float32)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = m
    rgba[..., 3] = 1
    return C.np_image("H1_boot_prints_mask", rgba), stamps


def dust_layer(col, img):
    mat = dust_material(img)
    bm = bmesh.new()
    k0, k1 = KIT[0], KIT[1]
    # one sheet over hall + kitchen (generated coords = the mask's rectangle); holes: hatch; outside the hall
    holes = [(HATCH[0], HATCH[1], HATCH[2], HATCH[3]), (k0, HALL[0], 0.0, KIT[2]), (HALL[1], k1, 0.0, KIT[2])]
    panel(bm, 2, F + 0.0012, F + 0.0013, (k0, k1), (0.0, KIT[3]), holes)
    o = obj("Z2_dust_layer", bm, [mat], col)
    o["note"] = "boot prints baked from the final camera's PovBody walk; DUST_AMOUNT value node dials it"
    return o


# ------------------------------------------------------------------ the final camera, carried over from the blockout
def bring_camera(blockout, col):
    with bpy.data.libraries.load(blockout, link=False) as (a, b):
        b.objects = [n for n in a.objects if n in ("Cam", "PovBody")]
    for o in b.objects:
        col.objects.link(o)
    cam = bpy.data.objects["Cam"]
    cam.name = "CAM_bodycam_v3"
    bpy.data.objects["PovBody"].name = "CAM_bodycam_feet"
    cam["source"] = "blockout v3 (scenes/h1_bodycam_v2.py): 30 fps, 1326 frames, cut to the van at frame 1117"
    return cam


def bake_track(o, trk, frames, offset=Matrix()):
    for f in frames:
        M = Matrix([trk[f - 1][0:4], trk[f - 1][4:8], trk[f - 1][8:12], trk[f - 1][12:16]]) @ offset
        o.matrix_world = M
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
        o.keyframe_insert("scale", frame=f)


def apply_pose(rig, side, P, frame):
    import h1_hand as HH
    s = 1 if side == "R" else -1
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
    for i, f in enumerate(HH.FINGER_ORDER):
        for k in range(3):
            rig.pose.bones[f"{f}_{k + 1:02d}.{side}"].rotation_euler.x = -P["curl"][i][k]
        rig.pose.bones[f"{f}_01.{side}"].rotation_euler.z = HH.SPREAD[f] * P["spread"] * s
    th = P["thumb"]
    rig.pose.bones[f"thumb_01.{side}"].rotation_euler.x = -th[0]
    rig.pose.bones[f"thumb_02.{side}"].rotation_euler.x = -th[2]
    rig.pose.bones[f"thumb_03.{side}"].rotation_euler.x = -th[3]
    hb = rig.pose.bones[f"hand.{side}"]
    hb.rotation_euler.x = -P["wrist"][0]
    hb.rotation_euler.z = P["wrist"][1] * s
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_euler", frame=frame)


HAND_BEATS = [(0.0, "pose_rest"), (2.75, "pose_wipe"), (4.9, "pose_wipe"), (5.3, "pose_rest"), (10.7, "pose_push"),
              (12.6, "pose_push"), (13.0, "pose_rest"), (20.2, "pose_lift"), (22.2, "pose_lift"), (22.5, "pose_plan"),
              (25.4, "pose_plan"), (25.8, "pose_rest"), (37.25, "pose_device"), (44.2, "pose_device")]


# ------------------------------------------------------------------ the rigs keyed on the blockout's beats (cut clock)
def _k(o, path, f, val, interp="BEZIER"):
    setattr(o, path, val) if not isinstance(val, tuple) else None
    if isinstance(val, tuple):
        getattr(o, path)[:] = val
    o.keyframe_insert(path, frame=f)
    if o.animation_data and o.animation_data.action:
        for fc in _fcurves(o.animation_data.action):
            for kp in fc.keyframe_points:
                if int(kp.co.x) == f:
                    kp.interpolation = interp


def _fcurves(act):
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        return act.fcurves
    out = []
    for ly in getattr(act, "layers", []):
        for st in ly.strips:
            for cb in st.channelbags:
                out.extend(cb.fcurves)
    return out


def animate():
    O = bpy.data.objects
    R = math.radians
    # front door: unlocked, the glove pushes it at 11.9 s, it swings in
    d = O["door_front_hinge"]
    _k(d, "rotation_euler", sec(11.9), (0, 0, 0))
    _k(d, "rotation_euler", sec(13.0), (0, 0, R(104)))
    # letter flap kicks in the gusts (1.9 s, 2.45 s)
    fp = O["door_letter_flap_pivot"]
    for t in (1.9, 2.45):
        _k(fp, "rotation_euler", sec(t), (0, 0, 0), "LINEAR")
        _k(fp, "rotation_euler", sec(t) + 3, (R(-30), 0, 0), "BEZIER")
        _k(fp, "rotation_euler", sec(t) + 12, (0, 0, 0), "BEZIER")
    # porch bulb swings in the gust
    pv = O["porch_bulb_pivot"]
    for i, a in enumerate((0, 0.4, -0.3, 0.2, -0.12, 0.06, 0)):
        _k(pv, "rotation_euler", sec(1.9) + i * 8, (a, 0.35 * a, 0))
    # meter: the fast dial ticks while we watch; dial 3 makes the one loud tick at 9.5 s
    for name, ticks in (("gas_meter_needle_1", (4.0, 4.65, 7.6, 8.2, 9.9)), ("gas_meter_needle_3", (9.5,))):
        n = O[name]
        a = n.rotation_euler.y
        _k(n, "rotation_euler", 1, (0, a, 0), "CONSTANT")
        for t in ticks:
            _k(n, "rotation_euler", sec(t), (0, a, 0), "LINEAR")
            a += R(36)
            _k(n, "rotation_euler", sec(t) + 2, (0, a + R(3), 0), "LINEAR")
            _k(n, "rotation_euler", sec(t) + 4, (0, a, 0), "BEZIER")
    # mail: the top three letters slide off the pile
    for i, (t, dx, dy) in enumerate(((6.1, 0.3, 0.42), (7.4, -0.32, 0.36), (8.0, 0.05, 0.45))):
        o = O[f"mail_top_{i + 1}"]
        p0, r0 = o.location.copy(), o.rotation_euler.copy()
        _k(o, "location", sec(t), tuple(p0), "LINEAR")
        _k(o, "rotation_euler", sec(t), tuple(r0), "LINEAR")
        _k(o, "location", sec(t) + 15, (p0.x + dx, p0.y + dy, 0.006))
        _k(o, "rotation_euler", sec(t) + 15, (0, 0, r0.z + 0.9))
    # hatch: knocks from below, the glove lifts it (20.5 s), it slams shut (37.0 s)
    lid, hg = O["hatch_lid"], O["hatch_hinge"]
    for t in (15.95, 18.45, 18.9, 19.4):
        _k(lid, "location", sec(t), (0, 0, 0), "LINEAR")
        _k(lid, "location", sec(t) + 1, (0, 0, 0.014), "LINEAR")
        _k(lid, "location", sec(t) + 4, (0, 0, 0))
    _k(hg, "rotation_euler", sec(20.5), (0, 0, 0))
    _k(hg, "rotation_euler", sec(21.2), (R(-100), 0, 0))
    _k(hg, "rotation_euler", sec(36.7), (R(-100), 0, 0))
    _k(hg, "rotation_euler", sec(37.0), (0, 0, 0), "LINEAR")
    rg = O["hatch_ring"]
    _k(rg, "rotation_euler", sec(20.2), (0, 0, 0))
    _k(rg, "rotation_euler", sec(20.45), (R(-75), 0, 0))
    # basement clock: pendulum on a 1 s beat from 25.6 s (the ticking we heard); upstairs clock is stopped
    p = O["base_clock_pendulum"]
    for f in range(sec(25.6), 1327, 3):
        ph = (f - sec(25.6)) / 30
        p.rotation_euler = (0, R(6) * math.sin(math.pi * ph), 0)
        p.keyframe_insert("rotation_euler", frame=f)
    # the pushed-back chair scrapes the last few cm at 34.1 s and rocks to a stop on its back legs
    ch = O["base_chair_2_RIG"]
    x, y, z = ch.location
    c, s_ = math.cos(ch.rotation_euler.z), math.sin(ch.rotation_euler.z)
    _k(ch, "location", sec(34.1), (x - 0.08 * c, y - 0.08 * s_, z), "LINEAR")
    _k(ch, "location", sec(34.1) + 6, (x, y, z))
    rz = ch.rotation_euler.z
    for f in range(sec(34.1), sec(37.0), 2):
        t = (f - sec(34.1)) / 30
        amp = 0.11 * math.exp(-t * 1.6) * abs(math.sin(math.pi * 1.6 * t))
        ch.rotation_euler = (0, -amp, rz)
        ch.keyframe_insert("rotation_euler", frame=f)
    # pot lid rattles on the boil
    pl = O["base_pot_lid"]
    for t in (29.0, 29.6, 30.3, 31.1):
        _k(pl, "location", sec(t), (0, 0, 0.145), "LINEAR")
        _k(pl, "location", sec(t) + 1, (0, 0, 0.158), "LINEAR")
        _k(pl, "location", sec(t) + 4, (0, 0, 0.145))
    # wipers sweep every 1.4 s in the van
    for i in (1, 2):
        w = O[f"van_wiper_{i}_pivot"]
        for f in range(CUT - 2, 1327, 2):
            ph = (f + 7 * i) / (1.4 * 30)
            w.rotation_euler = (0, -1.9 * (0.5 - 0.5 * math.cos(math.tau * ph)), 0)
            w.keyframe_insert("rotation_euler", frame=f)
