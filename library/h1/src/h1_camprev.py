import bpy, os, sys, math
from mathutils import Vector
H = sys.argv[sys.argv.index("--") + 1]
OUT = sys.argv[sys.argv.index("--") + 2]
FR = [int(x) for x in sys.argv[sys.argv.index("--") + 3].split(",")]
sys.path.insert(0, H)
import h1_preview as P
sc = bpy.context.scene
cam = bpy.data.objects["CAM_bodycam_v3"]
P.setup((1080, 1920), 24)
sc.camera = cam
sc.render.resolution_percentage = 50
w = sc.world.node_tree.nodes["Background"]
w.inputs["Color"].default_value = (0.006, 0.02, 0.022, 1); w.inputs["Strength"].default_value = 1.0
def L(name, kind, loc, e, col, size=0.2, rot=None, spot=None):
    return P.light(name, kind, loc, e, col, size, rot, spot)
def at(n): return bpy.data.objects[n].matrix_world.translation.copy()
TEAL, SOD, RED, WARM, COLD = (0.35, 0.85, 0.8), (1.0, 0.55, 0.18), (1.0, 0.12, 0.06), (1.0, 0.62, 0.32), (0.8, 0.95, 1.0)
L("p_moon", "SUN", (0, 0, 20), 0.25, TEAL, rot=(math.radians(55), 0, math.radians(30)))
L("p_street", "POINT", (-7, -9.5, 8.5), 2500, SOD, 0.3)
L("p_street2", "POINT", (8, -16, 8.5), 1500, SOD, 0.3)
L("p_side", "POINT", at("LIGHT_side_room_spill"), 120, RED, 0.3)
L("p_kitwin", "AREA", (-2.9, 4.9, 5.3), 60, TEAL, 1.0, rot=(0, math.radians(-90), 0))
L("p_hallamb", "POINT", (0.2, 2.6, 5.6), 6, TEAL, 0.5)
L("p_kitamb", "POINT", (0.5, 6.0, 5.8), 15, TEAL, 0.8)
L("p_stove", "POINT", at("LIGHT_base_stove_flame"), 60, (1.0, 0.45, 0.15), 0.1)
L("p_basefit", "POINT", at("LIGHT_base_ceiling_fitting"), 90, WARM, 0.1)
L("p_stair", "POINT", at("LIGHT_stair_bulb"), 40, WARM, 0.05)
L("p_tube", "AREA", at("LIGHT_corridor_tube") + Vector((0, 0, -0.02)), 80, COLD, 1.2, rot=(math.pi, 0, 0))
L("p_cend", "POINT", at("LIGHT_corridor_end_spill"), 150, RED, 0.3)
L("p_dash", "POINT", at("LIGHT_van_dash"), 3, SOD, 0.1)
t = L("p_torch", "SPOT", (0, 0, 0), 40, COLD, 0.02, spot=math.radians(50))
t.parent = cam; t.location = (0.05, -0.08, 0); t.rotation_euler = (0, 0, 0)
t.data.spot_blend = 0.6
for m in bpy.data.materials:
    if m.name.startswith("EMIT_window_glow_"):
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
os.makedirs(OUT, exist_ok=True)
for f in FR:
    lit = f >= 1117 + 60
    for m in bpy.data.materials:
        if m.name.startswith("EMIT_window_glow_"):
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 12.0 if lit else 0.0
        if m.name == "EMIT_screen":
            m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.0
    t.data.energy = 0 if f >= 1117 else 40
    sc.frame_set(f)
    sc.render.filepath = os.path.join(OUT, f"f{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("FR", f)
