"""Shot 04 (0:32-0:44, 288f): Dish Alignment, 1977 Retro Vector Target Lock & Forced-Perspective Shoulder."""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.death_star import STATION_RADIUS, _basis_from_normal, _create_emissive_material, build_death_star
from assets.planet import build_planet
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track, bind_camera_marker


def _build_retro_vector_screen(origin=Vector((2000.0, 0.0, 0.0)), frame_start=109, frame_end=168):
    """Build authentic 1977-style glowing phosphor vector targeting screen snapping onto the planet."""
    col = bpy.context.scene.collection
    root = bpy.data.objects.new("RetroVectorRig", None)
    root.location = origin
    col.objects.link(root)

    green_mat = _create_emissive_material("VectorGreenMat", (0.18, 1.0, 0.36), strength=14.0)
    amber_mat = _create_emissive_material("VectorAmberMat", (1.0, 0.72, 0.14), strength=16.0)
    red_mat = _create_emissive_material("VectorRedLockMat", (1.0, 0.14, 0.06), strength=22.0)

    # Dark curved CRT backing plate
    bg_mat = bpy.data.materials.new("CRTBackingMat")
    bg_mat.use_nodes = True
    bsdf = bg_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.004, 0.012, 0.006, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.25
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=24.0)
    pm = bpy.data.meshes.new("CRTBackMesh")
    bm.to_mesh(pm)
    bm.free()
    pm.materials.append(bg_mat)
    back = bpy.data.objects.new("CRTBack", pm)
    back.location = (0.0, 2.0, 0.0)
    back.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    back.parent = root
    col.objects.link(back)

    def _wire_curve(name, pts, radius=0.055, mat=green_mat, closed=False, parent=root):
        cd = bpy.data.curves.new(name + "C", type="CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = radius
        sp = cd.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for idx, p in enumerate(pts):
            sp.points[idx].co = (p[0], p[1], p[2], 1.0)
        sp.use_cyclic_u = closed
        cd.materials.append(mat)
        o = bpy.data.objects.new(name, cd)
        o.parent = parent
        col.objects.link(o)
        return o

    # Scope frame grid & outer border
    _wire_curve("ScopeBorder", [(-16, 0, -6.7), (16, 0, -6.7), (16, 0, 6.7), (-16, 0, 6.7)], radius=0.08, mat=green_mat, closed=True)
    for gx in range(-12, 13, 4):
        _wire_curve(f"GridX_{gx}", [(gx, 0.1, -6.5), (gx, 0.1, 6.5)], radius=0.022, mat=green_mat)
    for gz in range(-4, 5, 2):
        _wire_curve(f"GridZ_{gz}", [(-15.5, 0.1, gz), (15.5, 0.1, gz)], radius=0.022, mat=green_mat)

    # Wireframe target planet sphere in center
    p_root = bpy.data.objects.new("VectorPlanet", None)
    p_root.parent = root
    col.objects.link(p_root)
    for lat in (-45, -20, 0, 20, 45):
        r = 3.2 * math.cos(math.radians(lat))
        z = 3.2 * math.sin(math.radians(lat))
        pts = [(math.cos(a) * r, -0.3 + math.sin(a) * r * 0.25, z) for a in [2 * math.pi * k / 32 for k in range(32)]]
        _wire_curve(f"Lat_{lat}", pts, radius=0.045, mat=green_mat, closed=True, parent=p_root)
    for lon in (0, 45, 90, 135):
        rad = math.radians(lon)
        pts = [(math.sin(a) * math.cos(rad) * 3.2, -0.3 + math.sin(a) * math.sin(rad) * 0.8, math.cos(a) * 3.2) for a in [2 * math.pi * k / 32 for k in range(32)]]
        _wire_curve(f"Lon_{lon}", pts, radius=0.045, mat=green_mat, closed=True, parent=p_root)
    p_root.rotation_euler = (0.0, 0.0, 0.0)
    p_root.keyframe_insert("rotation_euler", frame=frame_start)
    p_root.rotation_euler = (0.0, 0.0, 1.1)
    p_root.keyframe_insert("rotation_euler", frame=frame_end)

    # Tightening amber/red targeting crosshairs snapping onto planet center
    ret = bpy.data.objects.new("VectorReticle", None)
    ret.parent = root
    col.objects.link(ret)
    for sx, sz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        _wire_curve(f"Corner_{sx}_{sz}", [(sx * 4.5, -0.6, sz * 2.8), (sx * 4.5, -0.6, sz * 4.5), (sx * 2.8, -0.6, sz * 4.5)], radius=0.11, mat=amber_mat, parent=ret)
    _wire_curve("CrossH_L", [(-9.5, -0.6, 0.0), (-4.2, -0.6, 0.0)], radius=0.075, mat=red_mat, parent=ret)
    _wire_curve("CrossH_R", [(4.2, -0.6, 0.0), (9.5, -0.6, 0.0)], radius=0.075, mat=red_mat, parent=ret)
    _wire_curve("CrossV_B", [(0.0, -0.6, -5.8), (0.0, -0.6, -4.2)], radius=0.075, mat=red_mat, parent=ret)
    _wire_curve("CrossV_T", [(0.0, -0.6, 4.2), (0.0, -0.6, 5.8)], radius=0.075, mat=red_mat, parent=ret)

    ret.scale = (2.1, 1.0, 2.1)
    ret.rotation_euler = (0.0, math.radians(24.0), 0.0)
    ret.keyframe_insert("scale", frame=frame_start)
    ret.keyframe_insert("rotation_euler", frame=frame_start)
    ret.scale = (0.86, 1.0, 0.86)
    ret.rotation_euler = (0.0, 0.0, 0.0)
    ret.keyframe_insert("scale", frame=frame_end - 12)
    ret.keyframe_insert("rotation_euler", frame=frame_end - 12)
    ret.scale = (0.82, 1.0, 0.82)
    ret.keyframe_insert("scale", frame=frame_end)
    return root


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[4]
    sun_dir = Vector((0.76, -0.40, 0.51)).normalized()
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.42,
        sun_dir=sun_dir,
        fill_strength=0.14,
        bloom_threshold=1.35,
        bloom_strength=0.35,
        motion_blur=motion_blur,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    ds = build_death_star(
        name="DeathStarDishShot04",
        location=(0.0, 0.0, 0.0),
        radius=STATION_RADIUS,
        include_greebles=True,
        include_turrets=True,
        include_dish=True,
        frame_start=1,
        frame_end=spec["frames"],
    )
    dish_axis = ds["dish_axis"]
    u_d, v_d, n_d = _basis_from_normal(dish_axis)

    # Distant tiny blue planet (~15% frame height) straight down the firing line!
    planet_pos = dish_axis * 1650.0 + Vector((110.0, 0.0, -35.0))
    build_planet(name="DistantTargetPlanet", location=planet_pos, radius=92.0, sun_dir=sun_dir, impact_progress=0.0)

    # Part A (f1-108): Monumental crane climb over deep concave dish rim
    cam_a = create_cinema_camera("Shot04DishClimbCam", lens=36.0, clip_end=4500.0, scene=scene)
    keyframe_camera_track(cam_a, [
        (1, ds["dish_rim_center"] - u_d * 135.0 - v_d * 52.0 + n_d * 34.0, ds["dish_center"] + u_d * 20.0, -4.0),
        (108, ds["dish_rim_center"] - u_d * 112.0 + v_d * 22.0 + n_d * 78.0, ds["dish_center"] + n_d * 12.0, -1.5),
    ])

    # Part B (f109-168): 2.5s crisp 1977 phosphor vector targeting screen
    crt_origin = Vector((2600.0, 0.0, 0.0))
    _build_retro_vector_screen(origin=crt_origin, frame_start=109, frame_end=168)
    cam_b = create_cinema_camera("Shot04RetroScopeCam", lens=50.0, scene=scene)
    keyframe_camera_track(cam_b, [
        (109, crt_origin + Vector((0.0, -29.0, 0.0)), crt_origin, 0.0),
        (168, crt_origin + Vector((0.0, -25.5, 0.0)), crt_origin, 0.0),
    ])

    # Part C (f169-288): Deep forced-perspective rear-quarter view past huge dark station shoulder toward tiny planet
    cam_c = create_cinema_camera("Shot04ShoulderCam", lens=42.0, clip_end=5000.0, scene=scene)
    p_start = Vector((-240.0, -210.0, 140.0))
    p_end = Vector((-218.0, -165.0, 152.0))
    look_target = planet_pos * 0.65 + ds["focal_point"] * 0.35
    keyframe_camera_track(cam_c, [
        (169, p_start, look_target, 0.0),
        (spec["frames"], p_end, planet_pos * 0.72 + ds["focal_point"] * 0.28, 0.0),
    ])

    scene.camera = cam_a
    bind_camera_marker(scene, 1, cam_a, "DishClimb")
    bind_camera_marker(scene, 109, cam_b, "RetroVectorLock")
    bind_camera_marker(scene, 169, cam_c, "ForcedPerspectiveShoulder")
    return scene
