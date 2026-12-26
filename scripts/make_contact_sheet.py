"""Build labeled 4x2 Director's Contact Sheet from the 8 Stage 1 full-res hero stills."""

import argparse
import json
import os
from PIL import Image, ImageDraw, ImageFont

SHOT_TITLES = {
    1: ("SHOT 01", "Shadow Over Paradise", "0:00–0:09"),
    2: ("SHOT 02", "Living Megastructure Flyover", "0:09–0:21"),
    3: ("SHOT 03", "Equatorial Trench & Focusing Shaft", "0:21–0:32"),
    4: ("SHOT 04", "Dish Alignment & Retro Target Lock", "0:32–0:44"),
    5: ("SHOT 05", "Multi-Stage Charge & Convergence", "0:44–0:53"),
    6: ("SHOT 06", "The Beam Chase (Hero)", "0:53–1:01"),
    7: ("SHOT 07", "Impact & Planetary Obliteration", "1:01–1:12"),
    8: ("SHOT 08", "Silent Deep-Space Graveyard", "1:12–1:24"),
}


def _load_font(size, bold=True):
    candidates = [
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_contact_sheet(stills_dir, out_path, timings_json=None, cols=2, rows=4, tile_w=960, tile_h=402):
    timing_map = {}
    if timings_json and os.path.exists(timings_json):
        with open(timings_json, "r", encoding="utf-8") as fh:
            for rec in json.load(fh):
                timing_map[rec["shot"]] = rec

    pad = 24
    header_h = 96
    label_h = 44
    canvas_w = pad + cols * (tile_w + pad)
    canvas_h = header_h + pad + rows * (tile_h + label_h + pad)

    sheet = Image.new("RGB", (canvas_w, canvas_h), (8, 10, 14))
    draw = ImageDraw.Draw(sheet)

    title_font = _load_font(34, bold=True)
    sub_font = _load_font(18, bold=False)
    label_font = _load_font(18, bold=True)
    meta_font = _load_font(15, bold=False)

    draw.text((pad, 20), "PRIMARY IGNITION  —  STAGE 1 DIRECTOR'S CONTACT SHEET", fill=(238, 244, 248), font=title_font)
    draw.text(
        (pad, 62),
        "Blender 4.5.18 LTS · Cycles CPU + OpenImageDenoise (RGB_ALBEDO_NORMAL) · AgX Medium High Contrast · 1920×804 (2.39:1) · 96 spp · 24fps",
        fill=(140, 165, 185),
        font=sub_font,
    )

    for shot_idx in range(1, 9):
        r = (shot_idx - 1) // cols
        c = (shot_idx - 1) % cols
        x = pad + c * (tile_w + pad)
        y = header_h + pad + r * (tile_h + label_h + pad)

        # Find rendered still for this shot
        matches = sorted(
            f for f in os.listdir(stills_dir) if f.startswith(f"shot_{shot_idx:02d}_") and f.endswith(".png")
        )
        draw.rectangle([x - 2, y - 2, x + tile_w + 1, y + tile_h + label_h + 1], outline=(48, 60, 74), width=2)
        if matches:
            img_path = os.path.join(stills_dir, matches[-1])
            tile = Image.open(img_path).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(tile, (x, y))
        else:
            draw.rectangle([x, y, x + tile_w, y + tile_h], fill=(22, 18, 20))
            draw.text((x + 24, y + tile_h // 2), f"MISSING SHOT {shot_idx:02d}", fill=(255, 100, 90), font=label_font)

        # Label bar
        draw.rectangle([x, y + tile_h, x + tile_w, y + tile_h + label_h], fill=(16, 20, 26))
        code, title, tc = SHOT_TITLES[shot_idx]
        rec = timing_map.get(shot_idx)
        meta = f"TC {tc}"
        if rec:
            meta += f"  ·  f{rec['frame']:04d}  ·  {rec['render_sec']:.1f}s @ {rec['samples']} spp"
        draw.text((x + 14, y + tile_h + 11), f"{code} — {title}", fill=(120, 232, 150), font=label_font)
        bbox = draw.textbbox((0, 0), meta, font=meta_font)
        tw = bbox[2] - bbox[0]
        draw.text((x + tile_w - tw - 14, y + tile_h + 14), meta, fill=(185, 198, 210), font=meta_font)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    sheet.save(out_path, optimize=True)
    print(f"Saved contact sheet: {out_path} ({canvas_w}x{canvas_h})")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--stills-dir", default="renders/stage1/stills")
    p.add_argument("--out", default="renders/stage1/directors_contact_sheet.png")
    p.add_argument("--timings", default="renders/stage1/still_timings.json")
    a = p.parse_args()
    build_contact_sheet(a.stills_dir, a.out, a.timings)
