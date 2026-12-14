"""Tock, the hero kohaku koi (channel mascot), plus sanke and orange repaints of the same mesh and rig.

Conventions match toonreel.koi: fish points along +X, back up (+Z), body length L = 0.6 m, origin at the body
centre. One mesh object per fish (body, fins, eyes, barbels, mouth as islands of one mesh), skinned to one
armature. Weights are computed in code (no automatic weights: thin fins break heat weighting).

Collections: char_koi_tock, char_koi_sanke, char_koi_orange. Armatures: rig_tock, rig_sanke, rig_orange.
Bones: root > spine_01 (head) ... spine_07 (tail base) > tail_top / tail_mid / tail_bot;
       pec_1/2.L/R, pelvic.L/R, dorsal_1/2, anal.   Yaw = bone local Z, pitch = bone local X.
Actions (NLA-ready, each ends on a held pose): swim_cycle (24 f loop), glide, leap.
Material slots: toon_koi_white, toon_koi_red, toon_koi_black, toon_koi_fin, toon_koi_eye, toon_koi_glint, toon_koi_mouth.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

L = 0.6
NX, NA = 96, 36          # body sections along x, verts around

COLS = {"koi_white": "#f5f3ee", "koi_red": "#d7262e", "koi_black": "#1e1d22", "koi_fin": "#f3e6d6",
        "koi_eye": "#16151a", "koi_glint": "#ffffff", "koi_mouth": "#d99a92", "koi_orange": "#ff7a2f",
        "koi_orange_fin": "#ffb070", "koi_fin_tip": "#fdfaf6", "koi_orange_tip": "#ffd2a6",
        "koi_ogon": "#f2a33a", "koi_ogon_fin": "#f7c46a", "koi_ogon_tip": "#fde3a6"}
SLOTS = ["koi_white", "koi_red", "koi_black", "koi_fin", "koi_eye", "koi_glint", "koi_mouth", "koi_fin_tip"]
W, R, B, FIN, EYE, GLINT, MOUTH, TIP = range(8)


def hex_rgba(h):
    h = h.lstrip("#")
    return [(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)] + [1.0]


def mat(key, hexcol=None):
    name = "toon_" + key
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    c = hexcol or COLS[key]
    m.diffuse_color = hex_rgba(c)
    m["toon_color"] = c
    return m


# ------------------------------------------------------------------ body shape
def body_hw(u):
    """half-height, half-width at u (0 = tail end of body, 1 = snout), in metres"""
    s = math.sin(math.pi * min(1.0, u ** 0.85)) ** 0.62
    head = math.sqrt(max(0.0, 1 - max(0.0, (u - 0.86) / 0.14) ** 2))      # rounded blunt snout
    h = L * (0.028 + 0.112 * s) * (head if u > 0.86 else 1.0)
    w = h * (0.74 + 0.18 * u)                                              # head rounder than flank
    return h, w


def body_centre_z(u):
    return L * 0.012 * math.sin(math.pi * u)                               # back slightly arched


def body_pos(u, a):
    """surface point at u (0 tail .. 1 snout) and angle a (0 = top, pi = belly)"""
    h, w = body_hw(u)
    ca, sa = math.cos(a), math.sin(a)
    belly = 0.85 if ca < 0 else 1.0                       # flatter belly
    hump = 1.0 + (0.16 * math.exp(-((u - 0.66) / 0.14) ** 2) if ca > 0 else 0.0)
    return ((u - 0.5) * L, w * sa, body_centre_z(u) + h * ca * belly * hump)


def build_mesh(name, rnd, pattern):
    bm = bmesh.new()
    rings = []
    for i in range(NX + 1):
        u = i / NX
        x = (u - 0.5) * L
        h, w = body_hw(u)
        zc = body_centre_z(u)
        rings.append([bm.verts.new(body_pos(u, math.tau * j / NA)) for j in range(NA)])
    tip = bm.verts.new((L * 0.5 + 0.004, 0, body_centre_z(1) - 0.01 * L))
    tail_cap = bm.verts.new((-L * 0.5 - 0.002, 0, body_centre_z(0)))
    faces = []
    for i in range(NX):
        for j in range(NA):
            k = (j + 1) % NA
            faces.append((bm.faces.new((rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j])), i, j))
    for j in range(NA):
        k = (j + 1) % NA
        faces.append((bm.faces.new((rings[NX][j], rings[NX][k], tip)), NX, j))
        faces.append((bm.faces.new((rings[0][k], rings[0][j], tail_cap)), 0, j))

    # Paint the pattern by face: blobs in (u, angle-from-top) space with a wobbly edge
    blobs = []
    if pattern in ("kohaku", "sanke"):
        blobs = [(0.90, 0.0, 0.10, 0.9)]                                  # head cap
        for _ in range(rnd.randint(2, 3)):
            blobs.append((rnd.uniform(0.25, 0.72), rnd.uniform(-0.4, 0.4), rnd.uniform(0.09, 0.14), rnd.uniform(0.9, 1.3)))
    sumi = []
    if pattern == "sanke":
        sumi = [(rnd.uniform(0.2, 0.75), rnd.uniform(-0.9, 0.9), rnd.uniform(0.03, 0.05), 0.6) for _ in range(5)]

    def field(bl, u, a):
        return max((math.exp(-(((u - bu) / bs) ** 2 + ((a - ba) / bw) ** 2)) for bu, ba, bs, bw in bl), default=0)

    for f, i, j in faces:
        u = min(1.0, (i + 0.5) / NX)
        a = math.tau * (j + 0.5) / NA
        a = (a + math.pi) % math.tau - math.pi                # -pi..pi, 0 on top
        wob = 0.12 * math.sin(u * 37 + a * 5) * math.cos(u * 23 - a * 3)
        if pattern == "orange":
            f.material_index = R
        elif abs(a) < 1.75 and field(blobs, u, a) + wob > 0.5:
            f.material_index = R
        else:
            f.material_index = W
        if sumi and abs(a) < 1.9 and field(sumi, u, a) + wob > 0.55:
            f.material_index = B
        f.smooth = True

    # Smooth the patch outlines: slide every vertex on a colour border onto the pattern's iso-line, so the
    # edges follow a curve instead of the face-grid staircase.
    def val(bl, thr, u, a):
        a = (a + math.pi) % math.tau - math.pi
        return field(bl, u, a) + 0.12 * math.sin(u * 37 + a * 5) * math.cos(u * 23 - a * 3) - thr

    du, da = 1.0 / NX, math.tau / NA
    if pattern != "orange":
        for i in range(1, NX):
            for j in range(NA):
                v = rings[i][j]
                mats = {f.material_index for f in v.link_faces}
                if len(mats) < 2:
                    continue
                bl, thr = (sumi, 0.55) if B in mats else (blobs, 0.5)
                u, a = i / NX, math.tau * j / NA
                for _ in range(4):                       # Newton steps in grid units
                    g0 = val(bl, thr, u, a)
                    gu = (val(bl, thr, u + du * 0.1, a) - val(bl, thr, u - du * 0.1, a)) / 0.2
                    ga = (val(bl, thr, u, a + da * 0.1) - val(bl, thr, u, a - da * 0.1)) / 0.2
                    n2 = gu * gu + ga * ga
                    if n2 < 1e-9:
                        break
                    u += -g0 * gu / n2 * du
                    a += -g0 * ga / n2 * da
                ou, oa = (u - i / NX) / du, (a - math.tau * j / NA) / da
                m = math.hypot(ou, oa)
                if m > 0.5:                              # never move more than half a cell: no folded faces
                    ou, oa = ou * 0.5 / m, oa * 0.5 / m
                v.co = body_pos(i / NX + ou * du, math.tau * j / NA + oa * da)

    # Mouth: a small soft ring on the underside of the snout
    hm, wm = body_hw(0.985)
    res = bmesh.ops.create_circle(bm, segments=12, radius=0.013 * L, cap_ends=True)
    for v in res["verts"]:
        v.co = Matrix.Rotation(math.radians(70), 3, "Y") @ v.co + Vector((0.5 * L - 0.006, 0, body_centre_z(1) - 0.05 * L))
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = MOUTH

    # Eyes with a glint
    ue = 0.88
    he, we = body_hw(ue)
    for s in (-1, 1):
        c = Vector(((ue - 0.5) * L, s * we * 0.9, body_centre_z(ue) + 0.25 * he))
        res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.026 * L)
        for v in res["verts"]:
            v.co += c
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index, f.smooth = EYE, True
        res = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.008 * L)
        for v in res["verts"]:
            v.co += c + Vector((0.012 * L, s * 0.017 * L, 0.012 * L))
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = GLINT

    # Barbels: two pairs of short tapered feelers at the corners of the mouth
    for s in (-1, 1):
        for (dz, ln, ang) in ((-0.035, 0.07, 35), (-0.05, 0.045, 55)):
            base = Vector((0.49 * L, s * 0.03 * L, body_centre_z(1) + dz * L))
            d = Vector((math.cos(math.radians(ang)) * 0.3, s * math.sin(math.radians(ang)), -0.5)).normalized()
            prev = None
            for k in range(4):
                p = base + d * ln * L * k / 3
                r = 0.0038 * L * (1 - 0.6 * k / 3)
                ring = [bm.verts.new(p + Vector((0, r * math.cos(t), r * math.sin(t)))) for t in [math.tau * q / 5 for q in range(5)]]
                if prev:
                    for q in range(5):
                        f = bm.faces.new((prev[q], prev[(q + 1) % 5], ring[(q + 1) % 5], ring[q]))
                        f.material_index = MOUTH
                prev = ring

    # Fins: flowing butterfly fins as subdivided sheets, so bones can bend them along their length
    fins = {}

    def sheet(tag, root, along, out, length, width_fn, nl=12, nw=6, droop=0.0, scallop=0.0):
        vs = []
        normal = along.cross(out).normalized()
        for i in range(nl + 1):
            t = i / nl
            wdt = width_fn(t) * math.sqrt(max(0.0, 1 - t ** 5))           # rounded tip
            row = []
            for k in range(nw + 1):
                s = k / nw - 0.5
                tip_round = 1 - 0.35 * (2 * abs(s)) ** 3                   # outer corners trail less
                edge = scallop * math.sin(s * math.pi * 5) * t ** 2
                ripple = normal * (0.012 * L * t * t * math.sin(s * 4 + t * 3))   # soft wave, not a flat card
                p = root + along * (length * t * tip_round + edge) + out * (wdt * s) + Vector((0, 0, -droop * t * t)) + ripple
                row.append(bm.verts.new(p))
            vs.append(row)
        for i in range(nl):
            for k in range(nw):
                f = bm.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
                f.material_index = TIP if i >= nl * 0.7 else FIN
                f.smooth = True
        fins[tag] = (root.copy(), along.copy(), length, [v for row in vs for v in row])

    for s, side in ((1, "L"), (-1, "R")):
        hp, wp = body_hw(0.74)
        root = Vector((0.24 * L, s * wp * 0.8, body_centre_z(0.74) - 0.55 * hp))
        along = Vector((-0.75, s * 0.45, -0.5)).normalized()
        out = Vector((0.6, 0.35 * s, 0.5)).normalized()
        sheet("pec." + side, root, along, out, 0.34 * L, lambda t: 0.05 * L + 0.17 * L * math.sin(min(1, t * 1.2) * math.pi / 2),
              droop=0.04 * L, scallop=0.015 * L)
        hv, wv = body_hw(0.5)
        root = Vector((0.0, s * wv * 0.45, body_centre_z(0.5) - 0.9 * hv))
        along = Vector((-0.8, s * 0.3, -0.5)).normalized()
        sheet("pelvic." + side, root, along, Vector((0.5, 0, 0.85)).normalized(), 0.2 * L,
              lambda t: 0.04 * L + 0.09 * L * math.sin(min(1, t * 1.3) * math.pi / 2), nl=8, nw=4, scallop=0.01 * L, droop=0.02 * L)
    # Dorsal: long flowing fin along the back, its tip trailing past the tail base
    vs = []
    nl, nh = 18, 5
    for i in range(nl + 1):
        t = i / nl
        x = 0.16 * L - 0.5 * L * t
        u = x / L + 0.5
        h, _w = body_hw(max(0.0, u))
        base_z = body_centre_z(max(0.0, u)) + h * 0.92
        height = L * (0.02 + 0.14 * math.sin(min(1.0, t * 1.1) * math.pi * 0.6)) * math.sqrt(max(0.0, 1 - max(0.0, t - 0.8) / 0.2 * 0.6))
        row = []
        for k in range(nh + 1):
            q = k / nh
            row.append(bm.verts.new((x - 0.14 * L * q * t, 0.01 * L * q * q * math.sin(t * 5), base_z + height * q + 0.006 * L * math.sin(i * 1.1) * q * q)))
        vs.append(row)
    for i in range(nl):
        for k in range(nh):
            f = bm.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
            f.material_index, f.smooth = (TIP if k >= nh - 1 else FIN), True
    fins["dorsal"] = (Vector((0.16 * L, 0, 0)), Vector((-1, 0, 0)), 0.62 * L, [v for row in vs for v in row])
    # Anal fin
    ha, _wa = body_hw(0.27)
    sheet("anal", Vector((-0.23 * L, 0, body_centre_z(0.27) - 0.85 * ha)), Vector((-0.75, 0, -0.66)).normalized(),
          Vector((0.66, 0, -0.75)).normalized(), 0.17 * L, lambda t: 0.05 * L + 0.06 * L * math.sin(min(1, t * 1.3) * math.pi / 2),
          nl=8, nw=4, scallop=0.01 * L)
    # Tail: long butterfly fan, forked, scalloped trailing edge
    vs = []
    nl, nf = 16, 14
    for i in range(nl + 1):
        t = i / nl
        row = []
        for k in range(nf + 1):
            s = k / nf * 2 - 1                                        # -1 bottom lobe .. +1 top lobe
            spread = 0.04 * L + 0.30 * L * t ** 0.9
            fork = 0.10 * L * t * (1 - abs(s)) ** 1.5                 # centre trails less: the fork
            length = (0.48 * L * t - fork) * (1 - 0.22 * abs(s) ** 4) + 0.012 * L * math.sin(k * 1.7) * t ** 2
            sway = 0.025 * L * t * t * math.sin(s * 2.2)
            row.append(bm.verts.new((-0.49 * L - length, sway, body_centre_z(0) + s * spread * 0.5 - 0.02 * L * t * t)))
        vs.append(row)
    for i in range(nl):
        for k in range(nf):
            f = bm.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
            f.material_index, f.smooth = (TIP if i >= nl * 0.72 else FIN), True
    fins["tail"] = (Vector((-0.49 * L, 0, 0)), Vector((-1, 0, 0)), 0.48 * L, [v for row in vs for v in row])

    me = bpy.data.meshes.new(name + "_mesh")
    bm.normal_update()
    vid = {}
    bm.verts.index_update()
    for tag, (_r, _a, _l, vlist) in fins.items():
        vid[tag] = [v.index for v in vlist]
    bm.to_mesh(me)
    bm.free()
    return me, vid


# ------------------------------------------------------------------ rig
SPINE_X = [0.5, 0.30, 0.15, 0.0, -0.13, -0.26, -0.38, -0.5]      # joints, in body lengths (head tip -> tail base)


def build_rig(name):
    arm = bpy.data.armatures.new(name + "_data")
    rig = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    root = eb.new("root")
    root.head, root.tail = (0, 0, -0.25 * L), (0.15 * L, 0, -0.25 * L)
    prev = root
    for i in range(7):
        b = eb.new(f"spine_{i + 1:02d}")
        zc0 = body_centre_z(SPINE_X[i] + 0.5)
        zc1 = body_centre_z(SPINE_X[i + 1] + 0.5)
        b.head, b.tail = (SPINE_X[i] * L, 0, zc0), (SPINE_X[i + 1] * L, 0, zc1)
        b.roll = 0
        b.parent = prev
        b.use_connect = i > 0
        prev = b
    for nm, dz in (("tail_top", 0.13), ("tail_mid", 0.0), ("tail_bot", -0.13)):
        b = eb.new(nm)
        b.head, b.tail = (-0.5 * L, 0, 0), (-0.95 * L, 0, dz * L)
        b.parent = eb["spine_07"]
    for s, side in ((1, "L"), (-1, "R")):
        hp, wp = body_hw(0.74)
        r = Vector((0.24 * L, s * wp * 0.8, body_centre_z(0.74) - 0.55 * hp))
        d = Vector((-0.55, s * 0.7, -0.45)).normalized() * 0.36 * L
        b1 = eb.new("pec_1." + side)
        b1.head, b1.tail = r, r + d * 0.5
        b1.parent = eb["spine_02"]
        b2 = eb.new("pec_2." + side)
        b2.head, b2.tail = r + d * 0.5, r + d
        b2.parent, b2.use_connect = b1, True
        hv, wv = body_hw(0.5)
        r = Vector((0.0, s * wv * 0.45, body_centre_z(0.5) - 0.9 * hv))
        b = eb.new("pelvic." + side)
        b.head, b.tail = r, r + Vector((-0.7, s * 0.35, -0.6)).normalized() * 0.2 * L
        b.parent = eb["spine_04"]
    zt = body_hw(0.66)[0] + body_centre_z(0.66)
    d1 = eb.new("dorsal_1")
    d1.head, d1.tail = (0.16 * L, 0, zt), (-0.1 * L, 0, zt + 0.08 * L)
    d1.parent = eb["spine_03"]
    d2 = eb.new("dorsal_2")
    d2.head, d2.tail = d1.tail, (-0.46 * L, 0, zt + 0.06 * L)
    d2.parent, d2.use_connect = d1, True
    an = eb.new("anal")
    an.head, an.tail = (-0.23 * L, 0, -0.08 * L), (-0.35 * L, 0, -0.18 * L)
    an.parent = eb["spine_06"]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def skin(obj, rig, vid):
    """Hand-computed weights: body blends between neighbouring spine bones along x; fins ride their own bones."""
    groups = {b.name: obj.vertex_groups.new(name=b.name) for b in rig.data.bones if b.name != "root"}
    mids = [((SPINE_X[i] + SPINE_X[i + 1]) / 2 * L, f"spine_{i + 1:02d}") for i in range(7)]
    fin_v = set(v for vl in vid.values() for v in vl)
    for v in obj.data.vertices:
        if v.index in fin_v:
            continue
        x = v.co.x
        if x >= mids[0][0]:
            groups[mids[0][1]].add([v.index], 1.0, "REPLACE")
            continue
        if x <= mids[-1][0]:
            groups[mids[-1][1]].add([v.index], 1.0, "REPLACE")
            continue
        for (x0, b0), (x1, b1) in zip(mids, mids[1:]):
            if x1 <= x <= x0:
                t = (x0 - x) / (x0 - x1)
                groups[b0].add([v.index], 1 - t, "REPLACE")
                groups[b1].add([v.index], t, "REPLACE")
                break
    me = obj.data

    def chain(tag, bones, parent):
        vl = vid[tag]
        pts = [me.vertices[i].co for i in vl]
        r = rig.data.bones[bones[0]].head_local
        far = max((p - r).length for p in pts) or 1
        for i in vl:
            t = (me.vertices[i].co - r).length / far
            if t < 0.15:                                     # root blends into the body bone: no tear at the seam
                groups[parent].add([i], 1 - t / 0.15, "REPLACE")
                groups[bones[0]].add([i], t / 0.15, "REPLACE")
            elif len(bones) == 1 or t < 0.45:
                groups[bones[0]].add([i], 1.0, "REPLACE")
            elif t < 0.6:
                k = (t - 0.45) / 0.15
                groups[bones[0]].add([i], 1 - k, "REPLACE")
                groups[bones[1]].add([i], k, "REPLACE")
            else:
                groups[bones[1]].add([i], 1.0, "REPLACE")

    for side in ("L", "R"):
        chain("pec." + side, ["pec_1." + side, "pec_2." + side], "spine_02")
        chain("pelvic." + side, ["pelvic." + side], "spine_04")
    chain("dorsal", ["dorsal_1", "dorsal_2"], "spine_03")
    chain("anal", ["anal"], "spine_06")
    # Tail fan: weight by height across the fan (top/mid/bottom lobes), root blends into spine_07
    for i in vid["tail"]:
        co = me.vertices[i].co
        t = min(1.0, (-0.49 * L - co.x) / (0.48 * L))
        s = max(-1.0, min(1.0, co.z / (0.17 * L * max(0.2, t))))
        wt = max(0.0, s)
        wb = max(0.0, -s)
        wm = 1 - wt - wb
        k = min(1.0, t / 0.2)
        groups["spine_07"].add([i], 1 - k, "REPLACE")
        groups["tail_top"].add([i], wt * k, "REPLACE")
        groups["tail_mid"].add([i], wm * k, "REPLACE")
        groups["tail_bot"].add([i], wb * k, "REPLACE")
    md = obj.modifiers.new("Armature", "ARMATURE")
    md.object = rig


# ------------------------------------------------------------------ actions
AMP = [0.02, 0.04, 0.07, 0.10, 0.14, 0.18, 0.22]      # yaw amplitude per spine bone, head -> tail (radians)


def set_rot(pb, x=0.0, z=0.0):
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (x, 0.0, z)


def key_pose(rig, f):
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_euler", frame=f)


def make_actions(rig):
    acts = {}
    ad = rig.animation_data_create()
    # swim_cycle: travelling wave head -> tail, fins follow with lag; frame 1 == frame 25
    act = bpy.data.actions.new("swim_cycle")
    ad.action = act
    P = 24
    for f in range(1, P + 2, 2):
        ph = math.tau * (f - 1) / P
        for i in range(7):
            set_rot(rig.pose.bones[f"spine_{i + 1:02d}"], z=AMP[i] * math.sin(ph - 0.75 * i))
        for k, nm in enumerate(("tail_top", "tail_mid", "tail_bot")):
            set_rot(rig.pose.bones[nm], z=0.25 * math.sin(ph - 5.8 - 0.25 * k))
        for side, sg in (("L", 1), ("R", -1)):
            set_rot(rig.pose.bones["pec_1." + side], x=sg * 0.12 * math.sin(ph * 2), z=0.1 * math.sin(ph - 1))
            set_rot(rig.pose.bones["pec_2." + side], x=sg * 0.18 * math.sin(ph * 2 - 0.9))
            set_rot(rig.pose.bones["pelvic." + side], z=0.08 * math.sin(ph - 2))
        set_rot(rig.pose.bones["dorsal_1"], z=0.06 * math.sin(ph - 2.5))
        set_rot(rig.pose.bones["dorsal_2"], z=0.14 * math.sin(ph - 3.5))
        set_rot(rig.pose.bones["anal"], z=0.1 * math.sin(ph - 4.2))
        key_pose(rig, f)
    act["loop"] = True
    acts["swim_cycle"] = act
    # glide: fins settle back, body straight, held from frame 12
    act = bpy.data.actions.new("glide")
    ad.action = act
    for pb in rig.pose.bones:
        set_rot(pb)
    key_pose(rig, 1)
    for side in ("L", "R"):
        set_rot(rig.pose.bones["pec_1." + side], z=0.25)
        set_rot(rig.pose.bones["pec_2." + side], z=0.15)
    set_rot(rig.pose.bones["dorsal_2"], z=0.0)
    key_pose(rig, 12)
    key_pose(rig, 20)
    acts["glide"] = act
    # leap: body arches (pitch), tail flicks, fins sweep back; ends held at frame 24
    act = bpy.data.actions.new("leap")
    ad.action = act
    for pb in rig.pose.bones:
        set_rot(pb)
    key_pose(rig, 1)
    for f, k in ((8, -0.6), (16, 1.0), (24, 1.0)):
        for i in range(7):
            set_rot(rig.pose.bones[f"spine_{i + 1:02d}"], x=k * 0.09 * (1 - abs(i - 3) / 4))
        for nm in ("tail_top", "tail_mid", "tail_bot"):
            set_rot(rig.pose.bones[nm], x=k * 0.3)
        for side in ("L", "R"):
            set_rot(rig.pose.bones["pec_1." + side], z=0.35 * max(0, k))
            set_rot(rig.pose.bones["pec_2." + side], z=0.25 * max(0, k))
        set_rot(rig.pose.bones["dorsal_2"], x=-0.2 * max(0, k))
        key_pose(rig, f)
    acts["leap"] = act
    ad.action = None
    for nm, act in acts.items():
        act.use_fake_user = True
        tr = ad.nla_tracks.new()
        tr.name = nm
        tr.strips.new(nm, 1, act)
        tr.mute = nm != "swim_cycle"
    for pb in rig.pose.bones:
        set_rot(pb)
    return acts


# ------------------------------------------------------------------ build
VARIANTS = (("tock", "kohaku", 16), ("sanke", "sanke", 23), ("ogon", "orange", 31))   # ogon: solid gold, same mesh


def build(only=None):
    out = {}
    for i, (nm, pattern, seed) in enumerate(VARIANTS):
        if only and nm not in only:
            continue
        cname = "char_koi_" + nm
        old = bpy.data.collections.get(cname)
        if old:
            for o in list(old.objects):
                bpy.data.objects.remove(o, do_unlink=True)
        col = old or bpy.data.collections.new(cname)
        if col.name not in bpy.context.scene.collection.children:
            bpy.context.scene.collection.children.link(col)
        rnd = random.Random(seed)
        me, vid = build_mesh("koi_" + nm, rnd, pattern)
        for s in SLOTS:
            solid = "koi_ogon" if nm == "ogon" else "koi_orange"
            if pattern == "orange" and s == "koi_red":
                me.materials.append(mat(solid))
            elif pattern == "orange" and s == "koi_fin":
                me.materials.append(mat(solid + "_fin"))
            elif pattern == "orange" and s == "koi_fin_tip":
                me.materials.append(mat(solid + "_tip"))
            else:
                me.materials.append(mat(s))
        obj = bpy.data.objects.new("koi_" + nm, me)
        col.objects.link(obj)
        rig = build_rig("rig_" + nm)
        for c in rig.users_collection:
            c.objects.unlink(rig)
        col.objects.link(rig)
        obj.parent = rig
        skin(obj, rig, vid)
        obj.modifiers.move(obj.modifiers.find("Armature"), 0)
        make_actions(rig)
        rig["length"] = L
        rig["pattern"] = pattern
        rig["forward"] = "+X"
        rig.location = (0, i * 0.8, 0)
        out[nm] = {"verts": len(me.vertices), "bones": len(rig.data.bones)}
    return out


if __name__ == "__main__":
    build()
