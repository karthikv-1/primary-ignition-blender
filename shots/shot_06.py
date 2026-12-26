"""Shot 06 (0:53-1:01, 192f): The Beam Chase (Hero Shot)."""

import math
from mathutils import Vector

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.planet import build_planet
from assets.superlaser import build_composite_superlaser_beam
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[6]
    sun_dir = Vector((0.80, -0.35, 0.48)).normalized()
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.05,
        sun_dir=sun_dir,
        fill_strength=0.04,
        star_density=1.18,
        bloom_threshold=1.15,
        bloom_strength=0.45,
        streak_threshold=1.45,
        motion_blur=motion_blur,
        volume_step_rate=1.6,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    # Sunlit terrestrial planet rapidly growing ahead along the beam axis
    planet_pos = Vector((0.0, 980.0, -14.0))
    build_planet(
        name="TargetPlanetAhead",
        location=planet_pos,
        radius=128.0,
        sun_dir=sun_dir,
        impact_progress=0.0,
    )

    # Composite hero superlaser shaft ripping from behind camera straight toward planet
    build_composite_superlaser_beam(
        name="HeroChaseBeam",
        start=Vector((0.0, -240.0, 0.0)),
        end=Vector((0.0, 865.0, -12.0)),
        core_radius=1.35,
        jacket_radius=3.6,
        sheath_radius=12.5,
        spark_count=220,
        frame_start=1,
        frame_end=spec["frames"],
        core_strength=32.0,
        jacket_strength=14.0,
        sheath_em_strength=1.25,
    )

    # High-speed parallel 3D chase camera hurtling forward beside the shaft toward the planet
    cam = create_cinema_camera("Shot06Cam", lens=28.0, clip_start=0.5, clip_end=3500.0, scene=scene)
    keyframe_camera_track(cam, [
        (1, (-16.5, -60.0, 4.8), (6.0, 420.0, -6.0), -11.0),
        (96, (-13.2, 260.0, 2.4), (3.5, 760.0, -10.0), -8.5),
        (spec["frames"], (-11.0, 565.0, -0.5), (1.0, 980.0, -14.0), -6.5),
    ])
    scene.camera = cam
    return scene
