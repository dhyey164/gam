"""Horror direction, quality test: one realistic-leaning 3D frame (Cycles).

"Last tube": a pedestrian underpass at night. Most of the fluorescent tubes are dead. A dropped phone
glows on the wet floor in the foreground. Under the one tube that still works, halfway down the tunnel,
something far too tall stands with its head bent against the ceiling. One long hand rests on the tiles.
Its shadow reaches toward the camera.

    .venv/bin/python scenes/horror_test.py --out out/horror/frame.png [--scale 25] [--samples 128]
"""
import math
import random
import sys

import bpy
from mathutils import Quaternion, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def arg(name, default):
    return type(default)(argv[argv.index(name) + 1]) if name in argv else default


OUT = arg("--out", "out/horror/frame.png")
SCALE = arg("--scale", 100)
SAMPLES = arg("--samples", 128)
random.seed(7)

W, H, L = 1.5, 2.6, 30.0        # half width, height, length of the tunnel (along +y)
FIG = (0.25, 9.3)              # where it stands

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


# ---------------------------------------------------------------- helpers
def nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return nt, out


def link(nt, a, b):
    nt.links.new(a, b)


def mesh_obj(name, verts, faces, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def box(name, c, s, mat=None):
    x, y, z = c
    a, b, d = s[0] / 2, s[1] / 2, s[2] / 2
    v = [(x + i * a, y + j * b, z + k * d) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_obj(name, v, f, mat)


def cyl(name, p0, p1, r, mat=None, seg=16):
    p0, p1 = Vector(p0), Vector(p1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=(p1 - p0).length,
                                        location=(p0 + p1) / 2)
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference((p1 - p0).normalized())
    if mat:
        ob.data.materials.append(mat)
    return ob


def emit_mat(name, col, strength):
    m = bpy.data.materials.new(name)
    nt, out = nodes(m)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*col, 1)
    e.inputs["Strength"].default_value = strength
    link(nt, e.outputs[0], out.inputs[0])
    return m


def plain_mat(name, col, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name)
    nt, out = nodes(m)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    link(nt, p.outputs[0], out.inputs[0])
    return m


def noise(nt, coord, scale, detail=6, rough=0.6, dist=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = dist
    link(nt, coord, n.inputs["Vector"])
    return n


def ramp(nt, inp, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = el.new(pos)
        e.color = (*col, 1)
    link(nt, inp, r.inputs[0])
    return r


def math_node(nt, op, a, b=None):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            link(nt, v, m.inputs[i])
    return m.outputs[0]


def mix_rgb(nt, fac, a, b, mode="MIX"):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = mode
    for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = (*v, 1)
        else:
            link(nt, v, sock)
    return m.outputs[2]


# ---------------------------------------------------------------- materials
def tile_mat():
    """Old glazed wall tiles: grime rising from the floor, rust streaks running down, some tiles missing."""
    m = bpy.data.materials.new("Tiles")
    nt, out = nodes(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    # tiles laid along the wall (y, z): swap so x doesn't matter
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, co, sep.inputs[0])
    com = nt.nodes.new("ShaderNodeCombineXYZ")
    link(nt, sep.outputs[1], com.inputs[0])
    link(nt, sep.outputs[2], com.inputs[1])
    uv = com.outputs[0]
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 0.15
    br.inputs["Row Height"].default_value = 0.15
    br.inputs["Mortar Size"].default_value = 0.006
    br.inputs["Mortar Smooth"].default_value = 0.3
    br.inputs["Color1"].default_value = (0.62, 0.66, 0.6, 1)
    br.inputs["Color2"].default_value = (0.55, 0.6, 0.55, 1)
    br.inputs["Mortar"].default_value = (0.12, 0.11, 0.09, 1)
    br.inputs["Bias"].default_value = 0.0
    link(nt, uv, br.inputs["Vector"])
    # grime: darker toward the floor, blotchy
    z = sep.outputs[2]
    zf = math_node(nt, "MAP_RANGE" if False else "MULTIPLY", z, 0.55)
    g = noise(nt, co, 1.6, 8, 0.65)
    gz = math_node(nt, "ADD", zf, g.outputs[0])
    grime = ramp(nt, gz, [(0.35, (0.03, 0.028, 0.02)), (0.75, (1, 1, 1)), (1.0, (1, 1, 1))])
    # vertical streaks (stretched noise)
    sm = nt.nodes.new("ShaderNodeMapping")
    sm.inputs["Scale"].default_value = (1, 9, 0.12)
    link(nt, com.outputs[0], sm.inputs[0]) if False else link(nt, co, sm.inputs[0])
    sn = noise(nt, sm.outputs[0], 3.0, 4, 0.5)
    streak = ramp(nt, sn.outputs[0], [(0.45, (1, 1, 1)), (0.7, (0.32, 0.22, 0.12))])
    col = mix_rgb(nt, 1.0, br.outputs["Color"], grime.outputs[0], "MULTIPLY")
    col = mix_rgb(nt, 1.0, col, streak.outputs[0], "MULTIPLY")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    link(nt, col, p.inputs["Base Color"])
    rough = ramp(nt, br.outputs["Fac"], [(0.0, (0.18, 0.18, 0.18)), (0.9, (0.18, 0.18, 0.18)), (1.0, (0.9, 0.9, 0.9))])
    link(nt, rough.outputs[0], p.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.004
    link(nt, br.outputs["Fac"], bump.inputs["Height"])
    link(nt, bump.outputs[0], p.inputs["Normal"])
    link(nt, p.outputs[0], out.inputs[0])
    return m


def floor_mat():
    """Wet concrete: standing puddles are mirror-smooth, the rest dull and stained."""
    m = bpy.data.materials.new("Floor")
    nt, out = nodes(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    base = noise(nt, co, 4.0, 10, 0.7)
    stain = noise(nt, co, 0.6, 4, 0.5)
    c1 = ramp(nt, base.outputs[0], [(0.3, (0.05, 0.05, 0.048)), (0.7, (0.16, 0.155, 0.145))])
    c2 = ramp(nt, stain.outputs[0], [(0.4, (0.45, 0.4, 0.33)), (0.65, (1, 1, 1))])
    col = mix_rgb(nt, 1.0, c1.outputs[0], c2.outputs[0], "MULTIPLY")
    pud = noise(nt, co, 0.45, 3, 0.45, 0.3)
    wet = ramp(nt, pud.outputs[0], [(0.47, (0, 0, 0)), (0.53, (1, 1, 1))])
    rough = mix_rgb(nt, wet.outputs[0], (0.55, 0.55, 0.55), (0.03, 0.03, 0.03))
    col = mix_rgb(nt, wet.outputs[0], col, (0.02, 0.02, 0.02), "MIX")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    link(nt, col, p.inputs["Base Color"])
    link(nt, rough, p.inputs["Roughness"])
    # bump only where dry
    bh = math_node(nt, "MULTIPLY", base.outputs[0], math_node(nt, "SUBTRACT", 1.0, wet.outputs[0]))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.01
    link(nt, bh, bump.inputs["Height"])
    link(nt, bump.outputs[0], p.inputs["Normal"])
    link(nt, p.outputs[0], out.inputs[0])
    return m


def ceiling_mat():
    m = bpy.data.materials.new("Ceiling")
    nt, out = nodes(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = noise(nt, tc.outputs["Object"], 2.5, 8, 0.7)
    c = ramp(nt, n.outputs[0], [(0.3, (0.04, 0.045, 0.04)), (0.7, (0.22, 0.22, 0.2))])
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    link(nt, c.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.85
    link(nt, p.outputs[0], out.inputs[0])
    return m


def skin_mat():
    """Grey, waxy, slightly wet skin. Mostly seen as a silhouette with a sheen on the ridges."""
    m = bpy.data.materials.new("Skin")
    nt, out = nodes(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = noise(nt, tc.outputs["Object"], 9.0, 8, 0.6)
    c = ramp(nt, n.outputs[0], [(0.35, (0.035, 0.032, 0.03)), (0.7, (0.1, 0.09, 0.085))])
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    link(nt, c.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.32
    p.inputs["Subsurface Weight"].default_value = 0.15
    p.inputs["Subsurface Radius"].default_value = (0.4, 0.12, 0.08)
    p.inputs["Coat Weight"].default_value = 0.25
    p.inputs["Coat Roughness"].default_value = 0.15
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    bump.inputs["Distance"].default_value = 0.003
    # ribs: bands across the chest, fading out above and below the ribcage
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(nt, tc.outputs["Object"], sep.inputs[0])
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.bands_direction = "Z"
    wv.inputs["Scale"].default_value = 3.6
    wv.inputs["Distortion"].default_value = 1.5
    wv.inputs["Detail"].default_value = 1.0
    link(nt, tc.outputs["Object"], wv.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    link(nt, sep.outputs[2], mr.inputs[0])
    mr.inputs[1].default_value, mr.inputs[2].default_value = 1.62, 1.74
    mr2 = nt.nodes.new("ShaderNodeMapRange")
    mr2.interpolation_type = "SMOOTHSTEP"
    link(nt, sep.outputs[2], mr2.inputs[0])
    mr2.inputs[1].default_value, mr2.inputs[2].default_value = 2.02, 1.92
    mask = math_node(nt, "MULTIPLY", mr.outputs[0], mr2.outputs[0])
    ribs = math_node(nt, "MULTIPLY", wv.outputs["Fac"], mask)
    wr = noise(nt, tc.outputs["Object"], 40.0, 4, 0.5)
    h = math_node(nt, "ADD", math_node(nt, "MULTIPLY", ribs, 1.6), math_node(nt, "MULTIPLY", wr.outputs[0], 0.25))
    h = math_node(nt, "ADD", h, math_node(nt, "MULTIPLY", n.outputs[0], 0.4))
    bump.inputs["Distance"].default_value = 0.01
    bump.inputs["Strength"].default_value = 0.7
    link(nt, h, bump.inputs["Height"])
    link(nt, bump.outputs[0], p.inputs["Normal"])
    link(nt, p.outputs[0], out.inputs[0])
    return m


M_TILE, M_FLOOR, M_CEIL, M_SKIN = tile_mat(), floor_mat(), ceiling_mat(), skin_mat()
M_METAL = plain_mat("Metal", (0.08, 0.08, 0.075), 0.45, 1.0)
M_RUST = plain_mat("Rust", (0.12, 0.05, 0.025), 0.8, 0.3)
M_TUBE_ON = emit_mat("TubeOn", (0.82, 1.0, 0.86), 18.0)
M_TUBE_DIM = emit_mat("TubeDim", (0.6, 0.85, 0.7), 2.5)
M_TUBE_OFF = plain_mat("TubeOff", (0.5, 0.5, 0.48), 0.2)
M_SODIUM = emit_mat("Sodium", (1.0, 0.42, 0.08), 6.0)
M_PAPER = plain_mat("Paper", (0.5, 0.48, 0.42), 0.7)
M_PHONE = plain_mat("PhoneBody", (0.015, 0.015, 0.018), 0.25, 0.5)
M_SCREEN = emit_mat("Screen", (0.55, 0.7, 1.0), 3.0)
M_EYE = emit_mat("Eye", (0.85, 0.9, 0.75), 0.6)

# ---------------------------------------------------------------- tunnel
mesh_obj("Floor", [(-W, -6, 0), (W, -6, 0), (W, L, 0), (-W, L, 0)], [(0, 1, 2, 3)], M_FLOOR)
mesh_obj("Ceiling", [(-W, -6, H), (-W, L, H), (W, L, H), (W, -6, H)], [(0, 1, 2, 3)], M_CEIL)
for s in (-1, 1):
    v = [(s * W, -6, 0), (s * W, L, 0), (s * W, L, H), (s * W, -6, H)]
    mesh_obj(f"Wall{s}", v, [(0, 1, 2, 3)] if s < 0 else [(3, 2, 1, 0)], M_TILE)
    # kerb / skirting and a hand rail
    box(f"Kerb{s}", (s * (W - 0.04), L / 2 - 3, 0.06), (0.08, L + 6, 0.12), M_CEIL)
    for y in range(0, int(L), 3):
        cyl(f"RailPost{s}{y}", (s * (W - 0.07), y, 0.9), (s * (W - 0.01), y, 0.9), 0.015, M_METAL, 8)
    cyl(f"Rail{s}", (s * (W - 0.07), -6, 0.9), (s * (W - 0.07), L, 0.9), 0.022, M_RUST, 12)
# conduit pipes along the ceiling corner
cyl("Conduit1", (-W + 0.12, -6, H - 0.1), (-W + 0.12, L, H - 0.1), 0.04, M_RUST, 12)
cyl("Conduit2", (-W + 0.24, -6, H - 0.08), (-W + 0.24, L, H - 0.08), 0.025, M_METAL, 12)
# drain channel down the middle
box("Drain", (0.35, L / 2 - 3, 0.002), (0.07, L + 6, 0.003), M_RUST)

# far end: stairs up into orange street light, rain haze
box("EndWallL", (-W + 0.35, L, H / 2), (0.7, 0.2, H), M_TILE)
box("EndWallR", (W - 0.35, L, H / 2), (0.7, 0.2, H), M_TILE)
box("EndLintel", (0, L, H - 0.2), (2 * W, 0.2, 0.4), M_CEIL)
for i in range(10):
    box(f"Step{i}", (0, L + 0.3 + i * 0.3, 0.09 + i * 0.18), (1.6, 0.3, 0.18), M_CEIL)
glow = mesh_obj("StreetGlow", [(-3, L + 4, 0), (3, L + 4, 0), (3, L + 4, 6), (-3, L + 4, 6)],
                [(0, 1, 2, 3)], M_SODIUM)
bpy.ops.object.light_add(type="POINT", location=(0, L + 2.5, 3.5))
sod = bpy.context.active_object
sod.data.energy = 900
sod.data.color = (1.0, 0.45, 0.12)
sod.data.shadow_soft_size = 0.4

# fluorescent tubes: (y, state). Most are dead; one over it still works.
TUBES = [(1.2, "on"), (4.2, "dim"), (7.2, "off"), (10.4, "on"), (13.6, "off"), (16.8, "off"),
         (20.0, "dim"), (23.2, "off"), (26.4, "off")]
for y, st in TUBES:
    box(f"Fixture{y}", (0, y, H - 0.03), (0.22, 1.3, 0.06), M_METAL)
    mat = {"on": M_TUBE_ON, "dim": M_TUBE_DIM, "off": M_TUBE_OFF}[st]
    cyl(f"Tube{y}", (0, y - 0.6, H - 0.085), (0, y + 0.6, H - 0.085), 0.018, mat, 12)
    if st != "off":
        bpy.ops.object.light_add(type="AREA", location=(0, y, H - 0.11))
        li = bpy.context.active_object
        li.data.shape = "RECTANGLE"
        li.data.size, li.data.size_y = 0.06, 1.2
        li.data.energy = 140 if st == "on" else 6
        li.data.color = (0.82, 1.0, 0.86)
        li.data.spread = math.radians(160)
# the near tube is slightly weaker: the viewer's own pool of light
bpy.data.objects["Area"].data.energy = 30

# ---------------------------------------------------------------- props
phone = box("Phone", (-0.42, 1.55, 0.006), (0.075, 0.155, 0.009), M_PHONE)
phone.rotation_euler.z = math.radians(-28)
scr = mesh_obj("Screen", [(-0.034, -0.072, 0.0108), (0.034, -0.072, 0.0108),
                          (0.034, 0.072, 0.0108), (-0.034, 0.072, 0.0108)], [(0, 1, 2, 3)], M_SCREEN)
scr.parent = phone
scr.location = (0, 0, -0.006)
phone.location = (-0.42, 1.55, 0.006)
bpy.ops.object.light_add(type="AREA", location=(-0.42, 1.55, 0.03))
pl = bpy.context.active_object
pl.data.size = 0.1
pl.data.energy = 0.25
pl.data.color = (0.55, 0.7, 1.0)

for i in range(9):   # soaked leaflets
    y = random.uniform(2.0, 18.0)
    x = random.uniform(-1.3, 1.3)
    p = box(f"Paper{i}", (x, y, 0.002), (0.15, 0.21, 0.001), M_PAPER)
    p.rotation_euler.z = random.uniform(0, math.pi)

# ---------------------------------------------------------------- the figure (skin-modifier body)
fx, fy = FIG
J = {  # joint: (x, y, z, radius)
    "pelvis": (0.0, 0.0, 1.32, 0.13), "belly": (0.0, -0.06, 1.62, 0.085), "chest": (0.0, -0.16, 1.92, 0.15),
    "neck": (0.03, -0.32, 2.24, 0.045), "head": (0.12, -0.44, 2.2, 0.1), "crown": (0.24, -0.46, 2.29, 0.088),
    "jaw": (0.05, -0.5, 2.1, 0.055),
}
E = [("pelvis", "belly"), ("belly", "chest"), ("chest", "neck"), ("neck", "head"), ("head", "crown"),
     ("head", "jaw")]
for s in (-1, 1):
    n = "L" if s < 0 else "R"
    J.update({
        f"hip{n}": (s * 0.13, 0.0, 1.25, 0.095), f"knee{n}": (s * 0.2, -0.24, 0.7, 0.062),
        f"ankle{n}": (s * 0.15, 0.03, 0.08, 0.042), f"toe{n}": (s * 0.17, -0.2, 0.02, 0.03),
        f"shoulder{n}": (s * 0.27, -0.16, 2.06, 0.07),
    })
    E += [("pelvis", f"hip{n}"), (f"hip{n}", f"knee{n}"), (f"knee{n}", f"ankle{n}"), (f"ankle{n}", f"toe{n}"),
          ("chest", f"shoulder{n}")]
# left arm hangs far too long, wrist below the knee; right arm reaches up to the wall tiles
J.update({"elbowL": (-0.38, -0.22, 1.4, 0.05), "wristL": (-0.4, -0.26, 0.58, 0.03),
          "elbowR": (0.62, -0.05, 1.68, 0.05), "wristR": (1.12, 0.05, 2.05, 0.03)})
E += [("shoulderL", "elbowL"), ("elbowL", "wristL"), ("shoulderR", "elbowR"), ("elbowR", "wristR")]


def fingers(n, wrist, direction, fan_axis, length, fan=70, curl=(0, 0, 0)):
    """Four long jointed fingers fanned around fan_axis (degrees across the hand), curling toward curl."""
    from mathutils import Matrix
    w = Vector(J[wrist][:3])
    d0 = Vector(direction).normalized()
    for k in range(4):
        ang = math.radians((k - 1.5) / 1.5 * fan / 2)
        d = (Matrix.Rotation(ang, 3, Vector(fan_axis)) @ d0).normalized()
        ln = length * (0.82, 1.0, 0.96, 0.78)[k]
        base = w + d * 0.06
        knuckle = base + d * ln * 0.45
        mid = knuckle + (d + Vector(curl) * 0.6).normalized() * ln * 0.32
        tip = mid + (d + Vector(curl) * 1.4).normalized() * ln * 0.25
        J[f"{n}f{k}a"] = (*base, 0.019)
        J[f"{n}f{k}b"] = (*knuckle, 0.014)
        J[f"{n}f{k}m"] = (*mid, 0.011)
        J[f"{n}f{k}c"] = (*tip, 0.006)
        E.extend([(wrist, f"{n}f{k}a"), (f"{n}f{k}a", f"{n}f{k}b"), (f"{n}f{k}b", f"{n}f{k}m"),
                  (f"{n}f{k}m", f"{n}f{k}c")])


# left hand dangles, fingers fanned toward the camera and hooked; right hand splays up the wall tiles
fingers("L", "wristL", (-0.05, -0.1, -1), (0, 1, 0), 0.32, fan=50, curl=(0, -0.6, 0))
fingers("R", "wristR", (0.2, 0.25, 0.95), (1, 0, 0), 0.32, fan=85, curl=(0.4, 0, 0))
# hand on the wall: pull the fingertips onto the tile plane
for k in range(4):
    for seg in "bmc":
        x, y, z, r = J[f"Rf{k}{seg}"]
        J[f"Rf{k}{seg}"] = (min(x, W - fx - 0.02), y, z, r)

# gaunt limbs: knobby joints, wasted muscle between them
LIMB = ("hip", "knee", "ankle", "shoulder", "elbow", "wrist")
E2 = []
for a, b in E:
    if a.rstrip("LR") in LIMB and b.rstrip("LR") in LIMB:
        pa, pb = Vector(J[a][:3]), Vector(J[b][:3])
        for t, k in ((0.3, 0.8), (0.62, 0.68)):
            m = f"{a}_{b}_{t}"
            J[m] = (*(pa.lerp(pb, t)), k * min(J[a][3], J[b][3]))
        E2 += [(a, f"{a}_{b}_0.3"), (f"{a}_{b}_0.3", f"{a}_{b}_0.62"), (f"{a}_{b}_0.62", b)]
    else:
        E2.append((a, b))
E = E2

names = list(J)
idx = {n: i for i, n in enumerate(names)}
body = mesh_obj("Figure", [(fx + J[n][0], fy + J[n][1], J[n][2]) for n in names], [])
body.data.from_pydata([], [], []) if False else None
me = body.data
me.edges.add(len(E))
for i, (a, b) in enumerate(E):
    me.edges[i].vertices = (idx[a], idx[b])
me.update()
sk = body.modifiers.new("Skin", "SKIN")
for i, n in enumerate(names):
    me.skin_vertices[0].data[i].radius = (J[n][3], J[n][3])
me.skin_vertices[0].data[idx["pelvis"]].use_root = True
sub = body.modifiers.new("Sub", "SUBSURF")
sub.levels = sub.render_levels = 2
body.data.materials.append(M_SKIN)
for p in body.data.polygons:
    p.use_smooth = True
# rib/spine ridges: a displace modifier with a fine noise so the torso isn't a smooth tube
tex = bpy.data.textures.new("Ribs", "CLOUDS")
tex.noise_scale = 0.05
dsp = body.modifiers.new("Disp", "DISPLACE")
dsp.texture = tex
dsp.strength = 0.012
# two faint pinpoint eyes, under the brow, looking down at the camera
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.009, location=(fx + 0.07 + s * 0.036, fy - 0.545, 2.2))
    eye = bpy.context.active_object
    eye.data.materials.append(M_EYE)
# the jaw hangs open: a dark slit of a mouth
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, location=(fx + 0.055, fy - 0.545, 2.1))
mouth = bpy.context.active_object
mouth.scale = (0.9, 0.5, 1.6)
mouth.data.materials.append(plain_mat("Mouth", (0.0, 0.0, 0.0), 0.9))

# ---------------------------------------------------------------- air: damp haze
bpy.ops.mesh.primitive_cube_add(location=(0, L / 2, H / 2 + 0.6))
fog = bpy.context.active_object
fog.scale = (W * 1.5, L / 2 + 6, H / 2 + 1.0)
vm = bpy.data.materials.new("Haze")
nt, out = nodes(vm)
pv = nt.nodes.new("ShaderNodeVolumePrincipled")
pv.inputs["Density"].default_value = 0.014
pv.inputs["Anisotropy"].default_value = 0.45
pv.inputs["Color"].default_value = (0.85, 0.9, 0.86, 1)
link(nt, pv.outputs[0], out.inputs["Volume"])
fog.data.materials.append(vm)

world = bpy.data.worlds.new("Night")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.002, 0.003, 0.006, 1)
bg.inputs["Strength"].default_value = 1.0

# ---------------------------------------------------------------- camera: low, as if you just bent to pick up the phone
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 38
cam_data.dof.use_dof = True
cam_data.dof.focus_distance = 9.4
cam_data.dof.aperture_fstop = 2.2
cam = bpy.data.objects.new("Cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (-0.55, -0.2, 0.42)
target = Vector((0.1, 10.0, 1.5))
q = (target - cam.location).to_track_quat("-Z", "Y")
cam.rotation_euler = (q @ Quaternion((0, 0, 1), math.radians(-3))).to_euler()   # a slight uneasy roll

# ---------------------------------------------------------------- render
sc.render.engine = "CYCLES"
cy = sc.cycles
cy.device = "CPU"
cy.samples = SAMPLES
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces = 8
cy.volume_bounces = 1
cy.volume_step_rate = 2.0
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.sample_clamp_indirect = 4.0
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.resolution_percentage = SCALE
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = -0.2
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = OUT
if not globals().get("BUILD_ONLY"):     # scenes/horror_pov.py reuses this set
    bpy.ops.render.render(write_still=True)
    print("wrote", OUT)
