"""Multi-shell photoreal terrestrial world (surface + oceans + cloud deck + Rayleigh-Mie limb)."""

import math
import bpy
import bmesh
from mathutils import Vector

from assets.world_continuity import SUN_DIR


def _create_surface_material(
    name="TerrestrialSurfaceMat",
    sun_dir=SUN_DIR,
    impact_point=Vector((0.0, -1.0, 0.2)),
    impact_progress=0.0,
):
    """Build Shell 1 shader: deep oceans w/ specular glints, sculpted continents, night lights, and impact magma fissures."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.58

    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Normalize Object coords to unit sphere (radius=1.0) so continent/ocean scale is independent of planet radius!
    norm_obj = nt.nodes.new("ShaderNodeVectorMath")
    norm_obj.operation = "NORMALIZE"
    nt.links.new(texcoord.outputs["Object"], norm_obj.inputs[0])

    # Domain-warped FBM continents in unit-sphere coordinates (sweeping landmasses & vast sapphire oceans).
    noise_warp = nt.nodes.new("ShaderNodeTexNoise")
    noise_warp.inputs["Scale"].default_value = 1.35
    noise_warp.inputs["Detail"].default_value = 4.0
    nt.links.new(norm_obj.outputs["Vector"], noise_warp.inputs["Vector"])

    vec_warp = nt.nodes.new("ShaderNodeVectorMath")
    vec_warp.operation = "MULTIPLY_ADD"
    vec_warp.inputs[1].default_value = (0.48, 0.48, 0.48)
    nt.links.new(noise_warp.outputs["Color"], vec_warp.inputs[0])
    nt.links.new(norm_obj.outputs["Vector"], vec_warp.inputs[2])

    noise_cont = nt.nodes.new("ShaderNodeTexNoise")
    noise_cont.noise_type = "FBM"
    noise_cont.inputs["Scale"].default_value = 1.65
    noise_cont.inputs["Detail"].default_value = 7.0
    noise_cont.inputs["Roughness"].default_value = 0.56
    nt.links.new(vec_warp.outputs["Vector"], noise_cont.inputs["Vector"])

    noise_detail = nt.nodes.new("ShaderNodeTexNoise")
    noise_detail.noise_type = "MULTIFRACTAL"
    noise_detail.inputs["Scale"].default_value = 14.0
    noise_detail.inputs["Detail"].default_value = 5.0
    noise_detail.inputs["Roughness"].default_value = 0.58
    nt.links.new(norm_obj.outputs["Vector"], noise_detail.inputs["Vector"])

    # Ocean vs Land mask (land > 0.53 -> ~62% ocean, ~38% sculpted continents!)
    land_mask = nt.nodes.new("ShaderNodeMapRange")
    land_mask.clamp = True
    land_mask.inputs["From Min"].default_value = 0.520
    land_mask.inputs["From Max"].default_value = 0.545
    nt.links.new(noise_cont.outputs["Fac"], land_mask.inputs["Value"])

    # Ocean bathymetry color (deep navy-sapphire -> coastal turquoise shelf)
    ocean_ramp = nt.nodes.new("ShaderNodeValToRGB")
    oe = ocean_ramp.color_ramp.elements
    oe[0].position = 0.30
    oe[0].color = (0.004, 0.022, 0.075, 1.0)
    oe[1].position = 0.525
    oe[1].color = (0.016, 0.165, 0.255, 1.0)
    nt.links.new(noise_cont.outputs["Fac"], ocean_ramp.inputs["Fac"])

    # Continent biome color (emerald lowlands -> warm ochre desert -> highland stone -> snow peaks)
    land_ramp = nt.nodes.new("ShaderNodeValToRGB")
    le = land_ramp.color_ramp.elements
    le[0].position = 0.52
    le[0].color = (0.058, 0.105, 0.042, 1.0)
    le[1].position = 0.80
    le[1].color = (0.76, 0.78, 0.80, 1.0)
    l_arid = land_ramp.color_ramp.elements.new(0.63)
    l_arid.color = (0.28, 0.21, 0.105, 1.0)
    l_rock = land_ramp.color_ramp.elements.new(0.72)
    l_rock.color = (0.16, 0.135, 0.11, 1.0)
    nt.links.new(noise_cont.outputs["Fac"], land_ramp.inputs["Fac"])

    # Mix Ocean & Land albedo
    base_mix = nt.nodes.new("ShaderNodeMix")
    base_mix.data_type = "RGBA"
    nt.links.new(land_mask.outputs["Result"], base_mix.inputs["Factor"])
    nt.links.new(ocean_ramp.outputs["Color"], base_mix.inputs["A"])
    nt.links.new(land_ramp.outputs["Color"], base_mix.inputs["B"])
    nt.links.new(base_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Sharp solar specular glint on oceans (0.10), matte continents (0.80)
    rough_mr = nt.nodes.new("ShaderNodeMapRange")
    rough_mr.clamp = True
    rough_mr.inputs["From Min"].default_value = 0.0
    rough_mr.inputs["From Max"].default_value = 1.0
    rough_mr.inputs["To Min"].default_value = 0.10
    rough_mr.inputs["To Max"].default_value = 0.80
    nt.links.new(land_mask.outputs["Result"], rough_mr.inputs["Value"])
    nt.links.new(rough_mr.outputs["Result"], bsdf.inputs["Roughness"])

    # Micro ocean ripple + mountain ridge bump masked cleanly to continents
    bump_ocean = nt.nodes.new("ShaderNodeBump")
    bump_ocean.inputs["Strength"].default_value = 0.03
    bump_ocean.inputs["Distance"].default_value = 0.02
    nt.links.new(noise_detail.outputs["Fac"], bump_ocean.inputs["Height"])

    bump_land_str = nt.nodes.new("ShaderNodeMath")
    bump_land_str.operation = "MULTIPLY"
    bump_land_str.inputs[1].default_value = 0.45
    nt.links.new(land_mask.outputs["Result"], bump_land_str.inputs[0])

    bump_land = nt.nodes.new("ShaderNodeBump")
    nt.links.new(bump_land_str.outputs["Value"], bump_land.inputs["Strength"])
    bump_land.inputs["Distance"].default_value = 0.18
    nt.links.new(noise_cont.outputs["Fac"], bump_land.inputs["Height"])
    nt.links.new(bump_ocean.outputs["Normal"], bump_land.inputs["Normal"])
    nt.links.new(bump_land.outputs["Normal"], bsdf.inputs["Normal"])

    # Night-side subtle warm city light clusters + dynamic impact magma fissure channels!
    impact_val = nt.nodes.new("ShaderNodeValue")
    impact_val.name = "impact_progress"
    impact_val.outputs[0].default_value = float(impact_progress)

    imp_vec = nt.nodes.new("ShaderNodeCombineXYZ")
    ip = Vector(impact_point).normalized()
    imp_vec.inputs["X"].default_value = ip.x
    imp_vec.inputs["Y"].default_value = ip.y
    imp_vec.inputs["Z"].default_value = ip.z

    dist_imp = nt.nodes.new("ShaderNodeVectorMath")
    dist_imp.operation = "DISTANCE"
    nt.links.new(norm_obj.outputs["Vector"], dist_imp.inputs[0])
    nt.links.new(imp_vec.outputs["Vector"], dist_imp.inputs[1])

    rad_mul = nt.nodes.new("ShaderNodeMath")
    rad_mul.operation = "MULTIPLY"
    rad_mul.inputs[1].default_value = 2.15
    nt.links.new(impact_val.outputs[0], rad_mul.inputs[0])

    spread = nt.nodes.new("ShaderNodeMath")
    spread.operation = "SUBTRACT"
    nt.links.new(rad_mul.outputs["Value"], spread.inputs[0])
    nt.links.new(dist_imp.outputs["Value"], spread.inputs[1])

    spread_mask = nt.nodes.new("ShaderNodeMapRange")
    spread_mask.clamp = True
    spread_mask.inputs["From Min"].default_value = -0.05
    spread_mask.inputs["From Max"].default_value = 0.25
    nt.links.new(spread.outputs["Value"], spread_mask.inputs["Value"])

    # Voronoi tectonic magma fault lines (thin irregular veins, NOT thick uniform cells)
    vor_crack = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_crack.feature = "DISTANCE_TO_EDGE"
    vor_crack.inputs["Scale"].default_value = 7.5
    vor_crack.inputs["Randomness"].default_value = 0.96
    nt.links.new(vec_warp.outputs["Vector"], vor_crack.inputs["Vector"])

    crack_mr = nt.nodes.new("ShaderNodeMapRange")
    crack_mr.clamp = True
    crack_mr.inputs["From Min"].default_value = 0.0
    crack_mr.inputs["From Max"].default_value = 0.022
    crack_mr.inputs["To Min"].default_value = 1.0
    crack_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(vor_crack.outputs["Distance"], crack_mr.inputs["Value"])

    # Break up crack intensity naturally using noise_detail
    crack_mod = nt.nodes.new("ShaderNodeMath")
    crack_mod.operation = "MULTIPLY"
    nt.links.new(crack_mr.outputs["Result"], crack_mod.inputs[0])
    nt.links.new(noise_detail.outputs["Fac"], crack_mod.inputs[1])

    core_mr = nt.nodes.new("ShaderNodeMapRange")
    core_mr.clamp = True
    core_mr.inputs["From Min"].default_value = 0.0
    core_mr.inputs["From Max"].default_value = 0.44
    core_mr.inputs["To Min"].default_value = 1.0
    core_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(dist_imp.outputs["Value"], core_mr.inputs["Value"])

    core_on = nt.nodes.new("ShaderNodeMath")
    core_on.operation = "MULTIPLY"
    nt.links.new(core_mr.outputs["Result"], core_on.inputs[0])
    nt.links.new(impact_val.outputs[0], core_on.inputs[1])

    fissure_pow = nt.nodes.new("ShaderNodeMath")
    fissure_pow.operation = "MULTIPLY"
    nt.links.new(crack_mod.outputs["Value"], fissure_pow.inputs[0])
    nt.links.new(spread_mask.outputs["Result"], fissure_pow.inputs[1])

    magma_fac = nt.nodes.new("ShaderNodeMath")
    magma_fac.operation = "MAXIMUM"
    nt.links.new(fissure_pow.outputs["Value"], magma_fac.inputs[0])
    nt.links.new(core_on.outputs["Value"], magma_fac.inputs[1])

    magma_ramp = nt.nodes.new("ShaderNodeValToRGB")
    me = magma_ramp.color_ramp.elements
    me[0].position = 0.0
    me[0].color = (0.0, 0.0, 0.0, 1.0)
    me[1].position = 0.92
    me[1].color = (1.0, 0.96, 0.72, 1.0)
    m_org = magma_ramp.color_ramp.elements.new(0.45)
    m_org.color = (1.0, 0.24, 0.03, 1.0)
    nt.links.new(magma_fac.outputs["Value"], magma_ramp.inputs["Fac"])

    # Night-side crisp pinpoint city clusters (on unit-sphere coords, ONLY on land, masked by continent region noise)
    sun_dot = nt.nodes.new("ShaderNodeVectorMath")
    sun_dot.operation = "DOT_PRODUCT"
    nt.links.new(geom.outputs["Normal"], sun_dot.inputs[0])
    sun_dot.inputs[1].default_value = tuple(Vector(sun_dir).normalized())

    night_mr = nt.nodes.new("ShaderNodeMapRange")
    night_mr.clamp = True
    night_mr.inputs["From Min"].default_value = -0.22
    night_mr.inputs["From Max"].default_value = 0.02
    night_mr.inputs["To Min"].default_value = 1.0
    night_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(sun_dot.outputs["Value"], night_mr.inputs["Value"])

    city_vor = nt.nodes.new("ShaderNodeTexVoronoi")
    city_vor.inputs["Scale"].default_value = 72.0
    nt.links.new(norm_obj.outputs["Vector"], city_vor.inputs["Vector"])
    city_mr = nt.nodes.new("ShaderNodeMapRange")
    city_mr.clamp = True
    city_mr.inputs["From Min"].default_value = 0.0
    city_mr.inputs["From Max"].default_value = 0.16
    city_mr.inputs["To Min"].default_value = 1.0
    city_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(city_vor.outputs["Distance"], city_mr.inputs["Value"])

    city_mul1 = nt.nodes.new("ShaderNodeMath")
    city_mul1.operation = "MULTIPLY"
    nt.links.new(night_mr.outputs["Result"], city_mul1.inputs[0])
    nt.links.new(land_mask.outputs["Result"], city_mul1.inputs[1])
    city_mul2 = nt.nodes.new("ShaderNodeMath")
    city_mul2.operation = "MULTIPLY"
    nt.links.new(city_mul1.outputs["Value"], city_mul2.inputs[0])
    nt.links.new(city_mr.outputs["Result"], city_mul2.inputs[1])

    em_col_mix = nt.nodes.new("ShaderNodeMix")
    em_col_mix.data_type = "RGBA"
    em_col_mix.inputs["A"].default_value = (1.0, 0.78, 0.42, 1.0)
    nt.links.new(magma_fac.outputs["Value"], em_col_mix.inputs["Factor"])
    nt.links.new(magma_ramp.outputs["Color"], em_col_mix.inputs["B"])

    magma_str = nt.nodes.new("ShaderNodeMath")
    magma_str.operation = "MULTIPLY"
    magma_str.inputs[1].default_value = 34.0
    nt.links.new(magma_fac.outputs["Value"], magma_str.inputs[0])

    city_str = nt.nodes.new("ShaderNodeMath")
    city_str.operation = "MULTIPLY"
    city_str.inputs[1].default_value = 0.85
    nt.links.new(city_mul2.outputs["Value"], city_str.inputs[0])

    tot_em = nt.nodes.new("ShaderNodeMath")
    tot_em.operation = "ADD"
    nt.links.new(magma_str.outputs["Value"], tot_em.inputs[0])
    nt.links.new(city_str.outputs["Value"], tot_em.inputs[1])

    nt.links.new(em_col_mix.outputs["Result"], bsdf.inputs["Emission Color"])
    nt.links.new(tot_em.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, impact_val


def _create_cloud_deck_material(name="PlanetCloudsMat", impact_point=Vector((0.0, -1.0, 0.2))):
    """Shell 2: swirling multi-layer translucent white cloud deck casting soft shadows onto oceans."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.95, 0.97, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.10

    texcoord = nt.nodes.new("ShaderNodeTexCoord")

    # Normalize to unit sphere so cloud weather bands & cyclones scale identically at any radius!
    norm_obj = nt.nodes.new("ShaderNodeVectorMath")
    norm_obj.operation = "NORMALIZE"
    nt.links.new(texcoord.outputs["Object"], norm_obj.inputs[0])

    # Domain-warped cyclonic swirl
    warp = nt.nodes.new("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 2.1
    warp.inputs["Detail"].default_value = 5.0
    nt.links.new(norm_obj.outputs["Vector"], warp.inputs["Vector"])

    vec_mix = nt.nodes.new("ShaderNodeVectorMath")
    vec_mix.operation = "MULTIPLY_ADD"
    vec_mix.inputs[1].default_value = (0.65, 0.65, 0.65)
    nt.links.new(warp.outputs["Color"], vec_mix.inputs[0])
    nt.links.new(norm_obj.outputs["Vector"], vec_mix.inputs[2])

    # Slightly stretch along Z for natural zonal trade-wind bands
    z_map = nt.nodes.new("ShaderNodeMapping")
    z_map.inputs["Scale"].default_value = (1.15, 1.15, 2.2)
    nt.links.new(vec_mix.outputs["Vector"], z_map.inputs["Vector"])

    clouds = nt.nodes.new("ShaderNodeTexNoise")
    clouds.noise_type = "FBM"
    clouds.inputs["Scale"].default_value = 2.85
    clouds.inputs["Detail"].default_value = 7.0
    clouds.inputs["Roughness"].default_value = 0.56
    nt.links.new(z_map.outputs["Vector"], clouds.inputs["Vector"])

    alpha_mr = nt.nodes.new("ShaderNodeMapRange")
    alpha_mr.clamp = True
    alpha_mr.inputs["From Min"].default_value = 0.52
    alpha_mr.inputs["From Max"].default_value = 0.72
    alpha_mr.inputs["To Min"].default_value = 0.0
    alpha_mr.inputs["To Max"].default_value = 0.88
    nt.links.new(clouds.outputs["Fac"], alpha_mr.inputs["Value"])

    # Impact blast clears clouds around ground zero
    impact_val = nt.nodes.new("ShaderNodeValue")
    impact_val.name = "cloud_impact_progress"
    impact_val.outputs[0].default_value = 0.0

    imp_vec = nt.nodes.new("ShaderNodeCombineXYZ")
    ip = Vector(impact_point).normalized()
    imp_vec.inputs["X"].default_value = ip.x
    imp_vec.inputs["Y"].default_value = ip.y
    imp_vec.inputs["Z"].default_value = ip.z

    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    nt.links.new(norm_obj.outputs["Vector"], dist.inputs[0])
    nt.links.new(imp_vec.outputs["Vector"], dist.inputs[1])

    clear_r = nt.nodes.new("ShaderNodeMath")
    clear_r.operation = "MULTIPLY"
    clear_r.inputs[1].default_value = 1.65
    nt.links.new(impact_val.outputs[0], clear_r.inputs[0])

    clear_sub = nt.nodes.new("ShaderNodeMath")
    clear_sub.operation = "SUBTRACT"
    nt.links.new(dist.outputs["Value"], clear_sub.inputs[0])
    nt.links.new(clear_r.outputs["Value"], clear_sub.inputs[1])

    clear_mr = nt.nodes.new("ShaderNodeMapRange")
    clear_mr.clamp = True
    clear_mr.inputs["From Min"].default_value = -0.08
    clear_mr.inputs["From Max"].default_value = 0.14
    nt.links.new(clear_sub.outputs["Value"], clear_mr.inputs["Value"])

    alpha_final = nt.nodes.new("ShaderNodeMath")
    alpha_final.operation = "MULTIPLY"
    nt.links.new(alpha_mr.outputs["Result"], alpha_final.inputs[0])
    nt.links.new(clear_mr.outputs["Result"], alpha_final.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.06
    nt.links.new(clouds.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(alpha_final.outputs["Value"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, impact_val


def _create_atmosphere_material(name="PlanetAtmosphereMat", sun_dir=SUN_DIR):
    """Shell 3: crisp sunlit Fresnel Rayleigh-Mie ice-blue atmospheric limb glow (zero halo on night side)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.28

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sun_dot = nt.nodes.new("ShaderNodeVectorMath")
    sun_dot.operation = "DOT_PRODUCT"
    nt.links.new(geom.outputs["Normal"], sun_dot.inputs[0])
    sun_dot.inputs[1].default_value = tuple(Vector(sun_dir).normalized())

    # Strictly fade atmospheric limb glow to zero on the dark side
    sun_mr = nt.nodes.new("ShaderNodeMapRange")
    sun_mr.clamp = True
    sun_mr.inputs["From Min"].default_value = -0.05
    sun_mr.inputs["From Max"].default_value = 0.42
    nt.links.new(sun_dot.outputs["Value"], sun_mr.inputs["Value"])

    # Soft physical limb scatter: peak gently around Facing=0.72, feather smoothly to 0 at extreme edge
    rim_in = nt.nodes.new("ShaderNodeMapRange")
    rim_in.clamp = True
    rim_in.inputs["From Min"].default_value = 0.35
    rim_in.inputs["From Max"].default_value = 0.78
    nt.links.new(lw.outputs["Facing"], rim_in.inputs["Value"])

    rim_pow = nt.nodes.new("ShaderNodeMath")
    rim_pow.operation = "POWER"
    rim_pow.inputs[1].default_value = 2.6
    nt.links.new(rim_in.outputs["Result"], rim_pow.inputs[0])

    rim_edge_fade = nt.nodes.new("ShaderNodeMapRange")
    rim_edge_fade.clamp = True
    rim_edge_fade.inputs["From Min"].default_value = 0.76
    rim_edge_fade.inputs["From Max"].default_value = 0.99
    rim_edge_fade.inputs["To Min"].default_value = 1.0
    rim_edge_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(lw.outputs["Facing"], rim_edge_fade.inputs["Value"])

    fac_1 = nt.nodes.new("ShaderNodeMath")
    fac_1.operation = "MULTIPLY"
    nt.links.new(rim_pow.outputs["Value"], fac_1.inputs[0])
    nt.links.new(rim_edge_fade.outputs["Result"], fac_1.inputs[1])

    fac_2 = nt.nodes.new("ShaderNodeMath")
    fac_2.operation = "MULTIPLY"
    nt.links.new(fac_1.outputs["Value"], fac_2.inputs[0])
    nt.links.new(sun_mr.outputs["Result"], fac_2.inputs[1])

    atmo_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ae = atmo_ramp.color_ramp.elements
    ae[0].position = 0.0
    ae[0].color = (0.78, 0.48, 0.32, 1.0)
    ae[1].position = 0.42
    ae[1].color = (0.20, 0.56, 1.0, 1.0)
    nt.links.new(sun_mr.outputs["Result"], atmo_ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(atmo_ramp.outputs["Color"], em.inputs["Color"])
    em_str = nt.nodes.new("ShaderNodeMath")
    em_str.operation = "MULTIPLY"
    em_str.inputs[1].default_value = 2.6
    nt.links.new(fac_2.outputs["Value"], em_str.inputs[0])
    nt.links.new(em_str.outputs["Value"], em.inputs["Strength"])

    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(trans.outputs["BSDF"], add.inputs[0])
    nt.links.new(em.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    return mat


def _build_uv_sphere(name, radius, u_segs=96, v_segs=48, mat=None, parent=None, col=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u_segs, v_segments=v_segs, radius=radius)
    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    if mat:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    if parent:
        obj.parent = parent
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def build_planet(
    name="TargetPlanet",
    location=(0.0, 0.0, 0.0),
    radius=120.0,
    sun_dir=SUN_DIR,
    impact_point=Vector((-0.85, -0.45, 0.18)),
    impact_progress=0.0,
    col=None,
):
    """Build 3-shell terrestrial world with animated impact_progress controller."""
    col = col or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    col.objects.link(root)

    surf_mat, surf_imp = _create_surface_material(
        f"{name}_SurfaceMat", sun_dir=sun_dir, impact_point=impact_point, impact_progress=impact_progress
    )
    cloud_mat, cloud_imp = _create_cloud_deck_material(f"{name}_CloudMat", impact_point=impact_point)
    atmo_mat = _create_atmosphere_material(f"{name}_AtmoMat", sun_dir=sun_dir)

    surface = _build_uv_sphere(f"{name}_Surface", radius, u_segs=112, v_segs=56, mat=surf_mat, parent=root, col=col)
    clouds = _build_uv_sphere(f"{name}_Clouds", radius * 1.012, u_segs=96, v_segs=48, mat=cloud_mat, parent=root, col=col)
    atmo = _build_uv_sphere(f"{name}_Atmosphere", radius * 1.038, u_segs=80, v_segs=40, mat=atmo_mat, parent=root, col=col)

    # Atmosphere shell must not cast shadows onto clouds/oceans.
    atmo.visible_shadow = False

    def keyframe_impact(frame, value):
        surf_imp.outputs[0].default_value = float(value)
        surf_imp.outputs[0].keyframe_insert("default_value", frame=int(frame))
        cloud_imp.outputs[0].default_value = float(value)
        cloud_imp.outputs[0].keyframe_insert("default_value", frame=int(frame))

    def set_hidden(hidden: bool):
        for o in (root, surface, clouds, atmo):
            o.hide_render = hidden
            o.hide_viewport = hidden

    return {
        "root": root,
        "surface": surface,
        "clouds": clouds,
        "atmosphere": atmo,
        "radius": radius,
        "impact_nodes": (surf_imp, cloud_imp),
        "keyframe_impact": keyframe_impact,
        "set_hidden": set_hidden,
    }
