"""Shot 08 (1:12-1:24, 288f): Silent Deep-Space Graveyard (ZERO blue horizon remaining)."""

import math
from mathutils import Vector

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.death_star import build_death_star
from assets.planet import build_planet
from assets.destruction import build_asteroid_debris_field, build_volumetric_ash_wisps
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[8]
    # Cold stark backlighting from far upper-right so dark Death Star & ember rocks silhouette cleanly
    sun_dir = Vector((0.78, 0.36, 0.48)).normalized()
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.0,
        sun_dir=sun_dir,
        fill_strength=0.035,
        star_density=1.15,
        bloom_threshold=1.50,
        bloom_strength=0.28,
        streak_threshold=2.20,
        fade_to_black_frames=(212, spec["frames"]),
        motion_blur=motion_blur,
        volume_step_rate=2.2,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    # Strictly disable any intact planet object (hide_render=True -> ZERO blue horizon/atmosphere!)
    dead_planet = build_planet(name="DestroyedPlanetDisabled", location=(0.0, 200.0, 0.0), radius=120.0, sun_dir=sun_dir)
    dead_planet["set_hidden"](True)

    # Colossal dark intact Death Star looming silently in the deep distance (clearly silhouetted right-center)
    build_death_star(
        name="DeathStarGraveyard",
        location=(52.0, 660.0, 24.0),
        rotation=(math.radians(-10.0), math.radians(14.0), math.radians(138.0)),
        radius=165.0,
        include_greebles=True,
        include_turrets=False,
        include_dish=True,
        frame_start=1,
        frame_end=spec["frames"],
    )

    # Drifting backlit ember-crusted 3D asteroid chunks cooling gradually across Shot 08
    _, _, em_sock = build_asteroid_debris_field(
        center=Vector((0.0, 130.0, 0.0)),
        count=145,
        min_radius=32.0,
        max_radius=210.0,
        size_range=(0.9, 9.2),
        emission_strength=3.2,
        drift_frames=(1, spec["frames"]),
        drift_speed=0.18,
        seed=808,
    )
    em_sock.default_value = 3.8
    em_sock.keyframe_insert("default_value", frame=1)
    em_sock.default_value = 1.1
    em_sock.keyframe_insert("default_value", frame=spec["frames"])

    # Faint drifting volumetric ash wisps catching distant sunlight
    build_volumetric_ash_wisps(center=Vector((0.0, 185.0, 0.0)), count=7, spread=130.0, seed=88)

    # Shallow-DOF slow drifting camera past foreground silhouetted ember chunks
    cam = create_cinema_camera(
        "Shot08Cam",
        lens=52.0,
        fstop=2.2,
        focus_distance=110.0,
        clip_end=4000.0,
        scene=scene,
    )
    keyframe_camera_track(cam, [
        (1, (-18.0, -32.0, 8.0), (22.0, 760.0, 18.0), -1.2),
        (spec["frames"], (-6.0, 4.0, 12.0), (38.0, 760.0, 22.0), 0.6),
    ])
    scene.camera = cam
    return scene
