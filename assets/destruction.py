"""Planetary fracture, 3D Blackbody fireball, jagged asteroid debris, and razor-thin planar shockwave."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix


def _create_crust_outer_material(name="FracturedCrustOuterMat"):
    """Scorched continental/oceanic crust top surface for beveled tectonic shards."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_type = "MULTIFRACTAL"
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 9.0
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.045, 0.040, 0.036, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.20, 0.16, 0.11, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.65
    bump.inputs["Distance"].default_value = 0.35
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _create_molten_inner_material(name="MoltenInnerCrustMat", strength=26.0):
    """Incandescent cracked white-orange magma inner faces for fractured crust plates."""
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
    bsdf.inputs["Base Color"].default_value = (0.025, 0.018, 0.014, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78

    tex = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_type = "FBM"
    noise.inputs["Scale"].default_value = 0.42
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    re = ramp.color_ramp.elements
    re[0].position = 0.24
    re[0].color = (0.06, 0.01, 0.002, 1.0)
    re[1].position = 0.76
    re[1].color = (1.0, 0.94, 0.68, 1.0)
    mid = ramp.color_ramp.elements.new(0.50)
    mid.color = (1.0, 0.28, 0.025, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

    em_mr = nt.nodes.new("ShaderNodeMapRange")
    em_mr.clamp = True
    em_mr.inputs["From Min"].default_value = 0.22
    em_mr.inputs["From Max"].default_value = 0.78
    em_mr.inputs["To Min"].default_value = 1.5
    em_mr.inputs["To Max"].default_value = float(strength)
    nt.links.new(noise.outputs["Fac"], em_mr.inputs["Value"])

    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(em_mr.outputs["Result"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _create_ember_asteroid_material(name="EmberAsteroidMat", emission_strength=11.0):
    """Dark volcanic basalt asteroid shader with cooling incandescent ember cracks."""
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
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.35

    tex = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_type = "MULTIFRACTAL"
    noise.inputs["Scale"].default_value = 2.6
    noise.inputs["Detail"].default_value = 9.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 3.2
    vor.inputs["Randomness"].default_value = 0.90
    nt.links.new(tex.outputs["Object"], vor.inputs["Vector"])

    rock_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rock_ramp.color_ramp.elements[0].position = 0.22
    rock_ramp.color_ramp.elements[0].color = (0.024, 0.022, 0.021, 1.0)
    rock_ramp.color_ramp.elements[1].position = 0.85
    rock_ramp.color_ramp.elements[1].color = (0.135, 0.120, 0.108, 1.0)
    nt.links.new(noise.outputs["Fac"], rock_ramp.inputs["Fac"])
    nt.links.new(rock_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Very sparse cooling ember seams (97% dark rough basalt rock, occasional deep glowing fractures)
    crack_mr = nt.nodes.new("ShaderNodeMapRange")
    crack_mr.clamp = True
    crack_mr.inputs["From Min"].default_value = 0.0
    crack_mr.inputs["From Max"].default_value = 0.012
    crack_mr.inputs["To Min"].default_value = 1.0
    crack_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], crack_mr.inputs["Value"])

    ember_mask = nt.nodes.new("ShaderNodeMapRange")
    ember_mask.clamp = True
    ember_mask.inputs["From Min"].default_value = 0.64
    ember_mask.inputs["From Max"].default_value = 0.80
    nt.links.new(noise.outputs["Fac"], ember_mask.inputs["Value"])

    crack_masked = nt.nodes.new("ShaderNodeMath")
    crack_masked.operation = "MULTIPLY"
    nt.links.new(crack_mr.outputs["Result"], crack_masked.inputs[0])
    nt.links.new(ember_mask.outputs["Result"], crack_masked.inputs[1])

    em_ramp = nt.nodes.new("ShaderNodeValToRGB")
    em_ramp.color_ramp.elements[0].color = (0.75, 0.06, 0.005, 1.0)
    em_ramp.color_ramp.elements[1].color = (1.0, 0.28, 0.03, 1.0)
    nt.links.new(noise.outputs["Fac"], em_ramp.inputs["Fac"])

    em_str = nt.nodes.new("ShaderNodeMath")
    em_str.operation = "MULTIPLY"
    em_str.inputs[1].default_value = float(emission_strength)
    nt.links.new(crack_masked.outputs["Value"], em_str.inputs[0])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.82
    bump.inputs["Distance"].default_value = 0.25
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(em_ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(em_str.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, em_str.inputs[1]


def _create_blackbody_fireball_material(name="BlackbodyFireballMat"):
    """True 3D multi-octave Principled Volume Blackbody fireball (12,000K white -> 3,800K orange -> dark ash)."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.10, 0.08, 0.07, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.25

    tex = nt.nodes.new("ShaderNodeTexCoord")

    # Radial distance from sphere center (Object coords normalized to radius=1.0).
    length = nt.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    nt.links.new(tex.outputs["Object"], length.inputs[0])

    # Billowing multi-octave turbulence distorting the radius.
    noise_big = nt.nodes.new("ShaderNodeTexNoise")
    noise_big.noise_type = "FBM"
    noise_big.inputs["Scale"].default_value = 3.1
    noise_big.inputs["Detail"].default_value = 6.0
    noise_big.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex.outputs["Object"], noise_big.inputs["Vector"])

    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.noise_type = "MULTIFRACTAL"
    noise_fine.inputs["Scale"].default_value = 6.8
    noise_fine.inputs["Detail"].default_value = 5.0
    nt.links.new(tex.outputs["Object"], noise_fine.inputs["Vector"])

    # Push radius organically outward/inward with turbulence
    turb_mr = nt.nodes.new("ShaderNodeMapRange")
    turb_mr.clamp = False
    turb_mr.inputs["From Min"].default_value = 0.25
    turb_mr.inputs["From Max"].default_value = 0.78
    turb_mr.inputs["To Min"].default_value = -0.32
    turb_mr.inputs["To Max"].default_value = 0.32
    nt.links.new(noise_big.outputs["Fac"], turb_mr.inputs["Value"])

    eff_r = nt.nodes.new("ShaderNodeMath")
    eff_r.operation = "ADD"
    nt.links.new(length.outputs["Value"], eff_r.inputs[0])
    nt.links.new(turb_mr.outputs["Result"], eff_r.inputs[1])

    # Hard spherical fade to zero near boundary (0.94) -> zero visible shell edges!
    bound_fade = nt.nodes.new("ShaderNodeMapRange")
    bound_fade.clamp = True
    bound_fade.inputs["From Min"].default_value = 0.36
    bound_fade.inputs["From Max"].default_value = 0.94
    bound_fade.inputs["To Min"].default_value = 1.0
    bound_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(eff_r.outputs["Value"], bound_fade.inputs["Value"])

    # Crisp billowing dark soot & plasma clumps
    clump_mr = nt.nodes.new("ShaderNodeMapRange")
    clump_mr.clamp = True
    clump_mr.inputs["From Min"].default_value = 0.32
    clump_mr.inputs["From Max"].default_value = 0.78
    nt.links.new(noise_fine.outputs["Fac"], clump_mr.inputs["Value"])

    dens_mul = nt.nodes.new("ShaderNodeMath")
    dens_mul.operation = "MULTIPLY"
    nt.links.new(bound_fade.outputs["Result"], dens_mul.inputs[0])
    nt.links.new(clump_mr.outputs["Result"], dens_mul.inputs[1])

    dens_scale = nt.nodes.new("ShaderNodeMath")
    dens_scale.operation = "MULTIPLY"
    dens_scale.inputs[1].default_value = 1.45
    nt.links.new(dens_mul.outputs["Value"], dens_scale.inputs[0])
    nt.links.new(dens_scale.outputs["Value"], vol.inputs["Density"])

    # Temperature profile: 9,000K white-hot core -> 3,200K rich amber-orange -> dark ash
    temp_mr = nt.nodes.new("ShaderNodeMapRange")
    temp_mr.clamp = True
    temp_mr.inputs["From Min"].default_value = 0.10
    temp_mr.inputs["From Max"].default_value = 0.72
    temp_mr.inputs["To Min"].default_value = 9200.0
    temp_mr.inputs["To Max"].default_value = 500.0
    nt.links.new(eff_r.outputs["Value"], temp_mr.inputs["Value"])
    nt.links.new(temp_mr.outputs["Result"], vol.inputs["Temperature"])

    bb_val = nt.nodes.new("ShaderNodeValue")
    bb_val.name = "blackbody_intensity"
    bb_val.outputs[0].default_value = 2.6
    nt.links.new(bb_val.outputs[0], vol.inputs["Blackbody Intensity"])

    em_mr = nt.nodes.new("ShaderNodeMapRange")
    em_mr.clamp = True
    em_mr.inputs["From Min"].default_value = 0.0
    em_mr.inputs["From Max"].default_value = 0.50
    em_mr.inputs["To Min"].default_value = 1.2
    em_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(eff_r.outputs["Value"], em_mr.inputs["Value"])
    vol.inputs["Emission Color"].default_value = (1.0, 0.36, 0.06, 1.0)
    nt.links.new(em_mr.outputs["Result"], vol.inputs["Emission Strength"])

    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat, bb_val.outputs[0]


def _create_shockwave_material(name="PlanarShockwaveMat"):
    """Razor-thin warm white-amber luminous plasma ring (NEVER thick blurry cyan)."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexCoord")

    # Compute radial distance in XY plane of disc (unit radius = 1.0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex.outputs["Object"], sep.inputs["Vector"])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
    r_len = nt.nodes.new("ShaderNodeVectorMath")
    r_len.operation = "LENGTH"
    nt.links.new(comb.outputs["Vector"], r_len.inputs[0])

    # Crisp radial wispy breakup
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_type = "FBM"
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])

    # Tight bright ring between r = 0.68 and r = 0.96, razor-bright peak at r = 0.88
    in_fade = nt.nodes.new("ShaderNodeMapRange")
    in_fade.clamp = True
    in_fade.inputs["From Min"].default_value = 0.38
    in_fade.inputs["From Max"].default_value = 0.86
    nt.links.new(r_len.outputs["Value"], in_fade.inputs["Value"])

    out_fade = nt.nodes.new("ShaderNodeMapRange")
    out_fade.clamp = True
    out_fade.inputs["From Min"].default_value = 0.89
    out_fade.inputs["From Max"].default_value = 0.995
    out_fade.inputs["To Min"].default_value = 1.0
    out_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(r_len.outputs["Value"], out_fade.inputs["Value"])

    ring_base = nt.nodes.new("ShaderNodeMath")
    ring_base.operation = "MULTIPLY"
    nt.links.new(in_fade.outputs["Result"], ring_base.inputs[0])
    nt.links.new(out_fade.outputs["Result"], ring_base.inputs[1])

    ring_sharp = nt.nodes.new("ShaderNodeMath")
    ring_sharp.operation = "POWER"
    ring_sharp.inputs[1].default_value = 2.1
    nt.links.new(ring_base.outputs["Value"], ring_sharp.inputs[0])

    wisp_mr = nt.nodes.new("ShaderNodeMapRange")
    wisp_mr.clamp = True
    wisp_mr.inputs["From Min"].default_value = 0.25
    wisp_mr.inputs["From Max"].default_value = 0.82
    wisp_mr.inputs["To Min"].default_value = 0.28
    wisp_mr.inputs["To Max"].default_value = 1.0
    nt.links.new(noise.outputs["Fac"], wisp_mr.inputs["Value"])

    ring_alpha = nt.nodes.new("ShaderNodeMath")
    ring_alpha.operation = "MULTIPLY"
    nt.links.new(ring_sharp.outputs["Value"], ring_alpha.inputs[0])
    nt.links.new(wisp_mr.outputs["Result"], ring_alpha.inputs[1])

    # Warm white-gold core -> amber-orange outer fringe
    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ce = col_ramp.color_ramp.elements
    ce[0].position = 0.15
    ce[0].color = (1.0, 0.36, 0.08, 1.0)
    ce[1].position = 0.82
    ce[1].color = (1.0, 0.94, 0.78, 1.0)
    nt.links.new(ring_sharp.outputs["Value"], col_ramp.inputs["Fac"])

    em_val = nt.nodes.new("ShaderNodeValue")
    em_val.name = "shockwave_strength"
    em_val.outputs[0].default_value = 28.0

    em_mul = nt.nodes.new("ShaderNodeMath")
    em_mul.operation = "MULTIPLY"
    nt.links.new(ring_alpha.outputs["Value"], em_mul.inputs[0])
    nt.links.new(em_val.outputs[0], em_mul.inputs[1])

    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col_ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em_mul.outputs["Value"], em.inputs["Strength"])

    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(trans.outputs["BSDF"], add.inputs[0])
    nt.links.new(em.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    return mat, em_val.outputs[0]


def _create_ash_wisp_material(name="AshWispVolMat", density=0.018):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.28, 0.27, 0.26, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.45

    tex = nt.nodes.new("ShaderNodeTexCoord")
    length = nt.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    nt.links.new(tex.outputs["Object"], length.inputs[0])

    fade = nt.nodes.new("ShaderNodeMapRange")
    fade.clamp = True
    fade.inputs["From Min"].default_value = 0.25
    fade.inputs["From Max"].default_value = 0.98
    fade.inputs["To Min"].default_value = 1.0
    fade.inputs["To Max"].default_value = 0.0
    nt.links.new(length.outputs["Value"], fade.inputs["Value"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.8
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(tex.outputs["Object"], noise.inputs["Vector"])

    n_mr = nt.nodes.new("ShaderNodeMapRange")
    n_mr.clamp = True
    n_mr.inputs["From Min"].default_value = 0.45
    n_mr.inputs["From Max"].default_value = 0.85
    nt.links.new(noise.outputs["Fac"], n_mr.inputs["Value"])

    m1 = nt.nodes.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    nt.links.new(fade.outputs["Result"], m1.inputs[0])
    nt.links.new(n_mr.outputs["Result"], m1.inputs[1])

    m2 = nt.nodes.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    m2.inputs[1].default_value = float(density)
    nt.links.new(m1.outputs["Value"], m2.inputs[0])
    nt.links.new(m2.outputs["Value"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat


def _build_rock_archetype_meshes(count=5, seed=77):
    """Create jagged multi-scale basaltic rock meshes reused across hundreds of instanced debris objects."""
    rng = random.Random(seed)
    meshes = []
    for idx in range(count):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        sx, sy, sz = rng.uniform(0.75, 1.35), rng.uniform(0.65, 1.25), rng.uniform(0.45, 1.1)
        axes = [Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized() for _ in range(4)]
        freqs = [rng.uniform(1.8, 3.6) for _ in range(4)]
        phases = [rng.uniform(0, 6.28) for _ in range(4)]
        for v in bm.verts:
            p = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            disp = 0.0
            for ax, fr, ph in zip(axes, freqs, phases):
                disp += 0.14 * math.sin(p.dot(ax) * fr + ph)
            # Crisp angular ridge facets
            v.co = p * (1.0 + disp + rng.uniform(-0.08, 0.08))
        mesh = bpy.data.meshes.new(f"DebrisRockArchetype_{idx}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
        mesh.update()
        meshes.append(mesh)
    return meshes


def build_fractured_crust_shards(
    center: Vector,
    radius=120.0,
    count=96,
    frame_start=1,
    frame_rupture=18,
    frame_end=264,
    impact_dir=Vector((-0.85, -0.45, 0.18)),
    seed=31,
    col=None,
):
    """Build real pre-fractured beveled 3D continental crust shards that heave outward and tumble."""
    col = col or bpy.context.scene.collection
    outer_mat = _create_crust_outer_material()
    inner_mat = _create_molten_inner_material()
    imp_d = Vector(impact_dir).normalized()
    rng = random.Random(seed)
    root = bpy.data.objects.new("CrustShardsRoot", None)
    root.location = Vector(center)
    col.objects.link(root)

    shards = []
    for i in range(count):
        # Concentrate 70% around impact hemisphere, 30% wrapping entire world
        if rng.random() < 0.72:
            jitter = Vector((rng.uniform(-0.95, 0.95), rng.uniform(-0.95, 0.95), rng.uniform(-0.95, 0.95)))
            n = (imp_d + jitter * 0.95).normalized()
        else:
            z = rng.uniform(-0.92, 0.92)
            th = rng.uniform(0.0, 2.0 * math.pi)
            xy = math.sqrt(max(0.0, 1.0 - z * z))
            n = Vector((xy * math.cos(th), xy * math.sin(th), z)).normalized()

        ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
        u = ref.cross(n).normalized()
        v = n.cross(u).normalized()

        # Irregular polygonal beveled continental plate
        sides = rng.randint(5, 7)
        plate_r = radius * rng.uniform(0.065, 0.16)
        thick = radius * rng.uniform(0.045, 0.085)

        bm = bmesh.new()
        top_verts = []
        bot_verts = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides + rng.uniform(-0.22, 0.22)
            rr = plate_r * rng.uniform(0.68, 1.25)
            p_local = Vector((math.cos(ang) * rr, math.sin(ang) * rr, thick * 0.45))
            top_verts.append(bm.verts.new(p_local))
            bot_verts.append(bm.verts.new(Vector((p_local.x * 0.86, p_local.y * 0.86, -thick * 0.55))))

        f_top = bm.faces.new(top_verts)
        f_top.material_index = 0
        f_bot = bm.faces.new(list(reversed(bot_verts)))
        f_bot.material_index = 1
        for s in range(sides):
            sn = (s + 1) % sides
            fs = bm.faces.new([top_verts[s], bot_verts[s], bot_verts[sn], top_verts[sn]])
            fs.material_index = 1

        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=thick * 0.08, segments=1, affect="EDGES", clamp_overlap=True)
        mesh = bpy.data.meshes.new(f"CrustShardMesh_{i:03d}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(outer_mat)
        mesh.materials.append(inner_mat)

        obj = bpy.data.objects.new(f"CrustShard_{i:03d}", mesh)
        obj.parent = root
        base_pos = n * (radius * 0.992)
        base_rot = n.to_track_quat("Z", "Y").to_euler()
        col.objects.link(obj)

        # Animate radial heave delayed slightly by distance from impact point
        ang_dist = math.acos(max(-1.0, min(1.0, n.dot(imp_d))))
        delay = int(ang_dist * 14.0)
        f_go = min(frame_end - 8, frame_rupture + delay)
        heave_dist = radius * rng.uniform(0.32, 1.45) * (1.25 - 0.55 * min(1.0, ang_dist / 2.2))

        obj.location = base_pos
        obj.rotation_euler = base_rot
        obj.keyframe_insert("location", frame=frame_start)
        obj.keyframe_insert("rotation_euler", frame=frame_start)
        obj.location = base_pos + n * 1.5
        obj.keyframe_insert("location", frame=f_go)
        obj.keyframe_insert("rotation_euler", frame=f_go)

        end_rot = (
            base_rot.x + rng.uniform(-1.9, 1.9),
            base_rot.y + rng.uniform(-1.9, 1.9),
            base_rot.z + rng.uniform(-2.1, 2.1),
        )
        obj.location = base_pos + n * heave_dist + u * rng.uniform(-10.0, 10.0) + v * rng.uniform(-10.0, 10.0)
        obj.rotation_euler = end_rot
        obj.keyframe_insert("location", frame=frame_end)
        obj.keyframe_insert("rotation_euler", frame=frame_end)
        shards.append(obj)

    return root, shards


def build_blackbody_fireball(
    center: Vector,
    radius_start=6.0,
    radius_end=195.0,
    frame_start=18,
    frame_end=264,
    col=None,
):
    """Build true 3D billowing Blackbody Principled Volume fireball."""
    col = col or bpy.context.scene.collection
    mat, bb_sock = _create_blackbody_fireball_material()

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    rng = random.Random(55)
    for v in bm.verts:
        d = v.co.normalized()
        bump = 1.0 + 0.14 * math.sin(d.x * 5.2 + d.y * 3.1) + 0.09 * math.cos(d.z * 7.4 - d.x * 4.2) + rng.uniform(-0.04, 0.04)
        v.co = d * bump
    mesh = bpy.data.meshes.new("BlackbodyFireballMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    mesh.materials.append(mat)

    obj = bpy.data.objects.new("BlackbodyFireball", mesh)
    obj.location = Vector(center)
    col.objects.link(obj)

    # Animate dramatic rapid expansion + bright flash cooling to glowing ash plumes
    obj.scale = (0.01, 0.01, 0.01)
    obj.keyframe_insert("scale", frame=max(1, frame_start - 1))
    obj.scale = (radius_start, radius_start, radius_start)
    obj.keyframe_insert("scale", frame=frame_start)
    mid_f = frame_start + int((frame_end - frame_start) * 0.28)
    mid_r = radius_start + (radius_end - radius_start) * 0.58
    obj.scale = (mid_r, mid_r, mid_r)
    obj.keyframe_insert("scale", frame=mid_f)
    obj.scale = (radius_end, radius_end, radius_end)
    obj.keyframe_insert("scale", frame=frame_end)

    bb_sock.default_value = 4.2
    bb_sock.keyframe_insert("default_value", frame=frame_start)
    bb_sock.default_value = 2.8
    bb_sock.keyframe_insert("default_value", frame=mid_f)
    bb_sock.default_value = 0.8
    bb_sock.keyframe_insert("default_value", frame=frame_end)

    return obj


def build_planar_shockwave(
    center: Vector,
    tilt_euler=(math.radians(66.0), math.radians(-18.0), math.radians(14.0)),
    radius_start=12.0,
    radius_end=560.0,
    frame_start=36,
    frame_end=195,
    col=None,
):
    """Build razor-thin tilted fast-expanding luminous warm white-amber planar shockwave disc."""
    col = col or bpy.context.scene.collection
    mat, strength_sock = _create_shockwave_material()

    bm = bmesh.new()
    # Flat ultra-thin circular disc (radius 1.0, thickness 0.004)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=96,
        radius1=1.0,
        radius2=1.0,
        depth=0.004,
    )
    mesh = bpy.data.meshes.new("PlanarShockwaveMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    mesh.materials.append(mat)

    obj = bpy.data.objects.new("PlanarShockwave", mesh)
    obj.location = Vector(center)
    obj.rotation_euler = tilt_euler
    obj.visible_shadow = False
    col.objects.link(obj)

    obj.scale = (0.01, 0.01, 1.0)
    obj.keyframe_insert("scale", frame=max(1, frame_start - 1))
    obj.scale = (radius_start, radius_start, 1.0)
    obj.keyframe_insert("scale", frame=frame_start)
    obj.scale = (radius_end, radius_end, 1.0)
    obj.keyframe_insert("scale", frame=frame_end)

    strength_sock.default_value = 38.0
    strength_sock.keyframe_insert("default_value", frame=frame_start)
    strength_sock.default_value = 26.0
    strength_sock.keyframe_insert("default_value", frame=int((frame_start + frame_end) * 0.5))
    strength_sock.default_value = 0.0
    strength_sock.keyframe_insert("default_value", frame=frame_end)
    return obj


def build_asteroid_debris_field(
    center: Vector,
    count=220,
    min_radius=18.0,
    max_radius=260.0,
    size_range=(0.9, 10.5),
    emission_strength=10.0,
    explode_frames=None,
    drift_frames=(1, 288),
    drift_speed=0.14,
    seed=2026,
    col=None,
):
    """Spawn hundreds of multi-scale jagged 3D volcanic/ember asteroid fragments."""
    col = col or bpy.context.scene.collection
    mat, em_sock = _create_ember_asteroid_material(emission_strength=emission_strength)
    archetypes = _build_rock_archetype_meshes(count=5, seed=seed)
    for m in archetypes:
        m.materials.append(mat)

    rng = random.Random(seed)
    root = bpy.data.objects.new("DebrisFieldRoot", None)
    root.location = Vector(center)
    col.objects.link(root)

    objs = []
    for i in range(count):
        mesh = archetypes[i % len(archetypes)]
        obj = bpy.data.objects.new(f"DebrisRock_{i:03d}", mesh)
        obj.parent = root

        # Stratified spherical shell distribution
        th = rng.uniform(0.0, 2.0 * math.pi)
        z = rng.uniform(-0.88, 0.88)
        xy = math.sqrt(max(0.0, 1.0 - z * z))
        d = Vector((xy * math.cos(th), xy * math.sin(th), z)).normalized()
        # Bias slightly toward equatorial debris disc plane
        d.z *= rng.uniform(0.32, 0.85)
        d.normalize()

        dist = rng.uniform(min_radius, max_radius)
        # Power-law size distribution (many small chunks, fewer large boulders)
        s_t = rng.random() ** 2.3
        sc = size_range[0] + (size_range[1] - size_range[0]) * s_t
        obj.scale = (sc, sc * rng.uniform(0.7, 1.25), sc * rng.uniform(0.6, 1.15))

        base_rot = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))
        spin = (rng.uniform(-1.8, 1.8), rng.uniform(-1.8, 1.8), rng.uniform(-1.8, 1.8))

        if explode_frames is not None:
            f0, f1 = explode_frames
            obj.location = d * rng.uniform(2.0, min_radius * 0.4)
            obj.rotation_euler = base_rot
            obj.keyframe_insert("location", frame=max(1, f0 - 1))
            obj.keyframe_insert("location", frame=f0)
            obj.keyframe_insert("rotation_euler", frame=f0)
            obj.location = d * (dist * rng.uniform(0.85, 1.35))
            obj.rotation_euler = (base_rot[0] + spin[0] * 2.2, base_rot[1] + spin[1] * 2.2, base_rot[2] + spin[2] * 2.2)
            obj.keyframe_insert("location", frame=f1)
            obj.keyframe_insert("rotation_euler", frame=f1)
        else:
            f0, f1 = drift_frames
            p0 = d * dist
            drift_vec = (d + Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(-0.15, 0.15)))).normalized()
            p1 = p0 + drift_vec * (dist * drift_speed)
            obj.location = p0
            obj.rotation_euler = base_rot
            obj.keyframe_insert("location", frame=f0)
            obj.keyframe_insert("rotation_euler", frame=f0)
            obj.location = p1
            obj.rotation_euler = (base_rot[0] + spin[0] * 0.55, base_rot[1] + spin[1] * 0.55, base_rot[2] + spin[2] * 0.55)
            obj.keyframe_insert("location", frame=f1)
            obj.keyframe_insert("rotation_euler", frame=f1)

        col.objects.link(obj)
        objs.append(obj)

    return root, objs, em_sock


def build_volumetric_ash_wisps(center: Vector, count=8, spread=120.0, col=None, seed=88):
    """Build subtle drifting backlit volumetric ash/dust wisps for Shot 08 aftermath."""
    col = col or bpy.context.scene.collection
    mat = _create_ash_wisp_material()
    rng = random.Random(seed)
    wisps = []
    for i in range(count):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        mesh = bpy.data.meshes.new(f"AshWispMesh_{i}")
        bm.to_mesh(mesh)
        bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(f"AshWisp_{i}", mesh)
        obj.location = Vector(center) + Vector((
            rng.uniform(-spread, spread),
            rng.uniform(-spread * 0.6, spread * 0.6),
            rng.uniform(-spread * 0.35, spread * 0.35),
        ))
        obj.scale = (rng.uniform(22.0, 58.0), rng.uniform(12.0, 32.0), rng.uniform(6.0, 14.0))
        obj.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28))
        col.objects.link(obj)
        wisps.append(obj)
    return wisps
