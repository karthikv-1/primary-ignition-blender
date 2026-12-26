"""Shot 05 (0:44-0:53, 216f): Multi-Stage Charge & Convergence."""

import math
import random
from mathutils import Vector

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.death_star import STATION_RADIUS, _basis_from_normal, build_death_star
from assets.superlaser import build_dish_convergence_fx, build_composite_superlaser_beam
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[5]
    sun_dir = Vector((0.76, -0.42, 0.49)).normalized()
    # Global 50.25-50.75s vacuum silence maps to local frames 150-162.
    flash_keys = [(1, 0.0), (149, 0.0), (151, 0.88), (159, 0.94), (164, 0.18), (170, 0.0)]
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=0.10,
        sun_dir=sun_dir,
        fill_strength=0.055,
        bloom_threshold=1.15,
        bloom_strength=0.46,
        streak_threshold=1.45,
        flash_keyframes=flash_keys,
        motion_blur=motion_blur,
        volume_step_rate=1.8,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    ds = build_death_star(
        name="DeathStarCharge",
        radius=STATION_RADIUS,
        include_greebles=True,
        include_turrets=False,
        include_dish=True,
        frame_start=1,
        frame_end=spec["frames"],
    )
    dish_axis = ds["dish_axis"]
    u_d, v_d, n_d = _basis_from_normal(dish_axis)
    focal = ds["focal_point"]

    build_dish_convergence_fx(
        parent=ds["root"],
        emitter_tips=ds["emitter_tips"],
        focal_point=focal,
        emitter_bases=ds["emitter_bases"],
        frame_start=1,
        frame_flash=150,
        frame_fire=162,
        frame_end=spec["frames"],
    )

    # Composite outgoing beam erupts at frame 162 off-screen
    beam_end = focal + dish_axis * 1100.0
    beam = build_composite_superlaser_beam(
        name="IgnitionBeam",
        start=focal,
        end=beam_end,
        core_radius=1.8,
        jacket_radius=4.2,
        sheath_radius=11.0,
        spark_count=120,
        frame_start=162,
        frame_end=spec["frames"],
        core_strength=34.0,
        jacket_strength=14.0,
        sheath_em_strength=1.2,
    )
    # Hide outgoing beam until ignition frame 162
    for obj in [beam["core"], beam["jacket"], beam["sheath"]] + beam["sparks"]:
        obj.hide_render = True
        obj.hide_viewport = True
        obj.keyframe_insert("hide_render", frame=1)
        obj.keyframe_insert("hide_render", frame=161)
        obj.hide_render = False
        obj.hide_viewport = False
        obj.keyframe_insert("hide_render", frame=162)

    # Tight oblique camera just outside dish rim with subtle handheld tremor & recoil kick
    cam = create_cinema_camera("Shot05Cam", lens=32.0, clip_end=4000.0, scene=scene)
    rng = random.Random(505)
    base_start = ds["dish_rim_center"] - u_d * 108.0 - v_d * 48.0 + n_d * 42.0
    base_end = ds["dish_rim_center"] - u_d * 100.0 - v_d * 42.0 + n_d * 48.0
    tgt_base = focal * 0.72 + ds["dish_center"] * 0.28
    keys = []
    for f in range(1, spec["frames"] + 1, 6):
        t = (f - 1) / (spec["frames"] - 1)
        amp = 0.22 + 1.15 * (t ** 2)
        if f >= 162:
            amp = 2.4 * math.exp(-(f - 162) / 18.0) + 0.35
        jitter = Vector((rng.uniform(-amp, amp), rng.uniform(-amp, amp), rng.uniform(-amp, amp)))
        recoil = (-dish_axis * 10.0 * math.exp(-(f - 162) / 14.0)) if f >= 162 else Vector((0, 0, 0))
        keys.append((f, base_start.lerp(base_end, t) + jitter + recoil, tgt_base + jitter * 0.5, -5.5 + rng.uniform(-0.8, 0.8)))
    keyframe_camera_track(cam, keys)
    scene.camera = cam
    return scene
