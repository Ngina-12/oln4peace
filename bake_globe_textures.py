#!/usr/bin/env python3
"""
Pre-bake the OLN4PEACE globe textures.

Does once, offline, what portal.html's buildEarthMaps() does in the browser on
every page load: the per-pixel gold/ocean grading of globecover.jpg, plus the
clearcoat / roughness / metalness ("ORM") map.

Usage (from the project root):
    python bake_globe_textures.py static/mobile/images/globecover.jpg

Writes next to the input file:
    globecover_color.webp   sRGB colour map (lossy)
    globecover_orm.webp     R=clearcoat, G=roughness, B=metalness (lossless)

Options:
    --quality N      WebP quality for the colour map (default 90)
    --orm-scale F    resize factor for the ORM map (default 0.5). The material
                     maps are smooth, so half resolution is visually identical
                     at globe size and much smaller. Use 1 for an exact match.

Requires: pillow, numpy
"""
import argparse
import io
from pathlib import Path

import numpy as np
from PIL import Image

GOLD = np.array([1.0, 0.76, 0.12])
OCEAN = np.array([0.51, 0.55, 0.54])


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def to_u8(x):
    # Matches JS Math.round(clamp(x, 0, 1) * 255); np.round would round half to even.
    return np.floor(np.clip(x, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def load_srgb(path):
    im = Image.open(path)
    icc = im.info.get("icc_profile")
    if icc:
        # Browsers convert tagged images to sRGB when drawing to a canvas; do the same.
        try:
            from PIL import ImageCms
            im = ImageCms.profileToProfile(
                im.convert("RGB"),
                ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"),
            )
        except Exception as exc:  # pragma: no cover
            print(f"warning: could not apply embedded ICC profile ({exc})")
    return im.convert("RGB")


def bake(rgb_img):
    rgb = np.asarray(rgb_img, dtype=np.float64) / 255.0
    r, b = rgb[..., 0], rgb[..., 2]

    mask = smoothstep(0.08, 0.22, b - r)
    m = mask[..., None]

    gold = rgb * 0.03 + rgb * GOLD * 0.97
    g_lum = (gold.max(axis=-1, keepdims=True) + gold.min(axis=-1, keepdims=True)) / 2.0
    gold = (g_lum + (gold - g_lum) * 1.35) * 1.15

    ocean = rgb * 0.4 + rgb * OCEAN * 0.6

    color = to_u8(gold * (1.0 - m) + ocean * m)

    clearcoat = 1.0 * (1.0 - mask) + 0.3 * mask
    roughness = 0.15 * (1.0 - mask) + 0.12 * mask
    metalness = 0.6 * (1.0 - mask) + 0.0 * mask
    orm = to_u8(np.stack([clearcoat, roughness, metalness], axis=-1))

    return color, orm


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("--quality", type=int, default=90)
    ap.add_argument("--orm-scale", type=float, default=0.5)
    args = ap.parse_args()

    src = load_srgb(args.input)
    color, orm = bake(src)

    color_path = args.input.with_name(args.input.stem + "_color.webp")
    orm_path = args.input.with_name(args.input.stem + "_orm.webp")

    Image.fromarray(color, "RGB").save(color_path, "WEBP", quality=args.quality, method=6)

    orm_img = Image.fromarray(orm, "RGB")
    if args.orm_scale != 1:
        w, h = orm_img.size
        orm_img = orm_img.resize(
            (max(1, round(w * args.orm_scale)), max(1, round(h * args.orm_scale))),
            Image.LANCZOS,
        )
    orm_img.save(orm_path, "WEBP", lossless=True, method=6)

    print(f"source : {args.input} ({src.size[0]}x{src.size[1]}, {args.input.stat().st_size / 1024:.0f} kB)")
    print(f"color  : {color_path} ({color_path.stat().st_size / 1024:.0f} kB)")
    print(f"orm    : {orm_path} ({orm_path.stat().st_size / 1024:.0f} kB)")


if __name__ == "__main__":
    main()