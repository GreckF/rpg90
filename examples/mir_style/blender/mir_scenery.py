"""Scenery kit for the Mir-style example: realistic village buildings and
trees, built from code like the character kit (mir_character.py).

The look we want (see .claude/skills/mir-character/SKILL.md, "scenery"):
- real-world proportions and many small parts: stone plinth, timber frame,
  lime-plaster walls, lattice windows, curved tiled roofs with ridge
  ornaments and tile ends, lanterns, barrels and firewood at the walls;
- natural, dirty, finely textured materials (stains at the wall feet,
  weathered timber, grey or brown clay tiles);
- buildings standing at 45 degrees to the grid so two walls show, the
  silhouette is a lively diamond and the roof reads in 3D;
- trees from hundreds of alpha "leaf cards" around real branches, so the
  crown has a ragged, see-through outline and dark gaps instead of smooth
  blobs.

Everything is original. Units: 1 Blender unit = 1 map cell; buildings are
built along X (long side) with their door at -Y, then turned as a whole.

    python examples/mir_style/blender/mir_scenery.py   # quick self-check
"""

import math
import random

import bpy
from mathutils import Matrix, Vector

from make_demo_assets import collection, link, material, prim  # noqa: F401
import mir_character as mc


# ---------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------

def _nodes(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes, nt.links, nt.nodes.get("Principled BSDF")


def plaster_material(name, color=(0.82, 0.77, 0.66), dirt=(0.36, 0.3, 0.22), seed=0.0):
    """Lime plaster: blotchy, with damp dirt creeping up from the ground
    (object Z) and fine bump."""
    m, nt, n, L, bsdf = _nodes(name)
    bsdf.inputs["Roughness"].default_value = 0.95
    tc = n.new("ShaderNodeTexCoord")
    geo = n.new("ShaderNodeNewGeometry")       # world Z: height above ground
    sep = n.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs[0])
    noise = n.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["W"].default_value = seed
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 12.0
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    # dirt line: low on the wall, wobbling with the noise
    wob = n.new("ShaderNodeMath")
    wob.operation = "MULTIPLY_ADD"
    wob.inputs[1].default_value = 0.5
    L.new(noise.outputs["Fac"], wob.inputs[0])
    L.new(sep.outputs["Z"], wob.inputs[2])
    rng = n.new("ShaderNodeMapRange")
    rng.inputs["From Min"].default_value = 0.35
    rng.inputs["From Max"].default_value = 1.05
    L.new(wob.outputs[0], rng.inputs["Value"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(rng.outputs["Result"], mix.inputs["Factor"])
    mix.inputs[6].default_value = (*dirt, 1)
    mix.inputs[7].default_value = (*color, 1)
    # blotches
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 18.0
    fine.inputs["Detail"].default_value = 8.0
    L.new(tc.outputs["Object"], fine.inputs["Vector"])
    fr = n.new("ShaderNodeMapRange")
    fr.inputs["To Min"].default_value = 0.78
    L.new(fine.outputs["Fac"], fr.inputs["Value"])
    mul = n.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    L.new(mix.outputs[2], mul.inputs[0])
    L.new(fr.outputs["Result"], mul.inputs["Scale"])
    L.new(mul.outputs["Vector"], bsdf.inputs["Base Color"])
    b = n.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.35
    L.new(fine.outputs["Fac"], b.inputs["Height"])
    L.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def wood_material(name, color=(0.3, 0.19, 0.11), seed=0.0, scale=1.0, weather=0.35):
    """Weathered timber: stretched grain noise (along the object's longest
    axis is close enough at this size) and grey sun-bleached patches."""
    m, nt, n, L, bsdf = _nodes(name)
    bsdf.inputs["Roughness"].default_value = 0.85
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (30 * scale, 30 * scale, 3 * scale)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    grain = n.new("ShaderNodeTexNoise")
    grain.noise_dimensions = "4D"
    grain.inputs["W"].default_value = seed
    grain.inputs["Detail"].default_value = 10.0
    L.new(mp.outputs["Vector"], grain.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (*[c * 0.55 for c in color], 1)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (*color, 1)
    L.new(grain.outputs["Fac"], ramp.inputs["Fac"])
    bleach = n.new("ShaderNodeTexNoise")
    bleach.inputs["Scale"].default_value = 4.0
    L.new(tc.outputs["Object"], bleach.inputs["Vector"])
    br = n.new("ShaderNodeMapRange")
    br.inputs["From Min"].default_value = 0.55
    br.inputs["From Max"].default_value = 0.75
    br.inputs["To Max"].default_value = weather
    L.new(bleach.outputs["Fac"], br.inputs["Value"])
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(br.outputs["Result"], mix.inputs["Factor"])
    L.new(ramp.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (0.42, 0.39, 0.34, 1)
    L.new(mix.outputs[2], bsdf.inputs["Base Color"])
    b = n.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.5
    L.new(grain.outputs["Fac"], b.inputs["Height"])
    L.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def leaf_material(name, dark, light, stretch=1.0, density=5.0, size=0.42, translucent=0.12, shape=(1.0, 1.0)):
    """Alpha-masked leaf clusters for leaf cards.

    UV space holds a Voronoi field: every cell is one leaf (an ellipse of
    radius [param size] cells, stretched by [param stretch] - large values
    give needles), coloured between dark and light at random. A radial
    falloff rounds the cluster off. Face attribute "rand" tints whole cards
    and ambient occlusion darkens the inside of the crown.
    """
    m, nt, n, L, bsdf = _nodes(name)
    bsdf.inputs["Roughness"].default_value = 0.7
    uv = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (density * stretch, density, 1)
    L.new(uv.outputs["UV"], mp.inputs["Vector"])
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Randomness"].default_value = 1.0
    L.new(mp.outputs["Vector"], vor.inputs["Vector"])
    leaf = n.new("ShaderNodeMath")
    leaf.operation = "LESS_THAN"
    leaf.inputs[1].default_value = size * stretch ** 0.5
    L.new(vor.outputs["Distance"], leaf.inputs[0])
    # radial falloff with a ragged edge; shape > 1 narrows the card's
    # outline along u (needle sprays)
    ctr = n.new("ShaderNodeVectorMath")
    ctr.operation = "MULTIPLY_ADD"
    ctr.inputs[1].default_value = (shape[0], shape[1], 0.0)
    ctr.inputs[2].default_value = (-0.5 * shape[0], -0.5 * shape[1], 0.0)
    L.new(uv.outputs["UV"], ctr.inputs[0])
    c = n.new("ShaderNodeVectorMath")
    c.operation = "LENGTH"
    L.new(ctr.outputs["Vector"], c.inputs[0])
    rag = n.new("ShaderNodeTexNoise")
    rag.inputs["Scale"].default_value = 6.0
    L.new(uv.outputs["UV"], rag.inputs["Vector"])
    edge = n.new("ShaderNodeMath")
    edge.operation = "MULTIPLY_ADD"
    edge.inputs[1].default_value = 0.25
    edge.inputs[2].default_value = 0.3
    L.new(rag.outputs["Fac"], edge.inputs[0])
    inside = n.new("ShaderNodeMath")
    inside.operation = "LESS_THAN"
    L.new(c.outputs["Value"], inside.inputs[0])
    L.new(edge.outputs[0], inside.inputs[1])
    alpha = n.new("ShaderNodeMath")
    alpha.operation = "MULTIPLY"
    L.new(leaf.outputs[0], alpha.inputs[0])
    L.new(inside.outputs[0], alpha.inputs[1])
    L.new(alpha.outputs[0], bsdf.inputs["Alpha"])
    # colour: per leaf (Voronoi colour) and per card ("rand")
    sep = n.new("ShaderNodeSeparateColor")
    L.new(vor.outputs["Color"], sep.inputs[0])
    attr = n.new("ShaderNodeAttribute")
    attr.attribute_type = "GEOMETRY"
    attr.attribute_name = "rand"
    k = n.new("ShaderNodeMath")
    k.operation = "MULTIPLY_ADD"
    k.inputs[1].default_value = 0.5
    L.new(sep.outputs[0], k.inputs[0])
    L.new(attr.outputs["Fac"], k.inputs[2])
    k.use_clamp = True
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].color = (*light, 1)
    L.new(k.outputs[0], ramp.inputs["Fac"])
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.9
    L.new(ramp.outputs["Color"], ao.inputs["Color"])
    shade = n.new("ShaderNodeMapRange")
    shade.inputs["To Min"].default_value = 0.25
    L.new(ao.outputs["AO"], shade.inputs["Value"])
    mul = n.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    L.new(ramp.outputs["Color"], mul.inputs[0])
    L.new(shade.outputs["Result"], mul.inputs["Scale"])
    L.new(mul.outputs["Vector"], bsdf.inputs["Base Color"])
    # Shade with the clump's outward normal (face attribute "cn") instead of
    # the random card normal: clumps read as lit/shadowed masses, the way
    # painted and pre-rendered foliage does, instead of noise.
    cn = n.new("ShaderNodeAttribute")
    cn.attribute_type = "GEOMETRY"
    cn.attribute_name = "cn"
    nrm = n.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L.new(cn.outputs["Vector"], nrm.inputs[0])
    L.new(nrm.outputs["Vector"], bsdf.inputs["Normal"])
    # a little light through the leaves
    out = n.get("Material Output")
    tr = n.new("ShaderNodeBsdfTranslucent")
    L.new(mul.outputs["Vector"], tr.inputs["Color"])
    L.new(nrm.outputs["Vector"], tr.inputs["Normal"])
    mixs = n.new("ShaderNodeMixShader")
    mixs.inputs[0].default_value = translucent
    L.new(bsdf.outputs[0], mixs.inputs[1])
    L.new(tr.outputs[0], mixs.inputs[2])
    # keep the cut-out on the translucent part too
    tp = n.new("ShaderNodeBsdfTransparent")
    cut = n.new("ShaderNodeMixShader")
    L.new(alpha.outputs[0], cut.inputs[0])
    L.new(tp.outputs[0], cut.inputs[1])
    L.new(mixs.outputs[0], cut.inputs[2])
    L.new(cut.outputs[0], out.inputs["Surface"])
    return m


def scenery_mats():
    M = {}
    M["plaster"] = plaster_material("s_plaster", color=(0.78, 0.73, 0.62))
    M["plaster2"] = plaster_material("s_plaster2", color=(0.74, 0.66, 0.53), dirt=(0.3, 0.24, 0.17), seed=3)
    M["timber"] = wood_material("s_timber", (0.27, 0.17, 0.1))
    M["timber_red"] = wood_material("s_timber_red", (0.42, 0.13, 0.08), seed=2)
    M["plank"] = wood_material("s_plank", (0.38, 0.27, 0.16), seed=4, scale=0.7)
    M["bark"] = wood_material("s_bark", (0.16, 0.14, 0.12), seed=5, scale=1.6, weather=0.12)
    M["pine_bark"] = wood_material("s_pine_bark", (0.26, 0.15, 0.1), seed=6, scale=1.6, weather=0.1)
    M["stone"] = material("s_stone", (0.5, 0.48, 0.44), rough=0.9, grit=0.5, scale=6, bump=0.9, voronoi=0.5, seed=1)
    M["tile"] = material("s_tile", (0.17, 0.18, 0.2), rough=0.6, grit=0.35, scale=30, bump=0.3)
    M["tile_brown"] = material("s_tile_brown", (0.22, 0.13, 0.09), rough=0.65, grit=0.4, scale=30, bump=0.3, seed=2)
    M["paper"] = material("s_paper", (0.86, 0.8, 0.62), rough=0.9, grit=0.2, scale=40)
    M["lantern"] = material("s_lantern", (0.8, 0.12, 0.05), rough=0.6, grit=0.1,
                            emission=(1.0, 0.35, 0.1, 2.5))
    M["iron"] = material("s_iron", (0.15, 0.14, 0.13), metallic=0.8, rough=0.55, grit=0.3)
    M["cloth"] = material("s_cloth", (0.2, 0.26, 0.4), rough=0.95, grit=0.4, scale=50, bump=0.3)
    M["cloth_red"] = material("s_cloth_red", (0.5, 0.12, 0.08), rough=0.95, grit=0.4, scale=50, bump=0.3)
    M["straw"] = material("s_straw", (0.62, 0.5, 0.28), rough=0.95, grit=0.5, scale=80, bump=0.6)
    M["clay"] = material("s_clay", (0.36, 0.23, 0.15), rough=0.5, grit=0.3, scale=20)
    M["leaf"] = leaf_material("s_leaf", (0.03, 0.08, 0.02), (0.34, 0.52, 0.1))
    M["leaf2"] = leaf_material("s_leaf2", (0.07, 0.09, 0.02), (0.52, 0.48, 0.1), density=6.0)
    M["needle"] = leaf_material("s_needle", (0.02, 0.06, 0.03), (0.17, 0.3, 0.1),
                                stretch=5.0, density=4.0, size=0.12, translucent=0.08, shape=(2.2, 1.0))
    # opaque inner foliage: gives crowns body so the cards only make the edge
    M["core"] = material("s_core", (0.06, 0.13, 0.03), rough=0.9, grit=0.6, scale=25, bump=1.0)
    M["core2"] = material("s_core2", (0.13, 0.13, 0.03), rough=0.9, grit=0.6, scale=25, bump=1.0, seed=2)
    M["pine_core"] = material("s_pine_core", (0.03, 0.08, 0.04), rough=0.9, grit=0.6, scale=25, bump=1.0, seed=3)
    return M


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def box(name, mat, x0, x1, y0, y1, z0, z1, col, bevel=0.0):
    """Axis-aligned box from its extents."""
    o = prim("cube", name, mat, loc=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
             scale=((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2), bevel=bevel)
    link(o, col)
    return o


def beam(name, mat, a, b, r, col, sides=6):
    """Round or square timber from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = prim("cyl", name, mat, loc=(a + b) / 2, scale=(r, r, d.length / 2), vertices=sides)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    link(o, col)
    return o


def mesh_obj(name, verts, faces, mat, col, smooth=False, mats=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    for m in (mats or [mat]):
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    col.objects.link(o)
    return o


def grid_surface(name, nu, nv, fn, mat, col, smooth=True, thickness=0.0):
    """Surface from fn(u, v) -> (x, y, z), u, v in [0, 1]."""
    verts = [fn(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    faces = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i)
             for j in range(nv) for i in range(nu)]
    o = mesh_obj(name, verts, faces, mat, col, smooth=smooth)
    if thickness:
        s = o.modifiers.new("solid", "SOLIDIFY")
        s.thickness = thickness
        s.offset = -1.0
    return o


def turn(col, angle_deg, origin=(0, 0, 0)):
    """Rotate every object of a collection about the vertical axis through
    origin (objects are parented to a helper empty)."""
    piv = bpy.data.objects.new(col.name + "_pivot", None)
    col.objects.link(piv)
    piv.location = origin
    bpy.context.view_layer.update()
    for o in list(col.objects):
        if o is piv or o.parent is not None:
            continue
        mw = o.matrix_world.copy()
        o.parent = piv
        o.matrix_parent_inverse = piv.matrix_world.inverted()
        o.matrix_world = mw
    piv.rotation_euler = (0, 0, math.radians(angle_deg))
    bpy.context.view_layer.update()
    return piv


def rotate_pts(pts, angle_deg):
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(round(x * ca - y * sa, 4), round(x * sa + y * ca, 4), *rest) for x, y, *rest in pts]


# ---------------------------------------------------------------------------
# buildings
# ---------------------------------------------------------------------------

def tiled_roof(name, M, col, length, span, rise, eave_z, overhang=0.45, lift=0.32, tile="tile"):
    """Gable roof along X with concave slopes, upturned eave corners, tile
    channels and courses, a ridge with curled ends, tile-end discs along
    both eaves and bargeboards on the gables."""
    half = length / 2 + overhang
    reach = span / 2 + overhang
    tw = 0.14                       # tile channel width
    k = min(1.0, 2 * half / 4.0)    # ridge ornaments shrink on small roofs
    nu = int(2 * half / tw) * 4
    objs = []

    def slope(side):
        def fn(u, v):
            x = -half + 2 * half * u
            e = abs(x) / half
            z = eave_z + rise * (1 - v) ** 1.45                    # concave slope
            z += lift * v ** 2.5 * e ** 6                          # upturned corners
            z += 0.035 * abs(math.sin(math.pi * x / tw))           # tile channels
            z += 0.025 * ((v * reach / 0.16) % 1.0)                # tile courses
            return (x, side * v * reach, z)
        return fn

    for side in (-1, 1):
        o = grid_surface("%s_slope%d" % (name, side), nu, 36, slope(side), M[tile], col, thickness=0.07)
        if side > 0:
            for p in o.data.polygons:
                p.flip()
        objs.append(o)
    eave = eave_z
    # ridge: a square-ish loft whose ends curl up
    rings = []
    for i in range(25):
        t = i / 24
        x = -half * 0.98 + 1.96 * half * t
        e = abs(x) / half
        rings.append(mc.ring((x, 0, eave_z + rise + 0.06 * k + 0.4 * k * e ** 5), (0.09 + 0.03 * e ** 4) * k, 0.12 * k, shape=3.0))
    rid = mc.loft(name + "_ridge", rings, [M[tile]], seg=10, col=col, front=(0, 0, 1), subsurf=0)
    objs.append(rid)
    for sx in (-1, 1):   # curled ridge-end ornaments
        x = sx * half * 0.98
        o = mc.blob(name + "_curl%d" % sx, M[tile], (x, 0, eave_z + rise + 0.52 * k), (0.1 * k, 0.08 * k, 0.16 * k), col)
        objs.append(o)
    # tile-end discs along the eaves
    n_ends = int(2 * half / tw)
    for side in (-1, 1):
        for i in range(n_ends):
            x = -half + (i + 0.5) * 2 * half / n_ends
            e = abs(x) / half
            z = eave + lift * e ** 6 + 0.03
            o = prim("cyl", "%s_end%d_%d" % (name, side, i), M[tile], loc=(x, side * (reach + 0.01), z),
                     scale=(0.05, 0.05, 0.03), rot=(math.pi / 2, 0, 0), vertices=8)
            link(o, col)
    # bargeboards along the gable edges
    for sx in (-1, 1):
        for side in (-1, 1):
            pts = [slope(side)(0.0 if sx < 0 else 1.0, v / 8) for v in range(9)]
            for k in range(8):
                a, b = Vector(pts[k]), Vector(pts[k + 1])
                a.z -= 0.06
                b.z -= 0.06
                beam("%s_barge%d%d_%d" % (name, sx, side, k), M["timber"], a, b, 0.05, col, sides=4)
    return eave


def lattice_window(name, M, col, cx, y, cz, w, h, axis="x", bars=(4, 3)):
    """Window in a wall facing -Y (axis "x") or -X (axis "y"): paper panel,
    a frame and a grid of thin bars, standing slightly proud of the wall."""
    def bx(nm, mat, u0, u1, d0, d1, z0, z1):
        # d < 0 is outside the wall: -Y for axis "x", +X (or -X if y < 0) for "y"
        if axis == "x":
            return box(nm, mat, cx + u0, cx + u1, y + d0, y + d1, z0, z1, col)
        sx = 1.0 if y > 0 else -1.0
        a, b = y - sx * d0, y - sx * d1
        return box(nm, mat, min(a, b), max(a, b), cx + u0, cx + u1, z0, z1, col)

    bx(name + "_paper", M["paper"], -w / 2, w / 2, -0.01, 0.0, cz - h / 2, cz + h / 2)
    f = 0.05
    bx(name + "_ft", M["timber"], -w / 2 - f, w / 2 + f, -0.05, 0.0, cz + h / 2, cz + h / 2 + f)
    bx(name + "_fb", M["timber"], -w / 2 - f, w / 2 + f, -0.07, 0.0, cz - h / 2 - f, cz - h / 2)
    bx(name + "_fl", M["timber"], -w / 2 - f, -w / 2, -0.05, 0.0, cz - h / 2, cz + h / 2)
    bx(name + "_fr", M["timber"], w / 2, w / 2 + f, -0.05, 0.0, cz - h / 2, cz + h / 2)
    nb_u, nb_v = bars
    for i in range(1, nb_u):
        u = -w / 2 + w * i / nb_u
        bx("%s_bu%d" % (name, i), M["timber"], u - 0.012, u + 0.012, -0.035, -0.01, cz - h / 2, cz + h / 2)
    for j in range(1, nb_v):
        z = cz - h / 2 + h * j / nb_v
        bx("%s_bv%d" % (name, j), M["timber"], -w / 2, w / 2, -0.035, -0.01, z - 0.012, z + 0.012)


def barrel(name, M, col, loc, r=0.2, h=0.45):
    x, y, z = loc
    rings = [mc.ring((x, y, z + h * t), r * (0.86 + 0.14 * math.sin(math.pi * t)), r * (0.86 + 0.14 * math.sin(math.pi * t)))
             for t in (0.0, 0.15, 0.5, 0.85, 1.0)]
    mc.loft(name, rings, [M["plank"]], seg=14, col=col, front=(0, -1, 0), subsurf=0)
    for t in (0.18, 0.82):
        rr = r * (0.87 + 0.14 * math.sin(math.pi * t)) + 0.006
        o = prim("torus", name + "_hoop%.2f" % t, M["iron"], loc=(x, y, z + h * t),
                 major_radius=rr, minor_radius=0.012, major_segments=20, minor_segments=4)
        link(o, col)


def firewood(name, M, col, x, y0, y1, depth=0.3, height=0.45):
    """Split logs stacked against a wall at x (logs point along X), from
    y0 to y1."""
    rnd = random.Random(name)
    sx = 1.0 if x > 0 else -1.0
    n_rows = int(height / 0.085)
    for j in range(n_rows):
        n = int((y1 - y0) / 0.09)
        for i in range(n):
            y = y0 + (i + 0.5 + (j % 2) * 0.5) * (y1 - y0) / (n + 0.5)
            r = 0.04 + rnd.random() * 0.012
            o = prim("cyl", "%s_%d_%d" % (name, j, i), M["bark"], loc=(x + sx * depth / 2, y, 0.05 + j * 0.08),
                     scale=(r, r, depth / 2 * (0.9 + 0.2 * rnd.random())), rot=(0, math.pi / 2, rnd.uniform(-0.1, 0.1)),
                     vertices=7)
            link(o, col)


def house(col_name, M, kind="house", angle=45.0, w=3.2, d=2.2):
    """A village building centred on the origin, long side along X before
    turning by angle. kind "house": a home with door, windows, lanterns,
    firewood and a water jar; "shop": brown tiles, an open counter front
    with a cloth awning, a plain hanging banner and barrels.
    Returns (footprint, markers) in world units (after turning)."""
    col = collection(col_name)
    rnd = random.Random(col_name)
    plinth = 0.28
    wall_h = 1.75
    x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
    wall = M["plaster"] if kind == "house" else M["plaster2"]
    post = M["timber"] if kind == "house" else M["timber_red"]

    # stone plinth (individual blocks along the front for a rough edge)
    box(col_name + "_plinth", M["stone"], x0 - 0.1, x1 + 0.1, y0 - 0.1, y1 + 0.1, 0.0, plinth, col, bevel=0.03)
    # walls
    box(col_name + "_walls", wall, x0, x1, y0, y1, plinth, plinth + wall_h, col)
    # timber frame: posts at corners and bays, sill and head beams
    bays = [x0, x0 + w / 3, x1 - w / 3, x1]
    for x in bays:
        for y in (y0, y1):
            box("%s_post%.2f_%.1f" % (col_name, x, y), post, x - 0.08, x + 0.08, y - 0.08, y + 0.08,
                plinth, plinth + wall_h + 0.05, col)
    for y in (y0, y1):
        box("%s_head%.1f" % (col_name, y), post, x0 - 0.1, x1 + 0.1, y - 0.06, y + 0.06,
            plinth + wall_h - 0.12, plinth + wall_h + 0.02, col)
        box("%s_sill%.1f" % (col_name, y), post, x0, x1, y - 0.05, y + 0.05, plinth, plinth + 0.1, col)
        box("%s_rail%.1f" % (col_name, y), post, x0, x1, y - 0.045, y + 0.045,
            plinth + 0.62, plinth + 0.7, col)
    for x in (x0, x1):
        box("%s_headx%.1f" % (col_name, x), post, x - 0.06, x + 0.06, y0 - 0.1, y1 + 0.1,
            plinth + wall_h - 0.12, plinth + wall_h + 0.02, col)
        box("%s_railx%.1f" % (col_name, x), post, x - 0.045, x + 0.045, y0, y1, plinth + 0.62, plinth + 0.7, col)
    # gable walls up to the roof (triangles above the head beams)
    span_rise = 1.05
    for sx, x in ((-1, x0), (1, x1)):
        zb = plinth + wall_h
        verts = [(x, y0, zb), (x, y1, zb), (x, 0, zb + span_rise)]
        o = mesh_obj("%s_gable%d" % (col_name, sx), verts, [(0, 1, 2) if sx > 0 else (2, 1, 0)], wall, col)
        s = o.modifiers.new("solid", "SOLIDIFY")
        s.thickness = 0.1
        beam("%s_kingpost%d" % (col_name, sx), post, (x + sx * 0.03, 0, zb), (x + sx * 0.03, 0, zb + span_rise), 0.06, col, sides=4)
    # roof
    tile = "tile" if kind == "house" else "tile_brown"
    eave = tiled_roof(col_name + "_roof", M, col, w, d, span_rise + 0.25, plinth + wall_h - 0.05, tile=tile)

    markers = {}
    front = y0
    if kind == "house":
        # double plank door with a frame and a stone step
        box(col_name + "_door", M["plank"], -0.42, 0.42, front - 0.02, front + 0.04, plinth, plinth + 1.3, col)
        box(col_name + "_doorgap", M["iron"], -0.012, 0.012, front - 0.03, front, plinth, plinth + 1.3, col)
        for xx in (-0.5, 0.5):
            box("%s_jamb%.1f" % (col_name, xx), post, xx - 0.07, xx + 0.07, front - 0.08, front + 0.06, plinth, plinth + 1.42, col)
        box(col_name + "_lintel", post, -0.6, 0.6, front - 0.08, front + 0.06, plinth + 1.3, plinth + 1.44, col)
        for xx in (-0.25, 0.25):
            o = prim("torus", "%s_ring%.2f" % (col_name, xx), M["iron"], loc=(xx * 0.4, front - 0.04, plinth + 0.75),
                     rot=(math.pi / 2, 0, 0), major_radius=0.05, minor_radius=0.01, major_segments=12, minor_segments=4)
            link(o, col)
        box(col_name + "_step", M["stone"], -0.6, 0.6, y0 - 0.45, y0 - 0.1, 0.0, 0.14, col, bevel=0.02)
        lattice_window(col_name + "_winL", M, col, x0 + w / 6 - 0.03, front, plinth + 1.05, 0.62, 0.55)
        lattice_window(col_name + "_winR", M, col, x1 - w / 6 + 0.03, front, plinth + 1.05, 0.62, 0.55)
        # gable walls: a window on each, firewood on -X, a straw bale on +X
        # (which one faces the camera depends on the turn)
        for gx in (x0, x1):
            lattice_window("%s_winS%d" % (col_name, gx > 0), M, col, 0.25, gx, plinth + 1.05, 0.62, 0.5, axis="y")
        firewood(col_name + "_wood", M, col, x0 - 0.12, -0.85, 0.15, depth=0.32, height=0.55)
        box(col_name + "_bale", M["straw"], x1 + 0.12, x1 + 0.55, -0.9, -0.2, 0.0, 0.42, col, bevel=0.06)
        # water jar by the door
        jx, jy = 0.95, y0 - 0.3
        rings = [mc.ring((jx, jy, z), r, r) for z, r in ((0.0, 0.13), (0.15, 0.22), (0.38, 0.2), (0.48, 0.13), (0.5, 0.15))]
        mc.loft(col_name + "_jar", rings, [M["clay"]], seg=14, col=col, cap_end=False, subsurf=0)
        # lanterns under the eave on both sides of the door
        for i, xx in enumerate((-0.78, 0.78)):
            z = plinth + 1.55
            beam("%s_lcord%d" % (col_name, i), M["iron"], (xx, y0 - 0.32, z + 0.2), (xx, y0 - 0.32, eave - 0.05), 0.008, col, sides=4)
            o = mc.blob("%s_lantern%d" % (col_name, i), M["lantern"], (xx, y0 - 0.32, z), (0.11, 0.11, 0.14), col)
            beam("%s_lcap%d" % (col_name, i), M["timber"], (xx, y0 - 0.32, z + 0.12), (xx, y0 - 0.32, z + 0.17), 0.06, col)
            markers["lantern%d" % i] = (xx, y0 - 0.32, z)
    else:
        # open shop front: counter, shutters stacked, awning, banner, barrels
        box(col_name + "_counter", M["plank"], x0 + 0.35, x1 - 0.35, y0 - 0.25, y0 + 0.05, plinth, plinth + 0.75, col, bevel=0.02)
        box(col_name + "_dark", M["iron"], x0 + 0.3, x1 - 0.3, y0 + 0.01, y0 + 0.03, plinth + 0.75, plinth + 1.5, col)
        for i in range(5):
            xx = x0 + 0.5 + i * 0.12
            box("%s_shutter%d" % (col_name, i), M["plank"], xx, xx + 0.1, y0 - 0.06, y0 - 0.02, plinth + 0.75, plinth + 1.55, col)
        # goods on the counter: jars and cloth bolts
        for i, xx in enumerate((-0.6, -0.3, 0.1, 0.45)):
            rr = 0.07 + 0.02 * (i % 2)
            rings = [mc.ring((xx, y0 - 0.1, plinth + 0.75 + z), r, r) for z, r in ((0, rr * 0.7), (rr, rr * 1.1), (rr * 2.2, rr * 0.6))]
            mc.loft("%s_good%d" % (col_name, i), rings, [M["clay"] if i % 2 else M["cloth_red"]], seg=10, col=col, subsurf=0)
        # awning: sagging cloth on two poles
        ay = y0 - 0.85
        for xx in (x0 + 0.35, x1 - 0.35):
            beam("%s_apole%.1f" % (col_name, xx), M["timber"], (xx, ay, 0.0), (xx, ay, plinth + 1.45), 0.04, col)

        def awn(u, v):
            x = x0 + 0.25 + (w - 0.5) * u
            y = y0 + (ay - y0) * v
            z = plinth + 1.75 - 0.3 * v - 0.08 * math.sin(math.pi * v) - 0.03 * math.sin(u * math.pi * 10)
            return (x, y, z)
        grid_surface(col_name + "_awning", 40, 8, awn, M["cloth"], col, thickness=0.02)
        # tall banner pole with a plain cloth banner (no lettering)
        bx_ = x1 + 0.45
        beam(col_name + "_bpole", M["timber"], (bx_, y0 - 0.3, 0), (bx_, y0 - 0.3, 3.0), 0.045, col)
        beam(col_name + "_barm", M["timber"], (bx_, y0 - 0.3, 2.9), (bx_ + 0.0, y0 - 0.85, 2.9), 0.03, col)

        def ban(u, v):
            return (bx_ + 0.03 * math.sin(v * 6), y0 - 0.33 - 0.5 * u, 2.88 - 1.1 * v + 0.04 * math.sin(u * 5 + v * 3))
        grid_surface(col_name + "_banner", 6, 12, ban, M["cloth_red"], col, thickness=0.015)
        for i, (bxx, byy) in enumerate(((x1 - 0.1, y0 - 0.4), (x1 + 0.15, y0 - 0.05), (x0 + 0.05, y0 - 0.45))):
            barrel("%s_barrel%d" % (col_name, i), M, col, (bxx, byy, 0.0), r=0.19 + 0.02 * (i % 2))
        for gx in (x0, x1):
            lattice_window("%s_winS%d" % (col_name, gx > 0), M, col, 0.0, gx, plinth + 1.05, 0.7, 0.5, axis="y")
        o = mc.blob(col_name + "_lantern0", M["lantern"], (bx_, y0 - 0.85, 2.6), (0.1, 0.1, 0.13), col)
        beam(col_name + "_lcord0", M["iron"], (bx_, y0 - 0.85, 2.72), (bx_, y0 - 0.85, 2.9), 0.008, col, sides=4)
        markers["lantern0"] = (bx_, y0 - 0.85, 2.6)
    # moss/grass tufts at the plinth corners break the hard ground line
    for i in range(10):
        sx, sy = rnd.choice((x0 - 0.12, x1 + 0.12)), rnd.uniform(y0, y1)
        if i % 2:
            sx, sy = rnd.uniform(x0, x1), y1 + 0.12
        mc.blob("%s_tuft%d" % (col_name, i), M["straw"], (sx, sy, 0.02),
                (0.12, 0.08, 0.06), col)
    for o in col.objects:
        mc._finish(o)
    turn(col, angle)
    fp = rotate_pts([(x0 - 0.1, y0 - 0.1), (x1 + 0.1, y0 - 0.1), (x1 + 0.1, y1 + 0.1), (x0 - 0.1, y1 + 0.1)], angle)
    mk = {k: rotate_pts([v], angle)[0] for k, v in markers.items()}
    return [list(p) for p in fp], {k: list(v) for k, v in mk.items()}


def well(col_name, M):
    """Stone well: a ring of rough blocks, a timber frame with a windlass,
    a small tiled roof and a bucket on the rim."""
    col = collection(col_name)
    rnd = random.Random(col_name)
    n = 14
    for layer in range(3):
        for i in range(n):
            a0 = (i + 0.5 * (layer % 2)) * math.tau / n
            r = 0.42
            o = prim("cube", "%s_blk%d_%d" % (col_name, layer, i), M["stone"],
                     loc=(r * math.cos(a0), r * math.sin(a0), 0.1 + layer * 0.19),
                     scale=(0.09, 0.1 + rnd.uniform(0, 0.02), 0.09), rot=(0, 0, a0), bevel=0.025)
            link(o, col)
    water = material(col_name + "_water", (0.02, 0.05, 0.07), metallic=0.2, rough=0.1, grit=0.1)
    o = prim("cyl", col_name + "_water", water, loc=(0, 0, 0.35), scale=(0.34, 0.34, 0.01), vertices=16)
    link(o, col)
    for x in (-0.5, 0.5):
        beam("%s_post%.1f" % (col_name, x), M["timber"], (x, 0, 0), (x, 0, 1.25), 0.05, col, sides=6)
    beam(col_name + "_axle", M["timber"], (-0.5, 0, 0.95), (0.5, 0, 0.95), 0.045, col, sides=8)
    beam(col_name + "_rope", M["straw"], (0.05, 0, 0.93), (0.05, 0, 0.55), 0.01, col, sides=4)
    beam(col_name + "_crank", M["iron"], (0.55, 0, 0.95), (0.55, -0.15, 0.85), 0.012, col, sides=4)
    tiled_roof(col_name + "_roof", M, col, 1.0, 0.8, 0.35, 1.25, overhang=0.18, lift=0.1)
    rings = [mc.ring((0.3, -0.33, 0.48 + z), r, r) for z, r in ((0.0, 0.08), (0.14, 0.1))]
    mc.loft(col_name + "_bucket", rings, [M["plank"]], seg=10, col=col, cap_end=False, subsurf=0)
    for o in col.objects:
        mc._finish(o)
    return col


def lamp(col_name, M):
    """Lamp post: a squared post with a bracket and a hanging paper lantern
    (at x = 0.24, z = 1.5)."""
    col = collection(col_name)
    box(col_name + "_post", M["timber"], -0.05, 0.05, -0.05, 0.05, 0.0, 1.85, col, bevel=0.01)
    box(col_name + "_base", M["stone"], -0.12, 0.12, -0.12, 0.12, 0.0, 0.12, col, bevel=0.02)
    beam(col_name + "_arm", M["timber"], (0, 0, 1.78), (0.3, 0, 1.78), 0.025, col, sides=4)
    beam(col_name + "_brace", M["timber"], (0, 0, 1.55), (0.18, 0, 1.77), 0.015, col, sides=4)
    beam(col_name + "_cord", M["iron"], (0.24, 0, 1.78), (0.24, 0, 1.62), 0.006, col, sides=4)
    paper = material(col_name + "_paper", (1.0, 0.85, 0.55), grit=0.05, emission=(1.0, 0.75, 0.4, 4.0))
    mc.blob(col_name + "_lantern", paper, (0.24, 0, 1.5), (0.07, 0.07, 0.1), col)
    for z in (1.6, 1.4):
        o = prim("cyl", "%s_cap%.1f" % (col_name, z), M["timber"], loc=(0.24, 0, z), scale=(0.05, 0.05, 0.012), vertices=10)
        link(o, col)
    return col


# ---------------------------------------------------------------------------
# trees
# ---------------------------------------------------------------------------

def leaf_cards(name, mat, center, radii, n, size, col, seed=0, up=0.3, droop=0.0, shell=0.55):
    """n alpha leaf cards scattered in an ellipsoid (denser near its skin),
    facing outwards + up with random roll. One mesh, face attribute "rand"."""
    rnd = random.Random(seed)
    c = Vector(center)
    verts, faces, uvs, rands, cns = [], [], [], [], []
    for i in range(n):
        while True:
            p = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
            if p.length <= 1.0:
                break
        r = shell + (1 - shell) * rnd.random()
        p = p.normalized() * r if p.length > 1e-3 else p
        pos = c + Vector((p.x * radii[0], p.y * radii[1], p.z * radii[2]))
        nrm = (p.normalized() + Vector((0, 0, up)) + Vector((rnd.gauss(0, 0.5), rnd.gauss(0, 0.5), rnd.gauss(0, 0.5)))).normalized()
        t = nrm.cross(Vector((0, 0, 1)))
        if t.length < 1e-3:
            t = Vector((1, 0, 0))
        t.normalize()
        b = nrm.cross(t)
        roll = rnd.uniform(0, math.tau)
        t, b = t * math.cos(roll) + b * math.sin(roll), b * math.cos(roll) - t * math.sin(roll)
        s = size * rnd.uniform(0.75, 1.25)
        k = len(verts)
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
            q = pos + t * (u - 0.5) * s + b * (v - 0.5) * s
            q.z -= droop * (u - 0.5) ** 2 * s
            verts.append(q)
            uvs.append((u, v))
        faces.append((k, k + 1, k + 2, k + 3))
        rands.append(rnd.random())
        cn = Vector((p.x / radii[0] ** 0.0, p.y, p.z + up * 0.5))
        cns.append(cn.normalized() if cn.length > 1e-3 else Vector((0, 0, 1)))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for li, lp in enumerate(me.loops):
        uvl.data[li].uv = uvs[lp.vertex_index]
    at = me.attributes.new("rand", "FLOAT", "FACE")
    for i, r in enumerate(rands):
        at.data[i].value = r
    an = me.attributes.new("cn", "FLOAT_VECTOR", "FACE")
    for i, v in enumerate(cns):
        an.data[i].vector = v
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def core(name, mat, center, radii, col, seed=0, strength=0.35):
    """Lumpy opaque mass inside a leaf clump."""
    o = prim("ico", name, mat, loc=center, scale=radii, subdivisions=3)
    tex = bpy.data.textures.new(name + "_t", "CLOUDS")
    tex.noise_scale = 0.3
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture = tex
    d.strength = strength
    d.texture_coords = "GLOBAL"
    for p in o.data.polygons:
        p.use_smooth = True
    link(o, col)
    return o


def limb(name, mat, pts, r0, r1, col, seg=8):
    """Tapered, smooth branch through points."""
    n = len(pts)
    rings = [mc.ring(p, r0 + (r1 - r0) * i / (n - 1), r0 + (r1 - r0) * i / (n - 1)) for i, p in enumerate(pts)]
    o = mc.loft(name, rings, [mat], seg=seg, col=col, front=(0, -1, 0), subsurf=1)
    mc._finish(o)
    return o


def broadleaf(col_name, M, seed=1, height=4.0, spread=1.7, leaf="leaf"):
    """Deciduous village tree: flared, leaning trunk, 4-6 limbs, a crown of
    leaf-card clumps at the limb ends, gaps where the sky shows through."""
    col = collection(col_name)
    rnd = random.Random(seed)
    lean = Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.15, 0.15), 0))
    trunk = [Vector((0, 0, 0)) + lean * (z / 1.6) ** 1.5 + Vector((0, 0, z)) for z in (0.0, 0.15, 0.5, 1.0, 1.5, 1.8)]
    rings = [mc.ring(p, r, r * 0.9) for p, r in zip(trunk, (0.3, 0.2, 0.16, 0.14, 0.12, 0.1))]
    mc._finish(mc.loft(col_name + "_trunk", rings, [M["bark"]], seg=12, col=col, front=(0, -1, 0)))
    # roots
    for i in range(4):
        a = i * math.tau / 4 + rnd.uniform(-0.4, 0.4)
        d = Vector((math.cos(a), math.sin(a), 0))
        limb("%s_root%d" % (col_name, i), M["bark"], [Vector((0, 0, 0.3)) + d * 0.08, d * 0.28 + Vector((0, 0, 0.06)), d * 0.42 + Vector((0, 0, -0.04))],
             0.1, 0.05, col)
    clumps = []
    n_limbs = rnd.randint(4, 6)
    for i in range(n_limbs):
        a = i * math.tau / n_limbs + rnd.uniform(-0.4, 0.4)
        d = Vector((math.cos(a), math.sin(a), 0))
        z0 = rnd.uniform(1.2, 1.75)
        base = trunk[0].lerp(trunk[-1], z0 / 1.8)
        r = spread * rnd.uniform(0.55, 0.95)
        zt = height - rnd.uniform(0.3, 1.1)
        mid = base + d * r * 0.45 + Vector((0, 0, (zt - z0) * 0.55))
        end = base + d * r + Vector((0, 0, zt - z0))
        limb("%s_limb%d" % (col_name, i), M["bark"], [base, mid, end], 0.07, 0.025, col)
        clumps.append((end, rnd.uniform(0.55, 0.8)))
        # a twig off each limb
        tw = mid + (d.cross(Vector((0, 0, 1))) * rnd.choice((-1, 1)) * 0.45) + Vector((0, 0, 0.35))
        limb("%s_twig%d" % (col_name, i), M["bark"], [mid, mid.lerp(tw, 0.5), tw], 0.035, 0.012, col)
        clumps.append((tw, rnd.uniform(0.4, 0.55)))
    clumps.append((trunk[-1] + Vector((0, 0, height - 1.8)), 0.75))
    for i, (p, r) in enumerate(clumps):
        n = int(120 * (r / 0.7) ** 2)
        leaf_cards("%s_leaves%d" % (col_name, i), M[leaf], p, (r * 1.1, r * 1.1, r * 0.8), n, 0.42, col,
                   seed=seed * 100 + i, up=0.4, shell=0.7)
        core("%s_core%d" % (col_name, i), M["core" if leaf == "leaf" else "core2"], p,
             (r * 0.65, r * 0.65, r * 0.5), col, seed=i, strength=r * 0.45)
    return col


def pine(col_name, M, seed=3, height=4.6):
    """Conifer: straight trunk, tiers of drooping branches carrying flat
    needle-card sprays, narrowing to the top."""
    col = collection(col_name)
    rnd = random.Random(seed)
    trunk = [Vector((rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), z)) for z in (0, 0.2, 1.2, 2.4, 3.6, height)]
    rings = [mc.ring(p, r, r) for p, r in zip(trunk, (0.24, 0.16, 0.13, 0.1, 0.06, 0.02))]
    mc._finish(mc.loft(col_name + "_trunk", rings, [M["pine_bark"]], seg=10, col=col, front=(0, -1, 0)))
    tiers = 7
    k = 0
    for t in range(tiers):
        f = t / (tiers - 1)
        z = 1.1 + (height - 1.4) * f
        reach = 1.25 * (1 - f) ** 0.9 + 0.25
        n = max(3, int(7 * (1 - f)) + 2)
        for i in range(n):
            a = i * math.tau / n + rnd.uniform(-0.3, 0.3) + t
            d = Vector((math.cos(a), math.sin(a), 0))
            base = Vector((0, 0, z))
            end = base + d * reach + Vector((0, 0, -0.25 * reach))
            limb("%s_br%d" % (col_name, k), M["pine_bark"], [base, base.lerp(end, 0.5) + Vector((0, 0, 0.05)), end], 0.035, 0.012, col, seg=6)
            core("%s_bcore%d" % (col_name, k), M["pine_core"], base.lerp(end, 0.6) + Vector((0, 0, 0.02)),
                 (0.28 * reach + 0.06, 0.28 * reach + 0.06, 0.08), col, strength=0.14)
            for j, s in enumerate((0.45, 0.85)):
                p = base.lerp(end, s)
                leaf_cards("%s_spray%d_%d" % (col_name, k, j), M["needle"], p + Vector((0, 0, 0.05)),
                           (0.42 * reach + 0.1, 0.42 * reach + 0.1, 0.16), int(80 * reach + 16), 0.26, col,
                           seed=seed * 1000 + k * 7 + j, up=2.0, droop=0.6, shell=0.2)
            k += 1
    leaf_cards(col_name + "_top", M["needle"], (0, 0, height - 0.1), (0.2, 0.2, 0.35), 18, 0.35, col, seed=seed, up=0.5)
    return col


if __name__ == "__main__":
    import sys
    print("mir_scenery imported OK", sys.argv[:1])
