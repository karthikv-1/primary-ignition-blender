"""Shot 02 (0:09-0:21, 288f): Living Megastructure Flyover."""

import math
from mathutils import Vector

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.death_star import (
    STATION_RADIUS,
    _basis_from_normal,
    build_death_star,
    build_hull_flyover_patch,
    spawn_interceptor_squadron,
)
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[2]
    sun_dir = Vector((0.80, -0.32, 0.50)).normalized()
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.35,
        sun_dir=sun_dir,
        fill_strength=0.075,
        bloom_threshold=1.35,
        bloom_strength=0.34,
        motion_blur=motion_blur,
        volume_step_rate=2.2,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    ds = build_death_star(
        name="DeathStarFlyover",
        location=(0.0, 0.0, 0.0),
        rotation=(0.0, 0.0, 0.0),
        radius=STATION_RADIUS,
        include_greebles=True,
        include_turrets=True,
        include_dish=True,
        frame_start=1,
        frame_end=spec["frames"],
    )

    # Place hero greeble sector + hangars + patrolling interceptors on sunlit upper-front flank
    hero_dir = Vector((0.58, -0.52, 0.62)).normalized()
    build_hull_flyover_patch(
        ds["root"],
        center_dir=hero_dir,
        radius=STATION_RADIUS,
        patch_angle=math.radians(17.5),
        seed=7,
    )
    spawn_interceptor_squadron(
        ds["root"],
        center_dir=hero_dir,
        radius=STATION_RADIUS,
        altitude=19.5,
        count=5,
        frame_start=1,
        frame_end=spec["frames"],
        arc_angle=math.radians(30.0),
    )

    # Low sweeping skim camera overlooking curved armored horizon + interceptor formation
    u, v, n = _basis_from_normal(hero_dir)
    cam = create_cinema_camera("Shot02Cam", lens=32.0, clip_start=0.5, clip_end=3000.0, scene=scene)
    keys = []
    for s in range(9):
        t = s / 8.0
        f = int(round(1 + t * (spec["frames"] - 1)))
        ang = math.radians(-16.0 + 30.0 * t)
        d_cam = (n * math.cos(ang) + u * math.sin(ang)).normalized()
        d_look = (n * math.cos(ang + math.radians(17.0)) + u * math.sin(ang + math.radians(17.0))).normalized()
        cam_alt = 34.0 + 4.0 * math.sin(t * math.pi)
        loc = d_cam * (STATION_RADIUS + cam_alt) + v * (-36.0 + 18.0 * t)
        tgt = d_look * (STATION_RADIUS + 8.5) + v * (12.0 - 4.0 * t)
        roll = -6.0 + 9.0 * t
        keys.append((f, loc, tgt, roll))
    keyframe_camera_track(cam, keys)
    scene.camera = cam
    return scene
