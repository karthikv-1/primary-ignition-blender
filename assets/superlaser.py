"""Composite superlaser beams: 8 tributary rib bolts, unstable focal prism, blinding core, volumetric emerald sheath, and ionized sparks."""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix


def _create_core_material(name="SuperlaserCoreMat", color=(0.92, 1.0, 0.94), strength=95.0, sample_light=False):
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
    em.inputs["Color"].default_value = (*color, 1.0)
    em_val = nt.nodes.new("ShaderNodeValue")
    em_val.name = "core_strength"
    em_val.outputs[0].default_value = float(strength)
    nt.links.new(em_val.outputs[0], em.inputs["Strength"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat, em_val.outputs[0]


def _create_emerald_jacket_material(name="SuperlaserJacketMat", strength=26.0):
    """Turbulent translucent crackling emerald energy jacket surrounding the blinding core."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    tex = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.6, 0.14, 1.6)
    nt.links.new(tex.outputs["Object"], mapping.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_type = "MULTIFRACTAL"
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35

    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.clamp = True
    ramp.inputs["From Min"].default_value = 0.34
    ramp.inputs["From Max"].default_value = 0.78
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])

    # Soften silhouettes slightly while keeping fierce internal streaks
    edge = nt.nodes.new("ShaderNodeMath")
    edge.operation = "SUBTRACT"
    edge.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], edge.inputs[1])

    fac = nt.nodes.new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    nt.links.new(ramp.outputs["Result"], fac.inputs[0])
    nt.links.new(edge.outputs["Value"], fac.inputs[1])

    em_val = nt.nodes.new("ShaderNodeValue")
    em_val.name = "jacket_strength"
    em_val.outputs[0].default_value = float(strength)

    em_str = nt.nodes.new("ShaderNodeMath")
    em_str.operation = "MULTIPLY"
    nt.links.new(fac.outputs["Value"], em_str.inputs[0])
    nt.links.new(em_val.outputs[0], em_str.inputs[1])

    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.25
    col_ramp.color_ramp.elements[0].color = (0.04, 0.92, 0.22, 1.0)
    col_ramp.color_ramp.elements[1].position = 0.85
    col_ramp.color_ramp.elements[1].color = (0.72, 1.0, 0.78, 1.0)
    nt.links.new(noise.outputs["Fac"], col_ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col_ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em_str.outputs["Value"], em.inputs["Strength"])

    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(trans.outputs["BSDF"], add.inputs[0])
    nt.links.new(em.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    return mat, mapping.inputs["Location"], em_val.outputs[0]


def _create_volumetric_sheath_material(name="SuperlaserVolSheathMat", density=0.065, em_strength=1.4):
    """Volumetric outer emerald plasma sheath with animated streaming turbulence."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.12, 1.0, 0.30, 1.0)
    vol.inputs["Emission Color"].default_value = (0.14, 1.0, 0.32, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.45

    tex = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 0.12, 1.0)
    nt.links.new(tex.outputs["Object"], mapping.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_type = "FBM"
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 5.0
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    # Fade radially toward cylinder outer edge (radius in Object space = 1.0 in XZ)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex.outputs["Object"], sep.inputs["Vector"])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Z"])
    rad = nt.nodes.new("ShaderNodeVectorMath")
    rad.operation = "LENGTH"
    nt.links.new(comb.outputs["Vector"], rad.inputs[0])

    r_fade = nt.nodes.new("ShaderNodeMapRange")
    r_fade.clamp = True
    r_fade.inputs["From Min"].default_value = 0.18
    r_fade.inputs["From Max"].default_value = 0.98
    r_fade.inputs["To Min"].default_value = 1.0
    r_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(rad.outputs["Value"], r_fade.inputs["Value"])

    m = nt.nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    nt.links.new(r_fade.outputs["Result"], m.inputs[0])
    nt.links.new(noise.outputs["Fac"], m.inputs[1])

    d_mul = nt.nodes.new("ShaderNodeMath")
    d_mul.operation = "MULTIPLY"
    d_mul.inputs[1].default_value = float(density)
    nt.links.new(m.outputs["Value"], d_mul.inputs[0])
    nt.links.new(d_mul.outputs["Value"], vol.inputs["Density"])

    e_val = nt.nodes.new("ShaderNodeValue")
    e_val.name = "sheath_em_strength"
    e_val.outputs[0].default_value = float(em_strength)
    e_mul = nt.nodes.new("ShaderNodeMath")
    e_mul.operation = "MULTIPLY"
    nt.links.new(m.outputs["Value"], e_mul.inputs[0])
    nt.links.new(e_val.outputs[0], e_mul.inputs[1])
    nt.links.new(e_mul.outputs["Value"], vol.inputs["Emission Strength"])

    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return mat, mapping.inputs["Location"], e_val.outputs[0]


def _build_tube_along_axis(name, length, radius, segs=24, rings=24, twist=0.0, jitter=0.0, seed=1, mat=None, parent=None, col=None):
    """Build cylinder aligned along local +Y axis from y=0 to y=length."""
    rng = random.Random(seed)
    bm = bmesh.new()
    prev_ring = None
    for r_i in range(rings + 1):
        t = r_i / rings
        y = t * length
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs + t * twist
            rad = radius * (1.0 + (rng.uniform(-jitter, jitter) if jitter > 0.0 else 0.0))
            ring.append(bm.verts.new(Vector((math.cos(ang) * rad, y, math.sin(ang) * rad))))
        if prev_ring is not None:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new([prev_ring[s], prev_ring[sn], ring[sn], ring[s]])
        prev_ring = ring

    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    if mat:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.visible_shadow = False
    if parent:
        obj.parent = parent
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def _build_jagged_bolt_curve(name, p0: Vector, p1: Vector, radius=0.55, jitter=1.1, seed=10, mat=None, parent=None, col=None):
    """Build a jagged high-energy 3D plasma bolt curve from p0 to p1."""
    rng = random.Random(seed)
    axis = p1 - p0
    length = axis.length
    n = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = ref.cross(n).normalized()
    v = n.cross(u).normalized()

    cdata = bpy.data.curves.new(name + "Curve", type="CURVE")
    cdata.dimensions = "3D"
    cdata.bevel_depth = float(radius)
    cdata.bevel_resolution = 3
    spline = cdata.splines.new("POLY")
    steps = 16
    spline.points.add(steps)
    for i in range(steps + 1):
        t = i / steps
        env = math.sin(t * math.pi)
        offset = (u * rng.uniform(-jitter, jitter) + v * rng.uniform(-jitter, jitter)) * env
        pos = p0.lerp(p1, t) + offset
        spline.points[i].co = (pos.x, pos.y, pos.z, 1.0)
    if mat:
        cdata.materials.append(mat)
    obj = bpy.data.objects.new(name, cdata)
    obj.visible_shadow = False
    if parent:
        obj.parent = parent
    (col or bpy.context.scene.collection).objects.link(obj)
    return obj


def build_composite_superlaser_beam(
    name="SuperlaserBeam",
    start=Vector((0.0, 0.0, 0.0)),
    end=Vector((0.0, 400.0, 0.0)),
    core_radius=1.15,
    jacket_radius=2.85,
    sheath_radius=7.5,
    spark_count=160,
    frame_start=1,
    frame_end=192,
    core_strength=95.0,
    jacket_strength=28.0,
    sheath_em_strength=1.5,
    col=None,
):
    """Build 3-layer composite superlaser beam + backward-streaking ionized 3D plasma sparks."""
    col = col or bpy.context.scene.collection
    start = Vector(start)
    end = Vector(end)
    vec = end - start
    length = vec.length
    direction = vec.normalized()

    root = bpy.data.objects.new(name, None)
    root.location = start
    root.rotation_euler = direction.to_track_quat("Y", "Z").to_euler()
    col.objects.link(root)

    core_mat, core_sock = _create_core_material(f"{name}_CoreMat", strength=core_strength)
    jacket_mat, j_loc_sock, j_sock = _create_emerald_jacket_material(f"{name}_JacketMat", strength=jacket_strength)
    sheath_mat, s_loc_sock, s_sock = _create_volumetric_sheath_material(f"{name}_SheathMat", em_strength=sheath_em_strength)

    core = _build_tube_along_axis(
        f"{name}_Core", length, core_radius, segs=18, rings=8, mat=core_mat, parent=root, col=col
    )
    jacket = _build_tube_along_axis(
        f"{name}_Jacket", length, jacket_radius, segs=24, rings=28, twist=9.0, jitter=0.22, seed=19, mat=jacket_mat, parent=root, col=col
    )
    sheath = _build_tube_along_axis(
        f"{name}_Sheath", length, sheath_radius, segs=20, rings=18, jitter=0.14, seed=23, mat=sheath_mat, parent=root, col=col
    )
    # Normalize object scale on sheath radially to 1.0? Use scale so shader radius check works cleanly.
    sheath.scale = (1.0, 1.0, 1.0)
    # Rebuild sheath at unit radial X/Z? Quick update: normalize sheath mesh vertices to radius 1 and scale by sheath_radius!
    for v in sheath.data.vertices:
        v.co.x /= max(1e-4, sheath_radius)
        v.co.z /= max(1e-4, sheath_radius)
    sheath.data.update()
    sheath.scale = (sheath_radius, 1.0, sheath_radius)

    # Animate high-velocity forward/backward plasma flow along beam
    j_loc_sock.default_value = (0.0, 0.0, 0.0)
    j_loc_sock.keyframe_insert("default_value", frame=frame_start)
    j_loc_sock.default_value = (0.0, -48.0, 0.0)
    j_loc_sock.keyframe_insert("default_value", frame=frame_end)

    s_loc_sock.default_value = (0.0, 0.0, 0.0)
    s_loc_sock.keyframe_insert("default_value", frame=frame_start)
    s_loc_sock.default_value = (0.0, -32.0, 0.0)
    s_loc_sock.keyframe_insert("default_value", frame=frame_end)

    # Subtle keyframed beam light strip (AREA/POINT lamps omitted for speed; emission drives bounce)
    # Ionized 3D spark needle trails streaking rapidly backward opposite beam travel
    spark_mat, _ = _create_core_material(f"{name}_SparkMat", color=(0.45, 1.0, 0.56), strength=52.0)
    sbm = bmesh.new()
    bmesh.ops.create_cone(
        sbm, cap_ends=True, segments=6, radius1=0.06, radius2=0.22, depth=4.6,
        matrix=Matrix.Rotation(math.pi * 0.5, 4, "X"),
    )
    spark_mesh = bpy.data.meshes.new(f"{name}_SparkMesh")
    sbm.to_mesh(spark_mesh)
    sbm.free()
    spark_mesh.materials.append(spark_mat)

    rng = random.Random(404)
    sparks = []
    for i in range(spark_count):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = rng.uniform(jacket_radius * 0.9, sheath_radius * 2.2)
        y0 = rng.uniform(length * 0.08, length * 1.15)
        speed = rng.uniform(120.0, 260.0)
        sobj = bpy.data.objects.new(f"{name}_Spark_{i:03d}", spark_mesh)
        sobj.parent = root
        sobj.visible_shadow = False
        sc = rng.uniform(0.55, 1.9)
        sobj.scale = (sc * 0.85, sc * rng.uniform(1.4, 3.2), sc * 0.85)
        sobj.location = (math.cos(ang) * rad, y0, math.sin(ang) * rad)
        sobj.keyframe_insert("location", frame=frame_start)
        sobj.location = (math.cos(ang) * (rad * 1.15), y0 - speed, math.sin(ang) * (rad * 1.15))
        sobj.keyframe_insert("location", frame=frame_end)
        col.objects.link(sobj)
        sparks.append(sobj)

    return {
        "root": root,
        "core": core,
        "jacket": jacket,
        "sheath": sheath,
        "sparks": sparks,
        "core_strength": core_sock,
        "jacket_strength": j_sock,
        "sheath_strength": s_sock,
    }


def build_dish_convergence_fx(
    parent,
    emitter_tips,
    focal_point: Vector,
    emitter_bases=None,
    frame_start=1,
    frame_flash=150,
    frame_fire=162,
    frame_end=216,
    col=None,
):
    """Build 8 jagged plasma rib bolts converging into a crackling unstable white-hot focal prism."""
    col = col or bpy.context.scene.collection
    bolt_core_mat, bolt_core_sock = _create_core_material("RibBoltCoreMat", color=(0.76, 1.0, 0.82), strength=24.0)
    bolt_halo_mat, bolt_halo_sock = _create_core_material("RibBoltHaloMat", color=(0.08, 1.0, 0.28), strength=10.0)

    bolts = []
    for idx, tip in enumerate(emitter_tips):
        tip_v = Vector(tip)
        if emitter_bases and idx < len(emitter_bases):
            base_v = Vector(emitter_bases[idx])
            b_rib = _build_jagged_bolt_curve(
                f"RibSurge_{idx:02d}", base_v, tip_v, radius=0.38, jitter=0.95, seed=100 + idx, mat=bolt_halo_mat, parent=parent, col=col
            )
            bolts.append(b_rib)
        b_core = _build_jagged_bolt_curve(
            f"EmitterBoltCore_{idx:02d}", tip_v, Vector(focal_point), radius=0.34, jitter=1.1, seed=200 + idx, mat=bolt_core_mat, parent=parent, col=col
        )
        b_halo = _build_jagged_bolt_curve(
            f"EmitterBoltHalo_{idx:02d}", tip_v, Vector(focal_point), radius=0.78, jitter=1.45, seed=300 + idx, mat=bolt_halo_mat, parent=parent, col=col
        )
        bolts.extend([b_core, b_halo])

    # Unstable crackling white-hot focal prism core + jagged arc spikes + halo
    prism_mat, prism_sock = _create_core_material("FocalPrismCoreMat", color=(0.92, 1.0, 0.94), strength=34.0)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=4.8)
    rng = random.Random(909)
    for v in bm.verts:
        v.co *= rng.uniform(0.75, 1.45)
    pmesh = bpy.data.meshes.new("FocalPrismMesh")
    bm.to_mesh(pmesh)
    bm.free()
    pmesh.materials.append(prism_mat)
    prism = bpy.data.objects.new("FocalPrism", pmesh)
    prism.location = Vector(focal_point)
    prism.parent = parent
    prism.visible_shadow = False
    col.objects.link(prism)

    # Volumetric emerald halo around focal prism
    halo_mat, _, halo_em = _create_volumetric_sheath_material("FocalHaloVolMat", density=0.055, em_strength=2.8)
    hbm = bmesh.new()
    bmesh.ops.create_icosphere(hbm, subdivisions=3, radius=1.0)
    hmesh = bpy.data.meshes.new("FocalHaloMesh")
    hbm.to_mesh(hmesh)
    hbm.free()
    hmesh.polygons.foreach_set("use_smooth", [True] * len(hmesh.polygons))
    hmesh.materials.append(halo_mat)
    halo = bpy.data.objects.new("FocalHalo", hmesh)
    halo.location = Vector(focal_point)
    halo.scale = (14.5, 14.5, 14.5)
    halo.parent = parent
    halo.visible_shadow = False
    col.objects.link(halo)

    # Animate charge ramp -> brief flash -> violent spin/pulse
    bolt_core_sock.default_value = 3.0
    bolt_core_sock.keyframe_insert("default_value", frame=frame_start)
    bolt_core_sock.default_value = 22.0
    bolt_core_sock.keyframe_insert("default_value", frame=frame_flash - 1)
    bolt_core_sock.default_value = 34.0
    bolt_core_sock.keyframe_insert("default_value", frame=frame_fire)
    bolt_core_sock.default_value = 26.0
    bolt_core_sock.keyframe_insert("default_value", frame=frame_end)

    bolt_halo_sock.default_value = 1.0
    bolt_halo_sock.keyframe_insert("default_value", frame=frame_start)
    bolt_halo_sock.default_value = 9.0
    bolt_halo_sock.keyframe_insert("default_value", frame=frame_flash - 1)
    bolt_halo_sock.default_value = 15.0
    bolt_halo_sock.keyframe_insert("default_value", frame=frame_fire)
    bolt_halo_sock.default_value = 11.0
    bolt_halo_sock.keyframe_insert("default_value", frame=frame_end)

    prism.scale = (0.15, 0.15, 0.15)
    prism.keyframe_insert("scale", frame=frame_start)
    prism.scale = (1.35, 1.35, 1.35)
    prism.rotation_euler = (0.8, 1.4, 2.2)
    prism.keyframe_insert("scale", frame=frame_flash)
    prism.keyframe_insert("rotation_euler", frame=frame_flash)
    prism.scale = (2.15, 2.15, 2.15)
    prism.rotation_euler = (2.4, 4.1, 5.2)
    prism.keyframe_insert("scale", frame=frame_fire)
    prism.keyframe_insert("rotation_euler", frame=frame_fire)
    prism.scale = (1.7, 1.7, 1.7)
    prism.keyframe_insert("scale", frame=frame_end)

    return {"bolts": bolts, "prism": prism, "halo": halo, "prism_strength": prism_sock, "halo_strength": halo_em}
