"""Anime-style cel materials: hard 2-tone (+ highlight band) with cool hue-shifted shadows,
rim light, procedural surface textures, light screentone in shadows; animated water;
screen-space gradient sky.

Everything is still the BlenderVitals recipe at its core (Diffuse -> Shader to RGB ->
constant ramp -> emission), with extra node layers on top.
"""
import colorsys

import bpy

from toonreel.toon import Toon, set_interp, srgb

# texture kinds -> (builder, amplitude)
TEX_AMP = {"paint": 0.10, "grass": 0.16, "soil": 0.22, "stone": 0.26, "wood": 0.2, "leaf": 0.2,
           "scales": 0.1, "bark": 0.22, "deeprock": 0.26, "none": 0.0}


def anime_shadow(rgba, v=0.56):
    """shadow = darker and cooler (multiplied toward blue-violet), slightly more saturated"""
    r, g, b = (c * v for c in rgba[:3])
    r, g, b = r * 0.86, g * 0.9, b * 1.12 + 0.004
    h, s, val = colorsys.rgb_to_hsv(min(r, 1), min(g, 1), min(b, 1))
    r, g, b = colorsys.hsv_to_rgb(h, min(1.0, s * 1.08), val)
    return (r, g, b, 1.0)


def highlight(rgba, k=1.16):
    h, s, val = colorsys.rgb_to_hsv(*rgba[:3])
    r, g, b = colorsys.hsv_to_rgb(h, s * 0.9, min(1.0, val * k + 0.02))
    return (r, g, b, 1.0)


class Anime(Toon):
    def __init__(self, shadow_value=0.56, outline_color="#141626", tone=0.07, rim=0.2):
        super().__init__(shadow_value, outline_color)
        self.tone, self.rim = tone, rim

    # ------------------------------------------------------------ texture factor (0..1)
    def _tex(self, n, L, kind):
        tc = n.new("ShaderNodeTexCoord")
        if kind in ("paint", "none"):
            t = n.new("ShaderNodeTexNoise")
            t.inputs["Scale"].default_value = 1.6
            t.inputs["Detail"].default_value = 3.0
            L(tc.outputs["Object"], t.inputs["Vector"])
            return t.outputs["Fac"]
        if kind == "grass":
            w = n.new("ShaderNodeTexWave")
            w.inputs["Scale"].default_value = 3.0
            w.inputs["Distortion"].default_value = 6.0
            w.inputs["Detail"].default_value = 2.0
            L(tc.outputs["Object"], w.inputs["Vector"])
            nz = n.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 0.6
            L(tc.outputs["Object"], nz.inputs["Vector"])
            m = n.new("ShaderNodeMath")
            m.operation = "MULTIPLY_ADD"
            L(w.outputs["Fac"], m.inputs[0])
            m.inputs[1].default_value = 0.5
            L(nz.outputs["Fac"], m.inputs[2])
            h = n.new("ShaderNodeMath")
            h.operation = "MULTIPLY"
            L(m.outputs[0], h.inputs[0])
            h.inputs[1].default_value = 0.7
            return h.outputs[0]
        if kind in ("soil", "bark"):
            v = n.new("ShaderNodeTexVoronoi")
            v.inputs["Scale"].default_value = 9.0 if kind == "soil" else 5.0
            L(tc.outputs["Object"], v.inputs["Vector"])
            s = n.new("ShaderNodeMath")
            s.operation = "GREATER_THAN"
            L(v.outputs["Distance"], s.inputs[0])
            s.inputs[1].default_value = 0.16
            nz = n.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 2.5
            L(tc.outputs["Object"], nz.inputs["Vector"])
            m = n.new("ShaderNodeMath")
            m.operation = "MULTIPLY"
            L(s.outputs[0], m.inputs[0])
            L(nz.outputs["Fac"], m.inputs[1])
            return m.outputs[0]
        if kind == "stone":
            v = n.new("ShaderNodeTexVoronoi")
            v.feature = "DISTANCE_TO_EDGE"
            v.inputs["Scale"].default_value = 3.5
            L(tc.outputs["Object"], v.inputs["Vector"])
            s = n.new("ShaderNodeMath")
            s.operation = "GREATER_THAN"
            L(v.outputs["Distance"], s.inputs[0])
            s.inputs[1].default_value = 0.04
            nz = n.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 3.0
            L(tc.outputs["Object"], nz.inputs["Vector"])
            m = n.new("ShaderNodeMath")
            m.operation = "MULTIPLY"
            L(s.outputs[0], m.inputs[0])
            L(nz.outputs["Fac"], m.inputs[1])
            return m.outputs[0]
        if kind == "wood":
            w = n.new("ShaderNodeTexWave")
            w.wave_type = "BANDS"
            w.bands_direction = "Z"
            w.inputs["Scale"].default_value = 4.0
            w.inputs["Distortion"].default_value = 4.0
            L(tc.outputs["Object"], w.inputs["Vector"])
            return w.outputs["Fac"]
        if kind == "leaf":
            v = n.new("ShaderNodeTexVoronoi")
            v.inputs["Scale"].default_value = 2.2
            L(tc.outputs["Object"], v.inputs["Vector"])
            s = n.new("ShaderNodeMath")
            s.operation = "LESS_THAN"
            L(v.outputs["Distance"], s.inputs[0])
            s.inputs[1].default_value = 0.42
            return s.outputs[0]
        if kind == "scales":
            v = n.new("ShaderNodeTexVoronoi")
            v.feature = "DISTANCE_TO_EDGE"
            v.inputs["Scale"].default_value = 26.0
            L(tc.outputs["Object"], v.inputs["Vector"])
            s = n.new("ShaderNodeMath")
            s.operation = "GREATER_THAN"
            L(v.outputs["Distance"], s.inputs[0])
            s.inputs[1].default_value = 0.06
            return s.outputs[0]
        raise ValueError(kind)

    def material(self, color, shadow_value=None, tex="paint"):
        sv = self.shadow_value if shadow_value is None else shadow_value
        k = (color, sv, tex)
        if k in self._cache:
            return self._cache[k]
        lit = srgb(color)
        m = bpy.data.materials.new(f"Anime_{color}_{tex}")
        nt = m.node_tree
        nt.nodes.clear()
        n, L = nt.nodes, nt.links.new

        diffuse = n.new("ShaderNodeBsdfDiffuse")
        s2rgb = n.new("ShaderNodeShaderToRGB")
        L(diffuse.outputs[0], s2rgb.inputs[0])
        bw = n.new("ShaderNodeRGBToBW")
        L(s2rgb.outputs["Color"], bw.inputs[0])
        ramp = n.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.interpolation = "CONSTANT"
        cr.elements[0].position = 0.0
        cr.elements[0].color = anime_shadow(lit, sv)
        cr.elements[1].position = 0.5
        cr.elements[1].color = lit
        e = cr.elements.new(0.93)
        e.color = highlight(lit)
        L(bw.outputs[0], ramp.inputs["Fac"])
        litmask = n.new("ShaderNodeMath")
        litmask.operation = "GREATER_THAN"
        L(bw.outputs[0], litmask.inputs[0])
        litmask.inputs[1].default_value = 0.5

        col = ramp.outputs["Color"]
        amp = TEX_AMP.get(tex, 0.1)
        if tex == "deeprock":     # stone texture + darken with depth (world z)
            geo = n.new("ShaderNodeNewGeometry")
            sep = n.new("ShaderNodeSeparateXYZ")
            L(geo.outputs["Position"], sep.inputs[0])
            mr = n.new("ShaderNodeMapRange")
            L(sep.outputs["Z"], mr.inputs["Value"])
            mr.inputs["From Min"].default_value = -7.5
            mr.inputs["From Max"].default_value = -2.6
            mr.inputs["To Min"].default_value = 0.42
            mr.inputs["To Max"].default_value = 1.0
            sc = n.new("ShaderNodeVectorMath")
            sc.operation = "SCALE"
            L(col, sc.inputs[0])
            L(mr.outputs[0], sc.inputs["Scale"])
            col = sc.outputs[0]
        if amp > 0:
            t = self._tex(n, L, "stone" if tex == "deeprock" else tex)
            f = n.new("ShaderNodeMath")          # 1 + amp * (t - 0.5)
            f.operation = "MULTIPLY_ADD"
            L(t, f.inputs[0])
            f.inputs[1].default_value = amp
            f.inputs[2].default_value = 1 - amp / 2
            sc = n.new("ShaderNodeVectorMath")
            sc.operation = "SCALE"
            L(col, sc.inputs[0])
            L(f.outputs[0], sc.inputs["Scale"])
            col = sc.outputs[0]

        if self.tone > 0:   # screentone dots in the shadows
            tc = n.new("ShaderNodeTexCoord")
            mul = n.new("ShaderNodeVectorMath")
            mul.operation = "MULTIPLY"
            L(tc.outputs["Window"], mul.inputs[0])
            mul.inputs[1].default_value = (90, 160, 1)
            vo = n.new("ShaderNodeTexVoronoi")
            vo.voronoi_dimensions = "2D"
            vo.inputs["Randomness"].default_value = 0.0
            L(mul.outputs[0], vo.inputs["Vector"])
            dots = n.new("ShaderNodeMath")
            dots.operation = "LESS_THAN"
            L(vo.outputs["Distance"], dots.inputs[0])
            dots.inputs[1].default_value = 0.3
            shade = n.new("ShaderNodeMath")
            shade.operation = "SUBTRACT"
            shade.inputs[0].default_value = 1.0
            L(litmask.outputs[0], shade.inputs[1])
            tone = n.new("ShaderNodeMath")
            tone.operation = "MULTIPLY"
            L(dots.outputs[0], tone.inputs[0])
            L(shade.outputs[0], tone.inputs[1])
            inv = n.new("ShaderNodeMath")       # 1 - tone*strength
            inv.operation = "MULTIPLY_ADD"
            L(tone.outputs[0], inv.inputs[0])
            inv.inputs[1].default_value = -self.tone
            inv.inputs[2].default_value = 1.0
            sc = n.new("ShaderNodeVectorMath")
            sc.operation = "SCALE"
            L(col, sc.inputs[0])
            L(inv.outputs[0], sc.inputs["Scale"])
            col = sc.outputs[0]

        if self.rim > 0:    # rim light on the lit side
            lw = n.new("ShaderNodeLayerWeight")
            lw.inputs["Blend"].default_value = 0.35
            rs = n.new("ShaderNodeMath")
            rs.operation = "GREATER_THAN"
            L(lw.outputs["Facing"], rs.inputs[0])
            rs.inputs[1].default_value = 0.74
            rm = n.new("ShaderNodeMath")
            rm.operation = "MULTIPLY"
            L(rs.outputs[0], rm.inputs[0])
            L(litmask.outputs[0], rm.inputs[1])
            rk = n.new("ShaderNodeMath")
            rk.operation = "MULTIPLY"
            L(rm.outputs[0], rk.inputs[0])
            rk.inputs[1].default_value = self.rim
            add = n.new("ShaderNodeVectorMath")
            add.operation = "ADD"
            L(col, add.inputs[0])
            L(rk.outputs[0], add.inputs[1])
            col = add.outputs[0]

        tint = n.new("ShaderNodeGroup")
        tint.node_tree = bpy.data.node_groups["DayTint"]
        mul = n.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        L(col, mul.inputs[0])
        L(tint.outputs[0], mul.inputs[1])
        emit = n.new("ShaderNodeEmission")
        out = n.new("ShaderNodeOutputMaterial")
        L(mul.outputs[0], emit.inputs["Color"])
        L(emit.outputs[0], out.inputs["Surface"])
        self._cache[k] = m
        return m

    # ------------------------------------------------------------ water
    def water(self, name, color, alpha, frames, z_top=0.0, z_bot=-1.0):
        """transparent water with depth gradient + animated caustic lines.
        returns (mat, color socket, alpha socket)"""
        m = bpy.data.materials.new(name)
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = True
        nt = m.node_tree
        nt.nodes.clear()
        n, L = nt.nodes, nt.links.new
        rgb = n.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = srgb(color)
        geo = n.new("ShaderNodeNewGeometry")
        sep = n.new("ShaderNodeSeparateXYZ")
        L(geo.outputs["Position"], sep.inputs[0])
        mr = n.new("ShaderNodeMapRange")
        L(sep.outputs["Z"], mr.inputs["Value"])
        mr.inputs["From Min"].default_value = z_bot
        mr.inputs["From Max"].default_value = z_top
        mr.inputs["To Min"].default_value = 0.62
        mr.inputs["To Max"].default_value = 1.08
        sc = n.new("ShaderNodeVectorMath")
        sc.operation = "SCALE"
        L(rgb.outputs[0], sc.inputs[0])
        L(mr.outputs[0], sc.inputs["Scale"])
        vo = n.new("ShaderNodeTexVoronoi")
        vo.voronoi_dimensions = "4D"
        vo.feature = "DISTANCE_TO_EDGE"
        vo.inputs["Scale"].default_value = 5.5
        L(geo.outputs["Position"], vo.inputs["Vector"])
        w = vo.inputs["W"]
        w.default_value = 0.0
        w.keyframe_insert("default_value", frame=1)
        set_interp(w, "default_value", 1, "LINEAR")
        w.default_value = frames / 30 * 0.9
        w.keyframe_insert("default_value", frame=frames)
        set_interp(w, "default_value", frames, "LINEAR")
        line = n.new("ShaderNodeMath")
        line.operation = "LESS_THAN"
        L(vo.outputs["Distance"], line.inputs[0])
        line.inputs[1].default_value = 0.022
        lk = n.new("ShaderNodeMath")
        lk.operation = "MULTIPLY"
        L(line.outputs[0], lk.inputs[0])
        lk.inputs[1].default_value = 0.09
        add = n.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        L(sc.outputs[0], add.inputs[0])
        L(lk.outputs[0], add.inputs[1])
        tint = n.new("ShaderNodeGroup")
        tint.node_tree = bpy.data.node_groups["DayTint"]
        mul = n.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        L(add.outputs[0], mul.inputs[0])
        L(tint.outputs[0], mul.inputs[1])
        em = n.new("ShaderNodeEmission")
        L(mul.outputs[0], em.inputs["Color"])
        tr = n.new("ShaderNodeBsdfTransparent")
        mix = n.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        out = n.new("ShaderNodeOutputMaterial")
        L(tr.outputs[0], mix.inputs[1])
        L(em.outputs[0], mix.inputs[2])
        L(mix.outputs[0], out.inputs["Surface"])
        return m, rgb.outputs[0], mix.inputs["Fac"]


def gradient_sky(world, top, horizon):
    """camera rays see a screen-space vertical gradient; lighting sees a dim ambient.
    returns (top socket, horizon socket)"""
    nt = world.node_tree
    nt.nodes.clear()
    n, L = nt.nodes, nt.links.new
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    L(tc.outputs["Window"], sep.inputs[0])
    mr = n.new("ShaderNodeMapRange")
    L(sep.outputs["Y"], mr.inputs["Value"])
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 1.0
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(mr.outputs[0], mix.inputs["Factor"])
    a, b = mix.inputs[6], mix.inputs[7]
    a.default_value = srgb(horizon)
    b.default_value = srgb(top)
    bg = n.new("ShaderNodeBackground")
    L(mix.outputs[2], bg.inputs["Color"])
    amb = n.new("ShaderNodeBackground")
    amb.inputs["Color"].default_value = (0.03, 0.03, 0.04, 1)
    lp = n.new("ShaderNodeLightPath")
    mx = n.new("ShaderNodeMixShader")
    out = n.new("ShaderNodeOutputWorld")
    L(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
    L(amb.outputs[0], mx.inputs[1])
    L(bg.outputs[0], mx.inputs[2])
    L(mx.outputs[0], out.inputs["Surface"])
    return b, a


def falling_water(name, base="#6cc8ec", light="#bfeefc", frames=900, speed=0.045, length=3.0):
    """Readable anime waterfall ribbon (opaque, not a faint glass quad): a light-to-mid cyan body, white
    streaks that scroll DOWN the ribbon (UV v = metres from the lip) so the flow direction reads at a glance,
    darker cel edges instead of an ink hull, and a `reveal` socket (metres of ribbon shown from the lip)
    so the water can visibly start flowing and stop.  returns (mat, reveal socket)."""
    m = bpy.data.materials.new(name)
    m.surface_render_method = "DITHERED"
    nt = m.node_tree
    nt.nodes.clear()
    n, L = nt.nodes, nt.links.new
    uv = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    L(uv.outputs["UV"], sep.inputs[0])
    # streaks: noise stretched along v, scrolled with time
    mp = n.new("ShaderNodeMapping")
    L(uv.outputs["UV"], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (9.0, 1.6, 1.0)
    loc = mp.inputs["Location"]
    loc.default_value = (0, 0, 0)
    loc.keyframe_insert("default_value", frame=1)
    set_interp(loc, "default_value", 1, "LINEAR")
    loc.default_value = (0, -speed * 1.6 * frames, 0)
    loc.keyframe_insert("default_value", frame=frames)
    set_interp(loc, "default_value", frames, "LINEAR")
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 1.0
    L(mp.outputs[0], nz.inputs["Vector"])
    st = n.new("ShaderNodeValToRGB")
    st.color_ramp.interpolation = "CONSTANT"
    st.color_ramp.elements[0].color = srgb(base)
    st.color_ramp.elements[1].position = 0.5
    st.color_ramp.elements[1].color = srgb(light)
    e2 = st.color_ramp.elements.new(0.62)
    e2.color = (1, 1, 1, 1)
    L(nz.outputs["Fac"], st.inputs[0])
    # darker cel band along both edges (u near 0 / 1)
    ed = n.new("ShaderNodeMath")
    ed.operation = "PINGPONG"
    L(sep.outputs["X"], ed.inputs[0])
    ed.inputs[1].default_value = 0.5
    er = n.new("ShaderNodeMath")
    er.operation = "LESS_THAN"
    L(ed.outputs[0], er.inputs[0])
    er.inputs[1].default_value = 0.07
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(er.outputs[0], mix.inputs["Factor"])
    L(st.outputs["Color"], mix.inputs["A"])
    mix.inputs["B"].default_value = srgb("#2f86b8")
    em = n.new("ShaderNodeEmission")
    L(mix.outputs["Result"], em.inputs["Color"])
    # reveal mask: shown where v <= reveal
    rv = n.new("ShaderNodeMath")
    rv.operation = "LESS_THAN"
    L(sep.outputs["Y"], rv.inputs[0])
    rv.inputs[1].default_value = length
    tr = n.new("ShaderNodeBsdfTransparent")
    ms = n.new("ShaderNodeMixShader")
    L(rv.outputs[0], ms.inputs["Fac"])
    L(tr.outputs[0], ms.inputs[1])
    L(em.outputs[0], ms.inputs[2])
    out = n.new("ShaderNodeOutputMaterial")
    L(ms.outputs[0], out.inputs["Surface"])
    return m, rv.inputs[1]
