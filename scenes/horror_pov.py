"""Horror direction, 10 s found-footage POV ("Last Tube", part 2).

You wake on the wet floor of the underpass with a gasp, push yourself up, look around in a panic. Down
the tunnel a dead tube flickers on, and something very tall is standing under it. It tilts its head.
Then it runs at you, and every light it passes dies.

Set: scenes/horror_test.py (built with BUILD_ONLY). Camera: a body camera, handheld shake, breathing,
footstep jolts (the owner asked for shaky found footage: this direction is exempt from the C15 no-wiggle rule).

    .venv/bin/python scenes/horror_pov.py --out out/horror_pov/frames [--scale 50] [--samples 16]
                                          [--start 0] [--end 300] [--step 1]
"""
import math
import os
import random
import runpy
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def arg(name, default):
    return type(default)(argv[argv.index(name) + 1]) if name in argv else default


OUT = arg("--out", "out/horror_pov/frames")
SCALE = arg("--scale", 50)
SAMPLES = arg("--samples", 16)
F0, F1, STEP = arg("--start", 0), arg("--end", 300), arg("--step", 1)
FPS = 30

HERE = os.path.dirname(os.path.abspath(__file__))
G = runpy.run_path(os.path.join(HERE, "horror_test.py"), init_globals={"BUILD_ONLY": True})
sc = bpy.context.scene
W, H = G["W"], G["H"]

# the still's figure is replaced by an animated one
for n in [o.name for o in sc.objects if o.name.startswith(("Figure", "Sphere"))]:
    bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)


def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- tubes: own material + light each, so they flicker
TUBE_BASE = {-2.0: 0, 1.2: 30, 4.2: 6, 7.2: 0, 10.4: 140, 13.6: 0, 16.8: 0, 20.0: 6, 23.2: 0, 26.4: 0}
TUBE_LIT = {16.8: 110, -2.0: 70}   # dead tubes: one flickers on over it, one over you at the end
TUBES = {}
for y in TUBE_BASE:
    if f"Tube{y}" not in bpy.data.objects:          # a dead fixture just behind where you wake up
        G["box"](f"Fixture{y}", (0, y, H - 0.03), (0.22, 1.3, 0.06), G["M_METAL"])
        G["cyl"](f"Tube{y}", (0, y - 0.6, H - 0.085), (0, y + 0.6, H - 0.085), 0.018, None, 12)
    ob = bpy.data.objects[f"Tube{y}"]
    m = bpy.data.materials.new(f"TubeE{y}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.82, 1.0, 0.86, 1)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], out.inputs[0])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    li = next((o for o in sc.objects if o.type == "LIGHT" and o.data.type == "AREA"
               and abs(o.location.y - y) < 0.01 and o.location.z > 2), None)
    if li is None:
        bpy.ops.object.light_add(type="AREA", location=(0, y, H - 0.11))
        li = bpy.context.active_object
        li.data.shape = "RECTANGLE"
        li.data.size, li.data.size_y = 0.06, 1.2
        li.data.color = (0.82, 1.0, 0.86)
        li.data.spread = math.radians(160)
    TUBES[y] = (e, li)
ff_rng = random.Random(11)
FLICK = {(y, f): ff_rng.random() for y in TUBE_BASE for f in range(320)}

# ---------------------------------------------------------------- timeline (frames)
APPEAR = 150          # the far tube stutters on: it is there
TWITCH = 184          # head snaps sideways
RUN0, RUN1 = 198, 282 # it runs
REACH = 279           # arm comes up at the lens
DARK = 287            # every light dies
DROP = 288            # camera falls
FX0, FY0, FY1 = 0.2, 17.2, -2.25


def fig_y(f):
    u = min(1.0, max(0.0, (f - RUN0) / (RUN1 - RUN0)))
    return FY0 + (FY1 - FY0) * u ** 1.45


def tube_level(y, f):
    """0..1 times the tube's energy (the lit value for TUBE_LIT ones)."""
    r = FLICK[(y, f)]
    if f >= DARK:
        return 0.0
    if y == -2.0:       # over you: stutters on as it arrives, shows it, dies
        return 0.0 if f < REACH - 4 else (1.0 if r > 0.3 or f >= REACH + 2 else 0.0)
    if y in TUBE_LIT:
        if f < APPEAR:
            return 0.0
        seq = {APPEAR: 1, APPEAR + 1: 0.3, APPEAR + 2: 0, APPEAR + 3: 0, APPEAR + 4: 1, APPEAR + 5: 0,
               APPEAR + 8: 1}
        if f - APPEAR < 9:
            return seq.get(f, 0.0)
        if RUN0 <= f:
            return 0.0 if f > RUN0 + 6 else (1.0 if r > 0.5 else 0.0)
        return 0.15 if r < 0.06 else 1.0           # the odd stutter
    # a tube it is running under stutters, then dies once it's passed
    if f >= RUN0:
        d = fig_y(f) - y
        if d < -1.0:
            return 0.0
        if d < 3.5:
            return 1.0 if r > 0.55 else 0.05
    if y == 1.2 and f >= REACH:
        return 1.0 if r > 0.5 else 0.0
    return 1.0


def set_lights(f):
    for y, (e, li) in TUBES.items():
        base = TUBE_LIT.get(y, TUBE_BASE[y])
        k = tube_level(y, f) if base else 0.0
        li.data.energy = base * k
        li.hide_render = base * k <= 0
        e.inputs["Strength"].default_value = (18.0 if base > 20 else 2.5) * k


# ---------------------------------------------------------------- the creature
RAD = {"pelvis": 0.13, "belly": 0.085, "chest": 0.15, "neck": 0.045, "head": 0.1, "crown": 0.088, "jaw": 0.055,
       "hip": 0.095, "knee": 0.062, "ankle": 0.042, "toe": 0.03, "shoulder": 0.07, "elbow": 0.05, "wrist": 0.03}
MAIN = ["pelvis", "belly", "chest", "neck", "head", "crown", "jaw"] + \
       [j + s for s in "LR" for j in ("hip", "knee", "ankle", "toe", "shoulder", "elbow", "wrist")]
EDGES = [("pelvis", "belly"), ("belly", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "crown"),
         ("head", "jaw")]
for s in "LR":
    EDGES += [("pelvis", f"hip{s}"), ("chest", f"shoulder{s}"), (f"ankle{s}", f"toe{s}")]
LIMBS = [(a + s, b + s) for s in "LR" for a, b in
         (("hip", "knee"), ("knee", "ankle"), ("shoulder", "elbow"), ("elbow", "wrist"))]
MIDS = ((0.3, 0.8), (0.62, 0.68))


def build_names():
    names, rad, edges = list(MAIN), {n: RAD[n.rstrip("LR")] for n in MAIN}, list(EDGES)
    for a, b in LIMBS:
        prev = a
        for t, k in MIDS:
            m = f"{a}_{b}_{t}"
            names.append(m)
            rad[m] = k * min(rad[a], rad[b])
            edges.append((prev, m))
            prev = m
        edges.append((prev, b))
    for s in "LR":
        for k in range(4):
            prev = f"wrist{s}"
            for seg, r in zip("abmc", (0.019, 0.014, 0.011, 0.006)):
                n = f"{s}f{k}{seg}"
                names.append(n)
                rad[n] = r
                edges.append((prev, n))
                prev = n
    return names, rad, edges


NAMES, RADS, FEDGES = build_names()
IDX = {n: i for i, n in enumerate(NAMES)}


def ik(hip, ankle, l1, l2, fwd):
    d = ankle - hip
    dist = min(d.length, (l1 + l2) * 0.995)
    dn = d.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    perp = (fwd - dn * fwd.dot(dn)).normalized()
    return hip + dn * a + perp * h, hip + dn * dist


def stand_pose(f, y0):
    """The still's pose with both arms hanging; head twitches sideways at TWITCH."""
    o = Vector((FX0, y0, 0))
    tw = smooth((f - TWITCH) / 3.0)
    sway = 0.015 * math.sin(f * 0.21)
    P = {
        "pelvis": (0, 0, 1.32), "belly": (0, -0.06, 1.62), "chest": (sway, -0.16, 1.92),
        "neck": (0.03 + sway, -0.32, 2.24), "head": (0.12 + 0.05 * tw, -0.44, 2.2 - 0.03 * tw),
        "crown": (0.24 + 0.1 * tw, -0.46, 2.29 - 0.06 * tw), "jaw": (0.05, -0.5 - 0.02 * tw, 2.1 - 0.05 * tw),
    }
    for s, sg in (("L", -1), ("R", 1)):
        P.update({f"hip{s}": (sg * 0.13, 0, 1.25), f"knee{s}": (sg * 0.2, -0.24, 0.7),
                  f"ankle{s}": (sg * 0.15, 0.03, 0.08), f"toe{s}": (sg * 0.17, -0.2, 0.02),
                  f"shoulder{s}": (sg * 0.27, -0.16, 2.06)})
    P.update({"elbowL": (-0.38, -0.22, 1.4), "wristL": (-0.4, -0.26, 0.58),
              "elbowR": (0.4, -0.3, 1.42), "wristR": (0.46, -0.38, 0.62)})
    P = {k: o + Vector(v) for k, v in P.items()}
    hands = {"L": (Vector((-0.05, -0.1, -1)), 50, Vector((0, -0.6, 0))),
             "R": (Vector((0.05, -0.15, -1)), 55, Vector((0, -0.6, 0)))}
    return P, hands


def run_pose(f, y0):
    dist = FY0 - y0
    ph = 2 * math.pi * dist / 2.7
    o = Vector((FX0 + 0.06 * math.sin(ph), y0, 0))
    fwd = Vector((0, -1, 0))
    bob = 0.07 * math.cos(2 * ph)
    pel = Vector((0, 0, 1.12 + bob))
    P = {"pelvis": pel, "belly": pel + Vector((0, -0.12, 0.28)), "chest": pel + Vector((0, -0.34, 0.6)),
         "neck": pel + Vector((0, -0.58, 0.9)), "head": pel + Vector((0.04, -0.74, 0.9)),
         "crown": pel + Vector((0.08, -0.84, 0.98)), "jaw": pel + Vector((0.0, -0.8, 0.78))}
    P["crown"] = P["crown"] + Vector((0.12, 0, -0.04))     # head cocked over, the way it was standing
    P["head"] = P["head"] + Vector((0.04, 0, 0))
    jerk = 0.06 * math.sin(f * 1.7) * math.sin(f * 0.37)       # the head never stops ticking
    for k in ("head", "crown", "jaw"):
        P[k] = P[k] + Vector((jerk, 0, 0))
    hands = {}
    for s, sg, off in (("L", -1, 0.0), ("R", 1, math.pi)):
        th = ph + off
        hip = pel + Vector((sg * 0.13, 0, -0.07))
        foot = hip + fwd * (0.62 * math.cos(th) - 0.1)
        foot.z = 0.08 + 0.38 * max(0.0, -math.sin(th))
        knee, ank = ik(hip, foot, 0.6, 0.67, fwd)
        P[f"hip{s}"], P[f"knee{s}"], P[f"ankle{s}"] = hip, knee, ank
        P[f"toe{s}"] = ank + fwd * 0.2 + Vector((0, 0, -0.05))
        sh = P["chest"] + Vector((sg * 0.27, 0.02, 0.12))
        a = 0.75 * math.sin(th + math.pi)                      # arms swing against the legs
        up = Vector((0, -math.sin(a), -math.cos(a))) * 0.6
        a2 = a + 0.5 + 0.3 * math.sin(th + math.pi - 0.8)        # forearm lags, hands trail
        lo = Vector((sg * 0.06, -math.sin(a2), -math.cos(a2))).normalized() * 0.82
        P[f"shoulder{s}"], P[f"elbow{s}"], P[f"wrist{s}"] = sh, sh + up, sh + up + lo
        hands[s] = (lo.normalized(), 60, Vector((0, 0.5, 0)))
    P = {k: o + v for k, v in P.items()}
    return P, hands


def reach_pose(P, hands, cam):
    """Right arm comes up at the lens, fingers spread."""
    sh = P["shoulderR"]
    tgt = cam + Vector((0.05, 0.25, -0.05))
    d = (tgt - sh)
    dn = d.normalized()
    ln = min(d.length, 1.38)
    el = sh + dn * 0.6 + Vector((0.05, 0, 0.12))
    wr = sh + dn * ln
    P = dict(P)
    P["elbowR"], P["wristR"] = el, wr
    hands = dict(hands)
    hands["R"] = (dn, 95, Vector((0, 0, -0.3)))
    return P, hands


def creature(f, cam):
    y0 = fig_y(f)
    if f < RUN0:
        P, hands = stand_pose(f, y0)
    else:
        P1, h1 = run_pose(f, y0)
        k = smooth((f - RUN0) / 8.0)
        if k < 1:
            P0, _ = stand_pose(f, y0)
            P1 = {n: P0[n].lerp(P1[n], k) for n in P1}
        P, hands = P1, h1
        if f >= REACH:
            P2, h2 = reach_pose(P, hands, cam)
            k = smooth((f - REACH) / 7.0)
            P = {n: P[n].lerp(P2[n], k) for n in P}
            hands = h2 if k > 0.5 else hands
    for a, b in LIMBS:
        for t, _ in MIDS:
            P[f"{a}_{b}_{t}"] = P[a].lerp(P[b], t)
    for s, (d0, fan, curl) in hands.items():
        w = P[f"wrist{s}"]
        d0 = d0.normalized()
        axis = d0.cross(Vector((0, 1, 0)) if abs(d0.y) < 0.9 else Vector((1, 0, 0))).normalized()
        for k in range(4):
            d = (Matrix.Rotation(math.radians((k - 1.5) / 1.5 * fan / 2), 3, axis) @ d0).normalized()
            ln = 0.32 * (0.82, 1.0, 0.96, 0.78)[k]
            base = w + d * 0.06
            kn = base + d * ln * 0.45
            mid = kn + (d + curl * 0.6).normalized() * ln * 0.32
            tip = mid + (d + curl * 1.4).normalized() * ln * 0.25
            for seg, p in zip("abmc", (base, kn, mid, tip)):
                P[f"{s}f{k}{seg}"] = p
    for n, p in P.items():         # nothing goes through the floor
        p.z = max(p.z, RADS.get(n, 0.02) * 0.8)
    return P


me = bpy.data.meshes.new("Creature")
me.from_pydata([(0, 0, 0)] * len(NAMES), [(IDX[a], IDX[b]) for a, b in FEDGES], [])
me.update()
body = bpy.data.objects.new("Creature", me)
sc.collection.objects.link(body)
body.modifiers.new("Skin", "SKIN")
for n, i in IDX.items():
    me.skin_vertices[0].data[i].radius = (RADS[n], RADS[n])
me.skin_vertices[0].data[IDX["pelvis"]].use_root = True
sub = body.modifiers.new("Sub", "SUBSURF")
sub.levels = sub.render_levels = 2
dsp = body.modifiers.new("Disp", "DISPLACE")
dsp.texture = bpy.data.textures["Ribs"]
dsp.strength = 0.012
me.materials.append(G["M_SKIN"])

M_EYE = bpy.data.materials["Eye"]
eye_em = M_EYE.node_tree.nodes["Emission"]
EYES = []
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.009)
    e = bpy.context.active_object
    e.data.materials.append(M_EYE)
    EYES.append((s, e))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03)
MOUTH = bpy.context.active_object
MOUTH.data.materials.append(bpy.data.materials["Mouth"])


def place_creature(f, cam):
    vis = f >= APPEAR
    for ob in [body, MOUTH] + [e for _, e in EYES]:
        ob.hide_render = not vis
    if not vis:
        return 99.0
    P = creature(f, cam)
    for n, i in IDX.items():
        me.vertices[i].co = P[n]
    me.update()
    head, neck, crown, jaw = P["head"], P["neck"], P["crown"], P["jaw"]
    up = (crown - head).normalized()
    fwd = (jaw - neck)
    fwd = (fwd - up * fwd.dot(up)).normalized()
    side = fwd.cross(up).normalized()
    for s, e in EYES:
        e.location = head + fwd * 0.1 + side * s * 0.036 - up * 0.015
    MOUTH.location = jaw + fwd * 0.035 - up * 0.01
    MOUTH.rotation_mode = "QUATERNION"
    MOUTH.rotation_quaternion = Matrix((side, fwd, up)).transposed().to_quaternion()
    MOUTH.scale = (0.9, 0.5, 1.6 + 0.6 * smooth((f - RUN0) / 10))
    eye_em.inputs["Strength"].default_value = 0.6 if f < REACH else 4.0
    return (head - cam).length


# ---------------------------------------------------------------- the body camera
# (frame, position, yaw, pitch, roll, lens). yaw +: turn left; roll +: counter-clockwise.
KEYS = [
    (0, (0.15, 0.2, 0.13), 8, -3, -82, 22),
    (58, (0.15, 0.2, 0.13), 6, -2, -80, 22),
    (70, (0.12, 0.24, 0.32), 4, -12, -48, 22),       # shoves up off the floor
    (90, (0.05, 0.3, 0.82), 0, -16, -6, 22),         # sitting up, looking at the floor
    (101, (0.05, 0.3, 0.84), 58, -4, 5, 22),         # left
    (112, (0.05, 0.3, 0.84), 52, -2, 3, 22),
    (120, (0.05, 0.3, 0.84), -48, -3, -5, 22),       # right
    (131, (0.05, 0.3, 0.84), -42, 0, -3, 22),
    (143, (0.05, 0.3, 0.86), 3, 4, 1, 22),           # back down the tunnel
    (160, (0.05, 0.3, 0.86), 0, 5, 0, 22),
    (176, (0.05, 0.33, 0.87), -1, 6, 0, 33),         # peers, zooms in
    (196, (0.05, 0.33, 0.87), 0, 6, 0, 34),
    (206, (0.0, 0.05, 0.98), 2, 8, 4, 24),           # flinch back
    (232, (-0.1, -1.4, 1.5), 9, 4, -4, 24),          # scrambles up, backing away
    (262, (-0.15, -2.8, 1.55), -5, 7, 3, 24),
    (279, (0.0, -3.5, 1.45), -6, 24, -4, 24),       # looks up at it
    (287, (0.02, -3.65, 1.4), -9, 36, -9, 24),
    (295, (-0.1, -3.4, 0.22), 45, -55, -105, 24),    # dropped
    (300, (-0.1, -3.4, 0.2), 47, -57, -107, 24),
]
SHAKE = [(0, 0.25), (60, 0.35), (70, 1.6), (92, 0.9), (140, 0.7), (150, 1.1), (176, 0.45), (196, 0.5),
         (202, 2.6), (240, 3.0), (270, 3.6), (286, 6.0), (296, 1.0), (300, 0.5)]
_r = random.Random(5)
WAVES = [[(_r.uniform(0.5, 1.2), _r.uniform(0, 6.3)), (_r.uniform(1.6, 2.6), _r.uniform(0, 6.3)),
          (_r.uniform(3.5, 5.5), _r.uniform(0, 6.3)), (_r.uniform(8, 11), _r.uniform(0, 6.3))] for _ in range(6)]


def track(keys, f):
    for (fa, *a), (fb, *b) in zip(keys, keys[1:]):
        if fa <= f <= fb:
            t = smooth((f - fa) / (fb - fa))
            return [Vector(a[0]).lerp(Vector(b[0]), t)] + [lerp(x, y, t) for x, y in zip(a[1:], b[1:])]
    a = keys[-1][1:]
    return [Vector(a[0])] + list(a[1:])


def env(tab, f):
    for (fa, a), (fb, b) in zip(tab, tab[1:]):
        if fa <= f <= fb:
            return lerp(a, b, smooth((f - fa) / (fb - fa)))
    return tab[-1][1]


def breath_phase(f):
    """Integrated breathing phase: slow after the gasp, quick and shallow once it runs."""
    ph = 0.0
    for g in range(int(f)):
        per = 1.15 if g < 150 else (2.5 if g < 198 else 0.42)   # held breath while it stands there
        ph += 2 * math.pi / (per * FPS)
    return ph


def cam_pose(f):
    pos, yaw, pitch, roll, lens = track(KEYS, f)
    a = env(SHAKE, f)
    t = f / FPS
    n = [sum(w * math.sin(2 * math.pi * fr * t + p) for w, (fr, p) in zip((1, 0.5, 0.22, 0.08), ws))
         for ws in WAVES]
    yaw += a * 0.9 * n[0]
    pitch += a * 0.7 * n[1] + 1.4 * math.sin(breath_phase(f)) * (1.0 if f < 198 else 0.6)
    roll += a * 0.8 * n[2]
    pos = pos + Vector((n[3], n[4] * 0.5, n[5])) * 0.006 * a
    if 204 <= f <= 284:                    # footfalls while backing away
        k = ((f - 204) % 10) / 10.0
        pos.z -= 0.035 * math.exp(-k * 9)
        pitch -= 2.2 * math.exp(-k * 9)
    q0 = Vector((0, 1, 0)).to_track_quat("-Z", "Y")
    q = Quaternion((0, 0, 1), math.radians(yaw)) @ q0 @ Quaternion((1, 0, 0), math.radians(pitch)) \
        @ Quaternion((0, 0, 1), math.radians(roll))
    return pos, q, lens


cam = sc.camera
cam.rotation_mode = "QUATERNION"
cd = cam.data
cd.sensor_fit = "VERTICAL"
cd.sensor_height = 24
cd.dof.aperture_fstop = 2.8
for f in range(0, 301):
    pos, q, lens = cam_pose(f)
    cam.location, cam.rotation_quaternion, cd.lens = pos, q, lens
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
    cd.keyframe_insert("lens", frame=f)

# ---------------------------------------------------------------- render
cy = sc.cycles
cy.samples = SAMPLES
cy.volume_step_rate = 4.0
cy.max_bounces = 5
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.5
sc.render.resolution_percentage = SCALE
sc.render.fps = FPS
sc.view_settings.exposure = 0.2
os.makedirs(OUT, exist_ok=True)

focus = 0.15
for f in range(F0, F1, STEP):
    sc.frame_set(f)
    set_lights(f)
    pos, q, lens = cam_pose(f)
    d = place_creature(f, pos)
    # autofocus: blurry on waking, then hunts onto whatever is ahead (slow, it's a cheap camera)
    want = 0.15 if f < 66 else (2.5 if f < APPEAR + 8 else min(d, 30))
    if f > 160 and f < 172:
        want = d * (1.6 if (f // 3) % 2 else 0.6)
    focus = want if f == F0 else focus + (want - focus) * (0.25 if f < 200 else 0.5)
    cd.dof.focus_distance = max(0.12, focus)
    sc.render.filepath = os.path.join(OUT, f"{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("frame", f, flush=True)
