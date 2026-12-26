"""ILM practical-model quality battle station asset (strict no-humans rule)."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion


STATION_RADIUS = 250.0
DISH_ELEV_DEG = 26.0
DISH_AXIS = Vector((0.0, math.cos(math.radians(DISH_ELEV_DEG)), math.sin(math.radians(DISH_ELEV_DEG)))).normalized()
DISH_ANGULAR_RADIUS = math.radians(17.5)   # ~75m chord radius on 250m sphere
DISH_DEPTH = 30.0
TRENCH_HALF_Z = 11.5
TRENCH_DEPTH = 10.5


def _basis_from_normal(n: Vector):
    """Return orthonormal (tangent_u, tangent_v, normal) basis on sphere."""
    n = n.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    u = ref.cross(n).normalized()
    v = n.cross(u).normalized()
    return u, v, n


def _create_hull_material(name="DeathStarHullMat", macro_scale=0.14, micro_scale=0.58):
    """Photoreal gunmetal/titanium Principled BSDF with multi-scale panel lines, grime, and AO crevices."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.72
    bsdf.inputs["Specular IOR Level"].default_value = 0.52

    texcoord = nt.nodes.new("ShaderNodeTexCoord")

    # Multi-scale panel grid via 3D Voronoi (randomness=0.0, Manhattan/Chebychev) blended with Noise.
    vor_macro = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_macro.feature = "F1"
    vor_macro.distance = "CHEBYCHEV"
    vor_macro.inputs["Scale"].default_value = macro_scale
    vor_macro.inputs["Randomness"].default_value = 0.14
    nt.links.new(texcoord.outputs["Object"], vor_macro.inputs["Vector"])

    vor_edge = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_edge.feature = "DISTANCE_TO_EDGE"
    vor_edge.distance = "MANHATTAN"
    vor_edge.inputs["Scale"].default_value = macro_scale * 1.4
    vor_edge.inputs["Randomness"].default_value = 0.08
    nt.links.new(texcoord.outputs["Object"], vor_edge.inputs["Vector"])

    vor_micro = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_micro.feature = "F1"
    vor_micro.distance = "CHEBYCHEV"
    vor_micro.inputs["Scale"].default_value = micro_scale
    vor_micro.inputs["Randomness"].default_value = 0.22
    nt.links.new(texcoord.outputs["Object"], vor_micro.inputs["Vector"])

    # Panel-to-panel gunmetal/titanium albedo variation.
    sep_macro = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vor_macro.outputs["Color"], sep_macro.inputs["Color"])

    sep_micro = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vor_micro.outputs["Color"], sep_micro.inputs["Color"])

    mix_panel_id = nt.nodes.new("ShaderNodeMath")
    mix_panel_id.operation = "MULTIPLY_ADD"
    mix_panel_id.inputs[1].default_value = 0.65
    nt.links.new(sep_macro.outputs["Red"], mix_panel_id.inputs[0])
    mul_mic = nt.nodes.new("ShaderNodeMath")
    mul_mic.operation = "MULTIPLY"
    mul_mic.inputs[1].default_value = 0.35
    nt.links.new(sep_micro.outputs["Green"], mul_mic.inputs[0])
    nt.links.new(mul_mic.outputs["Value"], mix_panel_id.inputs[2])

    ramp_albedo = nt.nodes.new("ShaderNodeValToRGB")
    elems = ramp_albedo.color_ramp.elements
    elems[0].position = 0.08
    elems[0].color = (0.115, 0.122, 0.136, 1.0)   # Rich dark gunmetal
    elems[1].position = 0.92
    elems[1].color = (0.34, 0.35, 0.365, 1.0)     # Brushed pale titanium
    mid = ramp_albedo.color_ramp.elements.new(0.48)
    mid.color = (0.205, 0.215, 0.230, 1.0)        # Balanced studio steel
    nt.links.new(mix_panel_id.outputs["Value"], ramp_albedo.inputs["Fac"])

    # Weathered grime / soot noise.
    noise_grime = nt.nodes.new("ShaderNodeTexNoise")
    noise_grime.noise_type = "FBM"
    noise_grime.inputs["Scale"].default_value = 0.14
    noise_grime.inputs["Detail"].default_value = 5.0
    noise_grime.inputs["Roughness"].default_value = 0.62
    nt.links.new(texcoord.outputs["Object"], noise_grime.inputs["Vector"])

    # Darken recessed seams strictly.
    seam_mr = nt.nodes.new("ShaderNodeMapRange")
    seam_mr.clamp = True
    seam_mr.inputs["From Min"].default_value = 0.0
    seam_mr.inputs["From Max"].default_value = 0.036
    seam_mr.inputs["To Min"].default_value = 0.20
    seam_mr.inputs["To Max"].default_value = 1.0
    nt.links.new(vor_edge.outputs["Distance"], seam_mr.inputs["Value"])

    # ShaderNodeAmbientOcclusion darkens every mechanical crevice (1 sample denoised cleanly by OIDN -> 4x faster!).
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 1
    ao.inputs["Distance"].default_value = 4.5
    nt.links.new(ramp_albedo.outputs["Color"], ao.inputs["Color"])

    ao_ramp = nt.nodes.new("ShaderNodeMapRange")
    ao_ramp.clamp = True
    ao_ramp.inputs["From Min"].default_value = 0.15
    ao_ramp.inputs["From Max"].default_value = 0.95
    ao_ramp.inputs["To Min"].default_value = 0.26
    ao_ramp.inputs["To Max"].default_value = 1.0
    nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Value"])

    # Combine panel albedo * grime * seams * AO.
    grime_mr = nt.nodes.new("ShaderNodeMapRange")
    grime_mr.clamp = True
    grime_mr.inputs["From Min"].default_value = 0.25
    grime_mr.inputs["From Max"].default_value = 0.80
    grime_mr.inputs["To Min"].default_value = 0.72
    grime_mr.inputs["To Max"].default_value = 1.08
    nt.links.new(noise_grime.outputs["Fac"], grime_mr.inputs["Value"])

    mul_1 = nt.nodes.new("ShaderNodeMath")
    mul_1.operation = "MULTIPLY"
    nt.links.new(ao_ramp.outputs["Result"], mul_1.inputs[0])
    nt.links.new(seam_mr.outputs["Result"], mul_1.inputs[1])

    mul_2 = nt.nodes.new("ShaderNodeMath")
    mul_2.operation = "MULTIPLY"
    nt.links.new(mul_1.outputs["Value"], mul_2.inputs[0])
    nt.links.new(grime_mr.outputs["Result"], mul_2.inputs[1])

    col_mul = nt.nodes.new("ShaderNodeVectorMath")
    col_mul.operation = "SCALE"
    nt.links.new(ramp_albedo.outputs["Color"], col_mul.inputs[0])
    nt.links.new(mul_2.outputs["Value"], col_mul.inputs["Scale"])
    nt.links.new(col_mul.outputs["Vector"], bsdf.inputs["Base Color"])

    # Roughness variation (0.30 machined plates -> 0.64 weathered soot).
    rough_mr = nt.nodes.new("ShaderNodeMapRange")
    rough_mr.clamp = True
    rough_mr.inputs["From Min"].default_value = 0.2
    rough_mr.inputs["From Max"].default_value = 0.8
    rough_mr.inputs["To Min"].default_value = 0.30
    rough_mr.inputs["To Max"].default_value = 0.64
    nt.links.new(noise_grime.outputs["Fac"], rough_mr.inputs["Value"])
    nt.links.new(rough_mr.outputs["Result"], bsdf.inputs["Roughness"])

    # Dual-scale crisp procedural Bump (macro seams + fine surface paneling).
    bump_macro = nt.nodes.new("ShaderNodeBump")
    bump_macro.inputs["Strength"].default_value = 0.72
    bump_macro.inputs["Distance"].default_value = 0.20
    nt.links.new(seam_mr.outputs["Result"], bump_macro.inputs["Height"])

    bump_micro = nt.nodes.new("ShaderNodeBump")
    bump_micro.inputs["Strength"].default_value = 0.34
    bump_micro.inputs["Distance"].default_value = 0.05
    nt.links.new(sep_micro.outputs["Red"], bump_micro.inputs["Height"])
    nt.links.new(bump_macro.outputs["Normal"], bump_micro.inputs["Normal"])
    nt.links.new(bump_micro.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _create_dark_emitter_material(name="EmitterDarkAlloyMat"):
    """Sleek dark charcoal metallic alloy for the 8 superlaser emitter towers & dish ribs."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.075, 0.082, 0.095, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Specular IOR Level"].default_value = 0.65
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 1
    ao.inputs["Distance"].default_value = 2.0
    ao.inputs["Color"].default_value = (0.082, 0.090, 0.105, 1.0)
    nt.links.new(ao.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def _create_emissive_material(name, color, strength=5.0, sample_light=False):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    if not sample_light:
        try:
            mat.cycles.emission_sampling = "NONE"
        except Exception:
            pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1.0)
    em.inputs["Strength"].default_value = float(strength)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def _create_window_material(name="HullWindowGlowMat"):
    """Subtle dark architectural hull alloy with sparse tiny illuminated porthole dots (zero disco blocks!)."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    try:
        mat.cycles.emission_sampling = "NONE"
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.11, 0.118, 0.132, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.78
    bsdf.inputs["Roughness"].default_value = 0.38

    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 1.9
    vor.inputs["Randomness"].default_value = 0.08
    nt.links.new(texcoord.outputs["Object"], vor.inputs["Vector"])

    # Tiny pinpoint dot inside sparse cells only
    dot_mr = nt.nodes.new("ShaderNodeMapRange")
    dot_mr.clamp = True
    dot_mr.inputs["From Min"].default_value = 0.0
    dot_mr.inputs["From Max"].default_value = 0.14
    dot_mr.inputs["To Min"].default_value = 1.0
    dot_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], dot_mr.inputs["Value"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vor.outputs["Color"], sep.inputs["Color"])

    cell_mr = nt.nodes.new("ShaderNodeMapRange")
    cell_mr.clamp = True
    cell_mr.inputs["From Min"].default_value = 0.78
    cell_mr.inputs["From Max"].default_value = 0.80
    cell_mr.inputs["To Min"].default_value = 0.0
    cell_mr.inputs["To Max"].default_value = 3.2
    nt.links.new(sep.outputs["Red"], cell_mr.inputs["Value"])

    mask = nt.nodes.new("ShaderNodeMath")
    mask.operation = "MULTIPLY"
    nt.links.new(dot_mr.outputs["Result"], mask.inputs[0])
    nt.links.new(cell_mr.outputs["Result"], mask.inputs[1])

    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].color = (0.76, 0.88, 1.0, 1.0)
    col_ramp.color_ramp.elements[1].color = (1.0, 0.82, 0.54, 1.0)
    nt.links.new(sep.outputs["Green"], col_ramp.inputs["Fac"])

    nt.links.new(col_ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(mask.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _create_hangar_cone_material(name="HangarVolConeMat", color=(0.52, 0.78, 1.0)):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*color, 1.0)
    vol.inputs["Density"].default_value = 0.012
    vol.inputs["Anisotropy"].default_value = 0.6
    vol.inputs["Emission Color"].default_value = (*color, 1.0)
    vol.inputs["Emission Strength"].default_value = 0.055
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def _set_smooth_by_angle(mesh, angle_deg=32.0):
    """Keep hard mechanical edges razor-sharp (Blender 4.5 safe, no pillow-shaded greebles)."""
    # For mechanical greeble/box meshes, flat shading produces crisp ILM practical-model facets!
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()


def _set_sphere_smooth(mesh):
    """Smooth shading strictly for the curved outer battle station shell."""
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def _station_radius_at_dir(d: Vector, radius=STATION_RADIUS, dish_axis=DISH_AXIS):
    """Compute sculpted radial surface profile including equatorial trench & concave dish recess."""
    d = d.normalized()
    r = radius

    # Equatorial trench recess (deep armored canyon with crisp stepped lip).
    z_dist = abs(d.z * radius)
    if z_dist < TRENCH_HALF_Z:
        t = z_dist / TRENCH_HALF_Z
        if t < 0.72:
            r -= TRENCH_DEPTH
        else:
            # Stepped beveled canyon wall
            wall_t = (1.0 - t) / 0.28
            r -= TRENCH_DEPTH * (wall_t * wall_t * (3.0 - 2.0 * wall_t))

    # Concave parabolic superlaser dish with concentric stepped structural rings.
    cos_a = max(-1.0, min(1.0, d.dot(dish_axis)))
    ang = math.acos(cos_a)
    if ang < DISH_ANGULAR_RADIUS:
        u = ang / DISH_ANGULAR_RADIUS  # 0 at center, 1 at rim
        bowl = DISH_DEPTH * (1.0 - u * u) ** 0.88
        # 6 concentric stepped structural rings
        step = math.floor(u * 7.0) / 7.0
        ring_lip = 1.45 * math.exp(-((u * 7.0 - round(u * 7.0)) * 7.5) ** 2)
        r -= (bowl - ring_lip)
        if u > 0.94:
            # Raised armored dish bezel rim
            r += 2.6 * math.sin(((u - 0.94) / 0.06) * math.pi)
    elif ang < DISH_ANGULAR_RADIUS + math.radians(1.6):
        # Outer rim collar
        rim_t = 1.0 - (ang - DISH_ANGULAR_RADIUS) / math.radians(1.6)
        r += 1.6 * rim_t

    return r


def _build_main_sphere_mesh(name, radius=STATION_RADIUS, dish_axis=DISH_AXIS, segs_u=144, segs_v=72):
    """Build sculpted battle station shell with carved trench & concave dish recess."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs_u, v_segments=segs_v, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized()
        v.co = d * _station_radius_at_dir(d, radius=radius, dish_axis=dish_axis)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    _set_sphere_smooth(mesh)
    return mesh


def _add_oriented_box(bm, center: Vector, u: Vector, v: Vector, n: Vector, sx: float, sy: float, sz: float, mat_idx=0):
    """Append a slightly chamfered box oriented to local tangent basis (u, v, n) directly into bmesh."""
    rot = Matrix((
        (u.x * sx, v.x * sy, n.x * sz, center.x),
        (u.y * sx, v.y * sy, n.y * sz, center.y),
        (u.z * sx, v.z * sy, n.z * sz, center.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=rot)
    verts = ret["verts"]
    for f in {f for vert in verts for f in vert.link_faces}:
        f.material_index = mat_idx
    return verts


def _add_oriented_cylinder(bm, p0: Vector, p1: Vector, r0: float, r1: float, segs=8, mat_idx=0):
    """Append a tapered cylinder between p0 and p1."""
    axis = p1 - p0
    length = axis.length
    if length < 1e-4:
        return []
    n = axis / length
    u, v, n = _basis_from_normal(n)
    mid = (p0 + p1) * 0.5
    rot = Matrix((
        (u.x, v.x, n.x, mid.x),
        (u.y, v.y, n.y, mid.y),
        (u.z, v.z, n.z, mid.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=rot,
    )
    verts = ret["verts"]
    for f in {f for vert in verts for f in vert.link_faces}:
        f.material_index = mat_idx
    return verts


def _build_dish_structure(root, dish_axis, radius, hull_mat, dark_mat, col, strobe_red_mat, strobe_amber_mat):
    """Build concentric stepped dish rings, 8 radial ribs, 8 sleek emitter towers, central well & beacons."""
    u_d, v_d, n_d = _basis_from_normal(dish_axis)
    rim_ang = DISH_ANGULAR_RADIUS
    rim_r = radius * math.sin(rim_ang)
    rim_center = dish_axis * (radius * math.cos(rim_ang))
    focal_point = dish_axis * (radius * math.cos(rim_ang) + 26.5)

    bm = bmesh.new()
    # 1. Central dark focal well housing + collimating baffles
    well_base = dish_axis * (radius - DISH_DEPTH - 2.5)
    well_top = dish_axis * (radius - DISH_DEPTH + 4.8)
    _add_oriented_cylinder(bm, well_base, well_top, 11.5, 8.2, segs=24, mat_idx=1)
    _add_oriented_cylinder(bm, well_top - dish_axis * 1.5, well_top + dish_axis * 2.2, 6.2, 4.4, segs=16, mat_idx=1)

    # 2. Concentric stepped rings carved across the concave bowl
    for ring_i in range(1, 7):
        frac = ring_i / 6.5
        ang = rim_ang * frac
        ring_rad = radius * math.sin(ang)
        r_surf = _station_radius_at_dir(
            (dish_axis * math.cos(ang) + u_d * math.sin(ang)).normalized(),
            radius=radius,
            dish_axis=dish_axis,
        )
        ring_center = dish_axis * (r_surf * math.cos(ang) + 0.35)
        n_segs = 48
        thickness = 1.65 if ring_i % 2 == 0 else 1.15
        height = 1.9 + (0.6 if ring_i == 6 else 0.0)
        for s in range(n_segs):
            a0 = 2.0 * math.pi * s / n_segs
            a1 = 2.0 * math.pi * (s + 1) / n_segs
            am = 0.5 * (a0 + a1)
            seg_len = 2.0 * ring_rad * math.sin(math.pi / n_segs) * 1.04
            rad_dir = (u_d * math.cos(am) + v_d * math.sin(am)).normalized()
            tan_dir = (-u_d * math.sin(am) + v_d * math.cos(am)).normalized()
            pos = ring_center + rad_dir * ring_rad
            _add_oriented_box(bm, pos, tan_dir, rad_dir, dish_axis, seg_len, thickness, height, mat_idx=1)

    # 3. Eight radial structural ribs + sleek tapered dark-metallic emitter towers
    emitter_tips = []
    emitter_bases = []
    beacon_positions = []
    for k in range(8):
        phi = k * (math.pi / 4.0) + math.pi / 8.0
        rad_dir = (u_d * math.cos(phi) + v_d * math.sin(phi)).normalized()
        tan_dir = (-u_d * math.sin(phi) + v_d * math.cos(phi)).normalized()

        # Rib segments hugging concave dish floor
        for step in range(9):
            f0 = 0.14 + 0.86 * (step / 9.0)
            f1 = 0.14 + 0.86 * ((step + 1) / 9.0)
            d0 = (dish_axis * math.cos(rim_ang * f0) + rad_dir * math.sin(rim_ang * f0)).normalized()
            d1 = (dish_axis * math.cos(rim_ang * f1) + rad_dir * math.sin(rim_ang * f1)).normalized()
            p0 = d0 * (_station_radius_at_dir(d0, radius, dish_axis) + 1.1)
            p1 = d1 * (_station_radius_at_dir(d1, radius, dish_axis) + 1.1)
            pm = (p0 + p1) * 0.5
            seg_v = p1 - p0
            seg_n = rad_dir.cross(tan_dir).normalized()
            _add_oriented_box(
                bm,
                pm,
                seg_v.normalized(),
                tan_dir,
                d0,
                seg_v.length * 1.05,
                2.8,
                2.3,
                mat_idx=1,
            )

        # Emitter tower perched on outer rim rib, leaning sleekly toward focal point
        rim_dir = (dish_axis * math.cos(rim_ang * 0.96) + rad_dir * math.sin(rim_ang * 0.96)).normalized()
        base_pos = rim_dir * (_station_radius_at_dir(rim_dir, radius, dish_axis) + 0.5)
        aim = (focal_point - base_pos).normalized()
        tip_pos = base_pos + aim * 16.5
        _add_oriented_box(bm, base_pos + rim_dir * 1.8, rad_dir, tan_dir, rim_dir, 6.2, 5.4, 4.4, mat_idx=0)
        _add_oriented_cylinder(bm, base_pos + aim * 1.0, tip_pos, 2.3, 0.85, segs=8, mat_idx=1)
        # Fine emitter barrel fins
        _add_oriented_box(bm, base_pos + aim * 8.5, aim, tan_dir, rad_dir, 11.0, 0.65, 3.6, mat_idx=1)
        emitter_bases.append(base_pos)
        emitter_tips.append(tip_pos)

        # Perimeter beacons between ribs
        b_phi = phi + math.pi / 8.0
        b_rad = (u_d * math.cos(b_phi) + v_d * math.sin(b_phi)).normalized()
        b_dir = (dish_axis * math.cos(rim_ang * 1.015) + b_rad * math.sin(rim_ang * 1.015)).normalized()
        beacon_positions.append(b_dir * (_station_radius_at_dir(b_dir, radius, dish_axis) + 2.8))

    mesh = bpy.data.meshes.new("DeathStarDishStructure")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth_by_angle(mesh)
    mesh.materials.append(hull_mat)
    mesh.materials.append(dark_mat)
    obj = bpy.data.objects.new("DeathStarDishStructure", mesh)
    obj.parent = root
    col.objects.link(obj)

    # Blinking perimeter strobe beacons
    beacons = []
    for idx, bpos in enumerate(beacon_positions):
        bbm = bmesh.new()
        bmesh.ops.create_icosphere(bbm, subdivisions=2, radius=0.42)
        beacon_mesh = bpy.data.meshes.new(f"DishBeacon_{idx:02d}")
        bbm.to_mesh(beacon_mesh)
        bbm.free()
        beacon_mesh.materials.append(strobe_red_mat if idx % 2 == 0 else strobe_amber_mat)
        bobj = bpy.data.objects.new(f"DishBeacon_{idx:02d}", beacon_mesh)
        bobj.location = bpos
        bobj.parent = root
        col.objects.link(bobj)
        beacons.append(bobj)

    return {
        "dish_center": dish_axis * (radius - DISH_DEPTH),
        "dish_rim_center": rim_center,
        "dish_rim_radius": rim_r,
        "focal_point": focal_point,
        "emitter_bases": emitter_bases,
        "emitter_tips": emitter_tips,
        "beacons": beacons,
    }


def _build_global_greebles(root, radius, dish_axis, hull_mat, dark_mat, win_mat, col, seed=42):
    """Add multi-tier conformal macro armor plates, trench arches, spires, and window clusters."""
    rng = random.Random(seed)
    bm = bmesh.new()

    # Macro curved armor plates & city-sector blocks across the visible hemisphere
    for i in range(620):
        # Stratified fibonacci-like distribution biased toward +Y/+Z/+X hero hemisphere
        theta = rng.uniform(0.0, 2.0 * math.pi)
        z = rng.uniform(-0.88, 0.94)
        xy = math.sqrt(max(0.0, 1.0 - z * z))
        d = Vector((xy * math.cos(theta), xy * math.sin(theta), z)).normalized()

        # Skip inside superlaser dish bowl
        if math.acos(max(-1.0, min(1.0, d.dot(dish_axis)))) < DISH_ANGULAR_RADIUS + math.radians(1.8):
            continue
        # Skip dead center of trench (handled separately with trench arches)
        if abs(d.z * radius) < TRENCH_HALF_Z * 0.85:
            continue

        r_surf = _station_radius_at_dir(d, radius, dish_axis)
        u, v, n = _basis_from_normal(d)
        pos = d * (r_surf + 0.35)
        sx = rng.uniform(6.0, 22.0)
        sy = rng.uniform(5.0, 18.0)
        sz = rng.uniform(0.7, 2.6)
        mat_idx = 0 if rng.random() < 0.78 else 1
        _add_oriented_box(bm, pos, u, v, n, sx, sy, sz, mat_idx=mat_idx)

        # Tier-2 stacked superstructure greebles on ~45% of plates
        if rng.random() < 0.45:
            _add_oriented_box(
                bm,
                pos + u * rng.uniform(-sx * 0.25, sx * 0.25) + v * rng.uniform(-sy * 0.25, sy * 0.25) + n * (sz * 0.75),
                u,
                v,
                n,
                sx * rng.uniform(0.28, 0.52),
                sy * rng.uniform(0.26, 0.48),
                sz * rng.uniform(1.1, 2.1),
                mat_idx=2 if rng.random() < 0.32 else 0,
            )
        # Tall thin sensor spire on ~10% of plates
        if rng.random() < 0.10:
            spire_h = rng.uniform(4.5, 11.0)
            _add_oriented_cylinder(bm, pos + n * sz * 0.4, pos + n * (sz * 0.4 + spire_h), 0.35, 0.08, segs=6, mat_idx=1)

    # Equatorial trench arches, cross-conduits & docking bay window strips
    for k in range(120):
        phi = 2.0 * math.pi * k / 120.0
        d = Vector((math.cos(phi), math.sin(phi), 0.0)).normalized()
        u, v, n = _basis_from_normal(d)
        r_floor = radius - TRENCH_DEPTH
        pos = d * r_floor
        # Trench floor spine conduit
        _add_oriented_box(bm, pos + n * 1.4, u, v, n, 11.0, 2.4, 2.6, mat_idx=1)
        # Cross-ribs & armored buttresses along north/south trench walls
        for side in (-1.0, 1.0):
            wall_pos = d * (r_floor + 4.5) + Vector((0.0, 0.0, side * TRENCH_HALF_Z * 0.68))
            _add_oriented_box(bm, wall_pos, u, v, n, 2.6, 4.2, 8.8, mat_idx=0)
            # Glowing tiny window strip along trench ledge
            if k % 2 == 0:
                win_pos = d * (r_floor + 2.8) + Vector((0.0, 0.0, side * TRENCH_HALF_Z * 0.46))
                _add_oriented_box(bm, win_pos, u, v, n, 8.5, 0.5, 1.4, mat_idx=2)
        if k % 5 == 0:
            # High trench bridge arch
            _add_oriented_box(bm, d * (radius - 1.5), u, v, n, 1.9, TRENCH_HALF_Z * 1.95, 1.7, mat_idx=1)

    mesh = bpy.data.meshes.new("DeathStarGlobalGreebles")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth_by_angle(mesh)
    mesh.materials.append(hull_mat)
    mesh.materials.append(dark_mat)
    mesh.materials.append(win_mat)
    obj = bpy.data.objects.new("DeathStarGlobalGreebles", mesh)
    obj.parent = root
    col.objects.link(obj)
    return obj


def _build_turbolaser_turrets(root, radius, dish_axis, hull_mat, dark_mat, col, frame_start=1, frame_end=288, seed=101):
    """Build chamfered rotating turbolaser turrets scattered across the hero hemisphere."""
    rng = random.Random(seed)
    turrets = []
    for i in range(18):
        phi = rng.uniform(-1.35, 1.35)
        lat = rng.uniform(0.16, 0.92) * (1.0 if rng.random() > 0.32 else -1.0)
        d = Vector((math.cos(lat) * math.sin(phi), math.cos(lat) * math.cos(phi), math.sin(lat))).normalized()
        if math.acos(max(-1.0, min(1.0, d.dot(dish_axis)))) < DISH_ANGULAR_RADIUS + math.radians(5.0):
            continue

        r_surf = _station_radius_at_dir(d, radius, dish_axis)
        t_root = bpy.data.objects.new(f"Turbolaser_{i:02d}", None)
        t_root.location = d * (r_surf + 0.3)
        t_root.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        t_root.parent = root
        col.objects.link(t_root)

        bm = bmesh.new()
        _add_oriented_box(bm, Vector((0, 0, 1.2)), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), 4.6, 5.2, 2.5, mat_idx=0)
        _add_oriented_box(bm, Vector((0, -0.3, 2.4)), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), 3.0, 3.8, 1.4, mat_idx=1)
        # Twin tapered barrels
        for bx in (-0.85, 0.85):
            _add_oriented_cylinder(bm, Vector((bx, 1.4, 1.9)), Vector((bx, 6.2, 2.1)), 0.34, 0.14, segs=8, mat_idx=1)

        mesh = bpy.data.meshes.new(f"TurbolaserMesh_{i:02d}")
        bm.to_mesh(mesh)
        bm.free()
        _set_smooth_by_angle(mesh)
        mesh.materials.append(hull_mat)
        mesh.materials.append(dark_mat)
        head = bpy.data.objects.new(f"TurbolaserHead_{i:02d}", mesh)
        head.parent = t_root
        col.objects.link(head)

        base_yaw = rng.uniform(-0.8, 0.8)
        sweep = rng.uniform(0.35, 0.85) * (1.0 if i % 2 == 0 else -1.0)
        head.rotation_euler = (0.0, 0.0, base_yaw)
        head.keyframe_insert("rotation_euler", frame=frame_start)
        head.rotation_euler = (0.0, 0.0, base_yaw + sweep)
        head.keyframe_insert("rotation_euler", frame=frame_end)
        turrets.append(head)
    return turrets


def build_interceptor_fighter(name="Interceptor", scale=1.0, col=None):
    """Build sleek realistic-scale interceptor fighter (thin hexagonal framed solar wings + spherical pod + ion glint)."""
    col = col or bpy.context.scene.collection
    dark_mat = _create_dark_emitter_material("FighterFrameMat")
    solar_mat = bpy.data.materials.get("FighterSolarMat")
    if solar_mat is None:
        solar_mat = bpy.data.materials.new("FighterSolarMat")
        solar_mat.use_nodes = True
        bsdf = solar_mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.02, 0.028, 0.042, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.65
        bsdf.inputs["Roughness"].default_value = 0.22
    ion_mat = _create_emissive_material("FighterIonExhaust", (0.42, 0.78, 1.0), strength=22.0)

    bm = bmesh.new()
    # Spherical cockpit pod + canopy viewport frame
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.58)
    for f in bm.faces:
        f.material_index = 0

    # Twin thin wing struts
    for sx in (-1.0, 1.0):
        _add_oriented_cylinder(
            bm,
            Vector((sx * 0.42, 0.0, 0.0)),
            Vector((sx * 1.42, 0.0, 0.0)),
            0.13,
            0.10,
            segs=6,
            mat_idx=0,
        )

        # Thin hexagonal solar wing (flat vertical plane in Y-Z at x = +/- 1.45)
        hx = sx * 1.45
        pts = [
            Vector((hx, -0.78, 0.96)),
            Vector((hx, 0.78, 0.96)),
            Vector((hx, 1.32, 0.0)),
            Vector((hx, 0.78, -0.96)),
            Vector((hx, -0.78, -0.96)),
            Vector((hx, -1.32, 0.0)),
        ]
        # Thin beveled solar panel slab
        for s_off in (-0.032, 0.032):
            vs = [bm.verts.new(Vector((p.x + s_off, p.y, p.z))) for p in pts]
            f = bm.faces.new(vs if s_off > 0 else list(reversed(vs)))
            f.material_index = 1
        # Crisp perimeter frame rails & diagonal mullions
        for j in range(6):
            p0 = pts[j]
            p1 = pts[(j + 1) % 6]
            _add_oriented_cylinder(bm, p0, p1, 0.048, 0.048, segs=6, mat_idx=0)
            _add_oriented_cylinder(bm, Vector((hx, 0.0, 0.0)), p0, 0.030, 0.030, segs=5, mat_idx=0)

    # Twin tiny blue-white ion exhaust glints at rear (-Y)
    for ex in (-0.18, 0.18):
        _add_oriented_cylinder(
            bm,
            Vector((ex, -0.52, -0.05)),
            Vector((ex, -0.82, -0.05)),
            0.075,
            0.03,
            segs=6,
            mat_idx=2,
        )

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth_by_angle(mesh)
    mesh.materials.append(dark_mat)
    mesh.materials.append(solar_mat)
    mesh.materials.append(ion_mat)

    obj = bpy.data.objects.new(name, mesh)
    obj.scale = (scale, scale, scale)
    col.objects.link(obj)
    return obj


def _animate_strobe_material(mat, frame_start=1, frame_end=288, period=36, duty=6, base=0.15, peak=16.0, phase=0):
    """Animate clean crisp blinking strobe keyframes on an emission material."""
    em = next((n for n in mat.node_tree.nodes if n.type == "EMISSION"), None)
    if em is None:
        return
    sock = em.inputs["Strength"]
    for f in range(frame_start, frame_end + 1, 2):
        cy = (f + phase) % period
        val = peak if cy < duty else base
        sock.default_value = val
        sock.keyframe_insert("default_value", frame=f)


def build_hull_flyover_patch(root, center_dir: Vector, radius=STATION_RADIUS, patch_angle=math.radians(18.0), col=None, seed=7):
    """Build an ultra-dense conformal ILM greeble patch right beneath Shot 02/03 camera paths."""
    col = col or bpy.context.scene.collection
    hull_mat = _create_hull_material()
    dark_mat = _create_dark_emitter_material()
    win_mat = _create_window_material()
    amber_mat = _create_emissive_material("PatchAmberBeacon", (1.0, 0.45, 0.06), strength=14.0)
    red_mat = _create_emissive_material("PatchRedBeacon", (1.0, 0.09, 0.04), strength=16.0)
    bay_mat = _create_emissive_material("HangarRimGlow", (0.58, 0.84, 1.0), strength=12.0)
    cone_mat = _create_hangar_cone_material()

    u_c, v_c, n_c = _basis_from_normal(center_dir.normalized())
    rng = random.Random(seed)
    bm = bmesh.new()

    # 380 multi-tier conformal machinery boxes, pipes, ridges & lit deck strips
    for i in range(380):
        du = rng.uniform(-patch_angle, patch_angle)
        dv = rng.uniform(-patch_angle * 0.65, patch_angle * 0.65)
        d = (n_c + u_c * math.tan(du) + v_c * math.tan(dv)).normalized()
        r_surf = _station_radius_at_dir(d, radius, DISH_AXIS)
        u, v, n = _basis_from_normal(d)
        pos = d * (r_surf + 0.25)

        sx = rng.uniform(1.8, 7.6)
        sy = rng.uniform(1.6, 6.4)
        sz = rng.uniform(0.5, 2.8)
        _add_oriented_box(bm, pos + n * sz * 0.5, u, v, n, sx, sy, sz, mat_idx=0 if rng.random() < 0.72 else 1)

        if rng.random() < 0.55:
            _add_oriented_box(
                bm,
                pos + n * (sz + 0.55) + u * rng.uniform(-1.0, 1.0),
                u,
                v,
                n,
                sx * 0.46,
                sy * 0.42,
                rng.uniform(0.8, 2.3),
                mat_idx=2 if rng.random() < 0.28 else 1,
            )
        if rng.random() < 0.22:
            # Cylindrical surface coolant conduits / piping
            p0 = pos + n * (sz + 0.25) - u * (sx * 0.85)
            p1 = pos + n * (sz + 0.25) + u * (sx * 0.85)
            _add_oriented_cylinder(bm, p0, p1, 0.22, 0.22, segs=6, mat_idx=1)
        if rng.random() < 0.08:
            _add_oriented_cylinder(bm, pos + n * sz, pos + n * (sz + rng.uniform(3.2, 8.0)), 0.16, 0.04, segs=6, mat_idx=1)

    # 3 recessed illuminated hangar bays with sweeping volumetric floodlight cones
    hangar_cones = []
    for h_idx, (hu, hv) in enumerate([(-0.08, 0.01), (0.04, -0.04), (0.14, 0.03)]):
        d = (n_c + u_c * math.tan(hu) + v_c * math.tan(hv)).normalized()
        r_surf = _station_radius_at_dir(d, radius, DISH_AXIS)
        u, v, n = _basis_from_normal(d)
        pos = d * (r_surf + 0.8)
        # Armored hangar frame + glowing cyan aperture
        _add_oriented_box(bm, pos + n * 1.4, u, v, n, 12.0, 7.2, 3.2, mat_idx=1)
        _add_oriented_box(bm, pos + n * 1.45 + v * 3.55, u, v, n, 9.2, 0.55, 2.0, mat_idx=3)

        cbm = bmesh.new()
        bmesh.ops.create_cone(
            cbm,
            cap_ends=False,
            segments=18,
            radius1=1.0,
            radius2=4.2,
            depth=13.5,
            matrix=Matrix.Translation((0.0, 0.0, 6.75)),
        )
        cmesh = bpy.data.meshes.new(f"HangarCone_{h_idx}")
        cbm.to_mesh(cmesh)
        cbm.free()
        cmesh.materials.append(cone_mat)
        cobj = bpy.data.objects.new(f"HangarCone_{h_idx}", cmesh)
        cobj.location = pos + n * 1.5 + v * 3.6
        cobj.rotation_euler = (v * 0.85 + n * 0.52).normalized().to_track_quat("Z", "Y").to_euler()
        cobj.parent = root
        col.objects.link(cobj)
        hangar_cones.append(cobj)

    mesh = bpy.data.meshes.new("HullFlyoverPatchMesh")
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth_by_angle(mesh)
    mesh.materials.append(hull_mat)
    mesh.materials.append(dark_mat)
    mesh.materials.append(win_mat)
    mesh.materials.append(bay_mat)
    patch_obj = bpy.data.objects.new("HullFlyoverPatch", mesh)
    patch_obj.parent = root
    col.objects.link(patch_obj)

    # Extra surface strobes across the hero patch (pinpoint scale)
    for b_idx in range(16):
        du = rng.uniform(-patch_angle * 0.85, patch_angle * 0.85)
        dv = rng.uniform(-patch_angle * 0.55, patch_angle * 0.55)
        d = (n_c + u_c * math.tan(du) + v_c * math.tan(dv)).normalized()
        r_surf = _station_radius_at_dir(d, radius, DISH_AXIS)
        sbm = bmesh.new()
        bmesh.ops.create_icosphere(sbm, subdivisions=2, radius=0.22)
        smesh = bpy.data.meshes.new(f"PatchStrobe_{b_idx:02d}")
        sbm.to_mesh(smesh)
        sbm.free()
        smesh.materials.append(red_mat if b_idx % 2 == 0 else amber_mat)
        sobj = bpy.data.objects.new(f"PatchStrobe_{b_idx:02d}", smesh)
        sobj.location = d * (r_surf + 3.4)
        sobj.parent = root
        col.objects.link(sobj)

    return patch_obj, hangar_cones


def spawn_interceptor_squadron(
    root,
    center_dir: Vector,
    radius=STATION_RADIUS,
    altitude=18.0,
    count=5,
    frame_start=1,
    frame_end=288,
    arc_angle=math.radians(32.0),
    col=None,
):
    """Spawn a curved-flight patrolling formation of sleek interceptor fighters."""
    col = col or bpy.context.scene.collection
    u, v, n = _basis_from_normal(center_dir.normalized())
    fighters = []
    offsets = [
        (0.0, 0.0, 0.0),
        (-6.2, -4.8, 2.2),
        (6.4, -4.6, -1.6),
        (-12.5, -10.0, 4.1),
        (11.8, -9.4, -3.4),
        (-3.2, -14.2, 6.2),
    ]
    for i in range(min(count, len(offsets))):
        ox, oy, oz = offsets[i]
        fobj = build_interceptor_fighter(name=f"Interceptor_{i:02d}", scale=0.88, col=col)
        fobj.parent = root
        # Smooth curved orbital sweep
        steps = 8
        for s in range(steps + 1):
            t = s / steps
            f = int(round(frame_start + t * (frame_end - frame_start)))
            ang = -arc_angle * 0.5 + arc_angle * t
            dir_t = (n * math.cos(ang) + u * math.sin(ang)).normalized()
            _, v_t, n_t = _basis_from_normal(dir_t)
            tan_t = (n * -math.sin(ang) + u * math.cos(ang)).normalized()
            pos = dir_t * (radius + altitude + oz) + v_t * ox + tan_t * oy
            fobj.location = pos
            # Forward local +Y points along flight tangent `tan_t`
            fobj.rotation_euler = tan_t.to_track_quat("Y", "Z").to_euler()
            fobj.keyframe_insert("location", frame=f)
            fobj.keyframe_insert("rotation_euler", frame=f)
        fighters.append(fobj)
    return fighters


def build_death_star(
    name="DeathStar",
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    scale=1.0,
    radius=STATION_RADIUS,
    include_greebles=True,
    include_turrets=True,
    include_dish=True,
    frame_start=1,
    frame_end=288,
    col=None,
):
    """Build complete modular battle station returning metadata dict for superlaser & shots."""
    col = col or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)
    col.objects.link(root)

    hull_mat = _create_hull_material()
    dark_mat = _create_dark_emitter_material()
    win_mat = _create_window_material()
    strobe_red_mat = _create_emissive_material("StrobeRedMat", (1.0, 0.08, 0.03), strength=14.0)
    strobe_amber_mat = _create_emissive_material("StrobeAmberMat", (1.0, 0.45, 0.05), strength=12.0)

    _animate_strobe_material(strobe_red_mat, frame_start, frame_end, period=34, duty=6, phase=0)
    _animate_strobe_material(strobe_amber_mat, frame_start, frame_end, period=48, duty=10, phase=17)

    shell_mesh = _build_main_sphere_mesh(f"{name}ShellMesh", radius=radius, dish_axis=DISH_AXIS)
    shell_mesh.materials.append(hull_mat)
    shell_obj = bpy.data.objects.new(f"{name}Shell", shell_mesh)
    shell_obj.parent = root
    col.objects.link(shell_obj)

    dish_meta = {}
    if include_dish:
        dish_meta = _build_dish_structure(
            root, DISH_AXIS, radius, hull_mat, dark_mat, col, strobe_red_mat, strobe_amber_mat
        )
    if include_greebles:
        _build_global_greebles(root, radius, DISH_AXIS, hull_mat, dark_mat, win_mat, col)
    turrets = []
    if include_turrets:
        turrets = _build_turbolaser_turrets(
            root, radius, DISH_AXIS, hull_mat, dark_mat, col, frame_start=frame_start, frame_end=frame_end
        )

    return {
        "root": root,
        "shell": shell_obj,
        "radius": radius,
        "dish_axis": DISH_AXIS.copy(),
        "turrets": turrets,
        "strobe_red_mat": strobe_red_mat,
        "strobe_amber_mat": strobe_amber_mat,
        **dish_meta,
    }
