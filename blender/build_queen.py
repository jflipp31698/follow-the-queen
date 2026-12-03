import bpy
import bmesh
import math
import os
from mathutils import Vector, Euler, Matrix


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_smooth(obj):
    if obj.type == "MESH" and obj.data:
        for p in obj.data.polygons:
            p.use_smooth = True


def link_obj(obj, collection=None):
    col = collection or bpy.context.scene.collection
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def set_bsdf_input(bsdf, name, value):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def assign_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def make_pbr_material(
    name,
    base_color=(0.8, 0.8, 0.8, 1.0),
    metallic=0.0,
    roughness=0.5,
    specular=0.5,
    coat=0.0,
    coat_roughness=0.1,
):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Base Color", base_color)
    set_bsdf_input(bsdf, "Metallic", metallic)
    set_bsdf_input(bsdf, "Roughness", roughness)
    set_bsdf_input(bsdf, "Specular IOR Level", specular)
    set_bsdf_input(bsdf, "Coat Weight", coat)
    set_bsdf_input(bsdf, "Coat Roughness", coat_roughness)
    return mat


def create_uv_sphere(name, radius=1.0, location=(0, 0, 0), scale=(1, 1, 1), segments=20, rings=12, mat=None):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.scale = scale
    link_obj(obj)
    set_smooth(obj)
    if mat:
        assign_material(obj, mat)
    return obj


def create_ribbon_mesh(
    name,
    points_spec,
    n_profile=10,
    flatness=0.45,
    mat=None,
    cyclic=False,
    cap_ends=True,
):
    """
    Create a clean low/mid-poly sculpted ribbon/strand mesh along 3D control points
    with an elliptical/crescent cross-section (flatness < 1 makes sculpted hair ribbons
    and flat-rolled collars instead of round tubes).
    points_spec: list of (x, y, z, width_radius, twist_deg)
    """
    # Catmull-Rom smooth interpolation along points_spec
    pts = [Vector((p[0], p[1], p[2])) for p in points_spec]
    rads = [p[3] for p in points_spec]
    twists = [math.radians(p[4]) if len(p) > 4 else 0.0 for p in points_spec]

    def sample_catmull(subdiv=3):
        out_p, out_r, out_t = [], [], []
        n = len(pts)
        segs = n if cyclic else n - 1
        for i in range(segs):
            p0 = pts[(i - 1) % n] if cyclic else pts[max(0, i - 1)]
            p1 = pts[i % n]
            p2 = pts[(i + 1) % n]
            p3 = pts[(i + 2) % n] if cyclic else pts[min(n - 1, i + 2)]

            r1, r2 = rads[i % n], rads[(i + 1) % n]
            t1, t2 = twists[i % n], twists[(i + 1) % n]

            steps = subdiv if (i < segs - 1 or cyclic) else subdiv + 1
            for s in range(steps):
                u = s / subdiv
                u2 = u * u
                u3 = u2 * u
                p = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * u
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
                )
                r = r1 * (1.0 - u) + r2 * u
                tw = t1 * (1.0 - u) + t2 * u
                out_p.append(p)
                out_r.append(r)
                out_t.append(tw)
        return out_p, out_r, out_t

    s_pts, s_rads, s_twists = sample_catmull(subdiv=2)
    m = len(s_pts)

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rings = []
    prev_normal = None
    for i in range(m):
        p = s_pts[i]
        if cyclic:
            tan = (s_pts[(i + 1) % m] - s_pts[(i - 1) % m]).normalized()
        elif i == 0:
            tan = (s_pts[1] - s_pts[0]).normalized()
        elif i == m - 1:
            tan = (s_pts[-1] - s_pts[-2]).normalized()
        else:
            tan = (s_pts[i + 1] - s_pts[i - 1]).normalized()

        # Radial outward vector from Z-axis (keeps ribbon flat against head/shoulders!)
        radial = Vector((p.x, p.y, 0.0))
        if radial.length < 1e-4:
            radial = Vector((0.0, -1.0, 0.0))
        else:
            radial.normalize()

        # Orthogonalize normal against tangent
        nrm = radial - tan * radial.dot(tan)
        if nrm.length < 1e-4:
            nrm = prev_normal if prev_normal else Vector((1.0, 0.0, 0.0))
        else:
            nrm.normalize()
        if prev_normal is not None and nrm.dot(prev_normal) < 0:
            nrm = -nrm
        prev_normal = nrm
        binrm = tan.cross(nrm).normalized()

        # Apply twist around tangent
        tw = s_twists[i]
        if abs(tw) > 1e-5:
            ct, st = math.cos(tw), math.sin(tw)
            nrm_t = nrm * ct + binrm * st
            binrm = (-nrm * st + binrm * ct).normalized()
            nrm = nrm_t.normalized()

        r = s_rads[i]
        ring = []
        for j in range(n_profile):
            ang = 2.0 * math.pi * j / n_profile
            # Subtle ridge crest on outer face (ang=0) for sculpted hair/cloth feel
            ca = math.cos(ang)
            sa = math.sin(ang)
            local_n = ca * r * flatness
            local_b = sa * r
            v = bm.verts.new(p + nrm * local_n + binrm * local_b)
            ring.append(v)
        rings.append(ring)

    n_rings = len(rings)
    seg_count = n_rings if cyclic else n_rings - 1
    for i in range(seg_count):
        ni = (i + 1) % n_rings
        v0 = i / max(1, seg_count)
        v1 = (i + 1) / max(1, seg_count)
        for j in range(n_profile):
            nj = (j + 1) % n_profile
            u0 = j / n_profile
            u1 = (j + 1) / n_profile
            f = bm.faces.new((rings[i][j], rings[i][nj], rings[ni][nj], rings[ni][j]))
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    if cap_ends and not cyclic:
        f_start = bm.faces.new(list(reversed(rings[0])))
        for lp in f_start.loops:
            lp[uv_layer].uv = (0.5, 0.0)
        f_end = bm.faces.new(rings[-1])
        for lp in f_end.loops:
            lp[uv_layer].uv = (0.5, 1.0)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj)
    set_smooth(obj)
    if mat:
        assign_material(obj, mat)
    return obj


# ---------------------------------------------------------------------------
# Procedural Source Materials (Used for Baking to PBR Textures)
# ---------------------------------------------------------------------------
def make_procedural_skin_material():
    """
    Warm porcelain skin with procedural cheek blush, soft eye-socket/neck shading,
    and crisp crimson lips painted via 3D object coordinates so baking captures
    all facial color cleanly into the UV albedo map!
    """
    mat = bpy.data.materials.new("SkinSource")
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Roughness", 0.44)
    set_bsdf_input(bsdf, "Specular IOR Level", 0.36)

    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Helper to build 3D elliptical Gaussian mask in shader nodes
    def add_gaussian_mask(cx, cy, cz, sx, sy, sz):
        # dx^2/sx^2 + dy^2/sy^2 + dz^2/sz^2
        terms = []
        for out_sock, c, s in (
            (sep.outputs["X"], cx, sx),
            (sep.outputs["Y"], cy, sy),
            (sep.outputs["Z"], cz, sz),
        ):
            sub = nodes.new("ShaderNodeMath")
            sub.operation = "SUBTRACT"
            sub.inputs[1].default_value = c
            links.new(out_sock, sub.inputs[0])

            div = nodes.new("ShaderNodeMath")
            div.operation = "DIVIDE"
            div.inputs[1].default_value = s
            links.new(sub.outputs["Value"], div.inputs[0])

            sq = nodes.new("ShaderNodeMath")
            sq.operation = "MULTIPLY"
            links.new(div.outputs["Value"], sq.inputs[0])
            links.new(div.outputs["Value"], sq.inputs[1])
            terms.append(sq.outputs["Value"])

        add1 = nodes.new("ShaderNodeMath")
        add1.operation = "ADD"
        links.new(terms[0], add1.inputs[0])
        links.new(terms[1], add1.inputs[1])

        add2 = nodes.new("ShaderNodeMath")
        add2.operation = "ADD"
        links.new(add1.outputs["Value"], add2.inputs[0])
        links.new(terms[2], add2.inputs[1])

        neg = nodes.new("ShaderNodeMath")
        neg.operation = "MULTIPLY"
        neg.inputs[1].default_value = -1.0
        links.new(add2.outputs["Value"], neg.inputs[0])

        exp_n = nodes.new("ShaderNodeMath")
        exp_n.operation = "EXPONENT"
        links.new(neg.outputs["Value"], exp_n.inputs[0])
        return exp_n.outputs["Value"]

    def mix_color(fac_sock, col_a, col_b, strength=1.0):
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.use_clamp = True
        mul.inputs[1].default_value = strength
        links.new(fac_sock, mul.inputs[0])

        m = nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        links.new(mul.outputs["Value"], m.inputs["Factor"])
        if isinstance(col_a, tuple):
            m.inputs["A"].default_value = col_a
        else:
            links.new(col_a, m.inputs["A"])
        if isinstance(col_b, tuple):
            m.inputs["B"].default_value = col_b
        else:
            links.new(col_b, m.inputs["B"])
        return m.outputs["Result"]

    base_skin = (0.91, 0.70, 0.58, 1.0)
    blush_col = (0.84, 0.36, 0.34, 1.0)
    shadow_col = (0.72, 0.48, 0.38, 1.0)

    # Left & Right rosy cheeks
    cheek_l = add_gaussian_mask(-0.105, -0.205, 1.245, 0.055, 0.065, 0.048)
    cheek_r = add_gaussian_mask(0.105, -0.205, 1.245, 0.055, 0.065, 0.048)
    cheeks = nodes.new("ShaderNodeMath")
    cheeks.operation = "MAXIMUM"
    links.new(cheek_l, cheeks.inputs[0])
    links.new(cheek_r, cheeks.inputs[1])

    col = mix_color(cheeks.outputs["Value"], base_skin, blush_col, strength=0.45)

    # Soft under-chin / upper-neck warm occlusion shading
    neck_sh = add_gaussian_mask(0.0, -0.05, 1.045, 0.14, 0.14, 0.065)
    col = mix_color(neck_sh, col, shadow_col, strength=0.28)

    # Soft eyelid / eye-socket warm contour shading
    eye_sh_l = add_gaussian_mask(-0.082, -0.220, 1.320, 0.048, 0.050, 0.032)
    eye_sh_r = add_gaussian_mask(0.082, -0.220, 1.320, 0.048, 0.050, 0.032)
    eye_sh = nodes.new("ShaderNodeMath")
    eye_sh.operation = "MAXIMUM"
    links.new(eye_sh_l, eye_sh.inputs[0])
    links.new(eye_sh_r, eye_sh.inputs[1])
    col = mix_color(eye_sh.outputs["Value"], col, (0.72, 0.48, 0.44, 1.0), strength=0.22)

    # Nose tip warm blush
    nose_blush = add_gaussian_mask(0.0, -0.270, 1.255, 0.024, 0.025, 0.022)
    col = mix_color(nose_blush, col, blush_col, strength=0.16)

    links.new(col, bsdf.inputs["Base Color"])

    # Subtle micro-skin bump
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 90.0
    noise.inputs["Detail"].default_value = 4.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.02
    bump.inputs["Distance"].default_value = 0.002
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_procedural_ermine_material():
    """Creamy white ermine fur with crisp warm golden-brown teardrop flecks."""
    mat = bpy.data.materials.new("ErmineSource")
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Roughness", 0.85)
    set_bsdf_input(bsdf, "Specular IOR Level", 0.22)

    tc = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.2, 1.2, 0.58)  # elongated teardrop spots
    links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 17.5
    vor.inputs["Randomness"].default_value = 0.72
    links.new(mapping.outputs["Vector"], vor.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.13
    ramp.color_ramp.elements[0].color = (0.36, 0.17, 0.03, 1.0)  # warm golden-brown ermine spot
    ramp.color_ramp.elements[1].position = 0.19
    ramp.color_ramp.elements[1].color = (0.96, 0.92, 0.84, 1.0)  # creamy white fur
    links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Soft fur normal texture
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 120.0
    noise.inputs["Detail"].default_value = 6.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.005
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_procedural_hair_material():
    """Deep rich auburn / mahogany hair with longitudinal flowing strand grain."""
    mat = bpy.data.materials.new("HairSource")
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Roughness", 0.44)
    set_bsdf_input(bsdf, "Specular IOR Level", 0.48)

    tc = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (18.0, 2.5, 1.0)  # along UV strand flow
    links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.55
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.09, 0.014, 0.014, 1.0)  # deep mahogany
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.25, 0.045, 0.032, 1.0)  # rich auburn highlight
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.004
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_procedural_burgundy_material():
    """Deep royal burgundy velvet with subtle weave normal and fold richness."""
    mat = bpy.data.materials.new("BurgundySource")
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, "Roughness", 0.68)
    set_bsdf_input(bsdf, "Specular IOR Level", 0.26)

    tc = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 110.0
    noise.inputs["Detail"].default_value = 5.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.095, 0.010, 0.020, 1.0)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.145, 0.018, 0.032, 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.003
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_materials():
    return {
        "skin": make_procedural_skin_material(),
        "ermine": make_procedural_ermine_material(),
        "hair": make_procedural_hair_material(),
        "burgundy": make_procedural_burgundy_material(),
        "eyebrow": make_pbr_material("Eyebrow", base_color=(0.07, 0.015, 0.015, 1.0), roughness=0.52),
        "sclera": make_pbr_material("Sclera", base_color=(0.98, 0.97, 0.96, 1.0), roughness=0.08, coat=0.7),
        "iris": make_pbr_material("Iris", base_color=(0.15, 0.04, 0.12, 1.0), roughness=0.08, coat=0.85),
        "pupil": make_pbr_material("Pupil", base_color=(0.01, 0.008, 0.01, 1.0), roughness=0.04, coat=0.95),
        "eyelash": make_pbr_material("Eyelash", base_color=(0.02, 0.01, 0.012, 1.0), roughness=0.35),
        "lips": make_pbr_material("Lips", base_color=(0.46, 0.012, 0.018, 1.0), roughness=0.22, coat=0.45),
        "gold": make_pbr_material("Gold", base_color=(0.92, 0.66, 0.14, 1.0), metallic=0.94, roughness=0.20),
        "gold_dark": make_pbr_material("GoldDark", base_color=(0.72, 0.46, 0.08, 1.0), metallic=0.90, roughness=0.26),
        "pearl": make_pbr_material("Pearl", base_color=(0.98, 0.96, 0.94, 1.0), metallic=0.08, roughness=0.14, coat=0.85),
        "gem_teal": make_pbr_material("GemTeal", base_color=(0.02, 0.46, 0.44, 1.0), metallic=0.05, roughness=0.06, coat=0.95),
        "gem_ruby": make_pbr_material("GemRuby", base_color=(0.58, 0.015, 0.026, 1.0), metallic=0.05, roughness=0.06, coat=0.95),
        "gem_amber": make_pbr_material("GemAmber", base_color=(0.88, 0.52, 0.03, 1.0), metallic=0.05, roughness=0.06, coat=0.95),
        "pendant_purple": make_pbr_material("PendantPurple", base_color=(0.33, 0.13, 0.48, 1.0), metallic=0.05, roughness=0.20, coat=0.55),
        "pendant_center": make_pbr_material("PendantCenter", base_color=(0.88, 0.50, 0.06, 1.0), metallic=0.38, roughness=0.22),
        "lining_gold": make_pbr_material("LiningGold", base_color=(0.74, 0.48, 0.10, 1.0), roughness=0.52, specular=0.35),
        "base_velvet": make_pbr_material("BaseVelvet", base_color=(0.05, 0.008, 0.015, 1.0), roughness=0.82),
    }


# ---------------------------------------------------------------------------
# 1. Unified Sculpted Head + Neck + Upper Chest Mesh
# ---------------------------------------------------------------------------
def build_unified_head_neck_chest(mats):
    """
    Single continuous lofted mid-poly mesh from upper chest (Z=0.58) through collarbones,
    slender neck, jawline, sculpted face (integrated nose, eye sockets, cheek bones,
    brow ridge, mouth mound), and rounded cranium (Z=1.60).
    Clean cylindrical UV mapping so baked skin shading has zero distortion!
    """
    n_u = 48  # around circumference
    # Vertical rings from upper chest -> neck -> jaw -> face -> top of skull
    # (z, rx, ry, y_center)
    profile = [
        (0.56, 0.250, 0.165, 0.010),
        (0.65, 0.275, 0.175, 0.005),
        (0.75, 0.265, 0.168, 0.002),
        (0.83, 0.175, 0.140, 0.010),
        (0.89, 0.112, 0.112, 0.018),
        (0.95, 0.098, 0.102, 0.022),
        (1.01, 0.098, 0.105, 0.022),
        (1.06, 0.118, 0.132, 0.005),  # under-chin / upper neck transition
        (1.10, 0.148, 0.185, -0.015), # chin & jawline
        (1.15, 0.176, 0.218, -0.010), # lower cheeks / lips level
        (1.20, 0.198, 0.235, -0.005), # mid-mouth / jaw
        (1.25, 0.214, 0.244, 0.000),  # cheeks / nose tip level
        (1.30, 0.222, 0.248, 0.002),  # eyes level
        (1.36, 0.224, 0.252, 0.004),  # brow level
        (1.42, 0.218, 0.250, 0.008),  # forehead
        (1.48, 0.198, 0.234, 0.012),  # upper forehead
        (1.54, 0.155, 0.190, 0.015),  # crown
        (1.59, 0.090, 0.115, 0.016),  # top skull
    ]

    mesh = bpy.data.meshes.new("QueenHeadNeckChest")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    rings = []
    n_v = len(profile)
    for iv, (z, rx, ry, yc) in enumerate(profile):
        ring = []
        for iu in range(n_u):
            # ang = -pi/2 is front (-Y), +pi/2 is back (+Y)
            ang = -math.pi / 2.0 + 2.0 * math.pi * (iu / n_u)
            ca = math.cos(ang)
            sa = math.sin(ang)

            x = ca * rx
            y = sa * ry + yc
            zz = z

            # --- Sculpted Anatomical Features on Front Face (sa < 0) ---
            if sa < 0.0 and z > 1.04 and z < 1.48:
                front_w = (-sa) ** 1.4

                # Chin refinement (delicate heart-shaped chin at Z=1.105)
                chin_g = math.exp(-((x / 0.055) ** 2 + ((z - 1.105) / 0.035) ** 2))
                y -= 0.022 * chin_g * front_w

                # Softly integrated cheekbones
                cheek_l = math.exp(-(((x + 0.105) / 0.065) ** 2 + ((z - 1.245) / 0.055) ** 2))
                cheek_r = math.exp(-(((x - 0.105) / 0.065) ** 2 + ((z - 1.245) / 0.055) ** 2))
                y -= 0.016 * (cheek_l + cheek_r) * front_w

                # Eye socket gentle recess
                eye_l = math.exp(-(((x + 0.082) / 0.044) ** 2 + ((z - 1.310) / 0.036) ** 2))
                eye_r = math.exp(-(((x - 0.082) / 0.044) ** 2 + ((z - 1.310) / 0.036) ** 2))
                y += 0.024 * (eye_l + eye_r) * front_w

                # Brow ridge gentle projection
                brow = math.exp(-(((z - 1.365) / 0.026) ** 2 + (x / 0.135) ** 2))
                y -= 0.010 * brow * front_w

                # Integrated sculpted nose (soft graceful bridge + rounded tip + subtle nostril wings)
                nose_bridge = math.exp(-((x / 0.022) ** 2 + ((z - 1.292) / 0.048) ** 2))
                nose_tip = math.exp(-((x / 0.028) ** 2 + ((z - 1.250) / 0.026) ** 2))
                nostril_l = math.exp(-(((x + 0.021) / 0.015) ** 2 + ((z - 1.243) / 0.015) ** 2))
                nostril_r = math.exp(-(((x - 0.021) / 0.015) ** 2 + ((z - 1.243) / 0.015) ** 2))
                y -= (0.022 * nose_bridge + 0.030 * nose_tip + 0.012 * (nostril_l + nostril_r)) * front_w

                # Subtle mouth barrel / philtrum contour
                mouth_mound = math.exp(-((x / 0.058) ** 2 + ((z - 1.175) / 0.036) ** 2))
                y -= 0.010 * mouth_mound * front_w

                # Subtle collarbone ridge on upper chest
            if sa < -0.2 and 0.74 < z < 0.85:
                cb_l = math.exp(-(((x + 0.11) / 0.075) ** 2 + ((z - 0.805) / 0.018) ** 2))
                cb_r = math.exp(-(((x - 0.11) / 0.075) ** 2 + ((z - 0.805) / 0.018) ** 2))
                y -= 0.009 * (cb_l + cb_r)

            ring.append(bm.verts.new((x, y, zz)))
        rings.append(ring)

    # Connect rings with clean UVs
    for iv in range(n_v - 1):
        v0 = iv / (n_v - 1)
        v1 = (iv + 1) / (n_v - 1)
        for iu in range(n_u):
            niu = (iu + 1) % n_u
            u0 = iu / n_u
            u1 = (iu + 1) / n_u
            f = bm.faces.new((rings[iv][iu], rings[iv][niu], rings[iv + 1][niu], rings[iv + 1][iu]))
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    # Cap bottom & top pole cleanly
    bot_c = bm.verts.new((0.0, 0.01, 0.56))
    top_c = bm.verts.new((0.0, 0.016, 1.615))
    for iu in range(n_u):
        niu = (iu + 1) % n_u
        fb = bm.faces.new((rings[0][niu], rings[0][iu], bot_c))
        for lp in fb.loops:
            lp[uv_layer].uv = (0.5, 0.0)
        ft = bm.faces.new((rings[-1][iu], rings[-1][niu], top_c))
        for lp in ft.loops:
            lp[uv_layer].uv = (0.5, 1.0)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    head_obj = bpy.data.objects.new("QueenHeadNeckChest", mesh)
    link_obj(head_obj)
    set_smooth(head_obj)
    assign_material(head_obj, mats["skin"])

    # --- Sculpted Eyelids, Eyes, Lashes & Eyebrows ---
    for s, side in ((-1, "L"), (1, "R")):
        ex = s * 0.082
        ey = -0.222
        ez = 1.310

        create_uv_sphere(
            f"EyeSclera_{side}", radius=0.037, location=(ex, ey, ez),
            scale=(1.08, 0.80, 0.94), segments=18, rings=12, mat=mats["sclera"],
        )
        iris = create_uv_sphere(
            f"EyeIris_{side}", radius=0.024, location=(ex * 0.99, ey - 0.023, ez - 0.001),
            scale=(1.0, 0.38, 1.06), segments=16, rings=10, mat=mats["iris"],
        )
        iris.rotation_euler = Euler((0.0, 0.0, s * math.radians(-10)), "XYZ")

        pupil = create_uv_sphere(
            f"EyePupil_{side}", radius=0.012, location=(ex * 0.99, ey - 0.029, ez - 0.001),
            scale=(1.0, 0.32, 1.06), segments=14, rings=8, mat=mats["pupil"],
        )
        pupil.rotation_euler = Euler((0.0, 0.0, s * math.radians(-10)), "XYZ")

        # Sculpted upper eyelid fold (skin-colored lid cupping top of eye!)
        ulid_pts = [
            (ex - s * 0.040, ey - 0.010, ez + 0.004, 0.010, 0),
            (ex - s * 0.012, ey - 0.028, ez + 0.027, 0.012, 0),
            (ex + s * 0.018, ey - 0.024, ez + 0.027, 0.012, 0),
            (ex + s * 0.046, ey - 0.003, ez + 0.008, 0.009, 0),
        ]
        create_ribbon_mesh(f"UpperEyelid_{side}", ulid_pts, n_profile=6, flatness=0.55, mat=mats["skin"])

        # Crisp dark winged upper eyelash line
        lash_pts = [
            (ex - s * 0.037, ey - 0.016, ez - 0.002, 0.0045, 0),
            (ex - s * 0.014, ey - 0.032, ez + 0.022, 0.0072, 0),
            (ex + s * 0.016, ey - 0.028, ez + 0.023, 0.0080, 0),
            (ex + s * 0.044, ey - 0.009, ez + 0.006, 0.0055, 0),
            (ex + s * 0.053, ey - 0.001, ez + 0.013, 0.0025, 0),
        ]
        create_ribbon_mesh(f"Eyelash_{side}", lash_pts, n_profile=6, flatness=0.7, mat=mats["eyelash"])

        # Subtle lower eyelid rim
        llid_pts = [
            (ex - s * 0.034, ey - 0.014, ez - 0.012, 0.006, 0),
            (ex, ey - 0.026, ez - 0.025, 0.0065, 0),
            (ex + s * 0.038, ey - 0.010, ez - 0.011, 0.0055, 0),
        ]
        create_ribbon_mesh(f"LowerEyelid_{side}", llid_pts, n_profile=6, flatness=0.55, mat=mats["skin"])

        # Arched dark eyebrow
        brow_pts = [
            (ex - s * 0.042, ey - 0.024, ez + 0.056, 0.0085, 0),
            (ex - s * 0.010, ey - 0.029, ez + 0.072, 0.0092, 0),
            (ex + s * 0.026, ey - 0.019, ez + 0.071, 0.0078, 0),
            (ex + s * 0.058, ey + 0.004, ez + 0.053, 0.0042, 0),
        ]
        create_ribbon_mesh(f"Eyebrow_{side}", brow_pts, n_profile=6, flatness=0.55, mat=mats["eyebrow"])

    # --- Sculpted Crimson Lips (seated flush & visible on front of mouth mound!) ---
    upper_lip = [
        (-0.046, -0.228, 1.174, 0.0050, 0),
        (-0.020, -0.249, 1.186, 0.0115, 0),
        (0.0, -0.252, 1.181, 0.0100, 0),
        (0.020, -0.249, 1.186, 0.0115, 0),
        (0.046, -0.228, 1.174, 0.0050, 0),
    ]
    create_ribbon_mesh("UpperLip", upper_lip, n_profile=8, flatness=0.62, mat=mats["lips"])

    lower_lip = [
        (-0.043, -0.229, 1.172, 0.0050, 0),
        (-0.020, -0.248, 1.163, 0.0125, 0),
        (0.0, -0.251, 1.161, 0.0135, 0),
        (0.020, -0.248, 1.163, 0.0125, 0),
        (0.043, -0.229, 1.172, 0.0050, 0),
    ]
    create_ribbon_mesh("LowerLip", lower_lip, n_profile=8, flatness=0.62, mat=mats["lips"])

    # --- Ears & Drop Pearl Earrings ---
    for s, side in ((-1, "L"), (1, "R")):
        ear = create_uv_sphere(
            f"Ear_{side}", radius=0.044, location=(s * 0.216, 0.008, 1.265),
            scale=(0.40, 0.62, 1.15), segments=16, rings=10, mat=mats["skin"],
        )
        ear.rotation_euler = Euler((0.0, s * math.radians(10), s * math.radians(-18)), "XYZ")

        create_uv_sphere(
            f"EarringStud_{side}", radius=0.0085, location=(s * 0.228, -0.008, 1.212),
            segments=12, rings=8, mat=mats["gold"],
        )
        create_uv_sphere(
            f"EarringPearl_{side}", radius=0.022, location=(s * 0.234, -0.014, 1.184),
            scale=(0.95, 0.95, 1.08), segments=18, rings=12, mat=mats["pearl"],
        )

    return head_obj


# ---------------------------------------------------------------------------
# 2. Full Upper Torso, Draped Burgundy Cloak Skirt & Round Token Base
# ---------------------------------------------------------------------------
def build_cloak_gown_and_base(mats):
    # --- Round Gold-Beveled Royal Token Base (Z = 0.00 to 0.11) ---
    base_profile = [
        (0.000, 0.435),
        (0.012, 0.455),
        (0.036, 0.458),
        (0.052, 0.440),
        (0.068, 0.412),
        (0.088, 0.415),
        (0.105, 0.392),
    ]
    n_seg = 48
    mesh_b = bpy.data.meshes.new("TokenBase")
    bm_b = bmesh.new()
    b_rings = []
    for z, r in base_profile:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ring.append(bm_b.verts.new((math.cos(ang) * r, math.sin(ang) * r + 0.02, z)))
        b_rings.append(ring)
    for iv in range(len(b_rings) - 1):
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm_b.faces.new((b_rings[iv][i], b_rings[iv][ni], b_rings[iv + 1][ni], b_rings[iv + 1][i]))
    bm_b.faces.new(list(reversed(b_rings[0])))
    bm_b.faces.new(b_rings[-1])
    bm_b.normal_update()
    bm_b.to_mesh(mesh_b)
    bm_b.free()
    base_obj = bpy.data.objects.new("TokenBase", mesh_b)
    link_obj(base_obj)
    set_smooth(base_obj)
    assign_material(base_obj, mats["gold_dark"])

    # --- Draped Burgundy Gown & Cloak Skirt tapering smoothly into the Token Base ---
    # (z, rx, ry, y_off, v_dip_front, fold_amp)
    cloak_profile = [
        (0.095, 0.388, 0.388, 0.020, 0.00, 0.012),  # meets round token base cleanly!
        (0.180, 0.425, 0.365, 0.022, 0.00, 0.022),
        (0.280, 0.475, 0.340, 0.024, 0.00, 0.024),
        (0.400, 0.520, 0.315, 0.025, 0.00, 0.018),
        (0.540, 0.555, 0.295, 0.025, 0.04, 0.012),
        (0.670, 0.540, 0.275, 0.028, 0.14, 0.006),
        (0.775, 0.445, 0.235, 0.032, 0.24, 0.002),
        (0.845, 0.240, 0.165, 0.032, 0.29, 0.000),
    ]

    mesh_c = bpy.data.meshes.new("BurgundyCloakGown")
    bm_c = bmesh.new()
    uv_layer = bm_c.loops.layers.uv.new("UVMap")
    n_u = 48
    n_v = len(cloak_profile)
    c_rings = []

    for iv, (z, rx, ry, y_off, v_dip, fold_amp) in enumerate(cloak_profile):
        ring = []
        for iu in range(n_u):
            ang = -math.pi / 2.0 + 2.0 * math.pi * (iu / n_u)
            ca = math.cos(ang)
            sa = math.sin(ang)

            # Sculpted vertical drapery pleats around sides & back (stronger toward bottom)
            side_back_w = max(0.0, 0.35 + 0.65 * sa)
            pleat = fold_amp * side_back_w * math.sin(ang * 7.0 + iv * 0.15)

            x = ca * (rx + pleat)
            y = sa * (ry + pleat) + y_off

            z_mod = z
            if sa < 0.0 and v_dip > 0.0:
                front_w = (-sa) ** 2.1
                z_mod -= v_dip * front_w

            ring.append(bm_c.verts.new((x, y, z_mod)))
        c_rings.append(ring)

    for iv in range(n_v - 1):
        v0 = iv / (n_v - 1)
        v1 = (iv + 1) / (n_v - 1)
        for iu in range(n_u):
            niu = (iu + 1) % n_u
            u0 = iu / n_u
            u1 = (iu + 1) / n_u
            f = bm_c.faces.new((c_rings[iv][iu], c_rings[iv][niu], c_rings[iv + 1][niu], c_rings[iv + 1][iu]))
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    bm_c.faces.new(list(reversed(c_rings[0])))
    bm_c.faces.new(c_rings[-1])
    bm_c.normal_update()
    bm_c.to_mesh(mesh_c)
    bm_c.free()

    cloak_obj = bpy.data.objects.new("BurgundyCloakGown", mesh_c)
    link_obj(cloak_obj)
    set_smooth(cloak_obj)
    assign_material(cloak_obj, mats["burgundy"])

    # --- Flush Gold V-Neckline Embroidery Trim (follows bodice surface cleanly, ends tucked under ermine!) ---
    vtrim_pts = [
        (-0.34, -0.145, 0.77, 0.013, 0),
        (-0.22, -0.222, 0.64, 0.015, 0),
        (-0.10, -0.260, 0.52, 0.016, 0),
        (0.0, -0.272, 0.47, 0.017, 0),
        (0.10, -0.260, 0.52, 0.016, 0),
        (0.22, -0.222, 0.64, 0.015, 0),
        (0.34, -0.145, 0.77, 0.013, 0),
    ]
    create_ribbon_mesh("GoldVNeckTrim", vtrim_pts, n_profile=8, flatness=0.65, mat=mats["gold"])

    # Center front royal gold sash descending cleanly into the token base
    sash_pts = [
        (0.0, -0.272, 0.47, 0.015, 0),
        (0.0, -0.298, 0.34, 0.017, 0),
        (0.0, -0.335, 0.21, 0.019, 0),
        (0.0, -0.368, 0.10, 0.020, 0),
    ]
    create_ribbon_mesh("GoldCenterSash", sash_pts, n_profile=8, flatness=0.45, mat=mats["gold"])

    # --- Draped Flat-Rolled Royal Ermine Fur Mantle (hugging shoulders & cascading to base!) ---
    # flatness=0.52 gives a plush flat-rolled fur shawl instead of a round tube!
    ermine_pts = [
        (-0.17, -0.330, 0.105, 0.058, 12),
        (-0.25, -0.295, 0.260, 0.075, 10),
        (-0.35, -0.230, 0.460, 0.092, 8),
        (-0.46, -0.135, 0.660, 0.108, 6),
        (-0.48, -0.010, 0.815, 0.115, 4),
        (-0.38, 0.125, 0.875, 0.108, 0),
        (-0.20, 0.220, 0.885, 0.100, 0),
        (0.0, 0.250, 0.885, 0.100, 0),
        (0.20, 0.220, 0.885, 0.100, 0),
        (0.38, 0.125, 0.875, 0.108, 0),
        (0.48, -0.010, 0.815, 0.115, -4),
        (0.46, -0.135, 0.660, 0.108, -6),
        (0.35, -0.230, 0.460, 0.092, -8),
        (0.25, -0.295, 0.260, 0.075, -10),
        (0.17, -0.330, 0.105, 0.058, -12),
    ]
    ermine_obj = create_ribbon_mesh("ErmineMantle", ermine_pts, n_profile=14, flatness=0.52, mat=mats["ermine"])

    # Golden-ochre inner lining curving inside the rolled ermine shoulders (matching reference!)
    for s, side in ((-1, "L"), (1, "R")):
        lining_pts = [
            (s * 0.15, -0.300, 0.120, 0.036, 0),
            (s * 0.24, -0.255, 0.320, 0.048, 0),
            (s * 0.33, -0.175, 0.560, 0.060, 0),
            (s * 0.37, -0.065, 0.745, 0.064, 0),
            (s * 0.34, 0.065, 0.825, 0.056, 0),
            (s * 0.18, 0.170, 0.835, 0.044, 0),
        ]
        create_ribbon_mesh(f"MantleLining_{side}", lining_pts, n_profile=10, flatness=0.50, mat=mats["lining_gold"])

    return cloak_obj, ermine_obj


# ---------------------------------------------------------------------------
# 3. Pearl Necklace & 6-Petal Purple Flower Pendant
# ---------------------------------------------------------------------------
def build_necklace_and_pendant(mats):
    num_pearls = 24
    for i in range(num_pearls):
        t = i / num_pearls
        ang = -math.pi / 2.0 + 2.0 * math.pi * t
        front_w = max(0.0, -math.sin(ang))
        rx = 0.138 + 0.050 * front_w
        ry = 0.130 + 0.068 * front_w
        x = math.cos(ang) * rx
        y = math.sin(ang) * ry + 0.018
        z = 0.855 - 0.145 * (front_w ** 1.35)
        r = 0.0175 if front_w > 0.3 else 0.0145
        create_uv_sphere(
            f"NecklacePearl_{i:02d}", radius=r, location=(x, y, z),
            segments=14, rings=10, mat=mats["pearl"],
        )

    p_x, p_y, p_z = 0.0, -0.228, 0.635
    create_ribbon_mesh(
        "PendantBail",
        [(0.0, -0.192, 0.700, 0.0055, 0), (0.0, -0.218, 0.672, 0.0055, 0)],
        n_profile=6, flatness=0.8, mat=mats["gold"],
    )

    for k in range(6):
        ang = math.radians(k * 60 + 30)
        dx = math.cos(ang) * 0.036
        dz = math.sin(ang) * 0.036
        petal = create_uv_sphere(
            f"PendantPetal_{k}", radius=0.025,
            location=(p_x + dx, p_y + 0.004, p_z + dz),
            scale=(1.25, 0.42, 0.85), segments=16, rings=10, mat=mats["pendant_purple"],
        )
        petal.rotation_euler = Euler((math.radians(10), -ang, 0.0), "XYZ")

    create_uv_sphere(
        "PendantCenter", radius=0.020, location=(p_x, p_y - 0.008, p_z),
        scale=(1.0, 0.62, 1.0), segments=16, rings=10, mat=mats["pendant_center"],
    )


# ---------------------------------------------------------------------------
# 4. Layered Sculpted Ribbon/Lock Auburn Hair
# ---------------------------------------------------------------------------
def build_layered_hair(mats):
    hair_objs = []

    # --- Inner Sculpted Hair Cap (smooth base so no skin ever peeks through) ---
    mesh = bpy.data.meshes.new("HairBaseCap")
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        rx, ry, rz = 0.252, 0.270, 0.275
        if y < 0.0 and z < 0.46:
            face_open = max(0.0, -y) * max(0.0, 0.54 - z)
            y_s = y + 0.36 * face_open
        else:
            y_s = y
        if y > 0.05 and z < 0.15:
            rz *= 1.18
            ry *= 1.08
        v.co = Vector((x * rx, y_s * ry + 0.032, z * rz + 1.365))

    # Assign spherical UVs for clean hair texture baking
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co - Vector((0.0, 0.032, 1.365))
            u = (math.atan2(co.y, co.x) / (2.0 * math.pi)) + 0.5
            v_uv = max(0.0, min(1.0, (co.z + 0.35) / 0.70))
            lp[uv_layer].uv = (u, v_uv)

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    cap = bpy.data.objects.new("HairBaseCap", mesh)
    link_obj(cap)
    set_smooth(cap)
    assign_material(cap, mats["hair"])
    hair_objs.append(cap)

    # --- Seamless Swept Forehead Crown Wave (flattened sculpted ribbon, zero seam!) ---
    forehead_wave = [
        (-0.24, -0.105, 1.455, 0.068, 10),
        (-0.12, -0.195, 1.525, 0.070, 5),
        (0.0, -0.212, 1.540, 0.066, 0),
        (0.12, -0.195, 1.525, 0.070, -5),
        (0.24, -0.105, 1.455, 0.068, -10),
    ]
    hair_objs.append(create_ribbon_mesh("HairForeheadWave", forehead_wave, n_profile=12, flatness=0.52, mat=mats["hair"]))

    # --- Layered Side S-Curve Ribbon Locks (3 overlapping sculpted strands per side!) ---
    for s, side in ((-1, "L"), (1, "R")):
        # Primary outer cheek curl ribbon (signature silhouette from reference!)
        outer_s = [
            (s * 0.18, -0.145, 1.485, 0.056, s * 12),
            (s * 0.29, -0.070, 1.380, 0.082, s * 18),
            (s * 0.36, -0.025, 1.255, 0.095, s * 14),
            (s * 0.34, 0.010, 1.145, 0.090, s * 8),
            (s * 0.25, 0.065, 1.068, 0.076, s * 4),
            (s * 0.14, 0.145, 1.035, 0.050, 0),
        ]
        hair_objs.append(create_ribbon_mesh(f"HairOuterCurl_{side}", outer_s, n_profile=12, flatness=0.56, mat=mats["hair"]))

        # Mid framing temple wave tucking gracefully behind ear
        mid_wave = [
            (s * 0.12, -0.190, 1.510, 0.052, s * 8),
            (s * 0.24, -0.115, 1.425, 0.066, s * 14),
            (s * 0.30, -0.030, 1.310, 0.072, s * 16),
            (s * 0.31, 0.055, 1.185, 0.076, s * 10),
            (s * 0.23, 0.145, 1.080, 0.068, s * 4),
            (s * 0.11, 0.230, 1.028, 0.048, 0),
        ]
        hair_objs.append(create_ribbon_mesh(f"HairMidWave_{side}", mid_wave, n_profile=12, flatness=0.50, mat=mats["hair"]))

        # Lower accent curl beneath ear / jawline
        low_curl = [
            (s * 0.26, 0.020, 1.250, 0.055, s * 10),
            (s * 0.35, 0.050, 1.160, 0.075, s * 8),
            (s * 0.30, 0.095, 1.078, 0.072, s * 4),
            (s * 0.18, 0.175, 1.032, 0.054, 0),
        ]
        hair_objs.append(create_ribbon_mesh(f"HairLowerCurl_{side}", low_curl, n_profile=10, flatness=0.54, mat=mats["hair"]))

    # --- Sculpted Flowing Back Ribbon Locks (natural layered S-waves from crown to nape!) ---
    back_specs = [
        (-52, 0.068),
        (-30, 0.074),
        (-10, 0.078),
        (10, 0.078),
        (30, 0.074),
        (52, 0.068),
    ]
    for idx, (deg, w_base) in enumerate(back_specs):
        rad = math.radians(deg)
        sx = math.sin(rad)
        cy = math.cos(rad)
        # Gentle lateral S-wave sway down the back so locks look organic, not straight!
        sway = 0.022 * (1 if idx % 2 == 0 else -1)
        pts = [
            (sx * 0.11, cy * 0.12 + 0.03, 1.585, w_base * 0.65, 0),
            (sx * 0.21 + sway, cy * 0.22 + 0.03, 1.445, w_base * 0.92, 6),
            (sx * 0.26 - sway * 0.6, cy * 0.27 + 0.03, 1.275, w_base * 1.05, -6),
            (sx * 0.25 + sway * 0.5, cy * 0.27 + 0.03, 1.120, w_base * 1.00, 4),
            (sx * 0.18, cy * 0.23 + 0.02, 1.015, w_base * 0.62, 0),
        ]
        hair_objs.append(create_ribbon_mesh(f"HairBackRibbon_{idx}", pts, n_profile=10, flatness=0.46, mat=mats["hair"]))

    # Rolled nape chignon wave sitting neatly above the ermine collar
    nape_roll = [
        (-0.24, 0.165, 1.065, 0.056, 0),
        (-0.13, 0.260, 1.030, 0.076, 0),
        (0.0, 0.290, 1.020, 0.082, 0),
        (0.13, 0.260, 1.030, 0.076, 0),
        (0.24, 0.165, 1.065, 0.056, 0),
    ]
    hair_objs.append(create_ribbon_mesh("HairNapeRoll", nape_roll, n_profile=12, flatness=0.58, mat=mats["hair"]))

    return hair_objs


# ---------------------------------------------------------------------------
# 5. Ornate Gold Royal Crown (Clean Mid-Poly with Faceted Gems)
# ---------------------------------------------------------------------------
def build_crown(mats):
    crown_root = bpy.data.objects.new("CrownRoot", None)
    crown_root.location = (0.0, 0.015, 1.585)
    crown_root.rotation_euler = Euler((math.radians(-10), 0.0, 0.0), "XYZ")
    link_obj(crown_root)

    def parent_crown(obj):
        obj.parent = crown_root
        return obj

    rx_base = 0.214
    ry_base = 0.234
    band_h = 0.072

    n_peaks = 9
    segs_per_peak = 6
    n_total = n_peaks * segs_per_peak

    def peak_height(p_idx):
        if p_idx == 0:
            return 0.220
        elif p_idx in (1, n_peaks - 1):
            return 0.172
        elif p_idx in (2, n_peaks - 2):
            return 0.152
        else:
            return 0.132

    mesh = bpy.data.meshes.new("CrownBody")
    bm = bmesh.new()
    bot_r, mid_r, top_r = [], [], []
    for i in range(n_total):
        t = i / n_total
        ang = -math.pi / 2.0 + 2.0 * math.pi * t
        local = (i % segs_per_peak) / segs_per_peak
        p_idx = (i // segs_per_peak) % n_peaks
        next_p = (p_idx + 1) % n_peaks

        if local <= 0.5:
            u = 1.0 - local * 2.0
            h_p = peak_height(p_idx)
        else:
            u = (local - 0.5) * 2.0
            h_p = peak_height(next_p)

        spike_z = band_h + h_p * (u ** 1.55)
        flare = 0.18 * (spike_z / 0.28)
        cx, sy = math.cos(ang), math.sin(ang)

        bot_r.append(bm.verts.new((cx * rx_base, sy * ry_base, 0.0)))
        mid_r.append(bm.verts.new((cx * (rx_base * 1.04), sy * (ry_base * 1.04), band_h)))
        top_r.append(bm.verts.new((cx * (rx_base * (1.0 + flare)), sy * (ry_base * (1.0 + flare)), spike_z)))

    for i in range(n_total):
        ni = (i + 1) % n_total
        bm.faces.new((bot_r[i], bot_r[ni], mid_r[ni], mid_r[i]))
        bm.faces.new((mid_r[i], mid_r[ni], top_r[ni], top_r[i]))

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    crown_obj = bpy.data.objects.new("CrownBody", mesh)
    link_obj(crown_obj)
    set_smooth(crown_obj)
    solid = crown_obj.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness = 0.018
    solid.offset = -1.0
    assign_material(crown_obj, mats["gold"])
    parent_crown(crown_obj)

    # Lower & upper beaded rims
    for rname, rz, rscale, rad in (
        ("CrownRimLower", 0.008, 1.01, 0.011),
        ("CrownRimUpper", band_h, 1.045, 0.009),
    ):
        pts = [
            (math.cos(2.0 * math.pi * i / 36) * rx_base * rscale,
             math.sin(2.0 * math.pi * i / 36) * ry_base * rscale,
             rz, rad, 0)
            for i in range(36)
        ]
        parent_crown(create_ribbon_mesh(rname, pts, n_profile=8, flatness=0.9, mat=mats["gold_dark"], cyclic=True))

    # Peak orbs & central 6-pointed sunburst star
    for p_idx in range(n_peaks):
        ang = -math.pi / 2.0 + 2.0 * math.pi * (p_idx / n_peaks)
        h_p = peak_height(p_idx)
        spike_z = band_h + h_p
        flare = 0.18 * (spike_z / 0.28)
        px = math.cos(ang) * rx_base * (1.0 + flare)
        py = math.sin(ang) * ry_base * (1.0 + flare)

        if p_idx == 0:
            star_z = spike_z + 0.036
            parent_crown(create_uv_sphere(
                "CrownStarCore", radius=0.020, location=(px, py, star_z),
                scale=(1.0, 0.6, 1.0), segments=14, rings=10, mat=mats["gold"],
            ))
            parent_crown(create_uv_sphere(
                "CrownStarRuby", radius=0.011, location=(px, py - 0.011, star_z),
                scale=(1.0, 0.55, 1.0), segments=10, rings=6, mat=mats["gem_ruby"],
            ))
            for k in range(6):
                ray_ang = math.radians(k * 60 + 90)
                dx = math.cos(ray_ang) * 0.035
                dz = math.sin(ray_ang) * 0.035
                parent_crown(create_ribbon_mesh(
                    f"CrownStarRay_{k}",
                    [(px, py, star_z, 0.011, 0), (px + dx, py, star_z + dz, 0.0022, 0)],
                    n_profile=6, flatness=0.7, mat=mats["gold"],
                ))
        else:
            parent_crown(create_uv_sphere(
                f"CrownPeakOrb_{p_idx}", radius=0.016, location=(px, py, spike_z + 0.012),
                segments=14, rings=10, mat=mats["gold"],
            ))

    # Faceted bezel-set gems around crown band
    n_gems = 12
    for g in range(n_gems):
        ang = -math.pi / 2.0 + 2.0 * math.pi * (g / n_gems)
        dist_f = min(g, n_gems - g)
        if dist_f == 0:
            gmat = mats["gem_teal"]
        elif dist_f in (1, 4):
            gmat = mats["gem_ruby"]
        elif dist_f in (2, 5):
            gmat = mats["gem_amber"]
        else:
            gmat = mats["gem_teal"]

        gx = math.cos(ang) * (rx_base * 1.04)
        gy = math.sin(ang) * (ry_base * 1.04)
        gz = band_h * 0.50

        bezel = create_uv_sphere(
            f"CrownBezel_{g}", radius=0.020, location=(gx, gy, gz),
            scale=(1.0, 0.52, 1.0), segments=14, rings=8, mat=mats["gold_dark"],
        )
        bezel.rotation_euler = Euler((0.0, 0.0, ang + math.pi / 2.0), "XYZ")
        parent_crown(bezel)

        # Low-segment faceted jewel look
        gem = create_uv_sphere(
            f"CrownGem_{g}", radius=0.0155,
            location=(math.cos(ang) * (rx_base * 1.065), math.sin(ang) * (ry_base * 1.065), gz),
            scale=(1.0, 0.58, 1.0), segments=8, rings=5, mat=gmat,
        )
        # Keep faceted shading on gems for real sparkle!
        for p in gem.data.polygons:
            p.use_smooth = False
        gem.rotation_euler = Euler((0.0, 0.0, ang + math.pi / 2.0), "XYZ")
        parent_crown(gem)


# ---------------------------------------------------------------------------
# 6. PBR Texture Baking (Albedo + Roughness + Normal -> Packed into GLB!)
# ---------------------------------------------------------------------------
def bake_object_pbr(obj, mat_name, tex_dir, size=1024):
    """
    Bake Diffuse Color, Roughness, and Tangent-Space Normal maps from the object's
    procedural material, then replace the material with a clean glTF-ready Principled BSDF
    wired exclusively to the baked image textures!
    """
    os.makedirs(tex_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False

    # Select only this object
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    src_mat = obj.data.materials[0]
    nt = src_mat.node_tree
    nodes = nt.nodes

    # Create target images
    img_col = bpy.data.images.new(f"{mat_name}_Albedo", width=size, height=size, alpha=False)
    img_col.colorspace_settings.name = "sRGB"
    img_nrm = bpy.data.images.new(f"{mat_name}_Normal", width=size, height=size, alpha=False)
    img_nrm.colorspace_settings.name = "Non-Color"
    img_rgh = bpy.data.images.new(f"{mat_name}_Roughness", width=size, height=size, alpha=False)
    img_rgh.colorspace_settings.name = "Non-Color"

    tex_node = nodes.new("ShaderNodeTexImage")
    nodes.active = tex_node

    # 1) Bake Diffuse Color (albedo only, no lighting baked into color)
    tex_node.image = img_col
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.use_pass_color = True
    scene.render.bake.margin = 4
    bpy.ops.object.bake(type="DIFFUSE")
    col_path = os.path.join(tex_dir, f"{mat_name}_albedo.png")
    img_col.filepath_raw = col_path
    img_col.file_format = "PNG"
    img_col.save()
    img_col.pack()

    # 2) Bake Roughness
    tex_node.image = img_rgh
    bpy.ops.object.bake(type="ROUGHNESS")
    rgh_path = os.path.join(tex_dir, f"{mat_name}_roughness.png")
    img_rgh.filepath_raw = rgh_path
    img_rgh.file_format = "PNG"
    img_rgh.save()
    img_rgh.pack()

    # 3) Bake Tangent-Space Normal
    tex_node.image = img_nrm
    bpy.ops.object.bake(type="NORMAL")
    nrm_path = os.path.join(tex_dir, f"{mat_name}_normal.png")
    img_nrm.filepath_raw = nrm_path
    img_nrm.file_format = "PNG"
    img_nrm.save()
    img_nrm.pack()

    # Build clean glTF-ready PBR material using the baked maps
    baked_mat = bpy.data.materials.new(name=f"{mat_name}_BakedPBR")
    bnt = baked_mat.node_tree
    bnodes = bnt.nodes
    blinks = bnt.links
    bsdf = bnodes.get("Principled BSDF")

    n_col = bnodes.new("ShaderNodeTexImage")
    n_col.image = img_col
    blinks.new(n_col.outputs["Color"], bsdf.inputs["Base Color"])

    n_rgh = bnodes.new("ShaderNodeTexImage")
    n_rgh.image = img_rgh
    blinks.new(n_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    n_nrm_tex = bnodes.new("ShaderNodeTexImage")
    n_nrm_tex.image = img_nrm
    n_nrm_map = bnodes.new("ShaderNodeNormalMap")
    blinks.new(n_nrm_tex.outputs["Color"], n_nrm_map.inputs["Color"])
    blinks.new(n_nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    assign_material(obj, baked_mat)
    print(f"Baked PBR textures for {obj.name} -> {mat_name}_*.png")
    return baked_mat


def join_objects(objs, new_name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = new_name
    return joined


# ---------------------------------------------------------------------------
# 7. Studio Lighting, Renders & GLB Export
# ---------------------------------------------------------------------------
def setup_studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3

    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    scene.view_settings.exposure = 0.15

    world = bpy.data.worlds.new("QueenStudioWorld")
    scene.world = world
    nt = world.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    bg_cam = nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.20, 0.28, 0.21, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    bg_light = nodes.new("ShaderNodeBackground")
    bg_light.inputs["Color"].default_value = (0.80, 0.82, 0.85, 1.0)
    bg_light.inputs["Strength"].default_value = 0.48

    lp = nodes.new("ShaderNodeLightPath")
    mix_sh = nodes.new("ShaderNodeMixShader")
    links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    links.new(bg_light.outputs["Background"], mix_sh.inputs[1])
    links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    def add_area_light(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link_obj(lobj)
        return lobj

    target = (0.0, 0.0, 1.05)
    add_area_light("KeyLight", (-2.2, -2.6, 2.6), target, energy=270, size=1.8, color=(1.0, 0.96, 0.91))
    add_area_light("FillLight", (2.5, -2.0, 1.6), target, energy=120, size=2.2, color=(0.90, 0.95, 1.0))
    add_area_light("RimLight", (0.4, 2.7, 2.4), target, energy=220, size=1.6, color=(1.0, 0.97, 0.92))
    add_area_light("BackFill", (-1.8, 2.4, 1.4), target, energy=95, size=2.0, color=(0.95, 0.96, 1.0))


def count_scene_triangles():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    total_tris = 0
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            eval_obj = obj.evaluated_get(depsgraph)
            m = eval_obj.to_mesh()
            m.calc_loop_triangles()
            total_tris += len(m.loop_triangles)
            eval_obj.to_mesh_clear()
    return total_tris


def render_views(output_dir):
    os.makedirs(output_dir, exist_ok=True)
    scene = bpy.context.scene

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = 65.0
    cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
    link_obj(cam_obj)
    scene.camera = cam_obj

    center = Vector((0.0, 0.0, 1.02))
    dist = 4.15

    views = [
        ("front", Vector((0.0, -dist, 1.08)), center),
        ("back", Vector((0.0, dist, 1.08)), center),
        ("left", Vector((-dist, 0.0, 1.08)), center),
        ("right", Vector((dist, 0.0, 1.08)), center),
        ("top", Vector((0.0, -0.05, 4.45)), Vector((0.0, 0.0, 1.12))),
        ("three_quarter", Vector((-2.75, -3.10, 1.38)), center),
    ]

    for name, loc, tgt in views:
        cam_obj.location = loc
        direction = tgt - loc
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        out_path = os.path.join(output_dir, f"{name}.png")
        scene.render.filepath = out_path
        print(f"Rendering {name} -> {out_path}")
        bpy.ops.render.render(write_still=True)


def export_glb(glb_path):
    # Export only mesh & empty hierarchy (exclude studio lights & preview camera)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.context.scene.objects:
        if obj.type in ("MESH", "EMPTY"):
            obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_yup=True,
    )
    print(f"Exported glTF/GLB: {glb_path} ({os.path.getsize(glb_path) / 1024:.1f} KB)")


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    blend_path = os.path.join(script_dir, "queen.blend")
    glb_path = os.path.join(script_dir, "queen.glb")
    tex_dir = os.path.join(script_dir, "textures")
    renders_dir = os.path.join(script_dir, "renders")

    clear_scene()
    mats = build_materials()

    head_obj = build_unified_head_neck_chest(mats)
    cloak_obj, ermine_obj = build_cloak_gown_and_base(mats)
    build_necklace_and_pendant(mats)
    hair_objs = build_layered_hair(mats)
    build_crown(mats)

    # Join hair ribbons into one clean mesh and bake PBR maps for all procedural materials!
    hair_merged = join_objects(hair_objs, "QueenHair")
    # Smart UV pack hair cleanly so overlapping ribbon UVs don't collide during bake
    bpy.ops.object.select_all(action="DESELECT")
    hair_merged.select_set(True)
    bpy.context.view_layer.objects.active = hair_merged
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Bake PBR maps (Albedo, Roughness, Normal) for Skin, Ermine, Burgundy Cloak, and Hair
    bake_object_pbr(head_obj, "skin", tex_dir, size=1024)
    bake_object_pbr(ermine_obj, "ermine", tex_dir, size=1024)
    bake_object_pbr(cloak_obj, "burgundy", tex_dir, size=1024)
    bake_object_pbr(hair_merged, "hair", tex_dir, size=1024)

    total_tris = count_scene_triangles()
    print(f"FINAL_TRIANGLE_COUNT: {total_tris}")

    # Export clean game-ready GLB before adding studio camera/lights (or selection-filtered)
    export_glb(glb_path)

    setup_studio()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved Blender file: {blend_path}")

    render_views(renders_dir)
    print("All v2 preview renders completed successfully.")


if __name__ == "__main__":
    main()
