"""Z6: the meter reader's panel-van cab, built for the bodycam on the driver's chest (camera from the blockout:
eye at (-0.95, -13.05, 4.42), looking at the lap, up through the windscreen at the house, then right to the
passenger seat). Left-hand drive, cab faces +Y (the house). Generic van, no brand.

QA rules this file answers (user feedback): complete interior, wheel face toward the driver with the column
running forward/down into the dash, shaped seats (no boxes)."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import h1_common as C
import h1_heroes as Hh
from h1_common import MAT, box, cyl, empty, obj, sphere, torus, xform

Z0 = 3.0
VX, VY = -0.5, -13.0
ZF = Z0 + 0.6                                     # cab floor
XL, XR = VX - 0.95, VX + 0.95                     # inner door skins
DRV = -0.95                                       # driver centre line (x)
PAS = 0.05                                        # passenger centre line
SEAT_TOP = Z0 + 1.0                               # cushion top (fifth plate sits here)
YW = VY + 0.95                                    # windscreen base line (y)


def prism(bm, prof, x0, x1, mi=0):
    """Extrude a closed (y, z) profile along X from x0 to x1."""
    a = [bm.verts.new((x0, y, z)) for (y, z) in prof]
    b = [bm.verts.new((x1, y, z)) for (y, z) in prof]
    n = len(prof)
    for i in range(n):
        f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        f.material_index = mi
    for ring in (a[::-1], b):
        f = bm.faces.new(ring)
        f.material_index = mi
    return a + b


def materials():
    C.material("PBR_vinyl_seat", C.leather("#34312d", "#211f1c"), grime=0.5, dust=0.15, bump=0.5)
    C.material("PBR_headliner", C.fabric("#77736b", "#625e57", 1800.0), grime=0.6, dust=0.2)
    C.material("PBR_floor_mat", C.plastic("#161616", 0.8, 1.0), grime=0.7, dust=0.5)
    C.material("PBR_trim_grey", C.plastic("#4a4a47", 0.62, 0.6), grime=0.5, dust=0.3)
    C.material("PBR_tyre", C.plastic("#141414", 0.85, 1.0), grime=0.6, wet=0.6)
    C.material("PBR_mirror", C.flat("#d9dde0", 0.03, 0.01), metallic=1.0)
    C.material("PBR_cardboard", C.paper("#a2865f", 0.6), grime=0.3)


# ------------------------------------------------------------------ shell (outside + inside skins)
def shell(col):
    bm = bmesh.new()
    # floor pan, roof, bulkhead (with a small window), scuttle, header
    box(bm, (XL, VY - 0.6, Z0 + 0.32), (XR, YW + 0.05, ZF), 0)
    box(bm, (XL - 0.04, VY - 0.6, ZF + 1.45), (XR + 0.04, YW + 0.05, ZF + 1.52), 0)
    C.box(bm, (XL, VY - 0.66, ZF), (XR, VY - 0.6, ZF + 0.75), 0)
    C.box(bm, (XL, VY - 0.66, ZF + 1.15), (XR, VY - 0.6, ZF + 1.45), 0)
    C.box(bm, (XL, VY - 0.66, ZF + 0.75), (VX - 0.25, VY - 0.6, ZF + 1.15), 0)
    C.box(bm, (VX + 0.25, VY - 0.66, ZF + 0.75), (XR, VY - 0.6, ZF + 1.15), 0)
    box(bm, (XL - 0.04, YW - 0.3, ZF + 1.38), (XR + 0.04, YW - 0.12, ZF + 1.48), 0)           # windscreen header
    # doors (outer skin + window frame), A and B pillars
    for x, sg in ((XL, -1), (XR, 1)):
        xo = x + sg * 0.05
        box(bm, (min(x, xo), VY - 0.55, Z0 + 0.32), (max(x, xo), YW - 0.05, ZF + 0.62), 0)
        box(bm, (min(x, xo), VY - 0.62, ZF + 0.62), (max(x, xo), VY - 0.5, ZF + 1.45), 0)    # B pillar
        box(bm, (min(x, xo), VY - 0.5, ZF + 1.36), (max(x, xo), YW - 0.1, ZF + 1.45), 0)      # door frame top
        box(bm, (min(x, xo), YW - 0.16, ZF + 0.62), (max(x, xo), YW - 0.02, ZF + 1.45), 0)    # front frame (quarter post)
    # A pillars: raked boxes from the scuttle corners to the header
    for x in (XL - 0.02, XR + 0.02):
        p = bmesh.new()
        box(p, (-0.04, -0.05, 0.0), (0.04, 0.05, 0.86), 0)
        xform(p, p.verts, Matrix.Translation((x, YW - 0.02, ZF + 0.6)) @ Matrix.Rotation(math.radians(14), 4, "X"))
        C.merge_bm(bm, p)
        p.free()
    # bonnet: sloped nose + front wings + bumper
    prof = [(YW + 0.02, ZF + 0.6), (YW + 0.45, ZF + 0.5), (YW + 1.05, ZF + 0.32), (YW + 1.12, ZF + 0.12),
            (YW + 1.12, Z0 + 0.3), (YW + 0.02, Z0 + 0.3)]
    prism(bm, prof, XL - 0.05, XR + 0.05, 0)
    box(bm, (XL - 0.08, YW + 1.08, Z0 + 0.28), (XR + 0.08, YW + 1.2, Z0 + 0.48), 1)             # bumper
    obj("van_body", bm, ["PBR_van_paint", "PBR_trim_grey"], col, bevel=0.018, seg=3, smooth=35)
    # wheels (outside, mostly unseen; they ground the van in the wide house shot)
    wb = bmesh.new()
    for x in (XL - 0.02, XR + 0.02):
        for y in (YW + 0.55, VY - 1.9):
            torus(wb, (x, y, Z0 + 0.33), 0.25, 0.09, 32, 12, 0, axis="X")
            cyl(wb, (x - 0.06, y, Z0 + 0.33), (x + 0.06, y, Z0 + 0.33), 0.19, 24, 1)
    obj("van_wheels", wb, ["PBR_tyre", "PBR_steel_dark"], col, smooth=40)
    # rear body behind the cab (the cargo box), so nothing ends in the void behind the bulkhead
    rb = bmesh.new()
    box(rb, (XL - 0.05, VY - 2.8, Z0 + 0.32), (XR + 0.05, VY - 0.6, ZF + 1.6), 0)
    obj("van_cargo_box", rb, ["PBR_van_paint"], col, bevel=0.03, seg=3, smooth=35)
    # glass: windscreen (rain), side windows, bulkhead window
    g = bmesh.new()
    p = bmesh.new()
    box(p, (XL + 0.03, -0.004, 0.0), (XR - 0.03, 0.004, 0.83), 0)
    xform(p, p.verts, Matrix.Translation((0, YW + 0.005, ZF + 0.6)) @ Matrix.Rotation(math.radians(14), 4, "X"))
    C.merge_bm(g, p)
    p.free()
    obj("van_windscreen", g, ["PBR_windscreen_rain"], col)
    s = bmesh.new()
    for x in (XL - 0.025, XR + 0.025):
        box(s, (x - 0.003, VY - 0.5, ZF + 0.62), (x + 0.003, YW - 0.16, ZF + 1.36), 0)
    obj("van_side_glass", s, ["PBR_glass_wet"], col)
    s = bmesh.new()
    box(s, (VX - 0.25, VY - 0.635, ZF + 0.75), (VX + 0.25, VY - 0.625, ZF + 1.15), 0)
    obj("van_bulkhead_glass", s, ["PBR_glass_dirty"], col)


# ------------------------------------------------------------------ interior trim
def interior(col):
    # headliner + pillar trims
    h = bmesh.new()
    box(h, (XL + 0.01, VY - 0.58, ZF + 1.4), (XR - 0.01, YW - 0.28, ZF + 1.44), 0)
    obj("van_headliner", h, ["PBR_headliner"], col, bevel=0.015, seg=3, smooth=30)
    # floor mat with ribs
    m = bmesh.new()
    box(m, (XL + 0.02, VY - 0.55, ZF), (XR - 0.02, YW - 0.18, ZF + 0.01), 0)
    for k in range(14):
        y = VY - 0.5 + k * 0.1
        if y > YW - 0.22:
            break
        box(m, (DRV - 0.28, y, ZF + 0.01), (DRV + 0.28, y + 0.02, ZF + 0.016), 0)
        box(m, (PAS - 0.28, y, ZF + 0.01), (PAS + 0.28, y + 0.02, ZF + 0.016), 0)
    obj("van_floor_mat", m, ["PBR_floor_mat"], col, bevel=0.003, smooth=30)
    # door cards: panel, armrest, pull handle, window winder, lock knob, speaker grille
    for x, sg, nm in ((XL, 1, "L"), (XR, -1, "R")):
        d = bmesh.new()
        xi = x + sg * 0.012
        box(d, (min(x, xi), VY - 0.5, ZF + 0.02), (max(x, xi), YW - 0.12, ZF + 0.62), 0)
        xa = x + sg * 0.07
        box(d, (min(xi, xa), VY - 0.25, ZF + 0.4), (max(xi, xa), VY + 0.25, ZF + 0.46), 0)        # armrest
        box(d, (min(x, x + sg * 0.02), VY - 0.5, ZF + 0.58), (max(x, x + sg * 0.02), YW - 0.12, ZF + 0.64), 1)  # cap rail
        obj(f"van_doorcard_{nm}", d, ["PBR_trim_grey", "PBR_dash"], col, bevel=0.008, seg=2, smooth=30)
        k = bmesh.new()
        cyl(k, (xi, VY + 0.34, ZF + 0.5), (x + sg * 0.05, VY + 0.34, ZF + 0.5), 0.02, 16, 0)          # winder boss
        cyl(k, (x + sg * 0.05, VY + 0.34, ZF + 0.5), (x + sg * 0.05, VY + 0.42, ZF + 0.44), 0.008, 10, 0)
        cyl(k, (x + sg * 0.05, VY + 0.42, ZF + 0.44), (x + sg * 0.09, VY + 0.42, ZF + 0.44), 0.012, 10, 1)
        box(k, (min(xi, x + sg * 0.03), VY + 0.05, ZF + 0.52), (max(xi, x + sg * 0.03), VY + 0.2, ZF + 0.545), 0)  # pull
        cyl(k, (x + sg * 0.03, VY - 0.42, ZF + 0.62), (x + sg * 0.03, VY - 0.42, ZF + 0.68), 0.007, 10, 1)       # lock pin
        obj(f"van_door_hw_{nm}", k, ["PBR_chrome", "PBR_dash"], col, smooth=40)
        sp = bmesh.new()
        cyl(sp, (xi, VY + 0.6, ZF + 0.18), (xi + sg * 0.006, VY + 0.6, ZF + 0.18), 0.075, 28, 0)
        obj(f"van_speaker_{nm}", sp, ["PBR_rubber"], col, smooth=40)
        # side mirror (outside, seen through the side glass)
        mm = bmesh.new()
        box(mm, (-0.03, -0.09, -0.12), (0.03, 0.02, 0.12), 0)
        box(mm, (-0.02, -0.092, -0.1), (0.02, -0.088, 0.1), 1)
        xm = x - sg * 0.2
        xform(mm, mm.verts, Matrix.Translation((xm, YW - 0.2, ZF + 0.82)))
        cyl(mm, (x - sg * 0.05, YW - 0.2, ZF + 0.72), (xm, YW - 0.2, ZF + 0.74), 0.012, 10, 0)
        obj(f"van_side_mirror_{nm}", mm, ["PBR_dash", "PBR_mirror"], col, bevel=0.01, smooth=40)
    # sun visors (hinged on the header), rear-view mirror, dome light
    for x, nm in ((DRV, "L"), (PAS, "R")):
        piv = empty(f"van_visor_{nm}_hinge", col, (x, YW - 0.32, ZF + 1.37), kind="SINGLE_ARROW", size=0.06)
        piv["pivot"] = "rotate X: 0 stowed .. -80 deg down"
        v = bmesh.new()
        box(v, (-0.21, -0.2, -0.022), (0.21, 0.0, 0.0), 0)
        cyl(v, (-0.22, -0.01, -0.01), (0.22, -0.01, -0.01), 0.009, 10, 1)
        obj(f"van_visor_{nm}", v, ["PBR_headliner", "PBR_trim_grey"], col, bevel=0.01, seg=3, smooth=40, parent=piv)
    rm = bmesh.new()
    cyl(rm, (VX, YW - 0.3, ZF + 1.4), (VX, YW - 0.33, ZF + 1.3), 0.01, 10, 0)
    box(rm, (VX - 0.12, YW - 0.37, ZF + 1.24), (VX + 0.12, YW - 0.33, ZF + 1.31), 0)
    box(rm, (VX - 0.11, YW - 0.374, ZF + 1.245), (VX + 0.11, YW - 0.37, ZF + 1.305), 1)
    obj("van_rearview_mirror", rm, ["PBR_dash", "PBR_mirror"], col, bevel=0.008, smooth=40)
    dl = bmesh.new()
    box(dl, (VX - 0.08, VY - 0.1, ZF + 1.39), (VX + 0.08, VY + 0.02, ZF + 1.4), 0)
    obj("van_dome_light", dl, ["EMIT_bulb"], col, bevel=0.01, smooth=30)
    empty("LIGHT_van_dome", col, (VX, VY - 0.04, ZF + 1.35), kind="SPHERE", size=0.05)


# ------------------------------------------------------------------ dashboard (face at YW-0.33; the device in the lap sits at y -12.75)
DF = YW - 0.27


def dash(col):
    bm = bmesh.new()
    prof = [(YW + 0.02, ZF + 0.6), (YW - 0.14, ZF + 0.635), (DF + 0.02, ZF + 0.61), (DF, ZF + 0.57),
            (DF, ZF + 0.3), (DF + 0.08, ZF + 0.25), (YW - 0.05, ZF + 0.05), (YW, ZF), (YW + 0.02, ZF)]
    prism(bm, prof, XL + 0.012, XR - 0.012, 0)
    # gauge pod: a shallow cowl over the cluster, below the line of the wheel rim
    pod = [(DF + 0.02, ZF + 0.58), (DF - 0.04, ZF + 0.6), (DF - 0.06, ZF + 0.58), (DF - 0.02, ZF + 0.54)]
    prism(bm, pod, DRV - 0.2, DRV + 0.2, 0)
    box(bm, (VX - 0.12, DF - 0.3, ZF), (VX + 0.12, DF + 0.02, ZF + 0.32), 0)        # centre console
    obj("van_dash", bm, ["PBR_dash"], col, bevel=0.012, seg=3, smooth=35)
    g = bmesh.new()
    gr = bmesh.new()
    for (dx, dz, r) in ((-0.095, 0.0, 0.042), (0.03, 0.0, 0.048), (0.13, -0.01, 0.03)):
        c = Vector((DRV + dx, DF - 0.004, ZF + 0.515 + dz))
        cyl(g, c, c + Vector((0, -0.004, 0.0)), r, 28, 0)
        C.torus(gr, c + Vector((0, -0.006, 0)), r + 0.004, 0.004, 28, 6, 0, axis="Y")
    obj("van_gauges", g, ["EMIT_dash_lamp"], col, smooth=40)
    obj("van_gauge_rims", gr, ["PBR_chrome"], col, smooth=40)
    empty("LIGHT_van_dash", col, (DRV, DF - 0.08, ZF + 0.47), kind="SPHERE", size=0.08)
    r = bmesh.new()
    box(r, (VX - 0.1, DF - 0.012, ZF + 0.38), (VX + 0.1, DF, ZF + 0.44), 0)
    for k in range(2):
        cyl(r, (VX - 0.075 + 0.15 * k, DF - 0.012, ZF + 0.41), (VX - 0.075 + 0.15 * k, DF - 0.03, ZF + 0.41), 0.011, 14, 1)
    box(r, (VX - 0.05, DF - 0.014, ZF + 0.415), (VX + 0.05, DF - 0.012, ZF + 0.43), 2)
    obj("van_radio", r, ["PBR_trim_grey", "PBR_chrome", "EMIT_dash_lamp"], col, bevel=0.003, smooth=30)
    v = bmesh.new()
    for x in (XL + 0.1, VX - 0.06, VX + 0.06, XR - 0.1):
        box(v, (x - 0.06, DF - 0.008, ZF + 0.5), (x + 0.06, DF, ZF + 0.54), 0)
        for k in range(4):
            box(v, (x - 0.055, DF - 0.014, ZF + 0.505 + k * 0.009), (x + 0.055, DF - 0.006, ZF + 0.509 + k * 0.009), 1)
    obj("van_vents", v, ["PBR_rubber", "PBR_trim_grey"], col, smooth=30)
    gb = bmesh.new()
    box(gb, (PAS - 0.22, DF - 0.01, ZF + 0.33), (PAS + 0.22, DF, ZF + 0.47), 0)
    box(gb, (PAS - 0.03, DF - 0.017, ZF + 0.44), (PAS + 0.03, DF - 0.01, ZF + 0.455), 1)
    obj("van_glovebox", gb, ["PBR_dash", "PBR_chrome"], col, bevel=0.004, smooth=30)
    # clipboard with the route sheet + a paper cup on the dash top
    cb = bmesh.new()
    box(cb, (-0.12, -0.165, 0.0), (0.12, 0.165, 0.006), 0)
    box(cb, (-0.05, 0.13, 0.006), (0.05, 0.165, 0.02), 1)
    o = obj("van_clipboard", cb, ["PBR_cardboard", "PBR_chrome"], col, bevel=0.002, smooth=30,
            loc=(PAS + 0.1, YW - 0.16, ZF + 0.64))
    o.rotation_euler = (math.radians(3), 0, math.radians(12))
    ps = bmesh.new()
    box(ps, (-0.105, -0.14, 0.0), (0.105, 0.14, 0.002), 0)
    obj("van_route_sheet", ps, ["PBR_paper_white"], col, loc=(0, -0.01, 0.007), parent=o)
    cp = bmesh.new()
    C.lathe(cp, [(0.0, 0.0), (0.032, 0.0), (0.04, 0.11), (0.042, 0.112)], 24, 0, cap=False)
    cup = obj("van_coffee_cup", cp, ["PBR_paper_white"], col, smooth=40, loc=(VX, DF - 0.2, ZF + 0.32))
    cup.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.002


# ------------------------------------------------------------------ steering wheel (face -> driver, column -> dash)
WHEEL_C = Vector((DRV, -12.45, Z0 + 1.15))
WHEEL_TILT = 50.0                      # deg from vertical; local +Z = face normal = (0, -0.77, 0.64): back at the driver, up


def steering(col):
    c = WHEEL_C
    piv = empty("van_steering_wheel", col, c, kind="CIRCLE", size=0.2)
    piv.rotation_euler.x = math.radians(WHEEL_TILT)
    piv["pivot"] = "rotate local Z: steer"
    piv["qa"] = "face toward the driver, column forward/down into the dash (user feedback 2026-12-20)"
    w = bmesh.new()
    C.torus(w, (0, 0, 0), 0.19, 0.017, 48, 12, 0, axis="Z")
    for a in (-90.0, 20.0, 160.0):
        p = bmesh.new()
        box(p, (0.03, -0.02, -0.006), (0.175, 0.02, 0.006), 0)
        xform(p, p.verts, Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Translation((0, 0, -0.012)))
        C.merge_bm(w, p)
        p.free()
    cyl(w, (0, 0, -0.04), (0, 0, 0.01), 0.06, 28, 1)                      # hub; horn pad faces the driver (+Z)
    obj("van_steering_rim", w, ["PBR_rubber", "PBR_dash"], col, bevel=0.004, smooth=40, parent=piv)
    n = Vector((0, -math.sin(math.radians(WHEEL_TILT)), math.cos(math.radians(WHEEL_TILT))))
    end = c - n * 0.24                                                    # runs away from the driver into the dash face
    s = bmesh.new()
    cyl(s, c - n * 0.03, end, 0.028, 20, 0)
    cyl(s, c - n * 0.09, end, 0.05, 20, 0)                                # shroud
    obj("van_steering_column", s, ["PBR_dash"], col, smooth=40)
    st = bmesh.new()
    top = c - n * 0.11
    for sg in (-1, 1):
        cyl(st, top, top + Vector((sg * 0.15, -0.02, 0.01)), 0.007, 10, 0)
    obj("van_stalks", st, ["PBR_dash"], col, smooth=40)
    assert end.y > c.y and end.z < c.z, "steering column must run forward and down"


# ------------------------------------------------------------------ seats (bucket, bolstered, headrests, belts)
def seat(col, x, nm):
    y0 = VY - 0.36
    root = empty(f"van_seat_{nm}", col, (x, VY, 0), kind="PLAIN_AXES", size=0.2)
    c = bmesh.new()
    box(c, (-0.24, -0.34, SEAT_TOP - 0.13), (0.24, 0.16, SEAT_TOP - 0.01), 0)                       # cushion
    for sg in (-1, 1):
        box(c, (sg * 0.24 - (0.06 if sg > 0 else 0), -0.34, SEAT_TOP - 0.1),
            (sg * 0.24 + (0.06 if sg < 0 else 0), 0.14, SEAT_TOP + 0.04), 0)                       # side bolsters
    o = obj(f"van_seat_{nm}_cushion", c, ["PBR_vinyl_seat"], col, bevel=0.035, seg=4, smooth=40, parent=root, subsurf=1)
    o.location = (0, 0, 0)
    b = bmesh.new()
    box(b, (-0.24, -0.5, SEAT_TOP - 0.04), (0.24, -0.36, SEAT_TOP + 0.6), 0)                        # back
    for sg in (-1, 1):
        box(b, (sg * 0.24 - (0.055 if sg > 0 else 0), -0.48, SEAT_TOP + 0.05),
            (sg * 0.24 + (0.055 if sg < 0 else 0), -0.31, SEAT_TOP + 0.5), 0)                        # back bolsters
    bk = obj(f"van_seat_{nm}_back", b, ["PBR_vinyl_seat"], col, bevel=0.04, seg=4, smooth=40, parent=root, subsurf=1)
    # tuck-and-roll pleats: rolls front-to-back on the cushion, bottom-to-top on the back (reads as real vinyl)
    pl = bmesh.new()
    for k in range(5):
        x = -0.14 + k * 0.07
        cyl(pl, (x, -0.31, SEAT_TOP - 0.012), (x, 0.12, SEAT_TOP - 0.012), 0.026, 12, 0)
        cyl(pl, (x, -0.352, SEAT_TOP + 0.04), (x, -0.352, SEAT_TOP + 0.55), 0.024, 12, 0)
    for o_ in pl.verts:
        o_.co.z -= 0.0 if o_.co.y > -0.33 else 0.0
    obj(f"van_seat_{nm}_pleats", pl, ["PBR_vinyl_seat"], col, smooth=40, parent=root)
    hr = bmesh.new()
    box(hr, (-0.13, -0.47, SEAT_TOP + 0.68), (0.13, -0.4, SEAT_TOP + 0.86), 0)
    for v_ in hr.verts:                                   # taper the top: a pad, not a brick
        if v_.co.z > SEAT_TOP + 0.8:
            v_.co.x *= 0.8
    obj(f"van_seat_{nm}_headrest", hr, ["PBR_vinyl_seat"], col, bevel=0.035, seg=4, smooth=40, parent=root, subsurf=1)
    p = bmesh.new()
    for sg in (-1, 1):
        cyl(p, (sg * 0.07, -0.44, SEAT_TOP + 0.55), (sg * 0.07, -0.44, SEAT_TOP + 0.72), 0.006, 10, 0)
    box(p, (-0.2, -0.3, Z0 + 0.62), (0.2, 0.1, SEAT_TOP - 0.13), 1)                                    # base + runners
    obj(f"van_seat_{nm}_frame", p, ["PBR_chrome", "PBR_steel_dark"], col, bevel=0.004, smooth=40, parent=root)
    return root


def belts(col):
    # passenger belt hanging unworn from the B pillar to the floor buckle; driver's is worn (unseen by a chest cam)
    xb = XR - 0.03
    pts = [Vector((xb, VY - 0.55, ZF + 1.25)), Vector((xb - 0.03, VY - 0.52, ZF + 0.9)), Vector((xb - 0.05, VY - 0.45, ZF + 0.5)),
           Vector((xb - 0.07, VY - 0.38, ZF + 0.25))]
    bm = bmesh.new()
    prev = None
    for p in pts:
        a, b = bm.verts.new(p + Vector((0, -0.024, 0))), bm.verts.new(p + Vector((0, 0.024, 0)))
        if prev:
            bm.faces.new((prev[0], prev[1], b, a))
        prev = (a, b)
    o = obj("van_belt_passenger", bm, ["PBR_seat_fabric"], col, smooth=0)
    o.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.002
    k = bmesh.new()
    box(k, (xb - 0.03, VY - 0.56, ZF + 1.22), (xb + 0.01, VY - 0.52, ZF + 1.3), 0)
    box(k, (PAS - 0.3, VY - 0.33, SEAT_TOP - 0.06), (PAS - 0.26, VY - 0.27, SEAT_TOP + 0.04), 1)
    obj("van_belt_hardware", k, ["PBR_chrome", "PBR_dash"], col, bevel=0.003, smooth=30)


def controls(col):
    k = bmesh.new()
    # gear stick on the console, with a rubber gaiter and a ball knob
    g = Vector((VX, YW - 0.55, ZF + 0.32))
    C.lathe(k, [(0.06, 0.0), (0.05, 0.03), (0.03, 0.06), (0.012, 0.08)], 20, 1, c=g, cap=False)
    cyl(k, g, g + Vector((0.0, -0.06, 0.28)), 0.009, 12, 0)
    sphere(k, g + Vector((0.0, -0.065, 0.3)), 0.025, 2, sub=2)
    # handbrake lever beside the driver seat
    hb = Vector((VX - 0.08, VY - 0.1, ZF + 0.12))
    box(k, (hb.x - 0.02, hb.y - 0.12, ZF), (hb.x + 0.02, hb.y + 0.12, hb.z), 1)
    cyl(k, hb + Vector((0, 0.1, 0)), hb + Vector((0, -0.12, 0.12)), 0.014, 12, 2)
    # three pedals in the driver footwell
    for i, dx in enumerate((-0.12, 0.0, 0.13)):
        p = Vector((DRV + dx, YW - 0.24, ZF + 0.1))
        cyl(k, p + Vector((0, 0.1, 0.2)), p, 0.009, 10, 0)
        box(k, (p.x - 0.04, p.y - 0.01, p.z - 0.04), (p.x + 0.04, p.y + 0.01, p.z + 0.04), 1)
    obj("van_controls", k, ["PBR_chrome", "PBR_rubber", "PBR_dash"], col, bevel=0.003, smooth=40)


def wipers(col):
    for i, x in enumerate((VX - 0.62, VX + 0.18)):
        piv = empty(f"van_wiper_{i + 1}_pivot", col, (x, YW + 0.03, ZF + 0.62), kind="SINGLE_ARROW", size=0.08)
        piv.rotation_euler.x = math.radians(14)
        piv["pivot"] = "rotate local Y: 0 parked .. -1.9 rad sweep; period ~1.4 s"
        bm = bmesh.new()
        box(bm, (0.0, 0.0, -0.006), (0.55, 0.012, 0.006), 0)
        box(bm, (0.04, -0.012, -0.004), (0.66, 0.0, 0.004), 1)
        cyl(bm, (0.0, 0.0, 0.0), (0.0, 0.03, 0.0), 0.016, 12, 0)
        obj(f"van_wiper_{i + 1}", bm, ["PBR_steel_dark", "PBR_rubber"], col, smooth=30, parent=piv)


def van(col):
    materials()
    shell(col)
    interior(col)
    dash(col)
    steering(col)
    seat(col, DRV, "driver")
    seat(col, PAS, "passenger")
    belts(col)
    controls(col)
    wipers(col)
    empty("FX_rain_windscreen", col, (VX, YW + 0.1, ZF + 1.0), kind="CUBE", size=0.9)
    empty("FX_rain_van_outside", col, (VX, VY + 4.5, Z0 + 2.0), kind="CUBE", size=2.5)
    roots = Hh.place_settings(col, [(PAS, VY - 0.08, SEAT_TOP - 0.012, math.pi)], random.Random(9), name="fifth_plate")
    for o in list(roots[0].children):
        if any(k in o.name for k in ("cutlery", "glass", "water")):
            bpy.data.objects.remove(o)
    return roots[0]
