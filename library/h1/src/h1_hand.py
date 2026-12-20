"""First-person hands: anatomical forearm + hand (voxel-unioned anatomy parts, Taubin-smoothed), separate nails,
rolled sleeve, SSS skin with joint wrinkles / veins / pores, finger rig with named bones and pose actions.

Axes (rest): wrist at origin, fingers toward +Y, back of hand +Z, palm faces -Z. Right hand thumb on -X.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

from h1_common import MAT, NT, hexc, layers_group, material

# ------------------------------------------------------------------ anatomy (right hand, metres)
FING = {   # MCP centre, direction, phalanx lengths, (rx, rz) at base, (rx, rz) at tip
    "index": ((-0.0285, 0.093, 0.0), (-0.07, 1, 0), (0.045, 0.026, 0.022), (0.0098, 0.0086), (0.0077, 0.0066)),
    "middle": ((-0.0090, 0.097, 0.001), (0.0, 1, 0), (0.049, 0.030, 0.024), (0.0101, 0.0088), (0.0079, 0.0068)),
    "ring": ((0.0105, 0.093, 0.0), (0.06, 1, 0), (0.046, 0.029, 0.023), (0.0095, 0.0083), (0.0075, 0.0064)),
    "pinky": ((0.0285, 0.083, -0.002), (0.15, 1, 0), (0.036, 0.022, 0.020), (0.0083, 0.0072), (0.0067, 0.0058)),
}
THUMB = ((-0.024, 0.016, -0.006), [(-0.5, 0.84, -0.13), (-0.32, 0.94, -0.08), (-0.2, 0.97, -0.05)],
         (0.046, 0.032, 0.028), (0.0135, 0.0115), (0.0092, 0.0080))
THUMB_UP = (-0.62, 0.0, 0.78)        # thumbnail normal (rotated outward)


def _frame(ax, up):
    ax = ax.normalized()
    u = (up - ax * up.dot(ax)).normalized()
    x = ax.cross(u).normalized()
    return ax, u, x


def _ring(c, x, u, rx, rz, n, flat_bottom=0.0):
    pts = []
    for k in range(n):
        t = math.tau * k / n
        ct, st = math.cos(t), math.sin(t)
        zz = rz * st * (1 - flat_bottom if st < 0 else 1)
        pts.append(c + x * (rx * ct) + u * zz)
    return pts


def _tube(bm, rings):
    vr = []
    for r in rings:
        vr.append([bm.verts.new(p) for p in r])
    for a, b in zip(vr[:-1], vr[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for k in range(len(b)):
                bm.faces.new((a[0], b[(k + 1) % len(b)], b[k]))
        elif len(b) == 1:
            for k in range(len(a)):
                bm.faces.new((a[k], a[(k + 1) % len(a)], b[0]))
        else:
            n = len(a)
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))


def capsule(bm, A, B, ra, rb, up, n=20, ncap=6, flat=0.12):
    A, B = Vector(A), Vector(B)
    ax, u, x = _frame(B - A, Vector(up))
    rings = []
    for k in range(ncap, 0, -1):
        ph = (math.pi / 2) * k / ncap
        c, s = math.cos(ph), math.sin(ph)
        cen = A - ax * (ra[1] * 0.95 * s)
        rings.append([cen] if k == ncap else _ring(cen, x, u, ra[0] * c, ra[1] * c, n, flat))
    rings.append(_ring(A, x, u, ra[0], ra[1], n, flat))
    rings.append(_ring((A + B) / 2, x, u, (ra[0] + rb[0]) / 2 * 0.97, (ra[1] + rb[1]) / 2 * 0.97, n, flat))
    rings.append(_ring(B, x, u, rb[0], rb[1], n, flat))
    for k in range(1, ncap + 1):
        ph = (math.pi / 2) * k / ncap
        c, s = math.cos(ph), math.sin(ph)
        cen = B + ax * (rb[1] * 0.95 * s)
        rings.append([cen] if k == ncap else _ring(cen, x, u, rb[0] * c, rb[1] * c, n, flat))
    _tube(bm, rings)


def ellipsoid(bm, c, r, rotz=0.0, rotx=0.0):
    res = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
    m = Matrix.Translation(c) @ Matrix.Rotation(rotz, 4, "Z") @ Matrix.Rotation(rotx, 4, "X") @ Matrix.Diagonal((*r, 1))
    bmesh.ops.transform(bm, matrix=m, verts=res["verts"])


def loft(bm, ys, fn, n=28):
    """fn(y) -> (cx, cz, half_w, top, bottom, squareness)"""
    rings = []
    cx, cz, *_ = fn(ys[0])
    rings.append([Vector((cx, ys[0] - 0.004, cz))])
    for y in ys:
        cx, cz, hw, top, bot, p = fn(y)
        ring = []
        for k in range(n):
            t = math.tau * k / n
            ct, st = math.cos(t), math.sin(t)
            xx = hw * math.copysign(abs(ct) ** p, ct)
            zz = (top if st > 0 else bot) * math.copysign(abs(st) ** p, st)
            ring.append(Vector((cx + xx, y, cz + zz)))
        rings.append(ring)
    cx, cz, *_ = fn(ys[-1])
    rings.append([Vector((cx, ys[-1] + 0.004, cz))])
    _tube(bm, rings)


def lerp(a, b, t):
    return a + (b - a) * t


def chain(base, dirs, lens):
    pts = [Vector(base)]
    for d, L in zip(dirs, lens):
        pts.append(pts[-1] + Vector(d).normalized() * L)
    return pts


def finger_chains(s):
    """World (rest) joint chains, mirrored by s."""
    out = {}
    for f, (b, d, lens, r0, r1) in FING.items():
        base = Vector((b[0] * s, b[1], b[2]))
        dd = Vector((d[0] * s, d[1], d[2]))
        out[f] = (chain(base, [dd] * 3, lens), r0, r1, Vector((0, 0, 1)))
    b, ds, lens, r0, r1 = THUMB
    out["thumb"] = (chain(Vector((b[0] * s, b[1], b[2])), [Vector((d[0] * s, d[1], d[2])) for d in ds], lens), r0, r1,
                    Vector((THUMB_UP[0] * s, THUMB_UP[1], THUMB_UP[2])))
    return out


def build_parts(s):
    bm = bmesh.new()
    S = lambda x, y, z: Vector((x * s, y, z))  # noqa: E731
    # forearm + wrist + palm as ONE loft, so there is no seam at the wrist
    def fore(y):
        t = min(1.0, max(0.0, -y / 0.2))
        return (0.0, lerp(0.001, 0.004, t), lerp(0.028, 0.036, t ** 0.7), lerp(0.017, 0.026, t ** 0.8),
                lerp(0.018, 0.026, t ** 0.8), 0.78)

    def palm(y):
        t = y / 0.104
        hw = lerp(0.029, 0.042, min(1, t * 1.6)) - max(0.0, t - 0.85) * 0.03
        w0 = min(1.0, t * 3.0)
        top = lerp(0.0165, 0.0125, w0) - 0.0035 * t ** 2
        bot = lerp(0.0175, 0.015, w0) - 0.0035 * t
        return (lerp(0.0, -0.002 * s, t), lerp(0.001, 0.0, t), hw, top, bot, 0.62)

    def arm(y):
        if y <= -0.02:
            return fore(y)
        if y >= 0.012:
            return palm(y)
        k = (y + 0.02) / 0.032
        k = k * k * (3 - 2 * k)
        a_, b_ = fore(y), palm(max(y, 0.0))
        return tuple(lerp(p, q, k) for p, q in zip(a_, b_))
    ys = [-0.215 + i * 0.008 for i in range(24)] + [-0.023 + i * 0.004 for i in range(10)] + [0.017 + i * 0.0058 for i in range(16)]
    loft(bm, ys, arm, n=32)
    # thenar / hypothenar / palm pads / thumb web / ulna head
    ellipsoid(bm, S(-0.021, 0.036, -0.0095), (0.019, 0.031, 0.0125), rotz=math.radians(28) * s)
    ellipsoid(bm, S(0.0265, 0.044, -0.0075), (0.0135, 0.036, 0.011))
    ellipsoid(bm, S(0.0, 0.089, -0.0075), (0.039, 0.011, 0.0075))
    ellipsoid(bm, S(-0.034, 0.060, -0.004), (0.010, 0.022, 0.0058), rotz=math.radians(-20) * s)
    ellipsoid(bm, S(0.022, -0.006, 0.004), (0.006, 0.007, 0.005))
    ch = finger_chains(s)
    for f, (pts, r0, r1, up) in ch.items():
        n = len(pts) - 1
        for i in range(n):
            ta, tb = i / n, (i + 1) / n
            ja = 1.07 if i > 0 else 1.03
            jb = 1.07 if i + 1 < n else 1.0
            ra = (lerp(r0[0], r1[0], ta) * ja, lerp(r0[1], r1[1], ta) * ja)
            rb = (lerp(r0[0], r1[0], tb) * jb, lerp(r0[1], r1[1], tb) * jb)
            capsule(bm, pts[i], pts[i + 1], ra, rb, up, flat=0.1)
            ax = (pts[i + 1] - pts[i]).normalized()
            if f != "thumb" or i > 0:       # fleshy pad under each phalanx (palm side)
                mid = pts[i].lerp(pts[i + 1], 0.55)
                L = (pts[i + 1] - pts[i]).length
                ellipsoid(bm, mid - up * (ra[1] * 0.38), (ra[0] * 0.82, L * 0.38, ra[1] * 0.62),
                          rotz=math.atan2(-ax.x, ax.y))
        if f != "thumb":                     # MCP knuckle head on the back
            k = pts[0]
            ellipsoid(bm, k + Vector((0, -0.001, 0.0040)), (r0[0] * 0.92, 0.0095, 0.0062))
    for a, b in (("index", "middle"), ("middle", "ring"), ("ring", "pinky")):   # finger webs
        pa = ch[a][0][0].lerp(ch[a][0][1], 0.25)
        pb = ch[b][0][0].lerp(ch[b][0][1], 0.25)
        ellipsoid(bm, (pa + pb) / 2 + Vector((0, 0.0, -0.0035)), (abs(pa.x - pb.x) * 0.5, 0.009, 0.0048))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, ch


def taubin(me, it=10, lam=0.55, mu=-0.58, weight=None):
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    ed = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ed)
    ed = ed.reshape(-1, 2)
    deg = np.maximum(np.bincount(ed.ravel(), minlength=n), 1)[:, None]
    w = np.ones((n, 1)) if weight is None else weight[:, None]

    def lap(c):
        acc = np.zeros_like(c)
        np.add.at(acc, ed[:, 0], c[ed[:, 1]])
        np.add.at(acc, ed[:, 1], c[ed[:, 0]])
        return acc / deg - c
    for _ in range(it):
        co += lam * w * lap(co)
        co += mu * w * lap(co)
    me.vertices.foreach_set("co", co.ravel())
    me.update()


# ------------------------------------------------------------------ materials
def skin_material(name, ch, tone="#b98065"):
    joints = []
    for f, (pts, r0, r1, up) in ch.items():
        for i in range(1 if f != "thumb" else 1, len(pts) - 1):
            ax = (pts[i + 1] - pts[i - 1]).normalized()
            joints.append((pts[i], ax, r0[0] * 1.0, up))
        joints.append((pts[0], (pts[1] - pts[0]).normalized(), r0[0] * 1.7, up))
    tips = [pts[-1] for (pts, *_r) in ch.values()]

    def base(n, _uv):
        at = n.node("ShaderNodeAttribute", attribute_name="rest")
        p = at.outputs["Vector"]
        P = n.sep(p)
        # pores + fine crosshatch skin lines
        pores = n.ramp(n.voronoi(p, 2600.0), 0.0, 0.35)
        lines = n.noise(n.comb(n.math("MULTIPLY", P[0], 1.0), n.math("MULTIPLY", P[1], 1.0), n.math("MULTIPLY", P[2], 1.0)), 900.0, 3, 0.5)
        wr_total = 0.0
        red_total = 0.0
        for (J, ax, r, up) in joints:
            v = n.node("ShaderNodeVectorMath", operation="SUBTRACT")
            n.link(p, v.inputs[0])
            v.inputs[1].default_value = J
            d = n.node("ShaderNodeVectorMath", operation="LENGTH")
            n.link(v.outputs[0], d.inputs[0])
            al = n.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
            n.link(v.outputs[0], al.inputs[0])
            al.inputs[1].default_value = ax
            m = n.ramp(d.outputs["Value"], r, r * 0.25)
            wav = n.math("SINE", n.math("MULTIPLY", n.math("ADD", al.outputs["Value"],
                                                              n.math("MULTIPLY", n.noise(p, 300.0, 2), 0.0012)), 2 * math.pi / 0.0016))
            wr = n.math("MULTIPLY", m, n.math("MULTIPLY", wav, n.ramp(n.noise(p, 500.0, 2), 0.3, 0.7)))
            wr_total = wr if wr_total == 0.0 else n.math("ADD", wr_total, wr)
            red_total = m if red_total == 0.0 else n.math("MAXIMUM", red_total, m)
        for T in tips:
            v = n.node("ShaderNodeVectorMath", operation="DISTANCE")
            n.link(p, v.inputs[0])
            v.inputs[1].default_value = T
            red_total = n.math("MAXIMUM", red_total, n.ramp(v.outputs["Value"], 0.02, 0.004))
        # veins on the back of the hand / wrist
        vv = n.voronoi(n.comb(n.math("MULTIPLY", P[0], 1.0), n.math("MULTIPLY", P[1], 0.35), P[2]), 38.0,
                       feature="DISTANCE_TO_EDGE", rand=1.0)
        backm = n.math("MULTIPLY", n.ramp(P[2], 0.004, 0.012), n.ramp(P[1], 0.085, 0.03))
        backm = n.math("MULTIPLY", backm, n.ramp(P[1], -0.12, -0.02))
        vein = n.math("MULTIPLY", n.ramp(vv, 0.0035, 0.0), n.math("MULTIPLY", backm, n.ramp(n.noise(p, 25.0, 3), 0.35, 0.6)))
        palmm = n.ramp(P[2], -0.004, -0.012)
        col = n.mix(n.noise(p, 60.0, 4, 0.6), n.col(tone), n.col("#b97a62"))
        col = n.mix(n.math("MULTIPLY", palmm, 0.6), col, n.col("#dba890"))
        col = n.mix(n.math("MULTIPLY", red_total, 0.45), col, n.col("#b8604f"))
        col = n.mix(n.math("MULTIPLY", vein, 0.35), col, n.col("#6d7a8c"))
        freck = n.ramp(n.noise(p, 400.0, 2), 0.72, 0.76)
        col = n.mix(n.math("MULTIPLY", freck, n.math("MULTIPLY", backm, 0.25)), col, n.col("#8a5a40"))
        rough = n.math("ADD", 0.42, n.math("ADD", n.math("MULTIPLY", red_total, 0.1), n.math("MULTIPLY", pores, 0.08)))
        h = n.math("ADD", n.math("MULTIPLY", pores, 0.15), n.math("MULTIPLY", lines, 0.05))
        h = n.math("ADD", h, n.math("MULTIPLY", wr_total, 0.5))
        h = n.math("ADD", h, n.math("MULTIPLY", vein, 0.9))
        return col, rough, h

    def extra(n, bsdf):
        bsdf.inputs["Subsurface Weight"].default_value = 1.0
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.38, 0.22)
        bsdf.inputs["Subsurface Scale"].default_value = 0.003
        bsdf.inputs["Specular IOR Level"].default_value = 0.5
        bsdf.inputs["Sheen Weight"].default_value = 0.15
        bsdf.inputs["Sheen Roughness"].default_value = 0.4
    m = material(name, base, grime=0.12, bump=0.6, bump_dist=0.0004, extra=extra)
    return m


def nail_material():
    def base(n, _uv):
        at = n.node("ShaderNodeAttribute", attribute_name="nailuv")
        S = n.sep(at.outputs["Vector"])
        lun = n.ramp(S[1], 0.22, 0.12)
        free = n.ramp(S[1], 0.93, 0.985)
        col = n.mix(n.noise(at.outputs["Vector"], 30.0, 3), n.col("#d8a090"), n.col("#cf9283"))
        col = n.mix(n.math("MULTIPLY", lun, 0.6), col, n.col("#ead2c6"))
        col = n.mix(n.math("MULTIPLY", free, 0.7), col, n.col("#e8dccb"))
        ridges = n.math("SINE", n.math("MULTIPLY", S[0], 160.0))
        return col, 0.22, n.math("MULTIPLY", ridges, 0.2)

    def extra(n, bsdf):
        bsdf.inputs["Subsurface Weight"].default_value = 0.5
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.5, 0.4)
        bsdf.inputs["Subsurface Scale"].default_value = 0.001
        bsdf.inputs["Coat Weight"].default_value = 0.25
    return material("SKIN_nail", base, grime=0.3, bump=0.2, bump_dist=0.0002, extra=extra)


# ------------------------------------------------------------------ meshes
def nails(ch, skin_bvh, s):
    bm = bmesh.new()
    uvl = []
    groups = []
    for f, (pts, r0, r1, up) in ch.items():
        A, B = pts[-2], pts[-1]
        ax, u, x = _frame(B - A, up)
        L = (B - A).length
        W = r1[0] * (1.32 if f != "thumb" else 1.4)
        NL = L * 0.62
        nu, nv = 7, 9
        grid = []
        for j in range(nv):
            v = j / (nv - 1)
            row = []
            for i in range(nu):
                uu = i / (nu - 1) * 2 - 1
                along = L * 0.38 + NL * v
                side = uu * W / 2 * (1 - 0.15 * v * v) * (0.82 + 0.18 * math.sin(math.pi * min(1.0, v * 1.15 + 0.05)))
                src = A + ax * min(along, L + r1[1] * 0.55) + x * side + u * 0.03
                hit = skin_bvh.ray_cast(src, -u, 0.06)
                if hit[0] is None:
                    p = A + ax * along + x * side + u * r1[1]
                    nrm = u
                else:
                    p, nrm = hit[0], hit[1]
                lift = 0.00035 - 0.0004 * (abs(uu) ** 4) - (0.00025 if j == 0 else 0.0)
                p = p + nrm * lift
                if along > L + r1[1] * 0.45:          # free edge overhang
                    p = p + ax * 0.0006
                row.append(bm.verts.new(p))
                uvl.append((row[-1], (uu, v)))
            grid.append(row)
        for j in range(nv - 1):
            for i in range(nu - 1):
                bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
        groups.append((f, [v for r in grid for v in r]))
    for fc in bm.faces:
        fc.smooth = True
    side = "R" if s > 0 else "L"
    me = bpy.data.meshes.new(f"nails.{side}")
    bm.verts.index_update()
    idx = {v: v.index for v in bm.verts}
    nuv = [(0, 0)] * len(bm.verts)
    for v, uv in uvl:
        nuv[idx[v]] = uv
    gidx = [(f, [idx[v] for v in vs]) for f, vs in groups]
    bm.to_mesh(me)
    bm.free()
    at = me.attributes.new("nailuv", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", [c for uv in nuv for c in (uv[0], uv[1], 0.0)])
    return me, gidx


def sleeve(s, rnd_seed=3):
    bm = bmesh.new()
    n = 40
    rings = []
    ys = [-0.26 + i * 0.006 for i in range(24)]
    noise.seed_set(rnd_seed)
    for j, y in enumerate(ys):
        t = min(1.0, max(0.0, -y / 0.2))
        hw = lerp(0.028, 0.036, t ** 0.7) * 1.38
        hz = lerp(0.018, 0.026, t ** 0.8) * 1.5
        roll = math.exp(-((y + 0.135) / 0.012) ** 2)               # rolled band
        ring = []
        for k in range(n):
            a = math.tau * k / n
            fold = noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, y * 28))) * 0.0055
            fold += noise.noise(Vector((math.cos(a) * 9, math.sin(a) * 9, y * 70))) * 0.0015
            r = 1 + roll * 0.16
            ring.append(Vector((s * math.cos(a) * (hw * r + fold), y, 0.003 + math.sin(a) * (hz * r + fold))))
        rings.append(ring)
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vr[:-1], vr[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    # turned-in hem so the edge has thickness
    inner = [bm.verts.new(Vector((v.co.x * 0.93, v.co.y - 0.004, 0.003 + (v.co.z - 0.003) * 0.93))) for v in vr[-1]]
    for k in range(n):
        bm.faces.new((vr[-1][k], vr[-1][(k + 1) % n], inner[(k + 1) % n], inner[k]))
    for fc in bm.faces:
        fc.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    side = "R" if s > 0 else "L"
    me = bpy.data.meshes.new(f"sleeve.{side}")
    bm.to_mesh(me)
    bm.free()
    return me


# ------------------------------------------------------------------ rig + poses
#  per pose: curl (MCP, PIP, DIP) for index..pinky, thumb (cmc_flex, cmc_opp, mcp, ip), spread, wrist (flex, dev)
POSES = {
    "pose_rest": dict(curl=[(0.2, 0.3, 0.15), (0.25, 0.35, 0.18), (0.3, 0.4, 0.2), (0.35, 0.45, 0.22)], thumb=(0.15, 0.0, 0.1, 0.15), spread=0.03, wrist=(0.0, 0.0)),
    "pose_torch": dict(curl=[(1.15, 1.45, 0.7), (1.25, 1.5, 0.75), (1.3, 1.5, 0.75), (1.35, 1.45, 0.7)], thumb=(0.75, 0.0, 0.5, 0.45), spread=-0.02, wrist=(0.05, 0.0)),
    "pose_wipe": dict(curl=[(0.1, 0.12, 0.06)] * 4, thumb=(0.05, 0.05, 0.05, 0.05), spread=0.02, wrist=(-0.25, 0.1)),
    "pose_push": dict(curl=[(0.02, 0.05, 0.03)] * 4, thumb=(0.0, 0.0, 0.0, 0.05), spread=0.1, wrist=(-1.0, 0.0)),
    "pose_lift": dict(curl=[(0.35, 1.5, 0.85), (0.35, 1.55, 0.9), (0.45, 1.5, 0.85), (0.6, 1.45, 0.8)], thumb=(0.35, 0.0, 0.2, 0.2), spread=-0.02, wrist=(0.3, 0.0)),
    "pose_plan": dict(curl=[(0.5, 0.4, 0.2), (0.6, 0.55, 0.25), (0.95, 1.2, 0.6), (1.05, 1.25, 0.6)], thumb=(0.55, 0.0, 0.2, 0.1), spread=0.0, wrist=(0.1, 0.0)),
    "pose_device": dict(curl=[(0.85, 0.95, 0.45), (0.95, 1.05, 0.5), (1.0, 1.1, 0.5), (1.1, 1.15, 0.5)], thumb=(0.35, 0.0, 0.15, 0.1), spread=0.0, wrist=(0.0, 0.0)),
}
FINGER_ORDER = ("index", "middle", "ring", "pinky")
SPREAD = {"index": 1.0, "middle": 0.2, "ring": -0.5, "pinky": -1.2}


def build_rig(col, ch, s, side):
    arm = bpy.data.armatures.new(f"rig_hand.{side}")
    rig = bpy.data.objects.new(f"rig_hand.{side}", arm)
    col.objects.link(rig)
    vl = bpy.context.view_layer
    vl.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    fa = eb.new(f"forearm.{side}")
    fa.head, fa.tail = (0, -0.22, 0.002), (0, -0.002, 0.002)
    hand = eb.new(f"hand.{side}")
    hand.head, hand.tail = (0, 0.0, 0.002), (0, 0.07, 0.002)
    hand.parent = fa
    for f, (pts, r0, r1, up) in ch.items():
        prev = hand
        for k in range(3):
            b = eb.new(f"{f}_{k + 1:02d}.{side}")
            b.head, b.tail = pts[k], pts[k + 1]
            b.align_roll(up)
            b.parent = prev
            b.use_connect = k > 0
            prev = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def sharpen_weights(ob, rig, ch, side):
    """Heat weights bleed finger bones into the back of the hand. Clamp each bone's influence to a short blend
    zone around its head joint, hand the rest to the parent bone, renormalise."""
    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    names = [g.name for g in ob.vertex_groups]
    W = np.zeros((n, len(names)))
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    gi = {nm: i for i, nm in enumerate(names)}
    for f, (pts, r0, r1, up) in ch.items():
        for k in range(3):
            bone = f"{f}_{k + 1:02d}.{side}"
            parent = f"{f}_{k:02d}.{side}" if k else f"hand.{side}"
            if bone not in gi or parent not in gi:
                continue
            H = np.array(pts[k])
            ax = np.array((pts[k + 1] - pts[k]).normalized())
            d = (co - H) @ ax
            blend = (0.007 if f != "thumb" else 0.012) if k == 0 else 0.0045
            keep = np.clip((d + blend) / (2 * blend), 0.0, 1.0)
            keep = keep * keep * (3 - 2 * keep)
            # also: nothing of this finger beyond 1.6 finger radii sideways from its axis line (palm bleed)
            rad = np.linalg.norm((co - H) - np.outer(d, ax), axis=1)
            keep *= np.clip((r0[0] * 2.4 - rad) / (r0[0] * 0.8), 0.0, 1.0)
            moved = W[:, gi[bone]] * (1 - keep)
            W[:, gi[bone]] -= moved
            W[:, gi[parent]] += moved
    tot = W.sum(1, keepdims=True)
    W = np.where(tot > 1e-6, W / np.maximum(tot, 1e-6), W)
    for i, nm in enumerate(names):
        g = ob.vertex_groups[nm]
        g.remove(list(range(n)))
        idx = np.nonzero(W[:, i] > 0.002)[0]
        for vi in idx:
            g.add([int(vi)], float(W[vi, i]), "REPLACE")


def pose_actions(rig, side, s):
    rig.animation_data_create()
    for pname, P in POSES.items():
        act = bpy.data.actions.new(f"{pname}.{side}")
        act.use_fake_user = True
        rig.animation_data.action = act
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0, 0, 0)
        for i, f in enumerate(FINGER_ORDER):
            for k in range(3):
                rig.pose.bones[f"{f}_{k + 1:02d}.{side}"].rotation_euler.x = -P["curl"][i][k]
            rig.pose.bones[f"{f}_01.{side}"].rotation_euler.z = SPREAD[f] * P["spread"] * s
        th = P["thumb"]
        b1 = rig.pose.bones[f"thumb_01.{side}"]
        b1.rotation_euler.x = -th[0]
        b1.rotation_euler.z = th[1] * s
        rig.pose.bones[f"thumb_02.{side}"].rotation_euler.x = -th[2]
        rig.pose.bones[f"thumb_03.{side}"].rotation_euler.x = -th[3]
        hb = rig.pose.bones[f"hand.{side}"]
        hb.rotation_euler.x = -P["wrist"][0]
        hb.rotation_euler.z = P["wrist"][1] * s
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=1)
    rig.animation_data.action = bpy.data.actions[f"pose_rest.{side}"]


def hand(col, side="R", loc=(0, 0, 0), voxel=0.0009, tone="#b98065"):
    s = 1 if side == "R" else -1
    bm, ch = build_parts(s)
    tmp_me = bpy.data.meshes.new("tmp_parts")
    bm.to_mesh(tmp_me)
    bm.free()
    tmp = bpy.data.objects.new("tmp_parts", tmp_me)
    col.objects.link(tmp)
    md = tmp.modifiers.new("Remesh", "REMESH")
    md.mode, md.voxel_size, md.adaptivity = "VOXEL", voxel, 0.0
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(tmp_me)
    me.name = f"hand.{side}"
    taubin(me, it=14)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    at = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", co)
    me.shade_smooth()
    skin = skin_material(f"SKIN_hand.{side}", ch, tone)
    me.materials.append(skin)
    me.materials.append(MAT["PBR_glove_leather"])      # slot 2: swap in for the gloved variant
    ob = bpy.data.objects.new(f"hand.{side}", me)
    col.objects.link(ob)
    ob["variants"] = "slot 1 SKIN (default) / slot 2 PBR_glove_leather: assign slot 2 to all faces for gloves"
    # nails
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    nme, gidx = nails(ch, bvh, s)
    nme.materials.append(MAT.get("SKIN_nail") or nail_material())
    nob = bpy.data.objects.new(f"nails.{side}", nme)
    col.objects.link(nob)
    sd = nob.modifiers.new("Solidify", "SOLIDIFY")
    sd.thickness, sd.offset = 0.0006, -1.0
    # sleeve
    sme = sleeve(s)
    sme.materials.append(MAT["PBR_sleeve"])
    sob = bpy.data.objects.new(f"sleeve.{side}", sme)
    col.objects.link(sob)
    sob.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.0015
    # rig + weights
    rig = build_rig(col, ch, s, side)
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    ob.select_set(True)
    rig.select_set(True)
    vl.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    sharpen_weights(ob, rig, ch, side)
    vg_count = sum(1 for v in me.vertices if len(v.groups))
    ob["auto_weight_coverage"] = vg_count / len(me.vertices)
    am = ob.modifiers.get("Armature")
    if am:
        am.use_deform_preserve_volume = True
    for f, ids in gidx:
        g = nob.vertex_groups.new(name=f"{f}_03.{side}")
        g.add(ids, 1.0, "REPLACE")
    g = sob.vertex_groups.new(name=f"forearm.{side}")
    g.add(list(range(len(sme.vertices))), 1.0, "REPLACE")
    for o in (nob, sob):
        a = o.modifiers.new("Armature", "ARMATURE")
        a.object = rig
        o.parent = rig
        if o is nob:
            o.modifiers.move(len(o.modifiers) - 1, 0)
    pose_actions(rig, side, s)
    rig.location = loc
    return rig, ob
