"""Resumable headless Blender Cycles frame-sequence renderer.

Usage:
  blender --background --python scripts/render_resumable.py -- \
    --shot 1 --res 1920x804 --samples 96 --start 148 --end 148 \
    --out-dir renders/stage1/stills --prefix shot_01_
"""

import argparse
import importlib
import json
import os
import sys
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import bpy
from shots.common import SHOT_SPECS


def _parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Resumable Cycles shot renderer")
    parser.add_argument("--shot", type=int, required=True, choices=sorted(SHOT_SPECS.keys()))
    parser.add_argument("--res", type=str, default="1920x804", help="WIDTHxHEIGHT")
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--start", type=int, default=None, help="1-indexed local start frame")
    parser.add_argument("--end", type=int, default=None, help="1-indexed local end frame")
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--prefix", type=str, default=None)
    parser.add_argument("--no-motion-blur", action="store_true")
    parser.add_argument("--adaptive-threshold", type=float, default=None)
    parser.add_argument("--volume-step-rate", type=float, default=None)
    parser.add_argument("--save-blend", type=str, default=None)
    parser.add_argument("--timings-json", type=str, default=None)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args(argv)


def main():
    args = _parse_args()
    spec = SHOT_SPECS[args.shot]
    res_x, res_y = [int(x) for x in args.res.lower().split("x")]
    start_f = args.start if args.start is not None else 1
    end_f = args.end if args.end is not None else spec["frames"]
    prefix = args.prefix if args.prefix is not None else f"shot_{args.shot:02d}_f"

    os.makedirs(args.out_dir, exist_ok=True)

    # Check if all requested frames already exist before building scene.
    missing = []
    for f in range(start_f, end_f + 1):
        out_path = os.path.join(args.out_dir, f"{prefix}{f:04d}.png")
        if args.overwrite or not (os.path.exists(out_path) and os.path.getsize(out_path) > 1024):
            missing.append((f, out_path))

    if not missing:
        print(f"[SKIP] Shot {args.shot:02d} frames {start_f}-{end_f} already rendered in {args.out_dir}")
        return

    mod = importlib.import_module(spec["module"])
    t_build0 = time.time()
    scene = mod.build_scene(
        res_x=res_x,
        res_y=res_y,
        samples=args.samples,
        motion_blur=not args.no_motion_blur,
    )
    if args.adaptive_threshold is not None:
        scene.cycles.adaptive_threshold = float(args.adaptive_threshold)
    if args.volume_step_rate is not None:
        scene.cycles.volume_step_rate = float(args.volume_step_rate)
    t_build = time.time() - t_build0

    if args.save_blend:
        os.makedirs(os.path.dirname(args.save_blend) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)

    timings = []
    for f, out_path in missing:
        scene.frame_set(f)
        scene.render.filepath = out_path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        size_kb = os.path.getsize(out_path) / 1024.0 if os.path.exists(out_path) else 0.0
        print(f"[DONE] Shot {args.shot:02d} f{f:04d}/{end_f:04d} -> {out_path} ({dt:.2f}s, {size_kb:.1f} KB)", flush=True)
        timings.append({
            "shot": args.shot,
            "frame": f,
            "res": args.res,
            "samples": args.samples,
            "render_sec": round(dt, 3),
            "build_sec": round(t_build, 3),
            "path": out_path,
        })

    if args.timings_json:
        os.makedirs(os.path.dirname(args.timings_json) or ".", exist_ok=True)
        existing = []
        if os.path.exists(args.timings_json):
            try:
                with open(args.timings_json, "r", encoding="utf-8") as fh:
                    existing = json.load(fh)
            except Exception:
                existing = []
        existing.extend(timings)
        with open(args.timings_json, "w", encoding="utf-8") as fh:
            json.dump(existing, fh, indent=2)


if __name__ == "__main__":
    main()
