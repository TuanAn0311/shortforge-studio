"""Normalize high-resolution whole-character owl variants and install them.

The AI-generated transparent PNGs live in sources/full_regen/<pose>_<kind>.png.
Run without flags to inspect candidates in sources/normalized_regen; add --apply
to back up and replace the 46 animation variants after all checks pass.
"""
from __future__ import annotations

import argparse
import json
import shutil

import numpy as np
from PIL import Image

from generate_mascot_variants import ALREADY_OPEN, POSES, ROOT, SIZE, VARIANTS, alignment, rgba, warp


ALREADY_CLOSED = {
    "idea_jump", "idea_thankyou", "react_cheer", "react_sleepy", "talk_laugh",
    "react_confident",  # Sunglasses hide the eyelids.
}
GENERATED = ROOT / "sources" / "full_regen"
CANDIDATES = ROOT / "sources" / "normalized_regen"
BACKUPS = ROOT / "sources" / "variants_before_full_regen"


def clean_generated(path):
    """Discard low-opacity color specks before reducing the image to 540 px."""
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA")).copy()
    alpha = pixels[:, :, 3].astype(np.float32)
    pixels[:, :, 3] = np.rint(np.clip((alpha - 16) * (255 / 239), 0, 255)).astype(np.uint8)
    return np.asarray(Image.fromarray(pixels).resize(SIZE, Image.Resampling.LANCZOS)).copy()


def candidate_for(pose: str, kind: str) -> tuple[np.ndarray, int, float]:
    base = rgba(POSES / f"{pose}.png")
    if (kind == "open" and pose in ALREADY_OPEN) or (kind == "blink" and pose in ALREADY_CLOSED):
        return base, 0, 1.0
    path = GENERATED / f"{pose}_{kind}.png"
    if not path.is_file():
        raise FileNotFoundError(path)
    edited = clean_generated(path)
    transform, inliers = alignment(edited, base)
    scale = np.hypot(transform[0, 0], transform[1, 0])
    if inliers < 50 or not 0.96 < scale < 1.04 or np.max(np.abs(transform[:, 2])) > 15:
        raise ValueError(f"Alignment drift for {pose}_{kind}: {inliers} matches, scale {scale:.3f}")
    edited = warp(edited, transform)
    foreground = edited[:, :, 3] > 128
    reference = base[:, :, 3] > 128
    overlap = np.logical_and(foreground, reference).sum() / np.logical_or(foreground, reference).sum()
    if overlap < 0.90:
        raise ValueError(f"Silhouette drift for {pose}_{kind}: {overlap:.3f}")
    return edited, inliers, float(overlap)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Back up and replace the active variants")
    args = parser.parse_args()
    poses = json.loads((ROOT / "meta.json").read_text(encoding="utf-8"))["poses"]
    CANDIDATES.mkdir(parents=True, exist_ok=True)
    names = []
    for pose in poses:
        for kind in ("blink", "open"):
            name = f"{pose}_{kind}.png"
            pixels, inliers, overlap = candidate_for(pose, kind)
            if pixels.shape != (540, 540, 4) or np.any(pixels[0, 0]) or np.any(pixels[-1, -1]):
                raise ValueError(f"Invalid canvas or transparency for {name}")
            Image.fromarray(pixels).save(CANDIDATES / name, optimize=True)
            names.append(name)
            print(f"{name}: {inliers} matches, silhouette overlap {overlap:.3f}")
    if args.apply:
        BACKUPS.mkdir(parents=True, exist_ok=True)
        VARIANTS.mkdir(parents=True, exist_ok=True)
        for name in names:
            existing = VARIANTS / name
            if existing.is_file() and not (BACKUPS / name).exists():
                shutil.copy2(existing, BACKUPS / name)
            shutil.copy2(CANDIDATES / name, existing)
        print(f"Installed {len(names)} variants; prior images saved in {BACKUPS}")
    else:
        print(f"Prepared {len(names)} candidates in {CANDIDATES}; review, then run --apply")


if __name__ == "__main__":
    main()
