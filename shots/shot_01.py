"""Shot 01 (0:00-0:09, 216f): Shadow Over Paradise."""

import math
from mathutils import Vector

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.death_star import build_death_star
from assets.planet import build_planet
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[1]
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.15,
        sun_dir=Vector((0.82, -0.34, 0.45)),
        fill_strength=0.055,
        bloom_threshold=1.55,
        bloom_strength=0.28,
        motion_blur=motion_blur,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    # Sunlit terrestrial planet framed ahead-right, unobstructed & serene
    build_planet(
        name="ParadisePlanet",
        location=(74.0, 415.0, -16.0),
        radius=62.0,
        sun_dir=Vector((0.82, -0.34, 0.45)),
        impact_progress=0.0,
    )

    # Colossal dark rim of the Death Star creeping cleanly across the upper-left ~25% of frame, eclipsing stars
    ds = build_death_star(
        name="DeathStarRim",
        location=(-258.0, 152.0, 138.0),
        rotation=(math.radians(-16.0), math.radians(18.0), math.radians(-115.0)),
        radius=250.0,
        include_greebles=True,
        include_turrets=False,
        include_dish=True,
        frame_start=1,
        frame_end=spec["frames"],
    )
    root = ds["root"]
    root.keyframe_insert("location", frame=1)
    root.location = Vector((-236.0, 146.0, 118.0))
    root.keyframe_insert("location", frame=spec["frames"])

    cam = create_cinema_camera("Shot01Cam", lens=36.0, clip_end=4000.0, scene=scene)
    keyframe_camera_track(cam, [
        (1, (0.0, -28.0, 0.0), (36.0, 415.0, -8.0), 0.0),
        (spec["frames"], (14.0, 38.0, -2.0), (48.0, 415.0, -12.0), 0.0),
    ])
    scene.camera = cam
    return scene
