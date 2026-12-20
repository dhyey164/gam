"""H1 "The Last House on My Route": shared helpers and the PBR material library.

Every material is a Principled BSDF fed by a procedural base and the node group `H1_Layers`, which adds three
dialable layers on top: DUST (settles on up-facing surfaces), GRIME (gathers in crevices, low on walls, in AO),
WET (darker, glossier puddle patches). The group node in each material is named "Layers": the 3D Artist dials its
Dust / Grime / Wet inputs (0..1). Textures use metric box-projected UVs (1 UV unit = 1 m), so tiles, bricks and
boards keep real sizes on every object.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

# ------------------------------------------------------------------ generic helpers
COLL = {}


def coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent.children if parent else bpy.context.scene.collection.children
    if c.name not in par:
        par.link(c)
    COLL[name] = c
    return c


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return [(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)] + [a]


def box_uv(bm, offset=Vector()):
    """Metric box projection: each face takes the two world axes it does not face."""
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = ((1, 2), (0, 2), (0, 1))[ax]
        flip = -1 if n[ax] < 0 and ax != 2 else 1
        for lp in f.loops:
            co = lp.vert.co + offset
            lp[uv].uv = (co[a] * flip, co[b])


def obj(name, bm, mats, col, loc=(0, 0, 0), bevel=0.0, seg=2, smooth=None, subsurf=0, parent=None, uv_off=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    box_uv(bm, Vector(uv_off if uv_off is not None else loc))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m if isinstance(m, bpy.types.Material) else MAT[m])
    if smooth is not None:
        me.shade_smooth()
        if smooth > 0:
            me.set_sharp_from_angle(angle=math.radians(smooth))
    o = bpy.data.objects.new(name, me)
    o.location = loc
    (COLL[col] if isinstance(col, str) else col).objects.link(o)
    if parent:
        o.parent = parent
    if bevel:
        md = o.modifiers.new("Bevel", "BEVEL")
        md.width, md.segments, md.limit_method = bevel, seg, "ANGLE"
        md.harden_normals = smooth is not None
    if subsurf:
        md = o.modifiers.new("Subsurf", "SUBSURF")
        md.levels = md.render_levels = subsurf
    return o


def empty(name, col, loc=(0, 0, 0), parent=None, kind="PLAIN_AXES", size=0.1):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = kind, size
    e.location = loc
    (COLL[col] if isinstance(col, str) else col).objects.link(e)
    if parent:
        e.parent = parent
    return e


def box(bm, p0, p1, mi=0):
    (x0, y0, z0), (x1, y1, z1) = p0, p1
    vs = [bm.verts.new(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                    (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    out = []
    for f in fs:
        face = bm.faces.new([vs[i] for i in f])
        face.material_index = mi
        out.append(face)
    return vs


def xform(bm, verts, mat):
    bmesh.ops.transform(bm, matrix=mat, verts=list(verts))


def lathe(bm, prof, seg=32, mi=0, c=(0, 0, 0), axis="Z", mis=None, cap=True):
    """Revolve a profile [(r, h), ...] around an axis. mis: per-profile-segment material indices."""
    rings = []
    for (r, h) in prof:
        ring = []
        for k in range(seg):
            a = math.tau * k / seg
            if axis == "Z":
                p = (r * math.cos(a), r * math.sin(a), h)
            elif axis == "Y":
                p = (r * math.cos(a), h, r * math.sin(a))
            else:
                p = (h, r * math.cos(a), r * math.sin(a))
            ring.append(bm.verts.new(Vector(p) + Vector(c)) if r > 1e-6 or k == 0 else ring[0])
        rings.append(ring)
    faces = []
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(seg):
            j = (k + 1) % seg
            quad = [a[k], a[j], b[j], b[k]]
            uniq = []
            for v in quad:
                if v not in uniq:
                    uniq.append(v)
            if len(uniq) >= 3:
                try:
                    f = bm.faces.new(uniq)
                    f.material_index = mis[i] if mis else mi
                    f.smooth = True
                    faces.append(f)
                except ValueError:
                    pass
    if cap:
        for ring in (rings[0], rings[-1]):
            if len(set(ring)) > 2:
                try:
                    f = bm.faces.new(ring)
                    f.material_index = mi
                except ValueError:
                    pass
    return faces


def cyl(bm, p0, p1, r, seg=16, mi=0, r1=None):
    """Cylinder between two points."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r1 if r1 is not None else r,
                                depth=d.length)
    rot = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    xform(bm, res["verts"], Matrix.Translation((p0 + p1) / 2) @ rot)
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi
        f.smooth = True
    return res["verts"]


def sphere(bm, c, r, mi=0, sc=(1, 1, 1), sub=2, jitter=0.0, rnd=None):
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in res["verts"]:
        j = 1 + (rnd.uniform(-jitter, jitter) if jitter else 0)
        v.co = Vector((v.co.x * sc[0] * j, v.co.y * sc[1] * j, v.co.z * sc[2] * j)) + Vector(c)
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi
        f.smooth = True
    return res["verts"]


def torus(bm, c, R, r, seg=32, seg2=10, mi=0, axis="Z"):
    vs = []
    rings = []
    for i in range(seg):
        a = math.tau * i / seg
        ring = []
        for j in range(seg2):
            b = math.tau * j / seg2
            rr = R + r * math.cos(b)
            p = Vector((rr * math.cos(a), rr * math.sin(a), r * math.sin(b)))
            if axis == "Y":
                p = Vector((p.x, p.z, p.y))
            elif axis == "X":
                p = Vector((p.z, p.x, p.y))
            ring.append(bm.verts.new(p + Vector(c)))
        rings.append(ring)
    for i in range(seg):
        for j in range(seg2):
            f = bm.faces.new((rings[i][j], rings[(i + 1) % seg][j], rings[(i + 1) % seg][(j + 1) % seg2],
                              rings[i][(j + 1) % seg2]))
            f.material_index, f.smooth = mi, True
    return [v for r_ in rings for v in r_]


def text_mesh(bm, txt, size, mat4, mi=0, extrude=0.0, align="CENTER", font=None):
    """Real glyphs: build a font curve, evaluate it to a mesh, merge it into bm under mat4."""
    cu = bpy.data.curves.new("tmp_txt", "FONT")
    cu.body, cu.size, cu.extrude = txt, size, extrude
    cu.align_x, cu.align_y = align, "CENTER"
    if font:
        cu.font = font
    o = bpy.data.objects.new("tmp_txt", cu)
    bpy.context.scene.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(cu)
    tmp = bmesh.new()
    tmp.from_mesh(me)
    bpy.data.meshes.remove(me)
    for f in tmp.faces:
        f.material_index = mi
    tmp.transform(mat4)
    off = len(bm.verts)
    vmap = [bm.verts.new(v.co) for v in tmp.verts]
    for f in tmp.faces:
        try:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            nf.material_index = mi
        except ValueError:
            pass
    tmp.free()
    return off


def merge_bm(dst, src_bm, mat4=Matrix()):
    vmap = {}
    for v in src_bm.verts:
        vmap[v] = dst.verts.new(mat4 @ v.co)
    for f in src_bm.faces:
        try:
            nf = dst.faces.new([vmap[v] for v in f.verts])
            nf.material_index, nf.smooth = f.material_index, f.smooth
        except ValueError:
            pass


def np_image(name, arr):
    """Pack a float RGBA numpy array (h, w, 4) as an image."""
    h, w = arr.shape[:2]
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    img.pixels.foreach_set(arr.astype("float32").ravel())
    img.pack()
    return img


# ------------------------------------------------------------------ material library
MAT = {}


class NT:
    """Tiny node-tree builder."""

    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes
        self.l = tree.links
        self.x = -1200

    def node(self, kind, **props):
        nd = self.n.new(kind)
        nd.location = (self.x, len(self.n) * -40 % 1600)
        self.x += 60
        for k, v in props.items():
            if k.startswith("in_"):
                key = k[3:].replace("_", " ")
                nd.inputs[key].default_value = v
            else:
                setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.l.new(a, b)
        return b

    def val(self, v):
        if isinstance(v, (int, float)):
            nd = self.node("ShaderNodeValue")
            nd.outputs[0].default_value = v
            return nd.outputs[0]
        return v

    def math(self, op, a, b=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(nd.inputs[0], a)
        if b is not None:
            self._in(nd.inputs[1], b)
        return nd.outputs[0]

    def _in(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, (tuple, list)):
            sock.default_value = v
        else:
            self.l.new(v, sock)

    def mix(self, fac, a, b, kind="RGBA", blend="MIX"):
        nd = self.node("ShaderNodeMix", data_type=kind, blend_type=blend)
        idx = {"RGBA": (6, 7, 2), "FLOAT": (2, 3, 0)}[kind]
        self._in(nd.inputs[0], fac)
        self._in(nd.inputs[idx[0]], a)
        self._in(nd.inputs[idx[1]], b)
        return nd.outputs[idx[2]]

    def ramp(self, v, lo, hi):
        """smooth step v from lo..hi to 0..1"""
        nd = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self._in(nd.inputs["Value"], v)
        nd.inputs["From Min"].default_value, nd.inputs["From Max"].default_value = lo, hi
        return nd.outputs["Result"]

    def noise(self, vec, scale, detail=6.0, rough=0.55, dist=0.0, dim="3D", out="Fac"):
        nd = self.node("ShaderNodeTexNoise", noise_dimensions=dim)
        self._in(nd.inputs["Vector"], vec)
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        nd.inputs["Distortion"].default_value = dist
        return nd.outputs[out]

    def voronoi(self, vec, scale, feature="F1", out="Distance", rand=1.0):
        nd = self.node("ShaderNodeTexVoronoi", feature=feature)
        self._in(nd.inputs["Vector"], vec)
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Randomness"].default_value = rand
        return nd.outputs[out]

    def brick(self, vec, w, h, c1, c2, mortar_c, mortar=0.006, offset=0.5, bias=0.0, smooth=0.1):
        nd = self.node("ShaderNodeTexBrick", offset=offset)
        self._in(nd.inputs["Vector"], vec)
        nd.inputs["Scale"].default_value = 1.0
        nd.inputs["Brick Width"].default_value = w
        nd.inputs["Row Height"].default_value = h
        nd.inputs["Mortar Size"].default_value = mortar
        nd.inputs["Mortar Smooth"].default_value = smooth
        nd.inputs["Bias"].default_value = bias
        nd.inputs["Color1"].default_value = hexc(c1)
        nd.inputs["Color2"].default_value = hexc(c2)
        nd.inputs["Mortar"].default_value = hexc(mortar_c)
        return nd.outputs["Color"], nd.outputs["Fac"]

    def sep(self, vec):
        nd = self.node("ShaderNodeSeparateXYZ")
        self._in(nd.inputs[0], vec)
        return nd.outputs

    def comb(self, x, y, z):
        nd = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self._in(nd.inputs[i], v)
        return nd.outputs[0]

    def vscale(self, vec, s):
        nd = self.node("ShaderNodeVectorMath", operation="SCALE")
        self._in(nd.inputs[0], vec)
        nd.inputs["Scale"].default_value = s
        return nd.outputs[0]

    def col(self, h):
        nd = self.node("ShaderNodeRGB")
        nd.outputs[0].default_value = hexc(h)
        return nd.outputs[0]


def layers_group():
    g = bpy.data.node_groups.get("H1_Layers")
    if g:
        return g
    g = bpy.data.node_groups.new("H1_Layers", "ShaderNodeTree")
    I = g.interface
    for nm, kind, dv in (("Color", "NodeSocketColor", None), ("Roughness", "NodeSocketFloat", 0.5),
                         ("Height", "NodeSocketFloat", 0.0), ("Dust", "NodeSocketFloat", 0.0),
                         ("Grime", "NodeSocketFloat", 0.0), ("Wet", "NodeSocketFloat", 0.0),
                         ("Dust Color", "NodeSocketColor", None), ("Grime Color", "NodeSocketColor", None)):
        s = I.new_socket(nm, in_out="INPUT", socket_type=kind)
        if nm in ("Dust", "Grime", "Wet"):
            s.min_value, s.max_value = 0.0, 1.0
        if dv is not None:
            s.default_value = dv
    for nm, kind in (("Color", "NodeSocketColor"), ("Roughness", "NodeSocketFloat"), ("Height", "NodeSocketFloat")):
        I.new_socket(nm, in_out="OUTPUT", socket_type=kind)
    g.interface.items_tree["Dust Color"].default_value = hexc("#8f897d")
    g.interface.items_tree["Grime Color"].default_value = hexc("#2a2219")
    n = NT(g)
    gi = n.node("NodeGroupInput")
    go = n.node("NodeGroupOutput")
    geo = n.node("ShaderNodeNewGeometry")
    tc = n.node("ShaderNodeTexCoord")
    pos = tc.outputs["Object"]
    wpos = geo.outputs["Position"]
    # DUST: up-facing * patchy noise
    up = n.sep(geo.outputs["Normal"])[2]
    upm = n.ramp(up, 0.35, 0.9)
    dn = n.noise(wpos, 3.0, 8, 0.6)
    dn2 = n.noise(wpos, 40.0, 4, 0.5)
    dpatch = n.ramp(n.math("ADD", n.math("MULTIPLY", dn, 0.8), n.math("MULTIPLY", dn2, 0.35)), 0.25, 0.75)
    dmask = n.math("MULTIPLY", n.math("MULTIPLY", upm, n.math("ADD", 0.1, n.math("MULTIPLY", dpatch, 0.8))), gi.outputs["Dust"], clamp=True)
    # GRIME: crevices (AO) + low on the object + streaks
    ao = n.node("ShaderNodeAmbientOcclusion", only_local=False)
    ao.inputs["Distance"].default_value = 0.25
    crev = n.math("SUBTRACT", 1.0, ao.outputs["AO"])
    low = n.ramp(n.sep(wpos)[2], 0.6, -0.1)
    low2 = n.ramp(n.sep(pos)[2], 0.25, -0.2)
    streak = n.ramp(n.noise(n.comb(n.math("MULTIPLY", n.sep(wpos)[0], 14), n.math("MULTIPLY", n.sep(wpos)[1], 14),
                                   n.math("MULTIPLY", n.sep(wpos)[2], 1.2)), 1.0, 6, 0.6), 0.45, 0.8)
    gn = n.noise(wpos, 6.0, 8, 0.65)
    graw = n.math("ADD", n.math("MULTIPLY", crev, 1.6), n.math("ADD", n.math("MULTIPLY", n.math("MAXIMUM", low, low2), 0.5),
                                                              n.math("MULTIPLY", streak, 0.35)))
    gmask = n.math("MULTIPLY", n.math("MULTIPLY", graw, n.ramp(gn, 0.3, 0.7)), gi.outputs["Grime"], clamp=True)
    # WET: puddle patches, mostly on up-facing surfaces
    wn = n.noise(wpos, 1.6, 4, 0.5)
    wpatch = n.ramp(wn, 0.42, 0.55)
    wmask = n.math("MULTIPLY", n.math("ADD", n.math("MULTIPLY", wpatch, upm), n.math("MULTIPLY", 0.25, n.math("SUBTRACT", 1, upm))),
                   gi.outputs["Wet"], clamp=True)
    c = gi.outputs["Color"]
    c = n.mix(n.math("MULTIPLY", gmask, 0.85), c, gi.outputs["Grime Color"], blend="MULTIPLY")
    c = n.mix(n.math("MULTIPLY", dmask, 0.85), c, gi.outputs["Dust Color"])
    c = n.mix(n.math("MULTIPLY", wmask, 0.45), c, (0, 0, 0, 1))
    r = gi.outputs["Roughness"]
    r = n.mix(gmask, r, 0.85, kind="FLOAT")
    r = n.mix(dmask, r, 0.97, kind="FLOAT")
    r = n.mix(wmask, r, 0.04, kind="FLOAT")
    h = n.math("ADD", gi.outputs["Height"], n.math("MULTIPLY", dmask, n.math("MULTIPLY", dn2, 0.4)))
    h = n.mix(wmask, h, 0.0, kind="FLOAT")      # water fills the bumps flat
    n.link(c, go.inputs["Color"])
    n.link(r, go.inputs["Roughness"])
    n.link(h, go.inputs["Height"])
    return g


def material(name, base_fn, dust=0.0, grime=0.0, wet=0.0, metallic=0.0, bump=0.4, bump_dist=0.004, extra=None):
    """base_fn(n, uv) -> (color, roughness, height). extra(n, bsdf) for transmission/emission etc."""
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    n = NT(t)
    tc = n.node("ShaderNodeTexCoord")
    uv = tc.outputs["UV"]
    col, rough, height = base_fn(n, uv)
    lg = n.node("ShaderNodeGroup")
    lg.node_tree = layers_group()
    lg.name = lg.label = "Layers"
    n._in(lg.inputs["Color"], col)
    n._in(lg.inputs["Roughness"], rough)
    n._in(lg.inputs["Height"], height)
    lg.inputs["Dust"].default_value = dust
    lg.inputs["Grime"].default_value = grime
    lg.inputs["Wet"].default_value = wet
    lg.inputs["Dust Color"].default_value = hexc("#8f897d")
    lg.inputs["Grime Color"].default_value = hexc("#2a2219")
    bsdf = n.node("ShaderNodeBsdfPrincipled")
    n.link(lg.outputs["Color"], bsdf.inputs["Base Color"])
    n.link(lg.outputs["Roughness"], bsdf.inputs["Roughness"])
    n._in(bsdf.inputs["Metallic"], metallic)
    bp = n.node("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = bump_dist
    n.link(lg.outputs["Height"], bp.inputs["Height"])
    n.link(bp.outputs["Normal"], bsdf.inputs["Normal"])
    if extra:
        extra(n, bsdf)
    out = n.node("ShaderNodeOutputMaterial")
    n.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    m["h1_layers"] = "Layers node: Dust / Grime / Wet 0..1"
    m.diffuse_color = list(bsdf.inputs["Base Color"].default_value) if not lg.outputs["Color"].is_linked else hexc("#888888")
    MAT[name] = m
    return m


# ---- base recipes -------------------------------------------------------------------
def flat(c, r=0.5, var=0.06, scale=12.0, h=0.0):
    def fn(n, uv):
        nz = n.noise(uv, scale, 6, 0.55)
        col = n.mix(n.math("MULTIPLY", nz, var * 4), n.col(c), (0.5, 0.5, 0.5, 1), blend="OVERLAY")
        rough = n.math("ADD", r, n.math("MULTIPLY", n.math("SUBTRACT", nz, 0.5), 0.12))
        return col, rough, n.math("MULTIPLY", nz, h) if h else 0.0
    return fn


def plaster(c="#b8ad97", c2="#9c907a", stains=0.5):
    def fn(n, uv):
        nz = n.noise(uv, 3.0, 10, 0.62)
        fine = n.noise(uv, 60.0, 4, 0.5)
        col = n.mix(nz, n.col(c), n.col(c2))
        st = n.ramp(n.noise(uv, 0.8, 5, 0.6, dist=0.6), 0.55, 0.75)        # water stains: rings and tide marks
        ring = n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", n.noise(uv, 0.8, 5, 0.6, dist=0.6), 0.56)), 0.012, 0.0)
        col = n.mix(n.math("MULTIPLY", st, 0.35 * stains), col, n.col("#6f5b3e"), blend="MULTIPLY")
        col = n.mix(n.math("MULTIPLY", ring, 0.5 * stains), col, n.col("#5a4630"))
        return col, n.math("ADD", 0.82, n.math("MULTIPLY", fine, 0.12)), n.math("ADD", n.math("MULTIPLY", fine, 0.3), nz)
    return fn


def brick_fn(c1="#7a3a28", c2="#5f2e22", mortar="#8d8474"):
    def fn(n, uv):
        warp = n.math("MULTIPLY", n.noise(uv, 30.0, 3), 0.004)
        col, fac = n.brick(uv, 0.215, 0.075, c1, c2, mortar, mortar=0.010, bias=0.1, smooth=0.25)
        nz = n.noise(uv, 25.0, 8, 0.6)
        col = n.mix(n.math("MULTIPLY", nz, 0.5), col, (0.4, 0.38, 0.35, 1), blend="OVERLAY")
        h = n.math("ADD", n.math("SUBTRACT", 1.0, fac), n.math("MULTIPLY", nz, 0.25))
        return col, n.math("ADD", 0.78, n.math("MULTIPLY", fac, 0.15)), n.math("ADD", h, warp)
    return fn


def wallpaper_peel(paper="#6d7558", pat="#55603f", peel=0.5):
    """Striped damask-ish paper peeling to plaster, deeper holes down to brick (ref1)."""
    def fn(n, uv):
        s = n.sep(uv)
        stripe = n.ramp(n.math("SINE", n.math("MULTIPLY", s[0], 2 * math.pi / 0.18)), 0.2, 0.9)
        motif = n.ramp(n.voronoi(n.comb(n.math("MULTIPLY", s[0], 1.0), n.math("MULTIPLY", s[1], 1.0),
                                        n.math("MULTIPLY", s[2], 0.6)), 9.0), 0.12, 0.3)
        paper_c = n.mix(n.math("MULTIPLY", stripe, 0.6), n.col(paper), n.col(pat))
        paper_c = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", 1, motif), 0.35), paper_c, n.col("#3f4a31"))
        yell = n.noise(uv, 2.0, 6, 0.6)
        paper_c = n.mix(n.math("MULTIPLY", yell, 0.45), paper_c, n.col("#8a7a4e"), blend="MULTIPLY")
        pn = n.noise(uv, 1.4, 10, 0.68, dist=0.3)
        lowz = n.ramp(s[2], 1.2, 0.0)                         # peels more near the floor and in bands
        pv = n.math("ADD", pn, n.math("MULTIPLY", lowz, 0.12 * peel))
        holes = n.ramp(pv, 0.70 - 0.08 * peel, 0.71 - 0.08 * peel)
        deep = n.ramp(pv, 0.78 - 0.05 * peel, 0.79 - 0.05 * peel)
        edge = n.math("MULTIPLY", n.ramp(pv, 0.67 - 0.08 * peel, 0.70 - 0.08 * peel), n.math("SUBTRACT", 1, holes))
        pc, pr, ph = plaster(stains=0.8)(n, uv)
        bc, br, bh = brick_fn()(n, uv)
        col = n.mix(holes, paper_c, pc)
        col = n.mix(deep, col, bc)
        col = n.mix(n.math("MULTIPLY", edge, 0.5), col, n.col("#2b2618"))       # torn edge shadow
        rough = n.mix(holes, 0.6, pr, kind="FLOAT")
        rough = n.mix(deep, rough, br, kind="FLOAT")
        h = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", 1, holes), 0.6),
                   n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", 1, deep), 0.4), n.math("MULTIPLY", edge, 0.6)))
        h = n.math("ADD", h, n.math("MULTIPLY", deep, n.math("MULTIPLY", bh, 0.4)))
        return col, rough, h
    return fn


def boards(c="#5e4330", c2="#3e2b1f", w=0.13, length=1.6, axis="x"):
    def fn(n, uv):
        s = n.sep(uv)
        a, b = (s[0], s[1]) if axis == "x" else (s[1], s[0])
        v = n.comb(a, b, 0.0)
        bc, fac = n.brick(v, length, w, c, c2, "#1d150f", mortar=0.0035, offset=0.37, bias=0.0, smooth=0.0)
        grain = n.noise(n.comb(n.math("MULTIPLY", a, 0.6), n.math("MULTIPLY", b, 22.0), 0.0), 4.0, 6, 0.6, dist=1.5)
        rings = n.ramp(n.math("FRACT", n.math("MULTIPLY", grain, 9.0)), 0.3, 0.9)
        col = n.mix(n.math("MULTIPLY", rings, 0.3), bc, n.col("#2a1d14"), blend="MULTIPLY")
        wear = n.noise(uv, 1.5, 4)
        col = n.mix(n.math("MULTIPLY", n.ramp(wear, 0.55, 0.8), 0.4), col, n.col("#8c7a62"))
        h = n.math("ADD", n.math("MULTIPLY", fac, -1.0), n.math("MULTIPLY", rings, 0.15))
        return col, n.math("ADD", 0.62, n.math("MULTIPLY", rings, 0.15)), n.math("ADD", h, 1.0)
    return fn


def tiles(c1="#cdbd9f", c2="#2a1817", size=0.25, grout="#6a675e", checker=True, cracks=0.0, chips=0.0):
    def fn(n, uv):
        s = n.sep(uv)
        v = n.comb(s[0], s[1], 0.0)
        bc, fac = n.brick(v, size, size, c1, c1, grout, mortar=0.004 * size / 0.15, offset=0.0, smooth=0.3)
        if checker:
            par = n.math("MODULO", n.math("ADD", n.math("FLOOR", n.math("DIVIDE", s[0], size)), n.math("FLOOR", n.math("DIVIDE", s[1], size))), 2.0)
            par = n.math("ABSOLUTE", par)
            col = n.mix(fac, n.mix(par, n.col(c1), n.col(c2)), n.col(grout))
        else:
            col = bc
        cell = n.voronoi(n.comb(n.math("FLOOR", n.math("DIVIDE", s[0], size)), n.math("FLOOR", n.math("DIVIDE", s[1], size)), 0.0),
                         1.0, out="Color")
        col = n.mix(0.08, col, cell, blend="OVERLAY")                       # tile-to-tile variation
        h = n.math("SUBTRACT", 1.0, fac)
        rough = n.mix(fac, n.math("ADD", 0.16, n.math("MULTIPLY", n.noise(uv, 4.0, 4), 0.12)), 0.8, kind="FLOAT")
        if cracks:
            cr = n.voronoi(uv, 7.0, feature="DISTANCE_TO_EDGE")
            crm = n.math("MULTIPLY", n.ramp(cr, 0.006, 0.0), n.ramp(n.noise(uv, 2.0, 3), 0.6 - 0.2 * cracks, 0.62 - 0.2 * cracks))
            col = n.mix(crm, col, n.col("#3a3122"))
            h = n.math("SUBTRACT", h, n.math("MULTIPLY", crm, 0.8))
        if chips:
            ch = n.ramp(n.noise(uv, 9.0, 6, 0.7), 0.7 - 0.1 * chips, 0.72 - 0.1 * chips)
            ch = n.math("MULTIPLY", ch, n.math("SUBTRACT", 1.0, fac))
            col = n.mix(ch, col, n.col("#77705f"))
            h = n.math("SUBTRACT", h, n.math("MULTIPLY", ch, 0.5))
        return col, rough, h
    return fn


def twotone(lower="#3f5a4b", upper="#a39a7f", split=1.25):
    """ref4: institutional wall, green painted dado below, stained beige render above, flaking at the line."""
    def fn(n, uv):
        tc = n.node("ShaderNodeTexCoord")
        z = n.sep(tc.outputs["Object"])[2]
        nz = n.noise(uv, 3.0, 10, 0.65)
        line = n.ramp(z, split - 0.004, split + 0.004)
        lo = n.mix(nz, n.col(lower), n.col("#2f4538"))
        hi_c, hi_r, hi_h = plaster(upper, "#857c63", stains=1.4)(n, uv)
        col = n.mix(line, lo, hi_c)
        flake = n.math("MULTIPLY", n.ramp(n.noise(uv, 8.0, 8, 0.7), 0.62, 0.64), n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", z, split)), 0.25, 0.0))
        col = n.mix(flake, col, n.col("#6f6a5c"))
        drip = n.math("MULTIPLY", n.ramp(n.noise(n.comb(n.math("MULTIPLY", n.sep(uv)[0], 20), n.math("MULTIPLY", n.sep(uv)[1], 20), n.math("MULTIPLY", z, 0.8)), 1.5, 5), 0.6, 0.8),
                      n.ramp(z, 2.6, 1.2))
        col = n.mix(n.math("MULTIPLY", drip, 0.5), col, n.col("#3e3424"), blend="MULTIPLY")
        rough = n.mix(line, 0.45, hi_r, kind="FLOAT")
        return col, rough, n.math("ADD", hi_h, n.math("MULTIPLY", flake, -0.6))
    return fn


def concrete(c="#6c6961", c2="#545149"):
    def fn(n, uv):
        nz = n.noise(uv, 2.5, 10, 0.65)
        pores = n.ramp(n.noise(uv, 180.0, 2, 0.5), 0.68, 0.7)
        col = n.mix(nz, n.col(c), n.col(c2))
        col = n.mix(n.math("MULTIPLY", pores, 0.5), col, n.col("#2e2c28"))
        cr = n.math("MULTIPLY", n.ramp(n.voronoi(uv, 1.2, feature="DISTANCE_TO_EDGE"), 0.004, 0.0), n.ramp(n.noise(uv, 1.0), 0.5, 0.6))
        col = n.mix(cr, col, n.col("#25231f"))
        h = n.math("SUBTRACT", n.math("ADD", n.math("MULTIPLY", nz, 0.6), n.math("MULTIPLY", pores, -0.6)), cr)
        return col, n.math("ADD", 0.7, n.math("MULTIPLY", nz, 0.2)), h
    return fn


def enamel(c="#e7e1d1", chip=0.4, rust_h=None):
    def fn(n, uv):
        nz = n.noise(uv, 8.0, 6, 0.5)
        chips = n.ramp(n.noise(uv, 14.0, 8, 0.72), 0.74 - 0.08 * chip, 0.75 - 0.08 * chip)
        col = n.mix(chips, n.col(c), n.col("#2b2724"))
        col = n.mix(n.math("MULTIPLY", chips, 0.3), col, n.col("#7a4426"))
        rough = n.mix(chips, n.math("ADD", 0.16, n.math("MULTIPLY", nz, 0.08)), 0.7, kind="FLOAT")
        h = n.math("MULTIPLY", chips, -1.0)
        if rust_h is not None:
            tc = n.node("ShaderNodeTexCoord")
            z = n.sep(tc.outputs["Object"])[2]
            rn = n.noise(uv, 5.0, 10, 0.7)
            rm = n.ramp(n.math("ADD", z, n.math("MULTIPLY", rn, 0.18)), rust_h + 0.12, rust_h - 0.02)
            rcol = n.mix(n.noise(uv, 30.0, 6), n.col("#7b3d1c"), n.col("#3d1f10"))
            col = n.mix(rm, col, rcol)
            rough = n.mix(rm, rough, 0.85, kind="FLOAT")
            h = n.math("ADD", h, n.math("MULTIPLY", rm, n.math("MULTIPLY", rn, 0.8)))
        return col, rough, h
    return fn


def metal(c="#b9bcc0", r=0.28, scratches=0.4):
    def fn(n, uv):
        s = n.sep(uv)
        brush = n.noise(n.comb(n.math("MULTIPLY", s[0], 80), n.math("MULTIPLY", s[1], 1.5), s[2]), 3.0, 4)
        sc = n.math("MULTIPLY", n.ramp(n.voronoi(n.comb(n.math("MULTIPLY", s[0], 6), s[1], s[2]), 140.0, feature="DISTANCE_TO_EDGE"), 0.004, 0.0),
                    n.ramp(n.noise(uv, 5.0, 3), 0.55, 0.65))
        col = n.mix(n.math("MULTIPLY", brush, 0.2), n.col(c), (0.3, 0.3, 0.3, 1), blend="OVERLAY")
        rough = n.math("ADD", r, n.math("ADD", n.math("MULTIPLY", brush, 0.1), n.math("MULTIPLY", sc, scratches * 0.3)))
        return col, rough, n.math("MULTIPLY", sc, -0.3 * scratches)
    return fn


def rust_metal(c="#4d5a5e", rust=0.5):
    """Painted cast iron flaking to rust (meter housing, pipes, hinges)."""
    def fn(n, uv):
        nz = n.noise(uv, 6.0, 10, 0.7)
        rm = n.ramp(nz, 0.66 - 0.15 * rust, 0.68 - 0.15 * rust)
        edge = n.ramp(nz, 0.6 - 0.15 * rust, 0.66 - 0.15 * rust)
        rcol = n.mix(n.noise(uv, 40.0, 6), n.col("#7c3f1d"), n.col("#3a1c0e"))
        col = n.mix(rm, n.col(c), rcol)
        col = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", edge, rm), 0.5), col, n.col("#c9b08a"))
        rough = n.mix(rm, 0.45, 0.9, kind="FLOAT")
        h = n.math("ADD", n.math("MULTIPLY", rm, -0.6), n.math("MULTIPLY", rm, n.math("MULTIPLY", n.noise(uv, 60.0, 4), 0.8)))
        return col, rough, h
    return fn


def glass_extra(rough_var=0.25, tint="#dfe6e2", smudge=0.6, streaks=0.0):
    def ex(n, bsdf):
        bsdf.inputs["IOR"].default_value = 1.5
        tc = n.node("ShaderNodeTexCoord")
        uv = tc.outputs["UV"]
        sm = n.ramp(n.noise(uv, 3.0, 8, 0.65), 0.45, 0.8)
        r = n.math("ADD", 0.02, n.math("MULTIPLY", sm, rough_var * smudge))
        for l in list(bsdf.inputs["Base Color"].links):
            n.l.remove(l)
        bsdf.inputs["Base Color"].default_value = hexc(tint)
        n.link(n.math("ADD", 0.06 + 0.1 * (tint != "#eef2f0"), n.math("MULTIPLY", sm, 0.18 * smudge), clamp=True), bsdf.inputs["Alpha"])
        if streaks:
            s = n.sep(uv)
            st = n.ramp(n.noise(n.comb(n.math("MULTIPLY", s[0], 30), n.math("MULTIPLY", s[1], 30), n.math("MULTIPLY", s[2], 1.5)),
                                3.0, 4, 0.5), 0.55, 0.7)
            drops = n.ramp(n.voronoi(uv, 90.0), 0.25, 0.0)
            bp = n.node("ShaderNodeBump")
            bp.inputs["Strength"].default_value = 0.6 * streaks
            n.link(n.math("ADD", st, n.math("MULTIPLY", drops, 0.8)), bp.inputs["Height"])
            n.link(bp.outputs["Normal"], bsdf.inputs["Normal"])
        n.link(r, bsdf.inputs["Roughness"])
    return ex


def emissive_extra(color="#fff3d6", strength=0.0):
    def ex(n, bsdf):
        bsdf.inputs["Emission Color"].default_value = hexc(color)
        bsdf.inputs["Emission Strength"].default_value = strength
    return ex


def fabric(c="#5e6a46", c2="#4a5537", scale=900.0):
    def fn(n, uv):
        s = n.sep(uv)
        wx = n.math("SINE", n.math("MULTIPLY", s[0], scale))
        wy = n.math("SINE", n.math("MULTIPLY", n.math("ADD", s[1], s[2]), scale))
        weave = n.math("MULTIPLY", n.math("ADD", wx, wy), 0.25)
        fade = n.noise(uv, 2.0, 6, 0.6)
        col = n.mix(fade, n.col(c), n.col(c2))
        col = n.mix(n.math("MULTIPLY", n.math("ADD", weave, 0.5), 0.2), col, n.col("#222018"), blend="MULTIPLY")
        return col, 0.9, n.math("ADD", weave, 0.5)
    return fn


def leather(c="#8b6a44", c2="#5e4329"):
    def fn(n, uv):
        cells = n.voronoi(uv, 700.0, feature="DISTANCE_TO_EDGE")
        crease = n.math("MULTIPLY", n.ramp(cells, 0.03, 0.0), 0.35)
        wear = n.noise(uv, 18.0, 6, 0.6)
        col = n.mix(wear, n.col(c), n.col(c2))
        col = n.mix(n.math("MULTIPLY", crease, 0.4), col, n.col("#2b1d10"))
        dirt = n.ramp(n.noise(uv, 9.0, 8, 0.7), 0.55, 0.8)
        col = n.mix(n.math("MULTIPLY", dirt, 0.6), col, n.col("#3a3328"), blend="MULTIPLY")
        return col, n.math("ADD", 0.68, n.math("MULTIPLY", wear, 0.2)), n.math("SUBTRACT", 0.0, crease)
    return fn


def food_stew():
    def fn(n, uv):
        nz = n.noise(uv, 40.0, 8, 0.6)
        big = n.noise(uv, 9.0, 4, 0.5)
        col = n.mix(big, n.col("#6a3416"), n.col("#8a4a1f"))
        fat = n.ramp(n.voronoi(uv, 60.0), 0.08, 0.0)
        col = n.mix(n.math("MULTIPLY", fat, 0.5), col, n.col("#c08a3e"))
        flecks = n.ramp(n.noise(uv, 120.0, 2), 0.72, 0.74)
        col = n.mix(flecks, col, n.col("#2f4a1b"))                   # herbs
        return col, n.math("ADD", 0.22, n.math("MULTIPLY", nz, 0.2)), n.math("ADD", n.math("MULTIPLY", nz, 0.5), big)
    return fn


def bread():
    def fn(n, uv):
        nz = n.noise(uv, 30.0, 8, 0.65)
        pores = n.ramp(n.voronoi(uv, 140.0), 0.12, 0.0)
        tc = n.node("ShaderNodeTexCoord")
        z = n.sep(tc.outputs["Object"])[2]
        crust = n.ramp(n.math("ADD", n.math("ABSOLUTE", z), n.math("MULTIPLY", nz, 0.003)), 0.004, 0.008)
        crumb = n.mix(pores, n.col("#e4cf9e"), n.col("#b99a62"))
        col = n.mix(crust, crumb, n.mix(nz, n.col("#9a5a26"), n.col("#6b3612")))
        return col, n.math("ADD", 0.7, n.math("MULTIPLY", nz, 0.2)), n.math("SUBTRACT", nz, pores)
    return fn


def paper(c="#e6dfc8", aged=0.6):
    def fn(n, uv):
        nz = n.noise(uv, 6.0, 8, 0.6)
        fib = n.noise(uv, 400.0, 2, 0.5)
        col = n.mix(n.math("MULTIPLY", nz, aged), n.col(c), n.col("#b39a62"), blend="MULTIPLY")
        foxing = n.ramp(n.noise(uv, 25.0, 4, 0.6), 0.7, 0.75)
        col = n.mix(n.math("MULTIPLY", foxing, aged * 0.6), col, n.col("#8a6235"))
        return col, 0.92, n.math("ADD", n.math("MULTIPLY", fib, 0.3), nz)
    return fn


def siding(c="#7f8a7e", wood="#7b7468"):
    def fn(n, uv):
        nz = n.noise(uv, 2.2, 10, 0.7)
        peel = n.ramp(nz, 0.6, 0.62)
        grain = n.noise(n.comb(n.math("MULTIPLY", n.sep(uv)[0], 0.5), n.math("MULTIPLY", n.sep(uv)[1], 0.5),
                               n.math("MULTIPLY", n.sep(uv)[2], 25)), 6.0, 6, 0.6, dist=1.0)
        wcol = n.mix(grain, n.col(wood), n.col("#4f4a42"))
        pcol = n.mix(n.noise(uv, 1.0, 4), n.col(c), n.col("#5f6b60"))
        col = n.mix(peel, pcol, wcol)
        edge = n.math("MULTIPLY", n.ramp(nz, 0.55, 0.6), n.math("SUBTRACT", 1, peel))
        col = n.mix(n.math("MULTIPLY", edge, 0.4), col, n.col("#d8d4c4"))
        return col, n.mix(peel, 0.55, 0.85, kind="FLOAT"), n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", 1, peel), 0.5),
                                                                      n.math("MULTIPLY", grain, peel))
    return fn


def plastic(c="#e0a41d", r=0.45, tex=0.5):
    def fn(n, uv):
        nz = n.noise(uv, 300.0, 2, 0.5)
        big = n.noise(uv, 8.0, 4)
        col = n.mix(n.math("MULTIPLY", big, 0.15), n.col(c), (0.2, 0.2, 0.2, 1), blend="OVERLAY")
        return col, n.math("ADD", r, n.math("MULTIPLY", nz, 0.1)), n.math("MULTIPLY", nz, tex)
    return fn


def boot_dust_extra(mask_img):
    """Dust layer decal: alpha = dust density x (1 - boot print mask)."""
    def ex(n, bsdf):
        tc = n.node("ShaderNodeTexCoord")
        it = n.node("ShaderNodeTexImage", image=mask_img, interpolation="Linear", extension="CLIP")
        n.link(tc.outputs["Generated"], it.inputs["Vector"])
        dens = n.ramp(n.noise(tc.outputs["UV"], 2.5, 8, 0.65), 0.15, 0.7)
        edge = n.ramp(n.sep(tc.outputs["Generated"])[0], 0.0, 0.12)        # thinner near the door (draught)
        a = n.math("MULTIPLY", n.math("MULTIPLY", n.math("ADD", 0.45, n.math("MULTIPLY", dens, 0.55)),
                                      n.math("SUBTRACT", 1.0, it.outputs["Color"])), n.math("ADD", 0.5, n.math("MULTIPLY", edge, 0.5)))
        dust = n.node("ShaderNodeValue", label="DUST_AMOUNT")
        dust.outputs[0].default_value = 1.0
        n.link(n.math("MULTIPLY", a, dust.outputs[0], clamp=True), bsdf.inputs["Alpha"])
    return ex


def build_materials():
    L = layers_group()
    M = material
    # walls / shells
    M("PBR_wallpaper_peel", wallpaper_peel(), dust=0.2, grime=0.7)
    M("PBR_plaster_stained", plaster(stains=1.0), dust=0.15, grime=0.6)
    M("PBR_ceiling_plaster", plaster("#c4bba6", "#a99d84", stains=1.2), grime=0.4)
    M("PBR_brick", brick_fn(), dust=0.2, grime=0.5, bump=0.8)
    M("PBR_floorboards", boards(), dust=0.0, grime=0.5)
    M("PBR_porch_boards", boards("#6e6a62", "#4b4740", w=0.11, length=2.4), grime=0.6, wet=0.7)
    M("PBR_siding", siding(), grime=0.6, wet=0.4)
    M("PBR_trim_paint", flat("#d9d3c2", 0.55, 0.08), grime=0.6, wet=0.3)
    M("PBR_door_paint", siding("#5a1f1c", "#6e5b44"), grime=0.55)
    M("PBR_checker_tile", tiles(chips=0.5), dust=0.3, grime=0.5)
    M("PBR_checker_tile_clean", tiles(chips=0.2), dust=0.0, grime=0.1)
    M("PBR_splash_tile", tiles("#d8d1b8", "#d8d1b8", 0.108, "#8a836f", checker=False, cracks=0.4, chips=0.3), dust=0.4, grime=0.6)
    M("PBR_splash_tile_clean", tiles("#e0dac4", "#e0dac4", 0.108, "#9a937f", checker=False, cracks=0.1), grime=0.15)
    M("PBR_ward_tile", tiles("#d6cda2", "#d6cda2", 0.15, "#5e5844", checker=False, cracks=1.0, chips=0.6), grime=0.85, wet=0.3)
    M("PBR_concrete_wet", concrete(), grime=0.7, wet=0.85)
    M("PBR_concrete", concrete("#77746c", "#5f5c55"), grime=0.6, dust=0.3)
    M("PBR_kitchen_wall", plaster("#b7b48d", "#9a9671", stains=0.8), dust=0.2, grime=0.6)
    M("PBR_kitchen_wall_clean", plaster("#c9c69e", "#b9b68f", stains=0.1), grime=0.1)
    M("PBR_basement_paint", plaster("#4f6b63", "#3d554e", stains=1.0), grime=0.8, wet=0.25)
    M("PBR_basement_twotone", twotone(), grime=0.8, wet=0.2)
    # wood / furniture
    M("PBR_wood_painted", siding("#c7c1a6", "#7a6a52"), dust=0.6, grime=0.5)
    M("PBR_wood_painted_clean", flat("#cfc9ad", 0.45, 0.05), grime=0.1)
    M("PBR_wood_dark", boards("#4b3324", "#3a271b", w=0.09, length=0.9), dust=0.6, grime=0.4)
    M("PBR_wood_dark_clean", boards("#5a3e2b", "#4a3222", w=0.09, length=0.9), grime=0.05)
    M("PBR_wood_raw", boards("#8a7558", "#6e5c43", w=0.2, length=3.0), grime=0.6, dust=0.3)
    M("PBR_formica", flat("#9fb3a6", 0.35, 0.05, h=0.1), dust=0.6, grime=0.5)
    M("PBR_formica_clean", flat("#a8bdb0", 0.3, 0.03), grime=0.05)
    # metals / enamel
    M("PBR_enamel_cream", enamel("#e6dcc2", 0.6), dust=0.6, grime=0.6)
    M("PBR_enamel_cream_clean", enamel("#ece4cd", 0.25), grime=0.1)
    M("PBR_enamel_fridge", enamel("#dcd6c4", 0.5, rust_h=0.12), dust=0.6, grime=0.6)
    M("PBR_enamel_fridge_clean", enamel("#e8e2cf", 0.25, rust_h=0.06), grime=0.1)
    M("PBR_chrome", metal("#d4d6d8", 0.12, 0.6), dust=0.3, grime=0.4, metallic=1.0)
    M("PBR_chrome_clean", metal("#dadcde", 0.08, 0.2), metallic=1.0)
    M("PBR_cast_iron", rust_metal("#2a2a2a", 0.35), grime=0.5, metallic=0.6)
    M("PBR_meter_paint", rust_metal("#5f6f6c", 0.45), grime=0.6, wet=0.6, metallic=0.2)
    M("PBR_pipe_paint", rust_metal("#6f6a5a", 0.55), grime=0.6, wet=0.5, metallic=0.3)
    M("PBR_brass", metal("#b08d4a", 0.3, 0.5), grime=0.5, metallic=1.0)
    M("PBR_steel_dark", metal("#5a5d60", 0.4, 0.6), grime=0.5, metallic=1.0)
    M("PBR_galvanized", rust_metal("#8f9496", 0.25), grime=0.5, wet=0.5, metallic=0.8)
    # glass / emissive
    M("PBR_glass_dirty", flat("#dfe6e2", 0.05), extra=glass_extra(0.5, smudge=1.0))
    M("PBR_glass_wet", flat("#dfe6e2", 0.05), extra=glass_extra(0.3, smudge=0.6, streaks=1.0))
    M("PBR_glass_clean", flat("#eef2f0", 0.02), extra=glass_extra(0.05, smudge=0.2))
    M("PBR_windscreen_rain", flat("#e8eeee", 0.02), extra=glass_extra(0.15, smudge=0.5, streaks=1.5))
    M("EMIT_window_glow", flat("#2a2f2c", 0.2), extra=emissive_extra("#ffb860", 0.0))
    M("EMIT_bulb", flat("#e9e4d8", 0.1), extra=emissive_extra("#ffe2b0", 0.0))
    M("EMIT_tube", flat("#eef3f2", 0.2), extra=emissive_extra("#dff4ff", 0.0))
    M("EMIT_screen", flat("#0c1210", 0.08), extra=emissive_extra("#7dffb0", 0.0))
    M("EMIT_dash_lamp", flat("#1a120c", 0.2), extra=emissive_extra("#ff9a3a", 0.0))
    # soft / organic
    M("PBR_curtain", fabric("#6a7550", "#56603f"), dust=0.6, grime=0.5)
    M("PBR_curtain_clean", fabric("#7a8a5c", "#6c7b50"))
    M("PBR_sleeve", fabric("#2b2c2f", "#1d1e21", 2600.0), grime=0.3)
    M("PBR_seat_fabric", fabric("#3c3e42", "#2c2e31", 1500.0), grime=0.6)
    M("PBR_glove_leather", leather(), grime=0.5)
    M("PBR_glove_canvas", fabric("#8a7a55", "#6e6042", 2000.0), grime=0.7)
    M("PBR_ceramic", flat("#efe9dc", 0.12, 0.03, h=0.02))
    M("PBR_ceramic_blue", flat("#3a5b86", 0.15, 0.05))
    M("PBR_sink_ceramic", flat("#e5e0d2", 0.15, 0.05), dust=0.5, grime=0.6)
    M("PBR_sink_ceramic_clean", flat("#ece8dc", 0.12, 0.03))
    M("PBR_stew", food_stew(), bump=0.6)
    M("PBR_potato", flat("#d8c07a", 0.35, 0.1, h=0.3))
    M("PBR_carrot", flat("#d56a1f", 0.35, 0.1, h=0.2))
    M("PBR_meat", flat("#5a2c18", 0.45, 0.15, h=0.5))
    M("PBR_bread", bread(), bump=0.8)
    M("PBR_water", flat("#c9d6d6", 0.02), extra=glass_extra(0.0, smudge=0.0))
    M("PBR_paper_aged", paper(), dust=0.2)
    M("PBR_paper_white", paper("#efece2", 0.15))
    M("PBR_envelope", paper("#d8c99c", 0.9), dust=0.5, grime=0.3)
    M("PBR_ink", flat("#1e2a4a", 0.6, 0.05))
    M("PBR_paint_red", flat("#8c1d18", 0.6, 0.15), grime=0.5)
    M("PBR_paint_white", flat("#d8d2c0", 0.7, 0.2), grime=0.6)
    M("PBR_rubber", plastic("#1b1b1c", 0.75, 0.8), grime=0.4)
    M("PBR_hose", plastic("#24442f", 0.55, 0.3), grime=0.6, wet=0.5)
    M("PBR_plastic_yellow", plastic("#d99f19", 0.42), grime=0.4)
    M("PBR_plastic_dark", plastic("#2a2b2d", 0.55, 0.9), grime=0.4, dust=0.3)
    M("PBR_dial_face", paper("#f1ece0", 0.25))
    M("PBR_clock_face", paper("#ece2c6", 0.7), dust=0.4)
    M("PBR_moth_wing", flat("#8a7f6a", 0.8, 0.2))
    return MAT
