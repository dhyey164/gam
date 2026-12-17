"""Bodycam Files H1 "The Last House on My Route": BLOCKOUT v2, the found-footage camera (C29).

Same set, events, glove and timing as h1_bodycam_v1.py (the approved 44.2 s cut); only the camera is rebuilt. The
camera is the meter reader's chest bodycam, so it never leaves his body: his feet walk a route on the floor (the
`PovBody` empty), the lens rides 1.3-1.4 m above them with a real step bob, sway and roll in 3D, and every look is a
turn of his body (slow searching turns, freezes on a reveal, whips on a sound). The one camera that leaves his
chest is the one he unclips and lowers into the hatch on his arm (25.6-36.0 s): he never goes down.

Beats (seconds on the 44.2 s cut):
   0.0  walking up the path in the rain, eyes on the door           2.9  stop at the meter, the glove wipes it
   4.9  to the door, lean on the glass: the mail pile               6.1  a letter slides off: glance down at it
   8.4  back to the meter, lean in on the dial (tick 9.5)          10.9  back to the door: the glove pushes it open
  12.6  slow walk in round the mail, looking at the dust           14.8  turn round: only our own prints behind
  15.3  across the kitchen (over the hatch lid) to the stove       18.4  ticking: snap down to the floor
  18.6  round the hatch, kneel by it: the lid knocks               20.5  the glove lifts the lid: stairs down
  22.6  the plan held up (one floor, no basement)                  25.6  unclip the cam and lower it into the hole
  26-35 the basement on his arm: table, clock, stove, plates, chair (a scrape: the cam flinches toward it)
  35.8  yank it up, stand, back off: the lid slams (37.0)          37.2  CUT: the van, the meter reader in his lap
  39.5  look up: every window lit                                  40.9  slow turn to the passenger seat: plate five

    .venv/bin/python -m toonreel.qa --scene scenes/h1_bodycam_v2.py --audio out/h1/mix_dc.wav
    .venv/bin/python scenes/h1_bodycam_v2.py --meta out/h1/meta_v3.json
    .venv/bin/python scenes/h1_bodycam_v2.py --scale 50 --out out/h1/block50_v3
Locally (Blender 5.2):  blender -b -P scenes/h1_bodycam_v2.py -- --scale 50 --out out/h1/block50_v3
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h1_bodycam_v1 as v1  # noqa: E402
from h1_bodycam_v1 import *  # noqa: E402,F401,F403  (FPS, FRAMES, setup_render, set constants, QA lists)
from h1_bodycam_v1 import B, CUT, DRIVER, F, FPS, FRAMES, SEAT, Z0, key, smooth01  # noqa: E402

import bpy  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

LENS = 20                          # a body-worn camera: one fixed wide lens, it never zooms
V = Vector
VAN_FLOOR = Z0 + 0.6


def sec(t):
    return int(round(t * FPS)) + 1


# ---- where his feet are: (time s, feet x, y), lens offset from the feet (world dx, dy, height), "stop" ends a walk
# (a walk eases out of the stop before it and into the next stop; the points between only steer the route)
BODY = [
    (0.0, 0.10, -6.40, 0.0, 0.10, 1.36, True),      # REC: walking up the path
    (1.2, 0.25, -3.70, 0.0, 0.10, 1.36, False),
    (2.2, 0.60, -2.05, 0.02, 0.10, 1.35, False),
    (3.0, 1.25, -1.15, 0.05, 0.12, 1.32, True),     # at the meter
    (4.85, 1.25, -1.15, 0.05, 0.12, 1.32, True),
    (5.55, 0.12, -0.58, 0.0, 0.34, 1.72, True),     # cam held up to the door glass
    (8.35, 0.12, -0.58, 0.0, 0.34, 1.72, True),
    (9.0, 1.25, -1.10, 0.06, 0.10, 1.32, True),     # back at the meter
    (9.2, 1.25, -1.10, 0.06, 0.10, 1.32, True),
    (9.5, 1.25, -1.10, 0.12, 0.30, 1.25, True),     #   lean in on the dial (the loud tick)
    (10.9, 1.25, -1.10, 0.12, 0.30, 1.25, True),
    (11.55, 0.20, -0.85, 0.0, 0.12, 1.35, True),    # at the door: the glove pushes it
    (12.55, 0.20, -0.85, 0.0, 0.12, 1.35, True),
    (12.95, 0.10, -0.10, 0.0, 0.10, 1.34, False),   # in through the middle of the doorway,
    (13.3, 0.60, 0.40, 0.0, 0.10, 1.34, False),     #   round the mail pile, slowly
    (13.9, 0.55, 1.40, 0.0, 0.10, 1.34, False),
    (14.65, 0.15, 2.25, 0.0, 0.10, 1.34, True),
    (15.55, 0.15, 2.25, 0.0, 0.10, 1.34, True),     # (turned round to our prints)
    (16.1, 0.55, 4.25, 0.0, 0.10, 1.35, False),     # across the kitchen, over the hatch lid
    (17.15, 1.50, 6.40, 0.08, 0.0, 1.33, True),     # at the stove
    (18.6, 1.50, 6.40, 0.08, 0.0, 1.33, True),
    (19.3, 0.45, 5.35, 0.12, 0.0, 1.30, True),      # round to the hatch's west side
    (19.65, 0.45, 5.35, 0.14, 0.0, 0.95, True),     #   kneel
    (21.45, 0.45, 5.35, 0.14, 0.0, 0.95, True),
    (21.9, 0.45, 5.35, 0.30, 0.0, 0.85, True),      #   lean over the hole
    (25.55, 0.45, 5.35, 0.30, 0.0, 0.85, True),
    (25.95, 0.45, 5.35, 0.68, 0.08, 0.30, True),    # the cam unclipped, held out over the hole
    (26.45, 0.45, 5.35, 0.65, 0.10, -0.45, True),   #   and lowered into it on his arm
    (31.9, 0.45, 5.35, 0.65, 0.10, -0.45, True),
    (32.5, 0.45, 5.35, 0.70, 0.20, -0.72, True),    #   deeper, to the plates
    (34.12, 0.45, 5.35, 0.70, 0.20, -0.72, True),
    (34.3, 0.45, 5.35, 0.68, 0.18, -0.62, True),    #   the scrape: it flinches up
    (35.7, 0.45, 5.35, 0.68, 0.18, -0.62, True),
    (36.0, 0.45, 5.35, 0.68, 0.15, 0.30, True),     # yanked up out of the hole
    (36.25, 0.45, 5.35, 0.15, 0.0, 0.95, True),     #   and back to his chest
    (36.65, 0.30, 4.55, 0.0, 0.05, 1.36, True),     # up and backing off
    (37.0, 0.25, 4.30, 0.0, 0.05, 1.34, False),     # the lid slams: turn and run
    (37.18, 0.15, 3.60, 0.0, 0.0, 1.32, True),
]
VAN_FEET = (-0.95, -12.65)
VAN_BODY = [
    ((CUT - 1) / FPS, VAN_FEET[0], VAN_FEET[1], 0.0, -0.40, DRIVER[2] - VAN_FLOOR, True),
    (40.85, VAN_FEET[0], VAN_FEET[1], 0.0, -0.40, DRIVER[2] - VAN_FLOOR, True),
    (41.75, VAN_FEET[0], VAN_FEET[1], 0.33, -0.40, DRIVER[2] - VAN_FLOOR - 0.07, True),   # lean to the seat
]

# ---- where he looks: (time s, target, turn seconds). A short turn is a whip (a reaction); a long one a search.
LOOK = [
    (0.0, V((0.0, -0.02, F + 1.1)), 0.0),            # the door, all the way up the path
    (1.9, V((0.0, -0.3, F + 2.45)), 0.45),           # the porch bulb swings in the gust
    (2.7, V((1.55, -0.33, F + 1.0)), 0.4),           # the meter
    (4.9, V((0.0, 0.5, F + 0.3)), 0.5),              # through the glass: the mail pile
    (6.12, V((0.3, 0.9, F + 0.02)), 0.3),            #   a letter slides off: glance after it
    (7.0, V((0.0, 0.55, F + 0.2)), 0.6),
    (8.4, V((1.55, -0.33, F + 1.0)), 0.45),          # back to the meter
    (10.95, V((0.0, -0.02, F + 1.05)), 0.5),         # the door
    (12.6, V((0.3, 2.6, F + 0.1)), 0.7),             # dust on the floor, walking in
    (13.9, V((0.0, 3.9, F + 0.05)), 0.6),            # no footprints ahead
    (14.7, V((0.4, 0.9, F)), 0.45),                  # turn round: our own prints behind us
    (15.55, V((1.4, 5.6, F + 0.6)), 0.5),            # into the kitchen
    (16.45, V((2.3, 6.85, F + 0.9)), 0.5),           # the stove
    (18.42, V((1.3, 5.35, F)), 0.25),                # ticking: snap down to the floor
    (19.2, V((1.3, 5.4, F + 0.02)), 0.3),            # the hatch lid (it knocks)
    (20.55, V((1.55, 5.4, F + 0.55)), 0.5),          # follow the lid up
    (21.5, V((1.3, 6.4, B + 0.6)), 0.5),             # stairs going down
    (22.55, V((1.3, 5.8, F - 0.3)), 0.4),            # (the plan in the glove)
    (25.6, V((-0.9, 7.4, B + 1.1)), 0.8),            # lowered in: a kitchen, the same table
    (27.0, V((-0.9, 8.6, B + 1.95)), 0.55),          # the same clock
    (28.85, V((2.25, 6.95, B + 1.0)), 0.6),          # this stove was lit
    (30.25, V((-0.75, 6.9, B + 0.8)), 0.7),          # four plates, steaming
    (33.0, V((0.2, 6.95, B + 0.6)), 0.5),            # one chair pulled out
    (34.12, V((0.35, 7.05, B + 0.5)), 0.18),         #   it scrapes: whip onto it
    (35.75, V((1.35, 5.4, F + 0.5)), 0.3),           # yank up: the lid
    (36.7, V((1.3, 5.3, F + 0.05)), 0.25),           #   it slams
    (37.02, V((0.0, 1.5, F + 1.1)), 0.16),           # whip round: run
    ((CUT - 1) / FPS, V((-0.75, -11.0, Z0 + 1.35)), 0.0),   # CUT: the van
    (37.4, V((-0.85, -12.45, Z0 + 0.95)), 0.6),      # the meter reader in his lap
    (39.5, V((0.0, 0.0, Z0 + 2.6)), 0.85),           # look up: every window lit
    (40.85, V((SEAT[0], SEAT[1] + 0.02, SEAT[2] + 0.03)), 0.95),   # slow turn: the passenger seat
]
SHOCKS = [(12.23, 0.6), (18.42, 0.8), (34.12, 1.6), (37.0, 2.2), (37.2, 1.0)]   # (time, strength): flinches


def _floor(x, y, t):
    if t >= (CUT - 1) / FPS:
        return VAN_FLOOR
    if y >= -2.0:
        return F
    if y >= -2.9:                                       # the three porch steps
        i = int((-2.0 - y) / 0.3)
        return F - 0.1125 * (min(i, 2) + 1)
    return Z0 + 0.045                                   # the path


def _trap(u, d, ta):
    """distance fraction at time u (0..d) of a walk that accelerates over ta, cruises and slows over ta"""
    vm = 1.0 / (d - ta)
    if u <= ta:
        return 0.5 * vm * u * u / ta
    if u >= d - ta:
        r = d - u
        return 1.0 - 0.5 * vm * r * r / ta
    return 0.5 * vm * ta + vm * (u - ta)


def _route(keys, t):
    """feet (x, y) and lens offset (dx, dy, h) at time t from a BODY list"""
    if t <= keys[0][0]:
        k = keys[0]
        return V((k[1], k[2])), V(k[3:6])
    # find the walk (stop .. stop) that contains t
    stops = [i for i, k in enumerate(keys) if k[6]] + [len(keys) - 1]
    for a, b in zip(stops, stops[1:]):
        if keys[a][0] <= t <= keys[b][0]:
            seg = keys[a:b + 1]
            d = seg[-1][0] - seg[0][0]
            if d <= 0:
                break
            s = _trap(t - seg[0][0], d, min(0.4, d / 3))
            pts = [V((k[1], k[2])) for k in seg]
            L = [0.0]
            for p, q in zip(pts, pts[1:]):
                L.append(L[-1] + (q - p).length)
            # offsets ease on the walk's own clock (they are posture: lean, kneel, reach)
            w = smooth01((t - seg[0][0]) / d)
            off = V(seg[0][3:6]).lerp(V(seg[-1][3:6]), w)
            if len(seg) > 2:                            # the route's middle points steer the offset too
                for k0, k1 in zip(seg, seg[1:]):
                    if k0[0] <= t <= k1[0]:
                        off = V(k0[3:6]).lerp(V(k1[3:6]), smooth01((t - k0[0]) / max(1e-3, k1[0] - k0[0])))
            if L[-1] < 1e-6:
                return pts[0], off
            x = s * L[-1]
            for i in range(len(pts) - 1):
                if x <= L[i + 1] or i == len(pts) - 2:
                    u = (x - L[i]) / max(1e-6, L[i + 1] - L[i])
                    return pts[i].lerp(pts[i + 1], min(1.0, u)), off
    k = keys[-1] if t >= keys[-1][0] else keys[0]
    return V((k[1], k[2])), V(k[3:6])


def _yp(d):
    return math.atan2(d.x, d.y), math.asin(max(-1.0, min(1.0, d.z / d.length)))


def _dir(y, p):
    return V((math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)))


rng = random.Random(77)
PH = [[rng.uniform(0, 2 * math.pi) for _ in range(3)] for _ in range(4)]


def _wobble(t, axis, freqs=(0.23, 0.57, 1.31), amps=(1.0, 0.55, 0.3)):
    return sum(a * math.sin(2 * math.pi * f * t + PH[axis][i]) for i, (f, a) in enumerate(zip(freqs, amps))) / 1.85


KNOCKS = [15.95]                   # extra knocks of the hatch lid (seconds on the cut): ahead of us as we enter
BREATHS = [14.75, 17.5, 18.15, 21.0, 22.0, 23.8, 24.55]   # his breath fogs in the cold house (stopped, in front)


class Scene(v1.Scene):
    def interior(self):
        super().interior()
        # the hall dust drifts up under the ceiling on the side we walk (v1 had it at head height there)
        old = bpy.data.objects["DustMotes1"]
        bpy.data.objects.remove(old, do_unlink=True)
        r = random.Random(52)
        motes = [v1.cbox(f"DustMote1_{i}", (r.uniform(0.45, 0.85), r.uniform(0.4, 2.5), F + r.uniform(1.95, 2.5)),
                         (0.008, 0.008, 0.008), "steam") for i in range(14)]
        d = v1.join("DustMotes1", motes)
        v1.bake(d, 1, CUT, 6, loc=lambda f: (0.04 * math.sin(f / 70 + 1), 0.04 * math.sin(f / 53 + 1), 0.03 * math.sin(f / 41)))
        lid = self.lid
        base = V(lid.location)
        a0, a1, b0, b1 = v1.HATCH
        for k, t in enumerate(KNOCKS):
            f = sec(t)
            key(lid, "location", f, tuple(base), "LINEAR")
            key(lid, "location", f + 1, tuple(base + V((0, 0, 0.014))), "LINEAR")
            key(lid, "location", f + 4, tuple(base), "BEZIER")
            v1.EVENTS.append((f, "knock"))
            v1.puff(f"DustLidEarly{k}", ((a0 + a1) / 2 - 0.25, (b0 + b1) / 2, F + 0.06), f + 1, r=0.04, rise=0.15, life=26)

    def breaths(self):
        super().breaths()
        for k, t in enumerate(BREATHS):
            f = sec(t)
            v1.puff(f"Breath{k}", tuple(self.M[f] @ V((0.02, -0.1, -0.45))), f, r=0.045, rise=0.12, life=30, m="steam")

    def camera(self):
        scene = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.clip_start, cd.clip_end = 0.03, 400
        cd.lens = LENS
        cam = bpy.data.objects.new("Cam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
        self.cam = cam
        body = bpy.data.objects.new("PovBody", None)    # his feet (QA_POV measures the camera against them)
        scene.collection.objects.link(body)
        tcut = (CUT - 1) / FPS
        # 1) feet and posture, frame by frame; smoothed lightly (corners of the route), never across the cut
        feet, offs = [], []
        for f in range(1, FRAMES + 1):
            t = (f - 1) / FPS
            ft, off = _route(BODY if t < tcut else VAN_BODY, t)
            feet.append(V((ft.x, ft.y, _floor(ft.x, ft.y, t))))
            offs.append(off)

        def gsmooth(vals, sig):
            out = []
            r = int(3 * sig)
            for i in range(len(vals)):
                acc, wsum = V((0, 0, 0)), 0.0
                for j in range(i - r, i + r + 1):
                    if 0 <= j < len(vals) and ((j + 1 >= CUT) == (i + 1 >= CUT)):
                        w = math.exp(-0.5 * ((j - i) / sig) ** 2)
                        acc += vals[j] * w
                        wsum += w
                out.append(acc / wsum)
            return out
        feet = gsmooth(feet, 2.0)
        offs = gsmooth(offs, 1.5)
        # 2) the step bob: phase runs with the distance walked (0.72 m a step), amplitude with the speed
        phase, bob = 0.0, []
        for i in range(FRAMES):
            sp = 0.0 if i == 0 or i + 1 == CUT else (V((feet[i].x, feet[i].y)) - V((feet[i - 1].x, feet[i - 1].y))).length * FPS
            phase += sp / FPS / 0.72
            a = min(0.055, 0.024 * sp)
            bob.append((sp, phase, a))
        # 3) the look: heading and pitch toward the current target from where the lens is now, turning to the
        # next target over its turn time (smootherstep); his breathing, sway and steps move the view on top
        P, yaws, pitches = [], [], []
        for i in range(FRAMES):
            t = i / FPS
            sp, ph, a = bob[i]
            fo = offs[i]
            pos = feet[i] + V((fo.x, fo.y, fo.z))
            pos.z += a * math.sin(2 * math.pi * ph) + 0.004 * math.sin(2 * math.pi * t / 3.4)
            P.append((pos, ph, a, sp))
            k = max(j for j, x in enumerate(LOOK) if x[0] <= t + 1e-6)
            y1, p1 = _yp(LOOK[k][1] - pos)
            if k > 0 and LOOK[k][2] > 0 and t < LOOK[k][0] + LOOK[k][2]:
                y0, p0 = _yp(LOOK[k - 1][1] - pos)
                w = smooth01((t - LOOK[k][0]) / LOOK[k][2])
                dy = (y1 - y0 + math.pi) % (2 * math.pi) - math.pi
                y1, p1 = y0 + dy * w, p0 + (p1 - p0) * w
            yaws.append(y1)
            pitches.append(p1)
        # unwrap heading so rates are continuous
        for i in range(1, FRAMES):
            while yaws[i] - yaws[i - 1] > math.pi:
                yaws[i] -= 2 * math.pi
            while yaws[i] - yaws[i - 1] < -math.pi:
                yaws[i] += 2 * math.pi
        prev = None
        self.M = {}
        blur = []
        for i in range(FRAMES):
            f, t = i + 1, i / FPS
            pos, ph, a, sp = P[i]
            yr = 0.0 if i == 0 or f == CUT else math.degrees(yaws[i] - yaws[i - 1])
            fear = smooth01((t - 34.1) / 0.5) * (1 - smooth01((t - tcut) / 1.5)) + 0.5 * smooth01((t - 40.9) / 1.0)
            hand = 1.0 + 1.6 * smooth01((t - 25.6) / 0.6) * (1 - smooth01((t - 36.0) / 0.3))   # on his arm: shakier
            # handheld life (deg): slow sway always, more when scared or held out on the arm; steps rock and nod
            dyaw = 0.7 * hand * (1 + fear) * _wobble(t, 0)
            dpit = 0.55 * hand * (1 + fear) * _wobble(t * 1.1, 1) + 0.5 * math.sin(2 * math.pi * t / 3.4)
            drol = 0.8 * hand * (1 + fear) * _wobble(t * 0.9, 2)
            drol += (1.5 + 1.3 * sp) * math.sin(math.pi * ph) * min(1.0, sp / 0.6)       # roll with each stride
            dpit += 0.9 * min(1.0, sp / 0.6) * math.sin(2 * math.pi * ph + 0.6)          # nod with each step
            drol += max(-7.0, min(7.0, -0.35 * yr))                                       # bank into a turn
            for ts, s in SHOCKS:                                                         # flinches
                u = t - ts
                if 0 <= u < 1.2 and not (ts < tcut <= t and ts != tcut):
                    e = s * math.exp(-5.5 * u)
                    dyaw += 1.6 * e * math.sin(2 * math.pi * 7.0 * u)
                    dpit += 1.2 * e * math.sin(2 * math.pi * 8.5 * u + 1.0)
                    drol += 1.4 * e * math.sin(2 * math.pi * 6.0 * u + 2.0)
            yw = yaws[i] + math.radians(dyaw)
            pw = max(-1.45, min(1.45, pitches[i] + math.radians(dpit)))
            d = _dir(yw, pw)
            q = d.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(drol))
            rot = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
            prev = rot
            key(cam, "location", f, tuple(pos), "LINEAR")
            key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
            key(body, "location", f, tuple(feet[i]), "LINEAR")
            self.M[f] = Matrix.Translation(pos) @ q.to_matrix().to_4x4()
            if i:
                d0 = self.M[f - 1].to_3x3() @ V((0, 0, -1))
                ang = 0.0 if f == CUT else math.degrees(d0.angle(d, 0.0))
            else:
                ang = 0.0
            blur.append(round(ang, 2))
        self.blur = blur
        v1.EVENTS.append((2, "whoosh"))

    def prints(self):
        """our boot prints in the dust: under our own feet now (the body walks; v1 placed them ahead of the lens)"""
        body = bpy.data.objects["PovBody"]
        scene = bpy.context.scene
        fprev, side, n = None, 1, 0
        for f in range(v1.T(16.9), v1.T(27.2)):
            scene.frame_set(f)
            p = body.matrix_world.translation.copy()
            if p.y < 0.15 or p.x > 2.0 or p.y > 8.0:
                continue
            if fprev is None or (p - fprev).length > 0.36:
                if fprev is not None:
                    fwd = V((p.x - fprev.x, p.y - fprev.y, 0)).normalized()
                else:
                    fwd = V((0, 1, 0))
                fprev = p.copy()
                lat = V((fwd.y, -fwd.x, 0)) * 0.13 * side
                c = V((p.x, p.y, 0)) + lat + fwd * 0.4             # the boot lands a half stride ahead
                a0, a1, b0, b1 = v1.HATCH
                if a0 - 0.1 < c.x < a1 + 0.1 and b0 - 0.1 < c.y < b1 + 0.1:
                    side = -side
                    continue                            # (never on the hatch lid: it lifts)
                o = v1.mesh_obj(f"Print{n}", [(-0.055, -0.14, 0), (0.055, -0.14, 0), (0.06, 0.14, 0), (-0.06, 0.14, 0)],
                                [(0, 1, 2, 3)], "print")
                o.location = (c.x, c.y, F + 0.006)
                o.rotation_euler = (0, 0, math.atan2(-fwd.x, fwd.y))
                v1.kscale(o, 1, v1.HIDE, "CONSTANT")
                v1.kscale(o, f - 1, v1.HIDE)
                v1.kscale(o, f + 7, 1.0)
                side, n = -side, n + 1


# ------------------------------------------------------------------ QA (see CLAUDE.md)
# found footage (C29): the camera is his body; the explainer camera checks give way to check_pov.
# Eye range: from the cam held down in the hatch on his arm (-0.75 m below his knees) to held up to the door
# glass (1.7 m).
QA_POV = {"body": "PovBody", "eye": (-0.8, 1.8), "reach": 0.9, "vmax": 7.0, "bob": 0.008}
QA_SUBJECTS = []
for _n in ("QA_CAM_REST", "QA_HOOK"):
    globals().pop(_n, None)
QA_ALLOW_SNAP = v1.QA_ALLOW_SNAP


_v1_export_meta = v1.export_meta


def export_meta(path, s):
    _v1_export_meta(path, s)
    meta = json.load(open(path))
    meta["walk"] = []                               # the 3D camera carries the walk and the sway (C29)
    meta["shake3d"] = True
    meta["blur"] = s.blur                           # degrees turned per frame: whips smear (compose)
    json.dump(meta, open(path, "w"), indent=0)
    print("wrote", path, "(3D shake, blur track)")


def main():
    v1.Scene = Scene
    v1.export_meta = export_meta
    v1.main()


if __name__ == "__main__":
    main()
