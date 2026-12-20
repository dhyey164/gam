"""H1 hero assets: gas meter, stove, floor hatch, wall clock, place setting, meter reader, torch, floor plan, gloves."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, Euler, Quaternion

from h1_common import (MAT, box, cyl, empty, lathe, merge_bm, obj, sphere, text_mesh, torus, xform)

RX90 = Matrix.Rotation(math.radians(90), 4, "X")       # text plane XY (+Z) -> XZ facing -Y


def face_text(bm, txt, size, x, y, z, mi, extrude=0.0, rot=0.0):
    """Glyphs on a surface facing -Y."""
    m = Matrix.Translation((x, y, z)) @ RX90 @ Matrix.Rotation(rot, 4, "Z")
    text_mesh(bm, txt, size, m, mi, extrude)


# ------------------------------------------------------------------ 4. outdoor gas meter
def gas_meter(col, loc, rot_z=0.0, name="meter"):
    root = empty(name + "_root", col, loc, kind="ARROWS", size=0.15)
    root.rotation_euler.z = rot_z
    W, H, D = 0.34, 0.30, 0.19
    # housing: painted cast case, rounded, with a raised index boss on the front
    bm = bmesh.new()
    box(bm, (-W / 2, -D, -H / 2), (W / 2, 0.0, H / 2), 0)
    box(bm, (-0.13, -D - 0.012, 0.0), (0.13, -D + 0.01, 0.115), 0)          # index window boss
    box(bm, (-W / 2 - 0.006, -D * 0.7, -H / 2 - 0.012), (W / 2 + 0.006, -D * 0.3, H / 2 + 0.012), 0)  # case seam band
    for sx in (-1, 1):                                                        # bolts on the seam band
        for sz in (-1, 1):
            cyl(bm, (sx * (W / 2 + 0.006), -D / 2, sz * 0.1), (sx * (W / 2 + 0.014), -D / 2, sz * 0.1), 0.008, 6, 1)
    # nameplate
    box(bm, (-0.09, -D - 0.003, -0.11), (0.09, -D + 0.001, -0.045), 1)
    face_text(bm, "CUBIC FEET", 0.016, 0.0, -D - 0.0035, -0.065, 2)
    face_text(bm, "No. 4471-208   1964", 0.009, 0.0, -D - 0.0035, -0.092, 2)
    obj(name + "_housing", bm, ["PBR_meter_paint", "PBR_brass", "PBR_ink"], col, bevel=0.008, seg=3, smooth=30, parent=root)
    # dial face plate + 4 dials, ticks and numerals
    bm = bmesh.new()
    box(bm, (-0.12, -D - 0.0125, 0.008), (0.12, -D - 0.008, 0.107), 0)
    centres = []
    labels = ("1 MILLION", "100 THOUSAND", "10 THOUSAND", "1 THOUSAND")
    for i in range(4):
        cx, cz = -0.084 + i * 0.056, 0.052
        centres.append((cx, cz))
        d = -1 if i % 2 == 0 else 1          # alternate directions, like a real index
        for k in range(10):
            a = math.tau * k / 10 * d
            ux, uz = math.sin(a), math.cos(a)
            box(bm, (cx + ux * 0.0205 - 0.0006, -D - 0.0129, cz + uz * 0.0205 - 0.0006),
                (cx + ux * 0.0235 + 0.0006, -D - 0.0127, cz + uz * 0.0235 + 0.0006), 1)
            face_text(bm, str(k), 0.0085, cx + ux * 0.0165, -D - 0.0129, cz + uz * 0.0165 - 0.0002, 1)
        circ = bmesh.ops.create_circle(bm, cap_ends=False, segments=40, radius=0.0245)
        ring_vs = circ["verts"]
        xform(bm, ring_vs, Matrix.Translation((cx, -D - 0.0128, cz)) @ RX90)
        bmesh.ops.extrude_edge_only(bm, edges=list({e for v in ring_vs for e in v.link_edges}))
        face_text(bm, labels[i], 0.0042, cx, -D - 0.0129, cz - 0.034, 1)
        face_text(bm, "←" if d < 0 else "→", 0.006, cx, -D - 0.0129, cz + 0.031, 1)
    face_text(bm, "CUBIC FEET", 0.0065, 0.0, -D - 0.0129, 0.098, 1)
    obj(name + "_dials", bm, ["PBR_dial_face", "PBR_ink"], col, parent=root)
    # needles: separately pivoted (origin = dial centre), rotate about local Y
    needles = []
    for i, (cx, cz) in enumerate(centres):
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((-0.0018, 0, -0.005), (0.0018, 0, -0.005), (0.0006, 0, 0.019), (-0.0006, 0, 0.019))]
        f = bm.faces.new(v)
        bmesh.ops.extrude_face_region(bm, geom=[f])
        for vv in bm.verts:
            if abs(vv.co.y) < 1e-6:
                pass
        bmesh.ops.translate(bm, verts=[vv for vv in bm.verts if vv not in v], vec=(0, -0.0012, 0))
        cyl(bm, (0, 0.0005, 0), (0, -0.0025, 0), 0.0028, 12, 1)
        nd = obj(f"{name}_needle_{i + 1}", bm, ["PBR_ink", "PBR_brass"], col, loc=(cx, -D - 0.0135, cz), parent=root)
        nd["pivot"] = "rotate local Y; one digit = 36 deg; direction " + ("CCW" if i % 2 == 0 else "CW")
        nd["dial"] = labels[i]
        needles.append(nd)
    needles[-1].rotation_euler.y = math.radians(-36 * 3.4)
    # index glass (rain-wet) and bezel
    bm = bmesh.new()
    box(bm, (-0.122, -D - 0.024, 0.006), (0.122, -D - 0.0205, 0.109), 0)
    obj(name + "_glass", bm, ["PBR_glass_wet"], col, parent=root)
    bm = bmesh.new()
    for (x0, z0, x1, z1) in ((-0.132, 0.0, 0.132, 0.008), (-0.132, 0.107, 0.132, 0.117), (-0.132, 0.0, -0.122, 0.117), (0.122, 0.0, 0.132, 0.117)):
        box(bm, (x0, -D - 0.026, z0), (x1, -D - 0.006, z1), 0)
    obj(name + "_bezel", bm, ["PBR_meter_paint"], col, bevel=0.002, smooth=30, parent=root)
    # pipes: riser from the ground into the left inlet, outlet from the right into the wall, swivel nuts, valve
    bm = bmesh.new()
    r = 0.021
    zg = -loc[2] - 0.02
    cyl(bm, (-0.1, -D / 2, zg), (-0.1, -D / 2, -0.21), r, 20, 0)
    sphere(bm, (-0.1, -D / 2, -0.21), r * 1.25, 0, sub=2)
    cyl(bm, (-0.1, -D / 2, -0.21), (-0.1, -D / 2, -0.25 + 0.0), r, 20, 0)
    for (x, z) in ((-0.1, -0.165), (0.1, -0.165)):
        cyl(bm, (x, -D / 2, z - 0.02), (x, -D / 2, z + 0.02), 0.032, 6, 1)        # hex swivel nuts
    cyl(bm, (-0.1, -D / 2, -0.21), (-0.1, -D / 2, -0.15), r, 20, 0)
    cyl(bm, (0.1, -D / 2, -0.15), (0.1, -D / 2, -0.25), r, 20, 0)
    sphere(bm, (0.1, -D / 2, -0.25), r * 1.25, 0, sub=2)
    cyl(bm, (0.1, -D / 2, -0.25), (0.1, 0.2, -0.25), r, 20, 0)                  # into the wall
    cyl(bm, (-0.1, -D / 2, -0.34), (-0.1, -D / 2, -0.30), 0.03, 6, 1)           # valve body
    box(bm, (-0.1 - 0.004, -D / 2 - 0.06, -0.325), (-0.1 + 0.004, -D / 2 + 0.06, -0.315), 1)   # valve tab
    obj(name + "_pipes", bm, ["PBR_galvanized", "PBR_pipe_paint"], col, smooth=35, parent=root)
    return root, needles


# ------------------------------------------------------------------ 11. enamel gas stove
def stove(col, variant="dusty", name="stove", loc=(0, 0, 0)):
    """Origin at the floor under the front-centre; front faces -Y. Burner rings are separate objects."""
    sfx = "" if variant == "dusty" else "_clean"
    root = empty(name, col, loc, kind="ARROWS", size=0.2)
    W, D, H = 0.76, 0.64, 0.91
    en, ch, ci = "PBR_enamel_cream" + sfx, "PBR_chrome" + sfx, "PBR_cast_iron"
    bm = bmesh.new()
    box(bm, (-W / 2, 0.0, 0.1), (W / 2, D, H - 0.02), 0)                     # body
    box(bm, (-W / 2 + 0.03, 0.02, 0.0), (W / 2 - 0.03, D - 0.03, 0.1), 2)    # kick plinth (dark)
    box(bm, (-W / 2, 0.0, H - 0.02), (W / 2, D, H), 0)                        # cooktop rim
    box(bm, (-W / 2, D - 0.06, H), (W / 2, D, H + 0.24), 0)                   # backguard
    box(bm, (-W / 2 + 0.02, D - 0.062, H + 0.2), (W / 2 - 0.02, D - 0.058, H + 0.215), 1)   # chrome trim strip
    face_text(bm, "HOMESTEAD", 0.026, 0.0, D - 0.0625, H + 0.12, 3, extrude=0.0008)
    obj(name + "_body", bm, [en, ch, "PBR_steel_dark", "PBR_chrome" + sfx], col, bevel=0.012, seg=3, smooth=30, parent=root)
    # oven door: proud panel, window, chrome handle on standoffs
    bm = bmesh.new()
    box(bm, (-W / 2 + 0.03, -0.025, 0.13), (W / 2 - 0.03, 0.0, 0.7), 0)
    box(bm, (-0.2, -0.027, 0.36), (0.2, -0.022, 0.56), 1)
    for x in (-0.25, 0.25):
        cyl(bm, (x, -0.025, 0.64), (x, -0.06, 0.64), 0.008, 10, 2)
    cyl(bm, (-0.29, -0.06, 0.64), (0.29, -0.06, 0.64), 0.011, 16, 2)
    obj(name + "_oven_door", bm, [en, "PBR_glass_dirty", ch], col, bevel=0.008, seg=3, smooth=30, parent=root)
    # control apron with 4 bakelite knobs + oven knob
    bm = bmesh.new()
    box(bm, (-W / 2 + 0.01, -0.015, 0.74), (W / 2 - 0.01, 0.0, 0.86), 3)
    for i, x in enumerate((-0.27, -0.15, 0.15, 0.27, 0.0)):
        lathe(bm, [(0.0, 0.0), (0.022, 0.0), (0.024, -0.008), (0.02, -0.03), (0.0, -0.032)], 24, 1, c=(x, -0.015, 0.8), axis="Y")
        box(bm, (x - 0.003, -0.048, 0.8 - 0.018), (x + 0.003, -0.044, 0.8 + 0.018), 1)       # grip fin
        box(bm, (x - 0.001, -0.0475, 0.8 + 0.008), (x + 0.001, -0.0469, 0.8 + 0.016), 2)     # pointer mark
    obj(name + "_controls", bm, [ch, "PBR_plastic_dark", "PBR_paint_white", en], col, bevel=0.004, smooth=35, parent=root)
    # cooktop: drip pans (chrome), cast grates; burner rings are separate objects
    bm = bmesh.new()
    bz = H + 0.0
    pos = [(-0.19, 0.18), (0.19, 0.18), (-0.19, 0.44), (0.19, 0.44)]
    for (x, y) in pos:
        lathe(bm, [(0.0, bz - 0.012), (0.06, bz - 0.012), (0.105, bz - 0.002), (0.112, bz + 0.002), (0.0, bz + 0.002)], 40, 0, c=(x, y, 0))
    obj(name + "_drip_pans", bm, [ch], col, smooth=40, parent=root)
    bm = bmesh.new()
    for (x, y) in pos:
        torus(bm, (x, y, bz + 0.034), 0.085, 0.006, 40, 8, 0)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            box(bm, (0, -0.005, -0.006), (0.105, 0.005, 0.006), 0)
            vs = bm.verts[-8:]
            xform(bm, vs, Matrix.Translation((x, y, bz + 0.034)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.025, 0, 0)))
            box(bm, (0, -0.005, -0.03), (0.01, 0.005, 0.0), 0)                         # foot
            vs = bm.verts[-8:]
            xform(bm, vs, Matrix.Translation((x, y, bz + 0.034)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.095, 0, 0)))
    obj(name + "_grates", bm, [ci], col, bevel=0.002, smooth=35, parent=root)
    rings = []
    for i, (x, y) in enumerate(pos):
        bm = bmesh.new()
        prof = [(0.018, 0.0), (0.048, 0.0), (0.05, 0.012), (0.046, 0.022), (0.03, 0.024), (0.022, 0.018), (0.018, 0.012)]
        lathe(bm, prof + [prof[0]], 36, 0, cap=False)
        for k in range(18):                                                                    # flame ports
            a = math.tau * k / 18
            box(bm, (0.0475, -0.0018, 0.012), (0.0512, 0.0018, 0.017), 1)
            xform(bm, bm.verts[-8:], Matrix.Rotation(a, 4, "Z"))
        cyl(bm, (0, 0, 0.024), (0, 0, 0.03), 0.026, 24, 0)                                    # cap
        rg = obj(f"{name}_burner_ring_{i + 1}", bm, [ci, "PBR_steel_dark"], col, loc=(x, y, bz - 0.006), smooth=35, parent=root)
        rg["fx"] = "blue flame ring: r 0.05 m, ports at z +0.014"
        rings.append(rg)
    return root, rings


# ------------------------------------------------------------------ 13. floor hatch
def hatch(col, loc, variant="dusty", name="hatch", size=(0.8, 0.8), rot_z=0.0):
    """Origin of the frame = hatch centre at floor level. Lid pivots on its hinge edge (local +Y side).
    size = (W across the hinge line, S from the hinge to the ring edge)."""
    sfx = "" if variant == "dusty" else "_clean"
    root = empty(name, col, loc, kind="CUBE", size=0.05)
    root.rotation_euler.z = rot_z
    W, S = size
    F = 0.045
    bm = bmesh.new()
    ox, oy = W / 2 + F, S / 2 + F
    for (x0, y0, x1, y1) in ((-ox, -oy, ox, -S / 2), (-ox, S / 2, ox, oy), (-ox, -S / 2, -W / 2, S / 2), (W / 2, -S / 2, ox, S / 2)):
        box(bm, (x0, y0, -0.006), (x1, y1, 0.002), 0)                     # steel angle frame, flush
    for (x0, y0, x1, y1) in ((-W / 2, -S / 2, W / 2, -S / 2 + 0.005), (-W / 2, S / 2 - 0.005, W / 2, S / 2),
                             (-W / 2, -S / 2, -W / 2 + 0.005, S / 2), (W / 2 - 0.005, -S / 2, W / 2, S / 2)):
        box(bm, (x0, y0, -0.12), (x1, y1, -0.04), 0)                     # inner lip down into the shaft
    obj(name + "_frame", bm, ["PBR_steel_dark"], col, bevel=0.002, smooth=30, parent=root)
    hinge = empty(name + "_hinge", col, (0.0, S / 2 - 0.01, 0.0), parent=root, kind="SINGLE_ARROW", size=0.1)
    hinge["pivot"] = "rotate X: open = -100 deg (lid swings up toward +Y)"
    bm = bmesh.new()
    n = max(4, round(W / 0.133))
    pw = W / n
    for k in range(n):                                                       # planks with gaps
        x0 = -W / 2 + 0.003 + k * pw
        box(bm, (x0, -S + 0.013, -0.038), (x0 + pw - 0.004, 0.003, -0.002), 0)
    for y in sorted({-S + 0.12, -S / 2, -0.12}):                             # battens underneath
        box(bm, (-W / 2 + 0.03, y - 0.04, -0.06), (W / 2 - 0.03, y + 0.04, -0.038), 0)
    hx = min(W / 2 - 0.12, 0.25 * W / 0.8)
    for x in (-hx, hx):                                                      # strap hinges
        box(bm, (x - 0.022, -0.26, -0.003), (x + 0.022, 0.012, 0.002), 1)
        cyl(bm, (x - 0.035, 0.012, -0.004), (x + 0.035, 0.012, -0.004), 0.009, 12, 1)
        for yy in (-0.22, -0.12, -0.03):
            sphere(bm, (x, yy, 0.002), 0.006, 1, sc=(1, 1, 0.5), sub=1)
    box(bm, (-0.06, -S + 0.04, -0.012), (0.06, -S + 0.14, 0.0005), 1)        # recessed ring plate
    lid = obj(name + "_lid", bm, ["PBR_wood_dark" + sfx, "PBR_cast_iron"], col, loc=(0, 0, 0), bevel=0.003, smooth=35, parent=hinge)
    bm = bmesh.new()
    torus(bm, (0, -0.04, 0), 0.032, 0.0055, 32, 10, 0, axis="Z")
    cyl(bm, (-0.012, 0, 0), (0.012, 0, 0), 0.006, 10, 0)
    ring = obj(name + "_ring", bm, ["PBR_cast_iron"], col, loc=(0, -S + 0.125, -0.002), smooth=35, parent=lid)
    ring["pivot"] = "rotate local X: lift the ring up out of the recess (0..-80 deg)"
    return root, hinge, lid, ring


# ------------------------------------------------------------------ 15. wall clock with pendulum
def wall_clock(col, loc, rot_z=0.0, variant="dusty", name="clock"):
    """Origin at the wall-hanging point; face toward -Y; pendulum pivots on local X."""
    sfx = "" if variant == "dusty" else "_clean"
    root = empty(name, col, loc, kind="ARROWS", size=0.1)
    root.rotation_euler.z = rot_z
    W, H, D = 0.32, 0.66, 0.11
    bm = bmesh.new()
    box(bm, (-W / 2, -D, -H), (W / 2, 0.0, 0.0), 0)
    box(bm, (-W / 2 - 0.02, -D - 0.01, -0.03), (W / 2 + 0.02, 0.005, 0.02), 0)            # crown moulding
    v = [bm.verts.new(p) for p in ((-0.09, -D + 0.01, 0.02), (0.09, -D + 0.01, 0.02), (0.0, -D + 0.01, 0.09),
                                   (-0.09, -0.01, 0.02), (0.09, -0.01, 0.02), (0.0, -0.01, 0.09))]
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        bm.faces.new([v[i] for i in f])                                                   # pediment
    box(bm, (-W / 2 - 0.015, -D - 0.008, -H - 0.03), (W / 2 + 0.015, 0.005, -H), 0)       # base moulding
    for x in (-W / 2 + 0.015, W / 2 - 0.015):
        cyl(bm, (x, -D - 0.006, -H + 0.04), (x, -D - 0.006, -0.06), 0.009, 12, 0)          # side columns
    obj(name + "_case", bm, ["PBR_wood_dark" + sfx], col, bevel=0.003, smooth=30, parent=root)
    # dial with numerals and ticks
    bm = bmesh.new()
    cz = -0.16
    lathe(bm, [(0.0, 0.0), (0.112, 0.0), (0.112, 0.0055), (0.0, 0.0055)], 48, 0, c=(0, -D - 0.001, cz), axis="Y")
    torus(bm, (0, -D - 0.006, cz), 0.116, 0.006, 48, 8, 1, axis="Y")
    for k in range(60):
        a = math.tau * k / 60
        L_ = 0.012 if k % 5 == 0 else 0.005
        w = 0.0016 if k % 5 == 0 else 0.0008
        box(bm, (-w, -D - 0.0075, 0.103 - L_), (w, -D - 0.0065, 0.103), 2)
        xform(bm, bm.verts[-8:], Matrix.Translation((0, 0, cz)) @ Matrix.Rotation(-a, 4, "Y"))
    for k in range(1, 13):
        a = math.tau * k / 12
        face_text(bm, str(k), 0.019, 0.078 * math.sin(a), -D - 0.0076, cz + 0.078 * math.cos(a) - 0.0005, 2)
    obj(name + "_dial", bm, ["PBR_clock_face" if sfx == "" else "PBR_paper_white", "PBR_brass", "PBR_ink"], col, smooth=40, parent=root)
    hands = []
    for nm_, L_, w, ang in (("hour", 0.055, 0.004, 202.0), ("minute", 0.085, 0.0028, 42.0)):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((-w, 0, -0.012), (w, 0, -0.012), (w * 0.5, 0, L_ * 0.8), (0, 0, L_), (-w * 0.5, 0, L_ * 0.8))]
        f = bm.faces.new(vs)
        ext = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)], vec=(0, -0.0012, 0))
        hd = obj(f"{name}_hand_{nm_}", bm, ["PBR_ink"], col, loc=(0, -D - 0.009 - (0.0015 if nm_ == "minute" else 0), cz), parent=root)
        hd.rotation_euler.y = math.radians(ang)
        hd["pivot"] = "rotate local Y (clockwise = +)"
        hands.append(hd)
    # pendulum: rod + brass bob; origin at the pivot
    bm = bmesh.new()
    box(bm, (-0.003, -0.002, -0.36), (0.003, 0.002, 0.0), 0)
    lathe(bm, [(0.0, -0.012), (0.04, -0.008), (0.048, 0.0), (0.04, 0.008), (0.0, 0.012)], 36, 1, c=(0, -0.36, 0), axis="Y")
    pend_bm = bm
    xform(pend_bm, [v for v in pend_bm.verts if v.co.y < -0.3], Matrix.Translation((0, 0.36, -0.36)))
    pend = obj(name + "_pendulum", pend_bm, ["PBR_brass", "PBR_brass"], col, loc=(0, -D * 0.45, -0.25), smooth=35, parent=root)
    pend["pivot"] = "rotate local Y; swing +-6 deg, period ~1 s"
    # glass door over the pendulum window
    bm = bmesh.new()
    box(bm, (-W / 2 + 0.02, -D - 0.006, -H + 0.03), (W / 2 - 0.02, -D - 0.002, -0.3), 0)
    face_text(bm, "REGULATOR", 0.022, 0.0, -D - 0.0065, -0.36, 1)
    obj(name + "_glass", bm, ["PBR_glass_dirty" if sfx == "" else "PBR_glass_clean", "PBR_brass"], col, parent=root)
    return root, pend, hands


# ------------------------------------------------------------------ 23 / 27. place setting: stew, bread, cutlery, glass
def _place_setting_data(col, rnd):
    """Builds the meshes once; returns {part: mesh} for linked duplicates."""
    out = {}
    bm = bmesh.new()
    prof = [(0.0, 0.0), (0.06, 0.0), (0.062, 0.007), (0.075, 0.009), (0.098, 0.03), (0.105, 0.036), (0.132, 0.041),
            (0.135, 0.044), (0.13, 0.046), (0.104, 0.04), (0.096, 0.034), (0.074, 0.015), (0.0, 0.013)]
    mis = [0] * 5 + [1, 1, 1] + [0] * 4
    lathe(bm, prof, 64, 0, mis=mis, cap=False)
    out["plate"] = (bm, ["PBR_ceramic", "PBR_ceramic_blue"], 35)
    # stew surface: wobbly disc inside the well
    bm = bmesh.new()
    rings = []
    for i in range(9):
        rr = 0.092 * i / 8
        ring = []
        for k in range(48 if i else 1):
            a = math.tau * k / 48
            z = 0.031 + 0.003 * math.sin(a * 3 + i) * (i / 8) - 0.002 * (i / 8) ** 2
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for k in range(48):
        bm.faces.new((rings[0][0], rings[1][k], rings[1][(k + 1) % 48]))
    for i in range(1, 8):
        for k in range(48):
            bm.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][(k + 1) % 48], rings[i][(k + 1) % 48]))
    for f in bm.faces:
        f.smooth = True
    out["stew"] = (bm, ["PBR_stew"], None)
    # chunks: potato, carrot, meat
    bm = bmesh.new()
    for _ in range(9):
        a, rr = rnd.uniform(0, math.tau), rnd.uniform(0, 0.07)
        s = rnd.uniform(0.008, 0.012)
        vs = sphere(bm, (0, 0, 0), s, 0, sc=(1.1, 0.95, 0.75), sub=1, jitter=0.12, rnd=rnd)
        xform(bm, vs, Matrix.Translation((rr * math.cos(a), rr * math.sin(a), 0.03)) @ Euler((rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), rnd.uniform(0, 3))).to_matrix().to_4x4())
    for _ in range(8):
        a, rr = rnd.uniform(0, math.tau), rnd.uniform(0, 0.075)
        vs = cyl(bm, (0, 0, -0.003), (0, 0, 0.003), rnd.uniform(0.008, 0.012), 14, 1)
        xform(bm, vs, Matrix.Translation((rr * math.cos(a), rr * math.sin(a), 0.034)) @ Euler((rnd.uniform(-.6, .6), rnd.uniform(-.6, .6), 0)).to_matrix().to_4x4())
    for _ in range(7):
        a, rr = rnd.uniform(0, math.tau), rnd.uniform(0, 0.07)
        sphere(bm, (rr * math.cos(a), rr * math.sin(a), 0.029), rnd.uniform(0.009, 0.013), 2, sc=(1.2, 0.9, 0.6), sub=2, jitter=0.18, rnd=rnd)
    out["chunks"] = (bm, ["PBR_potato", "PBR_carrot", "PBR_meat"], 30)
    # two slices of bread resting on the rim
    bm = bmesh.new()
    for j, (dx, rz) in enumerate(((0.12, 0.25), (0.14, 0.45))):
        pts = []
        for k in range(28):
            a = math.tau * k / 28
            x = 0.045 * math.cos(a)
            y = 0.04 * math.sin(a) + (0.012 * max(0.0, math.sin(a)) ** 2)
            pts.append((x, y))
        lo = [bm.verts.new((x, y, -0.006)) for x, y in pts]
        hi = [bm.verts.new((x, y, 0.006)) for x, y in pts]
        for k in range(28):
            f = bm.faces.new((lo[k], lo[(k + 1) % 28], hi[(k + 1) % 28], hi[k]))
            f.smooth = True
        bm.faces.new(hi)
        bm.faces.new(list(reversed(lo)))
        xform(bm, lo + hi, Matrix.Translation((dx, 0.05 + 0.02 * j, 0.052 + 0.006 * j)) @ Euler((0.18, -0.12, rz)).to_matrix().to_4x4())
    out["bread"] = (bm, ["PBR_bread"], 40)
    # cutlery: knife and spoon right, fork left
    bm = bmesh.new()
    box(bm, (0.165, -0.105, 0.0), (0.176, 0.0, 0.008), 0)                    # knife handle
    v = [bm.verts.new(p) for p in ((0.167, 0.0, 0.002), (0.176, 0.0, 0.002), (0.177, 0.11, 0.002), (0.169, 0.115, 0.002))]
    f = bm.faces.new(v)
    bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=bm.verts[-4:], vec=(0, 0, 0.0015))
    box(bm, (0.193, -0.1, 0.0), (0.201, 0.02, 0.004), 0)                     # spoon handle
    sphere(bm, (0.197, 0.055, 0.006), 0.022, 0, sc=(0.85, 1.6, 0.3), sub=2)
    box(bm, (-0.178, -0.1, 0.0), (-0.168, 0.03, 0.004), 0)                   # fork handle + head
    box(bm, (-0.181, 0.03, 0.0), (-0.165, 0.055, 0.004), 0)
    for k in range(4):
        x0 = -0.181 + k * 0.0045
        box(bm, (x0, 0.055, 0.0), (x0 + 0.0025, 0.095, 0.0035), 0)
    out["cutlery"] = (bm, ["PBR_chrome_clean"], 30)
    # tumbler + water
    bm = bmesh.new()
    lathe(bm, [(0.0, 0.0), (0.03, 0.0), (0.036, 0.11), (0.0335, 0.11), (0.0275, 0.006), (0.0, 0.006)], 40, 0, c=(0.12, 0.17, 0.0), cap=False)
    out["glass"] = (bm, ["PBR_glass_clean"], 35)
    bm = bmesh.new()
    lathe(bm, [(0.0, 0.006), (0.0277, 0.006), (0.032, 0.07), (0.0, 0.07)], 40, 0, c=(0.12, 0.17, 0.0))
    out["water"] = (bm, ["PBR_water"], 35)
    meshes = {}
    for k, (b, mats, sm) in out.items():
        o = obj("ps_" + k, b, mats, col, smooth=sm, bevel=0.0015 if k == "chunks" else 0.0)
        meshes[k] = o
    return meshes


def place_settings(col, spots, rnd, name="place"):
    """Linked duplicates of one place setting. spots: [(x, y, z, rot_z)]. Returns the root empties."""
    proto = _place_setting_data(col, rnd)
    roots = []
    for i, (x, y, z, rz) in enumerate(spots):
        root = empty(f"{name}_{i + 1}", col, (x, y, z), kind="CIRCLE", size=0.14)
        root.rotation_euler.z = rz
        for k, p in proto.items():
            d = p.copy()                                  # linked duplicate: shares the mesh
            d.name = f"{name}_{i + 1}_{k}"
            col.objects.link(d)
            d.parent = root
            for md in p.modifiers:
                pass
        roots.append(root)
        empty(f"FX_steam_{name}_{i + 1}", col, (0, 0, 0.06), parent=root, kind="CONE", size=0.05)
    for p in proto.values():
        bpy.data.objects.remove(p)
    return roots


# ------------------------------------------------------------------ 26. handheld meter reader
def meter_reader(col, loc=(0, 0, 0), name="meter_reader"):
    root = empty(name, col, loc, kind="ARROWS", size=0.08)
    W, H, D = 0.088, 0.19, 0.034
    bm = bmesh.new()
    box(bm, (-W / 2, -D / 2, -H / 2), (W / 2, D / 2, H / 2), 0)
    for sx in (-1, 1):                                       # rubber corner bumpers
        for sz in (-1, 1):
            box(bm, (sx * W / 2 - (0.012 if sx > 0 else -0.012) - 0.0, -D / 2 - 0.003, sz * H / 2 - (0.02 if sz > 0 else -0.02)),
                (sx * (W / 2 + 0.004), D / 2 + 0.003, sz * (H / 2 + 0.004)), 1)
    box(bm, (-W / 2 - 0.003, -D / 2 + 0.006, -0.05), (W / 2 + 0.003, D / 2 - 0.006, 0.02), 1)        # grip band
    box(bm, (-0.036, -D / 2 - 0.001, 0.005), (0.036, -D / 2 + 0.0005, 0.075), 2)                     # screen bezel
    for r_ in range(4):                                     # keypad 3 x 4
        for c_ in range(3):
            x, z = -0.024 + c_ * 0.024, -0.02 - r_ * 0.017
            box(bm, (x - 0.0085, -D / 2 - 0.004, z - 0.006), (x + 0.0085, -D / 2 + 0.001, z + 0.006), 3)
    for x in (-0.02, 0.02):                                 # soft keys
        box(bm, (x - 0.012, -D / 2 - 0.004, -0.004), (x + 0.012, -D / 2 + 0.001, 0.002), 4)
    box(bm, (-0.015, -0.01, H / 2), (0.015, 0.01, H / 2 + 0.012), 5)                                 # IR read head
    face_text(bm, "UTILITY  READ-3", 0.0062, 0.0, -D / 2 - 0.0011, 0.083, 6)
    for k, ch in enumerate("123456789*0#"):
        r_, c_ = divmod(k, 3)
        face_text(bm, ch, 0.007, -0.024 + c_ * 0.024, -D / 2 - 0.0042, -0.02 - r_ * 0.017 - 0.0015, 6)
    torus(bm, (0, 0, -H / 2 - 0.012), 0.008, 0.0022, 16, 6, 4, axis="Y")                         # lanyard loop
    obj(name + "_body", bm, ["PBR_plastic_yellow", "PBR_rubber", "PBR_plastic_dark", "PBR_rubber", "PBR_steel_dark",
                             "PBR_glass_dirty", "PBR_paint_white"], col, bevel=0.003, seg=3, smooth=35, parent=root)
    bm = bmesh.new()
    box(bm, (-0.032, -D / 2 - 0.0016, 0.009), (0.032, -D / 2 - 0.0011, 0.071), 0)
    scr = obj(name + "_screen", bm, ["EMIT_screen"], col, parent=root)
    scr["note"] = "EMIT_screen: put the reading here (image/emission); Emission Strength is 0 by default"
    return root


# ------------------------------------------------------------------ 29. torch
def torch(col, loc=(0, 0, 0), name="torch"):
    root = empty(name, col, loc, kind="ARROWS", size=0.06)
    bm = bmesh.new()
    prof = [(0.0, -0.11), (0.017, -0.11), (0.019, -0.105), (0.019, -0.085)]
    for k in range(14):                                  # knurled grip
        y = -0.08 + k * 0.007
        prof += [(0.0185, y), (0.0198, y + 0.0035)]
    prof += [(0.0185, 0.02), (0.0195, 0.03), (0.029, 0.05), (0.031, 0.08), (0.03, 0.082), (0.0, 0.082)]
    lathe(bm, prof, 32, 0, axis="Y")
    lathe(bm, [(0.0, -0.118), (0.014, -0.118), (0.016, -0.11), (0.0, -0.11)], 24, 1, axis="Y")     # rubber tail cap
    box(bm, (-0.006, -0.025, 0.017), (0.006, -0.005, 0.023), 1)                                  # switch
    obj(name + "_body", bm, ["PBR_steel_dark", "PBR_rubber"], col, smooth=40, parent=root)
    bm = bmesh.new()
    lathe(bm, [(0.0, 0.0805), (0.028, 0.0805), (0.028, 0.0815), (0.0, 0.0815)], 32, 0, axis="Y")
    lens = obj(name + "_lens", bm, ["EMIT_bulb"], col, parent=root)
    empty("LIGHT_torch", col, (0, 0.09, 0), parent=root, kind="SINGLE_ARROW", size=0.1).rotation_euler.x = math.radians(-90)
    return root


# ------------------------------------------------------------------ 30. printed floor plan
def floor_plan(col, loc=(0, 0, 0), name="floor_plan"):
    """A4 landscape sheet with a single-storey plan, labels, title block. Bend with the Simple Deform modifier."""
    W, H = 0.297, 0.21
    bm = bmesh.new()
    nx, ny = 30, 20
    vs = [[bm.verts.new((-W / 2 + W * i / nx, -H / 2 + H * j / ny, 0.0)) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    z = 0.0008

    def wall(x0, y0, x1, y1, t=0.0016):
        horiz = abs(x1 - x0) > abs(y1 - y0)
        L_ = abs(x1 - x0) if horiz else abs(y1 - y0)
        k = max(1, int(L_ / 0.008))
        a = min(x0, x1) if horiz else min(y0, y1)
        prev = None
        for i in range(k + 1):
            u = a + L_ * i / k
            pa = (u, y0 - t / 2, z) if horiz else (x0 - t / 2, u, z)
            pb = (u, y0 + t / 2, z) if horiz else (x0 + t / 2, u, z)
            cur = (bm.verts.new(pa), bm.verts.new(pb))
            if prev:
                f = bm.faces.new((prev[0], cur[0], cur[1], prev[1]) if horiz else (prev[1], cur[1], cur[0], prev[0]))
                f.material_index = 1
            prev = cur
    # plan footprint 0.2 x 0.13, origin offset left
    ox, oy, PW, PH = -0.125, -0.07, 0.2, 0.135
    wall(ox, oy, ox + PW, oy)
    wall(ox, oy + PH, ox + PW, oy + PH)
    wall(ox, oy, ox, oy + PH)
    wall(ox + PW, oy, ox + PW, oy + PH)
    wall(ox + 0.07, oy, ox + 0.07, oy + 0.05)                     # hall walls
    wall(ox + 0.07, oy + 0.065, ox + 0.07, oy + 0.09)
    wall(ox + 0.095, oy, ox + 0.095, oy + 0.09)
    wall(ox, oy + 0.09, ox + 0.055, oy + 0.09)
    wall(ox + 0.11, oy + 0.09, ox + PW, oy + 0.09)
    wall(ox + 0.14, oy, ox + 0.14, oy + 0.09)
    wall(ox + 0.14, oy + 0.045, ox + PW, oy + 0.045)
    for (txt, x, y, s) in (("KITCHEN", ox + 0.1, oy + 0.112, 0.0075), ("HALL", ox + 0.0825, oy + 0.03, 0.005),
                           ("LIVING", ox + 0.035, oy + 0.04, 0.0075), ("BED 1", ox + 0.17, oy + 0.022, 0.0065),
                           ("BED 2", ox + 0.17, oy + 0.067, 0.0065), ("BATH", ox + 0.118, oy + 0.06, 0.005),
                           ("PORCH", ox + 0.0825, oy - 0.012, 0.005)):
        text_mesh(bm, txt, s, Matrix.Translation((x, y, z)), 1)
    for i in range(10):                                                    # title block panel
        v4 = [bm.verts.new((0.085 + 0.0055 * i + dx, -0.095 + dy, z * 0.6)) for dx, dy in ((0, 0), (0.0055, 0), (0.0055, 0.19), (0, 0.19))]
        bm.faces.new(v4).material_index = 2
    for (txt, y, s) in (("14 ELM ROAD", 0.075, 0.0085), ("GROUND FLOOR PLAN", 0.06, 0.0055), ("SINGLE STOREY", 0.04, 0.0065),
                        ("SLAB ON GRADE", 0.02, 0.0055), ("NO BASEMENT", 0.0, 0.0075), ("SCALE 1:100", -0.03, 0.005),
                        ("DRAWN 1987", -0.045, 0.005), ("SHEET 1 OF 1", -0.08, 0.005)):
        text_mesh(bm, txt, s, Matrix.Translation((0.1125, y, z)), 1)
    o = obj(name, bm, ["PBR_paper_white", "PBR_ink", "PBR_paper_aged"], col, loc=loc)
    md = o.modifiers.new("Bend", "SIMPLE_DEFORM")
    md.deform_method, md.deform_axis, md.angle = "BEND", "Y", math.radians(18)
    o["rig"] = "animate modifiers['Bend'].angle (0..35 deg) for the paper flex"
    return o


# ------------------------------------------------------------------ 28. work gloves (metaball body, finger bones)
FINGERS = {  # name: (base x, base y, z, lengths, radius)
    "index": (-0.031, 0.093, 0.0, (0.046, 0.029, 0.023), 0.0112),
    "middle": (-0.010, 0.097, 0.0, (0.050, 0.032, 0.025), 0.0115),
    "ring": (0.011, 0.094, -0.001, (0.047, 0.030, 0.023), 0.011),
    "pinky": (0.030, 0.086, -0.003, (0.037, 0.023, 0.020), 0.0098),
}
THUMB = ((-0.040, 0.028, -0.008), Vector((-0.45, 0.8, -0.38)).normalized(), (0.042, 0.033, 0.028), 0.0125)

POSES = {   # per pose: finger curls (rad per joint), thumb (curl, swing), spread, wrist (pitch)
    "pose_torch": dict(curl=(1.25, 1.45, 0.9), thumb=(0.9, 0.5), spread=0.0, wrist=0.0),
    "pose_wipe": dict(curl=(0.1, 0.15, 0.1), thumb=(0.15, 0.1), spread=0.04, wrist=-0.15),
    "pose_push": dict(curl=(0.05, 0.05, 0.05), thumb=(0.1, -0.2), spread=0.12, wrist=-0.9),
    "pose_lift": dict(curl=(0.9, 1.3, 0.8), thumb=(0.4, 0.2), spread=0.0, wrist=0.2),
    "pose_plan": dict(curl=(0.55, 0.6, 0.35), thumb=(0.7, 0.55), spread=0.03, wrist=0.0),
    "pose_device": dict(curl=(1.05, 1.2, 0.7), thumb=(0.35, -0.05), spread=0.0, wrist=-0.2),
}


def glove(col, side="R", loc=(0, 0, 0)):
    s = 1 if side == "R" else -1
    nm = f"glove.{side}"
    mb = bpy.data.metaballs.new(nm + "_mb")
    mb.resolution = mb.render_resolution = 0.0032
    mb.threshold = 0.6

    def el(kind, co, r, half=0.0, quat=None, size=None):
        e = mb.elements.new(type=kind)
        e.co = Vector((co[0] * s, co[1], co[2]))
        e.radius = r
        if kind == "CAPSULE":
            e.size_x = half
        if kind == "ELLIPSOID":
            e.size_x, e.size_y, e.size_z = size
        if quat is not None:
            e.rotation = quat
        e.stiffness = 2.0
    el("ELLIPSOID", (0.0, 0.042, 0.0), 0.056, size=(0.92, 0.95, 0.42))
    el("ELLIPSOID", (-0.004, 0.074, -0.002), 0.05, size=(0.95, 0.42, 0.4))
    el("ELLIPSOID", (-0.03, 0.03, -0.006), 0.04, size=(0.7, 1.0, 0.6))                                 # thumb pad
    el("CAPSULE", (0.0, -0.04, 0.0), 0.05, half=0.05, quat=Quaternion((0, 0, 1), math.pi / 2))         # cuff
    bones = {}
    for fname, (bx, by, bz, lens, r) in FINGERS.items():
        p = Vector((bx, by, bz))
        segs = []
        for k, L_ in enumerate(lens):
            q = p + Vector((0, L_, 0))
            el("CAPSULE", ((p + q) / 2).to_tuple(), r * 1.6 * (1 - 0.06 * k), half=L_ / 2 + 0.002, quat=Quaternion((0, 0, 1), math.pi / 2))
            segs.append((p.copy(), q.copy()))
            p = q
        bones[fname] = segs
    (tb, td, tl, tr) = THUMB
    p = Vector(tb)
    segs = []
    for k, L_ in enumerate(tl):
        q = p + td * L_
        dq = Vector((td.x * s, td.y, td.z))
        el("CAPSULE", ((p + q) / 2).to_tuple(), tr * 1.6 * (1 - 0.06 * k), half=L_ / 2 + 0.002,
           quat=Vector((1, 0, 0)).rotation_difference(dq))
        segs.append((p.copy(), q.copy()))
        p = q
    bones["thumb"] = segs
    mo = bpy.data.objects.new(nm + "_mbobj", mb)
    bpy.context.scene.collection.objects.link(mo)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo)
    bpy.data.metaballs.remove(mb)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 1 if c.y < 0.004 else 0
        f.smooth = True
    # seams: a stitched band at the cuff edge and over the knuckles (material 2 = darker leather)
    for f in bm.faces:
        c = f.calc_center_median()
        if 0.004 <= c.y < 0.011 or (0.083 < c.y < 0.088 and c.z > 0):
            f.material_index = 2
    g = obj(nm, bm, ["PBR_glove_leather", "PBR_glove_canvas", "PBR_glove_leather"], col, loc=(0, 0, 0))
    g.data.materials[2] = MAT["PBR_glove_leather"]
    # armature
    arm = bpy.data.armatures.new(nm + "_rig")
    rig = bpy.data.objects.new(f"rig_hand.{side}", arm)
    (col if not isinstance(col, str) else bpy.data.collections[col]).objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    hand = eb.new(f"hand.{side}")
    hand.head, hand.tail = (0, -0.04, 0), (0, 0.06, 0)
    for fname, segs in bones.items():
        prev = hand
        for k, (a, b) in enumerate(segs):
            bn = eb.new(f"{fname}_{k + 1:02d}.{side}")
            bn.head = Vector((a.x * s, a.y, a.z))
            bn.tail = Vector((b.x * s, b.y, b.z))
            bn.roll = 0.0
            if fname == "thumb":
                bn.align_roll(Vector((-0.75 * s, 0.0, 0.65)))
            bn.parent = prev
            bn.use_connect = k > 0
            prev = bn
    bpy.ops.object.mode_set(mode="OBJECT")
    # weights: each vertex to its two nearest bone segments
    groups = {b.name: g.vertex_groups.new(name=b.name) for b in arm.bones}
    segs = [(b.name, b.head_local, b.tail_local) for b in arm.bones]

    def dist(p, a, b):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        return (p - (a + ab * t)).length
    for v in g.data.vertices:
        ds = sorted(((dist(v.co, a, b), n) for n, a, b in segs))[:2]
        w0 = 1.0 / max(ds[0][0], 1e-4) ** 4
        w1 = 1.0 / max(ds[1][0], 1e-4) ** 4
        tot = w0 + w1
        groups[ds[0][1]].add([v.index], w0 / tot, "REPLACE")
        groups[ds[1][1]].add([v.index], w1 / tot, "REPLACE")
    md = g.modifiers.new("Armature", "ARMATURE")
    md.object = rig
    g.parent = rig
    sub = g.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 0
    sub.render_levels = 1
    # pose actions
    rig.animation_data_create()
    for pname, P in POSES.items():
        act = bpy.data.actions.new(f"{pname}.{side}")
        act.use_fake_user = True
        rig.animation_data.action = act
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0, 0, 0)
        for fname in FINGERS:
            for k in range(3):
                pb = rig.pose.bones[f"{fname}_{k + 1:02d}.{side}"]
                pb.rotation_euler.x = -P["curl"][k]
            sp = {"index": -1, "middle": -0.3, "ring": 0.4, "pinky": 1.0}[fname] * P["spread"] * s
            rig.pose.bones[f"{fname}_01.{side}"].rotation_euler.z = sp
        for k in range(3):
            pb = rig.pose.bones[f"thumb_{k + 1:02d}.{side}"]
            pb.rotation_euler.x = -P["thumb"][0] * (1.0 if k else 0.6)
            if k == 0:
                pb.rotation_euler.z = P["thumb"][1] * s
        rig.pose.bones[f"hand.{side}"].rotation_euler.x = P["wrist"]
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=1)
    rig.animation_data.action = bpy.data.actions[f"pose_torch.{side}"]
    rig.location = loc
    return rig, g
