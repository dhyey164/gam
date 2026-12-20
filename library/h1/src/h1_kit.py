"""H1 kitchen kit + remaining props. Every builder makes its pieces under one root empty at the origin, front facing
-Y, floor at z = 0; the scene places / rotates the root. Variant "dusty" (upstairs) or "clean" (basement)."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from h1_common import MAT, box, cyl, empty, lathe, obj, sphere, text_mesh, torus, xform


def _v(variant, name):
    return name + ("" if variant == "dusty" else "_clean")


def rbox(bm, p0, p1, mi=0):
    return box(bm, p0, p1, mi)


# ------------------------------------------------------------------ 1960s fridge (rounded, chrome lever handle)
def fridge(col, variant="dusty", name="fridge", loc=(0, 0, 0)):
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    W, D, H = 0.72, 0.70, 1.62
    en, ch = _v(variant, "PBR_enamel_fridge"), _v(variant, "PBR_chrome")
    bm = bmesh.new()
    box(bm, (-W / 2, 0.0, 0.09), (W / 2, D, H), 0)                         # cabinet
    box(bm, (-W / 2 + 0.04, 0.03, 0.0), (W / 2 - 0.04, D - 0.05, 0.09), 2)  # recessed plinth
    b = obj(name + "_body", bm, [en, ch, "PBR_rubber"], col, bevel=0.05, seg=6, smooth=40, parent=root)
    # door: the top 3/4, proud by 4 cm, rounded hard; freezer split line
    bm = bmesh.new()
    box(bm, (-W / 2 + 0.006, -0.045, 0.42), (W / 2 - 0.006, 0.002, H - 0.02), 0)
    box(bm, (-W / 2 + 0.006, -0.045, 0.1), (W / 2 - 0.006, 0.002, 0.405), 0)
    door = obj(name + "_door", bm, [en], col, bevel=0.035, seg=5, smooth=40, parent=root)
    door["pivot"] = "door hinged on its +X edge (not rigged: it stays shut)"
    bm = bmesh.new()
    # lever handle on standoffs + chrome badge strip + rubber gasket line
    for z in (1.02, 1.24):
        cyl(bm, (-W / 2 + 0.06, -0.045, z), (-W / 2 + 0.06, -0.085, z), 0.012, 14, 0)
    cyl(bm, (-W / 2 + 0.06, -0.09, 0.98), (-W / 2 + 0.06, -0.09, 1.28), 0.016, 18, 0)
    box(bm, (-0.16, -0.05, 1.45), (0.16, -0.043, 1.475), 0)
    box(bm, (-W / 2 + 0.01, -0.006, 0.408), (W / 2 - 0.01, 0.004, 0.418), 1)
    obj(name + "_trim", bm, [ch, "PBR_rubber"], col, bevel=0.003, smooth=40, parent=root)
    bm = bmesh.new()
    text_mesh(bm, "Frostline", 0.045, Matrix.Translation((0, -0.0505, 1.462)) @ Matrix.Rotation(math.radians(90), 4, "X"),
              0, extrude=0.0015)
    obj(name + "_badge", bm, ["PBR_paint_red"], col, parent=root)
    return root


# ------------------------------------------------------------------ formica dinette table + chrome chairs
def table(col, variant="dusty", name="table", loc=(0, 0, 0), size=(1.4, 0.9)):
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    W, D = size
    bm = bmesh.new()
    box(bm, (-W / 2, -D / 2, 0.735), (W / 2, D / 2, 0.765), 0)
    box(bm, (-W / 2 - 0.004, -D / 2 - 0.004, 0.728), (W / 2 + 0.004, D / 2 + 0.004, 0.772), 1)   # chrome edge band
    box(bm, (-W / 2 + 0.06, -D / 2 + 0.06, 0.66), (W / 2 - 0.06, D / 2 - 0.06, 0.728), 2)       # apron
    obj(name + "_top", bm, [_v(variant, "PBR_formica"), _v(variant, "PBR_chrome"), _v(variant, "PBR_wood_painted")], col,
        bevel=0.004, smooth=30, parent=root)
    bm = bmesh.new()
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (W / 2 - 0.09), sy * (D / 2 - 0.09)
            cyl(bm, (x, y, 0.02), (x, y, 0.66), 0.019, 16, 0, r1=0.016)
            cyl(bm, (x, y, 0.0), (x, y, 0.022), 0.022, 16, 1)                          # rubber feet
    obj(name + "_legs", bm, [_v(variant, "PBR_chrome"), "PBR_rubber"], col, smooth=40, parent=root)
    return root


def chair(col, variant="dusty", name="chair", loc=(0, 0, 0), rot_z=0.0, rigged=False):
    """Seat faces +X (toward the table when rot_z points it there). Origin = floor line under the back legs, so
    rotating the root about local Y rocks it back on its back legs; moving it slides it."""
    root = empty(name, col, loc, kind="SINGLE_ARROW" if rigged else "ARROWS", size=0.25)
    root.rotation_euler.z = rot_z
    if rigged:
        root["pivot"] = "location XY: slide back; rotation local Y (negative) = tip back on the back legs"
    ch = _v(variant, "PBR_chrome")
    bm = bmesh.new()
    # tube frame: back legs rise into the back uprights, front legs; seat rails
    r = 0.011
    for sy in (-1, 1):
        y = sy * 0.19
        cyl(bm, (0.0, y, 0.0), (0.0, y, 0.92), r, 12, 0)
        cyl(bm, (0.40, y, 0.0), (0.38, y, 0.44), r, 12, 0)
        cyl(bm, (0.0, y, 0.44), (0.40, y, 0.44), r * 0.9, 12, 0)
        sphere(bm, (0.0, y, 0.92), r, 0, sub=1)
    cyl(bm, (0.0, -0.19, 0.12), (0.0, 0.19, 0.12), r * 0.8, 12, 0)
    cyl(bm, (0.39, -0.19, 0.12), (0.39, 0.19, 0.12), r * 0.8, 12, 0)
    for x in (0.0, 0.40):
        for sy in (-1, 1):
            cyl(bm, (x - 0.01 if x else x, sy * 0.19, 0.0), (x + 0.01 if x else x + 0.001, sy * 0.19, 0.012), 0.014, 12, 1)
    obj(name + "_frame", bm, [ch, "PBR_rubber"], col, smooth=40, parent=root)
    bm = bmesh.new()
    box(bm, (0.0, -0.205, 0.445), (0.42, 0.205, 0.50), 0)                       # vinyl seat pad
    box(bm, (-0.02, -0.2, 0.62), (0.025, 0.2, 0.88), 0)                        # back pad
    obj(name + "_pads", bm, ["PBR_seat_fabric"], col, bevel=0.022, seg=4, smooth=50, parent=root)
    return root


# ------------------------------------------------------------------ base + wall cabinets, sink, drainboard
def counter(col, variant="dusty", name="counter", loc=(0, 0, 0), length=2.0, sink_at=0.55, with_sink=True):
    """Run along local X (0..length), front faces -Y, back against y = 0.6."""
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    wp, lam = _v(variant, "PBR_wood_painted"), _v(variant, "PBR_formica")
    D = 0.6
    bm = bmesh.new()
    box(bm, (0.0, 0.05, 0.1), (length, D, 0.86), 0)                             # carcass
    box(bm, (0.02, 0.09, 0.0), (length - 0.02, D, 0.1), 1)                     # toe kick
    obj(name + "_carcass", bm, [wp, "PBR_wood_dark" if variant == "dusty" else "PBR_wood_dark_clean"], col,
        bevel=0.004, smooth=30, parent=root)
    # doors + drawers with chrome pulls
    n = max(1, round(length / 0.5))
    dw = length / n
    bm = bmesh.new()
    hb = bmesh.new()
    for k in range(n):
        x0, x1 = k * dw + 0.006, (k + 1) * dw - 0.006
        box(bm, (x0, 0.03, 0.12), (x1, 0.052, 0.66), 0)
        box(bm, (x0, 0.03, 0.68), (x1, 0.052, 0.845), 0)
        cx = (x0 + x1) / 2
        box(hb, (cx - 0.05, 0.012, 0.755), (cx + 0.05, 0.03, 0.77), 0)
        hx = x1 - 0.05 if k % 2 else x0 + 0.05
        box(hb, (hx - 0.007, 0.012, 0.48), (hx + 0.007, 0.03, 0.6), 0)
    obj(name + "_doors", bm, [wp], col, bevel=0.004, smooth=30, parent=root)
    obj(name + "_pulls", hb, [_v(variant, "PBR_chrome")], col, bevel=0.003, smooth=30, parent=root)
    # worktop with a hole for the sink
    bm = bmesh.new()
    if with_sink:
        a, b = sink_at - 0.3, sink_at + 0.3
        box(bm, (-0.01, 0.0, 0.86), (a, D + 0.01, 0.895), 0)
        box(bm, (b, 0.0, 0.86), (length + 0.01, D + 0.01, 0.895), 0)
        box(bm, (a, 0.0, 0.86), (b, 0.06, 0.895), 0)
        box(bm, (a, D - 0.08, 0.86), (b, D + 0.01, 0.895), 0)
    else:
        box(bm, (-0.01, 0.0, 0.86), (length + 0.01, D + 0.01, 0.895), 0)
    box(bm, (-0.01, -0.006, 0.852), (length + 0.01, 0.002, 0.9), 1)
    obj(name + "_top", bm, [lam, _v(variant, "PBR_chrome")], col, bevel=0.003, smooth=30, parent=root)
    if with_sink:
        sink(col, variant, name + "_sink", (sink_at, 0.33, 0.895), parent=root)
    return root


def sink(col, variant, name, loc, parent=None):
    root = empty(name, col, loc, kind="PLAIN_AXES", size=0.1, parent=parent)
    bm = bmesh.new()
    prof = [(0.0, -0.2), (0.2, -0.2), (0.24, -0.17), (0.26, -0.02), (0.27, 0.0), (0.29, 0.0)]
    # rectangular bowl from a lathe squashed to a rounded box
    lathe(bm, prof, 32, 0)
    xform(bm, bm.verts, Matrix.Diagonal((1.0, 0.8, 1.0, 1)))
    obj(name + "_bowl", bm, [_v(variant, "PBR_sink_ceramic")], col, smooth=40, parent=root)
    bm = bmesh.new()
    for sx in (-1, 1):                                                           # pillar taps + spout
        cyl(bm, (sx * 0.12, 0.23, 0.0), (sx * 0.12, 0.23, 0.12), 0.016, 16, 0)
        cyl(bm, (sx * 0.12 - 0.03, 0.23, 0.13), (sx * 0.12 + 0.03, 0.23, 0.13), 0.008, 10, 0)
        cyl(bm, (sx * 0.12, 0.23 - 0.03, 0.13), (sx * 0.12, 0.23 + 0.03, 0.13), 0.008, 10, 0)
    cyl(bm, (0.0, 0.23, 0.0), (0.0, 0.23, 0.2), 0.013, 16, 0)
    cyl(bm, (0.0, 0.235, 0.2), (0.0, 0.06, 0.2), 0.011, 16, 0)
    cyl(bm, (0.0, 0.06, 0.2), (0.0, 0.06, 0.17), 0.011, 16, 0)
    cyl(bm, (0.0, 0.0, -0.205), (0.0, 0.0, -0.198), 0.03, 20, 0)                 # plug hole
    obj(name + "_taps", bm, [_v(variant, "PBR_chrome")], col, smooth=40, parent=root)
    empty("FX_drip_" + name, col, (0.0, 0.06, 0.16), parent=root, kind="CONE", size=0.02)
    return root


def wall_cabinet(col, variant="dusty", name="wallcab", loc=(0, 0, 0), length=1.0):
    root = empty(name, col, loc, kind="ARROWS", size=0.15)
    wp = _v(variant, "PBR_wood_painted")
    bm = bmesh.new()
    box(bm, (0.0, 0.03, 0.0), (length, 0.35, 0.7), 0)
    n = max(1, round(length / 0.4))
    dw = length / n
    for k in range(n):
        box(bm, (k * dw + 0.006, 0.008, 0.01), ((k + 1) * dw - 0.006, 0.03, 0.69), 0)
    obj(name + "_body", bm, [wp], col, bevel=0.004, smooth=30, parent=root)
    bm = bmesh.new()
    for k in range(n):
        hx = (k + 1) * dw - 0.05 if k % 2 == 0 else k * dw + 0.05
        box(bm, (hx - 0.007, -0.008, 0.04), (hx + 0.007, 0.008, 0.14), 0)
    obj(name + "_pulls", bm, [_v(variant, "PBR_chrome")], col, bevel=0.003, smooth=30, parent=root)
    return root


# ------------------------------------------------------------------ open shelf with tins and jars
def shelf(col, variant="dusty", name="shelf", loc=(0, 0, 0), length=1.1, seed=3):
    root = empty(name, col, loc, kind="ARROWS", size=0.15)
    rnd = random.Random(seed)
    bm = bmesh.new()
    for z in (0.0, 0.36):
        box(bm, (0.0, 0.0, z), (length, 0.22, z + 0.025), 0)
    obj(name + "_boards", bm, [_v(variant, "PBR_wood_dark")], col, bevel=0.003, smooth=30, parent=root)
    bm = bmesh.new()
    for x in (0.08, length - 0.08):
        for z in (0.0, 0.36):
            box(bm, (x - 0.008, 0.2, z - 0.15), (x + 0.008, 0.215, z), 0)
            box(bm, (x - 0.008, 0.0, z - 0.012), (x + 0.008, 0.215, z), 0)
    obj(name + "_brackets", bm, ["PBR_cast_iron"], col, smooth=30, parent=root)
    tins, jars, lids = bmesh.new(), bmesh.new(), bmesh.new()
    for z in (0.025, 0.385):
        x = 0.06
        while x < length - 0.1:
            r = rnd.uniform(0.035, 0.05)
            h = rnd.uniform(0.09, 0.2)
            y = rnd.uniform(0.07, 0.13)
            if rnd.random() < 0.5:
                cyl(tins, (x + r, y, z), (x + r, y, z + h), r, 20, rnd.randrange(2))
            else:
                cyl(jars, (x + r, y, z), (x + r, y, z + h), r, 20, 0)
                cyl(lids, (x + r, y, z + h), (x + r, y, z + h + 0.015), r * 1.02, 20, 0)
            x += 2 * r + rnd.uniform(0.01, 0.05)
    obj(name + "_tins", tins, ["PBR_galvanized", "PBR_paint_red"], col, bevel=0.002, smooth=40, parent=root)
    obj(name + "_jars", jars, [_v(variant, "PBR_glass_dirty") if variant == "dusty" else "PBR_glass_clean"], col,
        smooth=40, parent=root)
    obj(name + "_lids", lids, ["PBR_steel_dark"], col, bevel=0.002, smooth=40, parent=root)
    return root


# ------------------------------------------------------------------ curtains on a rod (gathered folds)
def curtains(col, variant="dusty", name="curtains", loc=(0, 0, 0), width=1.2, height=1.3, gap=0.35):
    root = empty(name, col, loc, kind="ARROWS", size=0.15)
    bm = bmesh.new()
    cyl(bm, (-width / 2 - 0.08, -0.06, 0.0), (width / 2 + 0.08, -0.06, 0.0), 0.009, 12, 0)
    for sx in (-1, 1):
        sphere(bm, (sx * (width / 2 + 0.09), -0.06, 0.0), 0.016, 0, sub=1)
        box(bm, (sx * (width / 2 + 0.03) - 0.008, -0.07, -0.01), (sx * (width / 2 + 0.03) + 0.008, 0.0, 0.01), 0)
    obj(name + "_rod", bm, ["PBR_brass"], col, smooth=40, parent=root)
    mat = _v(variant, "PBR_curtain")
    for side in (-1, 1):
        bm = bmesh.new()
        nx, nz = 48, 24
        x_in, x_out = side * gap / 2, side * (width / 2 + 0.05)
        rows = []
        for j in range(nz + 1):
            t = j / nz
            z = -0.02 - t * height
            row = []
            for i in range(nx + 1):
                u = i / nx
                x = x_in + (x_out - x_in) * u
                # pleats: tighter at the rod, opening toward the hem; the inner edge swags back a little
                amp = 0.018 + 0.012 * t
                y = -0.06 + amp * math.sin(u * math.pi * 14 + side) + 0.01 * math.sin(u * 37.0)
                x += side * (-0.06) * t * (1 - u) ** 2
                row.append(bm.verts.new((x, y, z)))
            rows.append(row)
        for j in range(nz):
            for i in range(nx):
                f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                f.smooth = True
        o = obj(f"{name}_{'L' if side < 0 else 'R'}", bm, [mat], col, smooth=0, parent=root)
        o.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.003
    return root


# ------------------------------------------------------------------ dead ceiling fitting / bare bulb
def pendant(col, name, loc, shade=True, drop=0.35):
    root = empty(name, col, loc, kind="PLAIN_AXES", size=0.1)
    piv = empty(name + "_pivot", col, (0, 0, 0), parent=root, kind="SPHERE", size=0.03)
    piv["pivot"] = "rotate X/Y: swing"
    bm = bmesh.new()
    cyl(bm, (0, 0, -0.03), (0, 0, 0.0), 0.05, 20, 0)                              # ceiling rose
    cyl(bm, (0, 0, -drop), (0, 0, -0.03), 0.003, 8, 1)                            # flex
    cyl(bm, (0, 0, -drop - 0.06), (0, 0, -drop), 0.017, 16, 2)                    # bakelite holder
    if shade:
        lathe(bm, [(0.02, -drop - 0.02), (0.06, -drop - 0.05), (0.14, -drop - 0.13), (0.15, -drop - 0.135)], 32, 3)
    obj(name + "_fitting", bm, ["PBR_paint_white", "PBR_rubber", "PBR_plastic_dark", "PBR_enamel_cream"], col,
        smooth=40, parent=piv)
    bm = bmesh.new()
    lathe(bm, [(0.0, -drop - 0.17), (0.02, -drop - 0.165), (0.03, -drop - 0.14), (0.03, -drop - 0.11), (0.015, -drop - 0.075),
               (0.012, -drop - 0.06)], 24, 0)
    obj(name + "_bulb", bm, ["EMIT_bulb"], col, smooth=40, parent=piv)
    empty("LIGHT_" + name, col, (0, 0, -drop - 0.12), parent=piv, kind="SPHERE", size=0.05)
    return root


# ------------------------------------------------------------------ fluorescent batten
def tube_light(col, name, loc, length=1.22):
    root = empty(name, col, loc, kind="PLAIN_AXES", size=0.1)
    bm = bmesh.new()
    box(bm, (-length / 2 - 0.03, -0.04, -0.06), (length / 2 + 0.03, 0.04, 0.0), 0)
    for sx in (-1, 1):
        box(bm, (sx * (length / 2 + 0.03) - 0.02, -0.02, -0.09), (sx * (length / 2 + 0.03) + 0.0, 0.02, -0.06), 0)
    obj(name + "_batten", bm, ["PBR_paint_white"], col, bevel=0.003, smooth=30, parent=root)
    bm = bmesh.new()
    cyl(bm, (-length / 2, 0, -0.08), (length / 2, 0, -0.08), 0.013, 16, 0)
    obj(name + "_tube", bm, ["EMIT_tube"], col, smooth=40, parent=root)
    empty("LIGHT_" + name, col, (0, 0, -0.1), parent=root, kind="SINGLE_ARROW", size=0.3).rotation_euler.x = math.pi
    return root


# ------------------------------------------------------------------ corridor props: bench "-1", hose, pallet
def bench(col, name="bench_m1", loc=(0, 0, 0), rot_z=0.0):
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    root.rotation_euler.z = rot_z
    bm = bmesh.new()
    for k in range(3):
        box(bm, (-0.75, -0.17 + k * 0.12, 0.44), (0.75, -0.07 + k * 0.12, 0.47), 0)
    for k in range(2):
        box(bm, (-0.75, 0.2, 0.55 + k * 0.13), (0.75, 0.22, 0.65 + k * 0.13), 0)
    obj(name + "_slats", bm, ["PBR_wood_painted"], col, bevel=0.004, smooth=30, parent=root)
    bm = bmesh.new()
    for sx in (-0.62, 0.62):
        box(bm, (sx - 0.02, -0.16, 0.0), (sx + 0.02, -0.12, 0.44), 0)
        box(bm, (sx - 0.02, 0.17, 0.0), (sx + 0.02, 0.21, 0.82), 0)
        box(bm, (sx - 0.02, -0.17, 0.4), (sx + 0.02, 0.21, 0.44), 0)
    obj(name + "_frame", bm, ["PBR_cast_iron"], col, bevel=0.003, smooth=30, parent=root)
    bm = bmesh.new()
    text_mesh(bm, "-1", 0.2, Matrix.Translation((0.0, 0.199, 0.62)) @ Matrix.Rotation(math.radians(90), 4, "X"), 0,
              extrude=0.0)
    xform(bm, bm.verts, Matrix.Translation((0, -0.0015, 0)))
    obj(name + "_paint", bm, ["PBR_paint_red"], col, parent=root)
    return root


def hose(col, name="hose", loc=(0, 0, 0), seed=4):
    """A green garden hose: a reel bracket on the wall, a coil, and a length snaking across the wet floor."""
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    rnd = random.Random(seed)
    pts = []
    for k in range(5):                                            # coil hanging on the bracket
        for i in range(24):
            a = math.tau * i / 24
            r = 0.17 + 0.012 * k
            pts.append(Vector((0.02 * k, -0.05 - r * math.cos(a) * 0.3, 1.05 + r * math.sin(a))))
    end = pts[-1]
    for i in range(1, 30):                                        # falls to the floor and snakes away
        t = i / 29
        pts.append(Vector((end.x + 0.8 * t + 0.12 * math.sin(t * 7), end.y - 0.4 * t - 0.15 * math.sin(t * 4.5),
                           max(0.012, end.z * (1 - t) ** 2.2))))
    cu = bpy.data.curves.new(name + "_curve", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (q.x, q.y, q.z, 1)
    sp.use_endpoint_u = True
    cu.bevel_depth, cu.bevel_resolution = 0.012, 3
    o = bpy.data.objects.new(name + "_tube", cu)
    col.objects.link(o)
    o.parent = root
    cu.materials.append(MAT["PBR_hose"])
    bm = bmesh.new()
    box(bm, (-0.05, -0.02, 0.95), (0.1, 0.0, 1.25), 0)
    cyl(bm, (0.0, -0.02, 1.1), (0.0, -0.22, 1.1), 0.015, 12, 0)
    obj(name + "_bracket", bm, ["PBR_galvanized"], col, bevel=0.003, smooth=30, parent=root)
    return root


def pallet(col, name="pallet", loc=(0, 0, 0), rot=(0, 0, 0)):
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    root.rotation_euler = rot
    bm = bmesh.new()
    for k in range(7):
        x = -0.6 + k * 0.19
        box(bm, (x, -0.4, 0.122), (x + 0.1, 0.4, 0.144), 0)
    for y in (-0.4, -0.05, 0.3):
        box(bm, (-0.6, y, 0.022), (0.6, y + 0.1, 0.122), 0)
    for k in range(3):
        x = -0.6 + k * 0.55
        box(bm, (x, -0.4, 0.0), (x + 0.1, 0.4, 0.022), 0)
    o = obj(name + "_boards", bm, ["PBR_wood_raw"], col, bevel=0.003, smooth=30, parent=root)
    return root


# ------------------------------------------------------------------ hall debris
def debris(col, name, area, n=40, seed=7):
    """Plaster flakes, wallpaper curls, a few chips along the skirting. area = (x0, x1, y0, y1, z)."""
    rnd = random.Random(seed)
    x0, x1, y0, y1, z = area
    flakes, curls = bmesh.new(), bmesh.new()
    for i in range(n):
        side = rnd.choice((0, 1))
        x = x0 + rnd.uniform(0.01, 0.12) if side == 0 else x1 - rnd.uniform(0.01, 0.12)
        if rnd.random() < 0.3:
            x = rnd.uniform(x0, x1)
        y = rnd.uniform(y0, y1)
        s = rnd.uniform(0.01, 0.045)
        vs = []
        k = rnd.randrange(5, 8)
        for j in range(k):
            a = math.tau * j / k + rnd.uniform(-0.3, 0.3)
            rr = s * rnd.uniform(0.6, 1.0)
            vs.append(flakes.verts.new((x + rr * math.cos(a), y + rr * math.sin(a), z + 0.001 + rnd.uniform(0, 0.003))))
        flakes.faces.new(vs)
    for i in range(n // 3):
        x = rnd.choice((x0 + rnd.uniform(0.02, 0.1), x1 - rnd.uniform(0.02, 0.1)))
        y = rnd.uniform(y0, y1)
        L = rnd.uniform(0.06, 0.16)
        w = rnd.uniform(0.04, 0.09)
        rows = []
        for j in range(9):
            t = j / 8
            a = t * math.pi * 1.3
            r = 0.015
            rows.append([curls.verts.new((x + u * w, y + t * L * 0.5, z + 0.002 + r * (1 - math.cos(a)) * t))
                         for u in (-0.5, 0.5)])
        for j in range(8):
            curls.faces.new((rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]))
    o1 = obj(name + "_flakes", flakes, ["PBR_plaster_stained"], col, smooth=0)
    o1.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.003
    o2 = obj(name + "_curls", curls, ["PBR_wallpaper_peel"], col, smooth=0)
    o2.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.0008
    return o1, o2


# ------------------------------------------------------------------ mail pile (the top letters slide off)
def mail_pile(col, name="mail", loc=(0, 0, 0), n=34, seed=51):
    root = empty(name, col, loc, kind="ARROWS", size=0.15)
    rnd = random.Random(seed)
    bm_env = bmesh.new()
    pieces = []
    for i in range(n):
        w, d = rnd.uniform(0.16, 0.25), rnd.uniform(0.1, 0.16)
        z = 0.004 + 0.0105 * i * rnd.uniform(0.7, 1.0)
        c = Vector((rnd.uniform(-0.2, 0.22), rnd.uniform(-0.12, 0.12), z))
        rz = rnd.uniform(-0.7, 0.7)
        bm = bmesh.new()
        box(bm, (-w / 2, -d / 2, -0.002), (w / 2, d / 2, 0.002), 0)
        # a little curl
        for v in bm.verts:
            v.co.z += 0.008 * (v.co.x / w) ** 2 * rnd.choice((-1, 1))
        mi = rnd.choice((0, 0, 1, 2))
        mats = [("PBR_envelope", "PBR_paper_aged", "PBR_paper_white")[mi]]
        for f in bm.faces:
            f.material_index = mi
        if i >= n - 3:
            for f in bm.faces:
                f.material_index = 0
            o = obj(f"{name}_top_{n - i}", bm, mats, col, loc=c, smooth=0, parent=root)
            o.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), rz)
            o["anim"] = "slides off the pile (keyframe location/rotation)"
            pieces.append(o)
        else:
            xform(bm, bm.verts, Matrix.Translation(c) @ Matrix.Rotation(rz, 4, "Z")
                  @ Matrix.Rotation(rnd.uniform(-0.05, 0.05), 4, "X"))
            from h1_common import merge_bm
            merge_bm(bm_env, bm)
            bm.free()
    obj(name + "_pile", bm_env, ["PBR_envelope", "PBR_paper_aged", "PBR_paper_white"], col, smooth=0, parent=root)
    return root, pieces
