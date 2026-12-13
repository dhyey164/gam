"""Fish swim rig: whole-body S-bend (Simple Deform on every body part, shared origin),
tail that follows the bent spine and wags, banking into turns, pitch from climb, and
tail-beat frequency tied to speed (burst-and-glide)."""
import math

import bpy
from mathutils import Vector

from toonreel.toon import key, set_interp

BEND_AT = 0.2      # bend origin, in body lengths ahead of the centre (head stays steadier than the tail)
TAIL_X = -0.46     # tail pivot (matches toonreel.koi)


def rig_bend(root, L):
    org = bpy.data.objects.new(root.name + "BendOrigin", None)
    bpy.context.scene.collection.objects.link(org)
    org.parent = root
    org.location = (BEND_AT * L, 0, 0)
    parts = []
    for ch in root.children:
        if ch.type != "MESH":
            continue
        m = ch.modifiers.new("Bend", "SIMPLE_DEFORM")
        m.deform_method = "BEND"
        m.deform_axis = "Z"
        m.origin = org
        ch.modifiers.move(len(ch.modifiers) - 1, 0)
        xs = [v.co.x for v in ch.data.vertices]
        parts.append((ch, max(xs) - min(xs)))
    return parts


SPINE = [f"spine_{i:02d}" for i in range(1, 8)]      # bone names of rigged koi (library char_koi_*)
TAIL_BONES = ("tail_top", "tail_mid", "tail_bot")


def _is_rig(root):
    return root.type == "ARMATURE" and all(b in root.pose.bones for b in SPINE)


def _key_rig(root, L, f, k, wag, phase, amp=0.0):
    """Rigged koi: the same bend and wag as the modifier path, as bone yaws. Head bone stays straight
    (bend origin ahead of centre), each body bone turns by curvature x its length, the tail lobes wag
    with a small lag between them, the fins flutter."""
    pb = root.pose.bones
    n_sp = len(SPINE) - 1
    for n, name in enumerate(SPINE[1:], 1):
        ln = pb[name].bone.length
        # travelling wave head -> tail on top of the path curve: amplitude grows toward the tail, each bone
        # lags the one in front, so the body ripples instead of hinging
        wave = 0.32 * amp * (n / n_sp) ** 1.6 * math.sin(phase - 0.55 * (n_sp - n))
        _key_bone(pb[name], f, (0.0, 0.0, -k * ln - wave))
    for n, name in enumerate(TAIL_BONES):
        if name in pb:
            _key_bone(pb[name], f, (0.0, 0.0, -amp * 0.8 * math.sin(phase - 0.6 - 0.25 * n)))
    for side, sg in (("L", 1), ("R", -1)):
        if "pec_1." + side in pb:
            _key_bone(pb["pec_1." + side], f, (sg * 0.1 * math.sin(phase * 2), 0.0, 0.1 + 0.08 * math.sin(phase - 1)))
            _key_bone(pb["pec_2." + side], f, (sg * 0.15 * math.sin(phase * 2 - 0.9), 0.0, 0.08))
    if "dorsal_2" in pb:
        _key_bone(pb["dorsal_2"], f, (0.0, 0.0, -0.5 * amp * math.sin(phase - 1.2)))


def _key_bone(pb, f, rot):
    pb.rotation_mode = "XYZ"
    key(pb, "rotation_euler", f, rot, "LINEAR")


def _key_lin(obj, path, f, value):
    key(obj, path, f, value, "LINEAR")


def animate_fish(root, piv, L, f0, f1, pos_fn, vis_fn, speed_fn, seed=0, period=12.0, step=2, max_bank=0.4,
                 max_pitch=0.3):
    """pos_fn(f)->Vector, vis_fn(f)->scale tuple, speed_fn(f)->relative speed (1 = cruise).
    root is either a koi.py-style empty with mesh children (piv = tail pivot) or a rigged koi armature
    from the asset library (piv = None): the rig gets bone keys instead of Bend modifiers."""
    rigged = _is_rig(root)
    if rigged and root.animation_data:
        for tr in root.animation_data.nla_tracks:      # the library's own actions must not add on top
            tr.mute = True
    parts = [] if rigged else rig_bend(root, L)
    if rigged:
        step = 1          # the wag period is ~8-12 frames: keys every 2 frames turn the sine into a zig-zag
        max_bank = min(max_bank, 0.25)   # long fins exaggerate the roll: rigged koi bank less
    fr = list(range(f0 - 3, f1 + 4))
    P = {f: Vector(pos_fn(f)) for f in fr}
    # heading from the path (unwrapped), smoothed
    yaw, prev = {}, None
    for f in fr[1:-1]:
        d = P[f + 1] - P[f - 1]
        if d.xy.length < 1e-5 and prev is not None:
            a = prev
        else:
            a = math.atan2(d.y, d.x)
            if prev is not None:
                while a - prev > math.pi:
                    a -= math.tau
                while a - prev < -math.pi:
                    a += math.tau
        yaw[f] = prev = a
    ks = [f for f in fr[1:-1]]
    sy = {}
    for f in ks:
        r = 4 if rigged else 2      # rigs: wider window, so banking and turns ease in instead of twitching
        win = [yaw[g] for g in range(f - r, f + r + 1) if g in yaw]
        sy[f] = sum(win) / len(win)
    ph = (seed * 1.7) % math.tau
    phase = {}
    for f in range(f0, f1 + 1):
        ph += math.tau / period * (0.45 + 0.75 * min(2.2, speed_fn(f)))
        phase[f] = ph
    x0 = TAIL_X * L - BEND_AT * L
    for f in range(f0, f1 + 1, step) if (f1 - f0) % step == 0 else list(range(f0, f1 + 1, step)) + [f1]:
        p = P[f]
        d = P[f + 1] - P[f - 1]
        hs = max(1e-5, d.xy.length)
        pitch = max(-max_pitch, min(max_pitch, -math.atan2(d.z, hs)))   # koi glide level; slow bobbing != diving
        rate = (sy.get(f + 1, sy[f]) - sy.get(f - 1, sy[f])) / 2
        roll = max(-max_bank, min(max_bank, -rate * 9))
        spd = speed_fn(f)
        amp = math.radians(22) * (0.55 + 0.35 * min(1.6, spd))
        bend = 0.2 * (0.6 + 0.4 * min(1.5, spd)) * math.sin(phase[f] - 1.3) + max(-0.55, min(0.55, rate * 7))
        k = bend / L
        _key_lin(root, "location", f, tuple(p))
        _key_lin(root, "rotation_euler", f, (roll, pitch, sy[f]))
        _key_lin(root, "scale", f, tuple(vis_fn(f)))
        if rigged:
            _key_rig(root, L, f, k, amp * math.sin(phase[f]), phase[f], amp)
            continue
        for ob, ext in parts:
            ob.modifiers["Bend"].angle = k * ext
            ob.keyframe_insert('modifiers["Bend"].angle', frame=f)
            set_interp(ob, 'modifiers["Bend"].angle', f, "LINEAR")
        if abs(k) > 1e-6:
            dx, dy = math.sin(x0 * k) / k, (1 - math.cos(x0 * k)) / k
        else:
            dx, dy = x0, 0.0
        _key_lin(piv, "location", f, (BEND_AT * L + dx, dy, 0))
        _key_lin(piv, "rotation_euler", f, (0, 0, x0 * k + amp * math.sin(phase[f])))
