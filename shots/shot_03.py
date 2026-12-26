"""Shot 03 (0:21-0:32, 264f): Equatorial Trench & Brutalist Vertical Focusing Shaft."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.death_star import (
    STATION_RADIUS,
    _basis_from_normal,
    _create_hull_material,
    _create_dark_emitter_material,
    _create_emissive_material,
    build_death_star,
    build_hull_flyover_patch,
)
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track, bind_camera_marker


def _build_focusing_shaft(origin=Vector((1200.0, 0.0, 0.0)), frame_cut=133, frame_end=264):
    """Build brutalist vertical octagonal focusing shaft with slamming concentric collimating rings & Cherenkov emerald glow."""
    col = bpy.context.scene.collection
    root = bpy.data.objects.new("FocusingShaftRoot", None)
    root.location = origin
    col.objects.link(root)

    hull_mat = _create_hull_material("ShaftHullMat", macro_scale=0.14, micro_scale=0.55)
    dark_mat = _create_dark_emitter_material("ShaftDarkMat")
    emerald_mat = _create_emissive_material("ShaftCherenkovMat", (0.14, 1.0, 0.34), strength=2.0)

    # Animate Cherenkov glow flooding upward as rings slam shut
    em_node = next((n for n in emerald_mat.node_tree.nodes if n.type == "EMISSION"), None)
    if em_node:
        s = em_node.inputs["Strength"]
        s.default_value = 3.5
        s.keyframe_insert("default_value", frame=frame_cut)
        s.default_value = 38.0
        s.keyframe_insert("default_value", frame=frame_end)

    # Outer brutalist armored shaft walls (octagonal vertical tube)
    bm = bmesh.new()
    sides = 12
    height = 180.0
    r_shaft = 28.0
    for i in range(sides):
        a0 = 2.0 * math.pi * i / sides
        a1 = 2.0 * math.pi * (i + 1) / sides
        am = 0.5 * (a0 + a1)
        nx, ny = math.cos(am), math.sin(am)
        tx, ty = -ny, nx
        seg_w = 2.0 * r_shaft * math.sin(math.pi / sides) * 1.08
        rot = Matrix((
            (tx * seg_w, nx * 3.5, 0.0, nx * r_shaft),
            (ty * seg_w, ny * 3.5, 0.0, ny * r_shaft),
            (0.0, 0.0, height, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        bmesh.ops.create_cube(bm, size=1.0, matrix=rot)
        # Vertical armored buttress rib
        rot_rib = Matrix((
            (tx * 2.2, nx * 6.5, 0.0, nx * (r_shaft - 3.2)),
            (ty * 2.2, ny * 6.5, 0.0, ny * (r_shaft - 3.2)),
            (0.0, 0.0, height, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        bmesh.ops.create_cube(bm, size=1.0, matrix=rot_rib)

    mesh = bpy.data.meshes.new("FocusingShaftWallsMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(hull_mat)
    walls = bpy.data.objects.new("FocusingShaftWalls", mesh)
    walls.parent = root
    col.objects.link(walls)

    # Bottom Cherenkov plasma floor disc & upward emerald light column
    fbm = bmesh.new()
    bmesh.ops.create_cone(fbm, cap_ends=True, segments=32, radius1=24.0, radius2=24.0, depth=2.0)
    fmesh = bpy.data.meshes.new("CherenkovCoreFloorMesh")
    fbm.to_mesh(fmesh)
    fbm.free()
    fmesh.materials.append(emerald_mat)
    floor = bpy.data.objects.new("CherenkovCoreFloor", fmesh)
    floor.location = (0.0, 0.0, -76.0)
    floor.parent = root
    col.objects.link(floor)

    # Central upward rising emerald beam preview
    cbm = bmesh.new()
    bmesh.ops.create_cone(cbm, cap_ends=False, segments=24, radius1=4.2, radius2=2.8, depth=150.0)
    cmesh = bpy.data.meshes.new("CherenkovShaftBeamMesh")
    cbm.to_mesh(cmesh)
    cbm.free()
    cmesh.materials.append(emerald_mat)
    col_beam = bpy.data.objects.new("CherenkovShaftBeam", cmesh)
    col_beam.location = (0.0, 0.0, -2.0)
    col_beam.parent = root
    col_beam.visible_shadow = False
    col.objects.link(col_beam)

    # 5 massive concentric collimating iris rings slamming sequentially into alignment
    ring_heights = [-44.0, -18.0, 8.0, 34.0, 56.0]
    for idx, rz in enumerate(ring_heights):
        rbm = bmesh.new()
        n_seg = 16
        r_mid = 23.0
        for s in range(n_seg):
            ang = 2.0 * math.pi * s / n_seg
            nx, ny = math.cos(ang), math.sin(ang)
            tx, ty = -ny, nx
            w = 2.0 * r_mid * math.sin(math.pi / n_seg) * 0.92
            rot = Matrix((
                (tx * w, nx * 4.8, 0.0, nx * r_mid),
                (ty * w, ny * 4.8, 0.0, ny * r_mid),
                (0.0, 0.0, 2.8, 0.0),
                (0.0, 0.0, 0.0, 1.0),
            ))
            bmesh.ops.create_cube(rbm, size=1.0, matrix=rot)
        rmesh = bpy.data.meshes.new(f"CollimatingRingMesh_{idx}")
        rbm.to_mesh(rmesh)
        rbm.free()
        rmesh.materials.append(dark_mat)
        robj = bpy.data.objects.new(f"CollimatingRing_{idx}", rmesh)
        robj.parent = root
        robj.location = (0.0, 0.0, rz)
        f_slam = frame_cut + 12 + idx * 20
        robj.rotation_euler = (0.0, 0.0, math.radians(28.0 if idx % 2 == 0 else -28.0))
        robj.scale = (1.12, 1.12, 1.0)
        robj.keyframe_insert("rotation_euler", frame=frame_cut)
        robj.keyframe_insert("scale", frame=frame_cut)
        robj.rotation_euler = (0.0, 0.0, 0.0)
        robj.scale = (0.94, 0.94, 1.0)
        robj.keyframe_insert("rotation_euler", frame=f_slam)
        robj.keyframe_insert("scale", frame=f_slam)
        col.objects.link(robj)

    # Strong emerald point light surging inside the shaft for authentic metal reflections
    ld = bpy.data.lights.new("ShaftEmeraldLight", type="POINT")
    ld.color = (0.16, 1.0, 0.36)
    ld.shadow_soft_size = 10.0
    lo = bpy.data.objects.new("ShaftEmeraldLight", ld)
    lo.location = origin + Vector((0.0, 0.0, -52.0))
    col.objects.link(lo)
    ld.energy = 6000.0
    ld.keyframe_insert("energy", frame=frame_cut)
    ld.energy = 140000.0
    ld.keyframe_insert("energy", frame=frame_end)

    return root


def _add_trench_haze_box(center: Vector, size=(38.0, 140.0, 22.0), rot_euler=(0.0, 0.0, 0.0)):
    mat = bpy.data.materials.new("TrenchHazeVolMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.58, 0.68, 0.82, 1.0)
    vol.inputs["Density"].default_value = 0.0085
    vol.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    mesh = bpy.data.meshes.new("TrenchHazeMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new("TrenchHazeBox", mesh)
    obj.location = center
    obj.scale = size
    obj.rotation_euler = rot_euler
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[3]
    sun_dir = Vector((0.76, -0.42, 0.49)).normalized()
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.25,
        sun_dir=sun_dir,
        fill_strength=0.06,
        bloom_threshold=1.35,
        bloom_strength=0.38,
        motion_blur=motion_blur,
        volume_step_rate=2.2,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    # Part A (f1-132): Equatorial armored trench dive
    ds = build_death_star(
        name="DeathStarTrench",
        radius=STATION_RADIUS,
        include_greebles=True,
        include_turrets=False,
        include_dish=True,
        frame_start=1,
        frame_end=spec["frames"],
    )
    trench_dir = Vector((0.88, -0.47, 0.0)).normalized()
    build_hull_flyover_patch(ds["root"], center_dir=trench_dir, radius=STATION_RADIUS, patch_angle=math.radians(15.0), seed=19)
    u, v, n = _basis_from_normal(trench_dir)
    trench_haze = _add_trench_haze_box(n * (STATION_RADIUS - 3.0), size=(24.0, 120.0, 18.0), rot_euler=n.to_track_quat("Z", "Y").to_euler())
    trench_haze.hide_render = False
    trench_haze.keyframe_insert("hide_render", frame=1)
    trench_haze.keyframe_insert("hide_render", frame=132)
    trench_haze.hide_render = True
    trench_haze.keyframe_insert("hide_render", frame=133)

    cam_a = create_cinema_camera("Shot03TrenchCam", lens=32.0, scene=scene)
    keys_a = []
    for s in range(6):
        t = s / 5.0
        f = int(round(1 + t * 131))
        ang = math.radians(-12.0 + 24.0 * t)
        d = Vector((math.cos(math.atan2(trench_dir.y, trench_dir.x) + ang), math.sin(math.atan2(trench_dir.y, trench_dir.x) + ang), 0.0)).normalized()
        d_fwd = Vector((math.cos(math.atan2(trench_dir.y, trench_dir.x) + ang + 0.20), math.sin(math.atan2(trench_dir.y, trench_dir.x) + ang + 0.20), 0.0)).normalized()
        alt = 12.0 - 11.5 * t  # Diving down into canyon!
        loc = d * (STATION_RADIUS + alt) + Vector((0.0, 0.0, 3.0 * (1.0 - t)))
        tgt = d_fwd * (STATION_RADIUS - 5.5)
        keys_a.append((f, loc, tgt, -9.0 + 12.0 * t))
    keyframe_camera_track(cam_a, keys_a)

    # Part B (f133-264): Brutalist vertical focusing shaft
    shaft_origin = Vector((1600.0, 0.0, 0.0))
    _build_focusing_shaft(origin=shaft_origin, frame_cut=133, frame_end=spec["frames"])
    cam_b = create_cinema_camera("Shot03ShaftCam", lens=24.0, scene=scene)
    keyframe_camera_track(cam_b, [
        (133, shaft_origin + Vector((14.0, -14.0, 62.0)), shaft_origin + Vector((0.0, 0.0, -28.0)), 0.0),
        (spec["frames"], shaft_origin + Vector((12.0, -12.0, 22.0)), shaft_origin + Vector((0.0, 0.0, -48.0)), 4.0),
    ])

    scene.camera = cam_a
    bind_camera_marker(scene, 1, cam_a, "TrenchDive")
    bind_camera_marker(scene, 133, cam_b, "FocusingShaft")
    return scene
