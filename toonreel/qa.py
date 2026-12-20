"""Preflight QA for scripted Blender shorts.  Run BEFORE any full render; fix every FAIL.

    .venv/bin/python -m toonreel.qa --scene scenes/koi_v3.py --audio out/koi3/mix.wav
    .venv/bin/python -m toonreel.qa --frames out/koi3/frames50          # after a preview render

Checks (each one exists because a viewer caught it in an earlier cut, see CLAUDE.md):
  snaps      an object that is visible on two consecutive frames must not jump in size or position
             (appearing from / vanishing to ~zero scale is allowed: that is a pop, not a snap)
  zfight     no two same-facing faces of different objects may be coplanar and overlapping
  camera     the camera never goes inside the ground / slab or too close to geometry
  void       no downward frame ray may miss all geometry (seeing past the edge of the diorama)
  collide    fish (and other movers) never intersect rocks, cave, liner, lilies or each other; a scene can
             name its own with QA_MOVERS / QA_SOLIDS (igloo: heads vs dome blocks, C11)
  camfeel    (C15, C16) no camera wiggle, no bumpy moves (a slow-down between two surges, turn-rate jerks)
             and no camera wiggle (small back-and-forth drift) and no snap zooms (lens changes that a camera
             move doesn't compensate): owner review rmxjbwqhk, CLAUDE.md art direction
  dead       never a dead moment (C14): something new must start on screen at least every ~2 s
  facing / ink / flat   C19 / C20 / C18 (review rmxli2nkp)
  particles  C22: particles stay small sparks on screen (QA_PARTICLES)
  twins      C23: a cut-away stand-in half is built like the half it mirrors (QA_TWINS)
  audio      no clipping, peaks <= -1 dBFS, no clicks, no harsh high end, music well under the voice
  frames     (post-render) frame-to-frame jumps far above the median are listed for a look
"""
import argparse
import importlib.util
import math
import os
import sys
from collections import defaultdict

FAILS = []


def fail(kind, msg):
    FAILS.append((kind, msg))
    print(f"FAIL [{kind}] {msg}")


def warn(kind, msg):
    print(f"warn [{kind}] {msg}")


# ------------------------------------------------------------------ scene checks (need bpy)
def load_scene(path):
    sys.argv = [path]
    spec = importlib.util.spec_from_file_location("scene_mod", path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec.loader.exec_module(mod)
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mod.setup_render(scene, fps=mod.FPS, samples=1)
    scene.frame_start, scene.frame_end = 1, mod.FRAMES
    s = mod.Scene()
    s.build()
    return mod, s


def world_state(objs):
    out = {}
    for o in objs:
        M = o.matrix_world
        sc = M.to_scale()
        out[o.name] = (M.translation.copy(), max(abs(sc.x), abs(sc.y), abs(sc.z)))
    return out


def check_snaps(mod, step=1, size_jump=0.22, allow=()):
    import bpy
    scene = bpy.context.scene
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.animation_data or
            (o.type == "MESH" and any(p.animation_data for p in _parents(o)))]
    objs = [o for o in objs if not any(o.name.startswith(a) for a in allow)]
    peak = defaultdict(float)
    hist = {}
    from mathutils import Vector
    local_size = {o.name: (Vector(o.bound_box[6]) - Vector(o.bound_box[0])).length for o in objs}
    for f in range(1, mod.FRAMES + 1, step):
        scene.frame_set(f)
        st = world_state(objs)
        hist[f] = st
        for k, (_, s) in st.items():
            peak[k] = max(peak[k], s)
    bad = defaultdict(list)
    frames = sorted(hist)
    hidden_at = {}
    hidden_frames = defaultdict(list)
    for f in frames:
        for k, (_, sc) in hist[f].items():
            if sc < 0.12 * (peak[k] or 1):
                hidden_frames[k].append(f)
    import bisect
    for a, b in zip(frames, frames[1:]):
        for k in hist[a]:
            (p0, s0), (p1, s1) = hist[a][k], hist[b][k]
            pk = peak[k] or 1
            if s0 < 0.12 * pk:
                hidden_at[k] = a
            if s0 < 0.12 * pk or s1 < 0.12 * pk:
                continue                       # appearing / vanishing pop
            if b - hidden_at.get(k, -99) <= 10:
                continue                       # still finishing its pop-in
            hf = hidden_frames[k]
            j = bisect.bisect_left(hf, b)
            if j < len(hf) and hf[j] - b <= 8:
                continue                       # on its way out (vanish)
            if b > frames[-1] - 8 and s1 < s0:
                continue                       # shrinking out in the last frames (no future frames to confirm)
            rel = abs(s1 - s0) / max(s0, s1)
            size = local_size[k] * max(s0, s1)            # world size this frame (not .dimensions: frame-dependent)
            move = (p1 - p0).length
            if rel > size_jump and local_size[k] * abs(s1 - s0) > 0.03:   # ignore sub-3 cm changes (droplets)
                bad[k].append((b, f"scale x{s1 / s0:.2f}"))
            elif move > max(0.35, 0.6 * size) * step:
                bad[k].append((b, f"jumped {move:.2f} m"))
    for k, ev in sorted(bad.items()):
        fail("snaps", f"{k}: " + ", ".join(f"f{f} {m}" for f, m in ev[:4]) + (" ..." if len(ev) > 4 else ""))
    print(f"snaps: {len(objs)} animated objects checked, {len(bad)} with snaps")


def _parents(o):
    p = o.parent
    while p:
        yield p
        p = p.parent


def check_zfight(mod, frames, tol=0.0025, min_area=4e-4):
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    for f in frames:
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        buckets = defaultdict(list)
        for o in bpy.data.objects:
            if o.type != "MESH":
                continue
            sc = o.matrix_world.to_scale()
            if min(abs(sc.x), abs(sc.y), abs(sc.z)) < 1e-3:
                continue                       # hidden by scale
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            M = o.matrix_world
            N = M.to_3x3().inverted_safe().transposed()
            mats = [m.name if m else "" for m in o.data.materials]
            for poly in me.polygons:
                if mats and poly.material_index < len(mats) and mats[poly.material_index].startswith("Ink"):   # ink hulls
                    continue
                if poly.area * (abs(sc.x * sc.y * sc.z) ** (2 / 3)) < min_area:
                    continue
                n = (N @ poly.normal).normalized()
                if n.z < -0.9:
                    continue                   # downward faces sit on the ground: never seen
                c = M @ poly.center
                d = n.dot(c)
                key = (round(n.x * 40), round(n.y * 40), round(n.z * 40))
                vs = [M @ me.vertices[i].co for i in poly.vertices]
                # in-plane basis aligned with the world (horizontal + "up the face"): a diagonal basis makes
                # the bounding boxes of merely touching faces (stacked soil layers) overlap
                # one basis per bucket (from the quantized normal), so near-parallel faces project the same way
                nk = Vector(key).normalized()
                t1 = nk.cross(Vector((0, 0, 1))) if abs(nk.z) < 0.9 else nk.cross(Vector((0, 1, 0)))
                t1.normalize()
                t2 = nk.cross(t1)
                uv = [(v.dot(t1), v.dot(t2)) for v in vs]
                lo = [min(u[j] for u in uv) for j in range(2)]
                hi = [max(u[j] for u in uv) for j in range(2)]
                mat = mats[poly.material_index] if mats and poly.material_index < len(mats) else ""
                buckets[key].append((d, o.name, lo, hi, n, vs, mat))
            ev.to_mesh_clear()
        pairs = defaultdict(int)
        for key, items in buckets.items():
            items.sort(key=lambda t: t[0])
            for i, (d, nm, lo, hi, n1, vs1, m1) in enumerate(items):
                for d2, nm2, lo2, hi2, n2, vs2, m2 in items[i + 1:]:
                    if d2 - d > tol:
                        break
                    if nm2 == nm or m1 == m2:
                        continue               # same object, or same flat material: coplanar overlap is invisible
                    ov = [min(hi[j], hi2[j]) - max(lo[j], lo2[j]) for j in range(2)]
                    if min(ov) > 0.01 and max(abs(n1.dot(v) - d) for v in vs2) < 2 * tol:
                        pairs[tuple(sorted((nm, nm2)))] += 1
        for (a, b), n in sorted(pairs.items(), key=lambda t: -t[1])[:40]:
            fail("zfight", f"f{f}: {a} / {b} ({n} coplanar face pairs)")
        print(f"zfight f{f}: {len(pairs)} overlapping pairs")


def check_camera(mod, s, ground_top=0.12, clearance=0.12):
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    cam = scene.camera
    boxes = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.dimensions.length < 30 and not o.name.startswith(("Cloud", "Hills", "Mountains")) \
                and not o.get("qa_body"):      # (POV, C29: the camera person's own hands and kit are not the set)
            boxes.append(o)
    hits = defaultdict(list)
    bvh = {}
    for f in range(1, mod.FRAMES + 1, 2):
        scene.frame_set(f)
        p = cam.matrix_world.translation
        if p.y > 0.0 and p.z < ground_top:
            hits["inside ground"].append(f)
        for o in boxes:
            sc = o.matrix_world.to_scale()
            if min(abs(sc.x), abs(sc.y), abs(sc.z)) < 1e-3 or o.hide_render:   # hidden objects can't be entered visibly
                continue
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            lo = [min(v[j] for v in bb) - clearance for j in range(3)]
            hi = [max(v[j] for v in bb) + clearance for j in range(3)]
            if all(lo[j] < p[j] < hi[j] for j in range(3)) and o.dimensions.length < 8 and \
                    _near_surface(o, p, clearance, bvh):
                hits[o.name].append(f)
    for k, fs in hits.items():
        fail("camera", f"camera inside/too close to {k} on frames {fs[0]}..{fs[-1]} ({len(fs)} samples)")
    print(f"camera: {len(hits)} problems")


def _near_surface(o, p, clearance, cache):
    """the box test above is only a first cut: a floor with a hatch in it, an L-shaped counter or a van body has a
    box full of air. The camera is too close only if it is within `clearance` of the actual surface, or inside the
    mesh (odd ray-crossing count along at least two of the three axes)."""
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    animated = bool(o.animation_data) or any(q.animation_data for q in _parents(o))
    key = o.name
    if animated or key not in cache:
        dg = bpy.context.evaluated_depsgraph_get()
        cache[key] = BVHTree.FromObject(o, dg)
    tree = cache[key]
    Mi = o.matrix_world.inverted()
    pl = Mi @ p
    loc, _n, _i, _d = tree.find_nearest(pl)
    if loc is None:
        return False
    if (o.matrix_world @ loc - p).length < clearance:
        return True
    odd = 0
    for ax in (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))):
        dl = (Mi.to_3x3() @ ax).normalized()
        n, src = 0, pl.copy()
        for _ in range(64):
            hit = tree.ray_cast(src, dl)
            if hit[0] is None:
                break
            n += 1
            src = hit[0] + dl * 1e-5
        odd += n % 2
    return odd >= 2


def check_void(mod, step=3, nx=5, ny=9, horizon=-0.04):
    """the camera must never see past the edge of the world: a frame ray that points DOWN and hits nothing
    is looking into the void under / in front of the cut-away diorama"""
    import bpy
    scene = bpy.context.scene
    cam = scene.camera
    bad = []
    for f in range(1, mod.FRAMES + 1, step):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        M = cam.matrix_world
        fr = [M @ v for v in cam.data.view_frame(scene=scene)]   # tr, br, bl, tl
        o = M.translation
        miss = 0
        for i in range(nx):
            for j in range(ny):
                u, v = i / (nx - 1), j / (ny - 1)
                top = fr[3].lerp(fr[0], u)
                bot = fr[2].lerp(fr[1], u)
                d = (top.lerp(bot, v) - o).normalized()
                if d.z > horizon:
                    continue
                hit = scene.ray_cast(dg, o, d, distance=2000)[0]
                if not hit:
                    miss += 1
        if miss:
            bad.append((f, miss))
    if bad:
        runs, cur = [], [bad[0]]
        for b in bad[1:]:
            if b[0] - cur[-1][0] <= step:
                cur.append(b)
            else:
                runs.append(cur)
                cur = [b]
        runs.append(cur)
        fail("void", f"camera sees the void on {len(bad)} sampled frames: " +
             ", ".join(f"f{r[0][0]}-{r[-1][0]} (max {max(m for _, m in r)} rays)" for r in runs))
    print(f"void: {len(bad)} bad frames (every {step})")


def _world_bvh(o, dg):
    from mathutils.bvhtree import BVHTree
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    M = o.matrix_world
    mats = [m.name if m else "" for m in o.data.materials]
    verts = [M @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons
             if not (mats and p.material_index < len(mats) and mats[p.material_index].startswith("Ink"))]   # ink hulls
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def check_collide(mod, movers=("PondKoi", "HeroKoi"), solids=("Stone", "CaveStone", "CaveRoof", "Liner", "FallRock",
                                                                 "Pebbles", "Lily", "Heron"), step=2):
    """moving characters must not pass through solid props or each other"""
    import bpy
    scene = bpy.context.scene
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    mv = [o for o in objs if o.name.startswith(movers) and "Bub" not in o.name]
    so = [o for o in objs if o.name.startswith(solids)]
    hits = defaultdict(list)
    cache = {}

    def visible(o):
        sc = o.matrix_world.to_scale()
        return min(abs(sc.x), abs(sc.y), abs(sc.z)) > 0.05

    for f in range(1, mod.FRAMES + 1, step):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        live = [o for o in mv if visible(o)]
        if not live:
            continue
        trees = {}
        for o in live:
            t = _world_bvh(o, dg)
            if t:
                trees[o.name] = (o, t)
        for o in so:
            if not visible(o):
                continue
            k = (o.name, tuple(tuple(r) for r in o.matrix_world))
            if k not in cache:
                cache[k] = _world_bvh(o, dg)
            st = cache[k]
            if st is None:
                continue
            for nm, (_, t) in trees.items():
                if t.overlap(st):
                    hits[(_who(nm), o.name)].append(f)
        names = sorted(trees)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if _who(a) != _who(b) and trees[a][1].overlap(trees[b][1]):
                    hits[(_who(a), _who(b))].append(f)
    for (a, b), fs in sorted(hits.items()):
        fail("collide", f"{a} intersects {b} on {len(fs)} sampled frames ({fs[0]}..{fs[-1]})")
    print(f"collide: {len(mv)} mover parts vs {len(so)} solids, {len(hits)} intersecting pairs")


def _who(name):
    """PondKoi3Tail -> PondKoi3"""
    import re
    m = re.match(r"([A-Za-z]+Koi\d*)", name)
    if m:
        return m.group(1)
    m = re.match(r"([A-Z][a-z]+)(?=[A-Z])", name)         # BuilderHood -> Builder (parts of one character)
    return m.group(1) if m and not name.startswith("Block") else name


# ------------------------------------------------------------------ audio
def check_audio(path):
    import wave

    import numpy as np
    w = wave.open(path)
    sw, ch, sr, n = w.getsampwidth(), w.getnchannels(), w.getframerate(), w.getnframes()
    x = np.frombuffer(w.readframes(n), np.int16 if sw == 2 else np.int32).reshape(-1, ch).astype(np.float64)
    x /= 2 ** (8 * sw - 1)
    m = x.mean(1)
    pk = 20 * math.log10(max(1e-9, np.abs(x).max()))
    if pk > -1.0:
        fail("audio", f"peak {pk:.2f} dBFS (keep <= -1)")
    dd = np.abs(np.diff(m))
    rms = np.sqrt(np.convolve(m ** 2, np.ones(441) / 441, "same")) + 1e-4
    clicks = np.where((dd > 0.06) & (dd / rms[1:] > 5))[0]
    if len(clicks):
        ts = sorted({float(round(i / sr, 2)) for i in clicks})
        fail("audio", f"{len(clicks)} click samples at {ts[:12]} s")
    spec = np.abs(np.fft.rfft(m * np.hanning(len(m))))
    fr = np.fft.rfftfreq(len(m), 1 / sr)
    spec = spec ** 2  # energy, not magnitude
    hi = spec[fr > 6000].sum() / spec.sum()
    if hi > 0.03:
        fail("audio", f"harsh: {hi * 100:.1f}% of energy above 6 kHz (keep < 3%)")
    print(f"audio: peak {pk:.2f} dBFS, {len(clicks)} clicks, {hi * 100:.1f}% > 6 kHz")


# ------------------------------------------------------------------ camera feel (review rmxjbwqhk)
def check_camfeel(mod, wiggle_m=0.12, wiggle_deg=2.0, wiggle_n=2, zoom_rate=0.025, zoom_win=6,
                  bump_floor=0.02, bump_dip=0.8, bump_win=24, turn_jerk=0.6):
    """wiggle: the camera (position, or where it looks) reverses direction twice or more in a row with small
    excursions = a handheld float / shake, not a designed move (designed moves are monotone between waypoints).
    snap zoom: the lens changes faster than the camera-to-target distance compensates (|dlog lens| - |dlog dist|);
    a dolly-zoom or a push-in is fine, a punch-in on the lens alone is not."""
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    cam = scene.camera
    P, D, L, R = [], [], [], []
    for f in range(1, mod.FRAMES + 1):
        scene.frame_set(f)
        M = cam.matrix_world
        P.append(M.translation.copy())
        fwd = (M.to_quaternion() @ Vector((0, 0, -1))).normalized()
        D.append((math.degrees(math.atan2(fwd.x, fwd.y)), math.degrees(math.asin(max(-1, min(1, fwd.z)))), 0.0))
        L.append(cam.data.lens)
        # distance to what the camera looks at: first hit along the view axis (None: sky)
        dg = bpy.context.evaluated_depsgraph_get()
        hit, loc, _n, _i, hob = scene.ray_cast(dg, M.translation, fwd, distance=2000)[:5]
        while hit and hob.get("qa_ghost"):               # glows/halos are not what the camera looks at
            hit, loc, _n, _i, hob = scene.ray_cast(dg, loc + fwd * 1e-3, fwd, distance=2000)[:5]
        R.append(max(0.05, (loc - M.translation).length) if hit else None)
    # C28: a shot that rides a moving subject (the camera locked on a sinking pebble, the refs' coin flight) reads
    # as a camera at rest: the scene lists those spans in QA_CAM_FOLLOW = [(f0, f1, object name)] and the bump
    # test measures the camera's motion relative to that object there (the strata streaming past is not a surge)
    follow = {}
    for f0, f1, name in getattr(mod, "QA_CAM_FOLLOW", []):
        ob = bpy.data.objects[name]
        for f in range(max(1, f0 - 1), min(mod.FRAMES, f1) + 1):
            scene.frame_set(f)
            follow[f] = ob.matrix_world.translation.copy()
    probs = []
    # an art-directed hard cut (a scene's QA_CUTS = [first frame of the new shot], e.g. a bodycam story's time jump)
    # is not a camera move: the one step across it is left out of the zoom, bump and turn tests (C16 still holds
    # on each side of it)
    cut = {c - 1 for c in getattr(mod, "QA_CUTS", [])}

    def reversals(series, hyst, unit, lim, label):
        """turning points with hysteresis: a turn only counts once the motion has gone back by > hyst"""
        for ax in range(3):
            vals = [p[ax] for p in series]
            turns, ext, ext_i, dirn = [], vals[0], 0, 0
            for i, x in enumerate(vals):
                if dirn >= 0 and x > ext or dirn <= 0 and x < ext:
                    if dirn == 0 and abs(x - vals[0]) > hyst:
                        dirn = 1 if x > vals[0] else -1
                    ext, ext_i = x, i
                elif dirn and abs(x - ext) > hyst:
                    turns.append((ext_i + 1, ext))
                    dirn, ext, ext_i = -dirn, x, i
            run = []
            for a, b in zip(turns, turns[1:]):
                small = abs(b[1] - a[1]) * unit < lim and b[0] - a[0] < 120
                if label == "position":
                    # C28: close to the subject a 10 cm orbit is a deliberate move, not a float: an excursion is
                    # only small if it is also small as seen from what the camera looks at (< 2 deg, as for aim)
                    rr = [r for r in R[a[0] - 1:b[0]] if r] or [10.0]
                    small = small and abs(b[1] - a[1]) / min(rr) < math.radians(wiggle_deg)
                run = run + [b] if small else []
                if len(run) >= wiggle_n:
                    axis = (("heading", "pitch", "-") if label == "aim" else ("x", "y", "z"))[ax]
                    probs.append((run[0][0], f"{label} wiggles ({axis}) around f{run[0][0]}-f{run[-1][0]}"))
                    run = []
    reversals(P, 0.004, 1.0, wiggle_m, "position")
    for i in range(1, len(D)):                          # unwrap the heading
        while D[i][0] - D[i - 1][0] > 180:
            D[i] = (D[i][0] - 360, D[i][1], 0.0)
        while D[i][0] - D[i - 1][0] < -180:
            D[i] = (D[i][0] + 360, D[i][1], 0.0)
    reversals(D, 0.15, 1.0, wiggle_deg, "aim")
    zr = []
    for i in range(1, len(L)):
        dl = abs(math.log(L[i] / L[i - 1]))
        dd = abs(math.log(R[i] / R[i - 1])) if R[i] and R[i - 1] else 0.0
        zr.append(0.0 if i in cut else max(0.0, dl - dd))
    i = 0
    while i + zoom_win <= len(zr):
        avg = sum(zr[i:i + zoom_win]) / zoom_win
        if avg > zoom_rate:
            j = i
            while j + zoom_win <= len(zr) and sum(zr[j:j + zoom_win]) / zoom_win > zoom_rate:
                j += 1
            probs.append((i + 2, f"snap zoom f{i + 2}-f{j + zoom_win}: lens {L[i]:.0f}->{L[min(j + zoom_win, len(L) - 1)]:.0f} mm "
                                 f"not covered by a camera move"))
            i = j + zoom_win
        else:
            i += 1
    # bumps (C16): inside one move the motion should swell and settle once. A dip between two surges (each
    # surge clearly faster than the dip), or a sudden change in turn rate, reads as a bumpy, shaky camera.
    m = [0.0]
    for i in range(1, len(P)):
        dp = P[i] - P[i - 1]
        if i + 1 in follow and i in follow:
            dp = dp - (follow[i + 1] - follow[i])
        rel = dp.length / (R[i] or 10.0)
        turn = math.radians(abs(D[i][0] - D[i - 1][0]) * math.cos(math.radians(D[i][1])) + abs(D[i][1] - D[i - 1][1]))
        m.append(m[-1] if i in cut else rel + turn + abs(math.log(L[i] / L[i - 1])))
    sm = [sum(m[max(0, i - 2):i + 3]) / len(m[max(0, i - 2):i + 3]) for i in range(len(m))]   # 5-frame smoothing
    i = 1
    while i < len(sm) - 1:
        if sm[i] <= sm[i - 1] and sm[i] < sm[i + 1] and sm[i] > bump_floor:
            left = max(sm[max(0, i - bump_win):i])
            right = max(sm[i + 1:i + 1 + bump_win])
            if min(left, right) > sm[i] / bump_dip:
                probs.append((i + 1, f"bumpy move around f{i + 1}: the camera slows to {sm[i] / min(left, right):.0%} "
                                     f"between two surges (make it one smooth curve, C16)"))
                i += bump_win
                continue
        i += 1
    for i in range(2, len(m)):
        if i in cut or i - 1 in cut:
            continue
        tr = [abs(D[k][0] - D[k - 1][0]) * math.cos(math.radians(D[k][1])) + abs(D[k][1] - D[k - 1][1]) for k in (i - 1, i)]
        if abs(tr[1] - tr[0]) > turn_jerk:
            probs.append((i + 1, f"jerky turn at f{i + 1}: turn rate jumps {tr[0]:.2f} -> {tr[1]:.2f} deg/frame"))
    for _, msg in sorted(probs):
        fail("camfeel", msg)
    print(f"camfeel: {len(probs)} problems (wiggle: >= {wiggle_n} small reversals; zoom: > {zoom_rate}/frame)")


# ------------------------------------------------------------------ camera life (C28, owner refs: coin toss, glove)
def check_camlife(mod, subjects, still=0.002, max_still=36, still_share=0.25, reframe=0.012, max_gap=60,
                  min_h=0.15, min_frac=0.7, settle=0.12, swell=2.4,
                  swell_med=4.0):
    """C28: the camera is never stiff. Measured on the owner's reference shorts (optical flow): the camera is
    still in only 11-19% of frames (never > ~1 s), re-frames 1.5-1.8 times a second with fast eased moves, and
    the subject fills 40-70% of the frame. Checks, per frame:
      still   camera motion (|dpos| / distance to what it looks at + turn + |dlog lens|) plus framing motion is
              under `still` for more than `max_still` frames in a row, or in more than `still_share` of frames;
      reframe inside each QA_SUBJECTS beat, the framing of the subject (its direction and log distance from the
              camera, the lens, its spot on screen) must make a fast move (5-frame peak >= `reframe`/frame) at
              least every `max_gap` frames. A camera that rides the subject at a fixed framing is not a re-frame;
      size    the beat's subject fills >= `min_h` of the frame height in `min_frac` of its frames.
    A scene lists art-directed rests (a payoff the camera holds on) in QA_CAM_REST = [(f0, f1)]."""
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    cam = scene.camera
    rest = getattr(mod, "QA_CAM_REST", [])
    beat = {}
    for f0, f1, prefixes in subjects:
        for f in range(f0, f1 + 1):
            beat[f] = tuple(prefixes)
    P, D, L, R, F, H = [], [], [], [], [], []
    for f in range(1, mod.FRAMES + 1):
        scene.frame_set(f)
        M = cam.matrix_world
        eye = M.translation.copy()
        fwd = (M.to_quaternion() @ Vector((0, 0, -1))).normalized()
        P.append(eye)
        D.append(fwd)
        L.append(cam.data.lens)
        dg = bpy.context.evaluated_depsgraph_get()
        hit, loc, _n, _i, hob = scene.ray_cast(dg, eye, fwd, distance=2000)[:5]
        while hit and hob.get("qa_ghost"):
            hit, loc, _n, _i, hob = scene.ray_cast(dg, loc + fwd * 1e-3, fwd, distance=2000)[:5]
        R.append(max(0.05, (loc - eye).length) if hit else 10.0)
        fr = None
        h = None
        if f in beat:
            b = _screen_box(scene, cam, beat[f])
            pts = [o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8) for o in bpy.data.objects
                   if o.type == "MESH" and o.name.startswith(beat[f]) and max(abs(c) for c in o.matrix_world.to_scale()) > 1e-3]
            if b and pts:
                ctr = sum(pts, Vector()) / len(pts)
                v = ctr - eye
                fr = (beat[f], math.atan2(v.x, v.y), math.asin(max(-1, min(1, v.z / v.length))), math.log(v.length),
                      math.log(cam.data.lens), (b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
                h = min(b[3], 1) - max(b[1], 0)
        F.append(fr)
        H.append(h)
    n = len(P)
    follow = {}
    for g0, g1, name in getattr(mod, "QA_CAM_FOLLOW", []):
        ob = bpy.data.objects[name]
        for f in range(max(1, g0 - 1), min(mod.FRAMES, g1) + 1):
            scene.frame_set(f)
            follow[f] = ob.matrix_world.translation.copy()
    cm, fm, cr = [0.0], [0.0], [0.0]
    cut = {c - 1 for c in getattr(mod, "QA_CUTS", [])}         # art-directed hard cuts (see check_camfeel)
    for i in range(1, n):
        if i in cut:
            cm.append(cm[-1])
            cr.append(cr[-1])
            fm.append(0.0)
            continue
        turn = math.acos(max(-1.0, min(1.0, D[i].dot(D[i - 1]))))
        cm.append((P[i] - P[i - 1]).length / R[i] + turn + abs(math.log(L[i] / L[i - 1])))
        dp = P[i] - P[i - 1]
        if i + 1 in follow and i in follow:
            dp = dp - (follow[i + 1] - follow[i])
        rm = sorted(R[max(0, i - 4):i + 5])[len(R[max(0, i - 4):i + 5]) // 2]   # median: a ray slipping past an edge is not a move
        cr.append(dp.length / rm + turn + abs(math.log(L[i] / L[i - 1])))   # the camera's own move
        a, b = F[i - 1], F[i]
        if a and b and a[0] == b[0]:
            daz = (b[1] - a[1] + math.pi) % (2 * math.pi) - math.pi
            fm.append(abs(daz) * math.cos(b[2]) + abs(b[2] - a[2]) + abs(b[3] - a[3]) + abs(b[4] - a[4])
                      + math.hypot(b[5] - a[5], b[6] - a[6]))
        else:
            fm.append(0.0)
    sm = lambda x: [sum(x[max(0, i - 2):i + 3]) / len(x[max(0, i - 2):i + 3]) for i in range(len(x))]
    cs, fs, crs = sm(cm), sm(fm), sm(cr)
    if os.environ.get("QA_DUMP_CAM"):
        a, b = map(int, os.environ["QA_DUMP_CAM"].split(","))
        for i in range(a - 1, b):
            print(f"cam f{i + 1} fs {fs[i]:.4f} crs {crs[i]:.4f} R {R[i]:.2f}")
    resting = lambda f: any(a <= f <= b for a, b in rest)
    # still
    st = [cs[i] + fs[i] < still and not resting(i + 1) for i in range(n)]
    share = sum(st) / n
    if share > still_share:
        fail("camlife", f"the camera is still in {share:.0%} of frames (refs 11-19%; keep <= {still_share:.0%}, C28)")
    run, i = 0, 0
    while i < n:
        if st[i]:
            j = i
            while j < n and st[j]:
                j += 1
            if j - i > max_still:
                fail("camlife", f"the camera stands still f{i + 1}-f{j} ({(j - i) / 30:.1f} s; keep <= {max_still / 30:.1f} s, C28)")
            run = max(run, j - i)
            i = j
        else:
            i += 1
    # re-frames inside each beat
    gaps = 0
    for f0, f1, prefixes in subjects:
        peaks = [f0] + [i + 1 for i in range(max(1, f0 - 1), min(n - 1, f1)) if fs[i] >= reframe and fs[i] >= fs[i - 1]
                        and fs[i] > fs[i + 1]] + [f1]
        for a, b in zip(peaks, peaks[1:]):
            if b - a > max_gap and not all(resting(f) for f in range(a + 6, b - 6)):
                gaps += 1
                fail("camlife", f"{prefixes[0]}: no re-frame f{a}-f{b} ({(b - a) / 30:.1f} s at one framing; a fast eased "
                                f"move to a new view at least every {max_gap / 30:.1f} s, C28)")
    # eased, not linear (owner, blockout v5: "very linear and boring, the camera should slow down and speed up
    # from place to place"): between two re-frames the camera's own motion (relative to a followed subject) must
    # settle to <= `settle` of the smaller of the two peaks, so every move visibly speeds up and slows down.
    # A move blended over a steady drift, or moves running into each other, never settles and reads linear.
    flat_moves, dips, linear = [], [], []
    for f0, f1, prefixes in subjects:
        pk = [i for i in range(max(1, f0), min(n - 1, f1))
              if fs[i] >= reframe and crs[i] >= max(crs[max(0, i - 12):i + 13]) and crs[i] > 0]
        for p, q in zip(pk, pk[1:]):
            d = min(crs[p:q + 1]) / min(crs[p], crs[q])
            if d > settle:
                flat_moves.append((p + 1, q + 1, d))
        # shape: from the low point before a peak to the low point after it, the peak is >= `swell` x the mean
        # speed (a smootherstep is 1.9; a slow start, a fast middle and a long soft landing is ~2.5+)
        lows = [max(f0, pk[0] - 45) if pk else f0]
        for p, q in zip(pk, pk[1:]):
            lows.append(min(range(p, q + 1), key=lambda j: crs[j]))
        if pk:
            lows.append(min(min(n - 1, f1), pk[-1] + 45))
        for k, p in enumerate(pk):
            seg = crs[lows[k]:lows[k + 1] + 1]
            r = crs[p] / (sum(seg) / len(seg))
            dips.append(round(r, 2))
            if r < swell:
                linear.append((p + 1, r))
    med = sorted(dips)[len(dips) // 2] if dips else 99.0
    if med < swell_med:
        fail("camlife", f"the camera's moves are evenly paced (median peak {med:.1f}x the mean speed, need >= "
                        f"{swell_med}): every move should speed up and slow down visibly, not glide (C28)")
    for p, r in linear:
        fail("camlife", f"re-frame at f{p} moves too evenly: peak {r:.1f}x its mean speed (need >= {swell}); slow "
                        f"start, fast middle, long soft landing (C28)")
    for p, q, d in flat_moves:
        fail("camlife", f"moves f{p} and f{q} run into each other: the camera only slows to {d:.0%} of their speed "
                        f"between them (need <= {settle:.0%}); ease out, settle, then ease into the next (C28)")
    # subject size
    small = 0
    for f0, f1, prefixes in subjects:
        hs = [H[f - 1] or 0.0 for f in range(f0, f1 + 1)]
        ok = sum(h >= min_h for h in hs) / max(1, len(hs))
        if ok < min_frac:
            small += 1
            fail("camlife", f"{prefixes[0]} (f{f0}-f{f1}) fills >= {min_h:.0%} of the frame height in only {ok:.0%} of "
                            f"frames (median {sorted(hs)[len(hs) // 2]:.1%}); get close, subject big (C28)")
    if os.environ.get("QA_DUMP_CAM"):
        print("dips", sorted(round(x, 3) for x in dips))
    print(f"camlife: {len(linear)} evenly-paced re-frames, {len(flat_moves)} run-ons; still {share:.0%} of frames (longest {run} f), {gaps} beat gaps without a re-frame, "
          f"{small} beats with a small subject")


# ------------------------------------------------------------------ dead moments (C14)
def check_dead(mod, max_gap=60, still=0.004):
    """something new must START on screen at least every `max_gap` frames: an element appears, a curve starts
    drawing or an object at rest starts moving, inside the camera frame. Looping ambience (snow, aurora...)
    doesn't count: list its name prefixes in the scene's QA_AMBIENT."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    scene = bpy.context.scene
    cam = scene.camera
    amb = tuple(getattr(mod, "QA_AMBIENT", ()))
    objs = [o for o in bpy.data.objects if o.type in ("MESH", "CURVE") and not o.name.startswith(amb)
            and (o.animation_data or (o.type == "CURVE" and o.data.animation_data)
                 or (o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data)
                 or any(p.animation_data for p in _parents(o)))]
    prev = {}
    starts = []                                         # frames where something new starts in view
    for f in range(1, mod.FRAMES + 1):
        scene.frame_set(f)
        n = 0
        for o in objs:
            M = o.matrix_world
            sc = max(abs(c) for c in M.to_scale())
            if o.type == "CURVE":
                ext = (o.data.bevel_factor_start, o.data.bevel_factor_end)
            elif o.data.shape_keys:                     # shape-key motion (e.g. a slab flying out of the pit)
                ext = (sum(k.value for k in o.data.shape_keys.key_blocks), 0.0)
            else:
                ext = (0.0, 0.0)
            m0 = o.active_material
            if m0 is not None and m0.animation_data:      # fades (e.g. the X-ray reveal)
                ext = (ext[0] + m0.diffuse_color[3], ext[1])
            vis = sc > 1e-2 and not o.hide_render and (m0 is None or not m0.animation_data or m0.diffuse_color[3] > 0.02) and (o.type != "CURVE" or ext[1] - ext[0] > 1e-3)
            # where it is on screen is where its body is: a door turning on its hinge or a bulb swinging on its cord
            # moves although its origin (the pivot) stays put
            bc = M @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8)
            st = (bc, sc, ext, vis)
            if o.name in prev:
                p0, s0, e0, v0 = prev[o.name]
                moving = (st[0] - p0).length > still or abs(sc - s0) > 0.02 * max(sc, s0) or \
                    abs(ext[0] - e0[0]) + abs(ext[1] - e0[1]) > 1e-3
                was = o.name in _dead_moving
                if moving and not was and (vis or v0):
                    from mathutils import Vector
                    ctr = M @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8)
                    c = world_to_camera_view(scene, cam, ctr)
                    if 0 < c.x < 1 and 0 < c.y < 1 and c.z > 0:
                        n += 1
                if moving:
                    _dead_moving.add(o.name)
                else:
                    _dead_moving.discard(o.name)
            prev[o.name] = st
        if n:
            starts.append(f)
    gaps = [(a, b) for a, b in zip([1] + starts, starts + [mod.FRAMES]) if b - a > max_gap]
    for a, b in gaps:
        fail("dead", f"nothing new starts on screen from f{a} to f{b} ({(b - a) / mod.FPS:.1f} s): "
                     f"keep the explained flow moving (C14)")
    print(f"dead: {len(objs)} story elements, {len(starts)} frames with a new start, longest gap "
          f"{max([b - a for a, b in zip([1] + starts, starts + [mod.FRAMES])] or [0])} frames")


_dead_moving = set()


# ------------------------------------------------------------------ rendered frames
def check_frames(folder, ratio=4.0):
    import glob

    import numpy as np
    from PIL import Image
    fs = sorted(glob.glob(os.path.join(folder, "[0-9]*.png")))
    prev, d = None, []
    for f in fs:
        a = np.asarray(Image.open(f).convert("L").resize((135, 240)), np.float32)
        if prev is not None:
            d.append(np.abs(a - prev).mean())
        prev = a
    d = np.array(d)
    med = float(np.median(d)) or 1
    for i in np.where(d > ratio * med)[0]:
        warn("frames", f"big change into frame {os.path.basename(fs[i + 1])}: {d[i] / med:.1f}x median, look at it")


def check_facing(mod, pairs, step=4, max_deg=50.0):
    """C19 (review rmxli2nkp): a character looks at what it reacts to (QA_FACING: (rig, target, f0, f1))"""
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    bad = defaultdict(list)
    for who, tgt, f0, f1 in pairs:
        o, t = bpy.data.objects.get(who), bpy.data.objects.get(tgt)
        if not o or not t:
            fail("facing", f"QA_FACING names a missing object: {who} / {tgt}")
            continue
        for f in range(f0, f1 + 1, step):
            scene.frame_set(f)
            if min(o.matrix_world.to_scale()) < 0.05 or min(t.matrix_world.to_scale()) < 0.05:
                continue
            fwd = o.matrix_world.to_3x3() @ Vector((1, 0, 0))
            d = t.matrix_world.translation - o.matrix_world.translation
            fwd.z = d.z = 0
            if fwd.length < 1e-6 or d.length < 1e-3:
                continue
            ang = math.degrees(fwd.angle(d))
            if ang > max_deg:
                bad[(who, tgt)].append((f, round(ang)))
    for (who, tgt), fs in bad.items():
        fail("facing", f"{who} looks {fs[0][1]} deg away from {tgt} on frames {fs[0][0]}..{fs[-1][0]} ({len(fs)} samples)")
    print(f"facing: {len(pairs)} pairs, {len(bad)} looking away")


def check_ink(mod, step=6, slack=3.0):
    """C20 (review rmxli2nkp): ink hulls never spike (degenerate faces + even-offset Solidify -> long shards)"""
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    objs = [o for o in bpy.data.objects if o.type == "MESH" and any(m.name == "Outline" for m in o.modifiers)]
    bad = defaultdict(list)
    for f in range(1, mod.FRAMES + 1, step):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for o in objs:
            if min(abs(x) for x in o.matrix_world.to_scale()) < 1e-2 or o.hide_render:
                continue
            mo = o.modifiers["Outline"]
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mats = [m.name if m else "" for m in ev.data.materials] if ev.data else []
            body, hull = set(), set()
            for p in me.polygons:
                ink = p.material_index < len(mats) and mats[p.material_index].startswith("Ink")
                (hull if ink else body).update(p.vertices)
            if body and hull:
                vs = me.vertices
                lo = Vector([min(vs[i].co[k] for i in body) for k in range(3)])
                hi = Vector([max(vs[i].co[k] for i in body) for k in range(3)])
                lim = slack * abs(mo.thickness) + 1e-3
                out = 0.0
                for i in hull:
                    c = vs[i].co
                    out = max(out, *(max(lo[k] - c[k], c[k] - hi[k], 0.0) for k in range(3)))
                if out > lim:
                    bad[o.name].append((f, round(out, 3)))
            ev.to_mesh_clear()
    for n, fs in bad.items():
        fail("ink", f"{n}: outline spikes {max(x for _, x in fs)} m past the mesh on frames {fs[0][0]}..{fs[-1][0]}")
    print(f"ink: {len(objs)} outlined objects, {len(bad)} with spikes")


SHADED = ("ShaderNodeShaderToRGB", "ShaderNodeLayerWeight", "ShaderNodeFresnel", "ShaderNodeNewGeometry",
          "ShaderNodeTexCoord", "ShaderNodeBsdfDiffuse", "ShaderNodeBsdfPrincipled", "ShaderNodeAttribute")


def check_flat(mod):
    """C18 (review rmxli2nkp): never a flat colour. Every visible material (styled stage) must vary across the
    surface (cel shading, a gradient, a texture). Tiny decals listed in QA_FLAT_OK are exempt."""
    import bpy
    if bpy.context.scene.render.engine == "BLENDER_WORKBENCH":
        print("flat: blockout (Workbench), skipped")
        return
    ok = tuple(getattr(mod, "QA_FLAT_OK", ()))
    flat = defaultdict(list)
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or any(t in o.name for t in ok) or not o.data.materials:
            continue
        for m in o.data.materials:
            if not m or m.name.startswith("Ink") or not m.node_tree:
                continue
            types = {n.bl_idname for n in m.node_tree.nodes}
            if not any(t in SHADED or t.startswith("ShaderNodeTex") for t in types):
                flat[m.name].append(o.name)
    for m, os_ in flat.items():
        fail("flat", f"material {m} is one flat colour (on {len(os_)} objects, e.g. {os_[0]}): add shading or a gradient")
    print(f"flat: {len(flat)} flat materials")


def check_particles(mod, prefixes, step=6, max_frac=0.016):
    """C22 (review rmxlmpqqh): particles are small sparks. Every visible particle (QA_PARTICLES name prefixes)
    must stay under max_frac of the frame height on screen, whatever the camera distance."""
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    cam = scene.camera
    W, H = scene.render.resolution_x, scene.render.resolution_y
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(tuple(prefixes))]
    bad = defaultdict(list)
    for f in range(1, mod.FRAMES + 1, step):
        scene.frame_set(f)
        for o in objs:
            if o.hide_render or min(abs(x) for x in o.matrix_world.to_scale()) < 0.05:
                continue
            mw = o.matrix_world
            lo = [min(c[i] for c in o.bound_box) for i in range(3)]
            hi = [max(c[i] for c in o.bound_box) for i in range(3)]
            r = max((hi[i] - lo[i]) * abs(mw.to_scale()[i]) for i in range(3)) / 2       # bounding sphere
            c = mw @ Vector([(lo[i] + hi[i]) / 2 for i in range(3)])
            p0 = world_to_camera_view(scene, cam, c)
            if p0.z <= 0 or not (0 <= p0.x <= 1 and 0 <= p0.y <= 1):
                continue
            up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
            p1 = world_to_camera_view(scene, cam, c + up * r)
            size = 2 * abs(p1.y - p0.y)                                  # its diameter on screen / frame height
            if size > max_frac:
                bad[o.name].append((f, size))
    for nm, fs in sorted(bad.items()):
        big = max(fs, key=lambda x: x[1])
        fail("particles", f"{nm} is {big[1] * 100:.1f}% of the frame height at frame {big[0]} (max {max_frac * 100:.1f}%):"
                          f" particles must be small sparks ({len(fs)} samples)")
    print(f"particles: {len(objs)} particles, {len(bad)} too big")


def _loose_parts(me):
    parent = list(range(len(me.vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for p in me.polygons:
        vs = list(p.vertices)
        for v in vs[1:]:
            a, b = find(vs[0]), find(v)
            if a != b:
                parent[a] = b
    return len({find(i) for p in me.polygons for i in p.vertices})


def check_twins(mod, twins, tol=0.15):
    """C23 (review rmxlmpqqh): a stand-in half (the cut-away shell) is built like the half it mirrors: the same
    number of blocks (loose parts) as its twin objects (QA_TWINS: (stand-in, regex of the twin objects))"""
    import re
    import bpy
    for stand, rx in twins:
        o = bpy.data.objects.get(stand)
        if not o:
            fail("twins", f"QA_TWINS names a missing object: {stand}")
            continue
        n = _loose_parts(o.data)
        m = sum(1 for t in bpy.data.objects if t.type == "MESH" and re.match(rx, t.name))
        if not m or abs(n - m) > tol * m:
            fail("twins", f"{stand} is built from {n} piece(s) but the half it stands in for has {m}: "
                          "build it like its twin (same blocks, seams and shading)")
        else:
            print(f"twins: {stand} {n} pieces vs {m}")


# ------------------------------------------------------------------ fast zoom-in hook (C24)
def check_hook(mod, win=45, ratio=2.5, start=6):
    """every video opens on a fast zoom-in: the framed width at the subject (distance to what the camera looks at
    x 36 / lens) shrinks by >= ratio within the first win frames (1.5 s), and the move is under way by frame start.
    A scene may set QA_HOOK = (win, ratio) only if the owner art-directed a different opening."""
    import bpy
    from mathutils import Vector
    win, ratio = getattr(mod, "QA_HOOK", (win, ratio))
    scene = bpy.context.scene
    cam = scene.camera
    W = []
    for f in range(1, min(mod.FRAMES, win + 1) + 1):
        scene.frame_set(f)
        M = cam.matrix_world
        fwd = (M.to_quaternion() @ Vector((0, 0, -1))).normalized()
        dg = bpy.context.evaluated_depsgraph_get()
        hit, loc, _n, _i, hob = scene.ray_cast(dg, M.translation, fwd, distance=2000)[:5]
        while hit and hob.get("qa_ghost"):
            hit, loc, _n, _i, hob = scene.ray_cast(dg, loc + fwd * 1e-3, fwd, distance=2000)[:5]
        d = (loc - M.translation).length if hit else 2000.0
        W.append(d * 36.0 / cam.data.lens)
    best = min(range(len(W)), key=lambda i: W[i])
    got = W[0] / W[best]
    moving = next((i + 1 for i in range(1, len(W)) if W[i] < W[0] * 0.98), None)
    if got < ratio:
        fail("hook", f"no fast zoom-in hook: framed width only shrinks {got:.2f}x in the first {win} frames "
                     f"(need >= {ratio}x, C24)")
    elif moving is None or moving > start:
        fail("hook", f"the zoom-in hook starts late (f{moving}); it must be under way by f{start} (C24)")
    print(f"hook: framed width {W[0]:.1f} -> {W[best]:.1f} m by f{best + 1} ({got:.2f}x; need >= {ratio}x in {win} frames)")


# ------------------------------------------------------------------ framing and show-what-you-say (C25, C27)
def _screen_box(scene, cam, prefixes):
    """union screen box (x0, y0, x1, y1; 0..1, y down) of the visible meshes whose names start with prefixes"""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    import bpy
    xs, ys = [], []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith(prefixes) or o.hide_render:
            continue
        if max(abs(c) for c in o.matrix_world.to_scale()) < 1e-3:
            continue
        for c in o.bound_box:
            v = world_to_camera_view(scene, cam, o.matrix_world @ Vector(c))
            if v.z > 0:
                xs.append(v.x)
                ys.append(1 - v.y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _seen(scene, cam, prefixes):
    """True if a ray from the camera to the centre of at least one of the objects hits that object first
    (not hidden behind a disc, a wall or anything else; see-through qa_ghost glows don't block)"""
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    eye = cam.matrix_world.translation
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith(prefixes) or o.hide_render:
            continue
        if max(abs(c) for c in o.matrix_world.to_scale()) < 1e-3:
            continue
        ctr = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8)
        d = ctr - eye
        hit, loc, _n, _i, hob = scene.ray_cast(dg, eye, d.normalized(), distance=d.length + 0.05)[:5]
        while hit and hob.get("qa_ghost"):
            hit, loc, _n, _i, hob = scene.ray_cast(dg, loc + d.normalized() * 1e-3, d.normalized(), distance=d.length)[:5]
        if hit and hob.name.startswith(prefixes):
            return True
    return False


def check_center(mod, subjects, step=3, box=(0.22, 0.2, 0.78, 0.8), max_run=15):
    """C25 (review rmxmrythn): the subject of each beat sits in the centre of the 9:16 frame. subjects: the scene's
    QA_SUBJECTS = [(f0, f1, name prefixes)]. Fails when the subject's screen centre stays outside the central box
    (or off screen) for more than max_run frames in a row."""
    import bpy
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    bad = 0
    for f0, f1, prefixes in subjects:
        run, worst = 0, (0, None)
        for f in range(f0, f1 + 1, step):
            scene.frame_set(f)
            b = _screen_box(scene, cam, tuple(prefixes))
            cx, cy = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) if b else (-1, -1)
            off = not (box[0] <= cx <= box[2] and box[1] <= cy <= box[3])
            run = run + step if off else 0
            if run > worst[0]:
                worst = (run, (f, cx, cy))
        if worst[0] > max_run:
            f, cx, cy = worst[1]
            bad += 1
            fail("center", f"{prefixes[0]} (f{f0}-f{f1}) is off-centre for {worst[0]} frames, e.g. f{f} at "
                           f"({cx:.2f}, {cy:.2f}); keep the subject in the middle of the frame (C25)")
    print(f"center: {len(subjects)} beat subjects, {bad} off-centre")


def check_show(mod, shows, step=3, min_frac=0.6):
    """C27 (review rmxmrythn): what the narration names is on screen, big enough to recognise on a phone, while it
    is said. shows: the scene's QA_SHOW = [(words, f0, f1, name prefixes, min height as a fraction of the frame)]."""
    import bpy
    scene, cam = bpy.context.scene, bpy.context.scene.camera
    bad = 0
    for words, f0, f1, prefixes, min_h in shows:
        n = ok = 0
        best = 0.0
        for f in range(f0, f1 + 1, step):
            scene.frame_set(f)
            b = _screen_box(scene, cam, tuple(prefixes))
            n += 1
            if b:
                h = min(b[3], 1) - max(b[1], 0)
                on = b[2] > 0 and b[0] < 1 and b[3] > 0 and b[1] < 1 and _seen(scene, cam, tuple(prefixes))
                best = max(best, h if on else 0)
                ok += on and h >= min_h
        if ok < min_frac * n:
            bad += 1
            fail("show", f'"{words}" (f{f0}-f{f1}): {prefixes[0]} is big enough on screen in only {ok}/{n} '
                         f"samples (largest {best:.1%} of the frame height, need {min_h:.0%}; C27)")
    print(f"show: {len(shows)} named things, {bad} not shown")


def _objs_bvh(objs, dg):
    """one BVH of the evaluated, world-space triangles of objs (and the raw vertices, for distance probes)"""
    from mathutils.bvhtree import BVHTree
    verts, polys = [], []
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        k = len(verts)
        verts += [oe.matrix_world @ v.co for v in me.vertices]
        polys += [[k + i for i in p.vertices] for p in me.polygons]
        oe.to_mesh_clear()
    return (BVHTree.FromPolygons(verts, polys) if polys else None), verts


def check_contact(mod, pairs, gap=0.006):
    """C30 (review rmxvq7rrn: "the hand passed through the paper ... make it attach"): a thing that rests on or is
    held by another touches it and never cuts through it. pairs: the scene's QA_CONTACT = [(prop prefixes, support
    prefixes, frames)]. FAIL if any prop triangle intersects a support triangle, or if the prop's nearest vertex is
    more than `gap` off the support (floating)."""
    import bpy
    scene = bpy.context.scene
    bad = 0
    for props, supports, frames in pairs:
        props, supports = tuple(props), tuple(supports)
        for f in frames:
            scene.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            P = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(props)]
            S = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(supports)]
            if P and all(max(o.matrix_world.to_scale()) < 1e-3 for o in P):
                continue                                  # hidden (HIDE scale): nothing on screen to touch
            if not P or not S:
                fail("contact", f"f{f}: no mesh named {props[0]}* or {supports[0]}*")
                bad += 1
                continue
            bp, vp = _objs_bvh(P, dg)
            bs, _ = _objs_bvh(S, dg)
            cut = len(bp.overlap(bs))
            near = min((bs.find_nearest(v)[3] for v in vp), default=1e9)
            if cut:
                bad += 1
                fail("contact", f"f{f}: {props[0]} cuts through {supports[0]} ({cut} intersecting triangle pairs; C30)")
            elif near > gap:
                bad += 1
                fail("contact", f"f{f}: {props[0]} floats {near * 1000:.0f} mm off {supports[0]} (> {gap * 1000:.0f} mm; C30)")
    print(f"contact: {len(pairs)} resting/held pairs, {bad} bad")


def check_pov(mod, spec, step=1):
    """Found footage (owner, Backrooms reference review): the camera IS the character's head or hand-held camera.
    It never flies away from the body: its height above the floor under it stays in a person's reach (crouch to
    arm raised), it never moves faster than a person runs (except across an art-directed QA_CUTS cut), and when it
    travels it carries the body's step bob in 3D (a gliding dolly reads as a drone, not a person).
    Scene QA_POV = {"eye": (lo, hi) m, "vmax": m/s, "bob": m (min vertical bob rms while travelling)}.
    With "body": an object at the character's feet, the camera is measured against the body instead of the floor
    under the lens: the feet stay on a floor, the lens stays within "reach" m of them sideways and "eye" above them
    (a camera lowered into a hole on an outstretched arm is still held by someone)."""
    import bpy
    import numpy as np
    from mathutils import Vector
    scene = bpy.context.scene
    cam = scene.camera
    lo, hi = spec.get("eye", (0.25, 2.1))
    vmax, bob = spec.get("vmax", 7.0), spec.get("bob", 0.008)
    body = bpy.data.objects[spec["body"]] if spec.get("body") else None
    reach = spec.get("reach", 0.9)
    cut = set(getattr(mod, "QA_CUTS", []))
    P, Hs, bad_h = [], [], []
    for f in range(1, mod.FRAMES + 1, step):
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        o = cam.matrix_world.translation.copy()
        P.append((f, o))
        def down(src):
            hit, loc, _n, _i, hob = scene.ray_cast(dg, src, Vector((0, 0, -1)), distance=50)[:5]
            # (props underfoot such as a glove, a letter or a puff are not what he stands on: floors are big)
            while hit and (hob.get("qa_ghost") or hob.get("qa_body")       # (his own sleeve under him is no floor)
                           or any(m and m.name.startswith("Ink") for m in hob.data.materials[:1])
                           or (body and max(hob.dimensions) < 0.5)):
                hit, loc, _n, _i, hob = scene.ray_cast(dg, loc - Vector((0, 0, 1e-3)), Vector((0, 0, -1)), distance=50)[:5]
            return hit, loc
        if body:                                        # a boot is ~10 cm wide: it bridges a seam between boards
            ft0 = body.matrix_world.translation + Vector((0, 0, 0.3))
            hits = [down(ft0 + Vector(d)) for d in ((0, 0, 0), (0.05, 0, 0), (-0.05, 0, 0), (0, 0.05, 0), (0, -0.05, 0))]
            hits = [x for x in hits if x[0]]
            hit, loc = max(hits, key=lambda x: x[1].z) if hits else (False, None)
        else:
            hit, loc = down(o)
        if body:
            ft = body.matrix_world.translation
            on_floor = hit and abs(loc.z - ft.z) < 0.12
            side = (Vector((o.x, o.y)) - Vector((ft.x, ft.y))).length
            h = (o.z - ft.z) if on_floor and side <= reach else None
        else:
            h = (o.z - loc.z) if hit else None
        Hs.append(h)
        if h is None or not lo <= h <= hi:
            bad_h.append(f)
    if bad_h:
        fail("pov", f"camera out of a person's reach ({lo}-{hi} m up{', ' + str(reach) + ' m out, feet on a floor' if body else ''}) on {len(bad_h)} frames, "
                    f"first {bad_h[:6]} (h={[None if Hs[(b - 1) // step] is None else round(Hs[(b - 1) // step], 2) for b in bad_h[:3]]})")
    fps = mod.FPS / step
    fast = [f for (f, a), (g, b) in zip(P, P[1:]) if not any(f < c <= g for c in cut) and (b - a).length * fps > vmax]
    if fast:
        fail("pov", f"camera faster than a person runs ({vmax} m/s) on {len(fast)} frames, first {fast[:6]}")
    # step bob: over every 1 s window where the camera travels > 0.6 m/s, the vertical position minus its
    # 0.4 s running mean must wobble by >= bob (rms)
    z = np.array([p.z for _f, p in P]); xy = np.array([(p.x, p.y) for _f, p in P])
    w = max(3, int(round(0.4 * fps))); k = np.ones(w) / w
    zr = z - np.convolve(np.pad(z, (w // 2, w - 1 - w // 2), mode="edge"), k, "valid")
    sp = np.r_[0, np.linalg.norm(np.diff(xy, axis=0), axis=1)] * fps
    for j in range(1, len(P)):
        if any(P[j - 1][0] < c <= P[j][0] for c in cut):
            sp[j] = 0.0                                 # the jump across a hard cut is not travel
    win = int(round(fps)); glide = []
    for i in range(0, len(z) - win, win // 2):
        fr = [P[j][0] for j in range(i, i + win)]
        if any(fr[0] < c <= fr[-1] for c in cut):
            continue
        if sp[i:i + win].mean() > 0.6 and zr[i:i + win].std() < bob:
            glide.append(fr[0])
    if glide:
        fail("pov", f"camera glides like a drone (travels without a step bob >= {bob * 100:.1f} cm) in "
                    f"{len(glide)} one-second windows, first at frames {glide[:6]}")
    hv = [h for h in Hs if h is not None] or [0.0]
    print(f"pov: eye height {min(hv):.2f}-{max(hv):.2f} m, top speed {sp.max():.1f} m/s, "
          f"{len(bad_h)} out-of-reach, {len(fast)} too fast, {len(glide)} glide windows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--audio")
    ap.add_argument("--frames")
    ap.add_argument("--zframes", default="")
    ap.add_argument("--skip", default="", help="comma list: snaps,zfight,camera,void,collide,camfeel,dead,facing,ink,flat,particles,twins,hook,center,show,camlife,pov,contact")
    a = ap.parse_args()
    skip = set(a.skip.split(","))
    if a.scene:
        mod, s = load_scene(a.scene)
        allow = getattr(mod, "QA_ALLOW_SNAP", ())
        if "snaps" not in skip:
            check_snaps(mod, allow=allow)
        if "zfight" not in skip:
            zf = [int(x) for x in a.zframes.split(",") if x] or getattr(mod, "QA_ZFRAMES", [1, mod.FRAMES])
            check_zfight(mod, zf)
        if "camera" not in skip:
            check_camera(mod, s)
        if "void" not in skip:
            check_void(mod)
        if "collide" not in skip:
            kw = {k: getattr(mod, "QA_" + k.upper()) for k in ("movers", "solids") if hasattr(mod, "QA_" + k.upper())}
            check_collide(mod, **kw)
        pov = getattr(mod, "QA_POV", None)
        if pov is not None and "pov" not in skip:
            # found footage: the shake, whips and body-locked framing ARE the style, so the explainer camera rules
            # (C15 no wiggle, C16/C28 eased re-frames, C24 fly-in hook, C25 centring) give way to check_pov
            check_pov(mod, pov)
            skip |= {"camfeel", "camlife", "hook", "center"}
        if "camfeel" not in skip:
            check_camfeel(mod)
        if "dead" not in skip:
            check_dead(mod)
        if "facing" not in skip and hasattr(mod, "QA_FACING"):
            check_facing(mod, mod.QA_FACING)
        if "ink" not in skip:
            check_ink(mod)
        if "flat" not in skip:
            check_flat(mod)
        if "particles" not in skip and hasattr(mod, "QA_PARTICLES"):
            check_particles(mod, mod.QA_PARTICLES)
        if "hook" not in skip:
            check_hook(mod)
        if "center" not in skip and hasattr(mod, "QA_SUBJECTS"):
            check_center(mod, mod.QA_SUBJECTS)
        if "camlife" not in skip and hasattr(mod, "QA_SUBJECTS"):
            check_camlife(mod, mod.QA_SUBJECTS)
        if "show" not in skip and hasattr(mod, "QA_SHOW"):
            check_show(mod, mod.QA_SHOW)
        if "contact" not in skip and hasattr(mod, "QA_CONTACT"):
            check_contact(mod, mod.QA_CONTACT)
        if "twins" not in skip and hasattr(mod, "QA_TWINS"):
            check_twins(mod, mod.QA_TWINS)
    if a.audio:
        check_audio(a.audio)
    if a.frames:
        check_frames(a.frames)
    print(f"\n{len(FAILS)} FAIL(s)")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
