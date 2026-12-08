"""3D family-moment short: a man walking his dog, distracted by his phone, until the dog sits.
Usage: python scene.py OUTDIR [frame_start frame_end step] [--preview]"""
import bpy, math, sys, os
from mathutils import Vector, Euler, Matrix

OUT = sys.argv[1]
F0 = int(sys.argv[2]) if len(sys.argv) > 2 else 0
F1 = int(sys.argv[3]) if len(sys.argv) > 3 else 314
STEP = int(sys.argv[4]) if len(sys.argv) > 4 else 1
PREVIEW = "--preview" in sys.argv
FPS, DUR = 24, 10.5

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------------- materials ----------------
def mat(name, color, rough=0.5, sss=0.0, emit=0.0, spec=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.9, 0.35, 0.2)
        b.inputs["Subsurface Scale"].default_value = 0.05
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    b.inputs["Specular IOR Level"].default_value = spec
    return m

M = dict(
    skin=mat("skin", (0.72, 0.42, 0.30), 0.45, sss=0.25),
    hair=mat("hair", (0.09, 0.05, 0.03), 0.55),
    sweater=mat("sweater", (0.04, 0.26, 0.30), 0.85),
    jeans=mat("jeans", (0.10, 0.16, 0.32), 0.8),
    shoe=mat("shoe", (0.85, 0.83, 0.80), 0.6),
    eyew=mat("eyew", (0.95, 0.95, 0.95), 0.15, coat=1),
    iris=mat("iris", (0.12, 0.06, 0.03), 0.1, coat=1),
    pupil=mat("pupil", (0.01, 0.01, 0.01), 0.05, coat=1),
    hilite=mat("hilite", (1, 1, 1), 0.1, emit=8),
    mouth=mat("mouth", (0.35, 0.10, 0.08), 0.5),
    phone=mat("phone", (0.03, 0.03, 0.04), 0.2),
    screen=mat("screen", (0.5, 0.7, 1.0), 0.2, emit=3),
    dog=mat("dog", (0.60, 0.27, 0.08), 0.75, sss=0.05),
    dogw=mat("dogw", (0.95, 0.88, 0.78), 0.75),
    dogd=mat("dogd", (0.35, 0.16, 0.06), 0.75),
    nose=mat("nose", (0.02, 0.02, 0.02), 0.25, coat=0.6),
    collar=mat("collar", (0.75, 0.06, 0.06), 0.4),
    leash=mat("leash", (0.75, 0.06, 0.06), 0.4),
    walk=mat("walk", (0.62, 0.56, 0.50), 0.8),
    road=mat("road", (0.12, 0.11, 0.11), 0.7),
    curb=mat("curb", (0.72, 0.68, 0.62), 0.7),
    grass=mat("grass", (0.20, 0.38, 0.10), 0.9),
    trunk=mat("trunk", (0.25, 0.15, 0.08), 0.9),
    leaf=mat("leaf", (0.25, 0.45, 0.10), 0.8, sss=0.1),
    leaf2=mat("leaf2", (0.55, 0.42, 0.10), 0.8, sss=0.1),
    roof=mat("roof", (0.35, 0.14, 0.10), 0.7),
    win=mat("win", (1.0, 0.72, 0.35), 0.3, emit=2.5),
    lampg=mat("lampg", (1.0, 0.8, 0.5), 0.2, emit=6),
    iron=mat("iron", (0.05, 0.05, 0.05), 0.4),
)
HOUSE = [mat(f"house{i}", c, 0.8) for i, c in enumerate(
    [(0.85, 0.62, 0.48), (0.55, 0.68, 0.72), (0.90, 0.80, 0.58), (0.70, 0.52, 0.60), (0.62, 0.72, 0.55)])]

# sidewalk tiles via brick texture
nt = M["walk"].node_tree
br = nt.nodes.new("ShaderNodeTexBrick")
br.inputs["Color1"].default_value = (0.66, 0.60, 0.54, 1)
br.inputs["Color2"].default_value = (0.58, 0.53, 0.48, 1)
br.inputs["Mortar"].default_value = (0.38, 0.34, 0.31, 1)
br.inputs["Scale"].default_value = 0.6
br.inputs["Mortar Size"].default_value = 0.015
br.offset = 0.0
nt.links.new(br.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])

# ---------------- primitives ----------------
def prim(kind, name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), m=None, parent=None, seg=32, **kw):
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=1, depth=1)
    elif kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1)
        if kw.get("bevel"):
            o = bpy.context.object
            bv = o.modifiers.new("b", "BEVEL"); bv.width = kw["bevel"]; bv.segments = 4
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=kw.get("minor", 0.2), major_segments=seg, minor_segments=12)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=1, depth=1)
    o = bpy.context.object
    o.name = name
    if kind in ("sphere", "cyl", "torus"):
        bpy.ops.object.shade_smooth()
    o.scale = scale
    o.rotation_euler = rot
    if parent:
        o.parent = parent
    o.location = loc
    if m:
        o.data.materials.append(m)
    return o

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    scn.collection.objects.link(o)
    if parent: o.parent = parent
    o.location = loc
    return o

def capsule(name, length, r, m, parent, loc=(0, 0, 0)):
    """vertical limb hanging down from parent pivot: cylinder + rounded ends"""
    prim("cyl", name, (loc[0], loc[1], loc[2] - length / 2), (r, r, length), m=m, parent=parent)
    prim("sphere", name + "_e", (loc[0], loc[1], loc[2] - length), (r, r, r), m=m, parent=parent)
    prim("sphere", name + "_s", loc, (r, r, r), m=m, parent=parent)

def eye(name, parent, loc, r, iris_r, fwd=(1, 0, 0)):
    g = empty(name, loc, parent)
    prim("sphere", name + "_w", (0, 0, 0), (r, r, r), m=M["eyew"], parent=g)
    fx = Vector(fwd)
    prim("sphere", name + "_i", tuple(fx * (r * 0.62)), (iris_r * 0.55, iris_r, iris_r), m=M["iris"], parent=g)
    prim("sphere", name + "_p", tuple(fx * (r * 0.62 + iris_r * 0.32)), (iris_r * 0.3, iris_r * 0.55, iris_r * 0.55), m=M["pupil"], parent=g)
    prim("sphere", name + "_h", tuple(fx * (r * 0.95) + Vector((0, -r * 0.2, r * 0.3))), (r * 0.14,) * 3, m=M["hilite"], parent=g, seg=12)
    return g

# ---------------- man ----------------
man = empty("man")
hip = empty("hip", (0, 0, 0.9), man)
legs = []
for side, y in (("L", 0.11), ("R", -0.11)):
    p = empty("leg" + side, (0, y, 0), hip)
    capsule("thigh" + side, 0.8, 0.095, M["jeans"], p)
    prim("sphere", "shoe" + side, (0.06, 0, -0.86), (0.15, 0.085, 0.07), m=M["shoe"], parent=p)
    legs.append(p)
torso = empty("torso", (0, 0, 0), hip)
prim("sphere", "body", (0, 0, 0.34), (0.2, 0.25, 0.38), m=M["sweater"], parent=torso)
prim("torus", "collarM", (0, 0, 0.66), (0.1, 0.1, 0.1), m=M["sweater"], parent=torso, minor=0.35)
arms = {}
for side, y in (("L", 0.27), ("R", -0.27)):
    p = empty("arm" + side, (0, y, 0.6), torso)
    capsule("sleeve" + side, 0.56, 0.068, M["sweater"], p)
    prim("sphere", "hand" + side, (0, 0, -0.63), (0.075, 0.065, 0.085), m=M["skin"], parent=p)
    arms[side] = p
phone = empty("phoneG", (0.05, 0, -0.66), arms["L"])
prim("cube", "phone", (0, 0, 0), (0.09, 0.012, 0.17), m=M["phone"], parent=phone, bevel=0.01)
prim("cube", "screen", (0, -0.007, 0), (0.08, 0.002, 0.155), m=M["screen"], parent=phone)
neck = empty("neck", (0, 0, 0.68), torso)
prim("cyl", "neckM", (0, 0, 0.04), (0.07, 0.07, 0.1), m=M["skin"], parent=neck)
head = empty("head", (0, 0, 0.28), neck)
prim("sphere", "skull", (0, 0, 0), (0.22, 0.21, 0.25), m=M["skin"], parent=head, seg=48)
prim("sphere", "jaw", (0.04, 0, -0.1), (0.18, 0.18, 0.15), m=M["skin"], parent=head)
prim("sphere", "hairM", (-0.04, 0, 0.07), (0.215, 0.225, 0.22), m=M["hair"], parent=head, seg=40)
prim("sphere", "fringe", (0.12, 0.03, 0.17), (0.12, 0.17, 0.07), rot=(0.3, -0.35, 0), m=M["hair"], parent=head)
for s in (1, -1):
    prim("sphere", "ear" + str(s), (0, s * 0.215, -0.01), (0.04, 0.025, 0.06), m=M["skin"], parent=head)
eyesM = [eye("eyeM" + str(s), head, (0.18, s * 0.075, 0.02), 0.05, 0.035) for s in (1, -1)]
browsM = [prim("sphere", "brow" + str(s), (0.215, s * 0.08, 0.095), (0.012, 0.045, 0.012), rot=(s * 0.15, 0, 0), m=M["hair"], parent=head) for s in (1, -1)]
prim("sphere", "noseM", (0.235, 0, -0.04), (0.04, 0.035, 0.04), m=M["skin"], parent=head)
mouth_flat = prim("sphere", "mouthF", (0.205, 0, -0.12), (0.012, 0.05, 0.008), m=M["mouth"], parent=head)
mouth_smile = prim("torus", "mouthS", (0.21, 0, -0.105), (0.055, 0.055, 0.055), rot=(math.pi / 2, 0, math.pi / 2), m=M["mouth"], parent=head, minor=0.17)
# keep only the lower half of the smile torus
bm_mod = mouth_smile.modifiers.new("cut", "BOOLEAN")
cutter = prim("cube", "cutter", (0.21, 0, -0.06), (0.2, 0.2, 0.09), parent=head)
cutter.hide_render = True; cutter.display_type = "WIRE"
bm_mod.object = cutter; bm_mod.operation = "DIFFERENCE"

# ---------------- dog ----------------
dog = empty("dog")
dbody = empty("dbody", (-0.2, 0, 0.32), dog)          # pivot at rear hips
prim("sphere", "torsoD", (0.2, 0, 0.08), (0.3, 0.16, 0.16), m=M["dog"], parent=dbody)
prim("sphere", "chest", (0.38, 0, 0.04), (0.12, 0.12, 0.14), m=M["dogw"], parent=dbody)
dlegs = []
for i, (x, y) in enumerate(((0.42, 0.08), (0.42, -0.08), (0.0, 0.09), (0.0, -0.09))):
    p = empty(f"dleg{i}", (x, y, 0.0), dbody)
    capsule(f"dlegM{i}", 0.27, 0.045, M["dog"], p)
    prim("sphere", f"paw{i}", (0.02, 0, -0.3), (0.06, 0.05, 0.035), m=M["dogw"], parent=p)
    dlegs.append(p)
tail = empty("tail", (-0.07, 0, 0.14), dbody)
prim("cyl", "tailM", (0, 0, 0.11), (0.03, 0.03, 0.22), m=M["dog"], parent=tail)
prim("sphere", "tailT", (0, 0, 0.23), (0.035, 0.035, 0.05), m=M["dogw"], parent=tail)
dneck = empty("dneck", (0.45, 0, 0.12), dbody)
prim("torus", "collarD", (0, 0, 0.02), (0.1, 0.1, 0.1), rot=(0, math.radians(70), 0), m=M["collar"], parent=dneck, minor=0.22)
dhead = empty("dhead", (0.06, 0, 0.17), dneck)
prim("sphere", "dskull", (0, 0, 0), (0.17, 0.165, 0.155), m=M["dog"], parent=dhead, seg=48)
prim("sphere", "blaze", (0.1, 0, 0.03), (0.08, 0.05, 0.12), m=M["dogw"], parent=dhead)
prim("sphere", "snout", (0.15, 0, -0.05), (0.1, 0.09, 0.07), m=M["dogw"], parent=dhead)
prim("sphere", "dnose", (0.245, 0, -0.025), (0.035, 0.045, 0.03), m=M["nose"], parent=dhead)
eyesD = [eye("eyeD" + str(s), dhead, (0.12, s * 0.075, 0.05), 0.045, 0.036) for s in (1, -1)]
dears = []
for s in (1, -1):
    p = empty("dear" + str(s), (-0.02, s * 0.13, 0.1), dhead)
    prim("sphere", "dearM" + str(s), (0, s * 0.02, -0.08), (0.05, 0.035, 0.12), rot=(s * 0.25, 0, 0), m=M["dogd"], parent=p)
    dears.append((p, s))

# leash curve
cd = bpy.data.curves.new("leash", "CURVE"); cd.dimensions = "3D"; cd.bevel_depth = 0.011; cd.bevel_resolution = 3
sp = cd.splines.new("BEZIER"); sp.bezier_points.add(2)
leash = bpy.data.objects.new("leash", cd); scn.collection.objects.link(leash)
cd.materials.append(M["leash"])

# ---------------- street ----------------
X0, X1 = -12, 26
def box(name, c, s, m, bevel=None):
    return prim("cube", name, c, s, m=m, bevel=bevel)
box("walk", ((X0 + X1) / 2, 0, -0.025), (X1 - X0, 3.0, 0.05), M["walk"])
box("curb", ((X0 + X1) / 2, -1.6, 0.0), (X1 - X0, 0.2, 0.12), M["curb"])
box("road", ((X0 + X1) / 2, -6, -0.06), (X1 - X0, 8.6, 0.05), M["road"])
box("grass", ((X0 + X1) / 2, 3.5, -0.03), (X1 - X0, 4.0, 0.05), M["grass"])
for k in range(-6, 14):
    box(f"dash{k}", (k * 3.0, -5.5, -0.03), (1.4, 0.12, 0.01), M["curb"])
import random
R = random.Random(4)
x = X0
i = 0
while x < X1:
    w = R.uniform(3.4, 4.6); h = R.uniform(2.6, 3.6)
    hm = HOUSE[i % len(HOUSE)]
    cx = x + w / 2; cy = 7.2
    box(f"house{i}", (cx, cy, h / 2), (w - 0.4, 4, h), hm)
    rf = prim("cone", f"roof{i}", (cx, cy, h + 0.7), (w * 0.56, 2.9, 1.4), rot=(0, 0, math.pi / 4), m=M["roof"])
    rf.scale = (w * 0.5, 2.9, 1.4)
    rf.rotation_euler = (0, 0, 0)
    bpy.ops.object.select_all(action="DESELECT")
    for wx in (-w * 0.25, w * 0.25):
        box(f"w{i}{wx}", (cx + wx, cy - 2.01, h * 0.6), (0.7, 0.03, 0.8), M["win"])
    box(f"door{i}", (cx, cy - 2.01, 0.6), (0.6, 0.03, 1.2), M["roof"])
    x += w; i += 1
for k in range(-2, 6):
    tx = k * 5.5 + 1.5
    prim("cyl", f"trunk{k}", (tx, 2.6, 1.0), (0.12, 0.12, 2.0), m=M["trunk"])
    for j in range(4):
        prim("sphere", f"leaf{k}{j}", (tx + R.uniform(-0.5, 0.5), 2.6 + R.uniform(-0.4, 0.4), 2.5 + R.uniform(-0.2, 0.6)),
             (R.uniform(0.7, 1.0),) * 3, m=M["leaf"] if (k + j) % 3 else M["leaf2"], seg=20)
for k, lx in enumerate((-6.0, 14.0, 22.0)):
    k = k
    prim("cyl", f"pole{k}", (lx, -1.35, 1.6), (0.05, 0.05, 3.2), m=M["iron"])
    prim("sphere", f"bulb{k}", (lx, -1.35, 3.3), (0.16, 0.16, 0.2), m=M["lampg"])

# ---------------- lighting ----------------
world = bpy.data.worlds.new("w"); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes; bg = wn["Background"]
try:
    sky = wn.new("ShaderNodeTexSky")
    for st in ("NISHITA", "MULTIPLE_SCATTERING", "SINGLE_SCATTERING"):
        try: sky.sky_type = st; break
        except TypeError: pass
    sky.sun_elevation = math.radians(3)
    sky.sun_rotation = math.radians(200)
    world.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.22
except Exception as e:
    print("sky fallback", e)
    bg.inputs["Color"].default_value = (1.0, 0.65, 0.4, 1)
sun_d = bpy.data.lights.new("sun", "SUN"); sun_d.energy = 3.2; sun_d.color = (1.0, 0.62, 0.36); sun_d.angle = math.radians(3)
sun = bpy.data.objects.new("sun", sun_d); scn.collection.objects.link(sun)
sun.rotation_euler = (math.radians(80), 0, math.radians(-125))
fill_d = bpy.data.lights.new("fill", "AREA"); fill_d.energy = 0; fill_d.size = 4; fill_d.color = (0.7, 0.8, 1.0)
fill = bpy.data.objects.new("fill", fill_d); scn.collection.objects.link(fill)

# ---------------- camera & render ----------------
cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); scn.collection.objects.link(cam)
scn.camera = cam
cam_d.dof.use_dof = True
scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"
scn.cycles.samples = 10 if PREVIEW else 20
scn.cycles.use_denoising = True
scn.cycles.max_bounces = 4
scn.cycles.diffuse_bounces = 2
scn.cycles.glossy_bounces = 2
scn.cycles.transmission_bounces = 2
scn.cycles.use_adaptive_sampling = True
scn.render.resolution_x, scn.render.resolution_y = (540, 960) if PREVIEW else (720, 1280)
scn.render.use_persistent_data = True
scn.render.image_settings.file_format = "PNG"
try:
    scn.view_settings.view_transform = "AgX"
    scn.view_settings.look = "AgX - Punchy"
except Exception: pass
scn.view_settings.exposure = -0.15

# ---------------- animation ----------------
def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def win(t, a, b): return ease((t - a) / (b - a))
def lerp(a, b, u): return a + (b - a) * u
def lerpv(a, b, u): return Vector(a).lerp(Vector(b), u)

def pos_decel(t, v, t_stop, t_end):
    if t < t_stop: return v * t
    L = t_end - t_stop; u = min(t, t_end) - t_stop
    return v * t_stop + v * (u - u * u / (2 * L))

V = 1.05
def man_x(t): return pos_decel(t, V, 6.64, 7.64)
def dog_x(t): return 0.4 + pos_decel(t, V, 5.9, 6.5)

def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

def pose(t):
    mx, dx = man_x(t), dog_x(t)
    vm = (man_x(t + 0.01) - mx) / 0.01 / V
    vd = (dog_x(t + 0.01) - dx) / 0.01 / V
    # ---- man ----
    turn = win(t, 7.45, 8.2)
    man.location = (mx, 0.05 + 0.15 * turn, 0)
    man.rotation_euler = (0, 0, math.radians(-140) * turn)
    ph = mx / 0.62 * math.pi
    sw = 0.42 * math.sin(ph) * clamp(vm * 1.2)
    legs[0].rotation_euler = (0, sw, 0); legs[1].rotation_euler = (0, -sw, 0)
    hip.location = (0, 0, 0.9 + abs(math.cos(ph)) * 0.025 * clamp(vm))
    bend = math.radians(32) * win(t, 8.3, 9.0)
    torso.rotation_euler = (0, bend, 0)
    phone_up = 1 - win(t, 7.7, 8.2)
    # left arm: phone held up, then down, then reaching to dog
    a_phone = math.radians(-62)
    a_reach = math.radians(-44)
    reach = win(t, 8.4, 9.1)
    aL = lerp(lerp(0.15 * math.sin(ph) * clamp(vm), a_phone, phone_up), a_reach, reach)
    arms["L"].rotation_euler = (math.radians(-12) * phone_up + math.radians(-8) * reach, aL, math.radians(-20) * phone_up)
    phone.rotation_euler = (math.radians(-90) * 0, math.radians(75) * phone_up, math.radians(90))
    phone.location = (0.03, -0.0, -0.69)
    phone.scale = (1, 1, 1) if t < 8.0 else (0.001, 0.001, 0.001)
    # pat motion
    if t > 9.1:
        arms["L"].rotation_euler.y += 0.05 * math.sin((t - 9.1) * 9)
    arms["R"].rotation_euler = (math.radians(4), math.radians(-18) - 0.1 * math.sin(ph) * clamp(vm), 0)
    # head: down at phone, then looks back at dog, then down at dog
    hd_phone = math.radians(24) * phone_up
    head.rotation_euler = (0, hd_phone + math.radians(6) * reach, math.radians(30) * win(t, 7.3, 7.6) * (1 - turn))
    smile = win(t, 8.9, 9.3)
    mouth_flat.hide_render = smile > 0.5
    mouth_smile.hide_render = smile <= 0.5
    for b, s in zip(browsM, (1, -1)):
        b.location.z = 0.095 + 0.012 * smile
    # blink
    for e in eyesM:
        bl = 1.0
        for tb in (1.6, 5.0, 8.6):
            if tb < t < tb + 0.12: bl = 0.1
        e.scale = (1, 1, bl)
    # ---- dog ----
    sit = win(t, 6.3, 6.85)
    dog.location = (dx, -0.45, 0)
    dph = dx / 0.34 * math.pi
    dsw = 0.5 * math.sin(dph) * clamp(vd * 1.3)
    dbody.location = (-0.2, 0, 0.32 + abs(math.cos(dph)) * 0.015 * clamp(vd) - 0.17 * sit)
    dbody.rotation_euler = (0, math.radians(-28) * sit, 0)
    for i, l in enumerate(dlegs):
        front = i < 2
        s = dsw if i in (0, 3) else -dsw
        if front:
            l.rotation_euler = (0, s + math.radians(28) * sit, 0)
        else:
            l.rotation_euler = (0, s * (1 - sit) + math.radians(-50) * sit, 0)
    # head: looks ahead, glances up at man (3.4-4.6), sad, then looks up again once sitting
    glance = win(t, 3.4, 3.8) * (1 - win(t, 4.5, 4.9))
    lookup = win(t, 6.6, 7.2)
    yaw = math.radians(35) * glance + math.radians(38) * lookup * (1 - 0.75 * win(t, 8.0, 8.6))
    pitch = math.radians(-22) * glance + math.radians(-18) * lookup + math.radians(16) * win(t, 4.7, 5.2) * (1 - lookup)
    pitch += math.radians(12) * win(t, 8.4, 9.0)
    dhead.rotation_euler = (math.radians(6) * math.sin(t * 2.2), pitch, yaw)
    dhead.location.z = 0.17 + 0.008 * math.sin(dph * 2)
    sad = win(t, 4.6, 5.2) * (1 - win(t, 8.8, 9.3))
    for p, s in dears:
        p.rotation_euler = (s * (math.radians(-10) + math.radians(30) * sad + 0.06 * math.sin(dph * 2)), 0, 0)
    happy = win(t, 9.0, 9.4)
    wag_speed = 7 + 11 * happy
    wag_amp = (0.35 * (1 - sad) + 0.08 * sad) + 0.2 * happy
    tail.rotation_euler = (wag_amp * math.sin(t * wag_speed), math.radians(-45) * (1 - sad) + math.radians(10) * sad + math.radians(45) * sit, 0)
    for e in eyesD:
        e.scale = (1, 1, 1 - 0.45 * happy)
    bpy.context.view_layer.update()
    if reach > 0:  # aim left arm at the top of the dog's head
        tgt = scn.objects["dskull"].matrix_world.translation + Vector((-0.03, 0, 0.2 + 0.025 * math.sin(max(0, t - 9.1) * 9)))
        sh = arms["L"].matrix_world.translation
        dl = torso.matrix_world.to_3x3().inverted() @ (tgt - sh)
        q = Vector((0, 0, -1)).rotation_difference(dl.normalized())
        q0 = arms["L"].rotation_euler.to_quaternion()
        arms["L"].rotation_euler = q0.slerp(q, reach).to_euler()
        bpy.context.view_layer.update()
    # leash: right hand -> collar
    h = scn.objects["handR"].matrix_world.translation
    c = scn.objects["collarD"].matrix_world.translation
    mid = (h + c) / 2
    sag = 0.28 * (1 - 0.8 * win(t, 7.0, 7.4))
    pts = [h, mid - Vector((0, 0, sag)), c]
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
    return mx, dx

def camera(t, mx, dx):
    dpos = Vector((dx, -0.45, 0))
    stop_m, stop_d = man_x(10), dog_x(10)
    if t < 2.4:                       # S1: hook on the dog's face
        u = t / 2.4
        cam.location = dpos + Vector((1.5 - 0.25 * u, -1.0, 0.38))
        tgt = dpos + Vector((0.4, 0, 0.6))
        cam_d.lens = 68; cam_d.dof.aperture_fstop = 1.8
    elif t < 6.0:                     # S2: wide tracking, man on his phone
        u = (t - 2.4) / 3.6
        cam.location = Vector((mx + 1.6 - 0.4 * u, -5.2, 1.25))
        tgt = Vector((mx + 0.4, 0, 0.95))
        cam_d.lens = 34; cam_d.dof.aperture_fstop = 4.0
    elif t < 8.1:                     # S3: dog sits, leash tugs, he turns
        cam.location = Vector((stop_d - 1.4, -2.3, 0.42))
        tgt = Vector((stop_d + 0.45, -0.15, 0.85))
        cam_d.lens = 30; cam_d.dof.aperture_fstop = 3.2
    else:                             # S4: the moment, slow push-in, hold
        u = ease((t - 8.1) / 2.4)
        cam.location = Vector((stop_d + 1.15 - 0.1 * u, -2.9 + 0.3 * u, 1.0))
        tgt = Vector((stop_d + 0.25, -0.2, 1.02))
        cam_d.lens = 33 + 6 * u; cam_d.dof.aperture_fstop = 2.2
    look_at(cam, tgt)
    cam_d.dof.focus_distance = (tgt - cam.location).length
    fill.location = cam.location + Vector((0, 0, 1.5))
    look_at(fill, tgt)
    fill_d.energy = 35

os.makedirs(OUT, exist_ok=True)
for f in range(F0, F1 + 1, STEP):
    t = f / FPS
    mx, dx = pose(t)
    camera(t, mx, dx)
    scn.frame_current = f
    scn.render.filepath = os.path.join(OUT, f"f{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", f, flush=True)
