"""Shot 07 (1:01-1:12, 264f): Impact & Planetary Obliteration."""

import math
import bpy
from mathutils import Vector

from assets.world_continuity import initialize_shot_world, DEFAULT_RES_X, DEFAULT_RES_Y
from assets.planet import build_planet
from assets.superlaser import build_composite_superlaser_beam
from assets.destruction import (
    build_fractured_crust_shards,
    build_blackbody_fireball,
    build_planar_shockwave,
    build_asteroid_debris_field,
)
from shots.common import SHOT_SPECS, create_cinema_camera, keyframe_camera_track


def build_scene(res_x=DEFAULT_RES_X, res_y=DEFAULT_RES_Y, samples=96, motion_blur=True):
    spec = SHOT_SPECS[7]
    sun_dir = Vector((0.76, -0.44, 0.48)).normalized()
    scene, backend = initialize_shot_world(
        samples=samples,
        res_x=res_x,
        res_y=res_y,
        exposure=-0.78,
        sun_dir=sun_dir,
        fill_strength=0.04,
        bloom_threshold=1.35,
        bloom_strength=0.38,
        streak_threshold=1.75,
        streak_tint=(1.0, 0.86, 0.62, 1.0),
        motion_blur=motion_blur,
        volume_step_rate=1.8,
    )
    scene.frame_start = 1
    scene.frame_end = spec["frames"]

    p_radius = 112.0
    impact_dir = Vector((-0.78, -0.58, 0.22)).normalized()
    impact_surface = impact_dir * p_radius

    planet = build_planet(
        name="DoomedPlanet",
        location=(0.0, 0.0, 0.0),
        radius=p_radius,
        sun_dir=sun_dir,
        impact_point=impact_dir,
        impact_progress=0.0,
    )
    planet["keyframe_impact"](1, 0.0)
    planet["keyframe_impact"](16, 0.0)
    planet["keyframe_impact"](56, 0.58)
    planet["keyframe_impact"](126, 0.96)
    planet["keyframe_impact"](200, 1.0)
    planet["surface"].hide_render = False
    planet["surface"].keyframe_insert("hide_render", frame=1)
    planet["surface"].keyframe_insert("hide_render", frame=155)
    planet["surface"].hide_render = True
    planet["surface"].keyframe_insert("hide_render", frame=156)
    planet["clouds"].keyframe_insert("hide_render", frame=1)
    planet["clouds"].keyframe_insert("hide_render", frame=145)
    planet["clouds"].hide_render = True
    planet["clouds"].keyframe_insert("hide_render", frame=146)
    planet["atmosphere"].keyframe_insert("hide_render", frame=1)
    planet["atmosphere"].keyframe_insert("hide_render", frame=145)
    planet["atmosphere"].hide_render = True
    planet["atmosphere"].keyframe_insert("hide_render", frame=146)

    beam_start = Vector((-540.0, -240.0, 62.0))
    beam = build_composite_superlaser_beam(
        name="ImpactBeam",
        start=beam_start,
        end=impact_surface,
        core_radius=2.2,
        jacket_radius=4.8,
        sheath_radius=12.5,
        spark_count=90,
        frame_start=1,
        frame_end=110,
        core_strength=34.0,
        jacket_strength=14.0,
        sheath_em_strength=1.1,
    )
    for obj in [beam["core"], beam["jacket"], beam["sheath"]] + beam["sparks"]:
        obj.hide_render = False
        obj.keyframe_insert("hide_render", frame=1)
        obj.keyframe_insert("hide_render", frame=96)
        obj.hide_render = True
        obj.keyframe_insert("hide_render", frame=97)

    build_fractured_crust_shards(
        center=Vector((0.0, 0.0, 0.0)),
        radius=p_radius,
        count=108,
        frame_start=1,
        frame_rupture=24,
        frame_end=spec["frames"],
        impact_dir=impact_dir,
    )

    build_blackbody_fireball(
        center=impact_surface * 0.45,
        radius_start=18.0,
        radius_end=175.0,
        frame_start=18,
        frame_end=spec["frames"],
    )

    build_planar_shockwave(
        center=Vector((0.0, 0.0, 0.0)),
        tilt_euler=(math.radians(66.0), math.radians(-18.0), math.radians(14.0)),
        radius_start=26.0,
        radius_end=440.0,
        frame_start=48,
        frame_end=210,
    )

    build_asteroid_debris_field(
        center=Vector((0.0, 0.0, 0.0)),
        count=190,
        min_radius=55.0,
        max_radius=310.0,
        size_range=(1.4, 12.0),
        emission_strength=4.8,
        explode_frames=(22, spec["frames"]),
    )

    ld = bpy.data.lights.new("DetonationCoreLight", type="POINT")
    ld.color = (1.0, 0.56, 0.18)
    ld.shadow_soft_size = 18.0
    lo = bpy.data.objects.new("DetonationCoreLight", ld)
    lo.location = impact_surface * 0.3
    scene.collection.objects.link(lo)
    ld.energy = 0.0
    ld.keyframe_insert("energy", frame=1)
    ld.energy = 600000.0
    ld.keyframe_insert("energy", frame=36)
    ld.energy = 1400000.0
    ld.keyframe_insert("energy", frame=126)
    ld.energy = 350000.0
    ld.keyframe_insert("energy", frame=spec["frames"])

    cam = create_cinema_camera("Shot07Cam", lens=32.0, clip_end=4500.0, scene=scene)
    keyframe_camera_track(cam, [
        (1, (48.0, -450.0, 36.0), (-8.0, 0.0, 0.0), 0.0),
        (126, (56.0, -495.0, 44.0), (0.0, 0.0, 0.0), -2.5),
        (spec["frames"], (68.0, -540.0, 52.0), (6.0, 0.0, 0.0), -4.0),
    ])
    scene.camera = cam
    return scene
