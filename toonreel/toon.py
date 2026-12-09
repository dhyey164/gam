"""Cel / toon shading helpers for Blender (EEVEE).

Implements the BlenderVitals "Toon Shader in 1 Minute" recipe in code:

    Diffuse BSDF -> Shader to RGB -> Color Ramp (Constant, split at 0.5) -> output
    shadow colour = lit colour with its HSV value divided down
    Color Management -> View Transform: Standard
    Outline: Solidify (flip normals, material offset 1) + black emission
             material with backface culling

One addition: every ramp output is multiplied by a shared "DayTint" colour
(a node group used by all materials). Keyframing that one colour tints the
whole scene for night / dawn / day, which a constant ramp can't do by itself.
"""
import colorsys

import bmesh
import bpy

class _LivePrefs:
    """Always the current preferences: read_factory_settings() replaces them, so a
    reference captured at import time would silently stop working."""

    @property
    def edit(self):
        return bpy.context.preferences.edit


_prefs = _LivePrefs()


# ---------------------------------------------------------------- colours
def srgb(hex_or_rgb):
    """'#RRGGBB' (or 0-1 sRGB tuple) -> linear RGBA tuple Blender expects."""
    if isinstance(hex_or_rgb, str):
        h = hex_or_rgb.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        rgb = list(hex_or_rgb)

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (*[lin(c) for c in rgb], 1.0)


def shadow_of(rgba, value_factor):
    """Tutorial step: same colour, HSV value divided down."""
    h, s, v = colorsys.rgb_to_hsv(*rgba[:3])
    return (*colorsys.hsv_to_rgb(h, min(1.0, s * 1.08), v * value_factor), 1.0)


# ---------------------------------------------------------------- keyframes
def key(target, path, frame, value=None, interp="BEZIER"):
    """Set + keyframe a property with a chosen interpolation."""
    _prefs.edit.keyframe_new_interpolation_type = interp
    if value is not None:
        setattr(target, path, value)
    target.keyframe_insert(path, frame=frame)
    set_interp(target, path, frame, interp)


def action_fcurves(action):
    """All fcurves of an action (Blender 5 layered actions or legacy)."""
    try:
        fcs = action.fcurves
        if fcs is not None:
            return list(fcs)
    except AttributeError:
        pass
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


def set_interp(target, path, frame, interp):
    """Force the interpolation of the key just inserted (the preference is ignored headless)."""
    idd = target.id_data
    ad = idd.animation_data
    if not ad or not ad.action:
        return
    full = target.path_from_id(path) if target is not idd else path
    for fc in action_fcurves(ad.action):
        if fc.data_path == full:
            for kp in reversed(fc.keyframe_points):
                if abs(kp.co.x - frame) < 0.01:
                    kp.interpolation = interp
                    break


# ---------------------------------------------------------------- materials
class Toon:
    def __init__(self, shadow_value=0.6, outline_color="#1c1b22"):
        self.shadow_value = shadow_value
        self._cache = {}
        self.tint = self._make_tint_group()
        self.ink = self._make_outline_material(outline_color)

    def _make_tint_group(self):
        ng = bpy.data.node_groups.new("DayTint", "ShaderNodeTree")
        ng.interface.new_socket(name="Color", in_out="OUTPUT", socket_type="NodeSocketColor")
        out = ng.nodes.new("NodeGroupOutput")
        rgb = ng.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = (1, 1, 1, 1)
        ng.links.new(rgb.outputs[0], out.inputs[0])
        return rgb.outputs[0]  # keyframe .default_value on this socket

    def _make_outline_material(self, color):
        m = bpy.data.materials.new("Ink")
        m.use_backface_culling = True
        m.use_backface_culling_shadow = True
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = srgb(color)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return m

    def material(self, color, shadow_value=None):
        """Cel material: Diffuse -> Shader to RGB -> constant ramp (x DayTint)."""
        sv = self.shadow_value if shadow_value is None else shadow_value
        k = (color, sv)
        if k in self._cache:
            return self._cache[k]
        lit = srgb(color)
        m = bpy.data.materials.new(f"Toon_{color}")
        nt = m.node_tree
        nt.nodes.clear()
        n = nt.nodes
        diffuse = n.new("ShaderNodeBsdfDiffuse")
        s2rgb = n.new("ShaderNodeShaderToRGB")
        ramp = n.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = shadow_of(lit, sv)
        ramp.color_ramp.elements[1].position = 0.5
        ramp.color_ramp.elements[1].color = lit
        tint = n.new("ShaderNodeGroup")
        tint.node_tree = bpy.data.node_groups["DayTint"]
        mul = n.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        emit = n.new("ShaderNodeEmission")
        out = n.new("ShaderNodeOutputMaterial")
        L = nt.links.new
        L(diffuse.outputs[0], s2rgb.inputs[0])
        L(s2rgb.outputs["Color"], ramp.inputs["Fac"])
        L(ramp.outputs["Color"], mul.inputs[0])
        L(tint.outputs[0], mul.inputs[1])
        L(mul.outputs[0], emit.inputs["Color"])
        L(emit.outputs[0], out.inputs["Surface"])
        self._cache[k] = m
        return m

    def glow(self, color, strength=1.0):
        """Plain emission (lamp bulbs, lit windows): ignores the ramp."""
        m = bpy.data.materials.new(f"Glow_{color}")
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = srgb(color)
        em.inputs["Strength"].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return m

    def outline(self, obj, thickness=0.035):
        """Inverted-hull outline: Solidify, flipped normals, material offset 1."""
        obj.data.materials.append(self.ink)
        mod = obj.modifiers.new("Outline", "SOLIDIFY")
        mod.thickness = thickness
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.use_rim = False
        mod.use_even_offset = True
        mod.material_offset = 1
        return obj


# ---------------------------------------------------------------- meshes
def _finish(name, bm, smooth=False):
    if smooth:
        for f in bm.faces:
            f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def box_mesh(name, sx, sy, sz, origin="bottom"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z = v.co.z * sz + (sz / 2 if origin == "bottom" else 0)
    return _finish(name, bm)


def cylinder_mesh(name, r, h, segs=24, r2=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    for v in bm.verts:
        v.co.z += h / 2
    return _finish(name, bm, smooth)


def sphere_mesh(name, r, segs=24, rings=12, squash=1.0, origin="center"):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co.z *= squash
        if origin == "bottom":
            v.co.z += r * squash
    return _finish(name, bm, smooth=True)


def poly_mesh(name, verts, faces, smooth=False):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(name, bm, smooth)


class MB:
    """Mesh builder: merge many boxes/beams/cylinders into one object.

    Separate islands in one mesh still get their own outline from the
    Solidify hull, so a row of shingles or a wall of studs stays one object.
    """

    def __init__(self):
        from mathutils import Matrix, Vector  # noqa: F401  (bpy-side import)
        self.bm = bmesh.new()

    @staticmethod
    def _rot4(rot):
        from mathutils import Euler, Matrix
        if rot is None:
            return Matrix.Identity(4)
        if isinstance(rot, Matrix):
            return rot.to_4x4()
        return Euler(rot).to_matrix().to_4x4()

    def box(self, center, size, rot=None):
        from mathutils import Matrix, Vector
        M = Matrix.Translation(Vector(center)) @ self._rot4(rot) @ Matrix.Diagonal((*size, 1.0))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        return self

    def span(self, x0, x1, y0, y1, z0, z1):
        """Axis-aligned box from min/max corners."""
        return self.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                        (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))

    def beam(self, p0, p1, w, h, up=(0, 0, 1)):
        """Rectangular beam between two points (w across, h 'up')."""
        from mathutils import Matrix, Vector
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        x = d.normalized()
        u = Vector(up)
        if abs(x.dot(u)) > 0.99:
            u = Vector((1, 0, 0)) if abs(x.x) < 0.9 else Vector((0, 1, 0))
        y = u.cross(x).normalized()
        z = x.cross(y)
        R = Matrix((x, y, z)).transposed()
        M = Matrix.Translation((p0 + p1) / 2) @ R.to_4x4() @ Matrix.Diagonal((L, w, h, 1))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        return self

    def cyl(self, center, r, h, segs=16, rot=None, r2=None, smooth=True):
        from mathutils import Matrix, Vector
        M = Matrix.Translation(Vector(center)) @ self._rot4(rot)
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=segs, radius1=r,
                                    radius2=r if r2 is None else r2, depth=h, matrix=M)
        if smooth:
            for v in res["verts"]:
                for f in v.link_faces:
                    if len(f.verts) == 4:
                        f.smooth = True
        return self

    def sphere(self, center, r, scale=(1, 1, 1), segs=16, rings=10):
        from mathutils import Matrix, Vector
        M = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((*scale, 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=segs, v_segments=rings, radius=r, matrix=M)
        for v in res["verts"]:
            for f in v.link_faces:
                f.smooth = True
        return self

    def poly(self, verts, faces):
        vs = [self.bm.verts.new(v) for v in verts]
        for f in faces:
            self.bm.faces.new([vs[i] for i in f])
        return self

    def empty(self):
        return len(self.bm.verts) == 0

    def obj(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        return _finish(name, self.bm)


# ---------------------------------------------------------------- render
def setup_render(scene, width=1080, height=1920, fps=30, samples=16):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = "Standard"  # tutorial step
    scene.view_settings.look = "None"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
