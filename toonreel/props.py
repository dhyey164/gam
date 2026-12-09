"""Props for the koi diorama: irregular faceted rocks and simple anime suburban houses."""
import math
import random

import bpy  # noqa: F401,I001  (must load before bmesh)
import bmesh
from mathutils import Euler, Matrix, Vector


def rock(mb, center, r, scale=(1, 1, 1), seed=0, yaw=None, tilt=0.25, subdiv=2, jitter=0.16, axis_rot=None):
    """faceted rock: jittered icosphere, random inner rotation (so every rock's facets differ),
    squashed by `scale`, then turned by `yaw` (+ a little random tilt).  axis_rot overrides the outer rotation."""
    rr = random.Random(seed)
    inner = Euler((rr.uniform(0, math.tau), rr.uniform(0, math.tau), rr.uniform(0, math.tau))).to_matrix().to_4x4()
    if axis_rot is not None:
        outer = Euler(axis_rot).to_matrix().to_4x4()
    else:
        yaw = rr.uniform(0, math.tau) if yaw is None else yaw
        outer = Euler((rr.uniform(-tilt, tilt), rr.uniform(-tilt, tilt), yaw)).to_matrix().to_4x4()
    c = Vector(center)
    M = Matrix.Translation(c) @ outer @ Matrix.Diagonal((r * scale[0], r * scale[1], r * scale[2], 1.0))
    res = bmesh.ops.create_icosphere(mb.bm, subdivisions=subdiv, radius=1.0, matrix=M @ inner)
    vs = res["verts"]
    for v in vs:
        v.co = c + (v.co - c) * rr.uniform(1 - jitter, 1 + jitter * 0.6)
    return mb


def gable_house(mb_wall, mb_roof, mb_win, mb_door, x, y, w, d, h, facing=-1, seed=0, roof_h=None, overhang=0.22):
    """walls + gable roof (ridge along x). Windows/door on the side facing `facing` (-1: toward -y, +1: +y)
    and a row of windows on the opposite side too. Returns the roof's corner list (for snow caps)."""
    rr = random.Random(seed)
    z0 = 0.06
    mb_wall.span(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z0, h)
    rh = roof_h if roof_h is not None else 0.42 * d
    # gable triangles
    for sx in (-1, 1):
        xx = x + sx * w / 2
        mb_wall.poly([(xx, y - d / 2, h), (xx, y + d / 2, h), (xx, y, h + rh * 0.96)], [(0, 1, 2)])
    o = overhang
    v = [(x - w / 2 - o, y - d / 2 - o, h - 0.08), (x + w / 2 + o, y - d / 2 - o, h - 0.08),
         (x + w / 2 + o, y + d / 2 + o, h - 0.08), (x - w / 2 - o, y + d / 2 + o, h - 0.08),
         (x - w / 2 - o, y, h + rh), (x + w / 2 + o, y, h + rh)]
    mb_roof.poly(v, [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)])
    # chimney
    if rr.random() < 0.6:
        cx = x + rr.uniform(-w / 3, w / 3)
        mb_roof.span(cx - 0.18, cx + 0.18, y - 0.35, y + 0.0, h + rh * 0.3, h + rh + 0.35)
    floors = 2 if h > 2.8 else 1
    for side in (facing, -facing):
        yy = y + side * (d / 2 + 0.012)
        nwin = max(2, int(w / 1.3))
        for fl in range(floors):
            zc = z0 + 0.9 + fl * 1.25
            for k in range(nwin):
                xc = x - w / 2 + w * (k + 0.5) / nwin
                if side == facing and fl == 0 and k == nwin // 2:
                    mb_door.span(xc - 0.3, xc + 0.3, yy - 0.02, yy + 0.02, z0, z0 + 1.25)
                    continue
                mb_win.span(xc - 0.28, xc + 0.28, yy - 0.015, yy + 0.015, zc - 0.32, zc + 0.32)
    return v


def roof_snow(mb, v, lift=0.06):
    """thin cap on a gable roof made by gable_house"""
    # lift AND push out a little in x/y: lifting alone leaves the gable-end triangles coplanar with the roof's
    # (z-fight).  Every vertex moves away from the roof centre by `out` on each horizontal axis it is offset on.
    out = 0.035
    cx, cy = sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v)

    def push(d):
        return out * (1 if d > 1e-3 else -1 if d < -1e-3 else 0)
    vv = [(a + push(a - cx), b + push(b - cy), c + lift) for a, b, c in v]
    mb.poly(vv, [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)])
