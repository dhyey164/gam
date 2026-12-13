"""Toon koi: simple primitive fish with patterns and a swim cycle."""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from toonreel.toon import MB, key, _finish

PATTERNS = {
    # body colour, patch colour, patch count
    "kohaku": ("#f7f4ee", "#e2492f", 3),
    "ogon": ("#f2a33a", None, 0),
    "showa": ("#f7f4ee", "#e2492f", 2),
    "sanke": ("#f7f4ee", "#e2492f", 2),
    "tock": ("#f5f3ee", "#d7262e", 3),        # Tock, the channel mascot (kohaku)
    "orange": ("#ff7a2f", None, 0),
}


def _fin(name, pts):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    bm.faces.new(vs)
    obj = _finish(name, bm)
    th = obj.modifiers.new("Thick", "SOLIDIFY")
    th.thickness = 0.012
    th.offset = 0
    return obj


def make_koi(scene_obj, t, name, length=0.6, pattern="kohaku", seed=0):
    """Return (root, tail_pivot). Fish points along local +X, back up (+Z)."""
    rnd = random.Random(seed)
    body_col, patch_col, n_patch = PATTERNS[pattern]
    L = length
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)

    # body: sphere, tapered toward the tail
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.5)
    for v in bm.verts:
        x = v.co.x                         # -0.5 (tail) .. 0.5 (head)
        taper = 0.55 + 0.45 * min(1, (x + 0.5) / 0.6)
        v.co.y *= 0.32 * taper
        v.co.z *= 0.30 * taper + (0.04 if v.co.z > 0 else 0)
        v.co *= L
    for f in bm.faces:
        f.smooth = True
    body = _finish(name + "Body", bm)
    body.parent = root
    scene_obj.mk(body, body_col, 0.012 * L / 0.6 + 0.004)

    # patches sit on the back, slightly proud of the body
    if patch_col:
        mb = MB()
        xs = sorted(rnd.uniform(-0.25, 0.38) for _ in range(n_patch))
        for x in xs:
            taper = 0.55 + 0.45 * min(1, (x + 0.5) / 0.6)
            mb.sphere((x * L, rnd.uniform(-0.03, 0.03) * L, 0.1 * taper * L),
                      0.12 * L, scale=(rnd.uniform(1.1, 1.6), 1.25 * taper, 0.55 * taper), segs=14, rings=8)
        if pattern in ("showa", "sanke"):
            for _ in range(2):
                x = rnd.uniform(-0.2, 0.3)
                mb.sphere((x * L, rnd.uniform(-0.04, 0.04) * L, 0.11 * L), 0.06 * L, scale=(1.4, 1.1, 0.5),
                          segs=10, rings=6)
        po = mb.obj(name + "Patch")
        po.parent = root
        scene_obj.mk(po, patch_col, 0.006 * L / 0.6 + 0.003)

    # eyes
    eyes = MB()
    for s in (-1, 1):
        eyes.sphere((0.38 * L, s * 0.085 * L, 0.04 * L), 0.022 * L, segs=8, rings=6)
    eo = eyes.obj(name + "Eyes")
    eo.parent = root
    scene_obj.mk(eo, "#1c1b22", 0)

    fin_col = body_col if pattern != "kohaku" else "#f3e9dc"
    # dorsal fin
    dor = _fin(name + "Dorsal", [(0.15 * L, 0, 0.12 * L), (-0.18 * L, 0, 0.1 * L), (-0.12 * L, 0, 0.2 * L),
                                  (0.08 * L, 0, 0.19 * L)])
    dor.parent = root
    scene_obj.mk(dor, fin_col, 0.005)
    # pectoral fins
    for s in (-1, 1):
        pf = _fin(name + f"Pec{s}", [(0.22 * L, s * 0.09 * L, -0.04 * L), (0.05 * L, s * 0.24 * L, -0.08 * L),
                                     (0.12 * L, s * 0.1 * L, -0.06 * L)])
        pf.parent = root
        scene_obj.mk(pf, fin_col, 0.004)
    # tail on a pivot so it can wag
    piv = bpy.data.objects.new(name + "TailPivot", None)
    bpy.context.scene.collection.objects.link(piv)
    piv.parent = root
    piv.location = (-0.46 * L, 0, 0)
    tail = _fin(name + "Tail", [(0, 0, 0), (-0.22 * L, 0, 0.16 * L), (-0.14 * L, 0, 0.0),
                                 (-0.22 * L, 0, -0.14 * L)])
    tail.parent = piv
    scene_obj.mk(tail, fin_col if pattern != "ogon" else "#f6b85a", 0.005)
    # fins are vertical in the xz plane; the tail wags about z
    return root, piv


def swim(root, piv, path, f0, f1, wag_period=10, amp=18, bank=0.0, seed=0):
    """Move along waypoints [(x, y, z)] between frames f0..f1, facing travel direction."""
    rnd = random.Random(seed)
    pts = [Vector(p) for p in path]
    n = len(pts) - 1
    for i, p in enumerate(pts):
        f = f0 + (f1 - f0) * i / max(1, n)
        nxt = pts[min(i + 1, n)] if i < n else p + (p - pts[i - 1])
        d = nxt - p if i < n else p - pts[i - 1]
        yaw = math.atan2(d.y, d.x)
        key(root, "location", int(round(f)), tuple(p))
        key(root, "rotation_euler", int(round(f)), (bank, 0, yaw))
    ph = rnd.uniform(0, 1) * wag_period
    k = f0
    while k <= f1:
        a = math.radians(amp) * math.sin(2 * math.pi * (k + ph) / wag_period)
        key(piv, "rotation_euler", int(k), (0, 0, a))
        k += max(1, wag_period // 4)


def unwrap_yaw(root):
    """Avoid 360-degree spins between keyframes after swim()."""
    ad = root.animation_data
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad.action):
        if fc.data_path == "rotation_euler" and fc.array_index == 2:
            prev = None
            for kp in fc.keyframe_points:
                if prev is not None:
                    while kp.co.y - prev > math.pi:
                        kp.co.y -= 2 * math.pi
                    while kp.co.y - prev < -math.pi:
                        kp.co.y += 2 * math.pi
                    kp.handle_left.y = kp.handle_right.y = kp.co.y
                prev = kp.co.y
            fc.update()


def _fcurves(action):
    if hasattr(action, "fcurves") and action.fcurves is not None:
        try:
            return list(action.fcurves)
        except Exception:
            pass
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out
