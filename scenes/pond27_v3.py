"""Short #27 v3.1 "What Lives at the Bottom of a 1-Mile-Deep Pond?" (29 s). Blockout v3.

A journey with a goal (Art direction: goal and payoff): a hand drops a pebble into a backyard pond that is a mile
deep, and the camera rides the pebble all the way down (GOAL bar on the right, checkpoints at 10, 200 and 500 m)
to meet what lives at the bottom: a Baikal sculpin, in a hero close-up. Twist: it's real (Lake Baikal, the deepest
lake on Earth). The hand comes back with another pebble (loop).

Camera re-cut (v4, C28, the owner's reference shorts): close and centred on each subject, a fast eased re-frame
on every phrase that hands the camera from the pebble to the balloon, thermometer, clock, fingertip and sculpin,
a slow drift between, riding the sinking pebble so the strata stream past.

Review rmxmrythn fixes: every beat keeps its one subject centre frame (C25, mostly the pebble); the seal and the
oilfish are cut, the hero koi no longer dives or leaps (C26); the two adults stand big and unblocked on a
full-frame fingertip, the named sculpin gets a 4 s close-up with a hand outline for scale (C27). The set uses
the Modeller's library (StrataKit shaft, PlateauBase skirt, KoiSetPolish rim/falls/lilies, KoiHeroV2 koi).

    .venv/bin/python scenes/pond27_v3.py --stills 1,28,123,207,297,430,520,640,760,860 --scale 50 --out out/pond27/v3_stills
    .venv/bin/python scenes/pond27_v3.py --meta out/pond27/meta_v3.json
    .venv/bin/python scenes/pond27_v3.py --scale 50 --out out/pond27/block50_v4

Locally (Blender 5.2):  blender -b -P scenes/pond27_v3.py -- --scale 50 --out out/pond27/block50_v4

Every animated element and what it means (C6):
  hand          your hand holds a pebble over the pond, opens and drops it (and is back with another at the end)
  pebble        the journey: plops in, sinks centre frame all the way down, lands with a silt puff
  balloon       tied to the pebble: squeezed to half by 10 m (pressure doubled) and smaller with every metre
  light rays    sunbeams shorten and fade out by 200 m: the sunlight is gone
  thermometer   rides beside the pebble: its column drops, then locks just under 4 degrees (same all year)
  clock         its hand spins half an hour on "half an hour later"
  fingertip     your fingertip reaches down beside the landed pebble; two adults drop onto the nail and buckle
                under the weight, arrows press down on them: the pressure on every fingernail
  sculpin       rests on the floor, turns to look at the pebble, scoots closer, then looks at us
  hand outline  a hand drawn beside the sculpin: it is smaller than your hand
  Baikal        a real lake's depth profile draws on beside the shaft: deeper than our mile
  koi, lilies   life in the pond at the top (small background, the place is a backyard pond)
  bubbles       ambient: small bubbles rise up the shaft
"""
import argparse
import json
import math
import os
import sys

import bpy  # noqa: I001
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import pond27_v1 as v1  # noqa: E402
from pond27_v1 import (HIDE, POND_R, WATER_Z, COL, FLOOR_Z, PAL, bake, box, bump, cyl, empty, kscale,  # noqa: E402
                       mat, mesh_obj, prism, smooth01, uv_sphere, lerp_tab, WATER, STRATA, PLAT, setup_render)
from toonreel.toon import key, set_interp  # noqa: E402

FPS, VOFF = 30, 0.4                              # the C11 v3.1 take sits at 0.4 s (words_v31 is take time)
WORDS = json.load(open(os.path.join(ROOT, "assets/pond27/words_v31.json")))
assert len(WORDS) == 81, "narration must be the locked 81-word v3.1 script"
FRAMES = 870


def ease(df, n):
    """C28 move ease: a smootherstep of a smootherstep. A slow, visible start, a fast middle (3.5x the average
    speed, where the subject hands over) and a long soft landing. Peak acceleration 18.8 x angle / n^2, so moves
    travel (dolly, crane, truck) more than they turn."""
    return smooth01(smooth01(df / n))


def T(t):                                        # video time (s) -> frame
    return int(round(t * FPS))


# beats from Audio's line timings (video time) for assets/pond27/vo_27_v31_c11_expressive.wav
HOOK1 = 28                                       # C24: the zoom-in lands on the pond and the hand
PEB_DROP, PEB_IN = 18, 30                        # the hand opens / the pebble hits the water (1.0 s)
DIVE0 = 40                                       # ONE eased spiral dive riding the pebble down
CK10, CK200, CK500 = T(4.1), T(6.9), T(9.9)      # "Ten meters" / "Two hundred meters" / "Five hundred"
B_HALF, PEB_LAND = T(13.49), T(14.7)             # "Half an hour later" / "it lands"
DIVE1 = PEB_LAND
B_NAIL, B_NAIL1 = T(15.85), T(18.69)             # "Down here ... fingernail"
B_FISH, F_NAME, F_HAND, F_END = T(19.15), T(20.6), T(22.0), T(23.05)   # turns to look / "a Baikal sculpin" / "hand"
B_REAL, F_BAIKAL, F_DEEP = T(23.4), T(25.0), T(25.9)                   # "It's real" / "Lake Baikal" / "deepest"
B_LOOP = T(27.33)                                # "So, drop another pebble?"
RISE0 = 782                                      # ONE spiral rise back to the frame-1 pose

EVENTS = []
LABELS = []
QA_ZFRAMES = [1, 30, 150, 300, 441, 520, 640, 760, 860]
QA_MOVERS = ("PondKoi", "Sculpin", "Balloon", "SinkPebble", "Finger", "Hand")
QA_SOLIDS = ("StrataKit", "PlateauBase", "KoiSetPolish", "Plateau", "Lily")
QA_AMBIENT = ("Rise", "MarineSnow")
# the pebble passes from the hand to the water at one instant: the held pebble and the falling pebble are the
# same size at the same spot, so the hand-over is invisible (two objects only because the hand keeps one at the end)
QA_ALLOW_SNAP = ("HandPebble",)
PEB_X, PEB_Y = -0.4, 0.35                        # where the pebble enters, sinks and lands
GZ = FLOOR_Z + 0.45                              # top of the Modeller's sediment floor (bumps 0.36-0.44)
FL = GZ + 0.07                                   # the pebble's resting height on the silt
NAIL = Vector((0.0, 0.2, GZ + 0.41))        # top of the fingernail
SCULPIN = Vector((0.62, 0.78, GZ + 0.01))
# C25: the subject of each beat sits centre frame
QA_SUBJECTS = [(HOOK1, PEB_IN, ("SinkPebble", "HandPalm", "HandFinger")),
               (PEB_IN + 14, CK500 - 10, ("SinkPebble", "Balloon")), (CK500 - 2, 350, ("SinkPebble", "Thermo")),
               (358, B_HALF - 12, ("SinkPebble", "Balloon")),
               (B_HALF + 6, T(14.4) - 12, ("SinkPebble", "ClockFace")), (T(14.4), T(15.85) - 12, ("SinkPebble", "Puff")),
               (B_NAIL + 14, B_NAIL1, ("FingerNail", "Fig")), (B_FISH + 10, B_REAL, ("Sculpin",)),
               (F_BAIKAL - 20, B_LOOP, ("Baikal",))]
# C28: the camera rides the sinking pebble (follow shot): camfeel measures its moves relative to the pebble
QA_CAM_FOLLOW = [(PEB_IN + 34, PEB_LAND, "SinkPebble")]
# C27: what the narration names is on screen, big and unblocked, while it is said
QA_SHOW = [("two adults standing on every fingernail", T(16.9), T(18.69), ("Fig",), 0.08),
           ("a Baikal sculpin, smaller than your hand", F_NAME, F_END, ("Sculpin",), 0.06),
           ("Lake Baikal, the deepest lake on Earth", F_BAIKAL, T(27.1), ("Baikal",), 0.3)]

PAL.update({"msnow": (0.62, 0.74, 0.84), "hand": (0.93, 0.74, 0.62), "clock": (0.97, 0.95, 0.88), "hline": (0.25, 0.85, 1.0)})


def append_collection(name):
    with bpy.data.libraries.load(os.path.join(ROOT, "library/library.blend"), link=False) as (src, dst):
        dst.collections = [name]
    col = bpy.data.collections[name]
    bpy.context.scene.collection.children.link(col)
    for o in col.all_objects:
        for m in (o.data.materials if o.type == "MESH" else []):
            if m and "toon_color" in m:                 # blockout: flat colour from the toon material's hex
                h = str(m["toon_color"]).lstrip("#")
                m.diffuse_color = (*((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)), 1.0)
    return col


class Scene(v1.Scene):
    # ---- set: the slab is ours, everything else comes from the Modeller's library
    def plateau(self):
        x0, x1, y0, y1, zb = PLAT
        r = POND_R
        outline = [(x0, y0), (-r, 0.0)]
        outline += [(r * math.cos(math.pi - math.pi * k / 16), r * math.sin(math.pi - math.pi * k / 16)) for k in range(1, 16)]
        outline += [(r, 0.0), (x1, y0), (x1, y1), (x0, y1)]
        prism("PlateauGrass", outline, -0.08, 0.0, "grass")
        for name, za, zb_ in STRATA:
            hi, lo = min(za, -0.08), max(zb_, zb)
            if hi - lo > 1e-3:
                prism(f"Plateau_{name}", outline, lo, hi, name)
        for o in bpy.data.objects:
            if o.name.startswith("Plateau"):
                o.location.y = -0.006                       # C2: 6 mm in front of the kit pieces sharing the cut plane
        append_collection("PlateauBase")

    def yard(self):
        box("House", -5.4, -2.6, 5.4, 8.0, -0.05, 2.2, "house")
        mesh_obj("HouseRoof", [(-5.6, 5.2, 2.2), (-2.4, 5.2, 2.2), (-2.4, 8.2, 2.2), (-5.6, 8.2, 2.2), (-4.0, 5.2, 3.4),
                               (-4.0, 8.2, 3.4)], [(0, 1, 4), (3, 5, 2), (0, 4, 5, 3), (1, 2, 5, 4)], "roof")
        for i in range(14):
            x = -6.2 + i * 0.95
            box(f"FencePost{i}", x - 0.05, x + 0.05, 8.65, 8.75, -0.05, 0.9, "fence")
        box("FenceRail", -6.2, 6.2, 8.66, 8.74, 0.55, 0.65, "fence")
        for i, (x, y, h) in enumerate(((4.4, 6.8, 2.6), (5.4, 3.0, 2.0), (-5.6, 2.2, 2.2), (2.2, 7.6, 2.3))):
            cyl(f"Trunk{i}", 0.14, h * 0.55, "trunk", seg=8, center=(x, y), z0=-0.05)
            uv_sphere(f"Crown{i}", h * 0.33, "leaf", center=(x, y, h * 0.75), sz=1.1)
        col = append_collection("KoiSetPolish")
        bpy.data.objects["KoiSetPolish_koi_mortar"].location.y += 0.006   # C2: its cut cap sat on the coping's
        self.lily_src = [o for o in col.all_objects if "lily_pad" in o.name or "lily_flower" in o.name]

        mesh_obj("Waterfall", [(-0.25, 1.85, 0.62), (0.25, 1.85, 0.62), (0.3, 1.55, WATER_Z), (-0.3, 1.55, WATER_Z)],
                 [(0, 1, 2, 3)], "fall")

    def shaft(self):
        append_collection("StrataKit")
        wall, body = bpy.data.objects["StrataKit_shaft_wall"], bpy.data.objects["StrataKit_strata_body"]
        wall.location.y += 0.012                            # C2: behind the coping / mortar cut caps
        wall.location.z -= 0.012                            # C2: its top ring sat on the column body and the grass
        body.location.z -= 0.006
        r, n = POND_R, 24
        zs = [WATER_Z, -0.5, -1.0, -2.5, -5.0, -8.0, -12.0, -18.0, -26.0, -34.0, FLOOR_Z + 0.5]
        for i, (za, zb2) in enumerate(zip(zs, zs[1:])):     # the back half of the water column, tinted by depth
            ri = r - 0.12
            v = [(ri * math.cos(math.pi - math.pi * k / n), ri * math.sin(math.pi - math.pi * k / n), z)
                 for z in (za, zb2) for k in range(n + 1)]
            mesh_obj(f"Water{i}", v, [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)],
                     mat(f"water{i}", lerp_tab(WATER, (za + zb2) / 2)))
        surf = [(0.0, 0.0, WATER_Z)] + [(r * math.cos(math.pi * k / n), r * math.sin(math.pi * k / n), WATER_Z)
                                         for k in range(n + 1)]
        mesh_obj("WaterSurface", surf, [(0, k + 1, k + 2) for k in range(n)], "water")

    def lilies(self):
        src = {o.name.split("lily_")[-1]: o for o in self.lily_src}
        spots = ((0.75, 1.05, "pad_l"), (-0.95, 1.1, "pad_m"), (0.25, 1.4, "pad_s"), (1.05, 0.45, "pad_m"),
                 (-1.15, 0.55, "pad_s"))
        for i, (x, y, kind) in enumerate(spots):
            o = bpy.data.objects.new(f"Lily{i}", src[kind].data)
            bpy.context.scene.collection.objects.link(o)
            ph = 1.7 * i
            bake(o, lambda f, x=x, y=y, ph=ph: Vector((x, y, WATER_Z + 0.006 + 0.01 * math.sin(2 * math.pi * 6 * (f - 1) / (FRAMES - 1) + ph))),
                 1, FRAMES, 4, rot=lambda f, ph=ph: (0.04 * math.sin(2 * math.pi * 4 * (f - 1) / (FRAMES - 1) + ph), 0, ph))
            if i in (0, 2):
                fl = bpy.data.objects.new(f"LilyFlower{i}", src["flower"].data)
                bpy.context.scene.collection.objects.link(fl)
                fl.parent = o
                fl.location = (0.04, 0.02, 0.012)
        for o in self.lily_src:                             # the kit row at y -2 was only a palette
            bpy.data.objects.remove(o)

    # ---- koi: the Modeller's three rigged koi circle the pond (background life)
    def fishes(self):
        from toonreel.swim import animate_fish
        col = append_collection("KoiHeroV2")
        P = 2 * math.pi / (FRAMES - 1)
        for ob in list(bpy.data.collections["KoiHeroV2_ogon"].all_objects):    # two koi fit the half pond
            bpy.data.objects.remove(ob)
        for i, nm in enumerate(("kohaku", "sanke")):
            rig = bpy.data.objects[{"kohaku": "rig_tock"}.get(nm, f"rig_{nm}")]
            for ch in rig.children:
                ch.name = f"PondKoi_{nm}"
            rx, ry, z = (0.56, 0.24, -0.235) if i == 0 else (0.2, 0.07, -0.235)
            laps, ph = (3, 0.0) if i == 0 else (-4, 2.0)

            def path(f, rx=rx, ry=ry, z=z, laps=laps, ph=ph):
                return Vector((rx * math.cos(laps * P * (f - 1) + ph), 0.98 + ry * math.sin(laps * P * (f - 1) + ph), z))
            sc = 0.55
            rig.scale = (sc, sc, sc)
            animate_fish(rig, None, 0.6 * sc, 1, FRAMES, path, lambda f: (sc, sc, sc), lambda f: 1.0, seed=i)
        _ = col

    # ---- the hand: holds the pebble over the pond, opens, drops it; back with another pebble at the end
    def hand(self):
        root = empty("HandRoot")
        palm = box("HandPalm", -0.16, 0.16, -0.05, 0.05, 0.0, 0.3, "hand", root)
        _ = palm
        self.fingers = []
        for k in range(4):
            fk = empty(f"HandKnuckle{k}", (-0.12 + 0.08 * k, 0.0, 0.0))
            fk.parent = root
            box(f"HandFinger{k}", -0.032, 0.032, -0.035, 0.035, -0.26, 0.0, "hand", fk)
            self.fingers.append(fk)
        th = empty("HandThumbJ", (-0.16, 0.0, 0.12))
        th.parent = root
        box("HandThumb", -0.2, 0.0, -0.035, 0.035, -0.035, 0.035, "hand", th)
        hp = uv_sphere("HandPebble", 0.09, "pebble", sz=0.72, sx=1.15)
        hold = Vector((PEB_X, PEB_Y, 0.86))                       # the pebble, cupped under the curled fingers
        up = Vector((PEB_X + 0.05, PEB_Y - 0.06, 1.0))            # palm above it
        away = up + Vector((0.4, -0.2, 2.6))                     # off the top of the frame

        def hpos(f):
            if f <= PEB_DROP + 4:
                return up
            if f <= B_LOOP + 8:
                u = smooth01((f - PEB_DROP - 4) / 22)
                return up.lerp(away, u)
            u = smooth01((f - B_LOOP - 8) / 30)                   # back down with a new pebble on "drop another"
            return away.lerp(up, u)
        bake(root, hpos, 1, FRAMES, 2)
        root.rotation_euler = (math.radians(-8), 0, 0)
        for k, fk in enumerate(self.fingers):                     # curled round the pebble; open to drop it
            curl, open_ = math.radians(-70), math.radians(80)    # open = fingers swing back out of the way
            key(fk, "rotation_euler", 1, (curl, 0, 0))
            key(fk, "rotation_euler", PEB_DROP - 7 + k // 2, (curl, 0, 0))
            key(fk, "rotation_euler", PEB_DROP - 2 + k // 2, (open_, 0, 0))
            key(fk, "rotation_euler", B_LOOP + 8, (open_, 0, 0))
            key(fk, "rotation_euler", B_LOOP + 34, (curl, 0, 0))
            key(fk, "rotation_euler", FRAMES, (curl, 0, 0))
        hp.location = hold
        key(hp, "location", 1, tuple(hold))
        kscale(hp, 1, 1.0, "CONSTANT")
        kscale(hp, PEB_DROP + 1, HIDE, "CONSTANT")               # hand-over to SinkPebble (same spot, same size)
        # the new pebble rides in with the hand (it is in the hand while the hand is off the top of the frame)
        bake(hp, lambda f: hpos(f) + (hold - up), B_LOOP - 4, FRAMES, 2)
        kscale(hp, B_LOOP - 4, HIDE)
        kscale(hp, B_LOOP + 4, 1.0)
        EVENTS.append((PEB_DROP, "plip"))
        EVENTS.append((B_LOOP + 10, "whoosh"))

    # ---- the pebble: the journey. Falls from the hand, plops in, sinks centre frame, lands on "it lands"
    def pebble(self):
        o = uv_sphere("SinkPebble", 0.09, "pebble", sz=0.72, sx=1.15)
        hold = Vector((PEB_X, PEB_Y, 0.86))

        def pos(f):
            if f <= PEB_IN:
                u = max(0.0, (f - PEB_DROP) / (PEB_IN - PEB_DROP))
                return hold.lerp(Vector((PEB_X, PEB_Y, WATER_Z)), u * u)
            return self.peb_pos(f)
        bake(o, pos, PEB_DROP, PEB_LAND, 1, rot=lambda f: (0.02 * max(0, f - PEB_DROP), 0.013 * max(0, f - PEB_DROP), 0.0))
        kscale(o, 1, HIDE, "CONSTANT")
        kscale(o, PEB_DROP, 1.0, "CONSTANT")
        kscale(o, RISE0 + 10, 1.0)
        kscale(o, RISE0 + 18, HIDE)                                # out of sight far below by then
        for j in range(2):
            r = cyl(f"PlopRing{j}", 0.12, 0.02, "splash", seg=20, z0=WATER_Z + 0.012, center=(0, 0))
            r.location = (PEB_X, PEB_Y, 0)
            f0 = PEB_IN + 4 * j
            kscale(r, 1, HIDE)
            kscale(r, f0, HIDE, "LINEAR")
            kscale(r, f0 + 3, (0.4, 0.4, 1), "LINEAR")
            kscale(r, f0 + 18, (2.4, 2.4, 1), "BEZIER")
            kscale(r, f0 + 24, HIDE)
        EVENTS.append((PEB_IN, "splash"))
        for i in range(10):                                        # the landing puff of silt
            a = 2 * math.pi * i / 10
            p = uv_sphere(f"Puff{i}", 0.08, "sediment", seg=8, ring=5, sz=0.7)
            c = Vector((PEB_X, PEB_Y, GZ + 0.03))
            d = Vector((math.cos(a), 0.5 * math.sin(a), 0))
            bake(p, lambda f, c=c, d=d: c + d * (0.12 + 0.4 * smooth01((f - PEB_LAND) / 30)) + Vector((0, 0, 0.18 * smooth01((f - PEB_LAND) / 30))),
                 PEB_LAND, PEB_LAND + 40, 2, scl=lambda f: max(1e-4, min(1.0, (f - PEB_LAND) / 4, (PEB_LAND + 40 - f) / 14)))
            kscale(p, 1, HIDE)
        EVENTS.append((PEB_LAND, "thud"))

    # ---- pressure: a balloon tied to the pebble, squeezed smaller with every metre (half the volume by 10 m)
    def balloon(self):
        root = empty("BalloonRoot")
        bal = uv_sphere("Balloon", 0.13, "balloon", parent=root, center=(0, 0, 0.0), sz=1.15)
        knot = empty("BalloonKnot")
        knot.parent = root
        box("BalloonString", -0.004, 0.004, -0.004, 0.004, -0.2, -0.12, "pebble", root)
        _ = knot
        peb = bpy.data.objects["SinkPebble"]
        scene = bpy.context.scene
        f0, f1 = PEB_IN + 14, PEB_LAND + 30
        P = {}
        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            P[f] = peb.matrix_world.translation.copy()
        bake(root, lambda f: P[f] + Vector((0.2, -0.02, 0.24)), f0, f1, 1,
             scl=lambda f: max(1e-4, min(1.0, (f - f0) / 8)))
        kscale(root, 1, HIDE)
        kscale(root, f1, 1.0)
        kscale(root, f1 + 8, HIDE)                                   # the puff hides it as it settles
        for f, s in ((f0, 1.0), (CK10, 0.79), (CK200, 0.36), (CK500, 0.27), (PEB_LAND, 0.17)):   # r ~ (1/P)^(1/3)
            key(bal, "scale", f, (s, s, s))
        EVENTS.append((CK10 + 4, "pop"))
        # the water squeezing in: two little arrows press on the balloon from both sides each time it gets deeper
        for j, fp in enumerate((T(2.6), T(5.0), T(7.9), T(12.0))):
            for sd in (-1, 1):
                a = empty(f"PressBal{j}{sd}")                 # not parented: it starts moving at fp (C14)
                box(f"PressBalShaft{j}{sd}", 0.0, 0.1, -0.008, 0.008, -0.008, 0.008, "bezel", a)
                mesh_obj(f"PressBalHead{j}{sd}", [(0.0, 0, 0.035), (0.0, 0, -0.035), (-0.05, 0, 0.0)], [(0, 1, 2)], "bezel", a)
                a.rotation_euler = (0, 0, 0 if sd > 0 else math.pi)
                def xs(f, fp=fp):
                    return 0.3 - 0.12 * smooth01((f - fp - 2) / 16)

                bake(a, lambda f, sd=sd, xs=xs: P[f] + Vector((0.2 + sd * xs(f), -0.02, 0.24)), fp, fp + 20, 1,
                     scl=lambda f, fp=fp: max(1e-4, min(1.0, (f - fp) / 4, (fp + 20 - f) / 4)))
                kscale(a, 1, HIDE)
            EVENTS.append((fp + 4, "plip"))
        LABELS.append(("2× PRESSURE", ("BalloonRoot", (0.0, 0.0, 0.22)), CK10 + 6, CK200 - 8))

    # ---- checkpoints: a bright depth line draws across the shaft as the pebble passes each mark (the GOAL bar's
    # ticks, in the world); 1,000 m gets one too, labelled, so the long dark stretch keeps moving (C14)
    def checkpoints(self):
        for k, (m, f) in enumerate(((10, CK10), (200, CK200), (500, CK500), (1000, None))):
            z = self.model_z(m)
            if f is None:
                f = next(g for g in range(DIVE0, DIVE1) if self.dive_state(g)[1].z <= z)
                LABELS.append(("1,000 M", ("Check3", (0.0, 0.0, 0.18)), f + 2, f + 40))
                EVENTS.append((f, "plip"))
            root = empty(f"Check{k}", (PEB_X, 0.12, z))
            n = 8
            for i in range(n):
                a0, a1 = math.pi - math.pi * i / n, math.pi - math.pi * (i + 1) / n
                r = POND_R - 0.2
                pa = Vector((r * math.cos(a0) - PEB_X, r * math.sin(a0) - 0.12, 0))
                pb = Vector((r * math.cos(a1) - PEB_X, r * math.sin(a1) - 0.12, 0))
                d = pb - pa
                o = box(f"Check{k}Seg{i}", 0, d.length, -0.015, 0.015, -0.015, 0.015, "seamlit", root)
                o.location = pa
                o.rotation_euler = (0, 0, math.atan2(d.y, d.x))
                fs = f - 6 + i
                key(o, "scale", 1, HIDE)
                key(o, "scale", fs, HIDE)
                key(o, "scale", fs + 3, (1, 1, 1), "LINEAR")
                key(o, "scale", f + 50, (1, 1, 1))
                key(o, "scale", f + 58, HIDE)

    # ---- light: sunbeams + caustics, gone by 200 m
    def light(self):
        z200 = self.model_z(200)
        for i in range(6):
            x = -1.1 + 0.44 * i
            o = mesh_obj(f"RayBeam{i}", [(-0.06, 0, 0), (0.06, 0, 0), (0.02, 0, -1), (-0.02, 0, -1)], [(0, 1, 2, 3)], "ray")
            o.location = (x * 0.8, 0.5 + 0.12 * (i % 3), WATER_Z - 0.02)
            o.rotation_euler = (0, math.radians(-3 + 1.2 * i), 0)
            L0 = -z200 * (0.85 + 0.03 * i)
            key(o, "scale", 1, (1, 1, L0))
            key(o, "scale", CK200 - 50, (1, 1, L0))
            key(o, "scale", CK200 + 6, (0.6, 1, L0 * 0.15))
            key(o, "scale", CK200 + 14, HIDE)
            key(o, "scale", RISE0, HIDE)
            key(o, "scale", RISE0 + 50, (1, 1, L0))
        LABELS.append(("SUNLIGHT GONE", ("SinkPebble", (0.0, 0.0, 0.3)), CK200 + 10, CK500 - 10))

    # ---- "just under four degrees, all year": a big thermometer beside the pebble, its column locks
    def thermo(self):
        root = empty("ThermoRoot")
        box("ThermoTube", -0.06, 0.06, -0.03, 0.03, 0.0, 1.0, "glass", root)
        uv_sphere("ThermoBulb", 0.11, "red", parent=root, center=(0, 0, -0.04))
        col = box("ThermoCol", -0.035, 0.035, -0.04, 0.04, 0.0, 0.92, "red", root)
        f0, f1 = CK500 - 26, B_HALF - 4
        tl = CK500 + 34
        peb = bpy.data.objects["SinkPebble"]
        scene = bpy.context.scene
        P = {}
        for f in range(f0, f1 + 2):
            scene.frame_set(f)
            P[f] = peb.matrix_world.translation.copy()
        pos = lambda f: P[f] + Vector((-0.36, -0.05, -0.4))                      # noqa: E731
        bake(root, pos, f0, f1, 2, scl=lambda f: max(1e-4, min(1.0, (f - f0) / 8, (f1 - f) / 8)))
        kscale(root, 1, HIDE)
        key(col, "scale", f0, (1, 1, 0.85))
        key(col, "scale", CK500 + 6, (1, 1, 0.85))
        key(col, "scale", tl, (1, 1, 0.3))
        key(col, "scale", f1, (1, 1, 0.3))
        lock = box("ThermoLock", -0.17, 0.17, -0.05, -0.04, 0.26, 0.31, "chip")
        bake(lock, pos, tl, f1, 2, scl=lambda f: max(1e-4, min(1.0, (f - tl) / 6, (f1 - f) / 8)))
        kscale(lock, 1, HIDE)
        kscale(lock, tl - 1, HIDE)
        EVENTS.append((tl + 3, "chime"))
        LABELS.append(("JUST UNDER 4°C · ALL YEAR", ("ThermoRoot", (0.0, 0.0, 1.15)), tl + 2, B_HALF - 8))

    # ---- "half an hour later": a little clock face beside the pebble, its hand spins round half an hour
    def clock(self):
        root = empty("ClockRoot")
        face = cyl("ClockFace", 0.2, 0.02, "clock", seg=24, parent=root)
        face.rotation_euler = (math.radians(90), 0, 0)
        hand = empty("ClockHandJ")
        hand.parent = root
        box("ClockHand", -0.012, 0.012, -0.03, -0.024, 0.0, 0.16, "seam", hand)
        f0, f1 = B_HALF - 6, PEB_LAND + 26
        peb = bpy.data.objects["SinkPebble"]
        scene = bpy.context.scene
        P = {}
        for f in range(f0, f1 + 2):
            scene.frame_set(min(f, PEB_LAND))
            P[f] = peb.matrix_world.translation.copy()
        bake(root, lambda f: P[f] + Vector((0.34, -0.08, 0.2)), f0, f1, 2,
             scl=lambda f: max(1e-4, min(1.0, (f - f0) / 6, (f1 - f) / 8)))
        kscale(root, 1, HIDE)
        key(hand, "rotation_euler", B_HALF, (0, 0, 0))
        key(hand, "rotation_euler", PEB_LAND - 2, (0, math.radians(180), 0))      # half an hour = half a turn
        EVENTS.append((B_HALF + 4, "plip"))
        LABELS.append(("~30 MIN", ("ClockRoot", (0.0, 0.0, 0.26)), B_HALF + 4, PEB_LAND + 20))

    # ---- the fingertip and the two adults on its nail
    def fingertip(self):
        ax = Vector((0.45, -1.0, 0.0)).normalized()              # the finger reaches in from the front right
        tip = Vector((NAIL.x, NAIL.y, GZ + 0.2)) - ax * 0.05
        root = empty("FingerRoot")
        yaw = math.atan2(ax.y, ax.x)
        uv_sphere("FingerTip", 0.2, "skin", parent=root, center=(0.75, 0, 0), sx=4.0, sy=1.0, sz=0.95)
        uv_sphere("FingerNail", 0.15, "nail", parent=root, center=(0.2, 0, 0.17), sx=1.15, sz=0.18)
        out_ = tip + ax * 1.6
        f_in0, f_in1, f_out0, f_out1 = B_NAIL - 12, B_NAIL + 8, B_FISH - 22, B_FISH - 2


        def pos(f):
            if f <= f_in1:
                return out_.lerp(tip, smooth01((f - f_in0) / (f_in1 - f_in0)))
            return tip.lerp(out_, smooth01((f - f_out0) / (f_out1 - f_out0)))
        root.rotation_euler = (0, 0, yaw)
        bake(root, pos, f_in0, f_out1, 2)
        kscale(root, 1, HIDE, "CONSTANT")
        kscale(root, f_in0, 1.0, "CONSTANT")                 # off frame here
        kscale(root, f_out1, HIDE, "CONSTANT")
        EVENTS.append((f_in0 + 2, "whoosh"))
        nail_top = tip + Vector((0, 0, 0.21)) + ax * 0.2
        self.figures = []
        for k, (shirt, dx) in enumerate((("shirt", -0.08), ("shirt2", 0.08))):
            rig = self.person(f"Fig{k}", 0.25, shirt)
            r = rig["root"]
            side = Vector((-ax.y, ax.x, 0))
            spot = nail_top + side * dx
            r.rotation_euler = (0, 0, math.atan2(-ax.y, -ax.x) + math.pi / 2 * 0)
            fland = B_NAIL + 18 + 10 * k
            bake(r, lambda f, spot=spot, fland=fland: spot + Vector((0, 0, 2.4 * (1 - smooth01((f - fland + 12) / 12)) ** 2)),
                 fland - 12, fland, 1)
            key(r, "location", f_out0, tuple(spot))
            bake(r, lambda f, spot=spot: spot + (pos(f) - tip), f_out0, f_out1, 2)
            kscale(r, 1, HIDE)
            kscale(r, fland - 12, HIDE, "CONSTANT")
            kscale(r, fland - 11, 1.0)
            kscale(r, f_out1 - 6, 1.0)
            kscale(r, f_out1, HIDE)
            self.pose(rig, fland - 12, "stand")
            self.pose(rig, fland, "stand")
            for f in range(fland + 4, f_out0, 10):                # buckle under the weight, wobbling
                self.pose(rig, f, "brace_top" if k else "brace", wob=1 if (f // 10) % 2 else -1)
            EVENTS.append((fland, "thud" if k == 0 else "pop"))
            self.figures.append(rig)
        for k in range(3):                                        # the weight of a mile of water presses down
            arr = empty(f"PressArrow{k}")
            box(f"PressShaft{k}", -0.015, 0.015, -0.015, 0.015, 0.06, 0.2, "bezel", arr)
            mesh_obj(f"PressHead{k}", [(-0.05, 0, 0.06), (0.05, 0, 0.06), (0, 0, 0.0)], [(0, 1, 2)], "bezel", arr)
            fa = B_NAIL + 36 + 8 * k
            base = nail_top + Vector((-0.16 + 0.16 * k, -0.06, 0.4))
            for ff in range(1, FRAMES + 1, 3):
                sc = 1e-4 if ff < fa or ff > f_out0 else min(1.0, (ff - fa) / 4, (f_out0 - ff) / 4)
                ph = ((ff - fa) % 24) / 24 if ff >= fa else 0.0
                key(arr, "location", ff, tuple(base - Vector((0, 0, 0.1 * ph))), "LINEAR")
                key(arr, "scale", ff, (sc, sc, sc), "LINEAR")
        LABELS.append(("157× AIR PRESSURE", ("FingerNail", (0.0, 0.0, 0.62)), B_NAIL + 40, B_FISH - 10))

    POSES = dict(v1.Scene.POSES, stand={"pel_z": 0.5})

    # ---- the payoff: the sculpin turns to look at the pebble, scoots closer, looks at us
    def sculpin(self):
        s = empty("SculpinRoot", tuple(SCULPIN))
        uv_sphere("SculpinHead", 0.11, "sculpin", parent=s, center=(0.1, 0, 0.075), sx=1.25, sz=0.68)
        uv_sphere("SculpinBody", 0.085, "sculpin", parent=s, center=(-0.1, 0, 0.065), sx=1.9, sz=0.62)
        box("SculpinTail", -0.34, -0.24, -0.006, 0.006, 0.02, 0.12, "sculpin", s)
        for sd in (-1, 1):
            box(f"SculpinFin{sd}", -0.02, 0.1, sd * 0.07, sd * 0.24, 0.02, 0.035, "sculpin", s)
            uv_sphere(f"SculpinEye{sd}", 0.022, "koiw", parent=s, center=(0.17, sd * 0.06, 0.13))
        yaw0, yaw1, yaw2 = 0.0, math.radians(200), math.radians(270)   # away / to the pebble / to us
        f_turn, f_hop = B_FISH + 2, B_FISH + 22
        p0, p1 = SCULPIN, SCULPIN + Vector((-0.16, -0.08, 0.0))
        key(s, "rotation_euler", 1, (0, 0, yaw0))
        key(s, "rotation_euler", f_turn, (0, 0, yaw0))
        key(s, "rotation_euler", f_turn + 10, (0, 0, yaw1))
        key(s, "rotation_euler", F_HAND - 14, (0, 0, yaw1))
        key(s, "rotation_euler", F_HAND - 4, (0, 0, yaw2))          # ...and looks at us
        key(s, "rotation_euler", B_REAL + 40, (0, 0, yaw2))
        key(s, "rotation_euler", FRAMES - 20, (0, 0, yaw0))
        key(s, "location", 1, tuple(p0))
        key(s, "location", f_hop, tuple(p0))
        key(s, "location", f_hop + 5, tuple((p0 + p1) / 2 + Vector((0, 0, 0.07))))
        key(s, "location", f_hop + 10, tuple(p1))
        key(s, "location", F_END - 6, tuple(p1))                   # a happy little hop beside the hand
        key(s, "location", F_END - 1, tuple(p1 + Vector((0.03, 0, 0.06))))
        key(s, "location", F_END + 4, tuple(p1))
        key(s, "location", FRAMES - 40, tuple(p1))
        key(s, "location", FRAMES, tuple(p0))                        # back home far below (loop)
        EVENTS.append((f_turn, "plip"))
        EVENTS.append((f_hop + 10, "plip"))
        LABELS.append(("BAIKAL SCULPIN", ("SculpinRoot", (0.0, 0.0, 0.24)), F_NAME, B_REAL + 4))
        # hand outline for scale (a real hand ~18 cm against a ~13 cm sculpin): drawn on behind it
        hl = empty("HandLine", tuple(p1 + Vector((0.05, 0.22, 0.0))))
        L = 0.42
        segs = [((-0.12, 0), (-0.12, 0.2)), ((0.12, 0), (0.12, 0.2)), ((-0.12, 0), (0.12, 0))]
        for k in range(4):
            x = -0.105 + 0.07 * k
            h = 0.2 + (0.16, 0.2, 0.18, 0.13)[k]
            segs += [((x - 0.03, 0.2), (x - 0.03, h)), ((x + 0.03, 0.2), (x + 0.03, h)), ((x - 0.03, h), (x + 0.03, h))]
        segs += [((-0.12, 0.14), (-0.22, 0.26)), ((-0.12, 0.08), (-0.2, 0.2)), ((-0.22, 0.26), (-0.2, 0.2))]
        for i, ((xa, za), (xb, zb)) in enumerate(segs):
            d = Vector((xb - xa, 0, zb - za)) * (L / 0.4)
            o = box(f"HandLine{i}", 0, d.length, -0.006, 0.006, -0.008, 0.008, "hline", hl)
            o.location = (xa * L / 0.4, 0, za * L / 0.4)
            o.rotation_euler = (0, -math.atan2(d.z, d.x), 0)
            o["qa_ghost"] = True
            fs = F_HAND - 6 + int(12 * i / len(segs))
            key(o, "scale", 1, HIDE)
            key(o, "scale", fs, HIDE)
            key(o, "scale", fs + 3, (1, 1, 1), "LINEAR")
            key(o, "scale", B_REAL + 12, (1, 1, 1))
            key(o, "scale", B_REAL + 18, HIDE)
        EVENTS.append((F_HAND - 6, "pop"))
        LABELS.append(("YOUR HAND", ("HandLine", (0.0, 0.0, 0.5)), F_HAND, B_REAL + 8))

    # ---- the twist: Baikal's real depth profile draws on beside the shaft (deeper than our mile)
    def baikal(self):
        zb = FLOOR_Z - 1.3
        prof = [(0, 0.0), (0.6, -6.0), (1.4, -16.0), (2.0, -28.0), (2.6, -36.0), (3.3, zb), (4.0, zb + 0.4),
                (4.8, -33.0), (5.6, -22.0), (6.4, -9.0), (7.0, 0.0)]
        pts = []
        for (xa, za), (xb, zb_) in zip(prof, prof[1:]):
            for k in range(6):
                u = k / 6
                pts.append((xa + (xb - xa) * u, za + (zb_ - za) * u))
        pts.append(prof[-1])
        root = empty("BaikalRoot", (COL[1] + 1.4, -0.05, 0.0))
        f0 = B_REAL + 14
        n = len(pts) - 1
        for i, ((xa, za), (xb, zb_)) in enumerate(zip(pts, pts[1:])):
            d = Vector((xb - xa, 0, zb_ - za))
            o = box(f"Baikal{i}", 0, d.length, -0.05, 0.05, -0.16, 0.16, "baikal", root)
            o.location = (xa, 0, za)
            o.rotation_euler = (0, -math.atan2(d.z, d.x), 0)
            fs = f0 + int(34 * i / n)
            key(o, "scale", 1, HIDE)
            key(o, "scale", fs, HIDE)
            key(o, "scale", fs + 3, (1, 1, 1), "LINEAR")
            key(o, "scale", RISE0 + 50, (1, 1, 1))
            key(o, "scale", RISE0 + 56 + i // 8, HIDE)
        L = COL[1] + 1.4 + 3.3 - POND_R
        for k in range(12):                                         # a dashed line: Baikal's floor is below ours
            dsh = box(f"BaikalLevel{k}", 0, L / 12 * 0.6, -0.05, 0.05, -0.08, 0.08, "baikal")
            dsh.location = (POND_R + L * k / 12, -0.1, FLOOR_Z)
            fs = f0 + 40 + k
            key(dsh, "scale", 1, HIDE)
            key(dsh, "scale", fs, HIDE)
            key(dsh, "scale", fs + 3, (1, 1, 1), "LINEAR")
            key(dsh, "scale", RISE0 + 40, (1, 1, 1))
            key(dsh, "scale", RISE0 + 44, HIDE, "LINEAR")
        EVENTS.append((f0, "pop"))
        EVENTS.append((F_DEEP, "chime"))
        LABELS.append(("LAKE BAIKAL · 1,642 M", ("BaikalRoot", (3.6, 0.0, zb - 1.6)), F_BAIKAL, RISE0 + 30))
        LABELS.append(("DEEPEST LAKE ON EARTH", ("BaikalRoot", (3.5, 0.0, 2.5)), F_DEEP, RISE0 + 40))

    # ---- depth: real metres along the dive, so each checkpoint lands on its word
    def depth_map(self):
        zt = {f: self.dive_state(f)[1].z for f in range(DIVE0, DIVE1 + 1)}
        v1.DEPTH_MAP = [(WATER_Z, 0.0), (zt[CK10], 10.0), (zt[CK200], 200.0), (zt[CK500], 500.0), (FL, 1609.0)]

    # ---- marine snow: tiny pale flecks hanging in the deep water (real: sinking bits of dead plankton). They stay
    # put while the camera rides the pebble down, so the descent reads as fast (C28); small and dim (C26)
    def marine_snow(self):
        rs = __import__("random").Random(27)
        verts, faces = [], []
        oct_ = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
        tris = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
        z0, z1 = WATER_Z - 0.5, FL + 0.3
        n = int((z0 - z1) * 14)
        for _ in range(n):
            a, r = rs.uniform(0.1, math.pi - 0.1), (POND_R - 0.25) * math.sqrt(rs.random())
            c = Vector((r * math.cos(a), max(0.06, r * math.sin(a)), rs.uniform(z1, z0)))
            sz = 0.006 + 0.014 * rs.random() ** 3
            k = len(verts)
            sx, sy = rs.uniform(0.6, 1.4), rs.uniform(0.6, 1.4)
            verts += [c + Vector((v[0] * sz * sx, v[1] * sz * sy, v[2] * sz)) for v in oct_]
            faces += [tuple(k + i for i in t) for t in tris]
        o = mesh_obj("MarineSnow", verts, faces, "msnow")
        o["qa_ghost"] = True                                         # specks: QA rays pass through

    # ---- the pebble's path: plops in fast, slows to a steady sink (the walls stream past), soft landing
    def peb_pos(self, f):
        hold = Vector((PEB_X, PEB_Y, 0.86))
        if f <= PEB_IN:
            u = max(0.0, (f - PEB_DROP) / (PEB_IN - PEB_DROP))
            return hold.lerp(Vector((PEB_X, PEB_Y, WATER_Z)), u * u)
        if not hasattr(self, "_pebz"):
            v = [(1.0 + 1.6 * math.exp(-(g - PEB_IN) / 5.0)) * smooth01((PEB_LAND - g) / 18.0)
                 for g in range(PEB_IN, PEB_LAND + 1)]
            c, z = 0.0, [0.0]
            for x in v[:-1]:
                c += x
                z.append(c)
            self._pebz = [WATER_Z - (WATER_Z - FL) * x / c for x in z]
        return Vector((PEB_X, PEB_Y, self._pebz[min(f, PEB_LAND) - PEB_IN]))

    def dive_state(self, f):
        """the pebble (the dive's subject) at frame f: checkpoints, depth chips and the GOAL bar read it"""
        return None, self.peb_pos(f), None

    # ---- camera (C28, from the owner's reference shorts): the subject big and centred, a new framing on every
    # phrase. Each re-frame is ONE eased move (~20 frames, dolly + orbit + lens together, C16) that carries the
    # camera from one subject to the next (the pebble hands the camera to the balloon, the thermometer, the clock,
    # the fingertip, the sculpin). Between re-frames the camera never stops: it keeps drifting the way the last
    # move went (slow orbit + push-in), while riding the sinking pebble so the strata stream past.
    # A framing: (anchor, target offset, azimuth deg (0 = from the front, +x = to the right), elevation deg,
    # distance, lens, drift deg/s, push-in per s)
    def framings(self):
        P, W, S = "peb", None, "SculpinRoot"
        nail = NAIL + Vector((0, 0, 0.14))
        bk = Vector((2.7, 0.0, -20.5))           # on the column face, so Baikal sits right of centre
        return [
            (HOOK1, 0, (W, Vector((PEB_X, PEB_Y, 0.3)), 18, 26, 2.7, 30, -6, 0.05)),        # pond + hand (hook lands)
            (PEB_IN + 10, 22, (P, Vector((0.04, 0, 0.1)), -22, 14, 0.78, 24, -6, 0.04)),          # follow it under: "a mile down"
            (78, 20, (P, Vector((0.06, 0, 0.16)), 14, -16, 0.72, 22, 6, 0.04)),            # low, looking up as it sinks
            (CK10 - 14, 20, (P, Vector((0.02, 0, 0.0)), -6, 24, 0.95, 24, -6, 0.04)),      # "Ten meters": crossing the line
            (138, 18, (P, Vector((0.16, -0.02, 0.2)), 18, 6, 0.66, 24, 6, 0.05)),          # balloon squeezed: pressure x2
            (CK200 - 16, 22, (P, Vector((0.0, 0, 0.3)), -16, -26, 1.1, 22, -2, 0.04)),     # "Two hundred": look up, light going
            (228, 18, (P, Vector((0.14, -0.02, 0.16)), 20, 10, 0.66, 24, 6, 0.05)),        # "sunlight is gone": balloon close
            (CK500 - 18, 22, (P, Vector((-0.2, -0.03, 0.08)), -26, 6, 1.25, 26, -6, 0.04)),  # "Five hundred": thermometer
            (CK500 + 22, 18, (P, Vector((-0.34, -0.05, -0.08)), -14, 2, 0.8, 26, 6, 0.05)),  # "four degrees": column locks
            (352, 20, (P, Vector((0.12, -0.02, 0.14)), 16, 14, 0.66, 24, 6, 0.05)),        # "all year": balloon, smaller
            (B_HALF - 14, 22, (P, Vector((0.2, -0.05, 0.12)), 24, 8, 0.92, 26, 0, 0.04)),   # "Half an hour later": clock
            (PEB_LAND - 18, 20, (P, Vector((0.02, 0, 0.1)), -8, 14, 0.9, 24, -6, 0.05)),   # "it lands": low on the silt
            (B_NAIL - 8, 24, (W, nail, 16, 22, 1.45, 28, 6, 0.04)),                       # "Down here": the fingertip
            (T(16.3), 20, (W, nail + Vector((0, 0, 0.02)), 4, 16, 1.02, 28, -6, 0.05)),  # "two adults standing"
            (T(17.2), 20, (W, nail + Vector((0, 0.02, 0.0)), -12, 28, 0.96, 28, -6, 0.05)),  # "every fingernail"
            (B_FISH - 14, 24, (S, Vector((-0.06, -0.04, 0.07)), -12, 30, 1.5, 36, 4, 0.04)),  # "something turns to look"
            (F_NAME - 10, 20, (S, Vector((-0.04, -0.04, 0.07)), 6, 12, 1.35, 40, 6, 0.05)),  # "a Baikal sculpin": hero
            (F_HAND - 16, 20, (S, Vector((-0.1, 0.06, 0.15)), -8, 24, 1.6, 38, -6, 0.04)),  # "smaller than your hand"
            (B_REAL - 8, 40, (W, bk, -14, 22, 44.0, 26, -2, 0.01)),                          # "It's real": pull out to Baikal
            (F_DEEP - 14, 20, (W, bk + Vector((0.2, 0, -4.0)), -18, 18, 36.0, 26, -1, 0.01)),  # "deepest lake on Earth"
        ]

    def _resolve(self, fr, f, t0):
        anchor, off, az, el, d, lens, daz, push = fr
        if d < 10:                                        # re-frames travel more than they turn (C28 ease)
            az, el = 0.2 * az, 12.0 + 0.25 * (el - 12.0)
        if anchor == "peb":
            base = self.peb_pos(f)
        elif anchor:
            base = self._track(anchor)[f]
        else:
            base = Vector((0, 0, 0))
        # after a move lands the camera coasts on in the same direction and slows to a near-stop (an exponential
        # tail, tau 0.9 s), so every move reads as: speed up, travel, slow down, settle (owner: not linear)
        t = max(0.0, (f - t0) / FPS)
        k = 0.8 * 0.9 * (1.0 - math.exp(-t / 0.9))
        return [base + off, math.radians(az + daz * k), math.radians(el), math.log(d) - push * k, math.log(lens)]

    def _track(self, name):
        """an object's world position every frame (the camera's anchor when it follows that object)"""
        self.__dict__.setdefault("_tracks", {})
        if name not in self._tracks:
            scene, ob = bpy.context.scene, bpy.data.objects[name]
            tr = {}
            for f in range(HOOK1, RISE0 + 1):
                scene.frame_set(f)
                tr[f] = ob.matrix_world.translation.copy()
            # the camera follows lazily (Gaussian, 8 frames): a hop or a scoot moves the subject in the frame, it
            # doesn't shake the camera
            sig, R = 8.0, 24
            sm = {}
            for f in tr:
                acc, tw = Vector((0, 0, 0)), 0.0
                for k in range(-R, R + 1):
                    wk = math.exp(-0.5 * (k / sig) ** 2)
                    acc += tr[min(RISE0, max(HOOK1, f + k))] * wk
                    tw += wk
                sm[f] = acc / tw
            self._tracks[name] = sm
        return self._tracks[name]

    def _camtab(self):
        if hasattr(self, "_cam"):
            return self._cam
        F0 = self.framings()
        # Snappy and smooth (owner, blockout v6: "more easing, smooth and snappy"): each re-frame is one ease of an
        # ease (a slow start, a quick rush, a long soft landing) over ~18-24 frames. It travels (target shift, dolly,
        # crane) more than it turns: the orbit swings are kept small, so the rush stays under camfeel's 0.6 deg/f2
        # turn acceleration without stretching the move out.
        def aim(az, el):
            a_, e_ = math.radians(az), math.radians(el)
            return Vector((math.sin(a_) * math.cos(e_), -math.cos(a_) * math.cos(e_), math.sin(e_)))
        F = [(F0[0][0], 0, 0, 0, F0[0][2])]
        for (t0, n, fr), (_, _, pv) in zip(F0[1:], F0):
            ra, rb = self._resolve(pv, t0, F[-1][0]), self._resolve(fr, t0, t0)   # where the last coast got to
            deg = math.degrees(aim(math.degrees(ra[1]), math.degrees(ra[2])).angle(aim(math.degrees(rb[1]), math.degrees(rb[2]))))
            ntr = max(n, 18)
            ts = t0
            if len(F) > 1:                                # never start before the last travel has landed
                ts = max(ts, F[-1][0] + F[-1][1] - 2)
            ntr = max(ntr, math.ceil(8.4 * math.sqrt(deg)))      # turn acceleration under 0.6 deg/f2
            F.append((ts, ntr, ts, ntr, fr))
        self._moves = [(m[0], m[1]) for m in F[1:]]
        rows = {}
        for f in range(HOOK1, RISE0 + 1):
            st = None
            for ts, ntr, to, nor, fr in F:
                if f < min(ts, to) and st is not None:
                    break
                cur = self._resolve(fr, f, ts)
                if st is None or ntr == 0:
                    st = cur
                    continue
                u = ease(f - ts, ntr)
                w = smooth01((f - to) / nor)                      # the lens eases gently (no snap zoom, C15)
                st = [st[0].lerp(cur[0], u), st[1] + (cur[1] - st[1]) * u, st[2] + (cur[2] - st[2]) * u,
                      st[3] + (cur[3] - st[3]) * u, st[4] + (cur[4] - st[4]) * w]
            rows[f] = st
        # light Gaussian pass (C16) so no move starts or stops hard; the hook and the rise stay exact
        sig, R = 1.2, 4
        w = [math.exp(-0.5 * (k / sig) ** 2) for k in range(-R, R + 1)]
        sm = {}
        for f in range(HOOK1, RISE0 + 1):
            acc, tw = [Vector((0, 0, 0)), 0.0, 0.0, 0.0, 0.0], 0.0
            for k, wk in zip(range(-R, R + 1), w):
                g = min(RISE0, max(HOOK1, f + k))
                r = rows[g]
                acc[0] = acc[0] + r[0] * wk
                for j in range(1, 5):
                    acc[j] += r[j] * wk
                tw += wk
            sm[f] = [acc[0] / tw] + [x / tw for x in acc[1:]]
        sm[HOOK1], sm[RISE0] = rows[HOOK1], rows[RISE0]
        for f in list(sm):                                    # ease into the exact ends (frame 1 / last frame match)
            for e, g in ((HOOK1, f - HOOK1), (RISE0, RISE0 - f)):
                if 0 < g < R:
                    u = smooth01(g / R)
                    sm[f] = [rows[f][0].lerp(sm[f][0], u)] + [a + (b - a) * u for a, b in zip(rows[f][1:], sm[f][1:])]
        self._cam = {f: self._pose(r) for f, r in sm.items()}
        # dutch roll (owner, after blockout v4): the camera banks into each re-frame, like the reference shorts.
        # Roll follows the camera's sideways speed as seen from its subject (lean into the slide or the swing),
        # eased, capped at 6 deg, and is back to level by the time the move settles; none in the hook and the rise.
        ROLL_K, ROLL_MAX = 1.6, 6.0
        raw = {}
        for f in sm:
            fa, fb = max(HOOK1, f - 1), min(RISE0, f + 1)
            (pa, ta, _), (pb, tb, _) = self._cam[fa], self._cam[fb]
            fwd = (tb - pb).normalized()
            right = Vector((fwd.y, -fwd.x, 0.0)).normalized() if abs(fwd.z) < 0.99 else Vector((1, 0, 0))
            side = ((pb - pa) - (tb - ta) * 0.0).dot(right) / max(1, fb - fa)
            sub = (tb - pb).length
            v = math.degrees(side / sub) - math.degrees(((tb - ta)).dot(right) / max(1, fb - fa) / sub)
            v += math.degrees(sm[fb][1] - sm[fa][1]) / max(1, fb - fa)
            raw[f] = max(-ROLL_MAX, min(ROLL_MAX, -ROLL_K * v))
        self._roll = {}
        for f in sm:
            acc = tw = 0.0
            for k in range(-9, 10):
                wk = math.exp(-0.5 * (k / 3.0) ** 2)
                acc += raw[min(RISE0, max(HOOK1, f + k))] * wk
                tw += wk
            edge = smooth01(min(f - HOOK1, RISE0 - f) / 12.0)
            self._roll[f] = acc / tw * edge
        return self._cam

    @staticmethod
    def _pose(r):
        tgt, az, el, ld, ll = r
        d = math.exp(ld)
        pos = tgt + d * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        return pos, tgt, math.exp(ll)

    def cam_state(self, f):
        tab = self._camtab()
        if f <= HOOK1:
            return self.spiral(self.full(), tab[HOOK1], (f - 1) / (HOOK1 - 1))
        if f <= RISE0:
            return tab[f]
        return self.spiral(tab[RISE0], self.full(), (f - RISE0) / (FRAMES - RISE0))

    def camera(self):
        super().camera()
        cam = self.cam
        self._camtab()
        prev = None
        for f in range(1, FRAMES + 1):                    # re-key the aim with the dutch roll about the view axis
            pos, tgt, _ = self.cam_state(f)
            q = (tgt - pos).to_track_quat("-Z", "Y")
            r = math.radians(self._roll.get(f, 0.0))
            q = q @ Quaternion((0, 0, 1), r)
            rot = q.to_euler("XYZ", prev) if prev is not None else q.to_euler("XYZ")
            prev = rot
            key(cam, "rotation_euler", f, tuple(rot), "LINEAR")
        EVENTS[:] = [e for e in EVENTS if e != (v1.DIVE0, "whoosh")]
        EVENTS.append((DIVE0, "whoosh"))
        EVENTS.append((B_REAL + 2, "whoosh"))
        EVENTS.append((RISE0, "whoosh"))

    def build(self):
        v1.EVENTS, v1.LABELS = EVENTS, LABELS            # the parent's helpers append to these
        v1.FRAMES = FRAMES
        self.world()
        self.plateau()
        self.yard()
        self.shaft()
        self.depth_map()
        self.lilies()
        self.fishes()
        self.hand()
        self.pebble()
        self.balloon()
        self.light()
        self.checkpoints()
        self.thermo()
        self.clock()
        self.bubbles()
        self.marine_snow()
        self.fingertip()
        self.sculpin()
        self.baikal()
        self.camera()

    # GOAL bar: the pebble's progress to the bottom (square-root scale so the shallow checkpoints read)
    def goalbar(self):
        fill = {}
        for f in range(1, FRAMES + 1):
            if f < PEB_IN:
                u = 0.0
            elif f <= PEB_LAND:
                m = self.metres(self.peb_pos(f).z)
                u = math.sqrt(max(0.0, m) / 1609.0)
            elif f <= B_LOOP + 12:
                u = 1.0
            else:
                u = 1.0 - smooth01((f - B_LOOP - 12) / 24)       # resets for the next pebble
            fill[str(f)] = round(u, 4)
        ticks = [[round(math.sqrt(m / 1609.0), 4), t] for m, t in ((10, "10 M"), (200, "200 M"), (500, "500 M"))]
        return {"f0": 1, "f1": FRAMES, "fill": fill, "ticks": ticks, "goal": "1,609 M", "title": "GOAL"}

    @staticmethod
    def metres(z):
        for (za, ma), (zb, mb) in zip(v1.DEPTH_MAP, v1.DEPTH_MAP[1:]):
            if zb <= z <= za:
                return ma + (mb - ma) * (z - za) / (zb - za)
        return 0.0 if z > v1.DEPTH_MAP[0][0] else 1609.0

    def chips(self):
        out = []
        for f in range(1, FRAMES + 1):
            if f < DIVE0 + 6 or f > PEB_LAND + 60:
                continue
            m = 1609 if f >= PEB_LAND else self.metres(self.peb_pos(f).z)
            m = int(round(m / (1 if m < 20 else 10))) * (1 if m < 20 else 10)
            out.append([f, f, f"−{m:,} m" if m else "0 m", DIVE0 + 6])
        return out


def export_meta(path, s):
    scene = bpy.context.scene
    cam = s.cam
    labels = []
    for text, anchor, f0, f1 in LABELS:
        pts = {}
        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            if isinstance(anchor[0], str):
                ob = bpy.data.objects[anchor[0]]
                w = ob.matrix_world.translation + Vector(anchor[1])
            else:
                w = Vector(anchor)
            v = world_to_camera_view(scene, cam, w)
            pts[f] = [round(v.x, 4), round(1 - v.y, 4)]
        labels.append({"text": text, "f0": f0, "f1": f1, "pos": pts})
    meta = {
        "fps": FPS, "frames": FRAMES, "voff": VOFF,
        "events": [{"frame": f, "kind": k} for f, k in sorted(EVENTS)],
        "labels": labels, "chips": s.chips(), "goalbar": s.goalbar(),
        "grade": {"contrast": 1.0, "saturation": 1.0, "vignette": 0.0, "grain": 0.0},
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(meta, fh, indent=0)
    print("wrote", path)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/pond27/block50_v3")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--scale", type=int, default=50)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--blend", default=None)
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, fps=FPS)
    scene.render.resolution_percentage = a.scale
    scene.frame_start, scene.frame_end = 1, FRAMES
    s = Scene()
    s.build()
    print(f"frames: {FRAMES}  objects: {len(bpy.data.objects)}  depth map: {v1.DEPTH_MAP}")
    if a.meta:
        export_meta(a.meta, s)
        return
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    os.makedirs(a.out, exist_ok=True)
    if a.stills:
        for f in [int(x) for x in a.stills.split(",")]:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(os.path.abspath(a.out), f"{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        return
    scene.frame_start, scene.frame_end = a.start, a.end
    scene.render.filepath = os.path.join(os.path.abspath(a.out), "")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
