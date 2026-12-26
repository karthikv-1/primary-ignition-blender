# Primary Ignition — Stage 1 Review Report

## Cloud Hardware & Headless Blender Environment
- **CPU**: 4 cores — Intel Xeon Platinum 8581C @ 2.10 GHz (AVX-512, AVX-512 BF16/FP16)
- **RAM**: 15 GiB total (8.0 GiB swap); peak Cycles RAM during Stage 1 stills: `253–275 MiB`
- **Disk**: 98 GiB total (`84 GiB` available)
- **GPU**: None detected (CPU-only multi-threaded Cycles path)
- **Blender**: `4.5.18 LTS` (`~/.local/opt/blender-4.5.18-linux-x64`, symlinked at `~/.local/bin/blender`, zero missing `ldd` libraries)
- **FFmpeg**: `6.1.1-3ubuntu5`
- **Python**: System `3.12.16` (`numpy 2.5.5`, `scipy 1.18.1`, `PIL`) · Blender bundled `3.11.15` (`numpy 1.26.4`, `scipy 1.17.1`)

## Cycles & Color Continuity Configuration
- **Backend**: Multi-threaded CPU + `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`, `ACCURATE` prefilter) + Adaptive Sampling
- **Bounces**: `max_bounces = 6`, `diffuse_bounces = 3`, `glossy_bounces = 3`, `transmission_bounces = 4`, `volume_bounces = 2`
- **Speed Optimizations**: `use_light_tree = False`, `world.cycles.sampling_method = 'NONE'` on sharp procedural starfield, `ao.samples = 1` (denoised cleanly by OIDN), `emission_sampling = 'NONE'` on decorative window/strobe/spark/debris shaders, `CompositorNodeGlare` `Clamp = True` (`Maximum = 6.0`) to eliminate half-float NaN black speckles on ultra-bright emission cores
- **Resolution & Optics**: `1920×804` (`2.39:1` scope), `24fps`, `use_motion_blur = True` (`shutter = 0.5`)
- **Color Management**: `AgX` / `AgX - Medium High Contrast`
- **Compositor**: `Glare (FOG_GLOW)` + horizontal `Glare (STREAKS, 2 streaks, 0°)` + `Lens Distortion (Dispersion = 0.004)` + subtle `Color Balance` + pixel-blurred vignette (`280×240 px`) + 35mm `SOFT_LIGHT` film grain

## Stage 1 Deliverables (Stored Locally in `renders/stage1/`, Git-Ignored)
1. **8 Full-Res Hero Stills** (`1920×804`, `96` samples + OIDN): `renders/stage1/stills/shot_01_f0148.png` … `shot_08_f0140.png`
2. **Labeled Contact Sheet**: `renders/stage1/directors_contact_sheet.png` (`1992×2000`, `2.8 MB`)
3. **84.0s Mastered Cinema Soundtrack**: `renders/stage1/primary_ignition_soundtrack.wav` (`48 kHz` stereo 24-bit PCM, BS.1770-4 measured `-15.68 LUFS`, true peak `-0.98 dBTP`, raw silence peak `0.0` in `50.25–50.75s` exact `500 ms` vacuum silence window)
4. **3 Audio-Muxed 4-Second Cycles Motion Proofs** (`960×402`, `24fps`, `96` frames each, `32` spp + OIDN + real 3D motion blur, H.264 + AAC 48 kHz stereo):
   - `renders/stage1/proof_01_living_station.mp4` (`830 KB`, Shot 02 `f105–200`, `12.2–15.0s/f`)
   - `renders/stage1/proof_02_beam_chase.mp4` (`839 KB`, continuous `50.0–54.0s`: Shot 05 `f145–216` convergence + `0.5s` silence/flash + recoil → Shot 06 `f1–24` 3D beam chase; `18.3–19.8s/f` S05, `9.7–10.9s/f` S06)
   - `renders/stage1/proof_03_planet_obliteration.mp4` (`1.6 MB`, Shot 07 `f96–155` rupture + Blackbody fireball + amber shockwave → Shot 08 `f1–36` pure black graveyard; `23.3–28.5s/f` S07, `19.2–20.7s/f` S08)

## Measured Full-Res Timings & Stage 2 ETA (`2,016` Frames @ `1920×804`)

| Shot | Title | Frames | Measured `96 spp` | Shot Total (`96 spp`) | Projected `128 spp` | Shot Total (`128 spp`) |
|---|---|---:|---:|---:|---:|---:|
| 01 | Shadow Over Paradise | 216 | `195.7s` | `11.74 h` | `260.9s` | `15.65 h` |
| 02 | Living Megastructure Flyover | 288 | `102.3s` | `8.18 h` | `136.4s` | `10.91 h` |
| 03 | Equatorial Trench & Focusing Shaft | 264 | `340.8s` | `24.99 h` | `454.3s` | `33.32 h` |
| 04 | Dish Alignment & Retro Target Lock | 288 | `88.1s` | `7.05 h` | `117.5s` | `9.40 h` |
| 05 | Multi-Stage Charge & Convergence | 216 | `181.3s` | `10.88 h` | `241.7s` | `14.50 h` |
| 06 | The Beam Chase | 192 | `139.7s` | `7.45 h` | `186.2s` | `9.93 h` |
| 07 | Impact & Planetary Obliteration | 264 | `283.9s` | `20.82 h` | `378.5s` | `27.76 h` |
| 08 | Silent Deep-Space Graveyard | 288 | `179.6s` | `14.37 h` | `239.5s` | `19.16 h` |
| **Total** | | **2,016** | **avg `188.3s/f`** | **`105.47 h` (4.39 d)** | **avg `251.1s/f`** | **`140.63 h` (5.86 d)** |

*Tip for Stage 2*: On this 4-core CPU box, rendering at `1920×804 @ 48–64 spp` + OIDN (or moving the repo to an NVIDIA RTX/A100/L4 cloud GPU via `scripts/render_resumable.py`, which auto-enables `OPTIX`) cuts the master render from ~4.4 days to ~1–3 hours on GPU (or ~2.2 days at 48 spp on this CPU).

## Stage 2 Director Polish Notes (Observed During Inspection)
1. **Shot 02 Hangar Cones (`assets/death_star.py`)**: Add a smooth longitudinal Z-height density fade inside `_create_hangar_cone_material` so the outer cone ends dissipate softly rather than ending at a visible geometric rim (`proof_01` frame `120`).
2. **Shot 01 Night-Side City Cluster (`assets/planet.py`)**: Optionally tighten `city_mr` `From Max` slightly so a single bright night-side coastal dot near the left terminator blends more organically into the city stipple field.
3. **Shot 07 Magma Veins & Crust Shards (`assets/planet.py`, `assets/destruction.py`)**: Further break up the Voronoi magma web with a low-frequency continental mask and darken crust shard tops slightly if an even harsher scorched contrast is desired.
4. **Shot 08 Asteroid Fissure Mask (`assets/destruction.py`)**: Current crimson-orange ember fissures look great at hero scale; optionally lower `em_sock` slightly further (`2.8 -> 1.8`) for a colder aftermath feel.
5. **Post-loudnorm exact digital zero**: Re-zero `50.25–50.75s` after `ffmpeg loudnorm` if exact `-inf dBFS` silence is preferred over `-81.1 dB RMS` lookahead floor.
