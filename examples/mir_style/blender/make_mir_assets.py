"""Builds and renders every asset of the RetroIso "border village" example
(a 2D-MMO look in the spirit of late-90s Korean/Chinese online RPGs).

Everything is original and made of primitives. The point is the *pipeline*:
- an oblique top-down camera (41.8 deg elevation, grid aligned with the
  screen) so one Blender unit is a 48x32 rectangular map cell;
- a paperdoll hero: whole-outfit layers (naked / robe / armour) that replace
  each other, plus hair and weapon layers drawn on top;
- a monster sharing the hero's rig and actions;
- props and seamless 8x8-cell terrain sheets.

    python examples/mir_style/blender/make_mir_assets.py [--only hero,ghoul,props,terrain] [--preview]
    # or: blender -b -P examples/mir_style/blender/make_mir_assets.py -- [...]

Output: examples/mir_style/renders/<asset>/ (git-ignored). Then run
examples/mir_style/bake.sh.
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "addons", "retro_iso", "blender"))
sys.path.insert(0, os.path.join(ROOT, "demo", "blender"))
import render_iso_sprites as ris  # noqa: E402
# Primitive/material/rig helpers shared with the main demo.
from make_demo_assets import (  # noqa: E402
    collection, link, material, prim, parent_to_bone, build_armature,
    key_pose, new_action, reset_scene,
)

OUT = os.path.join(ROOT, "examples", "mir_style", "renders")

# The projection of this example. sin(41.81 deg) = 2/3, so a 1x1 ground cell
# is 48 px wide and 32 px tall on screen.
OBLIQUE = {
    "elevation": math.degrees(math.asin(2.0 / 3.0)),
    "pixels_per_unit": 48.0,
    "prop_azimuth": 0.0,
    # Brighter, flatter light than a dungeon crawler: daylight MMO look.
    "ambient": [0.32, 0.31, 0.30],
    "key_energy": 3.6,
}

HERO_ACTIONS = [
    # name, Blender action, start, end, frames, fps, loop
    ("idle", "Idle", 1, 24, 4, 4, True),
    ("walk", "Walk", 1, 24, 6, 10, True),     # one cycle = one map cell
    ("run", "Run", 1, 16, 6, 12, True),       # one cycle = two map cells
    ("attack", "Attack", 1, 20, 6, 12, False),
    ("cast", "Cast", 1, 20, 6, 12, False),
    ("hurt", "Hurt", 1, 10, 3, 10, False),
    ("die", "Die", 1, 24, 8, 10, False),
]


def actions_cfg(names=None):
    out = []
    for n, a, s, e, f, fps, loop in HERO_ACTIONS:
        if names is None or n in names:
            out.append({"name": n, "action": a, "start": s, "end": e, "frames": f, "fps": fps, "loop": loop})
    return out


# ---------------------------------------------------------------------------
# hero
# ---------------------------------------------------------------------------

def build_hero():
    arm = build_armature()
    arm.name = "HeroRig"

    skin = material("m_skin", (0.78, 0.55, 0.42), rough=0.6, grit=0.12)
    pants = material("m_pants", (0.25, 0.2, 0.16), rough=0.9, grit=0.3)
    boots = material("m_boots", (0.3, 0.17, 0.08), rough=0.7, grit=0.35)
    robe = material("m_robe", (0.12, 0.22, 0.55), rough=0.85, grit=0.3, scale=30, bump=0.4)
    trim = material("m_trim", (0.9, 0.7, 0.25), metallic=0.8, rough=0.35, grit=0.2)
    bronze = material("m_bronze", (0.8, 0.55, 0.22), metallic=0.85, rough=0.4, grit=0.35, scale=25)
    crimson = material("m_crimson", (0.6, 0.06, 0.05), rough=0.85, grit=0.3, scale=30)
    steel = material("m_steel", (0.7, 0.72, 0.78), metallic=0.9, rough=0.3, grit=0.25, scale=30)
    hair = material("m_hair", (0.08, 0.06, 0.05), rough=0.7, grit=0.25, scale=40)
    wood = material("m_wood", (0.35, 0.22, 0.1), rough=0.8, grit=0.4, scale=8)
    orb = material("m_orb", (0.2, 0.7, 1.0), rough=0.2, grit=0.1, emission=(0.3, 0.8, 1.0, 6.0))

    def part(kind, name, mat, col, bone, **kw):
        o = prim(kind, name, mat, **kw)
        link(o, collection(col))
        parent_to_bone(o, arm, bone)
        return o

    # -- Body: what every outfit is drawn over ------------------------------
    for side, x in (("R", -0.11), ("L", 0.11)):
        part("cyl", "leg." + side, pants, "Body", "leg." + side, loc=(x, 0, 0.55), scale=(0.08, 0.085, 0.38), vertices=10, smooth=True)
        part("cube", "boot." + side, boots, "Body", "leg." + side, loc=(x, -0.04, 0.07), scale=(0.085, 0.14, 0.07), bevel=0.02)
        part("cyl", "arm." + side, skin, "Body", "arm." + side, loc=(x * 2.5, 0, 1.2), scale=(0.055, 0.055, 0.22), vertices=8, smooth=True)
        part("sphere", "hand." + side, skin, "Body", "arm." + side, loc=(x * 2.6, -0.01, 0.97), scale=(0.055, 0.055, 0.06), segments=8, ring_count=6)
    part("cube", "torso", skin, "Body", "spine", loc=(0, 0, 1.22), scale=(0.19, 0.12, 0.25), bevel=0.06)
    part("cube", "shorts", pants, "Body", "hips", loc=(0, 0, 0.95), scale=(0.2, 0.13, 0.1), bevel=0.03)
    part("sphere", "head", skin, "Body", "head", loc=(0, 0, 1.6), scale=(0.115, 0.115, 0.13), segments=12, ring_count=8, smooth=True)
    for side, x in (("R", -0.04), ("L", 0.04)):
        part("sphere", "eye." + side, material("m_eye", (0.02, 0.02, 0.02), grit=0.0), "Body", "head",
             loc=(x, -0.105, 1.62), scale=(0.015, 0.01, 0.015), segments=6, ring_count=4)

    # -- Robe outfit (mage) --------------------------------------------------
    part("cube", "robe_top", robe, "Robe", "spine", loc=(0, 0, 1.22), scale=(0.21, 0.14, 0.26), bevel=0.06)
    part("cone", "robe_skirt", robe, "Robe", "hips", loc=(0, 0, 0.62), scale=(0.3, 0.24, 0.42), vertices=14, radius1=1, radius2=0.62, smooth=True)
    part("torus", "robe_belt", trim, "Robe", "hips", loc=(0, 0, 1.0), scale=(0.22, 0.16, 0.4), major_radius=1, minor_radius=0.08)
    part("cube", "robe_stripe", trim, "Robe", "spine", loc=(0, -0.145, 1.2), scale=(0.03, 0.01, 0.25))
    part("cone", "robe_hood", robe, "Robe", "spine", loc=(0, 0.06, 1.45), scale=(0.24, 0.17, 0.08), vertices=12, radius1=1, radius2=0.6)
    for side, x in (("R", -0.27), ("L", 0.27)):
        part("cone", "sleeve." + side, robe, "Robe", "arm." + side, loc=(x * 1.02, 0, 1.15), scale=(0.1, 0.1, 0.26), vertices=10, radius1=1, radius2=0.6, rot=(math.pi, 0, 0))

    # -- Armour outfit (warrior) --------------------------------------------
    part("cube", "breastplate", bronze, "Armor", "spine", loc=(0, 0, 1.24), scale=(0.23, 0.16, 0.27), bevel=0.07)
    part("cube", "plate_ridge", trim, "Armor", "spine", loc=(0, -0.16, 1.26), scale=(0.025, 0.02, 0.22))
    part("cone", "tassets", crimson, "Armor", "hips", loc=(0, 0, 0.86), scale=(0.28, 0.22, 0.2), vertices=12, radius1=1, radius2=0.8, smooth=True)
    part("cube", "cape", crimson, "Armor", "spine", loc=(0, 0.19, 0.95), scale=(0.24, 0.02, 0.5), rot=(-0.12, 0, 0), bevel=0.01)
    for side, x in (("R", -0.29), ("L", 0.29)):
        # Big layered shoulders: the signature silhouette of MMO plate armour.
        part("sphere", "pauldron." + side, bronze, "Armor", "spine", loc=(x, 0, 1.43), scale=(0.17, 0.17, 0.11), segments=12, ring_count=8, smooth=True)
        part("cone", "spike." + side, trim, "Armor", "spine", loc=(x * 1.15, 0, 1.55), scale=(0.04, 0.04, 0.09), vertices=6)
        part("cyl", "greave." + ("R" if x < 0 else "L"), bronze, "Armor", "leg." + ("R" if x < 0 else "L"), loc=(x * 0.38, -0.01, 0.32), scale=(0.09, 0.095, 0.17), vertices=10, smooth=True)
        part("cyl", "bracer." + side, bronze, "Armor", "arm." + side, loc=(x * 1.02, 0, 1.06), scale=(0.07, 0.07, 0.09), vertices=8, smooth=True)

    # -- Hair -----------------------------------------------------------------
    part("sphere", "hair_cap", hair, "Hair", "head", loc=(0, 0.015, 1.67), scale=(0.125, 0.125, 0.1), segments=12, ring_count=8, smooth=True)
    for i, (x, y, rx, ry) in enumerate([(0, 0.06, -0.6, 0), (-0.07, 0.03, -0.3, -0.5), (0.07, 0.03, -0.3, 0.5), (0, -0.05, 0.5, 0), (0, 0.1, -1.1, 0)]):
        part("cone", "spike%d" % i, hair, "Hair", "head", loc=(x, y, 1.75), scale=(0.06, 0.06, 0.11), rot=(rx, ry, 0), vertices=6)

    # -- Weapons: oversized, as the genre likes them ---------------------------
    hand = Vector((-0.29, -0.02, 0.97))

    def weapon(kind, name, mat, col, tilt_deg, local, scale, **kw):
        o = prim(kind, name, mat, scale=scale, **kw)
        tilt = Matrix.Rotation(math.radians(tilt_deg), 4, "X")
        o.matrix_world = Matrix.Translation(hand) @ tilt @ Matrix.Translation(local) @ o.matrix_world
        link(o, collection(col))
        parent_to_bone(o, arm, "arm.R")

    weapon("cube", "blade", steel, "Sword", 60, (0, 0, 0.72), (0.07, 0.014, 0.6), bevel=0.01)
    weapon("cube", "fuller", trim, "Sword", 60, (0, 0, 0.6), (0.015, 0.018, 0.4))
    weapon("cube", "guard", trim, "Sword", 60, (0, 0, 0.1), (0.17, 0.04, 0.035), bevel=0.01)
    weapon("cyl", "grip", boots, "Sword", 60, (0, 0, -0.02), (0.025, 0.025, 0.1), vertices=8)
    weapon("sphere", "pommel", trim, "Sword", 60, (0, 0, -0.13), (0.04, 0.04, 0.04), segments=8, ring_count=6)

    weapon("cyl", "staff", wood, "Staff", 12, (0, 0, 0.2), (0.028, 0.028, 0.85), vertices=8)
    weapon("torus", "staff_ring", trim, "Staff", 12, (0, 0, 1.02), (0.09, 0.09, 0.09), major_radius=1, minor_radius=0.18)
    weapon("ico", "staff_orb", orb, "Staff", 12, (0, 0, 1.12), (0.08, 0.08, 0.08), subdivisions=2)

    animate(arm)
    return arm


def animate(arm):
    """Signs: bones pointing down (legs, arms) swing FORWARD with negative X;
    the spine leans forward with positive X; the root falls BACKWARD with
    negative X (the root's pivot is at the feet)."""
    new_action(arm, "Idle")
    for f, t in ((1, 0.0), (7, 1.0), (13, 0.0), (19, -1.0), (25, 0.0)):
        key_pose(arm, f, {"spine": (2 * t, 0, 0), "arm.R": (-10 + 3 * t, 0, -8), "arm.L": (3 * t, 0, 8)}, root_z=-0.006 * abs(t))

    new_action(arm, "Walk")
    for f in range(1, 26, 3):
        s = math.sin((f - 1) / 24.0 * math.tau)
        key_pose(arm, f, {"leg.L": (-30 * s, 0, 0), "leg.R": (30 * s, 0, 0), "arm.L": (22 * s, 0, 8),
                          "arm.R": (-12 - 16 * s, 0, -8), "spine": (4, 0, 5 * s)},
                 root_z=0.03 * abs(math.cos((f - 1) / 24.0 * math.tau)) - 0.025)

    new_action(arm, "Run")
    for f in range(1, 18, 2):
        p = (f - 1) / 16.0 * math.tau
        s = math.sin(p)
        key_pose(arm, f, {"leg.L": (-50 * s, 0, 0), "leg.R": (50 * s, 0, 0), "arm.L": (40 * s, 0, 12),
                          "arm.R": (-25 - 30 * s, 0, -12), "spine": (16, 0, 8 * s), "head": (-10, 0, 0)},
                 root_z=0.06 * abs(math.cos(p)) - 0.06)

    new_action(arm, "Attack")
    for f, pose, rz in [
        (1, {"arm.R": (-10, 0, -8)}, 0.0),
        (6, {"arm.R": (-170, 0, -20), "spine": (-8, 0, 28), "arm.L": (-25, 0, 15), "leg.R": (10, 0, 0), "leg.L": (-12, 0, 0)}, 0.0),
        (10, {"arm.R": (-55, 0, 8), "spine": (18, 0, -26), "arm.L": (20, 0, 8), "leg.R": (20, 0, 0), "leg.L": (-20, 0, 0)}, -0.05),
        (14, {"arm.R": (-30, 0, 12), "spine": (20, 0, -30), "arm.L": (25, 0, 8), "leg.R": (20, 0, 0), "leg.L": (-20, 0, 0)}, -0.06),
        (20, {"arm.R": (-10, 0, -8)}, 0.0),
    ]:
        key_pose(arm, f, pose, root_z=rz)

    new_action(arm, "Cast")
    for f, pose in [
        (1, {"arm.R": (-10, 0, -8)}),
        (7, {"arm.R": (-150, 0, -25), "arm.L": (-150, 0, 25), "spine": (-10, 0, 0), "head": (-10, 0, 0)}),
        (12, {"arm.R": (-90, 0, -8), "arm.L": (-90, 0, 8), "spine": (12, 0, 0), "leg.L": (-15, 0, 0), "leg.R": (10, 0, 0)}),
        (15, {"arm.R": (-85, 0, -8), "arm.L": (-85, 0, 8), "spine": (14, 0, 0), "leg.L": (-15, 0, 0), "leg.R": (10, 0, 0)}),
        (20, {"arm.R": (-10, 0, -8)}),
    ]:
        key_pose(arm, f, pose)

    new_action(arm, "Hurt")
    for f, pose in [
        (1, {"arm.R": (-10, 0, -8)}),
        (4, {"spine": (-18, 0, 6), "head": (-15, 0, 0), "arm.R": (10, 0, -30), "arm.L": (10, 0, 30)}),
        (10, {"arm.R": (-10, 0, -8)}),
    ]:
        key_pose(arm, f, pose)

    new_action(arm, "Die")
    for f, pose, rz in [
        (1, {"arm.R": (-10, 0, -8)}, 0.0),
        (6, {"spine": (25, 0, 0), "head": (20, 0, 0), "arm.R": (-30, 0, -10), "arm.L": (-30, 0, 10), "root": (-8, 0, 0)}, -0.05),
        (13, {"spine": (5, 0, 0), "arm.R": (20, 0, -50), "arm.L": (20, 0, 50), "root": (-55, 0, 0), "leg.L": (-20, 0, 0)}, 0.02),
        # arm.R swings back past the head so the weapon ends up flat on the ground.
        (19, {"arm.R": (60, 0, -40), "arm.L": (0, 0, 70), "root": (-90, 0, 0), "head": (-15, 0, 0), "leg.L": (-15, 0, 0)}, 0.12),
        (24, {"arm.R": (70, 0, -45), "arm.L": (0, 0, 70), "root": (-90, 0, 0), "head": (-20, 0, 20), "leg.L": (-12, 0, 0)}, 0.12),
    ]:
        key_pose(arm, f, pose, root_z=rz)


def render_hero(preview=False):
    reset_scene()
    build_hero()
    cfg = dict(OBLIQUE)
    cfg.update({
        "output": os.path.join(OUT, "preview" if preview else "hero"),
        "frame_size": [160, 160],
        "anchor": [0.5, 0.72],
        "directions": 2 if preview else 8,
        "samples": 8 if preview else 20,
        "armature": "HeroRig",
        "shadow": True,
        "layers": [
            # Whole-outfit layers: exactly one is shown at a time.
            {"name": "naked", "collections": ["Body"]},
            {"name": "robe", "collections": ["Body", "Robe"]},
            {"name": "armor", "collections": ["Body", "Armor"]},
            # Drawn on top of whichever outfit; the bare body punches out
            # whatever is behind the character.
            {"name": "hair", "collection": "Hair", "holdout": ["naked"]},
            {"name": "sword", "collection": "Sword", "holdout": ["naked"]},
            {"name": "staff", "collection": "Staff", "holdout": ["naked"]},
        ],
        "actions": actions_cfg(["walk", "die", "cast"] if preview else None),
    })
    ris.render(cfg, OUT)


# ---------------------------------------------------------------------------
# monster (same rig and actions, different meshes)
# ---------------------------------------------------------------------------

def render_ghoul():
    reset_scene()
    arm = build_armature()
    arm.name = "GhoulRig"
    flesh = material("g_flesh", (0.38, 0.45, 0.3), rough=0.8, grit=0.45, scale=20, bump=0.5)
    rag = material("g_rag", (0.28, 0.2, 0.12), rough=0.95, grit=0.5, scale=25)
    bone = material("g_bone", (0.85, 0.8, 0.65), rough=0.6, grit=0.3)
    eyes = material("g_eyes", (1.0, 0.1, 0.05), grit=0.0, emission=(1.0, 0.15, 0.05, 8.0))

    def part(kind, name, mat, bone_name, **kw):
        o = prim(kind, name, mat, **kw)
        link(o, collection("Ghoul"))
        parent_to_bone(o, arm, bone_name)

    for side, x in (("R", -0.12), ("L", 0.12)):
        part("cyl", "gleg." + side, flesh, "leg." + side, loc=(x, 0, 0.5), scale=(0.07, 0.07, 0.42), vertices=8, smooth=True)
        part("cube", "gfoot." + side, flesh, "leg." + side, loc=(x, -0.06, 0.05), scale=(0.08, 0.15, 0.05), bevel=0.02)
        part("cyl", "garm." + side, flesh, "arm." + side, loc=(x * 2.5, -0.03, 1.08), scale=(0.06, 0.06, 0.34), vertices=8, smooth=True)
        for k in range(3):
            part("cone", "claw%s%d" % (side, k), bone, "arm." + side, loc=(x * 2.5 + (k - 1) * 0.03, -0.05, 0.7),
                 scale=(0.015, 0.015, 0.07), rot=(math.pi, 0, 0), vertices=5)
    part("cube", "gtorso", flesh, "spine", loc=(0, 0.04, 1.2), scale=(0.22, 0.15, 0.24), rot=(0.35, 0, 0), bevel=0.08)
    part("cube", "grag", rag, "hips", loc=(0, 0, 0.9), scale=(0.21, 0.15, 0.13), bevel=0.03)
    part("sphere", "ghead", flesh, "head", loc=(0, -0.1, 1.5), scale=(0.15, 0.16, 0.14), segments=12, ring_count=8, smooth=True)
    part("cube", "gjaw", bone, "head", loc=(0, -0.22, 1.42), scale=(0.08, 0.04, 0.03))
    for side, x in (("R", -0.06), ("L", 0.06)):
        part("sphere", "geye." + side, eyes, "head", loc=(x, -0.24, 1.53), scale=(0.025, 0.015, 0.02), segments=6, ring_count=4)
    animate(arm)
    cfg = dict(OBLIQUE)
    cfg.update({
        "output": os.path.join(OUT, "ghoul"),
        "frame_size": [128, 128], "anchor": [0.5, 0.74], "directions": 8, "samples": 20,
        "armature": "GhoulRig", "shadow": True,
        "layers": [{"name": "ghoul", "collection": "Ghoul"}],
        "actions": actions_cfg(["idle", "walk", "attack", "hurt", "die"]),
    })
    ris.render(cfg, OUT)


# ---------------------------------------------------------------------------
# props
# ---------------------------------------------------------------------------

def blob(name, mat, loc, r, col, strength=0.25, seed=0):
    o = prim("ico", name, mat, loc=loc, scale=(r, r, r * 0.85), subdivisions=3)
    tex = bpy.data.textures.new(name + "_t", "CLOUDS")
    tex.noise_scale = 0.35
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture = tex
    d.strength = strength
    d.texture_coords = "GLOBAL"
    for p in o.data.polygons:
        p.use_smooth = True
    link(o, col)
    return o


def gable_roof(name, mat, w, d, h, base_z, y0, overhang=0.18):
    """Roof ridge along X over a w x d footprint starting at y0."""
    x0, x1 = -w / 2 - overhang, w / 2 + overhang
    ya, yb, ym = y0 - overhang, y0 + d + overhang, y0 + d / 2
    zt = base_z + h
    verts = [(x0, ya, base_z), (x1, ya, base_z), (x1, ym, zt), (x0, ym, zt), (x0, yb, base_z), (x1, yb, base_z)]
    faces = [(0, 1, 2, 3), (3, 2, 5, 4)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    s = o.modifiers.new("solid", "SOLIDIFY")
    s.thickness = 0.08
    return o


def render_props():
    reset_scene()
    bark = material("p_bark", (0.3, 0.2, 0.12), rough=0.9, grit=0.5, scale=6, bump=0.8)
    leaves = material("p_leaves", (0.22, 0.5, 0.16), rough=0.8, grit=0.5, scale=12, bump=0.9)
    leaves2 = material("p_leaves2", (0.3, 0.58, 0.18), rough=0.8, grit=0.5, scale=12, bump=0.9, seed=5)
    plaster = material("p_plaster", (0.86, 0.8, 0.66), rough=0.9, grit=0.25, scale=10, bump=0.3)
    beam = material("p_beam", (0.28, 0.17, 0.09), rough=0.8, grit=0.4, scale=8)
    roof = material("p_roof", (0.55, 0.16, 0.1), rough=0.75, grit=0.45, scale=14, bump=0.7, voronoi=0.25)
    stone = material("p_stone", (0.55, 0.53, 0.5), rough=0.9, grit=0.45, scale=5, bump=0.8, voronoi=0.4)
    water = material("p_water", (0.05, 0.12, 0.2), metallic=0.3, rough=0.1, grit=0.1)
    window = material("p_window", (0.15, 0.2, 0.28), rough=0.2, grit=0.1, emission=(1.0, 0.7, 0.35, 0.0))
    lantern = material("p_lantern", (1.0, 0.8, 0.4), grit=0.0, emission=(1.0, 0.75, 0.35, 6.0))
    gold = material("p_gold", (1.0, 0.78, 0.25), metallic=1.0, rough=0.25, grit=0.2)

    # Tree
    c = collection("tree")
    t = prim("cone", "trunk", bark, loc=(0, 0, 0.9), scale=(0.22, 0.22, 0.9), vertices=10, radius1=1, radius2=0.45, smooth=True)
    link(t, c)
    for i, (x, y, z, r) in enumerate([(0, 0, 2.2, 0.8), (-0.45, 0.1, 1.85, 0.6), (0.5, -0.05, 1.9, 0.62),
                                      (0.15, 0.35, 2.6, 0.55), (-0.2, -0.3, 2.55, 0.5), (0.0, 0.0, 2.95, 0.45)]):
        blob("leaf%d" % i, leaves if i % 2 else leaves2, (x, y, z), r, c, seed=i)

    # House: footprint x in [-1.5, 1.5], y in [0, 2]; origin = front edge
    # centre, so y-sorting treats the front wall as the house's position.
    c = collection("house")
    link(prim("cube", "walls", plaster, loc=(0, 1, 0.9), scale=(1.5, 1.0, 0.9)), c)
    for x in (-1.5, -0.5, 0.5, 1.5):
        link(prim("cube", "post%.1f" % x, beam, loc=(x, -0.01, 0.9), scale=(0.07, 0.04, 0.9)), c)
    link(prim("cube", "lintel", beam, loc=(0, -0.01, 1.75), scale=(1.55, 0.05, 0.06)), c)
    link(prim("cube", "sill", stone, loc=(0, 1, 0.08), scale=(1.56, 1.06, 0.08)), c)
    link(prim("cube", "door", beam, loc=(0, -0.02, 0.6), scale=(0.3, 0.03, 0.6), bevel=0.02), c)
    for x in (-1.0, 1.0):
        link(prim("cube", "win%.0f" % x, window, loc=(x, -0.02, 1.05), scale=(0.22, 0.02, 0.22)), c)
        link(prim("cube", "winf%.0f" % x, beam, loc=(x, -0.03, 1.05), scale=(0.25, 0.015, 0.025)), c)
    link(gable_roof("roof", roof, 3.0, 2.0, 1.1, 1.8, 0.0), c)
    link(prim("cube", "chimney", stone, loc=(0.9, 1.3, 2.6), scale=(0.16, 0.16, 0.45)), c)

    # Well
    c = collection("well")
    link(prim("cyl", "ring", stone, loc=(0, 0, 0.3), scale=(0.42, 0.42, 0.3), vertices=14), c)
    link(prim("cyl", "water", water, loc=(0, 0, 0.55), scale=(0.33, 0.33, 0.02), vertices=14), c)
    for x in (-0.38, 0.38):
        link(prim("cube", "wpost%.1f" % x, beam, loc=(x, 0, 0.85), scale=(0.04, 0.04, 0.55)), c)
    link(prim("cyl", "axle", beam, loc=(0, 0, 1.2), scale=(0.035, 0.035, 0.4), rot=(0, math.pi / 2, 0), vertices=8), c)
    link(gable_roof("wroof", roof, 0.9, 0.8, 0.35, 1.38, -0.4, overhang=0.08), c)

    # Fence segments (one per grid axis) and a lamp post
    for name, axis in (("fence_h", "X"), ("fence_v", "Y")):
        c = collection(name)
        rot = (0, 0, 0) if axis == "X" else (0, 0, math.pi / 2)
        for k in (-0.45, 0.45):
            loc = (k, 0, 0.38) if axis == "X" else (0, k, 0.38)
            link(prim("cube", name + "_p%.2f" % k, beam, loc=loc, scale=(0.05, 0.05, 0.38), bevel=0.01), c)
        for z in (0.3, 0.6):
            link(prim("cube", name + "_r%.1f" % z, beam, loc=(0, 0, z), scale=(0.5, 0.025, 0.035), rot=rot), c)
    c = collection("lamp")
    link(prim("cyl", "lpost", beam, loc=(0, 0, 0.9), scale=(0.045, 0.045, 0.9), vertices=8), c)
    link(prim("cube", "larm", beam, loc=(0.12, 0, 1.72), scale=(0.15, 0.025, 0.025)), c)
    link(prim("cube", "lbox", lantern, loc=(0.24, 0, 1.56), scale=(0.07, 0.07, 0.1), bevel=0.01), c)

    # Rocks and a pile of gold
    c = collection("rocks")
    for i, (x, y, r) in enumerate([(0, 0, 0.32), (0.3, 0.15, 0.2), (-0.25, 0.2, 0.16)]):
        blob("rock%d" % i, stone, (x, y, r * 0.6), r, c, strength=0.15, seed=i)
    c = collection("gold")
    for i, (x, y, z) in enumerate([(0, 0, 0.02), (0.06, 0.04, 0.05), (-0.05, 0.03, 0.04), (0.02, -0.05, 0.06), (0, 0.01, 0.09)]):
        link(prim("cyl", "coin%d" % i, gold, loc=(x, y, z), scale=(0.07, 0.07, 0.012), rot=(0.2 * i, 0.15 * i, 0), vertices=10), c)

    common = dict(OBLIQUE, directions=1, samples=32)
    for name, size, anchor in [
        ("tree", [160, 192], [0.5, 0.9]),
        ("house", [208, 224], [0.5, 0.9]),
        ("well", [80, 112], [0.5, 0.8]),
        ("lamp", [48, 112], [0.5, 0.9]),
        ("rocks", [64, 48], [0.5, 0.7]),
        ("gold", [32, 24], [0.5, 0.65]),
    ]:
        ris.render(dict(common, output=os.path.join(OUT, name), frame_size=size, anchor=anchor,
                        layers=[{"name": name, "collection": name}]), OUT)
    ris.render(dict(common, output=os.path.join(OUT, "fence"), frame_size=[64, 64], anchor=[0.5, 0.7],
                    layers=[{"name": "fence_h", "collection": "fence_h"}, {"name": "fence_v", "collection": "fence_v"}]), OUT)


# ---------------------------------------------------------------------------
# terrain sheets: 8 x 8 cells rendered as one seamless image each
# ---------------------------------------------------------------------------

def ground_material(name, base, alt, scale, seed, voronoi=0.0, speckle=None):
    """Two-colour noise ground with optional stone cells and speckles."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, nodes = m.node_tree, m.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.9
    tc = nodes.new("ShaderNodeTexCoord")
    n1 = nodes.new("ShaderNodeTexNoise")
    n1.noise_dimensions = "4D"
    n1.inputs["W"].default_value = seed
    n1.inputs["Scale"].default_value = scale
    n1.inputs["Detail"].default_value = 10.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (*base, 1)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = (*alt, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    height = n1.outputs["Fac"]
    if voronoi > 0:
        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = voronoi
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        gap = nodes.new("ShaderNodeMapRange")
        gap.inputs["From Max"].default_value = 0.06
        gap.inputs["To Min"].default_value = 0.25
        gap.clamp = True
        nt.links.new(vor.outputs["Distance"], gap.inputs["Value"])
        mul = nodes.new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        nt.links.new(col, mul.inputs[0])
        nt.links.new(gap.outputs["Result"], mul.inputs["Scale"])
        col = mul.outputs["Vector"]
        height = gap.outputs["Result"]
    if speckle:
        n2 = nodes.new("ShaderNodeTexNoise")
        n2.inputs["Scale"].default_value = 60.0
        nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
        thr = nodes.new("ShaderNodeMath")
        thr.operation = "GREATER_THAN"
        thr.inputs[1].default_value = 0.68
        nt.links.new(n2.outputs["Fac"], thr.inputs[0])
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(thr.outputs["Value"], mix.inputs["Factor"])
        nt.links.new(col, mix.inputs[6])
        mix.inputs[7].default_value = (*speckle, 1)
        col = mix.outputs[2]
    nt.links.new(col, bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    nt.links.new(height, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_seamless(path):
    """Cross-fade an image with a copy shifted by half its size so it wraps.

    Procedural noise in Blender does not tile, so neighbouring 8x8 sheets
    would show a seam. Blend weight is 0 in the centre and 1 at the edges;
    at the edges the shifted copy is used, and that copy is continuous across
    the wrap-around because it comes from the middle of the original.
    """
    import numpy as np
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    shifted = np.roll(px, (h // 2, w // 2), axis=(0, 1))
    wx = np.abs(np.linspace(-1.0, 1.0, w))
    wy = np.abs(np.linspace(-1.0, 1.0, h))
    t = np.clip(np.maximum(wx[None, :], wy[:, None]) * 1.6 - 0.6, 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    out = px * (1.0 - t[..., None]) + shifted * t[..., None]
    out[..., 3] = 1.0
    img.pixels[:] = out.ravel()
    img.save()
    bpy.data.images.remove(img)


def render_terrain():
    reset_scene()
    sheets = [
        ("grass", ground_material("t_grass", (0.07, 0.17, 0.04), (0.15, 0.28, 0.07), 1.6, 1.0, speckle=(0.55, 0.5, 0.2))),
        ("dirt", ground_material("t_dirt", (0.2, 0.13, 0.07), (0.3, 0.21, 0.12), 2.2, 4.0, speckle=(0.4, 0.38, 0.34))),
        ("cobble", ground_material("t_cobble", (0.22, 0.21, 0.19), (0.33, 0.31, 0.27), 3.0, 7.0, voronoi=3.2)),
    ]
    layers = []
    for name, mat in sheets:
        c = collection(name)
        o = prim("plane", name + "_plane", mat, scale=(4.0, 4.0, 1.0))
        link(o, c)
        layers.append({"name": name, "collection": name})
    # Ground is seen face-on by the key light, so it needs less light than
    # upright sprites to sit at the same brightness.
    ris.render(dict(OBLIQUE, output=os.path.join(OUT, "terrain"), frame_size=[384, 256], anchor=[0.5, 0.5],
                    directions=1, samples=32, layers=layers, ambient=[0.2, 0.2, 0.2], key_energy=3.0), OUT)
    for name, _mat in sheets:
        folder = os.path.join(OUT, "terrain", name, "static")
        for f in os.listdir(folder):
            if f.endswith(".png"):
                make_seamless(os.path.join(folder, f))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    only = {"hero", "ghoul", "props", "terrain"}
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    if "--preview" in argv:
        render_hero(preview=True)
        return
    if "terrain" in only:
        render_terrain()
    if "props" in only:
        render_props()
    if "ghoul" in only:
        render_ghoul()
    if "hero" in only:
        render_hero()


if __name__ == "__main__":
    main()
