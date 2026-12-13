"""Character kit for the Mir-style example (and for new characters).

Late-90s 2D MMO characters were pre-rendered from *skinned, realistically
proportioned* 3D models: slender 7.5-head figures, long coats and robes that
follow the legs, oversized ornate weapons, natural materials with fine
texture. This module builds that from code, with no external assets:

- build_rig(name)                 human armature (19 bones, elbows/knees)
- loft(name, rings, mats, ...)    smooth tube through elliptical cross
                                  sections; the workhorse for bodies,
                                  clothes, hair, blades
- bind(obj, rig, bones, bias)     skin a loft to bones (distance weights)
- rigid(obj, rig, bone)           attach a rigid part (buttons, pauldrons)
- body(...), head(...), hair(...) the base human, parameterised
- outfits: tunic/robe/armor, weapons: greatsword/staff
- animate(rig, style)             idle/walk/run/attack/cast/hurt/die

See .claude/skills/mir-character/SKILL.md for how to design a new
character with it.

Conventions: the character faces -Y, +X is its LEFT side, Z is up, 1 Blender
unit ~ 1 m, total height ~1.85. Bone rotations (degrees, XYZ Euler, bone
local space) - checked by tests at the bottom of this file:
- bones hanging down (upperarm, thigh): negative X swings them FORWARD
- forearm: negative X bends the elbow (hand comes forward/up)
- shin: positive X bends the knee (foot goes back)
- spine/chest/neck/head (pointing up): positive X bends FORWARD
- any bone: Y rotation twists it about its own axis (spine/chest/hips:
  positive Y turns the front towards the character's LEFT); Z rotation
  swings it sideways (arms: NEGATIVE Z on .L / POSITIVE Z on .R raise the
  arm out to the side)
- root (at the feet, points up): negative X falls BACKWARD
"""

import math

import bpy
from mathutils import Matrix, Vector

from make_demo_assets import collection, key_pose, link, material, new_action, prim  # noqa: F401

# ---------------------------------------------------------------------------
# rig
# ---------------------------------------------------------------------------

def _sided(name, head, tail, parent):
    """Bone pair: coordinates are given for the LEFT side (+X)."""
    out = {}
    for side, s in (("L", 1.0), ("R", -1.0)):
        p = parent.replace("{s}", side) if parent else None
        out[name + "." + side] = ((head[0] * s, head[1], head[2]), (tail[0] * s, tail[1], tail[2]), p)
    return out


RIG = {
    "root": ((0, 0, 0), (0, 0, 0.2), None),
    "hips": ((0, 0, 0.96), (0, 0, 1.08), "root"),
    "spine": ((0, 0, 1.08), (0, 0, 1.28), "hips"),
    "chest": ((0, 0, 1.28), (0, 0, 1.5), "spine"),
    "neck": ((0, 0.005, 1.5), (0, 0.0, 1.6), "chest"),
    "head": ((0, 0.0, 1.6), (0, 0.0, 1.86), "neck"),
}
RIG.update(_sided("upperarm", (0.19, 0.01, 1.45), (0.235, 0.02, 1.17), "chest"))
RIG.update(_sided("forearm", (0.235, 0.02, 1.17), (0.265, -0.005, 0.93), "upperarm.{s}"))
RIG.update(_sided("hand", (0.265, -0.005, 0.93), (0.275, -0.02, 0.84), "forearm.{s}"))
RIG.update(_sided("thigh", (0.095, 0.0, 0.95), (0.105, 0.0, 0.52), "hips"))
RIG.update(_sided("shin", (0.105, 0.0, 0.52), (0.11, 0.025, 0.09), "thigh.{s}"))
RIG.update(_sided("foot", (0.11, 0.025, 0.09), (0.11, -0.12, 0.02), "shin.{s}"))

ARM_BONES = ["upperarm", "forearm", "hand"]
LEG_BONES = ["thigh", "shin", "foot"]
TORSO = ["hips", "spine", "chest"]


def sided(*names):
    return [n + "." + s for n in names for s in ("L", "R")]


def build_rig(name):
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bname, (h, t, p) in RIG.items():
        b = data.edit_bones.new(bname)
        b.head, b.tail = h, t
        b.roll = 0.0
        if p:
            b.parent = data.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    return arm


# ---------------------------------------------------------------------------
# geometry: lofts
# ---------------------------------------------------------------------------

def ring(center, rx, ry, shape=2.0, mat=0):
    """One cross-section. rx: half-width across the body, ry: half-depth
    (front/back), shape: 2 = ellipse, >2 boxier (shoulders, armour),
    mat: material index for the faces from this ring to the next."""
    return {"c": Vector(center), "rx": rx, "ry": ry, "shape": shape, "mat": mat}


def loft(name, rings, mats, seg=16, cap_start=True, cap_end=True, col=None,
         face_mat=None, smooth=True, subsurf=1, front=(0.0, -1.0, 0.0)):
    """Smooth tube through cross-sections perpendicular to the path.

    face_mat(i_ring, k_seg, angle) -> material index, for stripes and trims
    (angle 0 = side +X, -pi/2 = front, +pi/2 = back for vertical tubes).
    """
    n = len(rings)
    pts = [r["c"] for r in rings]
    verts, faces, fmats = [], [], []
    for i, r in enumerate(rings):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        f = Vector(front)
        f = f - t * f.dot(t)
        if f.length < 1e-4:
            f = Vector((0, 0, 1)) - t * t.z
        f.normalize()
        s = t.cross(f).normalized()
        e = 2.0 / r["shape"]
        for k in range(seg):
            a = math.tau * k / seg
            ca, sa = math.cos(a), math.sin(a)
            x = math.copysign(abs(ca) ** e, ca) * r["rx"]
            y = math.copysign(abs(sa) ** e, sa) * r["ry"]
            # angle measured so that -pi/2 is the front (-Y for vertical tubes)
            verts.append(r["c"] + s * x - f * y)
    for i in range(n - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
            ang = math.atan2(-math.sin(math.tau * (k + 0.5) / seg), math.cos(math.tau * (k + 0.5) / seg))
            fmats.append(face_mat(i, k, ang) if face_mat else rings[i]["mat"])
    for cap, idx in ((cap_start, 0), (cap_end, n - 1)):
        if not cap:
            continue
        ci = len(verts)
        verts.append(pts[idx].copy())
        for k in range(seg):
            a, b = idx * seg + k, idx * seg + (k + 1) % seg
            faces.append((a, b, ci) if idx == 0 else (b, a, ci))
            fmats.append(rings[idx]["mat"] if idx == 0 else rings[max(idx - 1, 0)]["mat"])
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    # Keep normals pointing outwards whatever the ring orientation was.
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    for m in mats:
        me.materials.append(m)
    for p, mi in zip(me.polygons, fmats):
        p.material_index = mi
        p.use_smooth = smooth
    (col or bpy.context.scene.collection).objects.link(obj)
    obj["_subsurf"] = subsurf
    return obj


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


def bind(obj, rig, bones, bias=None, power=5.0, max_influences=2):
    """Skins obj to the given bones: each vertex follows its nearest bones
    (inverse-distance weights, rest pose). bias multiplies a bone's pull,
    e.g. {"hips": 3} keeps a skirt's waist on the hips."""
    bias = bias or {}
    segs = {b: (rig.data.bones[b].head_local, rig.data.bones[b].tail_local) for b in bones}
    groups = {b: obj.vertex_groups.new(name=b) for b in bones}
    for v in obj.data.vertices:
        p = obj.matrix_world @ v.co
        ws = sorted(((bias.get(b, 1.0) / (_seg_dist(p, *segs[b]) + 0.015) ** power, b) for b in bones), reverse=True)
        ws = ws[:max_influences]
        tot = sum(w for w, _ in ws)
        for w, b in ws:
            groups[b].add([v.index], w / tot, "REPLACE")
    obj.parent = rig
    mod = obj.modifiers.new("rig", "ARMATURE")
    mod.object = rig
    _finish(obj)
    return obj


def rigid(obj, rig, bone):
    """Attaches a part rigidly to a bone (keeps its current world transform)."""
    mw = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = mw
    _finish(obj)
    return obj


def _finish(obj):
    lv = obj.get("_subsurf", 0)
    if lv and obj.type == "MESH" and not obj.modifiers.get("smooth"):
        m = obj.modifiers.new("smooth", "SUBSURF")
        m.levels = lv
        m.render_levels = lv


def blob(name, mat, loc, scale, col, rot=(0, 0, 0), seg=12):
    o = prim("sphere", name, mat, loc=loc, scale=scale, rot=rot, segments=seg, ring_count=max(6, seg // 2), smooth=True)
    link(o, col)
    return o


# ---------------------------------------------------------------------------
# materials: natural, finely textured, slightly desaturated
# ---------------------------------------------------------------------------

def mats():
    M = {}
    M["skin"] = material("c_skin", (0.72, 0.5, 0.38), rough=0.55, grit=0.1, scale=60, bump=0.05)
    M["skin_dark"] = material("c_skin_dark", (0.45, 0.28, 0.2), rough=0.6, grit=0.1, scale=60, bump=0.05)
    M["eye"] = material("c_eye", (0.02, 0.015, 0.01), rough=0.3, grit=0.0)
    M["hair"] = material("c_hair", (0.05, 0.035, 0.025), rough=0.45, grit=0.35, scale=120, bump=0.4)
    M["linen"] = material("c_linen", (0.68, 0.62, 0.5), rough=0.95, grit=0.25, scale=90, bump=0.3)
    M["trousers"] = material("c_trousers", (0.16, 0.14, 0.12), rough=0.95, grit=0.3, scale=80, bump=0.3)
    M["leather"] = material("c_leather", (0.2, 0.11, 0.05), rough=0.6, grit=0.35, scale=50, bump=0.25)
    M["robe"] = material("c_robe", (0.1, 0.13, 0.34), rough=0.85, grit=0.3, scale=70, bump=0.35)
    M["robe_in"] = material("c_robe_in", (0.42, 0.08, 0.07), rough=0.85, grit=0.3, scale=70, bump=0.3)
    M["gold"] = material("c_gold", (1.0, 0.74, 0.3), metallic=1.0, rough=0.28, grit=0.25, scale=40, bump=0.3)
    M["steel"] = material("c_steel", (0.62, 0.64, 0.68), metallic=1.0, rough=0.3, grit=0.25, scale=40, bump=0.15)
    M["dark_steel"] = material("c_dark_steel", (0.2, 0.2, 0.22), metallic=0.9, rough=0.4, grit=0.35, scale=40, bump=0.2)
    M["crimson"] = material("c_crimson", (0.4, 0.04, 0.04), rough=0.85, grit=0.3, scale=70, bump=0.3)
    M["wood"] = material("c_wood", (0.28, 0.16, 0.08), rough=0.7, grit=0.45, scale=25, bump=0.4)
    M["jade"] = material("c_jade", (0.25, 0.85, 0.6), rough=0.15, grit=0.1, emission=(0.3, 1.0, 0.7, 3.0))
    M["ruby"] = material("c_ruby", (0.8, 0.05, 0.05), rough=0.15, grit=0.05, emission=(1.0, 0.1, 0.05, 1.5))
    return M


# ---------------------------------------------------------------------------
# the human
# ---------------------------------------------------------------------------

def body(rig, M, col, build=1.0, skin="skin"):
    """Bare body: torso, arms, hands, legs (feet come from boots).
    build > 1 = broader shoulders and chest."""
    b = build
    torso = loft("torso", [
        ring((0, 0.0, 0.88), 0.11, 0.08),
        ring((0, 0.0, 0.96), 0.155, 0.1, 2.2),
        ring((0, 0.0, 1.04), 0.16 * b, 0.1, 2.2),
        ring((0, 0.0, 1.12), 0.14 * b, 0.092, 2.2),
        ring((0, -0.005, 1.25), 0.155 * b, 0.1, 2.3),
        ring((0, -0.01, 1.36), 0.17 * b, 0.11, 2.4),
        ring((0, 0.0, 1.44), 0.19 * b, 0.1, 2.8),
        ring((0, 0.01, 1.5), 0.15 * b, 0.08, 2.6),
        ring((0, 0.01, 1.54), 0.065, 0.065),
        ring((0, 0.005, 1.62), 0.055, 0.058),
    ], [M[skin]], seg=16, col=col)
    bind(torso, rig, TORSO + ["neck"] + sided("upperarm", "thigh"), bias={"upperarm.L": 0.4, "upperarm.R": 0.4})
    for side, s in (("L", 1), ("R", -1)):
        arm = loft("arm." + side, [
            ring((0.16 * s, 0.01, 1.47), 0.06, 0.06),
            ring((0.195 * s, 0.012, 1.42), 0.058 * b, 0.06),
            ring((0.215 * s, 0.015, 1.3), 0.05 * b, 0.052),
            ring((0.235 * s, 0.02, 1.17), 0.04, 0.042),
            ring((0.25 * s, 0.01, 1.08), 0.043, 0.04),
            ring((0.265 * s, -0.005, 0.95), 0.03, 0.025),
        ], [M[skin]], seg=12, col=col)
        bind(arm, rig, ["chest", "upperarm." + side, "forearm." + side, "hand." + side])
        hand = loft("hand." + side, [
            ring((0.265 * s, -0.005, 0.955), 0.028, 0.022),
            ring((0.27 * s, -0.012, 0.9), 0.034, 0.024, 2.6),
            ring((0.275 * s, -0.02, 0.85), 0.03, 0.026, 2.6),
            ring((0.276 * s, -0.025, 0.825), 0.018, 0.018),
        ], [M[skin]], seg=10, col=col)
        bind(hand, rig, ["forearm." + side, "hand." + side])
        leg = loft("leg." + side, [
            ring((0.09 * s, 0.0, 0.98), 0.085, 0.09),
            ring((0.1 * s, 0.0, 0.8), 0.077, 0.082),
            ring((0.105 * s, 0.0, 0.62), 0.06, 0.064),
            ring((0.105 * s, 0.002, 0.52), 0.052, 0.056),
            ring((0.108 * s, 0.01, 0.4), 0.055, 0.062),
            ring((0.11 * s, 0.02, 0.24), 0.04, 0.043),
            ring((0.11 * s, 0.025, 0.1), 0.032, 0.034),
        ], [M[skin]], seg=12, col=col)
        bind(leg, rig, ["hips", "thigh." + side, "shin." + side, "foot." + side], bias={"hips": 0.5})
    return torso


def head(rig, M, col, skin="skin", jaw=1.0):
    """Head with brow, nose, ears and eyes. Rigid to the head bone."""
    h = loft("head", [
        ring((0, 0.0, 1.57), 0.05, 0.052),
        ring((0, -0.005, 1.62), 0.058 * jaw, 0.065),
        ring((0, -0.02, 1.645), 0.07 * jaw, 0.085),
        ring((0, -0.015, 1.69), 0.083, 0.098),
        ring((0, -0.005, 1.735), 0.088, 0.104),
        ring((0, 0.0, 1.78), 0.087, 0.1),
        ring((0, 0.005, 1.83), 0.07, 0.083),
        ring((0, 0.008, 1.865), 0.035, 0.045),
    ], [M[skin]], seg=16, col=col)
    rigid(h, rig, "head")
    nose = loft("nose", [
        ring((0, -0.098, 1.735), 0.012, 0.008),
        ring((0, -0.112, 1.7), 0.016, 0.012),
        ring((0, -0.104, 1.69), 0.012, 0.006),
    ], [M[skin]], seg=8, col=col, subsurf=0)
    rigid(nose, rig, "head")
    brow = loft("brow", [ring((x, -0.094 + abs(x) * 0.3, 1.752), 0.012, 0.012) for x in (-0.06, -0.03, 0.0, 0.03, 0.06)],
                [M[skin]], seg=8, col=col, subsurf=0)
    rigid(brow, rig, "head")
    for s in (1, -1):
        rigid(blob("ear", M[skin], (0.088 * s, 0.0, 1.715), (0.014, 0.022, 0.03), col), rig, "head")
        rigid(blob("eye", M["eye"], (0.034 * s, -0.088, 1.733), (0.013, 0.006, 0.008), col, seg=8), rig, "head")
    return h


def hair_topknot(rig, M, col):
    """Swept-back hair with a topknot: reads well from above."""
    cap = loft("hair_cap", [
        ring((0, 0.018, 1.74), 0.093, 0.1),
        ring((0, 0.012, 1.79), 0.094, 0.104),
        ring((0, 0.012, 1.835), 0.078, 0.09),
        ring((0, 0.014, 1.875), 0.045, 0.055),
        ring((0, 0.016, 1.885), 0.01, 0.01),
    ], [M["hair"]], seg=16, col=col)
    rigid(cap, rig, "head")
    back = loft("hair_back", [
        ring((0, 0.06, 1.77), 0.085, 0.05),
        ring((0, 0.075, 1.7), 0.08, 0.04),
        ring((0, 0.07, 1.64), 0.06, 0.03),
    ], [M["hair"]], seg=12, col=col)
    rigid(back, rig, "head")
    rigid(blob("topknot", M["hair"], (0, 0.03, 1.91), (0.038, 0.038, 0.04), col), rig, "head")
    rigid(loft("knot_band", [ring((0, 0.03, 1.875), 0.025, 0.025), ring((0, 0.03, 1.895), 0.028, 0.028)],
               [M["gold"]], seg=10, col=col, subsurf=0), rig, "head")
    # A loose strand on each side of the face.
    for s in (1, -1):
        st = loft("strand", [ring((0.085 * s, -0.03, 1.77), 0.012, 0.01), ring((0.09 * s, -0.04, 1.7), 0.01, 0.008),
                             ring((0.085 * s, -0.045, 1.64), 0.004, 0.004)], [M["hair"]], seg=6, col=col, cap_end=False)
        rigid(st, rig, "head")


def boots(rig, M, col, mat="leather", top=0.38):
    for side, s in (("L", 1), ("R", -1)):
        sh = loft("boot." + side, [
            ring((0.108 * s, 0.012, top), 0.06, 0.066),
            ring((0.11 * s, 0.02, top - 0.12), 0.048, 0.052),
            ring((0.11 * s, 0.025, 0.1), 0.042, 0.046),
            ring((0.11 * s, 0.03, 0.045), 0.044, 0.05),
        ], [M[mat]], seg=12, col=col)
        bind(sh, rig, ["shin." + side, "foot." + side], bias={"shin." + side: 2.0})
        ft = loft("foot." + side, [
            ring((0.11 * s, 0.06, 0.05), 0.042, 0.04),
            ring((0.11 * s, -0.02, 0.045), 0.046, 0.042),
            ring((0.11 * s, -0.1, 0.035), 0.042, 0.03),
            ring((0.11 * s, -0.14, 0.025), 0.026, 0.02),
        ], [M[mat]], seg=10, col=col, front=(0, 0, 1))
        bind(ft, rig, ["shin." + side, "foot." + side], bias={"foot." + side: 3.0})


def trousers(rig, M, col, mat="trousers"):
    hips = loft("trouser_top", [
        ring((0, 0.0, 0.87), 0.12, 0.085),
        ring((0, 0.0, 0.96), 0.165, 0.108, 2.2),
        ring((0, 0.0, 1.06), 0.168, 0.106, 2.2),
        ring((0, 0.0, 1.1), 0.15, 0.098, 2.2),
    ], [M[mat]], seg=16, col=col)
    bind(hips, rig, ["hips"] + sided("thigh"), bias={"hips": 2.0})
    for side, s in (("L", 1), ("R", -1)):
        lg = loft("trouser." + side, [
            ring((0.09 * s, 0.0, 0.99), 0.092, 0.097),
            ring((0.1 * s, 0.0, 0.8), 0.085, 0.09),
            ring((0.106 * s, 0.0, 0.6), 0.07, 0.075),
            ring((0.108 * s, 0.005, 0.5), 0.066, 0.07),
            ring((0.11 * s, 0.015, 0.34), 0.066, 0.07),
        ], [M[mat]], seg=12, col=col, cap_start=False)
        bind(lg, rig, ["hips", "thigh." + side, "shin." + side], bias={"hips": 0.5})


# ---------------------------------------------------------------------------
# outfits (each is a complete look drawn over the body)
# ---------------------------------------------------------------------------

def outfit_tunic(rig, M, col):
    """Commoner: sleeveless linen tunic with a rope belt."""
    t = loft("tunic", [
        ring((0, 0.0, 0.8), 0.2, 0.14),
        ring((0, 0.0, 0.95), 0.18, 0.12, 2.2),
        ring((0, 0.0, 1.08), 0.158, 0.105, 2.2),
        ring((0, -0.005, 1.25), 0.165, 0.11, 2.3),
        ring((0, -0.01, 1.36), 0.178, 0.118, 2.4),
        ring((0, 0.0, 1.45), 0.185, 0.106, 2.6),
        ring((0, 0.01, 1.5), 0.12, 0.08, 2.4),
    ], [M["linen"]], seg=16, col=col, cap_start=False, cap_end=False)
    bind(t, rig, TORSO + sided("thigh"), bias={"hips": 1.5})
    belt = loft("belt", [ring((0, 0.0, 1.03), 0.168, 0.11, 2.2), ring((0, 0.0, 1.07), 0.162, 0.107, 2.2)],
                [M["leather"]], seg=16, col=col, cap_start=False, cap_end=False, subsurf=0)
    bind(belt, rig, ["hips"])


def outfit_robe(rig, M, col):
    """Scholar/mage: ankle-length robe, wide sleeves, sash, gold-edged
    lapels crossing left over right."""
    def lapel(i, k, ang):
        # gold trim down the front edge and along the hem
        return 1 if abs(ang + math.pi / 2 + 0.25) < 0.22 or i == 0 else 0
    robe = loft("robe", [
        ring((0, 0.03, 0.06), 0.33, 0.27),
        ring((0, 0.02, 0.12), 0.31, 0.25),
        ring((0, 0.01, 0.45), 0.25, 0.19),
        ring((0, 0.0, 0.8), 0.2, 0.14),
        ring((0, 0.0, 1.0), 0.175, 0.118, 2.2),
        ring((0, 0.0, 1.1), 0.16, 0.108, 2.2),
        ring((0, -0.005, 1.25), 0.168, 0.113, 2.3),
        ring((0, -0.01, 1.36), 0.18, 0.12, 2.4),
        ring((0, 0.0, 1.45), 0.198, 0.11, 2.8),
        ring((0, 0.01, 1.51), 0.14, 0.085, 2.6),
        ring((0, 0.01, 1.55), 0.075, 0.072),
    ], [M["robe"], M["gold"]], seg=20, col=col, cap_start=False, cap_end=False, face_mat=lapel)
    bind(robe, rig, TORSO + ["neck"] + sided("thigh", "shin"),
         bias={"hips": 1.2, "shin.L": 0.6, "shin.R": 0.6})
    sash = loft("sash", [ring((0, 0.0, 1.02), 0.18, 0.122, 2.2), ring((0, 0.0, 1.09), 0.168, 0.115, 2.2)],
                [M["robe_in"]], seg=16, col=col, cap_start=False, cap_end=False, subsurf=0)
    bind(sash, rig, ["hips"])
    for k, (x, ln) in enumerate(((0.05, 0.3), (0.09, 0.24))):
        tail = loft("sash_tail%d" % k, [ring((x, -0.12, 1.03), 0.025, 0.008), ring((x + 0.01, -0.13, 1.03 - ln), 0.03, 0.008)],
                    [M["robe_in"]], seg=8, col=col, subsurf=0)
        bind(tail, rig, ["hips"] + sided("thigh"), bias={"hips": 2.0})
    for side, s in (("L", 1), ("R", -1)):
        def cuff(i, k, ang):
            return 1 if i == 3 else 0
        sl = loft("sleeve." + side, [
            ring((0.17 * s, 0.01, 1.47), 0.075, 0.075),
            ring((0.205 * s, 0.013, 1.38), 0.075, 0.077),
            ring((0.235 * s, 0.02, 1.17), 0.08, 0.085),
            ring((0.255 * s, 0.01, 1.02), 0.1, 0.1),
            ring((0.262 * s, 0.006, 0.97), 0.105, 0.105),
        ], [M["robe"], M["gold"]], seg=14, col=col, cap_start=False, cap_end=False, face_mat=cuff)
        bind(sl, rig, ["chest", "upperarm." + side, "forearm." + side])
    collar = loft("collar", [ring((0, 0.015, 1.52), 0.085, 0.08), ring((0, 0.02, 1.58), 0.075, 0.072)],
                  [M["gold"]], seg=16, col=col, cap_start=False, cap_end=False)
    bind(collar, rig, ["chest", "neck"])


def outfit_armor(rig, M, col):
    """Warrior: dark steel cuirass with gold edges, layered pauldrons, plate
    faulds over a crimson skirt, vambraces and greaves."""
    def edged(i, k, ang):
        return 1 if i in (0, 5) or abs(ang + math.pi / 2) < 0.12 else 0
    cuirass = loft("cuirass", [
        ring((0, 0.0, 1.0), 0.18, 0.12, 2.4),
        ring((0, 0.0, 1.12), 0.165, 0.112, 2.4),
        ring((0, -0.01, 1.26), 0.18, 0.125, 2.6),
        ring((0, -0.02, 1.37), 0.195, 0.135, 2.8),
        ring((0, -0.005, 1.45), 0.205, 0.12, 3.0),
        ring((0, 0.01, 1.51), 0.13, 0.09, 2.6),
    ], [M["dark_steel"], M["gold"]], seg=20, col=col, cap_start=False, cap_end=False, face_mat=edged)
    bind(cuirass, rig, TORSO + sided("upperarm"), bias={"upperarm.L": 0.3, "upperarm.R": 0.3})
    skirt = loft("war_skirt", [
        ring((0, 0.01, 0.5), 0.25, 0.19),
        ring((0, 0.0, 0.75), 0.21, 0.15),
        ring((0, 0.0, 1.0), 0.18, 0.122, 2.2),
    ], [M["crimson"]], seg=18, col=col, cap_start=False, cap_end=False)
    bind(skirt, rig, ["hips"] + sided("thigh", "shin"), bias={"hips": 1.5})
    # Faulds: three overlapping plate bands
    for k, (z, r) in enumerate(((1.0, 0.19), (0.92, 0.205), (0.84, 0.22))):
        def band(i, kk, ang):
            return 1 if i == 0 else 0
        f = loft("fauld%d" % k, [ring((0, 0.0, z - 0.09), r + 0.012, r * 0.72 + 0.012, 2.4), ring((0, 0.0, z), r, r * 0.7, 2.4)],
                 [M["dark_steel"], M["gold"]], seg=20, col=col, cap_start=False, cap_end=False, face_mat=band, subsurf=0)
        bind(f, rig, ["hips"] + sided("thigh"), bias={"hips": 2.5 - k * 0.6})
    belt = loft("war_belt", [ring((0, 0.0, 1.01), 0.188, 0.128, 2.4), ring((0, 0.0, 1.055), 0.18, 0.123, 2.4)],
                [M["leather"]], seg=18, col=col, cap_start=False, cap_end=False, subsurf=0)
    bind(belt, rig, ["hips"])
    buckle = prim("cube", "buckle", M["gold"], loc=(0, -0.13, 1.032), scale=(0.035, 0.012, 0.03), bevel=0.006)
    link(buckle, col)
    rigid(buckle, rig, "hips")
    for side, s in (("L", 1), ("R", -1)):
        # Pauldron: three stacked shells, rigid to the upper arm.
        for k in range(3):
            def rim(i, kk, ang):
                return 1 if i == 0 else 0
            z = 1.5 - k * 0.055
            p = loft("pauldron%d.%s" % (k, side), [
                ring((0.25 * s, 0.01, z - 0.085), 0.132 - k * 0.008, 0.127 - k * 0.008, 2.4),
                ring((0.25 * s, 0.01, z - 0.07), 0.13 - k * 0.008, 0.125 - k * 0.008, 2.4),
                ring((0.235 * s, 0.01, z - 0.02), 0.122 - k * 0.008, 0.118 - k * 0.008, 2.4),
                ring((0.205 * s, 0.01, z + 0.03), 0.085 - k * 0.012, 0.09 - k * 0.012, 2.4),
            ], [M["dark_steel"], M["gold"]], seg=14, col=col, cap_start=False, face_mat=rim)
            rigid(p, rig, "upperarm." + side)
        vb = loft("vambrace." + side, [
            ring((0.237 * s, 0.018, 1.14), 0.05, 0.052, 2.4),
            ring((0.252 * s, 0.008, 1.05), 0.052, 0.05, 2.4),
            ring((0.264 * s, -0.004, 0.965), 0.04, 0.036, 2.4),
        ], [M["dark_steel"]], seg=12, col=col)
        bind(vb, rig, ["forearm." + side])
        gr = loft("greave." + side, [
            ring((0.106 * s, 0.002, 0.56), 0.068, 0.074, 2.4),
            ring((0.108 * s, 0.01, 0.42), 0.068, 0.076, 2.4),
            ring((0.11 * s, 0.02, 0.26), 0.055, 0.06, 2.4),
        ], [M["dark_steel"]], seg=12, col=col)
        bind(gr, rig, ["shin." + side])
        knee = blob("knee." + side, M["gold"], (0.106 * s, -0.05, 0.53), (0.045, 0.03, 0.045), col)
        rigid(knee, rig, "shin." + side)
    gorget = loft("gorget", [ring((0, 0.015, 1.5), 0.1, 0.09, 2.4), ring((0, 0.02, 1.57), 0.075, 0.072)],
                  [M["gold"]], seg=16, col=col, cap_start=False, cap_end=False)
    bind(gorget, rig, ["chest", "neck"])


# ---------------------------------------------------------------------------
# weapons (rigid to the right hand)
# ---------------------------------------------------------------------------

def _hand_frame(rig, side="R"):
    """World matrix of a grip in the hand: Z = along the weapon, origin in
    the fist. Built from the hand bone's rest pose."""
    b = rig.data.bones["hand." + side]
    origin = (b.head_local + b.tail_local) * 0.5 + Vector((0, -0.005, 0))
    return origin


def greatsword(rig, M, col, side="R", tilt=(170.0, 0.0, -6.0)):
    """Oversized, ornate blade with a gold guard and a gem. Built along +Z
    from the grip, then tilted (degrees about X, Y, Z) in the REST pose.
    tilt X 180 = straight down; the idle pose bends the arm ~35 deg forward,
    so 170 ends up with the tip forward and low, near the ground."""
    parts = []

    def blade_mat(i, k, ang):
        return 1 if abs(ang + math.pi / 2) < 0.5 and 0 < i < 4 else 0   # gold inlay on the flat
    parts.append(loft("blade", [
        ring((0, 0, 0.16), 0.055, 0.012, 2.6),
        ring((0, 0, 0.3), 0.07, 0.013, 2.6),
        ring((0, 0, 0.75), 0.075, 0.012, 2.6),
        ring((0, 0, 1.05), 0.07, 0.011, 2.6),
        ring((0, 0, 1.18), 0.05, 0.009, 2.4),
        ring((0, 0, 1.27), 0.004, 0.003),
    ], [M["steel"], M["gold"]], seg=12, col=col, face_mat=blade_mat, front=(0, 1, 0), subsurf=0))
    # Guard: swept horns
    parts.append(loft("guard", [ring((x, 0, 0.12 + abs(x) ** 2 * 3.0), 0.03 - abs(x) * 0.12, 0.028 - abs(x) * 0.1)
                                for x in (-0.16, -0.1, -0.04, 0.0, 0.04, 0.1, 0.16)],
                      [M["gold"]], seg=10, col=col, front=(0, 1, 0)))
    parts.append(blob("gem", M["ruby"], (0, -0.03, 0.13), (0.025, 0.012, 0.025), col, seg=10))
    parts.append(loft("grip", [ring((0, 0, -0.2), 0.022, 0.022), ring((0, 0, 0.1), 0.02, 0.02)],
                      [M["crimson"]], seg=8, col=col, subsurf=0))
    parts.append(blob("pommel", M["gold"], (0, 0, -0.23), (0.035, 0.035, 0.04), col))
    _mount(parts, rig, side, tilt)


def staff(rig, M, col, side="R", tilt=(35.0, 0.0, 0.0)):
    """Tall staff; tilt X 35 cancels the idle arm bend so it stands upright."""
    parts = [
        loft("pole", [ring((0, 0, -0.85), 0.018, 0.018), ring((0, 0, 0.3), 0.022, 0.022), ring((0, 0, 0.9), 0.026, 0.026)],
             [M["wood"]], seg=8, col=col, subsurf=0),
    ]
    # Crescent head holding a glowing jade orb
    parts.append(loft("crescent", [ring((0.12 * math.sin(a), 0, 1.0 + 0.12 * (1 - math.cos(a))), 0.015, 0.015)
                                   for a in [math.radians(d) for d in range(-120, 121, 30)]],
                      [M["gold"]], seg=8, col=col, front=(0, 1, 0)))
    parts.append(blob("orb", M["jade"], (0, 0, 1.11), (0.055, 0.055, 0.055), col))
    for z in (0.3, 0.9):
        parts.append(loft("band", [ring((0, 0, z - 0.02), 0.03, 0.03), ring((0, 0, z + 0.02), 0.03, 0.03)],
                          [M["gold"]], seg=8, col=col, subsurf=0))
    _mount(parts, rig, side, tilt)


def _mount(parts, rig, side, tilt):
    origin = _hand_frame(rig, side)
    rot = Matrix.Rotation(math.radians(tilt[2]), 4, "Z") @ Matrix.Rotation(math.radians(tilt[1]), 4, "Y") \
        @ Matrix.Rotation(math.radians(tilt[0]), 4, "X")
    for o in parts:
        o.matrix_world = Matrix.Translation(origin) @ rot @ o.matrix_world
        rigid(o, rig, "hand." + side)


# ---------------------------------------------------------------------------
# animation library
# ---------------------------------------------------------------------------

def _merge(*poses):
    out = {}
    for p in poses:
        for k, v in p.items():
            a = out.get(k, (0, 0, 0))
            out[k] = (a[0] + v[0], a[1] + v[1], a[2] + v[2])
    return out


def animate(rig, style="hero"):
    """Keys Idle/Walk/Run/Attack/Cast/Hurt/Die. style "hero" holds a weapon
    in the right hand; "ghoul" is hunched with clawing arms."""
    hunch = style == "ghoul"
    base = {
        "upperarm.L": (4, 0, -6), "forearm.L": (-14, 0, 0),
        "upperarm.R": (-10, 0, 8), "forearm.R": (-25, 0, 0), "hand.R": (0, 0, 0),
        "shin.L": (4, 0, 0), "shin.R": (4, 0, 0),
    }
    if hunch:
        base = {
            "spine": (18, 0, 0), "chest": (14, 0, 0), "neck": (-10, 0, 0), "head": (-14, 0, 0),
            "upperarm.L": (-35, 0, -12), "forearm.L": (-30, 0, 0),
            "upperarm.R": (-30, 0, 12), "forearm.R": (-35, 0, 0),
            "thigh.L": (-12, 0, 0), "thigh.R": (-6, 0, 0), "shin.L": (20, 0, 0), "shin.R": (14, 0, 0),
        }
    sink = -0.03 if hunch else 0.0

    def k(f, pose, rz=0.0):
        key_pose(rig, f, _merge(base, pose), root_z=rz + sink)

    new_action(rig, "Idle")
    for f, t in ((1, 0.0), (7, 1.0), (13, 0.0), (19, -1.0), (25, 0.0)):
        k(f, {"chest": (1.5 * t, 0, 0), "head": (-1.5 * t, 2 * t, 0), "upperarm.L": (2 * t, 0, 0),
              "upperarm.R": (-2 * t, 0, 0), "forearm.R": (-3 * t, 0, 0)}, -0.004 * abs(t))

    new_action(rig, "Walk")
    for f in range(1, 26, 3):
        ph = (f - 1) / 24.0 * math.tau
        s, c = math.sin(ph), math.cos(ph)
        amp = 18 if hunch else 26
        k(f, {
            "thigh.L": (-amp * s, 0, 0), "thigh.R": (amp * s, 0, 0),
            "shin.L": (6 + 38 * max(0.0, c) ** 1.5, 0, 0), "shin.R": (6 + 38 * max(0.0, -c) ** 1.5, 0, 0),
            "foot.L": (-8 * s, 0, 0), "foot.R": (8 * s, 0, 0),
            "upperarm.L": (18 * s, 0, 0), "forearm.L": (-6 - 10 * max(0.0, -s), 0, 0),
            "upperarm.R": (-8 * s, 0, 0),
            "hips": (0, -6 * s, 0), "chest": (2, 9 * s, 0), "head": (0, 3 * s, 0),
        }, 0.022 * abs(math.cos(ph)) - 0.02)

    new_action(rig, "Run")
    for f in range(1, 18, 2):
        ph = (f - 1) / 16.0 * math.tau
        s, c = math.sin(ph), math.cos(ph)
        k(f, {
            "spine": (10, 0, 0), "chest": (6, 12 * s, 0), "head": (-12, 4 * s, 0), "hips": (0, -9 * s, 0),
            "thigh.L": (-50 * s - 8, 0, 0), "thigh.R": (50 * s - 8, 0, 0),
            "shin.L": (10 + 75 * max(0.0, c) ** 1.2, 0, 0), "shin.R": (10 + 75 * max(0.0, -c) ** 1.2, 0, 0),
            "upperarm.L": (35 * s, 0, -6), "forearm.L": (-55, 0, 0),
            "upperarm.R": (-15 * s - 10, 0, 4), "forearm.R": (-30, 0, 0),
        }, 0.05 * abs(c) - 0.055)

    new_action(rig, "Attack")
    if hunch:
        keys = [
            (1, {}, 0.0),
            (6, {"upperarm.R": (-110, 0, 30), "forearm.R": (-40, 0, 0), "upperarm.L": (-90, 0, -30), "chest": (-10, -15, 0),
                 "head": (-10, 0, 0)}, 0.0),
            (10, {"upperarm.R": (-40, 0, -10), "forearm.R": (-5, 0, 0), "upperarm.L": (-30, 0, 10), "forearm.L": (-5, 0, 0),
                  "spine": (20, 0, 0), "chest": (15, 10, 0), "thigh.L": (-25, 0, 0), "shin.L": (20, 0, 0)}, -0.03),
            (14, {"upperarm.R": (-30, 0, -15), "upperarm.L": (-25, 0, 5), "spine": (22, 0, 0), "thigh.L": (-25, 0, 0),
                  "shin.L": (20, 0, 0)}, -0.03),
            (20, {}, 0.0),
        ]
    else:
        keys = [
            (1, {}, 0.0),
            # wind-up: blade raised high behind the right shoulder, torso turned
            (6, {"upperarm.R": (-150, 0, 25), "forearm.R": (-55, 0, 0), "hand.R": (-20, 0, 0),
                 "upperarm.L": (-40, 0, -20), "forearm.L": (-40, 0, 0),
                 "spine": (-6, -18, 0), "chest": (-4, -16, 0), "thigh.R": (12, 0, 0), "thigh.L": (-14, 0, 0),
                 "shin.L": (12, 0, 0)}, 0.0),
            # the cut: everything comes down and across
            (10, {"upperarm.R": (-60, 0, -20), "forearm.R": (-10, 0, 0), "hand.R": (25, 0, 0),
                  "upperarm.L": (10, 0, -10), "forearm.L": (-30, 0, 0),
                  "spine": (16, 16, 0), "chest": (10, 16, 0), "thigh.R": (22, 0, 0), "thigh.L": (-28, 0, 0),
                  "shin.L": (30, 0, 0), "shin.R": (8, 0, 0)}, -0.05),
            (14, {"upperarm.R": (-45, 0, -25), "forearm.R": (-8, 0, 0), "hand.R": (30, 0, 0),
                  "upperarm.L": (15, 0, -10), "forearm.L": (-25, 0, 0),
                  "spine": (18, 18, 0), "chest": (10, 18, 0), "thigh.R": (22, 0, 0), "thigh.L": (-28, 0, 0),
                  "shin.L": (30, 0, 0), "shin.R": (8, 0, 0)}, -0.055),
            (20, {}, 0.0),
        ]
    for f, pose, rz in keys:
        k(f, pose, rz)

    new_action(rig, "Cast")
    for f, pose, rz in [
        (1, {}, 0.0),
        (7, {"upperarm.R": (-160, 0, 20), "forearm.R": (-20, 0, 0), "upperarm.L": (-150, 0, -25), "forearm.L": (-30, 0, 0),
             "spine": (-8, 0, 0), "head": (-12, 0, 0)}, 0.0),
        (12, {"upperarm.R": (-85, 0, 5), "forearm.R": (-5, 0, 0), "upperarm.L": (-85, 0, -5), "forearm.L": (-5, 0, 0),
              "spine": (10, 0, 0), "chest": (6, 0, 0), "thigh.L": (-22, 0, 0), "shin.L": (18, 0, 0),
              "thigh.R": (10, 0, 0)}, -0.03),
        (15, {"upperarm.R": (-82, 0, 5), "forearm.R": (-5, 0, 0), "upperarm.L": (-82, 0, -5), "forearm.L": (-5, 0, 0),
              "spine": (12, 0, 0), "chest": (6, 0, 0), "thigh.L": (-22, 0, 0), "shin.L": (18, 0, 0),
              "thigh.R": (10, 0, 0)}, -0.03),
        (20, {}, 0.0),
    ]:
        k(f, pose, rz)

    new_action(rig, "Hurt")
    for f, pose in [
        (1, {}),
        (4, {"spine": (-14, -8, 0), "chest": (-8, 0, 0), "head": (-18, -8, 0), "upperarm.L": (20, 0, -25),
             "upperarm.R": (10, 0, 20), "thigh.L": (12, 0, 0), "shin.L": (10, 0, 0)}),
        (10, {}),
    ]:
        k(f, pose)

    new_action(rig, "Die")
    # Falls backwards; the weapon arm swings over the head so the blade ends
    # flat on the ground instead of sticking up through the floor.
    for f, pose, rz in [
        (1, {}, 0.0),
        (6, {"spine": (20, 0, 0), "head": (20, 0, 0), "thigh.L": (-20, 0, 0), "shin.L": (40, 0, 0),
             "shin.R": (30, 0, 0), "upperarm.L": (-20, 0, -10), "root": (-6, 0, 0)}, -0.1),
        (12, {"spine": (-5, 0, 0), "upperarm.R": (30, 0, 50), "upperarm.L": (30, 0, -50), "thigh.L": (-30, 0, 0),
              "shin.L": (40, 0, 0), "shin.R": (20, 0, 0), "root": (-50, 0, 0)}, -0.05),
        (18, {"upperarm.R": (70, 0, 60), "forearm.R": (0, 0, 0), "upperarm.L": (10, 0, -75), "head": (-10, 15, 0),
              "thigh.L": (-20, 0, 0), "shin.L": (15, 0, 0), "root": (-90, 0, 0)}, 0.1),
        (24, {"upperarm.R": (80, 0, 60), "forearm.R": (0, 0, 0), "upperarm.L": (5, 0, -80), "forearm.L": (-10, 0, 0),
              "head": (-15, 25, 0), "thigh.L": (-15, 0, 0), "shin.L": (10, 0, 0), "root": (-90, 0, 0)}, 0.1),
    ]:
        if hunch:  # ghoul's base pose would fight the fall; keep only the fall
            key_pose(rig, f, pose, root_z=rz)
        else:
            k(f, pose, rz)


# ---------------------------------------------------------------------------
# self-check of the sign conventions documented at the top
# ---------------------------------------------------------------------------

def check_conventions():
    """Poses single bones and checks where their tails go. Returns a list
    of failures (empty = the docstring is right)."""
    from make_demo_assets import reset_scene
    reset_scene()
    rig = build_rig("CheckRig")
    fails = []

    def tail(bone, rot):
        for pb in rig.pose.bones:
            pb.rotation_euler = (0, 0, 0)
        rig.pose.bones[bone].rotation_euler = [math.radians(a) for a in rot]
        bpy.context.view_layer.update()
        return rig.pose.bones[bone].tail.copy()

    def expect(what, cond):
        if not cond:
            fails.append(what)

    rest = {b: tail(b, (0, 0, 0)) for b in ("upperarm.L", "upperarm.R", "thigh.R", "forearm.R", "shin.L", "chest", "head")}
    expect("upperarm -X forward", tail("upperarm.L", (-40, 0, 0)).y < rest["upperarm.L"].y - 0.1)
    expect("thigh -X forward", tail("thigh.R", (-40, 0, 0)).y < rest["thigh.R"].y - 0.1)
    expect("forearm -X forward", tail("forearm.R", (-60, 0, 0)).y < rest["forearm.R"].y - 0.1)
    expect("shin +X back", tail("shin.L", (60, 0, 0)).y > rest["shin.L"].y + 0.1)
    expect("chest +X forward", tail("chest", (40, 0, 0)).y < rest["chest"].y - 0.05)
    expect("head +X forward", tail("head", (40, 0, 0)).y < rest["head"].y - 0.05)
    expect("upperarm.L -Z outward", tail("upperarm.L", (0, 0, -40)).x > rest["upperarm.L"].x + 0.1)
    expect("upperarm.R +Z outward", tail("upperarm.R", (0, 0, 40)).x < rest["upperarm.R"].x - 0.1)
    for pb in rig.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    rig.pose.bones["spine"].rotation_euler = (0, math.radians(40), 0)
    bpy.context.view_layer.update()
    expect("spine +Y turns to the left", rig.pose.bones["upperarm.L"].head.y > 0.08)
    for pb in rig.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    root = rig.pose.bones["root"]
    root.rotation_euler = (math.radians(-60), 0, 0)
    bpy.context.view_layer.update()
    expect("root -X falls backward", rig.pose.bones["head"].tail.y > 0.5)
    return fails


if __name__ == "__main__":
    import sys
    print("convention failures:", check_conventions())
    sys.exit(0)
