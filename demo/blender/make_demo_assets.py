"""Builds the RetroIso demo assets procedurally in Blender and renders them.

Everything here is original placeholder art made of primitives: a rigged
knight (with interchangeable sword / axe layers), stone floor tiles, a pillar,
a barrel and a brazier. It doubles as a worked example of how to drive
addons/retro_iso/blender/render_iso_sprites.py from your own scripts.

    blender -b -P demo/blender/make_demo_assets.py -- [--only knight,tiles,props] [--preview]
    # or, with the bpy module:  python demo/blender/make_demo_assets.py ...

Output: demo/renders/<asset>/manifest.json + PNGs (git-ignored). Bake them
with the Godot CLI (see demo/bake_demo.sh).
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "addons", "retro_iso", "blender"))
import render_iso_sprites as ris  # noqa: E402

OUT = os.path.join(ROOT, "demo", "renders")


# ---------------------------------------------------------------------------
# scene utilities
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 24
    scene.render.fps = 24
    return scene


def collection(name):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    return col


def link(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def material(name, color, metallic=0.0, rough=0.7, grit=0.35, scale=18.0, bump=0.25,
             emission=None, seed=0.0, voronoi=0.0):
    """Principled material with procedural grime: the 'dirty' look matters
    more than the modelling for this style."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough

    tc = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["W"].default_value = seed
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    rng = nodes.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = 0.3
    rng.inputs["From Max"].default_value = 0.7
    rng.inputs["To Min"].default_value = 1.0 - grit
    rng.inputs["To Max"].default_value = 1.0
    links.new(noise.outputs["Fac"], rng.inputs["Value"])
    fac_out = rng.outputs["Result"]

    if voronoi > 0:
        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = 3.0 + seed * 0.37
        links.new(tc.outputs["Object"], vor.inputs["Vector"])
        crack = nodes.new("ShaderNodeMapRange")
        crack.inputs["From Min"].default_value = 0.0
        crack.inputs["From Max"].default_value = 0.04
        crack.inputs["To Min"].default_value = 1.0 - voronoi
        crack.inputs["To Max"].default_value = 1.0
        crack.clamp = True
        links.new(vor.outputs["Distance"], crack.inputs["Value"])
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        links.new(fac_out, mul.inputs[0])
        links.new(crack.outputs["Result"], mul.inputs[1])
        fac_out = mul.outputs["Value"]

    tint = nodes.new("ShaderNodeVectorMath")
    tint.operation = "SCALE"
    tint.inputs[0].default_value = color[:3]
    links.new(fac_out, tint.inputs["Scale"])
    links.new(tint.outputs["Vector"], bsdf.inputs["Base Color"])

    bmp = nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    links.new(fac_out, bmp.inputs["Height"])
    links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission[3]
    return m


def prim(kind, name, mat, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), bevel=0.0, smooth=False, **kw):
    ops = {
        "cube": bpy.ops.mesh.primitive_cube_add,
        "cyl": bpy.ops.mesh.primitive_cylinder_add,
        "cone": bpy.ops.mesh.primitive_cone_add,
        "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
        "ico": bpy.ops.mesh.primitive_ico_sphere_add,
        "torus": bpy.ops.mesh.primitive_torus_add,
        "plane": bpy.ops.mesh.primitive_plane_add,
    }
    ops[kind](location=loc, rotation=rot, **kw)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel > 0:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 2
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    return o


def parent_to_bone(obj, arm, bone):
    mw = obj.matrix_world.copy()
    obj.parent = arm
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = mw


# ---------------------------------------------------------------------------
# knight
# ---------------------------------------------------------------------------

BONES = {
    # name: (head, tail, parent)
    "root": ((0, 0, 0), (0, 0, 0.3), None),
    "hips": ((0, 0, 0.92), (0, 0, 1.05), "root"),
    "spine": ((0, 0, 1.05), (0, 0, 1.48), "hips"),
    "head": ((0, 0, 1.5), (0, 0, 1.8), "spine"),
    # character faces -Y, so its right side is -X
    "arm.R": ((-0.27, 0, 1.42), (-0.29, 0, 0.98), "spine"),
    "arm.L": ((0.27, 0, 1.42), (0.29, 0, 0.98), "spine"),
    "leg.R": ((-0.11, 0, 0.92), (-0.11, 0, 0.08), "hips"),
    "leg.L": ((0.11, 0, 0.92), (0.11, 0, 0.08), "hips"),
}


def build_armature():
    data = bpy.data.armatures.new("KnightRig")
    arm = bpy.data.objects.new("KnightRig", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (h, t, p) in BONES.items():
        b = data.edit_bones.new(name)
        b.head, b.tail = h, t
        b.roll = 0.0
        if p:
            b.parent = data.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    return arm


def build_knight(scene):
    body = collection("Body")
    sword = collection("Sword")
    axe = collection("Axe")

    steel = material("steel", (0.55, 0.56, 0.6), metallic=0.85, rough=0.38, grit=0.45, scale=30)
    dark_steel = material("dark_steel", (0.25, 0.25, 0.28), metallic=0.8, rough=0.5, grit=0.5)
    cloth = material("tabard", (0.42, 0.06, 0.05), rough=0.9, grit=0.4, scale=40, bump=0.4)
    leather = material("leather", (0.22, 0.12, 0.06), rough=0.75, grit=0.4)
    skin = material("skin", (0.6, 0.42, 0.32), rough=0.6, grit=0.15)
    gold = material("brass", (0.75, 0.55, 0.2), metallic=0.9, rough=0.35, grit=0.3)
    wood = material("wood", (0.3, 0.18, 0.09), rough=0.8, grit=0.5, scale=8)

    arm = build_armature()
    parts = []

    def part(*a, bone, col=body, **kw):
        o = prim(*a, **kw)
        link(o, col)
        parent_to_bone(o, arm, bone)
        parts.append(o)
        return o

    for side, x in (("R", -0.11), ("L", 0.11)):
        part("cyl", "thigh." + side, dark_steel, loc=(x, 0, 0.66), scale=(0.085, 0.085, 0.27), bone="leg." + side, vertices=10, smooth=True)
        part("cyl", "shin." + side, steel, loc=(x, 0, 0.3), scale=(0.075, 0.08, 0.22), bone="leg." + side, vertices=10, smooth=True)
        part("cube", "boot." + side, leather, loc=(x, -0.05, 0.05), scale=(0.08, 0.14, 0.05), bone="leg." + side, bevel=0.02)
    part("cone", "skirt", dark_steel, loc=(0, 0, 0.92), scale=(0.27, 0.22, 0.18), bone="hips", vertices=12, radius1=1, radius2=0.75, smooth=True)
    part("cube", "torso", steel, loc=(0, 0, 1.24), scale=(0.21, 0.14, 0.24), bone="spine", bevel=0.06)
    part("cube", "tabard", cloth, loc=(0, -0.01, 1.05), scale=(0.16, 0.155, 0.32), bone="spine", bevel=0.02)
    part("torus", "belt", leather, loc=(0, 0, 1.02), scale=(0.24, 0.17, 0.5), bone="hips", major_radius=1, minor_radius=0.08)
    part("cube", "buckle", gold, loc=(0, -0.17, 1.02), scale=(0.04, 0.02, 0.035), bone="hips")
    part("cube", "cape", cloth, loc=(0, 0.17, 1.0), scale=(0.2, 0.02, 0.45), rot=(-0.12, 0, 0), bone="spine", bevel=0.01)
    for side, x in (("R", -0.27), ("L", 0.27)):
        part("sphere", "pauldron." + side, steel, loc=(x, 0, 1.42), scale=(0.12, 0.13, 0.07), bone="spine", segments=12, ring_count=8, smooth=True)
        part("cyl", "arm." + side, dark_steel, loc=(x * 1.04, 0, 1.18), scale=(0.06, 0.06, 0.2), bone="arm." + side, vertices=8, smooth=True)
        part("cube", "gauntlet." + side, leather, loc=(x * 1.07, 0, 0.98), scale=(0.06, 0.06, 0.06), bone="arm." + side, bevel=0.02)
    part("sphere", "head", skin, loc=(0, 0, 1.6), scale=(0.11, 0.11, 0.12), bone="head", segments=12, ring_count=8, smooth=True)
    part("cyl", "helm", steel, loc=(0, 0, 1.64), scale=(0.13, 0.13, 0.13), bone="head", vertices=12, smooth=True)
    part("sphere", "helm_top", steel, loc=(0, 0, 1.75), scale=(0.13, 0.13, 0.07), bone="head", segments=12, ring_count=6, smooth=True)
    part("cube", "visor", material("slit", (0.02, 0.02, 0.02), rough=1.0, grit=0.0), loc=(0, -0.13, 1.66), scale=(0.08, 0.01, 0.012), bone="head")
    part("cube", "plume", cloth, loc=(0, 0.02, 1.84), scale=(0.025, 0.12, 0.05), bone="head", bevel=0.01)

    # Weapons hang from the right hand, pointing forward and slightly up.
    hand = Vector((-0.31, -0.02, 0.98))
    tilt = Matrix.Rotation(math.radians(60), 4, "X")  # blade tip forward (-Y) and up

    def weapon_piece(kind, name, mat, local, scale, col, **kw):
        o = prim(kind, name, mat, scale=scale, **kw)
        o.matrix_world = Matrix.Translation(hand) @ tilt @ Matrix.Translation(local) @ o.matrix_world
        link(o, col)
        parent_to_bone(o, arm, "arm.R")
        return o

    weapon_piece("cube", "blade", steel, (0, 0, 0.5), (0.055, 0.012, 0.42), sword, bevel=0.005)
    weapon_piece("cube", "guard", gold, (0, 0, 0.07), (0.11, 0.025, 0.02), sword, bevel=0.005)
    weapon_piece("cyl", "grip", leather, (0, 0, -0.02), (0.02, 0.02, 0.07), sword, vertices=8)
    weapon_piece("sphere", "pommel", gold, (0, 0, -0.1), (0.03, 0.03, 0.03), sword, segments=8, ring_count=6)

    weapon_piece("cyl", "haft", wood, (0, 0, 0.3), (0.025, 0.025, 0.42), axe, vertices=8)
    weapon_piece("cube", "axe_head", dark_steel, (0, -0.12, 0.62), (0.015, 0.14, 0.1), axe, bevel=0.01)
    weapon_piece("cube", "axe_edge", steel, (0, -0.25, 0.62), (0.012, 0.03, 0.15), axe, bevel=0.005)

    animate_knight(arm)
    return arm


def key_pose(arm, frame, pose, root_z=0.0):
    for pb in arm.pose.bones:
        rx, ry, rz = pose.get(pb.name, (0, 0, 0))
        pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
        pb.keyframe_insert("rotation_euler", frame=frame)
    root = arm.pose.bones["root"]
    # The root bone points +Z, so its local Y axis is world up.
    root.location = (0, root_z, 0)
    root.keyframe_insert("location", frame=frame)


def new_action(arm, name):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = act
    return act


def animate_knight(arm):
    # Sign conventions (verified with preview renders): leg/arm bones point
    # down; a NEGATIVE X rotation swings them forward (towards -Y).
    new_action(arm, "Idle")
    for f, t in ((1, 0.0), (7, 1.0), (13, 0.0), (19, -1.0), (25, 0.0)):
        key_pose(arm, f, {
            "spine": (2 * t, 0, 0), "head": (-2 * t, 0, 0),
            "arm.R": (-12 + 3 * t, 0, -6), "arm.L": (3 * t, 0, 6),
        }, root_z=-0.008 * abs(t))

    new_action(arm, "Walk")
    for f in range(1, 26, 3):
        p = (f - 1) / 24.0 * math.tau
        s = math.sin(p)
        key_pose(arm, f, {
            "leg.L": (-32 * s, 0, 0), "leg.R": (32 * s, 0, 0),
            "arm.L": (24 * s, 0, 6), "arm.R": (-14 - 18 * s, 0, -6),
            "spine": (4, 0, 6 * s), "head": (-3, 0, -4 * s),
        }, root_z=0.035 * abs(math.cos(p)) - 0.03)

    new_action(arm, "Attack")
    poses = [
        (1, {"arm.R": (-12, 0, -6), "spine": (0, 0, 0)}, 0.0),
        (7, {"arm.R": (-165, 0, -25), "spine": (-6, 0, 30), "arm.L": (-30, 0, 10), "leg.R": (12, 0, 0), "leg.L": (-10, 0, 0)}, -0.01),
        (11, {"arm.R": (-60, 0, 10), "spine": (14, 0, -25), "arm.L": (20, 0, 6), "leg.R": (18, 0, 0), "leg.L": (-18, 0, 0)}, -0.05),
        (14, {"arm.R": (-35, 0, 15), "spine": (16, 0, -32), "arm.L": (25, 0, 6), "leg.R": (18, 0, 0), "leg.L": (-18, 0, 0)}, -0.06),
        (20, {"arm.R": (-12, 0, -6), "spine": (0, 0, 0)}, 0.0),
    ]
    for f, pose, rz in poses:
        key_pose(arm, f, pose, root_z=rz)


def render_knight(preview=False):
    reset_scene()
    build_knight(bpy.context.scene)
    cfg = {
        "output": os.path.join(OUT, "knight"),
        "frame_size": [128, 128],
        "anchor": [0.5, 0.76],
        "directions": 2 if preview else 8,
        "samples": 8 if preview else 24,
        "armature": "KnightRig",
        "shadow": True,
        "layers": [
            {"name": "body", "collection": "Body"},
            {"name": "sword", "collection": "Sword", "holdout": ["body"]},
            {"name": "axe", "collection": "Axe", "holdout": ["body"]},
        ],
        "actions": [
            {"name": "idle", "action": "Idle", "start": 1, "end": 24, "frames": 4, "fps": 5, "loop": True},
            {"name": "walk", "action": "Walk", "start": 1, "end": 24, "frames": 8, "fps": 12, "loop": True},
            {"name": "attack", "action": "Attack", "start": 1, "end": 20, "frames": 8, "fps": 16, "loop": False},
        ],
    }
    if preview:
        cfg["actions"] = cfg["actions"][1:2]
        cfg["output"] = os.path.join(OUT, "preview")
    ris.render(cfg, OUT)


# ---------------------------------------------------------------------------
# tiles & props
# ---------------------------------------------------------------------------

def render_tiles():
    reset_scene()
    layers = []
    grout = material("grout", (0.05, 0.045, 0.04), rough=1.0, grit=0.3)
    looks = [
        ("floor_a", (0.36, 0.32, 0.27), 0.0, 0.25),
        ("floor_b", (0.33, 0.30, 0.26), 3.0, 0.35),
        ("floor_c", (0.30, 0.30, 0.25), 7.0, 0.6),   # cracked
        ("floor_d", (0.28, 0.29, 0.20), 11.0, 0.3),  # mossy
    ]
    for name, col, seed, crack in looks:
        c = collection(name)
        stone = material("stone_" + name, col, rough=0.85, grit=0.55, scale=6, bump=0.6, seed=seed, voronoi=crack)
        # Two slabs per tile with a seam, slightly bevelled, top at z=0.
        g = prim("cube", name + "_grout", grout, loc=(0, 0, -0.06), scale=(0.505, 0.505, 0.05))
        link(g, c)
        if name == "floor_b":
            for i, y in enumerate((-0.25, 0.25)):
                s = prim("cube", "%s_slab%d" % (name, i), stone, loc=(0, y, -0.06), scale=(0.48, 0.235, 0.06), bevel=0.03)
                link(s, c)
        else:
            s = prim("cube", name + "_slab", stone, loc=(0, 0, -0.06), scale=(0.485, 0.485, 0.06), bevel=0.03)
            link(s, c)
        layers.append({"name": name, "collection": name})
    ris.render({
        "output": os.path.join(OUT, "tiles"),
        "frame_size": [64, 32], "anchor": [0.5, 0.5],
        "directions": 1, "samples": 32, "layers": layers,
    }, OUT)


def render_props():
    reset_scene()
    stone = material("pillar_stone", (0.42, 0.39, 0.34), rough=0.9, grit=0.5, scale=5, bump=0.7, seed=4, voronoi=0.35)
    c = collection("pillar")
    for o in (
        prim("cube", "p_base", stone, loc=(0, 0, 0.12), scale=(0.4, 0.4, 0.12), bevel=0.03),
        prim("cube", "p_base2", stone, loc=(0, 0, 0.3), scale=(0.32, 0.32, 0.07), bevel=0.02),
        prim("cyl", "p_shaft", stone, loc=(0, 0, 1.4), scale=(0.24, 0.24, 1.05), vertices=8),
        prim("cube", "p_cap", stone, loc=(0, 0, 2.5), scale=(0.36, 0.36, 0.08), bevel=0.02),
        prim("cube", "p_cap2", stone, loc=(0, 0, 2.62), scale=(0.42, 0.42, 0.06), bevel=0.02),
    ):
        link(o, c)

    wood = material("barrel_wood", (0.32, 0.19, 0.09), rough=0.8, grit=0.5, scale=10, bump=0.5)
    iron = material("barrel_iron", (0.2, 0.19, 0.18), metallic=0.8, rough=0.6, grit=0.5)
    c = collection("barrel")
    link(prim("cyl", "b_body", wood, loc=(0, 0, 0.4), scale=(0.28, 0.28, 0.4), vertices=12, smooth=True), c)
    for z in (0.12, 0.68):
        link(prim("torus", "b_hoop%d" % int(z * 100), iron, loc=(0, 0, z), scale=(0.29, 0.29, 0.6), major_radius=1, minor_radius=0.05), c)
    link(prim("cyl", "b_lid", wood, loc=(0, 0, 0.8), scale=(0.25, 0.25, 0.01), vertices=12), c)

    c = collection("brazier")
    for i in range(3):
        a = i * math.tau / 3 + 0.3
        leg = prim("cyl", "z_leg%d" % i, iron, loc=(math.cos(a) * 0.14, math.sin(a) * 0.14, 0.3), scale=(0.025, 0.025, 0.32),
                   rot=(math.sin(a) * -0.35, math.cos(a) * 0.35, 0), vertices=6)
        link(leg, c)
    link(prim("sphere", "z_bowl", iron, loc=(0, 0, 0.66), scale=(0.24, 0.24, 0.12), segments=12, ring_count=6), c)
    coals = material("coals", (0.15, 0.04, 0.02), rough=0.9, grit=0.6, emission=(1.0, 0.3, 0.05, 2.5))
    link(prim("ico", "z_coals", coals, loc=(0, 0, 0.74), scale=(0.2, 0.2, 0.05), subdivisions=2), c)

    common = {"directions": 1, "samples": 32}
    ris.render(dict(common, output=os.path.join(OUT, "pillar"), frame_size=[64, 144], anchor=[0.5, 0.88],
                    layers=[{"name": "pillar", "collection": "pillar"}]), OUT)
    ris.render(dict(common, output=os.path.join(OUT, "barrel"), frame_size=[48, 64], anchor=[0.5, 0.78],
                    layers=[{"name": "barrel", "collection": "barrel"}]), OUT)
    ris.render(dict(common, output=os.path.join(OUT, "brazier"), frame_size=[48, 64], anchor=[0.5, 0.8],
                    layers=[{"name": "brazier", "collection": "brazier"}]), OUT)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    only = {"knight", "tiles", "props"}
    preview = "--preview" in argv
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    if preview:
        render_knight(preview=True)
        return
    if "tiles" in only:
        render_tiles()
    if "props" in only:
        render_props()
    if "knight" in only:
        render_knight()


if __name__ == "__main__":
    main()
