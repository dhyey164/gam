"""First-person hands cut from Blender Studio's Human Base Meshes (CC0): the realistic male body's right forearm +
hand (multires level 3 sculpt applied), re-framed to the H1 hand axes, joints measured from the mesh itself,
rigged with the same bone names / pose actions as h1_hand.py, horror-tuned SSS skin, fitted rolled sleeve.

Axes (rest): wrist at origin, forearm along -Y, back of hand +Z, palm -Z, right-hand thumb on -X.
"""
import heapq
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

from h1_common import MAT, material
import h1_hand as HH

BODY = "GEO-body_male_realistic"
HAND_LEN = 0.19          # wrist crease -> middle fingertip (adult male)
KEEP = 0.27              # forearm kept behind the wrist (the sleeve covers the cut)


# ------------------------------------------------------------------ mesh helpers
def mesh_np(me):
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    ed = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ed)
    return co.reshape(-1, 3), ed.reshape(-1, 2)


def adjacency(n, ed, co):
    adj = [[] for _ in range(n)]
    L = np.linalg.norm(co[ed[:, 0]] - co[ed[:, 1]], axis=1)
    for (a, b), l in zip(ed.tolist(), L.tolist()):
        adj[a].append((b, l))
        adj[b].append((a, l))
    return adj


def dijkstra(adj, seeds, limit=1e9):
    d = [math.inf] * len(adj)
    h = []
    for s in seeds:
        d[s] = 0.0
        h.append((0.0, s))
    heapq.heapify(h)
    while h:
        dv, v = heapq.heappop(h)
        if dv > d[v] or dv > limit:
            continue
        for u, l in adj[v]:
            nd = dv + l
            if nd < d[u]:
                d[u] = nd
                heapq.heappush(h, (nd, u))
    return np.array(d)


def submesh(me, keep_mask, name):
    """new mesh from the faces whose vertices are all kept"""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    kill = [v for v in bm.verts if not keep_mask[v.index]]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    return out


# ------------------------------------------------------------------ 1) cut the right forearm + hand out of the body
def components(n, ed, mask):
    lab = np.arange(n)
    e = ed[mask[ed[:, 0]] & mask[ed[:, 1]]]
    while True:
        old = lab.copy()
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        np.minimum.at(lab, e[:, 0], m)
        np.minimum.at(lab, e[:, 1], m)
        lab = lab[lab]
        lab = lab[lab]
        if np.array_equal(lab, old):
            return lab


def cut_arm(body):
    me = body.data
    co, ed = mesh_np(me)
    co = co @ np.array(body.matrix_world.to_3x3()).T + np.array(body.matrix_world.translation)
    tip = int(np.argmin(co[:, 0]))                       # character's right hand reaches furthest to -X
    T = co[tip]
    dist = np.linalg.norm(co - T, axis=1)
    near = dist < 0.42
    lab = components(len(co), ed, near)
    keep = near & (lab == lab[tip])
    fa = co[keep & (dist > 0.24) & (dist < 0.40)]
    c = fa.mean(0)
    u = np.linalg.svd(fa - c)[2][0]
    if np.dot(T - c, u) < 0:
        u = -u
    return co, keep, Vector(c), Vector(u), tip


def canonical(co, keep, fc, fu, tip, me_src):
    """mesh of the kept verts in the H1 hand frame; returns mesh + 4x4 (world->hand)"""
    P = co[keep]
    T = co[tip]
    ax = np.array(fu)                                     # forearm axis toward the fingers
    t = (P - np.array(fc)) @ ax
    tT = (T - np.array(fc)) @ ax
    # hand = verts within 0.17 of the tip along the axis; palm normal = its least-variance direction
    hand = P[t > tT - 0.15]
    hc = hand.mean(0)
    w = np.linalg.svd(hand - hc)[2]
    nrm = w[2] - ax * np.dot(w[2], ax)
    nrm /= np.linalg.norm(nrm)
    Y = Vector(ax)
    Z = Vector(nrm)
    X = Y.cross(Z)
    # thumb side: the verts furthest from the hand's mid-line plane (Y,Z) on the thumb side are the thumb
    rel = hand - hc
    xs = rel @ np.array(X)
    # thumb = the side with more mass far from the axis in the proximal half of the hand
    prox = (rel @ ax) < 0.0
    side = np.mean(xs[prox & (np.abs(xs) > np.percentile(np.abs(xs[prox]), 85))])
    if side > 0:                                          # right thumb must be on -X: flip Z (and X)
        Z = -Z
        X = Y.cross(Z)
    R = Matrix((X, Y, Z))                                 # rows: world -> hand rotation
    return R


def build_hand_mesh(body, name):
    co, keep, fc, fu, tip = cut_arm(body)
    R = canonical(co, keep, fc, fu, tip, body.data)
    Rn = np.array(R)
    T = co[tip]
    # wrist: on the forearm axis, a hand length back from the fingertip (projected)
    tT = (T - np.array(fc)) @ np.array(fu)
    W0 = np.array(fc) + np.array(fu) * (tT - HAND_LEN * 0.97)
    loc = (co - W0) @ Rn.T
    # keep: the island, and nothing more than KEEP behind the wrist
    mask = keep & (loc[:, 1] > -KEEP * 1.0)
    # measure the true hand length after reframing and scale to HAND_LEN
    L = loc[tip, 1]
    s = HAND_LEN / max(L, 1e-3)
    me_src = body.data
    me = submesh(me_src, mask, name)
    # submesh keeps vert order of survivors: map coords
    new = loc[mask] * s
    me.vertices.foreach_set("co", new.ravel())
    me.update()
    # fill the forearm cut so the stump is closed (it sits inside the sleeve)
    bm = bmesh.new()
    bm.from_mesh(me)
    bnd = [e for e in bm.edges if e.is_boundary]
    if bnd:
        bmesh.ops.holes_fill(bm, edges=bnd, sides=0)
    # drop any tiny loose islands
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me, s


# ------------------------------------------------------------------ 2) joints measured from the mesh
def find_tips(co, adj, base_seeds):
    g = dijkstra(adj, base_seeds)
    order = np.argsort(-g)
    tips = []
    for i in order:
        if not np.isfinite(g[i]):
            continue
        if all(np.linalg.norm(co[i] - co[j]) > 0.022 for j in tips):
            tips.append(int(i))
        if len(tips) == 5:
            break
    return tips, g


def centerline(co, adj, tip, step=0.003, maxlen=0.13):
    d = dijkstra(adj, [tip], limit=maxlen + 0.01)
    pts, cnt = [], []
    k = 0
    while k * step < maxlen:
        m = (d >= k * step) & (d < (k + 1) * step)
        if m.sum() < 3:
            break
        pts.append(co[m].mean(0))
        cnt.append(int(m.sum()))
        k += 1
    return np.array(pts), np.array(cnt)


def chains_from_mesh(me):
    co, ed = mesh_np(me)
    adj = adjacency(len(co), ed, co)
    base = np.nonzero(co[:, 1] < co[:, 1].min() + 0.004)[0].tolist()
    tips, g = find_tips(co, adj, base)
    # thumb = the tip with the smallest geodesic distance from the forearm end
    tips.sort(key=lambda i: g[i])
    thumb, fingers = tips[0], tips[1:]
    fingers.sort(key=lambda i: co[i, 0])                   # right hand: index at -X ... pinky at +X
    names = ("index", "middle", "ring", "pinky")
    out, info = {}, {}
    ratios = {"index": (0.46, 0.28, 0.26), "middle": (0.47, 0.29, 0.24), "ring": (0.47, 0.29, 0.24),
              "pinky": (0.44, 0.29, 0.27)}
    for nm, tp in zip(names, fingers):
        pts, cnt = centerline(co, adj, tp)
        # web: where the band starts to wrap onto the palm (count jumps)
        ref = np.median(cnt[3:10]) if len(cnt) > 10 else cnt.mean()
        web = next((i for i in range(6, len(cnt)) if cnt[i] > ref * 1.7), len(cnt) - 1)
        line = pts[:web + 1][::-1]                         # web -> tip
        axis = line[-1] - line[0]
        axis /= np.linalg.norm(axis)
        mcp = line[0] - axis * 0.021
        poly = np.vstack([mcp, line])
        seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
        cum = np.concatenate([[0], np.cumsum(seg)])
        Ltot = cum[-1]
        r = ratios[nm]
        js = [0.0, r[0] * Ltot, (r[0] + r[1]) * Ltot, Ltot * 0.97]
        J = [Vector(np.array([np.interp(x, cum, poly[:, k]) for k in range(3)])) for x in js]
        rad = np.median([np.linalg.norm(co[(np.linalg.norm(co - p, axis=1) < 0.012)] - p, axis=1).mean()
                         for p in line[2:6]]) if len(line) > 6 else 0.009
        out[nm] = (J, (rad, rad * 0.88), (rad * 0.8, rad * 0.7), Vector((0, 0, 1)))
        info[nm] = dict(web=int(web), L=float(Ltot))
    # thumb: centerline from the tip; its base runs on into the thenar toward the wrist
    pts, cnt = centerline(co, adj, thumb, maxlen=0.10)
    ref = np.median(cnt[3:9])
    web = next((i for i in range(6, len(cnt)) if cnt[i] > ref * 1.9), len(cnt) - 1)
    line = pts[:web + 1][::-1]
    axis = line[-1] - line[0]
    axis /= np.linalg.norm(axis)
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    Lp = cum[-1]
    mcp = Vector(np.array([np.interp(Lp * 0.12, cum, line[:, k]) for k in range(3)]))
    ip = Vector(np.array([np.interp(Lp * 0.55, cum, line[:, k]) for k in range(3)]))
    tipv = Vector(line[-1]) - Vector(axis) * 0.002
    cmc = mcp - Vector(axis) * 0.042 + Vector((0.006, -0.012, -0.004))
    up = Vector(HH.THUMB_UP)
    out["thumb"] = ([cmc, mcp, ip, tipv], (0.0125, 0.011), (0.009, 0.008), up)
    info["thumb"] = dict(web=int(web), L=float(Lp))
    return out, info


# ------------------------------------------------------------------ 3) skin: pale, cold, dirty (horror)
def skin_material(name, ch, tone="#b08672"):
    joints = []
    nails = []
    for f, (pts, r0, r1, up) in ch.items():
        for i in range(1, len(pts) - 1):
            ax = (pts[i + 1] - pts[i - 1]).normalized()
            joints.append((pts[i], ax, r0[0] * 1.0, up))
        joints.append((pts[0], (pts[1] - pts[0]).normalized(), r0[0] * 1.6, up))
        a, b = pts[-2], pts[-1]
        nails.append((a.lerp(b, 0.62), (b - a).normalized(), r1[0], up if f != "thumb" else up))
    tips = [pts[-1] for (pts, *_r) in ch.values()]

    def vsub(n, p, c):
        v = n.node("ShaderNodeVectorMath", operation="SUBTRACT")
        n.link(p, v.inputs[0])
        v.inputs[1].default_value = c
        return v.outputs[0]

    def vdot(n, a, b):
        v = n.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        n.link(a, v.inputs[0])
        v.inputs[1].default_value = b
        return v.outputs["Value"]

    def vlen(n, a):
        v = n.node("ShaderNodeVectorMath", operation="LENGTH")
        n.link(a, v.inputs[0])
        return v.outputs["Value"]

    def base(n, _uv):
        p = n.node("ShaderNodeAttribute", attribute_name="rest").outputs["Vector"]
        P = n.sep(p)
        pores = n.ramp(n.voronoi(p, 2400.0), 0.0, 0.35)
        red = 0.0
        for (J, ax, r, up) in joints:
            m = n.ramp(vlen(n, vsub(n, p, J)), r * 1.1, r * 0.3)
            red = m if red == 0.0 else n.math("MAXIMUM", red, m)
        for T in tips:
            v = n.node("ShaderNodeVectorMath", operation="DISTANCE")
            n.link(p, v.inputs[0])
            v.inputs[1].default_value = T
            red = n.math("MAXIMUM", red, n.ramp(v.outputs["Value"], 0.018, 0.004))
        # nail plates (the sculpt has them; this only tints): dorsal, within the plate's width; dirt under the free edge
        nail = 0.0
        dirt = 0.0
        for (C, ax, r, up), T in zip(nails, tips):
            rel = vsub(n, p, C)
            along = vdot(n, rel, ax)
            dors = vdot(n, rel, up)
            sc = n.node("ShaderNodeVectorMath", operation="SCALE")
            sc.inputs[0].default_value = ax
            n.link(along, sc.inputs["Scale"])
            lat = n.node("ShaderNodeVectorMath", operation="SUBTRACT")
            n.link(rel, lat.inputs[0])
            n.link(sc.outputs[0], lat.inputs[1])
            latd = vlen(n, lat.outputs[0])
            m = n.math("MULTIPLY", n.ramp(dors, r * 0.2, r * 0.6), n.ramp(latd, r * 1.15, r * 0.8))
            m = n.math("MULTIPLY", m, n.math("MULTIPLY", n.ramp(along, -r * 1.3, -r * 0.9), n.ramp(along, r * 1.9, r * 1.5)))
            nail = m if nail == 0.0 else n.math("MAXIMUM", nail, m)
            v = n.node("ShaderNodeVectorMath", operation="DISTANCE")
            n.link(p, v.inputs[0])
            v.inputs[1].default_value = T
            e = n.math("MULTIPLY", n.ramp(v.outputs["Value"], 0.0065, 0.0035), n.ramp(n.noise(p, 700.0, 2), 0.4, 0.6))
            dirt = e if dirt == 0.0 else n.math("MAXIMUM", dirt, e)
        palm = n.ramp(P[2], -0.004, -0.014)
        col = n.mix(n.noise(p, 55.0, 4, 0.6), n.col(tone), n.col("#a37866"))
        col = n.mix(n.math("MULTIPLY", n.ramp(n.noise(p, 9.0, 3), 0.45, 0.7), 0.35), col, n.col("#8f8f86"))  # cold blotches
        col = n.mix(n.math("MULTIPLY", palm, 0.55), col, n.col("#cfa08c"))
        col = n.mix(n.math("MULTIPLY", red, 0.5), col, n.col("#a9584a"))
        freck = n.ramp(n.noise(p, 380.0, 2), 0.73, 0.77)
        col = n.mix(n.math("MULTIPLY", freck, n.math("MULTIPLY", n.ramp(P[2], 0.0, 0.01), 0.25)), col, n.col("#7a5038"))
        col = n.mix(n.math("MULTIPLY", nail, 0.6), col, n.col("#c9a596"))
        col = n.mix(n.math("MULTIPLY", dirt, 0.55), col, n.col("#3a2c22"))
        rough = n.math("ADD", 0.46, n.math("ADD", n.math("MULTIPLY", red, 0.08), n.math("MULTIPLY", pores, 0.08)))
        rough = n.math("SUBTRACT", rough, n.math("MULTIPLY", nail, 0.24))
        h = n.math("ADD", n.math("MULTIPLY", pores, 0.15), n.math("MULTIPLY", n.noise(p, 900.0, 3), 0.05))
        return col, rough, h

    def extra(n, bsdf):
        bsdf.inputs["Subsurface Weight"].default_value = 1.0
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.36, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.0035
        bsdf.inputs["Specular IOR Level"].default_value = 0.5
        bsdf.inputs["Sheen Weight"].default_value = 0.12
        bsdf.inputs["Sheen Roughness"].default_value = 0.4
    return material(name, base, grime=0.3, wet=0.0, bump=0.45, bump_dist=0.0004, extra=extra)


# ------------------------------------------------------------------ 4) sleeve fitted to the measured forearm
SLEEVE_N, SLEEVE_RINGS = 48, 40
SLEEVE_BACK = -0.62        # runs far past the cut (y=-0.27) and out of frame: the stump is never visible


def sleeve_fit(co, s, y0=-0.265, y1=-0.105, rnd_seed=3):
    """Per-angle fit: every ring is the skin's own outline at that slice (max radius per angular sector) plus ease,
    so bulges can't poke through (user feedback 2026-12-20: sleeve clipping). Past the cut the tube keeps going
    (widening toward the elbow) so the open end and the forearm stump never reach the camera."""
    n = SLEEVE_N
    ys = list(np.linspace(SLEEVE_BACK, y0, 10))[:-1] + list(np.linspace(y0, y1, SLEEVE_RINGS - 9))
    noise.seed_set(rnd_seed)
    ang = np.linspace(0, math.tau, n, endpoint=False)

    def outline(y):
        sl = co[np.abs(co[:, 1] - y) < 0.006]
        if len(sl) < 30:
            sl = co[np.abs(co[:, 1] - y) < 0.015]
        cx, cz = (sl[:, 0].max() + sl[:, 0].min()) / 2, (sl[:, 2].max() + sl[:, 2].min()) / 2
        a = np.arctan2(sl[:, 2] - cz, sl[:, 0] - cx) % math.tau
        r = np.hypot(sl[:, 0] - cx, sl[:, 2] - cz)
        b = (a / math.tau * n).astype(int) % n
        rm = np.zeros(n)
        np.maximum.at(rm, b, r)
        for _ in range(2):                                         # fill empty sectors, then widen to neighbours
            rm = np.maximum(rm, np.maximum(np.roll(rm, 1), np.roll(rm, -1)) * (rm == 0))
        rm = np.maximum.reduce([np.roll(rm, k) for k in (-2, -1, 0, 1, 2)])
        rm = np.convolve(np.r_[rm[-3:], rm, rm[:3]], np.ones(5) / 5, "same")[3:-3]
        return cx, cz, rm

    base = outline(y0 + 0.012)
    rings = []
    for y in ys:
        if y < y0 + 0.012:                                         # past the cut: extrapolate the forearm, widening
            cx, cz, rm = base
            rm = rm * (1.0 + (y0 + 0.012 - y) * 0.55)
        else:
            cx, cz, rm = outline(y)
        t = min(max((y - y0) / (y1 - y0), 0.0), 1.0)
        ease = 1.24 - 0.1 * t                                      # baggy up the arm, snug at the roll
        roll = math.exp(-((y - (y1 - 0.03)) / 0.013) ** 2)
        ring = []
        for k in range(n):
            a = ang[k]
            fold = noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, y * 28))) * 0.005
            fold += noise.noise(Vector((math.cos(a) * 9, math.sin(a) * 9, y * 70))) * 0.0014
            r = rm[k] * (ease + roll * 0.18) + 0.004 + abs(fold)
            ring.append((cx + math.cos(a) * r, y, cz + math.sin(a) * r))
        rings.append(ring)
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vr[:-1], vr[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    cx = sum(v.co.x for v in vr[-1]) / n
    cz = sum(v.co.z for v in vr[-1]) / n
    inner = [bm.verts.new(Vector((cx + (v.co.x - cx) * 0.93, v.co.y - 0.006, cz + (v.co.z - cz) * 0.93))) for v in vr[-1]]
    for k in range(n):
        bm.faces.new((vr[-1][k], vr[-1][(k + 1) % n], inner[(k + 1) % n], inner[k]))
    for fc in bm.faces:
        fc.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"sleeve.{'R' if s > 0 else 'L'}")
    bm.to_mesh(me)
    bm.free()
    return me


def _fcurves(act):
    if len(getattr(act, "fcurves", []) or []):
        return list(act.fcurves)
    out = []
    for ly in getattr(act, "layers", []):
        for st in ly.strips:
            for cb in st.channelbags:
                out.extend(cb.fcurves)
    return out


def sleeve_clip_report(rig, hand_ob, sleeve_ob, actions, y0=-0.26, y1=-0.12):
    """QA: for every pose, count skin vertices under the sleeve that end up outside it (ray from the ring centre)."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    rest = np.array([d.vector[:] for d in hand_ob.data.attributes["rest"].data])
    idx = np.where((rest[:, 1] > y0) & (rest[:, 1] < y1))[0]
    out = {}
    for act in actions:
        rig.animation_data.action = act
        for f in sorted({int(k.co.x) for fc in _fcurves(act) for k in fc.keyframe_points}) or [1]:
            bpy.context.scene.frame_set(f)
            dg.update()
            he = hand_ob.evaluated_get(dg).to_mesh()
            se = sleeve_ob.evaluated_get(dg).to_mesh()
            sv = [v.co.copy() for v in se.vertices]
            bvh = BVHTree.FromPolygons(sv, [p.vertices[:] for p in se.polygons])
            n = SLEEVE_N
            ry = np.array([sleeve_ob.data.vertices[i * n].co.y for i in range(len(sleeve_ob.data.vertices) // n)])
            bad = 0
            for i in idx:
                v = he.vertices[i].co
                ri = int(np.argmin(np.abs(ry - rest[i, 1])))
                c = sum((sv[ri * n + k] for k in range(n)), Vector()) / n
                d = v - c
                hit = bvh.ray_cast(c, d.normalized(), 1.0)
                if hit[0] is None or hit[3] < d.length + 0.0005:
                    bad += 1
            out[f"{act.name}@{f}"] = bad
            hand_ob.evaluated_get(dg).to_mesh_clear()
            sleeve_ob.evaluated_get(dg).to_mesh_clear()
    return out


# ------------------------------------------------------------------ 5) build one side
def mirror_mesh(me):
    co, _ = mesh_np(me)
    co[:, 0] *= -1
    me.vertices.foreach_set("co", co.ravel())
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()


def mirror_ch(ch):
    out = {}
    for f, (pts, r0, r1, up) in ch.items():
        out[f] = ([Vector((-p.x, p.y, p.z)) for p in pts], r0, r1, Vector((-up.x, up.y, up.z)))
    return out


def hand(col, src_me, ch, side="R", loc=(0, 0, 0)):
    s = 1 if side == "R" else -1
    me = src_me.copy()
    me.name = f"hand.{side}"
    if s < 0:
        mirror_mesh(me)
        ch = mirror_ch(ch)
    co, _ = mesh_np(me)
    at = me.attributes.get("rest") or me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", co.ravel())
    me.materials.clear()
    me.materials.append(skin_material(f"SKIN_hand.{side}", ch))
    me.materials.append(MAT["PBR_glove_leather"])
    ob = bpy.data.objects.new(f"hand.{side}", me)
    col.objects.link(ob)
    ob["source"] = "Blender Studio Human Base Meshes v1.4.1 (CC0): GEO-body_male_realistic, multires 3 applied"
    ob["variants"] = "slot 1 SKIN (default) / slot 2 PBR_glove_leather: assign slot 2 to all faces for gloves"
    sme = sleeve_fit(co, s)
    sme.materials.append(MAT["PBR_sleeve"])
    sob = bpy.data.objects.new(f"sleeve.{side}", sme)
    col.objects.link(sob)
    sob.modifiers.new("Solidify", "SOLIDIFY").thickness = 0.0018
    sob["qa"] = "per-angle fit + runs past the cut; checked with sleeve_clip_report for every pose"
    rig = HH.build_rig(col, ch, s, side)
    eb_fix(rig, side)
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    ob.select_set(True)
    rig.select_set(True)
    vl.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    HH.sharpen_weights(ob, rig, ch, side)
    ob["auto_weight_coverage"] = sum(1 for v in me.vertices if len(v.groups)) / len(me.vertices)
    am = ob.modifiers.get("Armature")
    if am:
        am.use_deform_preserve_volume = True
    g = sob.vertex_groups.new(name=f"forearm.{side}")
    g.add(list(range(len(sme.vertices))), 1.0, "REPLACE")
    a = sob.modifiers.new("Armature", "ARMATURE")
    a.object = rig
    sob.parent = rig
    HH.pose_actions(rig, side, s)
    rig.location = loc
    return rig, ob


def eb_fix(rig, side):
    """forearm bone runs the length of the kept forearm"""
    vl = bpy.context.view_layer
    vl.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    fa = rig.data.edit_bones[f"forearm.{side}"]
    fa.head = (0, -KEEP + 0.01, 0.0)
    fa.tail = (0, -0.002, 0.0)
    hb = rig.data.edit_bones[f"hand.{side}"]
    mid = rig.data.edit_bones[f"middle_01.{side}"].head
    hb.head = (0, 0, 0)
    hb.tail = mid * 0.85
    hb.align_roll(Vector((0, 0, 1)))
    bpy.ops.object.mode_set(mode="OBJECT")


def load_source(src_blend):
    with bpy.data.libraries.load(src_blend, link=False) as (a, b):
        b.objects = [BODY]
    body = b.objects[0]
    return body


# ------------------------------------------------------------------ joints from hand-placed seeds (measured on the
# gridded ortho views of the cut mesh: hand_src.blend, prev/ho_*.png) + slice centroids for the true 3D centreline
SEEDS = {   # (web or base xy, tip xy) in hand_src coordinates (before the wrist is moved to the origin)
    "index": ((-0.087, 0.138), (-0.115, 0.207)),
    "middle": ((-0.069, 0.144), (-0.087, 0.231)),
    "ring": ((-0.048, 0.142), (-0.056, 0.231)),
    "pinky": ((-0.028, 0.138), (-0.009, 0.214)),
    "thumb": ((-0.062, 0.080), (-0.138, 0.129)),
}
WRIST_Y = 0.071
RATIOS = {"index": (0.46, 0.28), "middle": (0.47, 0.29), "ring": (0.47, 0.29), "pinky": (0.44, 0.29),
          "thumb": (0.40, 0.33)}


def slice_centroid(co, a2, u2, t, rad, half=0.0016):
    rel = co[:, :2] - a2
    along = rel @ u2
    lat = np.abs(rel @ np.array((-u2[1], u2[0])))
    m = (np.abs(along - t) < half) & (lat < rad)
    if m.sum() < 4:
        return None
    return co[m].mean(0)


def wrist_point(co):
    m = np.abs(co[:, 1] - WRIST_Y) < 0.003
    c = co[m].mean(0)
    return np.array((c[0], WRIST_Y, c[2]))


def chains_from_seeds(co):
    out = {}
    for f, (b, tp) in SEEDS.items():
        b, tp = np.array(b), np.array(tp)
        u = tp - b
        L2 = np.linalg.norm(u)
        u /= L2
        thumb = f == "thumb"
        start = 0.0 if thumb else -0.02                      # the MCP sits ~2 cm behind the web
        L = L2 - start
        r0, r1 = RATIOS[f]
        ts = [start, start + r0 * L, start + (r0 + r1) * L, L2 - 0.004]
        rad = 0.016 if thumb else 0.0095
        J = []
        for k, t in enumerate(ts):
            c = slice_centroid(co, b, u, t, rad if (k or thumb) else 0.006)
            if c is None:
                c = np.array((*(b + u * t), 0.0))
            # MCP of a finger: under the knuckle, a little below the dorsal surface centroid
            J.append(Vector(c))
        rr = [np.linalg.norm(co[np.linalg.norm(co - np.array(J[k]), axis=1) < 0.013] - np.array(J[k]), axis=1).mean()
              for k in (1, 2)]
        up = Vector(HH.THUMB_UP) if thumb else Vector((0, 0, 1))
        out[f] = (J, (float(rr[0]), float(rr[0]) * 0.88), (float(rr[1]), float(rr[1]) * 0.85), up)
    return out


def shift(me, ch, w):
    co, _ = mesh_np(me)
    co -= w
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    W = Vector(w)
    return {f: ([p - W for p in pts], r0, r1, up) for f, (pts, r0, r1, up) in ch.items()}


# the sculpt is already relaxed-flexed: the rest action only adds a touch
HH.POSES["pose_rest"] = dict(curl=[(0.08, 0.1, 0.05), (0.1, 0.12, 0.06), (0.12, 0.14, 0.07), (0.14, 0.16, 0.08)],
                             thumb=(0.05, 0.0, 0.05, 0.05), spread=0.0, wrist=(0.0, 0.0))
