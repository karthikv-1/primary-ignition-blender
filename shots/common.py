"""Shared timeline map, camera helpers, and shot registry for Primary Ignition."""

import math

FPS = 24
TOTAL_FRAMES = 2016  # 84.0s @ 24fps

# Exact director's cut shot schedule (1-indexed local frame counts and global timeline positions)
SHOT_SPECS = {
    1: {"name": "Shadow Over Paradise", "global_start": 1, "global_end": 216, "frames": 216, "hero_frame": 148, "module": "shots.shot_01"},
    2: {"name": "Living Megastructure Flyover", "global_start": 217, "global_end": 504, "frames": 288, "hero_frame": 152, "module": "shots.shot_02"},
    3: {"name": "Equatorial Trench & Focusing Shaft", "global_start": 505, "global_end": 768, "frames": 264, "hero_frame": 198, "module": "shots.shot_03"},
    4: {"name": "Dish Alignment & Retro Target Lock", "global_start": 769, "global_end": 1056, "frames": 288, "hero_frame": 236, "module": "shots.shot_04"},
    5: {"name": "Multi-Stage Charge & Convergence", "global_start": 1057, "global_end": 1272, "frames": 216, "hero_frame": 144, "module": "shots.shot_05"},
    6: {"name": "The Beam Chase", "global_start": 1273, "global_end": 1464, "frames": 192, "hero_frame": 108, "module": "shots.shot_06"},
    7: {"name": "Impact & Planetary Obliteration", "global_start": 1465, "global_end": 1728, "frames": 264, "hero_frame": 126, "module": "shots.shot_07"},
    8: {"name": "Silent Deep-Space Graveyard", "global_start": 1729, "global_end": 2016, "frames": 288, "hero_frame": 140, "module": "shots.shot_08"},
}


def aim_camera_at(cam_obj, target, roll_deg=0.0):
    """Orient camera (-Z forward, +Y up) toward target with optional cinematic bank roll."""
    from mathutils import Vector
    direction = (Vector(target) - cam_obj.location).normalized()
    quat = direction.to_track_quat("-Z", "Y")
    euler = quat.to_euler()
    cam_obj.rotation_euler = euler
    if abs(roll_deg) > 1e-4:
        cam_obj.rotation_euler.rotate_axis("Z", math.radians(roll_deg))


def create_cinema_camera(
    name="CinemaCamera",
    lens=40.0,
    clip_start=0.5,
    clip_end=10000.0,
    fstop=4.0,
    focus_distance=None,
    sensor_width=36.0,
    scene=None,
):
    import bpy
    scene = scene or bpy.context.scene
    cdata = bpy.data.cameras.new(name + "Data")
    cdata.lens = float(lens)
    cdata.sensor_width = float(sensor_width)
    cdata.clip_start = float(clip_start)
    cdata.clip_end = float(clip_end)
    if focus_distance is not None:
        cdata.dof.use_dof = True
        cdata.dof.focus_distance = float(focus_distance)
        cdata.dof.aperture_fstop = float(fstop)
    cam = bpy.data.objects.new(name, cdata)
    scene.collection.objects.link(cam)
    return cam


def keyframe_camera_track(cam, keyframes, linear=True):
    """Animate camera through list of (frame, location, target, roll_deg[, lens])."""
    from mathutils import Vector
    for entry in keyframes:
        if len(entry) == 4:
            frame, loc, tgt, roll = entry
            lens = None
        else:
            frame, loc, tgt, roll, lens = entry
        cam.location = Vector(loc)
        aim_camera_at(cam, Vector(tgt), roll_deg=roll)
        cam.keyframe_insert("location", frame=int(frame))
        cam.keyframe_insert("rotation_euler", frame=int(frame))
        if lens is not None:
            cam.data.lens = float(lens)
            cam.data.keyframe_insert("lens", frame=int(frame))

    if linear and cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def bind_camera_marker(scene, frame, cam, name=None):
    """Bind a camera cut marker so multi-camera shots render seamlessly in Blender."""
    marker = scene.timeline_markers.new(name or f"Cut_{cam.name}", frame=int(frame))
    marker.camera = cam
    return marker
