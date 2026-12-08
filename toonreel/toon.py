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

_prefs = bpy.context.preferences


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
