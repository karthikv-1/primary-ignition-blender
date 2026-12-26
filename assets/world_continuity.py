"""Global world continuity: Cycles config, AgX color management, starfield, sun, and compositor."""

import math
import os
import bpy
from mathutils import Vector

# Fixed global sun direction vector (normalized): points FROM origin TOWARD the sun.
# Upper-right-front relative to default +Y camera forward, giving crisp diagonal shadows
# across hull greebles and dramatic terminator crescents on the terrestrial world.
SUN_DIR = Vector((0.76, -0.42, 0.49)).normalized()
SUN_ANGULAR_DIAMETER_RAD = math.radians(0.53)  # Realistic solar disk angular size (0.53 deg)
SUN_COLOR = (1.0, 0.965, 0.915)
SUN_STRENGTH = 6.2

SPACE_FILL_COLOR = (0.42, 0.58, 1.0)
SPACE_FILL_STRENGTH = 0.045

DEFAULT_RES_X = 1920
DEFAULT_RES_Y = 804
DEFAULT_FPS = 24


def clear_scene():
    """Reset the current Blender file cleanly for deterministic shot building."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def detect_gpu_backend():
    """Return ('OPTIX'|'CUDA'|'CPU', device_name)."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:
        return ("CPU", f"CPU ({os.cpu_count() or 1} threads)")

    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devices = [d for d in prefs.devices if d.type == backend]
            if gpu_devices:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                return (backend, gpu_devices[0].name)
        except Exception:
            continue
    return ("CPU", f"CPU ({os.cpu_count() or 1} threads)")


def configure_cycles(
    scene=None,
    res_x=DEFAULT_RES_X,
    res_y=DEFAULT_RES_Y,
    fps=DEFAULT_FPS,
    samples=96,
    adaptive_threshold=0.02,
    motion_blur=True,
    shutter=0.5,
    volume_step_rate=1.8,
    volume_max_steps=64,
):
    """Auto-configure Cycles for the fastest photorealistic path on this machine."""
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    backend, _device_name = detect_gpu_backend()

    cycles = scene.cycles
    if backend in ("OPTIX", "CUDA"):
        cycles.device = "GPU"
    else:
        cycles.device = "CPU"
        scene.render.threads_mode = "AUTO"

    cycles.samples = int(samples)
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = max(adaptive_threshold, 0.025) if samples >= 64 else max(adaptive_threshold, 0.038)
    cycles.adaptive_min_samples = max(8, min(18, int(samples // 5)))
    cycles.use_light_tree = False  # Prevents giant Light Tree memory/CPU overhead from hull windows & greeble emitters

    cycles.use_denoising = True
    try:
        cycles.denoiser = "OPENIMAGEDENOISE" if backend == "CPU" else "OPTIX"
    except Exception:
        cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    try:
        cycles.denoising_prefilter = "ACCURATE"
    except Exception:
        pass

    # Balanced bounce budget specified for theatrical speed on CPU & GPU.
    cycles.max_bounces = 6
    cycles.diffuse_bounces = 3
    cycles.glossy_bounces = 3
    cycles.transmission_bounces = 4
    cycles.transparent_max_bounces = 6
    cycles.volume_bounces = 2
    cycles.sample_clamp_direct = 0.0
    cycles.sample_clamp_indirect = 12.0
    cycles.caustics_reflective = False
    cycles.caustics_refractive = False

    # Fast high-quality volume stepping.
    cycles.volume_step_rate = volume_step_rate
    cycles.volume_preview_step_rate = max(1.5, volume_step_rate)
    cycles.volume_max_steps = volume_max_steps

    # Output format & motion blur.
    scene.render.resolution_x = int(res_x)
    scene.render.resolution_y = int(res_y)
    scene.render.resolution_percentage = 100
    scene.render.fps = int(fps)
    scene.render.fps_base = 1.0
    scene.render.use_motion_blur = bool(motion_blur)
    scene.render.motion_blur_shutter = float(shutter)
    scene.render.motion_blur_position = "CENTER"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True

    configure_color_management(scene, exposure=0.0)
    return backend


def configure_color_management(scene=None, exposure=0.0, look="AgX - Medium High Contrast"):
    """Apply locked AgX theatrical color management."""
    scene = scene or bpy.context.scene
    vs = scene.view_settings
    scene.display_settings.display_device = "sRGB"
    try:
        vs.view_transform = "AgX"
    except Exception:
        vs.view_transform = "Filmic"

    for candidate in (look, "AgX - Punchy", "AgX - High Contrast", "None"):
        try:
            vs.look = candidate
            break
        except Exception:
            continue

    vs.exposure = float(exposure)
    vs.gamma = 1.0


def build_starfield_world(scene=None, name="PrimaryIgnitionWorld", star_density=1.0, space_brightness=1.0):
    """Create a deep physically sharp 3D procedural starfield shader (no blurry purple nebulae)."""
    scene = scene or bpy.context.scene
    world = bpy.data.worlds.new(name)
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0

    texcoord = nt.nodes.new("ShaderNodeTexCoord")

    # Three crisp Voronoi star layers at different angular scales & rarities.
    layer_specs = [
        # (scale, cutoff, intensity, color_bias)
        (165.0 * star_density, 0.068, 7.2, 0.15),   # Rare bright foreground stars
        (360.0 * star_density, 0.056, 3.4, 0.0),    # Medium crisp pinpricks
        (720.0 * star_density, 0.048, 1.45, -0.1),  # Fine distant star field
    ]

    add_total = None
    for idx, (scale, cutoff, intensity, bias) in enumerate(layer_specs):
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "F1"
        vor.inputs["Scale"].default_value = scale
        vor.inputs["Randomness"].default_value = 0.92
        nt.links.new(texcoord.outputs["Generated"], vor.inputs["Vector"])

        # Map Voronoi F1 distance tightly to sharp circular pinpoints.
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = cutoff
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        nt.links.new(vor.outputs["Distance"], mr.inputs["Value"])

        # Sharpen profile (pow 4.5 -> pinpoint disk with crisp sub-pixel edge).
        pwr = nt.nodes.new("ShaderNodeMath")
        pwr.operation = "POWER"
        pwr.inputs[1].default_value = 4.2
        nt.links.new(mr.outputs["Result"], pwr.inputs[0])

        # Temperature tint derived from Voronoi cell color X channel (cool blue-white to warm amber).
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vor.outputs["Color"], sep.inputs["Color"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        elems = ramp.color_ramp.elements
        elems[0].position = 0.0
        elems[0].color = (0.68, 0.83, 1.0, 1.0)   # O/B blue-white
        elems[1].position = 1.0
        elems[1].color = (1.0, 0.84, 0.66, 1.0)   # K warm amber-white
        mid = ramp.color_ramp.elements.new(0.45 + bias * 0.2)
        mid.color = (0.98, 0.99, 1.0, 1.0)        # Crisp A/F white
        nt.links.new(sep.outputs["Red"], ramp.inputs["Fac"])

        # Brightness variation per star using cell color G channel.
        b_mr = nt.nodes.new("ShaderNodeMapRange")
        b_mr.clamp = True
        b_mr.inputs["From Min"].default_value = 0.0
        b_mr.inputs["From Max"].default_value = 1.0
        b_mr.inputs["To Min"].default_value = intensity * 0.28
        b_mr.inputs["To Max"].default_value = intensity
        nt.links.new(sep.outputs["Green"], b_mr.inputs["Value"])

        mul_int = nt.nodes.new("ShaderNodeMath")
        mul_int.operation = "MULTIPLY"
        nt.links.new(pwr.outputs["Value"], mul_int.inputs[0])
        nt.links.new(b_mr.outputs["Result"], mul_int.inputs[1])

        mul_col = nt.nodes.new("ShaderNodeVectorMath")
        mul_col.operation = "SCALE"
        nt.links.new(ramp.outputs["Color"], mul_col.inputs[0])
        nt.links.new(mul_int.outputs["Value"], mul_col.inputs["Scale"])

        if add_total is None:
            add_total = mul_col
        else:
            nxt = nt.nodes.new("ShaderNodeVectorMath")
            nxt.operation = "ADD"
            nt.links.new(add_total.outputs["Vector"], nxt.inputs[0])
            nt.links.new(mul_col.outputs["Vector"], nxt.inputs[1])
            add_total = nxt

    # Near-black deep space floor (avoiding dead zero clip for subtle AgX toe).
    base = nt.nodes.new("ShaderNodeRGB")
    base.outputs[0].default_value = (
        0.00045 * space_brightness,
        0.00065 * space_brightness,
        0.00125 * space_brightness,
        1.0,
    )
    add_bg = nt.nodes.new("ShaderNodeVectorMath")
    add_bg.operation = "ADD"
    nt.links.new(base.outputs[0], add_bg.inputs[0])
    nt.links.new(add_total.outputs["Vector"], add_bg.inputs[1])

    nt.links.new(add_bg.outputs["Vector"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    try:
        world.cycles.sampling_method = "NONE"
    except Exception:
        pass
    return world


def _align_sun_direction(direction: Vector):
    """Return Euler rotation so a SUN lamp's local -Z light ray travels along -direction
    (i.e., light comes FROM `direction`)."""
    # A sun lamp shines along its local -Z axis, so local +Z points toward the sun.
    return direction.normalized().to_track_quat("Z", "Y").to_euler()


def add_global_lights(scene=None, sun_dir=None, sun_strength=SUN_STRENGTH, fill_strength=SPACE_FILL_STRENGTH):
    """Add fixed global sun lamp (0.53 deg angular disk) and subtle cool space fill."""
    scene = scene or bpy.context.scene
    col = scene.collection
    sdir = Vector(sun_dir).normalized() if sun_dir is not None else SUN_DIR

    sun_data = bpy.data.lights.new("GlobalSun", type="SUN")
    sun_data.energy = float(sun_strength)
    sun_data.color = SUN_COLOR
    sun_data.angle = SUN_ANGULAR_DIAMETER_RAD
    sun_obj = bpy.data.objects.new("GlobalSun", sun_data)
    sun_obj.rotation_euler = _align_sun_direction(sdir)
    col.objects.link(sun_obj)

    fill_data = bpy.data.lights.new("SpaceBounceFill", type="SUN")
    fill_data.energy = float(fill_strength)
    fill_data.color = SPACE_FILL_COLOR
    fill_data.angle = math.radians(45.0)
    fill_obj = bpy.data.objects.new("SpaceBounceFill", fill_data)
    fill_dir = Vector((-sdir.x, -sdir.y * 0.6, -sdir.z * 0.4 + 0.35)).normalized()
    fill_obj.rotation_euler = _align_sun_direction(fill_dir)
    col.objects.link(fill_obj)
    return sun_obj, fill_obj


def setup_compositor(
    scene=None,
    bloom_threshold=1.35,
    bloom_strength=0.34,
    streak_threshold=1.85,
    streak_fade=0.90,
    streak_tint=(0.82, 0.96, 1.0, 1.0),
    dispersion=0.004,
    vignette_strength=0.18,
    grain_strength=0.020,
    fade_to_black_frames=None,
    flash_keyframes=None,
):
    """Build the unified theatrical anamorphic compositor grade shared by all 8 shots."""
    scene = scene or bpy.context.scene
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    rl.location = (-900, 0)

    # 1. Soft optical bloom (FOG_GLOW) — Clamp=True prevents half-float NaN black speckles on ultra-bright cores!
    fog_glow = nt.nodes.new("CompositorNodeGlare")
    fog_glow.location = (-620, 120)
    fog_glow.glare_type = "FOG_GLOW"
    fog_glow.quality = "HIGH"
    fog_glow.inputs["Threshold"].default_value = float(bloom_threshold)
    fog_glow.inputs["Clamp"].default_value = True
    fog_glow.inputs["Maximum"].default_value = 6.0
    fog_glow.inputs["Strength"].default_value = float(bloom_strength)
    fog_glow.inputs["Size"].default_value = 0.65
    nt.links.new(rl.outputs["Image"], fog_glow.inputs["Image"])

    # 2. Horizontal anamorphic streak flare (2 streaks, 0 deg)
    streaks = nt.nodes.new("CompositorNodeGlare")
    streaks.location = (-360, 120)
    streaks.glare_type = "STREAKS"
    streaks.quality = "HIGH"
    streaks.inputs["Threshold"].default_value = float(streak_threshold)
    streaks.inputs["Clamp"].default_value = True
    streaks.inputs["Maximum"].default_value = 6.0
    streaks.inputs["Streaks"].default_value = 2
    streaks.inputs["Streaks Angle"].default_value = 0.0
    streaks.inputs["Fade"].default_value = float(streak_fade)
    streaks.inputs["Color Modulation"].default_value = 0.08
    streaks.inputs["Strength"].default_value = 0.36
    streaks.inputs["Tint"].default_value = streak_tint
    nt.links.new(fog_glow.outputs["Image"], streaks.inputs["Image"])

    # 3. Subtle lens distortion + chromatic dispersion (0.004)
    lens = nt.nodes.new("CompositorNodeLensdist")
    lens.location = (-100, 120)
    lens.inputs["Distortion"].default_value = -0.006
    lens.inputs["Dispersion"].default_value = float(dispersion)
    lens.inputs["Fit"].default_value = True
    nt.links.new(streaks.outputs["Image"], lens.inputs["Image"])

    # 4. Gentle theatrical Color Balance (subtle cool shadows / clean highlights)
    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.location = (140, 120)
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.992, 0.996, 1.008)
    cb.gamma = (1.0, 1.0, 1.0)
    cb.gain = (1.02, 1.01, 0.995)
    nt.links.new(lens.outputs["Image"], cb.inputs["Image"])
    curr_out = cb.outputs["Image"]

    # 5. Subtle optical vignette (silky smooth corner falloff, zero hard oval edge)
    if vignette_strength > 0.0:
        mask = nt.nodes.new("CompositorNodeEllipseMask")
        mask.location = (-100, -240)
        mask.width = 1.08
        mask.height = 1.15
        mask.x = 0.5
        mask.y = 0.5

        blur = nt.nodes.new("CompositorNodeBlur")
        blur.location = (120, -240)
        blur.filter_type = "GAUSS"
        blur.use_relative = False
        blur.size_x = 280
        blur.size_y = 240
        nt.links.new(mask.outputs["Mask"], blur.inputs["Image"])

        mix_vig_fac = nt.nodes.new("CompositorNodeMath")
        mix_vig_fac.location = (320, -240)
        mix_vig_fac.operation = "MULTIPLY_ADD"
        mix_vig_fac.inputs[1].default_value = float(vignette_strength)
        mix_vig_fac.inputs[2].default_value = 1.0 - float(vignette_strength)
        nt.links.new(blur.outputs["Image"], mix_vig_fac.inputs[0])

        vig_mul = nt.nodes.new("CompositorNodeMixRGB")
        vig_mul.location = (440, 120)
        vig_mul.blend_type = "MULTIPLY"
        vig_mul.inputs["Fac"].default_value = 1.0
        nt.links.new(curr_out, vig_mul.inputs[1])
        nt.links.new(mix_vig_fac.outputs["Value"], vig_mul.inputs[2])
        curr_out = vig_mul.outputs["Image"]

    # 6. Fine 35mm film grain (subtle texture overlay)
    if grain_strength > 0.0:
        noise_tex = bpy.data.textures.new("FilmGrain35mm", type="NOISE")
        tex_node = nt.nodes.new("CompositorNodeTexture")
        tex_node.location = (220, -480)
        tex_node.texture = noise_tex
        tex_node.inputs["Scale"].default_value = (1.6, 1.6, 1.0)

        grain_mix = nt.nodes.new("CompositorNodeMixRGB")
        grain_mix.location = (660, 120)
        grain_mix.blend_type = "SOFT_LIGHT"
        grain_mix.inputs["Fac"].default_value = float(grain_strength)
        nt.links.new(curr_out, grain_mix.inputs[1])
        nt.links.new(tex_node.outputs["Value"], grain_mix.inputs[2])
        curr_out = grain_mix.outputs["Image"]

    # Optional white flash impulse (used for Shot 05 vacuum silence -> ignition flash).
    if flash_keyframes:
        flash_val = nt.nodes.new("CompositorNodeValue")
        flash_val.location = (660, -240)
        for frame, strength in flash_keyframes:
            flash_val.outputs[0].default_value = float(strength)
            flash_val.outputs[0].keyframe_insert("default_value", frame=int(frame))
        flash_add = nt.nodes.new("CompositorNodeMixRGB")
        flash_add.location = (860, 120)
        flash_add.blend_type = "ADD"
        nt.links.new(flash_val.outputs[0], flash_add.inputs["Fac"])
        nt.links.new(curr_out, flash_add.inputs[1])
        flash_add.inputs[2].default_value = (2.8, 3.2, 2.9, 1.0)
        curr_out = flash_add.outputs["Image"]

    # Optional smooth fade to black (Shot 08 ending).
    if fade_to_black_frames is not None:
        start_f, end_f = fade_to_black_frames
        fade_val = nt.nodes.new("CompositorNodeValue")
        fade_val.location = (860, -240)
        fade_val.outputs[0].default_value = 1.0
        fade_val.outputs[0].keyframe_insert("default_value", frame=int(start_f))
        fade_val.outputs[0].default_value = 0.0
        fade_val.outputs[0].keyframe_insert("default_value", frame=int(end_f))

        fade_mul = nt.nodes.new("CompositorNodeMixRGB")
        fade_mul.location = (1040, 120)
        fade_mul.blend_type = "MULTIPLY"
        fade_mul.inputs["Fac"].default_value = 1.0
        nt.links.new(curr_out, fade_mul.inputs[1])
        nt.links.new(fade_val.outputs[0], fade_mul.inputs[2])
        curr_out = fade_mul.outputs["Image"]

    comp = nt.nodes.new("CompositorNodeComposite")
    comp.location = (1260, 120)
    nt.links.new(curr_out, comp.inputs["Image"])
    return nt


def initialize_shot_world(
    samples=96,
    res_x=DEFAULT_RES_X,
    res_y=DEFAULT_RES_Y,
    exposure=0.0,
    look="AgX - Medium High Contrast",
    sun_dir=None,
    sun_strength=SUN_STRENGTH,
    fill_strength=SPACE_FILL_STRENGTH,
    star_density=1.0,
    bloom_threshold=1.35,
    bloom_strength=0.34,
    streak_threshold=1.85,
    streak_tint=(0.82, 0.96, 1.0, 1.0),
    fade_to_black_frames=None,
    flash_keyframes=None,
    motion_blur=True,
    volume_step_rate=1.8,
):
    """One-call reset + continuity setup shared by all 8 shot modules."""
    clear_scene()
    scene = bpy.context.scene
    backend = configure_cycles(
        scene,
        res_x=res_x,
        res_y=res_y,
        samples=samples,
        motion_blur=motion_blur,
        volume_step_rate=volume_step_rate,
    )
    configure_color_management(scene, exposure=exposure, look=look)
    build_starfield_world(scene, star_density=star_density)
    add_global_lights(scene, sun_dir=sun_dir, sun_strength=sun_strength, fill_strength=fill_strength)
    setup_compositor(
        scene,
        bloom_threshold=bloom_threshold,
        bloom_strength=bloom_strength,
        streak_threshold=streak_threshold,
        streak_tint=streak_tint,
        fade_to_black_frames=fade_to_black_frames,
        flash_keyframes=flash_keyframes,
    )
    return scene, backend
