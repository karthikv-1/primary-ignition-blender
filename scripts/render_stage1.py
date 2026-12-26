"""Stage 1 orchestrator: 8 full-res hero stills, contact sheet, and 3 audio-muxed 4s Cycles motion proofs."""

import argparse
import glob
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from shots.common import SHOT_SPECS, FPS

STILLS_DIR = os.path.join(REPO_ROOT, "renders", "stage1", "stills")
PROOFS_DIR = os.path.join(REPO_ROOT, "renders", "stage1")
CACHE_FRAMES = os.path.join(REPO_ROOT, "cache", "proof_frames")
TIMINGS_JSON = os.path.join(REPO_ROOT, "renders", "stage1", "still_timings.json")
MASTER_WAV = os.path.join(REPO_ROOT, "renders", "stage1", "primary_ignition_soundtrack.wav")


def _blender_bin():
    local = os.path.expanduser("~/.local/bin/blender")
    return local if os.path.exists(local) else "blender"


def _run_blender_shot(shot, res, samples, start, end, out_dir, prefix, timings_json=None, overwrite=False, volume_step_rate=None, adaptive_threshold=None):
    cmd = [
        _blender_bin(), "--background", "--python-exit-code", "1",
        "--python", os.path.join(REPO_ROOT, "scripts", "render_resumable.py"),
        "--",
        "--shot", str(shot),
        "--res", res,
        "--samples", str(samples),
        "--start", str(start),
        "--end", str(end),
        "--out-dir", out_dir,
        "--prefix", prefix,
    ]
    if timings_json:
        cmd.extend(["--timings-json", timings_json])
    if overwrite:
        cmd.append("--overwrite")
    if volume_step_rate is not None:
        cmd.extend(["--volume-step-rate", str(volume_step_rate)])
    if adaptive_threshold is not None:
        cmd.extend(["--adaptive-threshold", str(adaptive_threshold)])
    print(f"[EXEC] {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)


def render_stills(overwrite=False, samples=96, only_shots=None):
    os.makedirs(STILLS_DIR, exist_ok=True)
    if overwrite and not only_shots and os.path.exists(TIMINGS_JSON):
        os.remove(TIMINGS_JSON)
    for shot_idx in range(1, 9):
        if only_shots and shot_idx not in only_shots:
            continue
        spec = SHOT_SPECS[shot_idx]
        hf = spec["hero_frame"]
        _run_blender_shot(
            shot=shot_idx,
            res="1920x804",
            samples=samples,
            start=hf,
            end=hf,
            out_dir=STILLS_DIR,
            prefix=f"shot_{shot_idx:02d}_f",
            timings_json=TIMINGS_JSON,
            overwrite=overwrite,
        )
    subprocess.run([
        sys.executable,
        os.path.join(REPO_ROOT, "scripts", "make_contact_sheet.py"),
        "--stills-dir", STILLS_DIR,
        "--out", os.path.join(PROOFS_DIR, "directors_contact_sheet.png"),
        "--timings", TIMINGS_JSON,
    ], check=True)


def _encode_png_sequence_with_audio(frame_paths, audio_segments, out_mp4):
    """Encode exact ordered PNG frame list + concatenated soundtrack segments into H.264 AAC MP4."""
    os.makedirs(CACHE_FRAMES, exist_ok=True)
    concat_txt = out_mp4 + ".frames.txt"
    with open(concat_txt, "w", encoding="utf-8") as fh:
        for p in frame_paths:
            fh.write(f"file '{os.path.abspath(p)}'\n")
            fh.write(f"duration {1.0 / FPS:.8f}\n")
        fh.write(f"file '{os.path.abspath(frame_paths[-1])}'\n")

    # Build audio slice (single or concatenated segments from 84s master soundtrack)
    audio_slice = out_mp4 + ".slice.wav"
    if len(audio_segments) == 1:
        t0, dur = audio_segments[0]
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", MASTER_WAV,
            "-c:a", "pcm_s24le", audio_slice,
        ], check=True)
    else:
        seg_files = []
        for idx, (t0, dur) in enumerate(audio_segments):
            sp = f"{out_mp4}.seg{idx}.wav"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", MASTER_WAV,
                "-c:a", "pcm_s24le", sp,
            ], check=True)
            seg_files.append(sp)
        alist = out_mp4 + ".audio.txt"
        with open(alist, "w", encoding="utf-8") as fh:
            for sp in seg_files:
                fh.write(f"file '{os.path.abspath(sp)}'\n")
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", alist, "-c:a", "pcm_s24le", audio_slice,
        ], check=True)
        for sp in seg_files + [alist]:
            os.remove(sp)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-i", audio_slice,
        "-vf", "fps=24,format=yuv420p",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17",
        "-c:a", "aac", "-b:a", "256k",
        "-shortest", "-movflags", "+faststart",
        out_mp4,
    ], check=True)

    os.remove(concat_txt)
    os.remove(audio_slice)
    print(f"[MP4] Saved {out_mp4} ({len(frame_paths)} frames, {os.path.getsize(out_mp4)/1024:.1f} KB)", flush=True)


def render_proofs(samples=36, res="960x402", overwrite=False):
    if not os.path.exists(MASTER_WAV):
        subprocess.run([sys.executable, "-m", "audio.sound_engine"], cwd=REPO_ROOT, check=True)

    proof_specs = [
        {
            "name": "proof_01_living_station",
            "slices": [(2, 105, 200)],  # 96 frames = 4.0s from Shot 02
            "audio": [(9.0 + 104.0 / FPS, 96.0 / FPS)],
        },
        {
            "name": "proof_02_beam_chase",
            # Shot 05 convergence + exact 0.5s silence (f150-162) + white flash + recoil -> Shot 06 beam chase
            "slices": [(5, 145, 216), (6, 1, 24)],  # 72 + 24 = 96 frames = 4.0s continuous timeline 50.0-54.0s!
            "audio": [(44.0 + 144.0 / FPS, 96.0 / FPS)],
        },
        {
            "name": "proof_03_planet_obliteration",
            # Shot 07 peak rupture + Blackbody fireball + shockwave -> Shot 08 silent pure-black debris field
            "slices": [(7, 96, 155), (8, 1, 36)],  # 60 + 36 = 96 frames = 4.0s
            "audio": [(61.0 + 95.0 / FPS, 60.0 / FPS), (72.0, 36.0 / FPS)],
        },
    ]

    for p in proof_specs:
        frame_paths = []
        p_dir = os.path.join(CACHE_FRAMES, p["name"])
        for shot_idx, s_f, e_f in p["slices"]:
            prefix = f"shot_{shot_idx:02d}_f"
            _run_blender_shot(
                shot=shot_idx,
                res=res,
                samples=samples,
                start=s_f,
                end=e_f,
                out_dir=p_dir,
                prefix=prefix,
                overwrite=overwrite,
                volume_step_rate=2.4,
                adaptive_threshold=0.03,
            )
            for f in range(s_f, e_f + 1):
                frame_paths.append(os.path.join(p_dir, f"{prefix}{f:04d}.png"))

        out_mp4 = os.path.join(PROOFS_DIR, f"{p['name']}.mp4")
        _encode_png_sequence_with_audio(frame_paths, p["audio"], out_mp4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["stills", "proofs", "all"], default="all")
    parser.add_argument("--samples-stills", type=int, default=96)
    parser.add_argument("--samples-proofs", type=int, default=36)
    parser.add_argument("--only-shots", type=str, default=None, help="Comma-separated shot indices for stills")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    only = [int(x) for x in args.only_shots.split(",")] if args.only_shots else None
    if args.mode in ("stills", "all"):
        render_stills(overwrite=args.overwrite, samples=args.samples_stills, only_shots=only)
    if args.mode in ("proofs", "all"):
        render_proofs(samples=args.samples_proofs, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
