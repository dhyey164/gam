"""H1 "The Last House on My Route": the final scene (stage 3 styleframes, stage 4 local render).

The Modeller's set (library/h1/H1_LastHouse.blend: geometry, materials, hands, props and the approved blockout v3
body-cam, all keyed) plus what the 3D artist adds on top:
  * lights at the 17 LIGHT_* empties, a teal night world with a thin haze, and the light cues of the story
    (the porch light coming on by itself, the windows lighting up one by one while we look back from the van);
  * FX at the 21 FX_* empties: rain, windscreen drops, steam off the plates / pot / fifth plate, blue burner flames,
    hall dust, porch moths, drips, dust falling down the stairs, our breath fogging in the cold house.
Timing is the approved blockout's (scenes/h1_bodycam_v1.T / v2 seconds), so every cue lands on its words.

    blender -b -P scenes/h1_final.py -- --out out/h1/final50 --scale 50            (frames)
    blender -b -P scenes/h1_final.py -- --stills 20,100,... --out out/h1/sf         (styleframes)
    blender -b -P scenes/h1_final.py -- --blend out/h1/H1_final.blend               (save the lit scene)
"""
import argparse
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h1_bodycam_v1 as v1  # noqa: E402

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SET = os.path.join(ROOT, "library/h1/H1_LastHouse.blend")
FPS, FRAMES = v1.FPS, v1.FRAMES
CUT = v1.CUT
T = v1.T                                # script seconds (60 s take) -> frame of the 44.2 s cut
HIDE = (1e-4, 1e-4, 1e-4)
F, B, Z0 = v1.F, v1.B, v1.Z0
_RENDER = {}


def sec(t):                             # seconds on the 44.2 s cut -> frame
    return int(round(t * FPS)) + 1


def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ keys
def key(o, path, f, val, interp="BEZIER", index=-1):
    if isinstance(val, (tuple, list, Vector)):
        setattr(o, path, tuple(val))
    elif path:
        setattr(o, path, val)
    o.keyframe_insert(path, frame=f, index=index)
    ad = o.animation_data if hasattr(o, "animation_data") else None
    if ad and ad.action:
        from toonreel.toon import action_fcurves
        for fc in action_fcurves(ad.action):
            if fc.data_path == path:
                for k in fc.keyframe_points:
                    if abs(k.co.x - f) < 0.5:
                        k.interpolation = interp


def ksock(sock, f, val, interp="LINEAR", owner=None):
    """key a node socket's default value (material emission, volume density)"""
    sock.default_value = val
    sock.keyframe_insert("default_value", frame=f)
    tree = owner
    if tree is not None and tree.animation_data and tree.animation_data.action:
        from toonreel.toon import action_fcurves
        for fc in action_fcurves(tree.animation_data.action):
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 0.5:
                    k.interpolation = interp


def kscale(o, f, s, interp="BEZIER"):
    key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), interp)


def bake(o, f0, f1, step=1, loc=None, rot=None, scl=None):
    for f in list(range(f0, f1 + 1, step)) + ([f1] if (f1 - f0) % step else []):
        if loc:
            key(o, "location", f, tuple(loc(f)), "LINEAR")
        if rot:
            key(o, "rotation_euler", f, tuple(rot(f)), "LINEAR")
        if scl:
            s = scl(f)
            key(o, "scale", f, s if isinstance(s, tuple) else (s, s, s), "LINEAR")


# ------------------------------------------------------------------ geometry helpers
def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def mesh_obj(name, verts, faces, m=None, col="ZF_FX"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    coll(col).objects.link(o)
    if m:
        me.materials.append(m)
    return o


def blob(name, r, m, seed=0, seg=10, ring=7, sz=0.75):
    """a lumpy little cloud (each one a different shape, C18): a sphere pushed in and out by a few lobes"""
    rr = random.Random(seed)
    lobes = [(Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.6, 1))).normalized(), rr.uniform(0.12, 0.3))
             for _ in range(4)]
    v, f = [], []
    for i in range(ring + 1):
        th = math.pi * i / ring
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
            k = 1.0 + sum(a * max(0.0, d.dot(n)) ** 3 for n, a in lobes)
            v.append((r * k * d.x, r * k * d.y, r * k * d.z * sz))
    for i in range(ring):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            f.append((a, b, b + seg, a + seg))
    return mesh_obj(name, v, f, m)


def puff(name, loc, f0, m, r=0.05, rise=0.25, life=40, seed=0, drift=(0.04, 0.0)):
    """a cloud of dust, steam or breath: swells from nothing as it lifts, then thins out and is gone (C1, C10)"""
    o = blob(name, r, m, seed=seed)
    x, y, z = loc
    bake(o, max(1, f0 - 2), f0 + life + 2, 2,
         loc=lambda f: (x + drift[0] * math.sin(max(0, f - f0) * 0.11), y + drift[1] * smooth01((f - f0) / life),
                        z + rise * smooth01((f - f0) / life) ** 0.7),
         scl=lambda f: HIDE if f <= f0 or f >= f0 + life else
         max(1e-4, math.sin(math.pi * (f - f0) / life) ** 0.8 * (0.6 + 0.6 * (f - f0) / life)))
    kscale(o, 1, HIDE, "CONSTANT")
    o["qa_ghost"] = True
    return o


def emit_socket(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n.inputs["Emission Strength"], n.inputs["Emission Color"]
        if n.type == "EMISSION":
            return n.inputs["Strength"], n.inputs["Color"]
    raise KeyError(m.name)


def own_material(o, slot_name):
    """give one object its own copy of a shared material (the bulbs share EMIT_bulb; each lamp switches alone)"""
    for s in o.material_slots:
        if s.material and s.material.name == slot_name:
            m = s.material.copy()
            m.name = f"{slot_name}_{o.name}"
            s.link = "OBJECT"
            s.material = m
            return m
    raise KeyError(slot_name)


# ------------------------------------------------------------------ FX materials (C18: no flat colours)
def _nodes(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


def mat_volume(name, rgb, density, noise_scale=6.0, aniso=0.3, emit=0.0):
    """a soft cloud: Principled Volume whose density is noise x a round falloff (generated coords): lumpy, gradient,
    thick in the middle and gone at the edge"""
    m, nt, out = _nodes(name)
    L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    L.new(tc.outputs["Generated"], sub.inputs[0])
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    L.new(sub.outputs[0], ln.inputs[0])
    fall = nt.nodes.new("ShaderNodeMapRange")
    fall.inputs["From Min"].default_value, fall.inputs["From Max"].default_value = 0.5, 0.1
    L.new(ln.outputs["Value"], fall.inputs["Value"])
    lift = nt.nodes.new("ShaderNodeMapRange")                     # noise 0.35..0.75 -> 0..1 (wispy)
    lift.inputs["From Min"].default_value, lift.inputs["From Max"].default_value = 0.35, 0.72
    L.new(noise.outputs["Fac"], lift.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    L.new(fall.outputs["Result"], mul.inputs[0])
    L.new(lift.outputs["Result"], mul.inputs[1])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = density
    L.new(mul.outputs[0], dens.inputs[0])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*rgb, 1)
    vol.inputs["Anisotropy"].default_value = aniso
    L.new(dens.outputs[0], vol.inputs["Density"])
    if emit:
        vol.inputs["Emission Strength"].default_value = emit
        vol.inputs["Emission Color"].default_value = (*rgb, 1)
    L.new(vol.outputs[0], out.inputs["Volume"])
    m.diffuse_color = (*rgb, 1)
    return m


def mat_glow(name, c0, c1, strength, alpha=1.0, axis="Z", noise=0.0):
    """an emissive gradient along the object (flame: hot base -> deep tip; rain: a bright head fading up the streak),
    mixed with transparency"""
    m, nt, out = _nodes(name)
    L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c0, 1)
    ramp.color_ramp.elements[1].color = (*c1, 0)
    L.new(sep.outputs[axis], ramp.inputs["Fac"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    L.new(ramp.outputs["Color"], em.inputs["Color"])
    a = nt.nodes.new("ShaderNodeMath")
    a.operation = "MULTIPLY"
    a.inputs[1].default_value = alpha
    L.new(ramp.outputs["Alpha"], a.inputs[0])
    if noise:
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = noise
        L.new(tc.outputs["Object"], nz.inputs["Vector"])
        a2 = nt.nodes.new("ShaderNodeMath")
        a2.operation = "MULTIPLY"
        L.new(a.outputs[0], a2.inputs[0])
        L.new(nz.outputs["Fac"], a2.inputs[1])
        a = a2
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    L.new(a.outputs[0], mix.inputs["Fac"])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    m.diffuse_color = (*c0, 1)
    return m


def mat_solid(name, rgb, rough=0.5, var=0.15, scale=40.0, trans=0.0, ior=1.33, rim=0.0):
    """a small solid FX bit (drop, moth, mote): principled with a noise-varied colour and an optional fresnel rim"""
    m, nt, out = _nodes(name)
    L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*(c * (1 - var) for c in rgb), 1)
    ramp.color_ramp.elements[1].color = (*(min(1, c * (1 + var)) for c in rgb), 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = rough
    p.inputs["IOR"].default_value = ior
    p.inputs["Transmission Weight"].default_value = trans
    L.new(ramp.outputs["Color"], p.inputs["Base Color"])
    if rim:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.35
        rm = nt.nodes.new("ShaderNodeMath")
        rm.operation = "MULTIPLY"
        rm.inputs[1].default_value = rim
        L.new(lw.outputs["Facing"], rm.inputs[0])
        p.inputs["Emission Color"].default_value = (0.75, 0.9, 1.0, 1)
        L.new(rm.outputs[0], p.inputs["Emission Strength"])
    L.new(p.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*rgb, 1)
    return m



# ------------------------------------------------------------------ set fixes (C2: >= 5 mm between coplanar faces)
def _faces(o, dg):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    M = o.matrix_world
    N = M.to_3x3().inverted_safe().transposed()
    out = []
    for p in me.polygons:
        n = (N @ p.normal).normalized()
        out.append((n, [M @ me.vertices[i].co for i in p.vertices], (M @ p.center)))
    ev.to_mesh_clear()
    return out


def shared_normals(a, b, tol=0.0025):
    """the face normals along which meshes a and b have coplanar, overlapping faces (the z-fight test of toonreel.qa)"""
    dg = bpy.context.evaluated_depsgraph_get()
    fa, fb = _faces(a, dg), _faces(b, dg)
    keys = set()
    for n1, vs1, c1 in fa:
        if n1.z < -0.9:
            continue                        # (downward faces sit on something: never seen, as in the QA test)
        k1 = (round(n1.x * 40), round(n1.y * 40), round(n1.z * 40))
        d1 = n1.dot(c1)
        for n2, vs2, c2 in fb:
            if (round(n2.x * 40), round(n2.y * 40), round(n2.z * 40)) != k1 or abs(n2.dot(c2) - d1) > tol:
                continue
            if max(abs(n1.dot(v) - d1) for v in vs2) > 2 * tol:
                continue
            nk = Vector(k1).normalized()
            t1 = nk.cross(Vector((0, 0, 1))) if abs(nk.z) < 0.9 else nk.cross(Vector((0, 1, 0)))
            t1.normalize()
            t2 = nk.cross(t1)
            u1 = [(v.dot(t1), v.dot(t2)) for v in vs1]
            u2 = [(v.dot(t1), v.dot(t2)) for v in vs2]
            ov = [min(max(u[j] for u in u1), max(u[j] for u in u2)) - max(min(u[j] for u in u1), min(u[j] for u in u2))
                  for j in range(2)]
            if min(ov) > 0.01:
                keys.add(k1)
    return [Vector(k).normalized() for k in keys]


def squeeze(o, axis, by):
    """shrink an object along a world axis about its bounding-box centre (both end faces tuck in by by/2)"""
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    c = sum(bb, Vector()) / 8
    ext = max(v[axis] for v in bb) - min(v[axis] for v in bb)
    s = [1.0, 1.0, 1.0]
    s[axis] = (ext - by) / ext
    S = Matrix.Diagonal((*s, 1.0))
    o.matrix_world = Matrix.Translation(c) @ S @ Matrix.Translation(-c) @ o.matrix_world


def seat_on(o, supports, clear=0.002, slide=(0.0, 0.01, 0.02, 0.03, 0.04), tilts=range(-24, 25, 3)):
    """rest a loose prop (a slice of bread) on what holds it (plate, stew) instead of through it (C30, review
    rmxvq7rrn): slide it in toward the plate's centre, tilt it about its tangent axis and drop it until its lowest
    point sits `clear` above the support surface under it. Picks the lowest resting pose that stays on the plate."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    V, P = [], []
    for s in supports:
        se = s.evaluated_get(dg)
        me = se.to_mesh()
        k = len(V)
        V += [se.matrix_world @ v.co for v in me.vertices]
        P += [[k + i for i in p.vertices] for p in me.polygons]
        se.to_mesh_clear()
    bvh = BVHTree.FromPolygons(V, P)
    c0 = sum(V, Vector()) / len(V)                     # the plate's centre
    W = [o.matrix_world @ v.co for v in o.data.vertices]
    cb = sum(W, Vector()) / len(W)
    u = Vector((cb.x - c0.x, cb.y - c0.y, 0)).normalized()
    t = Vector((0, 0, 1)).cross(u)

    def below(p):
        hit = bvh.ray_cast(Vector((p.x, p.y, p.z + 0.5)), Vector((0, 0, -1)))
        return hit[0].z if hit[0] is not None else None

    best = None
    for s in slide:
        for a in tilts:
            R = (Matrix.Translation(cb - u * s) @ Matrix.Rotation(math.radians(a), 4, t) @ Matrix.Translation(-cb))
            Q = [R @ w for w in W]
            zs = [(q, below(q)) for q in Q]
            under = [(q, z) for q, z in zs if z is not None]
            if len(under) < 0.6 * len(Q):              # most of it must be over the plate (no balancing on the rim)
                continue
            lift = max(z + clear - q.z for q, z in under)
            Rz = Matrix.Translation((0, 0, lift)) @ R
            cz = (Rz @ cb).z
            if best is None or cz < best[0] - 1e-4:
                best = (cz, Rz, s, a)
    _, Rz, s, a = best
    if o.data.users > 1:                               # the four basement slices share one mesh
        o.data = o.data.copy()
    mw = o.matrix_world
    o.data.transform(mw.inverted() @ Rz @ mw)
    o.data.update()
    return s, a


# (mover, [others], sign x 6 mm along the shared normals: +1 out in front of the other face, -1 tucked behind it)
UNFIGHT = [
    ("Z2_dust_layer", ["kit_floor"], 1), ("hatch_frame", ["kit_floor"], 2),
    ("base_clock_dial", ["base_clock_case"], 1), ("kit_clock_dial", ["kit_clock_case"], 1),
    ("base_counter_carcass", ["base_skirting"], -1), ("kit_counter_carcass", ["kit_skirting"], -1),
    ("base_counter_sink_bowl", ["base_counter_top"], -1), ("kit_counter_sink_bowl", ["kit_counter_top"], -1),
    ("stairs_treads", ["base_floor"], 1),
    ("base_stove", ["base_splashback"], -1, "base_stove_body"), ("kit_stove", ["kit_splashback"], -1, "kit_stove_body"),
    ("base_stove_drip_pans", ["base_stove_body"], 1), ("kit_stove_drip_pans", ["kit_stove_body"], 1),
    ("corridor_pipes", ["base_wall_N"], -1), ("corridor_tube_batten", ["corridor_wall_E"], -1),
    ("corridor_hose_bracket", ["corridor_wall_E"], -1),
    ("door_front_hardware", ["door_front"], -1), ("door_letter_flap", ["door_front"], 1),
    ("gas_meter_housing", ["house_siding_front"], 1),
    ("porch_deck", ["ground_lawn_2"], 1), ("house_foundation", ["porch_deck"], -1),
    ("hall_wall_front_in", ["house_facade"], 1),
    ("hall_wall_E", ["kit_wall_S"], -1), ("hall_wall_W", ["kit_wall_S"], -1),
    ("house_corner_boards", ["house_facade"], -1),
    ("kit_night_card", ["house_side_W"], -1),
    ("house_trim", ["house_siding_front"], -1), ("porch_posts_roof", ["house_siding_front"], 1),
    ("kit_window_frame", ["kit_splashback"], -1),
    ("meter_reader_screen", ["meter_reader_body"], 1),
    ("van_doorcard_L", ["van_body"], 1), ("van_doorcard_R", ["van_body"], 1),
    ("van_speaker_L", ["van_doorcard_L"], 1), ("van_speaker_R", ["van_doorcard_R"], 1),
    ("base_joists", ["base_wall_E"], -1), ("side_room_walls_N", ["kit_wall_S"], -1),
] + [(f"window_glass_{i}", ["house_trim"], -1) for i in range(1, 6)]
SQUEEZE = [("base_joists", 1, 0.012), ("door_sill", 0, 0.012), ("side_room_walls_N", 1, 0.012)] + \
    [(f"window_glass_{i}", 0, 0.012) for i in range(1, 6)]


# ------------------------------------------------------------------ the scene
class Scene:
    def build(self):
        bpy.ops.wm.open_mainfile(filepath=SET)
        scene = bpy.context.scene
        setup_render(scene, **_RENDER)
        scene.frame_start, scene.frame_end = 1, FRAMES
        self.cam = scene.camera                          # CAM_bodycam_v3: the approved blockout v3 body-cam
        self.M = {}
        for f in range(1, FRAMES + 1):
            scene.frame_set(f)
            self.M[f] = self.cam.matrix_world.copy()
        scene.frame_set(1)
        self.O = bpy.data.objects
        self.set_fixes()
        self.body()
        self.hold_plan()
        self.materials()
        self.world()
        self.lights()
        self.cues()
        self.rain()
        self.windscreen()
        self.steam()
        self.flames()
        self.motes()
        self.moths()
        self.drips()
        self.dust()
        self.breaths()

    def set_fixes(self):
        """the set as delivered has coplanar faces between objects (C2); tuck each one 6 mm in front of / behind the
        other (or shrink its ends in), and lift the back lawn out of the corridor ceiling (reported to the Modeller)"""
        O = self.O
        scene = bpy.context.scene
        moved = []
        scene.frame_set(40)
        for name, axis, by in SQUEEZE:
            squeeze(O[name], axis, by)
        for _pass in range(3):                     # a move can uncover a second shared plane (a wall's top): repeat
            n0 = len(moved)
            for row in UNFIGHT:
                mover, others, sign = row[:3]
                probe = O[row[3]] if len(row) > 3 else O[mover]
                for f in (40, 1300):
                    scene.frame_set(f)
                    ns = []
                    for b in others:
                        for n in shared_normals(probe, O[b]):
                            if all((n - m).length > 1e-3 for m in ns):
                                ns.append(n)
                    if ns:
                        d = sum((n * 0.006 * sign for n in ns), Vector())
                        o = O[mover]
                        o.matrix_world = Matrix.Translation(d) @ o.matrix_world
                        moved.append((mover, f, tuple(round(x, 4) for x in d)))
                        break
            if len(moved) == n0:
                break
        # the back lawn slab hung 30 cm down into the corridor (its underside was the corridor's ceiling and hid the
        # tube): it now sits on top of the corridor roof (3.00-3.11 m, behind the house, never in shot)
        lw = O["ground_lawn_3"]
        lw.matrix_world = (Matrix.Translation((0, 0, 3.0)) @ Matrix.Diagonal((1, 1, 0.11 / 0.3, 1)) @
                           Matrix.Translation((0, 0, -2.7)) @ lw.matrix_world)
        scene.frame_set(1)
        self.fixes = moved
        # the bread on each plate cut through the plate's rim (review rmxvq7rrn): rest it on the plate and stew
        for n in [o.name for o in bpy.data.objects if o.name.endswith("_bread")]:
            base = n[:-len("bread")]
            sup = [O[base + k] for k in ("plate", "stew", "chunks") if base + k in O]
            moved.append((n, "seated", seat_on(O[n], sup)))
        print("set fixes:", moved)

    def body(self):
        """the hands, sleeves, torch, plan and reader are the camera person's own body and kit (C29): QA treats them
        as the character, not the set (the camera can't 'enter' its own hand; a sleeve under the boots isn't a floor)"""
        for c in ("FP_Hands",):
            for o in bpy.data.collections[c].all_objects:
                o["qa_body"] = True
        for n in ("meter_reader_body", "meter_reader_screen", "floor_plan"):
            self.O[n]["qa_body"] = True

    def E(self, name):
        return self.O[name].matrix_world.translation.copy()

    # ---- FX materials
    def materials(self):
        self.m_steam = mat_volume("FX_steam", (0.92, 0.93, 0.95), 60.0, noise_scale=40.0)
        self.m_breath = mat_volume("FX_breath", (0.85, 0.9, 0.95), 35.0, noise_scale=30.0)
        self.m_dust = mat_volume("FX_dust", (0.62, 0.57, 0.5), 45.0, noise_scale=25.0)
        self.m_rain = mat_glow("FX_rain", (0.75, 0.88, 0.95), (0.45, 0.6, 0.7), 0.9, alpha=0.55, axis="Z", noise=3.0)
        self.m_flame = mat_glow("FX_flame_blue", (0.55, 0.8, 1.0), (0.05, 0.15, 1.0), 9.0, axis="Z")
        self.m_drop = mat_solid("FX_drop", (0.55, 0.65, 0.7), rough=0.04, var=0.1, trans=0.6, rim=1.2)
        self.m_moth = mat_solid("FX_moth", (0.62, 0.55, 0.42), rough=0.8, var=0.3, scale=90.0)
        self.m_mote = mat_glow("FX_mote", (0.95, 0.9, 0.8), (0.8, 0.75, 0.65), 0.35, alpha=0.9, axis="Z")

    # ---- night: a deep teal sky with a thin wet haze; a teal moon (the brief: teal ambient)
    def world(self):
        scene = bpy.context.scene
        w = bpy.data.worlds.new("H1_night")
        scene.world = w
        w.use_nodes = True
        nt = w.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputWorld")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        ramp = nt.nodes.new("ShaderNodeValToRGB")                # horizon glow (sodium-lit cloud) -> deep teal zenith
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.07, 0.085, 0.08, 1)
        ramp.color_ramp.elements[1].position = 0.55
        ramp.color_ramp.elements[1].color = (0.012, 0.03, 0.06, 1)
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = 1.0
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
        nt.links.new(bg.outputs[0], out.inputs["Surface"])
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")         # wet air: light shafts from the torch and the bulbs
        vol.inputs["Color"].default_value = (0.68, 0.8, 0.95, 1)
        vol.inputs["Density"].default_value = 0.018
        vol.inputs["Anisotropy"].default_value = 0.45
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
        # the moon (review rmxvq7rrn: "moon light to see the house"). A sun lamp can't do it: EEVEE treats the world
        # volume (the wet-air haze) as infinite and absorbs all sun and sky light, so the old sun lit nothing. The
        # moon is a big, cold area light high over the street behind the van, raking the house front (the van's roof
        # and body keep it out of the cab); its scatter is the blue moonlit rain in front of the house.
        moon_at, house = Vector((-4.0, -16.0, 14.0)), Vector((0.0, -2.0, 6.0))
        moon = self.light("L_moon", "AREA", moon_at, (0.55, 0.7, 1.0), MOON_W, size=(8.0, 8.0), aim=house - moon_at)
        moon.data.volume_factor = 0.45                   # a cold sheen in the rain, not a wall of fog
        # at the door the moon stays low under the cloud (the torch leads); after the time jump to the van (the hard
        # cut) the cloud has cleared and the moon shows the whole house front for the look-back
        self.lit(moon, 1, MOON_W * 0.4, "CONSTANT")
        self.lit(moon, CUT - 1, MOON_W * 0.4, "CONSTANT")
        self.lit(moon, CUT, MOON_W, "CONSTANT")

    def light(self, name, kind, at, rgb, energy, size=0.05, parent=None, aim=None, col="ZL_Lights"):
        ld = bpy.data.lights.new(name, kind)
        ld.color = rgb
        ld.energy = energy
        if kind in ("POINT", "SPOT"):
            ld.shadow_soft_size = size
        elif kind == "AREA":
            ld.shape = "RECTANGLE"
            ld.size, ld.size_y = size if isinstance(size, tuple) else (size, size)
        o = bpy.data.objects.new(name, ld)
        coll(col).objects.link(o)
        M = Matrix.Translation(at)
        if aim is not None:
            M = M @ aim.to_track_quat("-Z", "Y").to_matrix().to_4x4()
        o.matrix_world = M
        if parent is not None:
            o.parent = parent
            o.matrix_parent_inverse = parent.matrix_world.inverted()
        return o

    def lit(self, name, f, e, interp="LINEAR"):
        ld = bpy.data.lights[name] if isinstance(name, str) else name.data
        ld.energy = e
        ld.keyframe_insert("energy", frame=f)
        from toonreel.toon import action_fcurves
        for fc in action_fcurves(ld.animation_data.action):
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 0.5:
                    k.interpolation = interp

    # ---- the floor plan is pinched at its corner, thumb in front and fingers behind (review rmxvtv347, ref photo)
    def hold_plan(self):
        """the sheet used to float through the hand (C30). GRIP_OFF is the sheet's pose in the hand bone's frame,
        found by tools/h1_grip_search.py: no hand triangle intersects the sheet, the thumb pad sits 0.7 mm in front
        of it and the index/middle fingertips 0.8 mm behind it. The sheet now rides the hand bone every frame it shows."""
        from toonreel.toon import action_fcurves
        scene = bpy.context.scene
        fp, rig = self.O["floor_plan"], self.O["rig_hand.R"]
        off = Matrix(GRIP_OFF)
        shown = [f for f in range(600, CUT) if (scene.frame_set(f) or True) and fp.scale[0] > 1e-3]
        f0, f1 = shown[0] - 2, shown[-1] + 2
        # the fingers hold the pinch pose of frame 700 for the whole time the sheet shows, easing in and out of the
        # rig's own animation over 6 frames on either side (C10)
        fingers = [pb for pb in rig.pose.bones if pb.name.startswith(("thumb", "index", "middle", "ring", "pinky"))]
        scene.frame_set(700)
        grip = {pb.name: (pb.rotation_mode, tuple(pb.rotation_quaternion), tuple(pb.rotation_euler)) for pb in fingers}
        edge = {}
        for f in (f0 - 6, f1 + 6):
            scene.frame_set(f)
            edge[f] = {pb.name: (tuple(pb.rotation_quaternion), tuple(pb.rotation_euler)) for pb in fingers}
        ract = rig.animation_data.action
        names = {f'pose.bones["{pb.name}"]' for pb in fingers}
        for fc in action_fcurves(ract):
            if fc.data_path.rsplit(".", 1)[0] in names and fc.data_path.endswith(("rotation_quaternion", "rotation_euler")):
                for k in [k for k in fc.keyframe_points if f0 - 6 <= k.co.x <= f1 + 6][::-1]:
                    fc.keyframe_points.remove(k)
        for pb in fingers:
            mode, q, e = grip[pb.name]
            path = "rotation_quaternion" if mode == "QUATERNION" else "rotation_euler"
            for f, val in ((f0 - 6, edge[f0 - 6][pb.name]), (f0, (q, e)), (f1, (q, e)), (f1 + 6, edge[f1 + 6][pb.name])):
                pb.rotation_quaternion, pb.rotation_euler = val
                pb.keyframe_insert(path, frame=f)
        for fc in action_fcurves(ract):
            if fc.data_path.rsplit(".", 1)[0] in names:
                for k in fc.keyframe_points:
                    if f0 - 6 <= k.co.x <= f1 + 6:
                        k.interpolation = "BEZIER"
        # the pinched point (3 cm in from the sheet's corner): it stays in the fingers while the folded sheet opens
        # (its x scale eases 0.5 -> 1), so the sheet unfolds out of the hand instead of shrinking away from it
        lo, hi = Vector(fp.bound_box[0]), Vector(fp.bound_box[6])
        cn, cen = Vector((hi.x, lo.y, 0)), Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 0))
        held = cn + (cen - cn).normalized() * 0.03 * 1.41
        poses = {}
        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            P = rig.matrix_world @ rig.pose.bones["hand.R"].matrix @ off
            sc = Vector(fp.scale)
            R = P.to_3x3().normalized()
            pin = P @ held
            loc = pin - R @ Vector((held.x * sc.x, held.y * sc.y, held.z * sc.z))
            poses[f] = Matrix.Translation(loc) @ R.to_4x4()
        act = fp.animation_data.action
        for fc in action_fcurves(act):
            if fc.data_path in ("location", "rotation_euler"):
                for k in [k for k in fc.keyframe_points if f0 <= k.co.x <= f1][::-1]:
                    fc.keyframe_points.remove(k)
        fp.rotation_mode = "XYZ"
        prev = None
        for f in range(f0, f1 + 1):
            loc, rot, _ = poses[f].decompose()
            e = rot.to_euler("XYZ", prev) if prev else rot.to_euler("XYZ")
            prev = e
            fp.location, fp.rotation_euler = loc, e
            fp.keyframe_insert("location", frame=f)
            fp.keyframe_insert("rotation_euler", frame=f)
        for fc in action_fcurves(act):
            if fc.data_path in ("location", "rotation_euler"):
                for k in fc.keyframe_points:
                    if f0 <= k.co.x <= f1:
                        k.interpolation = "LINEAR"
        scene.frame_set(1)

    # ---- one light at each LIGHT_ empty (17)
    def lights(self):
        O, E = self.O, self.E
        scene = bpy.context.scene
        SODIUM, WARM, TEAL, RED = (1.0, 0.56, 0.24), (1.0, 0.74, 0.5), (0.45, 0.78, 0.82), (1.0, 0.12, 0.05)
        TORCH = (0.74, 0.86, 1.0)
        # torch: held in the left hand just under the lens and pointed where we look (C29: the light is ours; the
        # modelled torch sits out of frame low-left)
        scene.frame_set(1)
        cm = self.M[1]
        at = cm @ Vector((-0.14, -0.16, -0.1))
        aim = (cm @ Vector((0.0, -0.25, -3.0))) - at
        # a cold LED torch (review rmxvq7rrn, flashlight ref): blue-white, its beam visible in the wet air
        self.torch = self.light("L_torch", "SPOT", at, TORCH, 60.0, size=0.02, aim=aim, parent=self.cam)
        self.torch.data.spot_size = math.radians(80)
        self.torch.data.spot_blend = 0.75
        self.torch.data.volume_factor = 2.2
        # its colour bleed: the beam bounces off whatever it hits and washes the room around it in a soft blue
        # (a broad dim fill a metre ahead of the lens, moving with the torch and keyed with it in cues())
        self.bleed = self.light("L_torch_bleed", "POINT", cm @ Vector((0.0, -0.15, -1.1)), (0.32, 0.5, 1.0), 9.0,
                                size=0.9, parent=self.cam)
        self.bleed.data.volume_factor = 0.0
        # porch bulb: dead (it comes on by itself while we look back from the van, cues())
        self.porch = self.light("L_porch_bulb", "POINT", E("LIGHT_porch_bulb"), SODIUM, 0.0, size=0.03,
                                parent=O["LIGHT_porch_bulb"])
        # the windows: off until the look-back (cues()); each an area light facing the street + its glass glow
        self.windows = []
        for i in range(1, 6):
            o = self.light(f"L_window_{i}", "AREA", E(f"LIGHT_window_{i}") + Vector((0, 0.25, 0)), WARM, 0.0,
                           size=(1.0, 1.2), aim=Vector((0, -1, 0)))
            self.windows.append(o)
        # side room: red / sodium spill out of the half-open door (Goretz ref)
        self.light("L_side_room_spill", "POINT", E("LIGHT_side_room_spill"), (1.0, 0.3, 0.1), 18.0, size=0.2)
        # the kitchen window: cold moonlight in a slab across the dusty floor
        self.light("L_kit_window_moon", "AREA", E("LIGHT_kit_window_moon"), TEAL, 45.0, size=(0.9, 1.1),
                   aim=Vector((1.0, 0.0, -0.45)))
        # dead fittings upstairs (the house has been empty six years): no light
        # stairs and the basement: someone lives down there (warm, sodium; a blue flame; one cold tube)
        self.light("L_stair_bulb", "POINT", E("LIGHT_stair_bulb"), SODIUM, 30.0, size=0.03, parent=O["LIGHT_stair_bulb"])
        self.light("L_base_ceiling", "POINT", E("LIGHT_base_ceiling_fitting"), WARM, 260.0, size=0.04,
                   parent=O["LIGHT_base_ceiling_fitting"])
        # the lamp's shade throws a tight pool on the table; a soft bounce off the warm ceiling fills the rest of the
        # room, so the pulled-out chair (34 s) reads in the warm light, not in the dark
        self.light("L_base_bounce", "AREA", E("LIGHT_base_ceiling_fitting") + Vector((0.6, 0.2, 0.45)), WARM, 140.0,
                   size=(2.6, 2.6), aim=Vector((0, 0, -1)))
        self.flame_light = self.light("L_base_stove_flame", "POINT", E("LIGHT_base_stove_flame"), (0.3, 0.5, 1.0),
                                      6.0, size=0.15)
        self.tube = self.light("L_corridor_tube", "AREA", E("LIGHT_corridor_tube") + Vector((0, 0, -0.06)),
                               (0.78, 0.95, 1.0), 40.0, size=(0.08, 1.2), aim=Vector((0, 0, -1)), parent=O["LIGHT_corridor_tube"])
        self.light("L_corridor_end_spill", "POINT", E("LIGHT_corridor_end_spill"), RED, 25.0, size=0.3)
        # the van: a dim dash glow, the dome is off, the meter reader's screen lights his hand
        self.light("L_van_dash", "POINT", E("LIGHT_van_dash"), (0.35, 0.95, 0.75), 6.0, size=0.15)
        # the van is parked under a sodium street lamp (off screen, on the kerb at the passenger window): it is what
        # lights the cab, the fifth plate and its steam once the torch is off
        seat = self.E("FX_steam_fifth_plate_1")
        lamp = Vector((3.6, -13.4, 5.7))
        self.light("L_street_lamp", "SPOT", lamp, SODIUM, 900.0, size=0.25, aim=seat - lamp)
        bpy.data.lights["L_street_lamp"].spot_size = math.radians(55)
        bpy.data.lights["L_street_lamp"].spot_blend = 0.8
        self.light("L_meter_screen", "POINT", self.E("meter_reader_screen") + Vector((0, 0, 0.03)),
                   (0.45, 0.9, 1.0), 2.5, size=0.04, parent=O["meter_reader"])
        for n in ("hall_fitting_bulb", "kit_ceiling_fitting_bulb", "van_dome_light"):
            ms, _ = emit_socket(own_material(O[n], "EMIT_bulb"))
            ms.default_value = 0.0
        for n, s in (("stair_bulb_bulb", 25.0), ("base_ceiling_fitting_bulb", 30.0), ("torch_lens", 20.0)):
            ms, mc = emit_socket(own_material(O[n], "EMIT_bulb"))
            ms.default_value = s
        # wet glass (door, meter): a dark body so the torch only catches highlights on it and we see through it
        for p in bpy.data.materials["PBR_glass_wet"].node_tree.nodes:
            if p.type == "BSDF_PRINCIPLED":
                p.inputs["Base Color"].default_value = (0.02, 0.025, 0.025, 1)
                p.inputs["Roughness"].default_value = 0.08
        # the van windscreen was a pale, half-opaque smear sheet: lit by the sodium lamp it washed the look-back brown
        # and hid the house (review rmxvq7rrn). Keep its smears and drops, but as a dark, mostly clear wet glass
        wm = bpy.data.materials["PBR_windscreen_rain"]
        nt = wm.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0.05, 0.06, 0.065, 1)
        al = bsdf.inputs["Alpha"]
        if al.is_linked:
            src = al.links[0].from_socket
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = 0.35
            nt.links.new(src, mul.inputs[0])
            nt.links.new(mul.outputs[0], al)
        self.porch_mat = own_material(O["porch_bulb_bulb"], "EMIT_bulb")
        emit_socket(self.porch_mat)[0].default_value = 0.0
        emit_socket(bpy.data.materials["EMIT_tube"])[0].default_value = 18.0
        emit_socket(bpy.data.materials["EMIT_dash_lamp"])[0].default_value = 2.0
        emit_socket(bpy.data.materials["EMIT_screen"])[0].default_value = 3.0

    # ---- the light cues of the story
    def cues(self):
        # the torch is off in the van (after the cut); it stutters once when the chair scrapes (34.1 s)
        keys = [(1, 60.0, "CONSTANT")] + [(sec(34.15) + df, e, "LINEAR") for df, e in
                                          ((0, 60.0), (2, 15.0), (4, 50.0), (6, 18.0), (9, 60.0))]
        keys += [(CUT - 1, 60.0, "CONSTANT"), (CUT, 0.0, "CONSTANT")]
        for f, e, i in keys:
            self.lit(self.torch, f, e, i)
            self.lit(self.bleed, f, e * 9.0 / 60.0, i)      # the blue bounce dies with the torch
        tl = bpy.data.materials["EMIT_bulb_torch_lens"]
        s, _ = emit_socket(tl)
        ksock(s, CUT - 1, 20.0, "CONSTANT", tl.node_tree)
        ksock(s, CUT, 0.0, "CONSTANT", tl.node_tree)
        # the windows light up, one after another, while we look back from the van (C10: each ramps over 6 frames)
        for i, o in enumerate(self.windows):
            f0 = T(54.2) + 4 * i
            self.lit(o, 1, 0.0, "CONSTANT")
            self.lit(o, f0, 0.0, "LINEAR")
            self.lit(o, f0 + 6, 60.0, "LINEAR")
            m = bpy.data.materials[f"EMIT_window_glow_{i + 1}"]
            s, c = emit_socket(m)
            c.default_value = (1.0, 0.66, 0.36, 1)
            ksock(s, 1, 0.0, "CONSTANT", m.node_tree)
            ksock(s, f0, 0.0, "LINEAR", m.node_tree)
            ksock(s, f0 + 6, 6.0, "LINEAR", m.node_tree)
            self.kalpha(m, [(1, 0.5, "CONSTANT"), (f0, 0.5, "LINEAR"), (f0 + 6, 1.0, "LINEAR")])
        # the porch light comes on by itself (overshoot), then stutters once
        s, c = emit_socket(self.porch_mat)
        c.default_value = (1.0, 0.6, 0.3, 1)
        nt = self.porch_mat.node_tree
        for f, e, b in ((1, 0.0, 0.0), (T(55.6), 0.0, 0.0), (T(55.6) + 3, 70.0, 40.0), (T(55.6) + 8, 55.0, 30.0),
                        (T(56.55), 55.0, 30.0), (T(56.55) + 2, 12.0, 6.0), (T(56.55) + 6, 55.0, 30.0)):
            self.lit(self.porch, f, e, "CONSTANT" if f == 1 else "LINEAR")
            ksock(s, f, b, "CONSTANT" if f == 1 else "LINEAR", nt)
        self.kalpha(self.porch_mat, [(1, 0.5, "CONSTANT"), (T(55.6), 0.5, "LINEAR"), (T(55.6) + 3, 1.0, "LINEAR"),
                                     (T(56.55), 1.0, "LINEAR"), (T(56.55) + 2, 0.6, "LINEAR"), (T(56.55) + 6, 1.0, "LINEAR")])
        self.reader()
        # the stove flame breathes; the corridor tube flickers now and then
        r = random.Random(7)
        for f in range(1, FRAMES + 1, 3):
            self.lit(self.flame_light, f, 6.0 * (0.85 + 0.3 * r.random()))
        tm = bpy.data.materials["EMIT_tube"]
        ts, _ = emit_socket(tm)
        self.lit(self.tube, 1, 40.0, "CONSTANT")
        ksock(ts, 1, 18.0, "CONSTANT", tm.node_tree)
        for t in (27.4, 29.9, 31.6, 33.2):
            f = sec(t)
            for df, k in ((0, 1.0), (1, 0.15), (2, 0.8), (3, 0.1), (5, 1.0)):
                self.lit(self.tube, f + df, 40.0 * k, "CONSTANT")
                ksock(ts, f + df, 18.0 * k, "CONSTANT", tm.node_tree)

    def kalpha(self, m, keys):
        """mirror an emission ramp on the material's diffuse alpha (the viewport colour QA reads for fades)"""
        for f, a, interp in keys:
            m.diffuse_color = (*m.diffuse_color[:3], a)
            m.keyframe_insert("diffuse_color", frame=f)
        from toonreel.toon import action_fcurves
        for fc in action_fcurves(m.animation_data.action):
            for k in fc.keyframe_points:
                for f, a, interp in keys:
                    if abs(k.co.x - f) < 0.5:
                        k.interpolation = interp

    def reader(self):
        """the meter reader's screen: the reading bar steps up twice as he checks it (beeps 38.4 s, 39.2 s)"""
        scene = bpy.context.scene
        scr = self.O["meter_reader_screen"]
        scene.frame_set(1300)
        M = scr.matrix_world
        bb = [M @ Vector(c) for c in scr.bound_box]
        c = sum(bb, Vector()) / 8
        ax = [M.to_3x3().col[j].normalized() for j in range(3)]
        ext = [max((v - c).dot(a) for v in bb) for a in ax]
        nrm = ax[min(range(3), key=lambda j: ext[j])]      # the screen's thin axis
        if nrm.dot(self.M[1300].translation - c) < 0:
            nrm = -nrm
        long_j = max(range(3), key=lambda j: ext[j])
        lng = ax[long_j]
        side = ax[3 - long_j - min(range(3), key=lambda j: ext[j])]
        L, W = ext[long_j], ext[3 - long_j - min(range(3), key=lambda j: ext[j])]
        m = mat_glow("FX_reader_bar", (0.75, 1.0, 0.95), (0.3, 0.9, 1.0), 6.0, axis="X")
        bars = []
        for k in range(3):
            q = c + nrm * 0.006 + lng * (-0.6 * L + 0.55 * L * k) * 1.0
            v = [-side * W * 0.7 - lng * 0.08 * L, side * W * 0.7 - lng * 0.08 * L,
                 side * W * 0.7 + lng * 0.08 * L, -side * W * 0.7 + lng * 0.08 * L]
            o = mesh_obj(f"meter_reader_bar{k}", v, [(0, 1, 2, 3)], m)
            o.location = q                                   # (origin at the bar: it grows in place)
            bpy.context.view_layer.update()
            o.parent = scr
            o.matrix_parent_inverse = scr.matrix_world.inverted()
            bars.append(o)
        # bar 0 is lit already; bars 1 and 2 light on the beeps (they grow from their left end in 2 frames)
        for k, f in ((1, T(51.95)), (2, T(52.95))):
            o = bars[k]
            kscale(o, 1, HIDE, "CONSTANT")
            kscale(o, f, HIDE, "LINEAR")
            kscale(o, f + 2, 1.0, "LINEAR")
        scene.frame_set(1)

    # ---- rain: vertically repeating sheets of streaks that slide down and step back up one period (seamless)
    def rain(self):
        r = random.Random(11)
        boxes = {
            "RainStreet": (-5.0, 5.0, -11.4, -4.6, Z0, Z0 + 5.0, 3.0),
            "RainPorch": (-3.5, 3.5, -4.6, -1.9, Z0, Z0 + 4.5, 6.0),
            "RainVanOutside": (-3.5, 2.5, -11.6, -8.0, Z0, Z0 + 4.0, 5.0),
            "RainKitWindow": (-4.4, -3.4, 3.8, 6.0, Z0 - 0.5, Z0 + 4.5, 10.0),
        }
        P = 1.2
        for name, (x0, x1, y0, y1, z0, z1, dens) in boxes.items():
            v, f = [], []
            for _ in range(int((x1 - x0) * (y1 - y0) * dens)):
                x, y, z = r.uniform(x0, x1), r.uniform(y0, y1), r.uniform(0, P)
                for k in range(int((z1 - z0) / P) + 2):
                    zz = z0 + z + k * P
                    i = len(v)
                    v += [(x, y, zz), (x + 0.004, y + 0.002, zz), (x + 0.004, y + 0.002, zz + 0.22), (x, y, zz + 0.22)]
                    f.append((i, i + 1, i + 2, i + 3))
            o = mesh_obj(name, v, f, self.m_rain)
            o["qa_ghost"] = True
            for fr in range(1, FRAMES + 1):
                key(o, "location", fr, (0, 0, -((fr * 8.0 / FPS) % P)), "LINEAR")

    # ---- drops on the windscreen (seen from the van): beads on the outside of the glass, a few running down
    def windscreen(self):
        ws = self.O["van_windscreen"]
        me = ws.data
        r = random.Random(12)
        Mw = ws.matrix_world
        centre = self.E("FX_rain_windscreen")
        polys = [p for p in me.polygons if p.area > 1e-4]
        weights = [p.area for p in polys]
        v, fc = [], []
        n_drop = 0
        for _ in range(260):
            p = r.choices(polys, weights)[0]
            vs = [Mw @ me.vertices[i].co for i in p.vertices]
            a, b = r.random(), r.random()
            if a + b > 1:
                a, b = 1 - a, 1 - b
            q = vs[0] + (vs[1] - vs[0]) * a + (vs[-1] - vs[0]) * b
            nrm = (Mw.to_3x3() @ p.normal).normalized()
            if nrm.y < 0:                                         # outside of the glass faces the house (+y)
                continue
            q = q + nrm * 0.004
            rad = r.uniform(0.002, 0.006) * (1.6 if r.random() < 0.1 else 1.0)
            t1 = (nrm.cross(Vector((0, 0, 1)))).normalized()
            t2 = nrm.cross(t1).normalized()
            i0 = len(v)
            v.append(q + nrm * rad * 0.6)
            for k in range(6):
                ang = 2 * math.pi * k / 6
                v.append(q + (t1 * math.cos(ang) + t2 * math.sin(ang) * 1.15) * rad)
            for k in range(6):
                fc.append((i0, i0 + 1 + k, i0 + 1 + (k + 1) % 6))
            n_drop += 1
        o = mesh_obj("WindscreenDrops", v, fc, self.m_drop)
        o["qa_ghost"] = True
        # a few drops run down the glass, then dissolve (shrink out) before the next one starts (C1)
        for k in range(5):
            d = blob(f"WindscreenRun{k}", 0.006, self.m_drop, seed=40 + k, seg=8, ring=5, sz=0.5)
            d["qa_ghost"] = True
            x = centre.x + r.uniform(-0.6, 0.6)
            z = centre.z + r.uniform(0.0, 0.25)
            per = r.uniform(2.4, 3.6) * FPS
            ph = r.random()

            def loc(f, x=x, z=z, per=per, ph=ph):
                u = ((f - CUT) / per + ph) % 1.0
                return (x + 0.01 * math.sin(9 * u), centre.y + 0.03 + 0.25 * 0.4 * u, z - 0.25 * u)

            def scl(f, per=per, ph=ph):
                if f < CUT:
                    return HIDE
                u = ((f - CUT) / per + ph) % 1.0
                return max(1e-4, min(1.0, u / 0.12) * (1 - smooth01((u - 0.8) / 0.2)))

            bake(d, CUT, FRAMES, 1, loc=loc, scl=scl)
            kscale(d, 1, HIDE, "CONSTANT")

    # ---- steam: puffs rise off the hot food, grow, thin out and are gone before they start again (C1)
    def steam(self):
        def loop(name, p, f0, f1, seed, n=3, per=1.6, rise=0.32, r0=0.035):
            rr = random.Random(seed)
            for k in range(n):
                s = blob(f"{name}_{k}", r0, self.m_steam, seed=seed * 10 + k)
                s["qa_ghost"] = True
                ph = k / n
                dx, dy = rr.uniform(-0.02, 0.02), rr.uniform(-0.02, 0.02)

                def loc(f, ph=ph, dx=dx, dy=dy):
                    u = ((f - f0) / (per * FPS) + ph) % 1.0
                    return (p.x + dx * u * 4 + 0.03 * math.sin(6 * u), p.y + dy * u * 4, p.z + rise * u)

                def scl(f, ph=ph):
                    if f < f0:
                        return HIDE
                    u = ((f - f0) / (per * FPS) + ph) % 1.0
                    return max(1e-4, math.sin(math.pi * u) ** 1.5 * (0.6 + 0.8 * u))

                bake(s, max(1, f0 - 2), f1, 2, loc=loc, scl=scl)
                kscale(s, 1, HIDE, "CONSTANT")

        f_base = T(34.0)                        # the basement comes into view
        for i in range(1, 5):
            loop(f"Steam{i}", self.E(f"FX_steam_base_plate_{i}"), f_base, CUT - 1, seed=i)
        loop("SteamPot", self.E("FX_steam_pot"), f_base, CUT - 1, seed=8, n=4, per=1.3, rise=0.45, r0=0.05)
        loop("FifthSteam", self.E("FX_steam_fifth_plate_1"), CUT, FRAMES, seed=9)
        # the narrated bursts (v1 beats): a puff off a plate as we look, and the fifth plate's last breaths
        plates = [self.E(f"FX_steam_base_plate_{i}") for i in range(1, 5)]
        p = plates[0]
        puff("SteamPuffFirst", (p.x, p.y, p.z + 0.03), sec(26.7), self.m_steam, r=0.06, rise=0.35, life=36, seed=59)
        for k, (t, i) in enumerate(((36.75, 1), (37.55, 3), (41.9, 0), (42.7, 2), (43.5, 1),
                                    (46.2, 1), (46.95, 1), (47.7, 2))):
            p = plates[i]
            puff(f"SteamPuff{k}", (p.x, p.y, p.z + 0.03), T(t), self.m_steam, r=0.06, rise=0.35, life=36, seed=60 + k)
        fp = self.E("FX_steam_fifth_plate_1")
        for k, t in enumerate((57.55, 58.25, 58.95, 59.6)):
            puff(f"FifthPuff{k}", (fp.x + 0.02 * k - 0.03, fp.y, fp.z + 0.02), T(t), self.m_steam, r=0.028, rise=0.25,
                 life=34, seed=70 + k)

    # ---- blue gas flames: a ring of little tongues on each burner, flickering (ambient)
    def flames(self):
        for b in range(1, 5):
            c = self.E(f"FX_flame_burner_{b}")
            for i in range(8):
                a = 2 * math.pi * i / 8
                v = [(0.006 * math.cos(2 * math.pi * j / 5), 0.006 * math.sin(2 * math.pi * j / 5), 0) for j in range(5)]
                v += [(0.0, 0.0, 0.03)]
                fc = [(j, (j + 1) % 5, 5) for j in range(5)]
                fl = mesh_obj(f"Flame{b}_{i}", v, fc, self.m_flame)
                fl.location = (c.x + 0.045 * math.cos(a), c.y + 0.045 * math.sin(a), c.z)
                fl.rotation_euler = (-0.4 * math.sin(a), 0.4 * math.cos(a), 0)     # lean outward like a gas ring
                fl["qa_ghost"] = True
                bake(fl, 1, FRAMES, 3, scl=lambda f, i=i, b=b: (1, 1, 0.8 + 0.25 * math.sin(f * 0.9 + i * 1.7 + b)))

    # ---- dust drifting under the hall ceiling, caught in the torch (ambient)
    def motes(self):
        c = self.E("FX_dust_motes_hall")
        r = random.Random(52)
        for g in range(3):
            v, fc = [], []
            for i in range(30):
                p = Vector((r.uniform(-0.45, 0.3), r.uniform(-1.1, 1.0), r.uniform(-0.35, 0.0))) + c
                s = r.uniform(0.002, 0.005)
                k = len(v)
                v += [p + Vector((-s, 0, -s)), p + Vector((s, 0, -s)), p + Vector((s, 0, s)), p + Vector((-s, 0, s))]
                fc.append((k, k + 1, k + 2, k + 3))
            d = mesh_obj(f"DustMotes{g}", v, fc, self.m_mote)
            d["qa_ghost"] = True
            bake(d, 1, CUT, 6, loc=lambda f, g=g: (0.04 * math.sin(f / 70 + g), 0.04 * math.sin(f / 53 + 1),
                                                    0.03 * math.sin(f / 41 + g)))

    # ---- two moths circling the (dead, then lit) porch bulb (ambient)
    def moths(self):
        c = self.E("FX_moths_porch")
        for i in range(2):
            v = [(0, 0.012, 0), (-0.016, -0.004, 0.002), (0, -0.01, 0), (0.016, -0.004, 0.002)]
            mo = mesh_obj(f"Moth{i}", v, [(0, 1, 2), (0, 2, 3)], self.m_moth)
            mo["qa_ghost"] = True
            rad, sp, ph = 0.16 + 0.06 * i, 0.11 + 0.03 * i, i * 2.1

            def loc(f, rad=rad, sp=sp, ph=ph):
                a = f * sp + ph
                return (c.x + rad * math.cos(a), c.y + rad * 0.8 * math.sin(a), c.z - 0.12 + 0.05 * math.sin(a * 1.7))

            bake(mo, 1, FRAMES, 1, loc=loc,
                 rot=lambda f, sp=sp, ph=ph: (0.6 * math.sin(f * 2.4), 0, f * sp + ph + math.pi / 2))

    # ---- drips: a drop swells at the tap / pipe, falls, and is gone at the floor before the next (C1)
    def drips(self):
        for name, fx, fall, per, ph in (("DripKitSink", "FX_drip_kit_counter_sink", 0.12, 2.6, 0.3),
                                        ("DripBaseSink", "FX_drip_base_counter_sink", 0.12, 1.9, 0.0),
                                        ("DripCorridor0", "FX_drips_corridor", 2.15, 2.3, 0.2),
                                        ("DripCorridor1", "FX_drips_corridor", 2.15, 3.1, 0.65)):
            p = self.E(fx)
            if name == "DripCorridor1":
                p = p + Vector((0.25, 0.6, 0))
            d = blob(name, 0.006, self.m_drop, seed=sum(map(ord, name)) % 97, seg=8, ring=6, sz=1.3)
            d["qa_ghost"] = True
            n = per * FPS

            def u_of(f, n=n, ph=ph):
                return ((f - 1) / n + ph) % 1.0

            def loc(f, p=p, fall=fall):
                u = u_of(f)
                g = 0.0 if u < 0.6 else ((u - 0.6) / 0.25) ** 2
                return (p.x, p.y, p.z - fall * min(1.0, g))

            def scl(f):
                u = u_of(f)
                if u < 0.6:
                    return max(1e-4, 0.3 + 0.7 * u / 0.6)
                return max(1e-4, 1.0 - smooth01((u - 0.8) / 0.05))

            bake(d, 1, FRAMES, 1, loc=loc, scl=scl)

    # ---- dust: the hatch knocks shake it off the lid; it falls down the stairs when the lid lifts (20.5 s)
    def dust(self):
        lid = self.O["hatch_lid"]
        c = lid.matrix_world @ (sum((Vector(b) for b in lid.bound_box), Vector()) / 8)
        for k, t in enumerate((15.95, 18.45, 18.9, 19.4)):
            puff(f"DustLid{k}", (c.x - 0.25, c.y, F + 0.06), sec(t) + 1, self.m_dust, r=0.04, rise=0.15, life=26,
                 seed=80 + k)
        st = self.E("FX_dust_fall_stairs")
        for k, (t, dz) in enumerate(((20.55, 0.0), (20.9, -0.35), (21.4, -0.75))):
            puff(f"DustStairs{k}", (st.x, st.y + 0.3 * k, st.z + dz), sec(t), self.m_dust, r=0.06, rise=-0.3, life=34,
                 seed=90 + k)
        puff("DustLidShut", (c.x, c.y - 0.6, F + 0.08), sec(37.0), self.m_dust, r=0.08, rise=0.3, life=34, seed=95)
        # the draught from the opened door lifts the hall dust ahead of us
        for k, t in enumerate((12.5, 13.4)):
            M = self.M[sec(t)]
            fwd = M.to_3x3() @ Vector((0, 0, -1))
            h = Vector((fwd.x, fwd.y, 0)).normalized()
            p = M.translation + h * 1.7
            puff(f"DustDraft{k}", (p.x, p.y, F + 0.04), sec(t), self.m_dust, r=0.07, rise=0.3, life=40, seed=97 + k)

    # ---- his breath fogs in the cold house (stopped, in front of the lens)
    def breaths(self):
        # (outside on the porch it's a cold wet night too: he breathes out while he reads the meter and before he
        # goes in; inside, the cold house: v2's beats)
        for k, t in enumerate((3.25, 4.95, 8.3, 10.05, 14.75, 17.5, 18.15, 21.0, 22.0, 23.8, 24.55)):
            f = sec(t)
            puff(f"Breath{k}", tuple(self.M[f] @ Vector((0.02, -0.1, -0.45))), f, self.m_breath, r=0.045, rise=0.12,
                 life=30, seed=120 + k)


# ------------------------------------------------------------------ QA (see CLAUDE.md)
S = sec
QA_POV = {"body": "CAM_bodycam_feet", "eye": (-0.8, 1.8), "reach": 0.9, "vmax": 7.0, "bob": 0.008}
QA_SUBJECTS = []
QA_CUTS = [CUT]
QA_SHOW = [
    ("gas meters", T(4.59), T(6.97), ("gas_meter_housing", "gas_meter_dials", "gas_meter_glass", "gas_meter_bezel"), 0.08),
    ("the meter moves", T(11.93), T(15.19), ("gas_meter_housing", "gas_meter_dials", "gas_meter_glass",
                                             "gas_meter_bezel"), 0.08),
    ("hatch", T(27.38), T(30.13), ("hatch_lid",), 0.06),
    ("same clock", T(37.6), T(38.4), ("base_clock_case",), 0.06),
    ("four plates", T(41.6), T(43.9), ("base_plate_",), 0.05),
    ("one chair", T(44.35), T(47.76), ("base_chair_2_RIG_",), 0.08),
    ("five", T(58.11), T(58.6), ("fifth_plate_1_",), 0.08),
]
# rain, moths, dust motes, wipers, drips and the burner flames loop forever (background); the steam is the narrated
# "still steaming" flow (C14 counts it)
QA_AMBIENT = ("Rain", "Moth", "DustMotes", "van_wiper", "Flame", "Drip", "WindscreenRun", "base_clock_pendulum")
QA_MOVERS = ("hand.R",)
QA_SOLIDS = ("kit_stove_body", "hatch_lid", "door_front", "gas_meter_housing")
QA_ZFRAMES = [40, 200, 330, 500, 700, 900, 1100, 1300]
# carried by the body-cam across the one cut (the van): hands, sleeves, torch, plan and reader jump with it
# C30 (review rmxvq7rrn): each slice of bread rests on its plate (and stew), never through the rim
# the floor plan's pose in the right hand bone's frame: a corner pinched between thumb (front) and fingers (behind),
# like the owner's reference (review rmxvtv347); searched by tools/h1_grip_search.py at frame 700
GRIP_OFF = ((0.809588, -0.564571, 0.160693, -0.169880),
            (0.479433, 0.478016, -0.735968, 0.051865),
            (0.338692, 0.672874, 0.657671, -0.064410),
            (0.0, 0.0, 0.0, 1.0))
MOON_W = 1500.0   # the moon key on the house front (W, an 8 m area light ~17 m away)
QA_CONTACT = [((f"{b}_bread",), (f"{b}_plate", f"{b}_stew", f"{b}_chunks"), [600, 940, 1300])
              for b in ("base_plate_1", "base_plate_2", "base_plate_3", "base_plate_4", "fifth_plate_1")]
# C30 (review rmxvtv347): the right hand holds the floor plan at its surface, never through it
QA_CONTACT += [(("floor_plan",), ("hand.R",), [690, 700, 720, 740, 760, 770])]
QA_ALLOW_SNAP = ("hand.", "sleeve.", "torch", "floor_plan", "meter_reader")


def setup_render(scene, width=1080, height=1920, fps=30, samples=1):
    _RENDER.update(width=width, height=height, fps=fps, samples=samples)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 1.3
    ee = scene.eevee
    ee.use_shadows = True
    ee.use_volumetric_shadows = True
    ee.volumetric_tile_size = "4"
    ee.volumetric_samples = 64
    ee.volumetric_start, ee.volumetric_end = 0.05, 40.0
    if hasattr(ee, "use_raytracing"):
        ee.use_raytracing = True


# ---- Cycles (owner, Dec 21: "relight for Cycles"). The lights above were tuned for EEVEE, which has no real bounce
# light: fake fills stood in for it. Cycles bounces light for real, so those fills go, the basement practicals come
# down (the room flooded bright and lost its dread) and the van's dash glow is trimmed. CYCLES_LIGHT scales each
# light's energy (keys included); CYCLES_EMIT scales emissive materials (they light the room in Cycles).
CYCLES_LIGHT = {"L_base_bounce": 0.0, "L_base_ceiling": 0.3, "L_torch_bleed": 0.35, "L_stair_bulb": 0.5,
                "L_side_room_spill": 0.6, "L_corridor_tube": 0.6, "L_corridor_end_spill": 0.6,
                "L_van_dash": 0.25, "L_meter_screen": 0.5, "L_base_stove_flame": 0.7}
CYCLES_SECONDS = 20.0   # per-frame sampling budget on the owner's GPU (0 = no limit)
CYCLES_EMIT = {"base_ceiling_fitting_bulb": 0.35, "stair_bulb_bulb": 0.5, "EMIT_tube": 0.6, "EMIT_dash_lamp": 0.3,
               "EMIT_screen": 0.6}


def to_cycles(scene, samples=128):
    from toonreel.toon import action_fcurves
    for name, k in CYCLES_LIGHT.items():
        ld = bpy.data.lights.get(name)
        if ld is None:
            continue
        ld.energy *= k
        if ld.animation_data and ld.animation_data.action:
            for fc in action_fcurves(ld.animation_data.action):
                if fc.data_path == "energy":
                    for kp in fc.keyframe_points:
                        kp.co.y *= k
                        kp.handle_left.y *= k
                        kp.handle_right.y *= k
        if k == 0.0:
            ob = bpy.data.objects.get(name)
            if ob:
                ob.hide_render = True
    for name, k in CYCLES_EMIT.items():
        mats = [bpy.data.materials.get(name)] if name in bpy.data.materials else [
            ms.material for ms in bpy.data.objects[name].material_slots if ms.material] if name in bpy.data.objects else []
        for m in mats:
            if m is None or not m.use_nodes:
                continue
            for n in m.node_tree.nodes:
                for sock in n.inputs:
                    if sock.name in ("Emission Strength", "Strength") and not sock.is_linked and n.type in ("BSDF_PRINCIPLED", "EMISSION"):
                        sock.default_value *= k
            ad = m.node_tree.animation_data
            if ad and ad.action:
                for fc in action_fcurves(ad.action):
                    if "Strength" in fc.data_path or "inputs[" in fc.data_path:
                        for kp in fc.keyframe_points:
                            kp.co.y *= k
                            kp.handle_left.y *= k
                            kp.handle_right.y *= k
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 8, 3, 3
    c.transmission_bounces, c.transparent_max_bounces, c.volume_bounces = 6, 16, 1
    c.volume_step_rate = 4.0                         # the thin wet-air haze: coarse steps are enough
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 1.0                              # tames fireflies off the wet glass and floor
    scene.render.use_persistent_data = True          # the set is built once, not per frame
    c.time_limit = CYCLES_SECONDS                    # owner, Dec 21: each frame stops sampling at 20 s


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out/h1/final50")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=FRAMES)
    ap.add_argument("--stills", default=None, help="comma-separated frames")
    ap.add_argument("--scale", type=int, default=50)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--blend", default=None)
    ap.add_argument("--draft", action="store_true", help="coarse volumes (look tests only)")
    ap.add_argument("--engine", default="eevee", choices=("eevee", "cycles"))
    a = ap.parse_args(argv)
    _RENDER.update(samples=a.samples)
    s = Scene()
    s.build()
    scene = bpy.context.scene
    scene.render.resolution_percentage = a.scale
    if a.engine == "cycles":
        to_cycles(scene, samples=a.samples)
    if a.draft:
        scene.eevee.volumetric_tile_size = "16"
        scene.eevee.volumetric_samples = 16
    print(f"frames: {FRAMES}  objects: {len(bpy.data.objects)}")
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
        print("saved", a.blend)
        return
    os.makedirs(a.out, exist_ok=True)
    frames = [int(x) for x in a.stills.split(",")] if a.stills else range(a.start, a.end + 1)
    for f in frames:
        path = os.path.join(os.path.abspath(a.out), f"{f:04d}.png")
        if not a.stills and os.path.exists(path):
            continue                                      # resumable
        scene.frame_set(f)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print("rendered", path, flush=True)


if __name__ == "__main__":
    main()
