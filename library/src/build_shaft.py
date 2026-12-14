"""#27 set kit: the plateau column under the koi yard, with the mile-deep pond shaft.

Coordinates match scenes/koi_v3.py: yard slab x -5..5, y 0..7.2, front cut face at y = 0,
pond = half-ellipse PR = (2.6, 1.8) bitten out of the front edge, pond depth PD = 1.0.
The kit replaces everything in the koi block below z = -PD:
  - kit_strata_body      column body with the shaft hole (seam colour, sits just behind the face blocks)
  - kit_strata_front     bevelled blocks on the y = 0 face (skips the shaft opening)
  - kit_strata_side      bevelled blocks on the x = +5 face, same bands as the front (C23)
  - kit_shaft_wall       the shaft's curved rock wall, banded like the strata, open at the top (bottomless pond)
  - kit_shaft_lip        rubble ring where the pond liner meets the shaft
  - kit_shaft_floor      sediment floor with rubble at the bottom
  - kit_plateau_skirt    rocky skirt round the back and left so the yard reads as an island
Depth is squashed: Z_FLOOR metres of model stand for 1,609 m (stored on the collection as depth_scale).
"""
import math
import random

import bmesh
import bpy

SX0, SX1, SY1 = -5.0, 5.0, 7.2
PR = (2.6, 1.8)
PD = 1.0
Z_FLOOR = -40.0

# (name, z_top, z_bottom, colour, course height range, block width range, protrusion)
STRATA = [
    ("clay",      -1.0,  -3.0, "#a9734a", (0.50, 1.00), (2.5, 5.0), 0.04),
    ("sandstone", -3.0, -11.0, "#b89a6e", (0.60, 1.60), (2.5, 6.0), 0.08),
    ("shale",    -11.0, -22.0, "#6e665f", (0.15, 0.40), (3.0, 8.0), 0.05),
    ("granite",  -22.0, -40.0, "#55504c", (1.20, 2.60), (1.2, 3.0), 0.10),
]
# Scene profiles: koi_v3 (the koi yard block) and pond27 (scenes/pond27_v1.py: round pond r 1.6 on the cut,
# rock column x -3..3, back y 3.4, shaft floor -40, column bottom -44, plateau slab 13 x 9 m to z -3)
PROFILES = {
    "koi_v3": dict(SX0=-5.0, SX1=5.0, SY1=7.2, PR=(2.6, 1.8), PD=1.0, Z_FLOOR=-40.0, Z_BODY=-40.0,
                   PLAT=None, STRATA=list(STRATA)),
    "pond27": dict(SX0=-3.0, SX1=3.0, SY1=3.4, PR=(1.6, 1.6), PD=0.0, Z_FLOOR=-40.0, Z_BODY=-44.0,
                   PLAT=(-6.5, 6.5, 0.0, 9.0, -3.0),
                   STRATA=[("topsoil", 0.0, -0.9, "#7a5a3c", (0.45, 0.9), (2.5, 5.0), 0.03)]
                   + [(n, zt, zb, c, h, w, pr) for (n, zt, zb, c, h, w, pr) in (
                       ("clay", -0.9, -3.0, "#a9734a", (0.50, 1.00), (2.5, 5.0), 0.04),
                       ("sandstone", -3.0, -12.0, "#b89a6e", (0.60, 1.60), (2.5, 6.0), 0.08),
                       ("shale", -12.0, -26.0, "#6e665f", (0.15, 0.40), (3.0, 8.0), 0.05),
                       ("granite", -26.0, -44.0, "#55504c", (1.20, 2.60), (1.2, 3.0), 0.10))]),
}
Z_BODY = Z_FLOOR
PLAT = None
EXTRA = {"seam": "#26221f", "sediment": "#8c7f6a", "rubble": "#6d665e", "skirt": "#77736f", "ink": "#141626"}


def hex_rgba(h):
    h = h.lstrip("#")
    return [(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)] + [1.0]


def mat(key, hexcol):
    name = "toon_" + key
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = hex_rgba(hexcol)
    m["toon_color"] = hexcol
    return m


def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def finish(name, bm, mats, col, bevel_w=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    if bevel_w:
        md = o.modifiers.new("Bevel", "BEVEL")
        md.width = bevel_w
        md.segments = 1
        md.limit_method = "ANGLE"
    return o


def box(bm, c0, c1, mi):
    (x0, y0, z0), (x1, y1, z1) = c0, c1
    vs = [bm.verts.new(v) for v in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([vs[i] for i in f]).material_index = mi


def prism(bm, pts, z0, z1, mi, caps=True):
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i])).material_index = mi
    if caps:
        bm.faces.new(hi).material_index = mi
        bm.faces.new(list(reversed(lo))).material_index = mi


def half_ellipse(rx, ry, n=40):
    return [(rx * math.cos(math.pi * i / n), ry * math.sin(math.pi * i / n)) for i in range(n + 1)]


def courses(rnd, z_top, z_bot, hr):
    """Split a band into rows of random height that exactly fill it."""
    rows, z = [], z_top
    while z > z_bot + 1e-6:
        h = min(rnd.uniform(*hr), z - z_bot)
        if z - h - z_bot < hr[0] * 0.5:          # don't leave a sliver at the bottom
            h = z - z_bot
        rows.append((z, z - h))
        z -= h
    return rows


def face_blocks(bm, rnd, u0, u1, place, skip=None, gap=0.035):
    """Lay bevelled blocks over one cut face. place(u0, u1, z0, z1, out) -> box corners.
    u runs along the face; skip=(a, b) leaves an opening (the shaft) in the top-down range."""
    for si, (name, zt, zb, col, hr, wr, prot) in enumerate(STRATA):
        for (za, zbot) in courses(rnd, zt, zb, hr):
            u = u0 - rnd.uniform(0, wr[1])        # stagger joints row to row
            while u < u1:
                w = rnd.uniform(*wr)
                a, b = max(u, u0), min(u + w, u1)
                u += w
                if b - a < 0.12:
                    continue
                if skip and not (b <= skip[0] or a >= skip[1]):
                    # clip the block to either side of the opening
                    parts = [(a, min(b, skip[0])), (max(a, skip[1]), b)]
                else:
                    parts = [(a, b)]
                for pa, pb in parts:
                    if pb - pa < 0.12:
                        continue
                    out = prot * rnd.uniform(0.3, 1.0)
                    jt = (za - zbot) * 0.12
                    place(pa + gap / 2, pb - gap / 2, zbot + gap / 2 + rnd.uniform(0, jt), za - gap / 2 - rnd.uniform(0, jt), out, si)


def build(profile="koi_v3", cname=None):
    globals().update(PROFILES[profile])
    cname = cname or ("kit_pond_shaft" if profile == "koi_v3" else "kit_pond_shaft_" + profile)
    old = bpy.data.collections.get(cname)
    if old:
        for o in list(old.objects):
            bpy.data.objects.remove(o, do_unlink=True)
    col = coll(cname)
    col["profile"] = profile
    col["depth_scale"] = 1609.0 / abs(Z_FLOOR)
    col["z_floor"] = Z_FLOOR
    col["replaces_koi_below_z"] = -PD
    rnd = random.Random(27)
    smats = [mat(s[0], s[3]) for s in STRATA]
    seam = mat("seam", EXTRA["seam"])

    # Column body: rectangle minus the half-ellipse shaft, inset 4 cm behind both cut faces
    ins = 0.04
    outline = [(SX0, ins), (-PR[0], ins)]
    outline += [(x, max(y, ins)) for x, y in reversed(half_ellipse(PR[0], PR[1]))][1:-1]
    outline += [(PR[0], ins), (SX1 - ins, ins), (SX1 - ins, SY1), (SX0, SY1)]
    bm = bmesh.new()
    prism(bm, outline, Z_BODY, -PD, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    body = finish("kit_strata_body", bm, [seam], col)

    # Front face (y = 0): blocks stand from y = ins back toward -y by their protrusion
    bm = bmesh.new()
    face_blocks(bm, rnd, SX0, SX1 + 0.06,   # runs past the corner, under the side face blocks: no seam
                lambda a, b, z0, z1, out, si: box(bm, (a, -out, z0), (b, ins + 0.01, z1), si),
                skip=(-PR[0] + 0.005, PR[0] - 0.005))   # blocks tuck behind the wall edge: no seam
    front = finish("kit_strata_front", bm, smats, col, bevel_w=0.06)

    # Side face (x = +5): same bands, its own block layout
    bm = bmesh.new()
    face_blocks(bm, rnd, 0.0, SY1,
                lambda a, b, z0, z1, out, si: box(bm, (SX1 - ins - 0.01, a, z0), (SX1 + out, b, z1), si))
    side = finish("kit_strata_side", bm, smats, col, bevel_w=0.06)

    # Shaft wall: banded half-ring, open top and bottom (the pond liner meets it at z = -PD)
    bm = bmesh.new()
    wall_out = half_ellipse(PR[0] + 0.02, PR[1] + 0.02, 48)
    wall_in = half_ellipse(PR[0] - 0.05, PR[1] - 0.05, 48)
    ring = wall_out + list(reversed(wall_in))
    for si, (name, zt, zb, *_r) in enumerate(STRATA):
        prism(bm, ring, zb, zt, si)
    # rock courses on the shaft wall: shallow ledges so the dive has texture passing by
    for si, (name, zt, zb, colr, hr, wr, prot) in enumerate(STRATA):
        if name in ("clay", "topsoil"):          # soft clay has no ledges (they read as barrel staves in colour)
            continue
        for (za, zbot) in courses(rnd, zt, zb, hr):
            k0 = rnd.randint(0, 8)
            for k in range(k0, 48, rnd.randint(10, 18)):
                a0, a1 = math.pi * k / 48, math.pi * min(48, k + rnd.randint(6, 12)) / 48
                r_in = 1.0 - rnd.uniform(0.02, 0.05)
                pts = [((PR[0] - 0.05) * math.cos(a), (PR[1] - 0.05) * math.sin(a)) for a in [a0 + (a1 - a0) * q / 4 for q in range(5)]]
                pts_in = [(x * r_in, y * r_in) for x, y in reversed(pts)]
                prism(bm, pts + pts_in, zbot + 0.04, za - 0.04, si)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    wall = finish("kit_shaft_wall", bm, smats, col, bevel_w=0.02)

    # Rubble + sediment
    rub = mat("rubble", EXTRA["rubble"])
    sed = mat("sediment", EXTRA["sediment"])

    def rock(bm, c, r, mi, sq=0.7):
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        for v in res["verts"]:
            v.co.x *= rnd.uniform(0.75, 1.25)
            v.co.y *= rnd.uniform(0.75, 1.25)
            v.co.z *= sq * rnd.uniform(0.8, 1.2)
            v.co += __import__("mathutils").Vector(c)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = mi

    # Lip: a ring of rubble where the bottomless pond liner meets the shaft wall
    bm = bmesh.new()
    for i in range(34):
        a = math.pi * (i + rnd.uniform(-0.3, 0.3)) / 33
        rr = rnd.uniform(0.94, 1.0)
        rock(bm, (PR[0] * rr * math.cos(a), max(0.12, PR[1] * rr * math.sin(a)), (-PD if PD > 0 else -0.5) + rnd.uniform(-0.05, 0.05)),   # pond27: under the water, not on the lawn
             rnd.uniform(0.07, 0.14), 0)
    finish("kit_shaft_lip", bm, [rub], col)

    # Floor: bumpy sediment slab inside the shaft, rubble scattered on top
    bm = bmesh.new()
    fl = half_ellipse(PR[0] - 0.06, PR[1] - 0.06, 32)
    prism(bm, [(x, max(y, 0.02)) for x, y in fl], Z_FLOOR, Z_FLOOR + 0.35, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    bmesh.ops.subdivide_edges(bm, edges=list(top.edges), cuts=3, use_grid_fill=True)
    for v in bm.verts:
        if v.co.z > Z_FLOOR + 0.3:
            v.co.z += rnd.uniform(-0.05, 0.06)
    for _ in range(26):
        a = rnd.uniform(0.05, math.pi - 0.05)
        rr = rnd.uniform(0.1, 0.9)
        rock(bm, (PR[0] * rr * math.cos(a), max(0.15, PR[1] * rr * math.sin(a)), Z_FLOOR + 0.36),
             rnd.uniform(0.05, 0.16), 1, sq=0.55)
    finish("kit_shaft_floor", bm, [sed, rub], col)

    # Plateau skirt: rocky slope round the back and left of the yard, from the lawn edge down
    sk = mat("skirt", EXTRA["skirt"])
    bm = bmesh.new()
    if PLAT is None:      # koi_v3: back and left of the yard block
        x0, x1, y1, zb, sides = SX0, SX1, SY1, -3.0, ("left", "back")
    else:                 # pond27: left, back and right of the plateau slab, down to its bottom
        x0, x1, _y0, y1, zb = PLAT
        sides = ("left", "back", "right")
    edge = []
    ny = int((y1 - 0.4) / 0.6) + 1
    if "left" in sides:
        edge += [(x0, 0.4 + i * 0.6, -1, 0) for i in range(ny)]
    if "right" in sides:
        edge += [(x1, 0.4 + i * 0.6, 1, 0) for i in range(ny)]
    edge += [(x, y1, 0, 1) for x in [x0 + 0.3 + i * 0.6 for i in range(int((x1 - x0) / 0.6))]]
    tiers = max(2, int(abs(zb) / 0.75))
    for (x, y, sx, sy) in edge:
        for tier in range(tiers):
            out = 0.25 + tier * 0.45 * 4 / tiers
            dx = sx * out if sx else rnd.uniform(-0.2, 0.2)
            dy = sy * out if sy else rnd.uniform(-0.2, 0.2)
            z = -0.15 + (zb + 0.4) * tier / max(1, tiers - 1) + rnd.uniform(-0.15, 0.15)
            yy = max(0.3, y + dy)        # no rock crosses the cut face (y < 0)
            rock(bm, (x + dx, yy, z), rnd.uniform(0.35, 0.6) * (1 + 0.25 * tier * 4 / tiers), 0, sq=0.75)
    for v in bm.verts:
        v.co.y = max(v.co.y, 0.02)       # flatten anything that would poke through the cut face
    finish("kit_plateau_skirt", bm, [sk], col)

    made = [o for o in col.objects]
    for o in made:
        o["kit"] = "pond_shaft"
    return {o.name: len(o.data.polygons) for o in made}


if __name__ == "__main__":
    build()
